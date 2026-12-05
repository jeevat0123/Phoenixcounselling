"""Therapy sessions and their notes. Called `therapy_sessions` to keep them apart from sign-ins.

Triggers (migration 0005) stop a signed note and its addenda from being changed or removed,
except when the whole client file is deleted.
"""

import uuid
from datetime import datetime
from enum import StrEnum

from sqlalchemy import ForeignKey, String, UniqueConstraint, Uuid
from sqlalchemy.orm import Mapped, mapped_column

from app.core.crypto import EncryptedText
from app.core.models import Base, Timestamps, UTCDateTime, UUIDPrimaryKey

DEFAULT_DURATION = 50


class SessionMode(StrEnum):
    IN_PERSON = "in_person"
    ONLINE = "online"
    PHONE = "phone"


class Attendance(StrEnum):
    SCHEDULED = "scheduled"
    ATTENDED = "attended"
    CANCELLED = "cancelled"
    NO_SHOW = "no_show"


class NoteStatus(StrEnum):
    DRAFT = "draft"
    SIGNED = "signed"


class TherapySession(UUIDPrimaryKey, Timestamps, Base):
    __tablename__ = "therapy_sessions"
    __table_args__ = (UniqueConstraint("client_id", "session_number"),)

    client_id: Mapped[uuid.UUID] = mapped_column(
        Uuid, ForeignKey("clients.id", ondelete="CASCADE"), index=True
    )
    starts_at: Mapped[datetime] = mapped_column(UTCDateTime, index=True)
    duration_minutes: Mapped[int] = mapped_column(default=DEFAULT_DURATION)
    mode: Mapped[str] = mapped_column(String(16))
    attendance: Mapped[str] = mapped_column(String(16))
    session_number: Mapped[int]
    external_ref: Mapped[str | None] = mapped_column(String(255))


class SessionNote(UUIDPrimaryKey, Timestamps, Base):
    __tablename__ = "session_notes"

    therapy_session_id: Mapped[uuid.UUID] = mapped_column(
        Uuid, ForeignKey("therapy_sessions.id", ondelete="CASCADE"), unique=True
    )
    client_shared: Mapped[str | None] = mapped_column(EncryptedText)
    observations: Mapped[str | None] = mapped_column(EncryptedText)
    interventions: Mapped[str | None] = mapped_column(EncryptedText)
    plan_homework: Mapped[str | None] = mapped_column(EncryptedText)
    risk_concern: Mapped[bool] = mapped_column(default=False)
    status: Mapped[str] = mapped_column(String(16), default=NoteStatus.DRAFT)
    # Goes up with every save, so that one device cannot silently overwrite another's changes.
    version: Mapped[int] = mapped_column(default=1)
    signed_at: Mapped[datetime | None] = mapped_column(UTCDateTime)
    signed_by_id: Mapped[uuid.UUID | None] = mapped_column(Uuid, ForeignKey("users.id"))
    ai_generated: Mapped[bool] = mapped_column(default=False)


class NoteAddendum(UUIDPrimaryKey, Timestamps, Base):
    __tablename__ = "note_addenda"

    session_note_id: Mapped[uuid.UUID] = mapped_column(
        Uuid, ForeignKey("session_notes.id", ondelete="CASCADE"), index=True
    )
    body: Mapped[str] = mapped_column(EncryptedText)
    created_by_id: Mapped[uuid.UUID] = mapped_column(Uuid, ForeignKey("users.id"))
