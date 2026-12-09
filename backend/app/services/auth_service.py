"""Business service for profile initialization, auth context, and user addresses."""

from __future__ import annotations

import uuid

from sqlalchemy.orm import Session

from app.core.deps import AuthContext
from app.core.exceptions import AppException
from app.core.security import AuthenticatedToken
from app.models.users import UserAddress
from app.repositories.geography_repository import GeographyRepository
from app.repositories.user_repository import UserRepository
from app.schemas.auth import (
    AddressCreateRequest,
    AddressUpdateRequest,
    AuthMeResponse,
    RegisterProfileRequest,
    SellerSummarySchema,
    UpdateProfileRequest,
)


class AuthService:
    """Handles profile creation/updates and strict customer-owned address isolation."""

    def __init__(self, db: Session) -> None:
        self.db = db
        self.users = UserRepository(db)
        self.geography = GeographyRepository(db)

    def register_profile(
        self,
        token: AuthenticatedToken,
        payload: RegisterProfileRequest,
    ) -> AuthMeResponse:
        if not token.email:
            raise AppException(
                400,
                "AUTH_EMAIL_MISSING",
                "Authenticated Supabase token does not contain an email claim.",
            )

        existing = self.users.get_profile(token.user_id)
        if existing is not None:
            # Idempotent profile bootstrap: return current DB roles without letting client alter roles.
            roles = self.users.list_active_roles(existing.id)
            seller = self.users.get_seller_with_details(existing.id)
            return AuthMeResponse(
                id=existing.id,
                full_name=existing.full_name,
                email=existing.email,
                phone=existing.phone,
                preferred_language=existing.preferred_language,
                is_active=existing.is_active,
                roles=roles,
                seller=SellerSummarySchema.model_validate(seller) if seller else None,
                assigned_warehouse_ids=[],
            )

        if payload.phone and self.users.get_profile_by_phone(payload.phone) is not None:
            raise AppException(409, "PHONE_ALREADY_IN_USE", "This phone number is already registered.")

        profile = self.users.create_profile(
            user_id=token.user_id,
            email=token.email,
            full_name=payload.full_name.strip(),
            phone=payload.phone,
            preferred_language=payload.preferred_language,
        )
        # Always assign ONLY the default 'customer' role; elevated roles require Admin approval.
        self.users.ensure_customer_role(profile.id)
        self.db.commit()
        self.db.refresh(profile)

        return AuthMeResponse(
            id=profile.id,
            full_name=profile.full_name,
            email=profile.email,
            phone=profile.phone,
            preferred_language=profile.preferred_language,
            is_active=profile.is_active,
            roles=["customer"],
            seller=None,
            assigned_warehouse_ids=[],
        )

    def build_auth_me(self, ctx: AuthContext) -> AuthMeResponse:
        seller_summary = None
        if ctx.seller_id is not None:
            seller = self.users.get_seller_with_details(ctx.profile.id)
            if seller is not None:
                seller_summary = SellerSummarySchema.model_validate(seller)

        return AuthMeResponse(
            id=ctx.profile.id,
            full_name=ctx.profile.full_name,
            email=ctx.profile.email,
            phone=ctx.profile.phone,
            preferred_language=ctx.profile.preferred_language,
            is_active=ctx.profile.is_active,
            roles=sorted(ctx.roles),
            seller=seller_summary,
            assigned_warehouse_ids=sorted(ctx.assigned_warehouse_ids),
        )

    def update_profile(self, ctx: AuthContext, payload: UpdateProfileRequest):
        profile = ctx.profile
        if payload.phone and payload.phone != profile.phone:
            owner = self.users.get_profile_by_phone(payload.phone)
            if owner is not None and owner.id != profile.id:
                raise AppException(409, "PHONE_ALREADY_IN_USE", "This phone number is already registered.")
            profile.phone = payload.phone
        if payload.full_name is not None:
            profile.full_name = payload.full_name.strip()
        if payload.preferred_language is not None:
            profile.preferred_language = payload.preferred_language

        self.db.commit()
        self.db.refresh(profile)
        return profile

    def list_addresses(self, ctx: AuthContext) -> list[UserAddress]:
        return self.users.list_addresses(ctx.profile.id)

    def create_address(self, ctx: AuthContext, payload: AddressCreateRequest) -> UserAddress:
        pincode = self.geography.get_pincode_by_id(payload.pincode_id)
        if pincode is None:
            raise AppException(404, "PINCODE_NOT_FOUND", "Selected pincode does not exist.")

        if payload.is_default:
            self.users.clear_default_addresses(ctx.profile.id)

        address = UserAddress(
            user_id=ctx.profile.id,
            label=payload.label.strip(),
            recipient_name=payload.recipient_name.strip(),
            recipient_phone=payload.recipient_phone,
            address_line1=payload.address_line1.strip(),
            address_line2=payload.address_line2.strip() if payload.address_line2 else None,
            landmark=payload.landmark.strip() if payload.landmark else None,
            city_or_village=payload.city_or_village.strip(),
            pincode_id=payload.pincode_id,
            is_default=payload.is_default,
        )
        created = self.users.create_address(address)
        self.db.commit()
        self.db.refresh(created)
        return created

    def update_address(
        self,
        ctx: AuthContext,
        address_id: uuid.UUID,
        payload: AddressUpdateRequest,
    ) -> UserAddress:
        address = self.users.get_address_for_user(address_id, ctx.profile.id)
        if address is None:
            raise AppException(404, "ADDRESS_NOT_FOUND", "Address not found for this account.")

        if payload.pincode_id is not None:
            if self.geography.get_pincode_by_id(payload.pincode_id) is None:
                raise AppException(404, "PINCODE_NOT_FOUND", "Selected pincode does not exist.")
            address.pincode_id = payload.pincode_id

        if payload.is_default is True:
            self.users.clear_default_addresses(ctx.profile.id)

        for field_name in (
            "label",
            "recipient_name",
            "recipient_phone",
            "address_line1",
            "address_line2",
            "landmark",
            "city_or_village",
            "is_default",
        ):
            val = getattr(payload, field_name)
            if val is not None:
                setattr(address, field_name, val.strip() if isinstance(val, str) else val)

        self.db.commit()
        self.db.refresh(address)
        return address

    def delete_address(self, ctx: AuthContext, address_id: uuid.UUID) -> None:
        address = self.users.get_address_for_user(address_id, ctx.profile.id)
        if address is None:
            raise AppException(404, "ADDRESS_NOT_FOUND", "Address not found for this account.")
        self.users.delete_address(address)
        self.db.commit()
