"""Settings, read from `ADMIN_*` environment variables and an optional `.env` file."""

import base64
import binascii
import re
from typing import Literal, Self

from pydantic import Field, SecretStr, model_validator
from pydantic_settings import BaseSettings, SettingsConfigDict

KEY_BYTES = 32
KEY_ID_PATTERN = re.compile(r"[A-Za-z0-9_-]+")


class Settings(BaseSettings):
    model_config = SettingsConfigDict(
        env_prefix="ADMIN_",
        env_file=".env",
        extra="ignore",
        # Validation errors must never echo secret values.
        hide_input_in_errors=True,
    )

    # The safe value is the default: local conveniences must be asked for.
    environment: Literal["local", "production"] = "production"
    database_url: str = "sqlite+aiosqlite:///./data/phoenix-admin.db"
    cookie_secure: bool = True
    data_keys: dict[str, SecretStr]
    active_key_id: str
    session_idle_minutes: int = Field(default=15, ge=1, le=60)
    session_max_hours: int = Field(default=12, ge=1, le=24)

    @property
    def is_local(self) -> bool:
        return self.environment == "local"

    @model_validator(mode="after")
    def check_keys_and_cookies(self) -> Self:
        for key_id, secret in self.data_keys.items():
            if not KEY_ID_PATTERN.fullmatch(key_id):
                raise ValueError("ADMIN_DATA_KEYS: key ids may use letters, digits, '-' and '_'")
            try:
                raw = base64.b64decode(secret.get_secret_value(), validate=True)
            except binascii.Error:
                raise ValueError(f"ADMIN_DATA_KEYS: key '{key_id}' is not valid base64") from None
            if len(raw) != KEY_BYTES:
                raise ValueError(f"ADMIN_DATA_KEYS: key '{key_id}' must be {KEY_BYTES} bytes")
        if self.active_key_id not in self.data_keys:
            raise ValueError("ADMIN_ACTIVE_KEY_ID does not name a key in ADMIN_DATA_KEYS")
        if not self.is_local and not self.cookie_secure:
            raise ValueError("ADMIN_COOKIE_SECURE may be false only when ADMIN_ENVIRONMENT=local")
        return self


def load_settings() -> Settings:
    """Required values come from the environment or `.env`; start-up fails without them."""
    return Settings()
