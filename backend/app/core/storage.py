"""Server-side field encryption and private Supabase Storage signed URL helpers."""

from __future__ import annotations

from dataclasses import dataclass
from typing import Protocol
from urllib.parse import quote

import httpx
from cryptography.fernet import Fernet, InvalidToken

from app.core.config import Settings, get_settings
from app.core.exceptions import AppException

ALLOWED_DOCUMENT_MIME_TYPES = {"application/pdf", "image/jpeg", "image/png", "image/webp"}
MAX_DOCUMENT_SIZE_BYTES = 10 * 1024 * 1024


def _get_fernet(settings: Settings | None = None) -> Fernet:
    """Build a Fernet instance strictly from externally configured FIELD_ENCRYPTION_KEY."""
    cfg = settings or get_settings()
    secret = cfg.field_encryption_key
    if not secret or not secret.strip():
        raise AppException(
            500,
            "ENCRYPTION_NOT_CONFIGURED",
            "FIELD_ENCRYPTION_KEY is not configured on the server.",
        )
    try:
        return Fernet(secret.strip().encode("utf-8"))
    except (ValueError, TypeError) as exc:
        raise AppException(
            500,
            "ENCRYPTION_KEY_INVALID",
            "FIELD_ENCRYPTION_KEY must be a valid 32-byte URL-safe base64 Fernet key.",
        ) from exc


def encrypt_bank_account_number(plain_account: str, settings: Settings | None = None) -> str:
    """Encrypt seller bank account digits server-side before storing in PostgreSQL."""
    fernet = _get_fernet(settings)
    return fernet.encrypt(plain_account.encode("utf-8")).decode("utf-8")


def decrypt_bank_account_number(encrypted_account: str, settings: Settings | None = None) -> str:
    """Decrypt seller bank account digits server-side using the configured Fernet key."""
    fernet = _get_fernet(settings)
    try:
        return fernet.decrypt(encrypted_account.encode("utf-8")).decode("utf-8")
    except (InvalidToken, ValueError, TypeError) as exc:
        raise AppException(
            500,
            "ENCRYPTION_DECRYPT_FAILED",
            "Unable to decrypt stored sensitive bank account field.",
        ) from exc


@dataclass(frozen=True)
class StoredObjectMetadata:
    content_type: str
    size_bytes: int


class StorageClient(Protocol):
    """Abstraction for private Supabase Storage signed URL creation (mockable in tests)."""

    def create_signed_upload_url(self, bucket: str, path: str, expires_in: int = 120) -> str: ...

    def create_signed_download_url(self, bucket: str, path: str, expires_in: int = 60) -> str: ...

    def get_object_metadata(self, bucket: str, path: str) -> StoredObjectMetadata: ...


