"""Accounts and everything needed to sign in. Only hashes of passwords and tokens are stored."""

import uuid
from datetime import datetime
from enum import StrEnum

from sqlalchemy import ForeignKey, Index, String, Uuid, false
from sqlalchemy.orm import Mapped, mapped_column

from app.audit.models import IP_LENGTH, USER_AGENT_LENGTH
from app.core.crypto import EncryptedText
from app.core.models import Base, Timestamps, UTCDateTime, UUIDPrimaryKey

EMAIL_LENGTH = 254
HASH_LENGTH = 255
TOKEN_HASH_LENGTH = 64


class Role(StrEnum):
    ADMIN = "admin"
    COUNSELLOR = "counsellor"


class SessionState(StrEnum):
    MFA_PENDING = "mfa_pending"
    ACTIVE = "active"


class LoginStep(StrEnum):
    PASSWORD = "password"  # noqa: S105 - a step name
    MFA = "mfa"


def _user_id() -> Mapped[uuid.UUID]:
    return mapped_column(Uuid, ForeignKey("users.id", ondelete="CASCADE"), index=True)


class User(UUIDPrimaryKey, Timestamps, Base):
    __tablename__ = "users"

    email: Mapped[str] = mapped_column(String(EMAIL_LENGTH), unique=True)
    full_name: Mapped[str] = mapped_column(String(200))
    role: Mapped[str] = mapped_column(String(16))
    password_hash: Mapped[str] = mapped_column(String(HASH_LENGTH))
    totp_secret: Mapped[str | None] = mapped_column(EncryptedText)
    totp_last_step: Mapped[int | None]
    mfa_enabled_at: Mapped[datetime | None] = mapped_column(UTCDateTime)
    is_active: Mapped[bool] = mapped_column(default=True)
    must_change_password: Mapped[bool] = mapped_column(default=False, server_default=false())
    last_login_at: Mapped[datetime | None] = mapped_column(UTCDateTime)

    @property
    def mfa_enabled(self) -> bool:
        return self.mfa_enabled_at is not None


class RecoveryCode(UUIDPrimaryKey, Timestamps, Base):
    __tablename__ = "recovery_codes"

    user_id: Mapped[uuid.UUID] = _user_id()
    code_hash: Mapped[str] = mapped_column(String(HASH_LENGTH))
    used_at: Mapped[datetime | None] = mapped_column(UTCDateTime)


class AuthSession(UUIDPrimaryKey, Timestamps, Base):
    __tablename__ = "auth_sessions"

    user_id: Mapped[uuid.UUID] = _user_id()
    token_hash: Mapped[str] = mapped_column(String(TOKEN_HASH_LENGTH), unique=True)
    state: Mapped[str] = mapped_column(String(16))
    last_seen_at: Mapped[datetime] = mapped_column(UTCDateTime)
    expires_at: Mapped[datetime] = mapped_column(UTCDateTime)
    ip: Mapped[str | None] = mapped_column(String(IP_LENGTH))
    user_agent: Mapped[str | None] = mapped_column(String(USER_AGENT_LENGTH))
    revoked_at: Mapped[datetime | None] = mapped_column(UTCDateTime)


class TrustedDevice(UUIDPrimaryKey, Timestamps, Base):
    __tablename__ = "trusted_devices"

    user_id: Mapped[uuid.UUID] = _user_id()
    token_hash: Mapped[str] = mapped_column(String(TOKEN_HASH_LENGTH), unique=True)
    label: Mapped[str] = mapped_column(String(USER_AGENT_LENGTH))
    last_used_at: Mapped[datetime] = mapped_column(UTCDateTime)
    expires_at: Mapped[datetime] = mapped_column(UTCDateTime)
    revoked_at: Mapped[datetime | None] = mapped_column(UTCDateTime)


class LoginAttempt(UUIDPrimaryKey, Timestamps, Base):
    __tablename__ = "login_attempts"
    __table_args__ = (
        Index("ix_login_attempts_email_at", "email", "at"),
        Index("ix_login_attempts_ip_at", "ip", "at"),
    )

    email: Mapped[str] = mapped_column(String(EMAIL_LENGTH))
    ip: Mapped[str] = mapped_column(String(IP_LENGTH))
    step: Mapped[str] = mapped_column(String(16))
    succeeded: Mapped[bool] = mapped_column(default=False)
    at: Mapped[datetime] = mapped_column(UTCDateTime)
