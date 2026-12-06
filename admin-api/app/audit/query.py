"""Reading the access log. Admin only."""

import uuid
from dataclasses import dataclass
from datetime import date

from sqlalchemy import ColumnElement, func, select
from sqlalchemy.ext.asyncio import AsyncSession

from app.audit.models import AuditAction, AuditEvent
from app.auth.models import User
from app.auth.permissions import Permission, require
from app.clients.models import Client
from app.core import clock


@dataclass(frozen=True)
class Filters:
    user_id: uuid.UUID | None = None
    client_id: uuid.UUID | None = None
    action: AuditAction | None = None
    date_from: date | None = None
    date_to: date | None = None


@dataclass(frozen=True)
class Entry:
    event: AuditEvent
    user_name: str | None
    # Empty once a client has been hard deleted; the entry itself stays.
    client_code: str | None
    client_name: str | None


def _conditions(filters: Filters) -> list[ColumnElement[bool]]:
    where: list[ColumnElement[bool]] = []
    if filters.user_id:
        where.append(AuditEvent.user_id == filters.user_id)
    if filters.client_id:
        where.append(AuditEvent.client_id == filters.client_id)
    if filters.action:
        where.append(AuditEvent.action == filters.action.value)
    if filters.date_from:
        where.append(AuditEvent.at >= clock.start_of_day(filters.date_from))
    if filters.date_to:
        where.append(AuditEvent.at < clock.end_of_day(filters.date_to))
    return where


async def list_events(
    db: AsyncSession, user: User, filters: Filters, *, page: int = 1, page_size: int = 50
) -> tuple[list[Entry], int]:
    """Newest first. Dates are whole days in the practice's timezone."""
    require(user, Permission.READ_AUDIT)
    where = _conditions(filters)
    total = await db.scalar(select(func.count()).select_from(AuditEvent).where(*where))
    rows = await db.execute(
        select(AuditEvent, User.full_name, Client.code, Client.full_name)
        .outerjoin(User, User.id == AuditEvent.user_id)
        .outerjoin(Client, Client.id == AuditEvent.client_id)
        .where(*where)
        .order_by(AuditEvent.at.desc(), AuditEvent.id)
        .limit(page_size)
        .offset((page - 1) * page_size)
    )
    return [Entry(*row) for row in rows], total or 0
