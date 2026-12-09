"""Pydantic schemas for authentication, user profiles, and delivery addresses."""

from __future__ import annotations

import uuid
from datetime import datetime
from typing import Literal

from pydantic import BaseModel, ConfigDict, Field

from app.schemas.common import OrmBaseModel

SupportedLanguage = Literal["en", "ta", "hi"]


class RegisterProfileRequest(BaseModel):
    """Payload to initialize a user_profiles row after Supabase Auth signup."""

    model_config = ConfigDict(extra="forbid")

    full_name: str = Field(..., min_length=2, max_length=150)
    phone: str | None = Field(default=None, pattern=r"^\+?[0-9]{10,15}$")
    preferred_language: SupportedLanguage = "en"


class UpdateProfileRequest(BaseModel):
    """Payload for a user to update their own profile details."""

    model_config = ConfigDict(extra="forbid")

    full_name: str | None = Field(default=None, min_length=2, max_length=150)
    phone: str | None = Field(default=None, pattern=r"^\+?[0-9]{10,15}$")
    preferred_language: SupportedLanguage | None = None


class SellerSummarySchema(OrmBaseModel):
    id: uuid.UUID
    business_name: str
    onboarding_status: str


class AuthMeResponse(BaseModel):
    """Response schema for GET /api/v1/auth/me."""

    id: uuid.UUID
    full_name: str
    email: str
    phone: str | None
    preferred_language: str
    is_active: bool
    roles: list[str]
    seller: SellerSummarySchema | None = None
    assigned_warehouse_ids: list[uuid.UUID]


class UserProfileResponse(OrmBaseModel):
    id: uuid.UUID
    full_name: str
    email: str
    phone: str | None
    preferred_language: str
    is_active: bool
    created_at: datetime
    updated_at: datetime


class AddressCreateRequest(BaseModel):
    model_config = ConfigDict(extra="forbid")

    label: str = Field(default="Home", min_length=1, max_length=50)
    recipient_name: str = Field(..., min_length=2, max_length=150)
    recipient_phone: str = Field(..., pattern=r"^\+?[0-9]{10,15}$")
    address_line1: str = Field(..., min_length=4, max_length=255)
    address_line2: str | None = Field(default=None, max_length=255)
    landmark: str | None = Field(default=None, max_length=150)
    city_or_village: str = Field(..., min_length=2, max_length=120)
    pincode_id: uuid.UUID
    is_default: bool = False


class AddressUpdateRequest(BaseModel):
    model_config = ConfigDict(extra="forbid")

    label: str | None = Field(default=None, min_length=1, max_length=50)
    recipient_name: str | None = Field(default=None, min_length=2, max_length=150)
    recipient_phone: str | None = Field(default=None, pattern=r"^\+?[0-9]{10,15}$")
    address_line1: str | None = Field(default=None, min_length=4, max_length=255)
    address_line2: str | None = Field(default=None, max_length=255)
    landmark: str | None = Field(default=None, max_length=150)
    city_or_village: str | None = Field(default=None, min_length=2, max_length=120)
    pincode_id: uuid.UUID | None = None
    is_default: bool | None = None


class AddressResponse(OrmBaseModel):
    id: uuid.UUID
    user_id: uuid.UUID
    label: str
    recipient_name: str
    recipient_phone: str
    address_line1: str
    address_line2: str | None
    landmark: str | None
    city_or_village: str
    pincode_id: uuid.UUID
    is_default: bool
    created_at: datetime
    updated_at: datetime
