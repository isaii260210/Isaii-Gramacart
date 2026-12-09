"""Service layer for persistent server-priced customer carts."""

from __future__ import annotations

import uuid
from decimal import Decimal, ROUND_HALF_UP

from sqlalchemy.orm import Session

from app.core.deps import AuthContext
from app.core.exceptions import AppException
from app.models.catalog import SellerListing
from app.repositories.cart_repository import CartRepository
from app.repositories.catalog_repository import CatalogRepository
from app.repositories.geography_repository import GeographyRepository
from app.schemas.cart import (
    CartItemAddRequest,
    CartItemDetail,
    CartItemUpdateRequest,
    CartResponse,
    CartServiceabilitySummary,
)
from app.services.geography_service import INDIAN_PINCODE_RE


def _money(val: Decimal) -> Decimal:
    return val.quantize(Decimal("0.01"), rounding=ROUND_HALF_UP)


class CartService:
    """Enforces customer cart ownership, live seller pricing, limits, and stock visibility."""

    def __init__(self, db: Session) -> None:
        self.db = db
        self.carts = CartRepository(db)
        self.catalog = CatalogRepository(db)
        self.geography = GeographyRepository(db)

    def _validate_listing_sellable(self, listing: SellerListing | None) -> SellerListing:
        if listing is None:
            raise AppException(404, "LISTING_NOT_FOUND", "Seller listing not found.")
        if (
            listing.approval_status != "approved"
            or not listing.is_active
            or not listing.variant.is_active
            or listing.variant.product.moderation_status != "approved"
            or not listing.variant.product.is_active
            or listing.seller.onboarding_status != "approved"
        ):
            raise AppException(
                400,
                "LISTING_UNAVAILABLE",
                "This seller offer is not currently approved or active for purchase.",
            )
        return listing

    def _resolve_cart_serviceability(
        self,
        pincode_code: str | None,
    ) -> tuple[CartServiceabilitySummary | None, list[uuid.UUID] | None]:
        if not pincode_code:
            return None, None
        cleaned = pincode_code.strip()
        if not INDIAN_PINCODE_RE.match(cleaned):
            raise AppException(
                422,
                "INVALID_PINCODE_FORMAT",
                "PIN code must be a valid 6-digit Indian postal code (cannot start with 0).",
            )
        pincode = self.geography.get_pincode_by_code(cleaned)
        if pincode is None:
            raise AppException(404, "PINCODE_NOT_FOUND", f"PIN code {cleaned} is not registered.")
        if not pincode.is_serviceable:
            return (
                CartServiceabilitySummary(
                    pincode=pincode.code,
                    is_serviceable=False,
                    district_name=pincode.district.name,
                ),
                [],
            )
        entries = self.geography.list_serviceable_entries(pincode.district_id)
        if not entries:
            return (
                CartServiceabilitySummary(
                    pincode=pincode.code,
                    is_serviceable=False,
                    district_name=pincode.district.name,
                ),
                [],
            )
        primary = entries[0]
        return (
            CartServiceabilitySummary(
                pincode=pincode.code,
                is_serviceable=True,
                district_name=pincode.district.name,
                warehouse_code=primary.warehouse.code,
                estimated_delivery_days=primary.estimated_delivery_days,
                estimated_shipping_fee=primary.base_shipping_fee,
            ),
            [e.warehouse_id for e in entries],
        )

    def _build_cart_response(
        self,
        customer_id: uuid.UUID,
        *,
        pincode: str | None = None,
    ) -> CartResponse:
        serviceability, warehouse_ids = self._resolve_cart_serviceability(pincode)
        cart = self.carts.get_cart_by_customer(customer_id)
        if cart is None or not cart.items:
            warnings: list[str] = []
            if serviceability is not None and not serviceability.is_serviceable:
                warnings.append(
                    f"PIN code {serviceability.pincode} ({serviceability.district_name}) is not currently serviceable."
                )
            return CartResponse(
                id=cart.id if cart else None,
                items=[],
                total_items=0,
                total_quantity=0,
                subtotal_amount=Decimal("0.00"),
                estimated_tax_amount=Decimal("0.00"),
                estimated_total_amount=Decimal("0.00"),
                warnings=warnings,
                serviceability=serviceability,
            )

        listings_map = self.carts.load_listings_by_ids([item.listing_id for item in cart.items])
        variant_ids = [l.variant_id for l in listings_map.values()]
        stock_map = self.catalog.get_available_qty_by_seller_variant(
            variant_ids, warehouse_ids=warehouse_ids
        )

        items_out: list[CartItemDetail] = []
        warnings_list: list[str] = []
        if serviceability is not None and not serviceability.is_serviceable:
            warnings_list.append(
                f"PIN code {serviceability.pincode} ({serviceability.district_name}) is not currently serviceable."
            )

        subtotal_acc = Decimal("0.00")
        tax_acc = Decimal("0.00")
        total_qty = 0

        for item in sorted(cart.items, key=lambda c: c.created_at):
            listing = listings_map.get(item.listing_id)
            if listing is None:
                continue
            variant = listing.variant
            product = variant.product
            available_qty = stock_map.get((listing.seller_id, listing.variant_id), 0)

            listing_live = (
                listing.approval_status == "approved"
                and listing.is_active
                and variant.is_active
                and product.moderation_status == "approved"
                and product.is_active
                and listing.seller.onboarding_status == "approved"
            )

            item_warning: str | None = None
            if not listing_live:
                item_warning = "Offer is currently paused or pending approval."
                warnings_list.append(f"{product.title} ({variant.variant_label}): {item_warning}")
            elif available_qty == 0:
                item_warning = "Currently awaiting warehouse stock (0 units available)."
                warnings_list.append(f"{product.title} ({variant.variant_label}): {item_warning}")
            elif item.quantity > available_qty:
                item_warning = f"Only {available_qty} unit(s) available in serviceable warehouses."
                warnings_list.append(f"{product.title} ({variant.variant_label}): {item_warning}")

            line_subtotal = _money(listing.selling_price * item.quantity)
            line_gst = _money(line_subtotal * product.gst_rate / Decimal("100"))
            subtotal_acc += line_subtotal
            tax_acc += line_gst
            total_qty += item.quantity

            items_out.append(
                CartItemDetail(
                    id=item.id,
                    listing_id=listing.id,
                    variant_id=variant.id,
                    product_id=product.id,
                    product_title=product.title,
                    product_slug=product.slug,
                    variant_label=variant.variant_label,
                    sku_code=variant.sku_code,
                    seller_id=listing.seller_id,
                    seller_name=listing.seller.business_name,
                    quantity=item.quantity,
                    min_order_qty=listing.min_order_qty,
                    max_order_qty=listing.max_order_qty,
                    mrp=listing.mrp,
                    unit_price=listing.selling_price,
                    gst_rate=product.gst_rate,
                    line_subtotal=line_subtotal,
                    line_estimated_gst=line_gst,
                    available_qty=available_qty,
                    is_available=listing_live and available_qty >= item.quantity,
                    warning=item_warning,
                )
            )

        shipping = (
            serviceability.estimated_shipping_fee
            if (serviceability and serviceability.is_serviceable and serviceability.estimated_shipping_fee and items_out)
            else Decimal("0.00")
        )
        return CartResponse(
            id=cart.id,
            items=items_out,
            total_items=len(items_out),
            total_quantity=total_qty,
            subtotal_amount=_money(subtotal_acc),
            estimated_tax_amount=_money(tax_acc),
            estimated_total_amount=_money(subtotal_acc + tax_acc + shipping),
            warnings=warnings_list,
            serviceability=serviceability,
        )

    def get_cart(self, ctx: AuthContext, *, pincode: str | None = None) -> CartResponse:
        return self._build_cart_response(ctx.profile.id, pincode=pincode)

    def add_item(
        self,
        ctx: AuthContext,
        payload: CartItemAddRequest,
        *,
        pincode: str | None = None,
    ) -> CartResponse:
        listing = self._validate_listing_sellable(self.catalog.get_listing_by_id(payload.listing_id))
        cart = self.carts.get_or_create_cart(ctx.profile.id)
        existing = self.carts.get_cart_item_by_listing(cart.id, listing.id)
        new_qty = (existing.quantity if existing else 0) + payload.quantity

        if new_qty < listing.min_order_qty or new_qty > listing.max_order_qty:
            raise AppException(
                422,
                "INVALID_ORDER_QUANTITY",
                f"Quantity must be between {listing.min_order_qty} and {listing.max_order_qty} for this offer.",
            )

        if existing is not None:
            existing.quantity = new_qty
        else:
            self.carts.add_item(cart.id, listing.id, new_qty)

        self.db.commit()
        return self._build_cart_response(ctx.profile.id, pincode=pincode)

    def update_item(
        self,
        ctx: AuthContext,
        cart_item_id: uuid.UUID,
        payload: CartItemUpdateRequest,
        *,
        pincode: str | None = None,
    ) -> CartResponse:
        item = self.carts.get_cart_item_for_customer(cart_item_id, ctx.profile.id)
        if item is None:
            raise AppException(404, "CART_ITEM_NOT_FOUND", "Cart item not found.")

        if payload.quantity == 0:
            self.carts.delete_item(item)
            self.db.commit()
            return self._build_cart_response(ctx.profile.id, pincode=pincode)

        listing = self._validate_listing_sellable(self.catalog.get_listing_by_id(item.listing_id))
        if payload.quantity < listing.min_order_qty or payload.quantity > listing.max_order_qty:
            raise AppException(
                422,
                "INVALID_ORDER_QUANTITY",
                f"Quantity must be between {listing.min_order_qty} and {listing.max_order_qty} for this offer.",
            )
        item.quantity = payload.quantity
        self.db.commit()
        return self._build_cart_response(ctx.profile.id, pincode=pincode)

    def delete_item(
        self,
        ctx: AuthContext,
        cart_item_id: uuid.UUID,
        *,
        pincode: str | None = None,
    ) -> CartResponse:
        item = self.carts.get_cart_item_for_customer(cart_item_id, ctx.profile.id)
        if item is None:
            raise AppException(404, "CART_ITEM_NOT_FOUND", "Cart item not found.")
        self.carts.delete_item(item)
        self.db.commit()
        return self._build_cart_response(ctx.profile.id, pincode=pincode)

    def clear_cart(self, ctx: AuthContext) -> CartResponse:
        cart = self.carts.get_cart_by_customer(ctx.profile.id)
        if cart is not None:
            self.carts.clear_cart_items(cart.id)
            self.db.commit()
        return self._build_cart_response(ctx.profile.id)
