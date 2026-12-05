"""The access log. Rows are only ever added: database triggers reject changes and deletes."""

import uuid
from datetime import datetime
from enum import StrEnum

from sqlalchemy import JSON, String, Uuid
from sqlalchemy.orm import Mapped, mapped_column

from app.core.models import Base, Timestamps, UTCDateTime, UUIDPrimaryKey, utc_now

IP_LENGTH = 64
USER_AGENT_LENGTH = 300


class AuditAction(StrEnum):
    LOGIN_SUCCEEDED = "login.succeeded"
    LOGIN_FAILED = "login.failed"
    LOGOUT = "logout"
    PASSWORD_CHANGED = "password.changed"  # noqa: S105 - an action name
    MFA_CHANGED = "mfa.changed"
    USER_CREATED = "user.created"
    USER_UPDATED = "user.updated"
    CLIENT_VIEWED = "client.viewed"
    CLIENT_CREATED = "client.created"
    CLIENT_UPDATED = "client.updated"
    CLIENT_CLOSED = "client.closed"
    CLIENT_REOPENED = "client.reopened"
    CLIENT_DELETED = "client.deleted"
    SESSION_CREATED = "session.created"
    SESSION_UPDATED = "session.updated"
    NOTE_VIEWED = "note.viewed"
    NOTE_UPDATED = "note.updated"
    NOTE_SIGNED = "note.signed"
    ADDENDUM_CREATED = "addendum.created"


class AuditEvent(UUIDPrimaryKey, Timestamps, Base):
    __tablename__ = "audit_events"

    # No foreign keys: the log must outlive the users and clients it mentions.
    at: Mapped[datetime] = mapped_column(UTCDateTime, default=utc_now, index=True)
    user_id: Mapped[uuid.UUID | None] = mapped_column(Uuid, index=True)
    action: Mapped[str] = mapped_column(String(64), index=True)
    entity_type: Mapped[str | None] = mapped_column(String(32))
    entity_id: Mapped[uuid.UUID | None] = mapped_column(Uuid)
    client_id: Mapped[uuid.UUID | None] = mapped_column(Uuid, index=True)
    ip: Mapped[str | None] = mapped_column(String(IP_LENGTH))
    user_agent: Mapped[str | None] = mapped_column(String(USER_AGENT_LENGTH))
    detail: Mapped[dict[str, str | int | bool | None]] = mapped_column(JSON, default=dict)
