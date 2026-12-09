"""FastAPI dependencies for authentication and Role-Based Access Control (RBAC)."""

from __future__ import annotations

import uuid
from dataclasses import dataclass

from fastapi import Depends
from fastapi.security import HTTPAuthorizationCredentials, HTTPBearer
from sqlalchemy import select
from sqlalchemy.orm import Session

from app.core.database import get_db
from app.core.exceptions import AppException
from app.core.security import AuthenticatedToken, SupabaseJWTVerifier, get_jwt_verifier
from app.models.sellers import Seller
from app.models.users import UserProfile, UserRole, WarehouseStaffAssignment

bearer_scheme = HTTPBearer(auto_error=False)


@dataclass(frozen=True)
class AuthContext:
    """Authoritative user context resolved from PostgreSQL (never client token metadata)."""

    profile: UserProfile
    roles: frozenset[str]
    seller_id: uuid.UUID | None
    seller_onboarding_status: str | None
    assigned_warehouse_ids: frozenset[uuid.UUID]

    def has_role(self, role: str) -> bool:
        return role in self.roles


def get_current_token(
    credentials: HTTPAuthorizationCredentials | None = Depends(bearer_scheme),
    verifier: SupabaseJWTVerifier = Depends(get_jwt_verifier),
) -> AuthenticatedToken:
    """Extract and cryptographically verify the Supabase Bearer JWT."""
    if credentials is None or credentials.scheme.lower() != "bearer":
        raise AppException(401, "AUTH_TOKEN_MISSING", "Missing Bearer authentication token.")
    return verifier.verify_token(credentials.credentials)


def get_current_user_context(
    token: AuthenticatedToken = Depends(get_current_token),
    db: Session = Depends(get_db),
) -> AuthContext:
    """Resolve the authenticated user's DB profile, roles, seller ID, and warehouse assignments."""
    profile = db.get(UserProfile, token.user_id)
    if profile is None:
        raise AppException(
            401,
            "PROFILE_NOT_INITIALIZED",
            "User profile is not initialized. Call POST /api/v1/auth/register-profile first.",
        )
    if not profile.is_active:
        raise AppException(403, "ACCOUNT_DISABLED", "This user account has been deactivated.")

    role_rows = db.scalars(
        select(UserRole.role).where(
            UserRole.user_id == profile.id,
            UserRole.is_active.is_(True),
        )
    ).all()

    seller = db.scalar(select(Seller).where(Seller.user_id == profile.id))

    warehouse_rows = db.scalars(
        select(WarehouseStaffAssignment.warehouse_id).where(
            WarehouseStaffAssignment.user_id == profile.id,
            WarehouseStaffAssignment.is_active.is_(True),
        )
    ).all()

    return AuthContext(
        profile=profile,
        roles=frozenset(role_rows),
        seller_id=seller.id if seller else None,
        seller_onboarding_status=seller.onboarding_status if seller else None,
        assigned_warehouse_ids=frozenset(warehouse_rows),
    )


def require_roles(*allowed_roles: str):
    """Build a FastAPI dependency requiring at least one active DB role."""

    def _dependency(ctx: AuthContext = Depends(get_current_user_context)) -> AuthContext:
        if not ctx.roles.intersection(allowed_roles):
            raise AppException(
                403,
                "FORBIDDEN_ROLE",
                f"Access denied. Required role(s): {', '.join(allowed_roles)}.",
            )
        return ctx

    return _dependency


require_customer = require_roles("customer")
require_seller_role = require_roles("seller")
require_admin = require_roles("admin")
require_warehouse_or_admin = require_roles("warehouse_staff", "admin")


def require_approved_seller(ctx: AuthContext = Depends(require_seller_role)) -> AuthContext:
    """Ensure the caller holds the seller role AND has an approved seller profile."""
    if ctx.seller_id is None or ctx.seller_onboarding_status != "approved":
        raise AppException(
            403,
            "SELLER_NOT_APPROVED",
            "An approved seller onboarding profile is required for this operation.",
        )
    return ctx


def require_warehouse_access(
    warehouse_id: uuid.UUID,
    ctx: AuthContext = Depends(require_warehouse_or_admin),
) -> AuthContext:
    """Ensure warehouse staff can access ONLY warehouses explicitly assigned to them."""
    if ctx.has_role("admin"):
        return ctx
    if warehouse_id not in ctx.assigned_warehouse_ids:
        raise AppException(
            403,
            "WAREHOUSE_ACCESS_DENIED",
            "You are not assigned to this warehouse.",
        )
    return ctx
