"""Writing to the access log."""

import uuid
from collections.abc import Iterable, Mapping
from dataclasses import dataclass
from typing import Self

from fastapi import Request
from sqlalchemy.ext.asyncio import AsyncSession

from app.audit.models import IP_LENGTH, USER_AGENT_LENGTH, AuditAction, AuditEvent
from app.core import clock

MAX_DETAIL_ENTRIES = 10
MAX_DETAIL_LENGTH = 64

DetailValue = str | int | bool | None


@dataclass(frozen=True)
class RequestInfo:
    ip: str | None = None
    user_agent: str | None = None

    @classmethod
    def from_request(cls, request: Request) -> Self:
        return cls(
            ip=request.client.host if request.client else None,
            user_agent=request.headers.get("user-agent"),
        )


def _checked_detail(detail: Mapping[str, DetailValue]) -> dict[str, DetailValue]:
    """Detail is for short codes such as field names or a status, never free text.

    The size limits are a backstop against passing note text in by mistake.
    """
    too_long = any(
        len(key) > MAX_DETAIL_LENGTH
        or (isinstance(value, str) and len(value) > MAX_DETAIL_LENGTH)
        or not isinstance(value, DetailValue)
        for key, value in detail.items()
    )
    if too_long or len(detail) > MAX_DETAIL_ENTRIES:
        raise ValueError("audit detail may hold only a few short values")
    return dict(detail)


def field_names(names: Iterable[str]) -> dict[str, DetailValue]:
    """Which fields changed (never their values), split to fit the log's size limits."""
    chunks: list[str] = []
    for name in sorted(names):
        if chunks and len(chunks[-1]) + len(name) + 1 <= MAX_DETAIL_LENGTH:
            chunks[-1] += f",{name}"
        else:
            chunks.append(name)
    return {f"fields_{number}": chunk for number, chunk in enumerate(chunks, start=1)}


async def record(
    db: AsyncSession,
    *,
    action: AuditAction,
    request: RequestInfo,
    user_id: uuid.UUID | None = None,
    entity_type: str | None = None,
    entity_id: uuid.UUID | None = None,
    client_id: uuid.UUID | None = None,
    detail: Mapping[str, DetailValue] | None = None,
) -> AuditEvent:
    """Add an event to the caller's transaction. The caller commits, so that a change and its
    log entry are saved together or not at all. Reads must commit too."""
    event = AuditEvent(
        at=clock.now(),
        action=action.value,
        user_id=user_id,
        entity_type=entity_type,
        entity_id=entity_id,
        client_id=client_id,
        ip=request.ip[:IP_LENGTH] if request.ip else None,
        user_agent=request.user_agent[:USER_AGENT_LENGTH] if request.user_agent else None,
        detail=_checked_detail(detail or {}),
    )
    db.add(event)
    await db.flush()
    return event
