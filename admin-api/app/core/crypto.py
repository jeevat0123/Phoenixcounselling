"""Field encryption: AES-256-GCM with a fresh nonce per value.

Stored format: `v1:<key_id>:<base64(nonce + ciphertext)>`. Any known key decrypts; the active key
encrypts, so keys can be rotated. Errors never include the value or the key.
"""

import base64
import binascii
import secrets
from collections.abc import Mapping

from cryptography.exceptions import InvalidTag
from cryptography.hazmat.primitives.ciphers.aead import AESGCM
from sqlalchemy import Text
from sqlalchemy.engine import Dialect
from sqlalchemy.types import TypeDecorator

from app.core.config import KEY_BYTES, Settings

VERSION = "v1"
NONCE_BYTES = 12


class CryptoError(Exception):
    """A value could not be encrypted or decrypted."""


class Keyring:
    def __init__(self, keys: Mapping[str, bytes], active_key_id: str) -> None:
        if active_key_id not in keys:
            raise CryptoError("The active key is not in the keyring")
        self._ciphers = {key_id: AESGCM(key) for key_id, key in keys.items()}
        self.active_key_id = active_key_id

    @classmethod
    def from_settings(cls, settings: Settings) -> "Keyring":
        keys = {
            key_id: base64.b64decode(secret.get_secret_value())
            for key_id, secret in settings.data_keys.items()
        }
        return cls(keys, settings.active_key_id)

    def encrypt(self, plaintext: str) -> str:
        key_id = self.active_key_id
        nonce = secrets.token_bytes(NONCE_BYTES)
        sealed = self._ciphers[key_id].encrypt(nonce, plaintext.encode(), _header(key_id))
        return f"{VERSION}:{key_id}:{base64.b64encode(nonce + sealed).decode()}"

    def decrypt(self, stored: str) -> str:
        parts = stored.split(":")
        if len(parts) != 3 or parts[0] != VERSION:
            raise CryptoError("Stored value is not in the expected format")
        _, key_id, payload = parts
        cipher = self._ciphers.get(key_id)
        if cipher is None:
            raise CryptoError("Stored value uses an unknown key id")
        try:
            data = base64.b64decode(payload, validate=True)
            nonce, sealed = data[:NONCE_BYTES], data[NONCE_BYTES:]
            return cipher.decrypt(nonce, sealed, _header(key_id)).decode()
        except (binascii.Error, InvalidTag, ValueError):
            raise CryptoError("Stored value could not be decrypted") from None


def _header(key_id: str) -> bytes:
    """Authenticated but not secret: ties the ciphertext to its version and key id."""
    return f"{VERSION}:{key_id}".encode()


# SQLAlchemy column types have no access to the application, so the keyring is process-wide.
_keyring: Keyring | None = None


def configure(keyring: Keyring | None) -> None:
    global _keyring
    _keyring = keyring


def _configured() -> Keyring:
    if _keyring is None:
        raise CryptoError("Encryption keys have not been configured")
    return _keyring


def encrypt(plaintext: str) -> str:
    return _configured().encrypt(plaintext)


def decrypt(stored: str) -> str:
    return _configured().decrypt(stored)


def generate_key() -> str:
    """A new random key in the form ADMIN_DATA_KEYS expects."""
    return base64.b64encode(secrets.token_bytes(KEY_BYTES)).decode()


class EncryptedText(TypeDecorator[str]):
    """Text that is encrypted in the database. It cannot be searched or compared in SQL."""

    impl = Text
    cache_ok = True

    def process_bind_param(self, value: str | None, dialect: Dialect) -> str | None:
        return None if value is None else encrypt(value)

    def process_result_value(self, value: str | None, dialect: Dialect) -> str | None:
        return None if value is None else decrypt(value)
