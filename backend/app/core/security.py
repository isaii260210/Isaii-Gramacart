"""Supabase Auth JWT verification using project JWKS public keys."""

from __future__ import annotations

import uuid
from dataclasses import dataclass
from typing import Any

import jwt
from jwt import PyJWKClient
from jwt.exceptions import ExpiredSignatureError, InvalidTokenError, PyJWKClientError

from app.core.config import Settings, get_settings
from app.core.exceptions import AppException

ASYMMETRIC_ALGORITHMS = {"ES256", "RS256", "EdDSA"}


@dataclass(frozen=True)
class AuthenticatedToken:
    """Verified identity extracted from a Supabase JWT (roles are loaded from DB, never token)."""

    user_id: uuid.UUID
    email: str | None
    claims: dict[str, Any]


class SupabaseJWTVerifier:
    """Validates Supabase JWT signatures, issuer, audience, and expiry via JWKS."""

    def __init__(self, settings: Settings | None = None) -> None:
        self._settings = settings or get_settings()
        self._jwks_client: PyJWKClient | None = None

    @property
    def supabase_base_url(self) -> str:
        if not self._settings.supabase_url:
            raise AppException(
                status_code=500,
                code="AUTH_NOT_CONFIGURED",
                message="Supabase authentication URL is not configured on the server.",
            )
        return self._settings.supabase_url.rstrip("/")

    @property
    def jwks_url(self) -> str:
        return f"{self.supabase_base_url}/auth/v1/.well-known/jwks.json"

    @property
    def expected_issuer(self) -> str:
        return f"{self.supabase_base_url}/auth/v1"

    def _get_jwks_client(self) -> PyJWKClient:
        if self._jwks_client is None:
            self._jwks_client = PyJWKClient(
                self.jwks_url,
                cache_jwk_set=True,
                lifespan=3600,
                timeout=self._settings.supabase_jwks_timeout_seconds,
            )
        return self._jwks_client

    def verify_token(self, token: str) -> AuthenticatedToken:
        """Verify a Supabase access token and return the authenticated user's UUID and email."""
        if not token or not token.strip():
            raise AppException(401, "AUTH_TOKEN_MISSING", "Authorization bearer token is required.")

        try:
            header = jwt.get_unverified_header(token)
        except InvalidTokenError as exc:
            raise AppException(401, "AUTH_TOKEN_INVALID", "Malformed authentication token header.") from exc

        alg = header.get("alg")
        if not alg or alg.lower() == "none":
            raise AppException(401, "AUTH_TOKEN_INVALID", "Unsupported authentication token algorithm.")

        try:
            if alg in ASYMMETRIC_ALGORITHMS:
                signing_key = self._get_jwks_client().get_signing_key_from_jwt(token)
                payload = jwt.decode(
                    token,
                    signing_key.key,
                    algorithms=[alg],
                    audience=self._settings.supabase_jwt_audience,
                    issuer=self.expected_issuer,
                    options={"require": ["exp", "sub", "aud", "iss"]},
                )
            elif alg == "HS256" and self._settings.supabase_jwt_secret:
                payload = jwt.decode(
                    token,
                    self._settings.supabase_jwt_secret,
                    algorithms=["HS256"],
                    audience=self._settings.supabase_jwt_audience,
                    issuer=self.expected_issuer,
                    options={"require": ["exp", "sub", "aud", "iss"]},
                )
            else:
                raise AppException(
                    401,
                    "AUTH_TOKEN_INVALID",
                    f"Unsupported or unconfigured token signing algorithm ({alg}).",
                )
        except ExpiredSignatureError as exc:
            raise AppException(401, "AUTH_TOKEN_EXPIRED", "Authentication token has expired.") from exc
        except PyJWKClientError as exc:
            raise AppException(
                401,
                "AUTH_TOKEN_INVALID",
                "Unable to verify token signing key against Supabase JWKS.",
            ) from exc
        except InvalidTokenError as exc:
            raise AppException(401, "AUTH_TOKEN_INVALID", "Invalid authentication token.") from exc

        raw_sub = payload.get("sub")
        try:
            user_id = uuid.UUID(str(raw_sub))
        except (TypeError, ValueError) as exc:
            raise AppException(401, "AUTH_TOKEN_INVALID", "Token subject is not a valid UUID.") from exc

        raw_email = payload.get("email")
        email = str(raw_email) if raw_email else None
        return AuthenticatedToken(user_id=user_id, email=email, claims=payload)


_default_verifier: SupabaseJWTVerifier | None = None


def get_jwt_verifier() -> SupabaseJWTVerifier:
    """Return a cached SupabaseJWTVerifier instance."""
    global _default_verifier
    if _default_verifier is None:
        _default_verifier = SupabaseJWTVerifier()
    return _default_verifier
