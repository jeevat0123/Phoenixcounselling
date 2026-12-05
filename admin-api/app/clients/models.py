"""Client files. Names, phone numbers and dates stay plain so that they can be searched."""

import uuid
from datetime import date, datetime
from enum import StrEnum

from sqlalchemy import JSON, ForeignKey, String, Text, Uuid
from sqlalchemy.orm import Mapped, mapped_column

from app.core.crypto import EncryptedText
from app.core.models import Base, Timestamps, UTCDateTime, UUIDPrimaryKey

NAME_LENGTH = 200
PHONE_LENGTH = 32
CODE_COUNTER = "client_code"


class ClientStatus(StrEnum):
    ENQUIRY = "enquiry"
    ACTIVE = "active"
    PAUSED = "paused"
    CLOSED = "closed"


class Counter(UUIDPrimaryKey, Timestamps, Base):
    """The last number handed out. Numbers are never reused, even after a hard delete."""

    __tablename__ = "counters"

    name: Mapped[str] = mapped_column(String(32), unique=True)
    value: Mapped[int]


class Client(UUIDPrimaryKey, Timestamps, Base):
    __tablename__ = "clients"

    code: Mapped[str] = mapped_column(String(16), unique=True)
    full_name: Mapped[str] = mapped_column(String(NAME_LENGTH), index=True)
    preferred_name: Mapped[str | None] = mapped_column(String(NAME_LENGTH))
    phone: Mapped[str] = mapped_column(String(PHONE_LENGTH))
    email: Mapped[str | None] = mapped_column(String(254))
    date_of_birth: Mapped[date | None]
    gender: Mapped[str | None] = mapped_column(String(NAME_LENGTH))
    guardian_name: Mapped[str | None] = mapped_column(String(NAME_LENGTH))
    guardian_phone: Mapped[str | None] = mapped_column(String(PHONE_LENGTH))
    emergency_name: Mapped[str | None] = mapped_column(String(NAME_LENGTH))
    emergency_phone: Mapped[str | None] = mapped_column(String(PHONE_LENGTH))
    emergency_relation: Mapped[str | None] = mapped_column(String(NAME_LENGTH))
    referral_source: Mapped[str | None] = mapped_column(String(NAME_LENGTH))
    presenting_concerns: Mapped[str | None] = mapped_column(EncryptedText)
    status: Mapped[str] = mapped_column(String(16), index=True)
    closed_at: Mapped[datetime | None] = mapped_column(UTCDateTime)
    closed_reason: Mapped[str | None] = mapped_column(EncryptedText)
    risk_flag: Mapped[bool] = mapped_column(default=False)
    risk_details: Mapped[str | None] = mapped_column(EncryptedText)
    tags: Mapped[list[str]] = mapped_column(JSON, default=list)
    ai_consent: Mapped[bool] = mapped_column(default=False)
    ai_consent_at: Mapped[datetime | None] = mapped_column(UTCDateTime)
    ai_consent_scope: Mapped[str | None] = mapped_column(Text)
    created_by_id: Mapped[uuid.UUID | None] = mapped_column(Uuid, ForeignKey("users.id"))
