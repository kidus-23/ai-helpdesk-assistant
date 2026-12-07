"""Application-layer AES-GCM encryption for sensitive text fields.

Transport encryption (HTTPS) and database encryption at rest cover data in
motion and on disk. This layer additionally protects ticket text, evidence
excerpts and closure text if a database snapshot or log leaks. Keys come only
from the environment or a secret manager; they are never stored in a profile,
the repository, or an audit event.
"""

from __future__ import annotations

import base64
import json
import os

from cryptography.hazmat.primitives.ciphers.aead import AESGCM

from apps.api.app.errors import AppError

PREFIX = "enc:v1"


def _keys() -> dict[str, bytes]:
    encoded = os.getenv("FIELD_ENCRYPTION_KEYS")
    if encoded:
        try:
            mapping = json.loads(encoded)
        except json.JSONDecodeError as exc:
            raise AppError(
                code="FIELD_ENCRYPTION_KEY_INVALID",
                message="FIELD_ENCRYPTION_KEYS is not valid JSON.",
                status_code=500,
            ) from exc
        result = {}
        for key_id, value in mapping.items():
            raw = base64.urlsafe_b64decode(str(value))
            if len(raw) != 32:
                raise AppError(
                    code="FIELD_ENCRYPTION_KEY_INVALID",
                    message=f"Key '{key_id}' is not 32 bytes.",
                    status_code=500,
                )
            result[str(key_id)] = raw
        return result

    single = os.getenv("FIELD_ENCRYPTION_KEY", "")
    if single:
        raw = base64.urlsafe_b64decode(single)
        if len(raw) != 32:
            raise AppError(
                code="FIELD_ENCRYPTION_KEY_INVALID",
                message="FIELD_ENCRYPTION_KEY must be base64 of 32 bytes.",
                status_code=500,
            )
        return {"default": raw}

    raise AppError(
        code="FIELD_ENCRYPTION_NOT_CONFIGURED",
        message="Set FIELD_ENCRYPTION_KEY or FIELD_ENCRYPTION_KEYS before storing ticket text.",
        status_code=500,
    )


def _active_key() -> tuple[str, bytes]:
    keys = _keys()
    key_id = os.getenv("FIELD_ENCRYPTION_KEY_ID", "default")
    if key_id not in keys:
        raise AppError(
            code="FIELD_ENCRYPTION_KEY_UNKNOWN",
            message="FIELD_ENCRYPTION_KEY_ID does not match a configured key.",
            status_code=500,
        )
    return key_id, keys[key_id]


def encrypt_field(value: str | None) -> str | None:
    """Encrypt a string. Already-encrypted and empty values pass through."""
    if value is None or value == "" or value.startswith(PREFIX):
        return value
    key_id, key = _active_key()
    nonce = os.urandom(12)
    ciphertext = AESGCM(key).encrypt(nonce, value.encode("utf-8"), None)
    payload = base64.urlsafe_b64encode(nonce + ciphertext).decode("ascii")
    return f"{PREFIX}:{key_id}:{payload}"


def decrypt_field(value: str | None) -> str | None:
    """Decrypt a string. Legacy plaintext is returned unchanged for migration."""
    if value is None or value == "" or not value.startswith(PREFIX):
        return value
    parts = value.split(":", 3)
    if len(parts) != 4:
        raise AppError(
            code="FIELD_DECRYPTION_FAILED",
            message="Encrypted field is malformed.",
            status_code=500,
        )
    _, _, key_id, payload = parts
    keys = _keys()
    if key_id not in keys:
        raise AppError(
            code="FIELD_ENCRYPTION_KEY_UNKNOWN",
            message="The key that encrypted this field is no longer available.",
            status_code=500,
        )
    try:
        raw = base64.urlsafe_b64decode(payload)
        return AESGCM(keys[key_id]).decrypt(raw[:12], raw[12:], None).decode("utf-8")
    except Exception as exc:
        raise AppError(
            code="FIELD_DECRYPTION_FAILED",
            message="Encrypted field failed authentication and was not returned.",
            status_code=500,
        ) from exc