class SupabaseStorageClient:
    """Issues short-lived signed upload/read URLs against private Supabase Storage buckets."""

    def __init__(self, settings: Settings | None = None) -> None:
        self._settings = settings or get_settings()

    def _require_credentials(self) -> tuple[str, str]:
        if not self._settings.supabase_url or not self._settings.supabase_secret_key:
            raise AppException(
                503,
                "STORAGE_NOT_CONFIGURED",
                "Supabase storage credentials are not configured on the backend server.",
            )
        return self._settings.supabase_url.rstrip("/"), self._settings.supabase_secret_key

    def _headers(self, secret_key: str) -> dict[str, str]:
        return {
            "apikey": secret_key,
            "Authorization": f"Bearer {secret_key}",
            "Content-Type": "application/json",
        }

    def create_signed_upload_url(self, bucket: str, path: str, expires_in: int = 120) -> str:
        base_url, secret_key = self._require_credentials()
        encoded_path = quote(path, safe="/")
        endpoint = f"{base_url}/storage/v1/object/upload/sign/{bucket}/{encoded_path}"
        try:
            resp = httpx.post(
                endpoint,
                headers=self._headers(secret_key),
                json={"expiresIn": expires_in},
                timeout=10.0,
            )
            resp.raise_for_status()
            data = resp.json()
        except httpx.HTTPError as exc:
            raise AppException(
                502,
                "STORAGE_SIGN_FAILED",
                f"Unable to issue signed upload URL ({type(exc).__name__}).",
            ) from exc

        rel = data.get("url") or data.get("signedURL") or data.get("signedUrl")
        if not rel:
            raise AppException(502, "STORAGE_SIGN_FAILED", "Storage service did not return a signed upload URL.")
        return rel if str(rel).startswith("http") else f"{base_url}/storage/v1{rel}"

    def create_signed_download_url(self, bucket: str, path: str, expires_in: int = 60) -> str:
        base_url, secret_key = self._require_credentials()
        encoded_path = quote(path, safe="/")
        endpoint = f"{base_url}/storage/v1/object/sign/{bucket}/{encoded_path}"
        try:
            resp = httpx.post(
                endpoint,
                headers=self._headers(secret_key),
                json={"expiresIn": expires_in},
                timeout=10.0,
            )
            resp.raise_for_status()
            data = resp.json()
        except httpx.HTTPError as exc:
            raise AppException(
                502,
                "STORAGE_SIGN_FAILED",
                f"Unable to issue signed download URL ({type(exc).__name__}).",
            ) from exc

        rel = data.get("signedURL") or data.get("signedUrl") or data.get("url")
        if not rel:
            raise AppException(502, "STORAGE_SIGN_FAILED", "Storage service did not return a signed read URL.")
        return rel if str(rel).startswith("http") else f"{base_url}/storage/v1{rel}"

    def get_object_metadata(self, bucket: str, path: str) -> StoredObjectMetadata:
        """Verify an uploaded object exists in private Storage and inspect its server-verified metadata."""
        base_url, secret_key = self._require_credentials()
        encoded_path = quote(path, safe="/")
        head_url = f"{base_url}/storage/v1/object/authenticated/{bucket}/{encoded_path}"
        try:
            resp = httpx.head(head_url, headers=self._headers(secret_key), timeout=10.0)
            if resp.status_code in {400, 404}:
                raise AppException(
                    400,
                    "DOCUMENT_NOT_UPLOADED",
                    "Uploaded document was not found in private storage.",
                )
            resp.raise_for_status()
            raw_type = (resp.headers.get("content-type") or "").split(";", 1)[0].strip().lower()
            raw_len = resp.headers.get("content-length")
            if raw_type and raw_len and raw_len.isdigit():
                return StoredObjectMetadata(content_type=raw_type, size_bytes=int(raw_len))

            info_url = f"{base_url}/storage/v1/object/info/authenticated/{bucket}/{encoded_path}"
            info_resp = httpx.get(info_url, headers=self._headers(secret_key), timeout=10.0)
            if info_resp.status_code in {400, 404}:
                raise AppException(
                    400,
                    "DOCUMENT_NOT_UPLOADED",
                    "Uploaded document was not found in private storage.",
                )
            info_resp.raise_for_status()
            info_data = info_resp.json()
            meta = info_data.get("metadata") if isinstance(info_data.get("metadata"), dict) else {}
            content_type = str(info_data.get("contentType") or meta.get("mimetype") or raw_type).split(";", 1)[0].strip().lower()
            size_val = int(info_data.get("size") or meta.get("size") or 0)
            return StoredObjectMetadata(content_type=content_type, size_bytes=size_val)
        except AppException:
            raise
        except (httpx.HTTPError, ValueError, TypeError) as exc:
            raise AppException(
                502,
                "STORAGE_VERIFY_FAILED",
                f"Unable to verify uploaded document in private storage ({type(exc).__name__}).",
            ) from exc


def get_storage_client() -> StorageClient:
    """FastAPI dependency returning the Supabase private storage client."""
    return SupabaseStorageClient()
