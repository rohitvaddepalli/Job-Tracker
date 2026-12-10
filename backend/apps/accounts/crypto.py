import base64
import hashlib

from cryptography.fernet import Fernet
from django.conf import settings
from django.core.exceptions import ImproperlyConfigured


def _get_fernet() -> Fernet:
    key = getattr(settings, "TOKEN_ENCRYPTION_KEY", "") or ""
    if key and not key.startswith("replace-with"):
        return Fernet(key.encode() if isinstance(key, str) else key)

    if settings.DEBUG or getattr(settings, "ALLOW_DERIVED_FERNET_KEY", False):
        digest = hashlib.sha256(settings.SECRET_KEY.encode()).digest()
        derived_key = base64.urlsafe_b64encode(digest)
        return Fernet(derived_key)

    raise ImproperlyConfigured("TOKEN_ENCRYPTION_KEY must be set in production.")


def encrypt_token(raw_token: str) -> str:
    if not raw_token:
        return ""
    return _get_fernet().encrypt(raw_token.encode("utf-8")).decode("utf-8")


def decrypt_token(encrypted_token: str) -> str:
    if not encrypted_token:
        return ""
    return _get_fernet().decrypt(encrypted_token.encode("utf-8")).decode("utf-8")
