"""Tests for Supabase JWKS JWT verification (ES256, expiry, issuer, audience, tampering)."""

from __future__ import annotations

import json
import uuid
from datetime import datetime, timedelta, timezone
from types import SimpleNamespace

import jwt
import pytest
from cryptography.hazmat.primitives.asymmetric import ec

from app.core.config import Settings
from app.core.exceptions import AppException
from app.core.security import SupabaseJWTVerifier


def _generate_ec_keypair_and_jwk(kid: str = "test-kid-1"):
    private_key = ec.generate_private_key(ec.SECP256R1())
    public_key = private_key.public_key()
    jwk_dict = json.loads(jwt.algorithms.ECAlgorithm.to_jwk(public_key))
    jwk_dict["kid"] = kid
    jwk_dict["use"] = "sig"
    jwk_dict["alg"] = "ES256"
    return private_key, public_key, jwk_dict


def _make_verifier(public_key, supabase_url: str = "https://example.supabase.co") -> SupabaseJWTVerifier:
    settings = Settings(
        supabase_url=supabase_url,
        supabase_jwt_audience="authenticated",
        database_url=None,
    )
    verifier = SupabaseJWTVerifier(settings=settings)
    fake_client = SimpleNamespace(
        get_signing_key_from_jwt=lambda _token: SimpleNamespace(key=public_key)
    )
    verifier._jwks_client = fake_client
    return verifier


def test_verify_valid_es256_supabase_jwt() -> None:
    private_key, public_key, _ = _generate_ec_keypair_and_jwk()
    verifier = _make_verifier(public_key)
    user_id = str(uuid.uuid4())
    now = datetime.now(timezone.utc)

    token = jwt.encode(
        {
            "sub": user_id,
            "email": "artisan@gramakart.in",
            "aud": "authenticated",
            "iss": "https://example.supabase.co/auth/v1",
            "iat": int(now.timestamp()),
            "exp": int((now + timedelta(minutes=15)).timestamp()),
            # Client token claims like role/app_metadata must not grant DB roles
            "user_metadata": {"role": "admin"},
        },
        private_key,
        algorithm="ES256",
        headers={"kid": "test-kid-1"},
    )

    verified = verifier.verify_token(token)
    assert str(verified.user_id) == user_id
    assert verified.email == "artisan@gramakart.in"


def test_verify_expired_jwt_raises_401() -> None:
    private_key, public_key, _ = _generate_ec_keypair_and_jwk()
    verifier = _make_verifier(public_key)
    now = datetime.now(timezone.utc)

    token = jwt.encode(
        {
            "sub": str(uuid.uuid4()),
            "aud": "authenticated",
            "iss": "https://example.supabase.co/auth/v1",
            "exp": int((now - timedelta(minutes=5)).timestamp()),
        },
        private_key,
        algorithm="ES256",
        headers={"kid": "test-kid-1"},
    )

    with pytest.raises(AppException) as exc_info:
        verifier.verify_token(token)
    assert exc_info.value.status_code == 401
    assert exc_info.value.code == "AUTH_TOKEN_EXPIRED"


def test_verify_tampered_signature_raises_401() -> None:
    private_key_1, _, _ = _generate_ec_keypair_and_jwk("kid-1")
    _, public_key_2, _ = _generate_ec_keypair_and_jwk("kid-2")
    verifier = _make_verifier(public_key_2)
    now = datetime.now(timezone.utc)

    token = jwt.encode(
        {
            "sub": str(uuid.uuid4()),
            "aud": "authenticated",
            "iss": "https://example.supabase.co/auth/v1",
            "exp": int((now + timedelta(minutes=10)).timestamp()),
        },
        private_key_1,
        algorithm="ES256",
        headers={"kid": "kid-2"},
    )

    with pytest.raises(AppException) as exc_info:
        verifier.verify_token(token)
    assert exc_info.value.status_code == 401
    assert exc_info.value.code == "AUTH_TOKEN_INVALID"


def test_verify_wrong_audience_and_issuer_rejected() -> None:
    private_key, public_key, _ = _generate_ec_keypair_and_jwk()
    verifier = _make_verifier(public_key)
    now = datetime.now(timezone.utc)

    wrong_aud = jwt.encode(
        {
            "sub": str(uuid.uuid4()),
            "aud": "anon",
            "iss": "https://example.supabase.co/auth/v1",
            "exp": int((now + timedelta(minutes=10)).timestamp()),
        },
        private_key,
        algorithm="ES256",
    )
    with pytest.raises(AppException) as exc_aud:
        verifier.verify_token(wrong_aud)
    assert exc_aud.value.status_code == 401

    wrong_iss = jwt.encode(
        {
            "sub": str(uuid.uuid4()),
            "aud": "authenticated",
            "iss": "https://attacker.example.com/auth/v1",
            "exp": int((now + timedelta(minutes=10)).timestamp()),
        },
        private_key,
        algorithm="ES256",
    )
    with pytest.raises(AppException) as exc_iss:
        verifier.verify_token(wrong_iss)
    assert exc_iss.value.status_code == 401


def test_verify_alg_none_and_empty_token_rejected() -> None:
    _, public_key, _ = _generate_ec_keypair_and_jwk()
    verifier = _make_verifier(public_key)

    alg_none = jwt.encode(
        {"sub": str(uuid.uuid4()), "aud": "authenticated"},
        key="",
        algorithm="none",
    )
    with pytest.raises(AppException) as exc_none:
        verifier.verify_token(alg_none)
    assert exc_none.value.status_code == 401

    with pytest.raises(AppException) as exc_empty:
        verifier.verify_token("")
    assert exc_empty.value.status_code == 401
