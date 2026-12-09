"""SQLAlchemy repository for persistent customer carts and cart items."""

from __future__ import annotations

import uuid

from sqlalchemy import delete, select
from sqlalchemy.orm import Session, joinedload, selectinload

from app.models.catalog import ProductVariant, SellerListing
from app.models.orders import Cart, CartItem


class CartRepository:
    """Data-access layer for customer carts and joined seller listing items."""

    def __init__(self, db: Session) -> None:
        self.db = db

    def get_cart_by_customer(
        self,
        customer_id: uuid.UUID,
        *,
        for_update: bool = False,
    ) -> Cart | None:
        stmt = (
            select(Cart)
            .options(selectinload(Cart.items))
            .where(Cart.customer_id == customer_id)
        )
        if for_update:
            stmt = stmt.with_for_update()
        return self.db.scalar(stmt)

    def get_or_create_cart(self, customer_id: uuid.UUID) -> Cart:
        cart = self.get_cart_by_customer(customer_id)
        if cart is None:
            cart = Cart(customer_id=customer_id)
            self.db.add(cart)
            self.db.flush()
        return cart

    def get_cart_item_for_customer(self, cart_item_id: uuid.UUID, customer_id: uuid.UUID) -> CartItem | None:
        stmt = (
            select(CartItem)
            .join(Cart, Cart.id == CartItem.cart_id)
            .where(CartItem.id == cart_item_id, Cart.customer_id == customer_id)
        )
        return self.db.scalar(stmt)

    def get_cart_item_by_listing(self, cart_id: uuid.UUID, listing_id: uuid.UUID) -> CartItem | None:
        return self.db.scalar(
            select(CartItem).where(
                CartItem.cart_id == cart_id,
                CartItem.listing_id == listing_id,
            )
        )

    def load_listings_by_ids(self, listing_ids: list[uuid.UUID]) -> dict[uuid.UUID, SellerListing]:
        if not listing_ids:
            return {}
        rows = self.db.scalars(
            select(SellerListing)
            .options(
                joinedload(SellerListing.seller),
                joinedload(SellerListing.variant).joinedload(ProductVariant.product),
            )
            .where(SellerListing.id.in_(listing_ids))
        ).all()
        return {row.id: row for row in rows}

    def add_item(self, cart_id: uuid.UUID, listing_id: uuid.UUID, quantity: int) -> CartItem:
        item = CartItem(cart_id=cart_id, listing_id=listing_id, quantity=quantity)
        self.db.add(item)
        self.db.flush()
        return item

    def delete_item(self, item: CartItem) -> None:
        self.db.delete(item)
        self.db.flush()

    def clear_cart_items(self, cart_id: uuid.UUID) -> None:
        self.db.execute(delete(CartItem).where(CartItem.cart_id == cart_id))
        self.db.flush()
