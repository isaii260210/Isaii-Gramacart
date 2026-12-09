"""Authentication and profile bootstrap endpoints (/api/v1/auth)."""

from __future__ import annotations

from fastapi import APIRouter, Depends, status
from sqlalchemy.orm import Session

from app.core.database import get_db
from app.core.deps import AuthContext, get_current_token, get_current_user_context
from app.core.security import AuthenticatedToken
from app.schemas.auth import AuthMeResponse, RegisterProfileRequest
from app.services.auth_service import AuthService

router = APIRouter(prefix="/auth", tags=["Authentication"])


@router.post(
    "/register-profile",
    response_model=AuthMeResponse,
    status_code=status.HTTP_201_CREATED,
    summary="Initialize user profile after Supabase Auth signup",
)
def register_profile(
    payload: RegisterProfileRequest,
    token: AuthenticatedToken = Depends(get_current_token),
    db: Session = Depends(get_db),
) -> AuthMeResponse:
    return AuthService(db).register_profile(token, payload)


@router.get(
    "/me",
    response_model=AuthMeResponse,
    summary="Get authenticated user profile, DB roles, seller & warehouse scope",
)
def get_me(
    ctx: AuthContext = Depends(get_current_user_context),
    db: Session = Depends(get_db),
) -> AuthMeResponse:
    return AuthService(db).build_auth_me(ctx)
