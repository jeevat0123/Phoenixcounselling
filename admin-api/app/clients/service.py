"""Rules for client files. Every function checks who is asking and writes the access log."""

import uuid
from collections.abc import Sequence
from dataclasses import dataclass
from datetime import datetime

from sqlalchemy import ColumnElement, func, or_, select, update
from sqlalchemy.ext.asyncio import AsyncSession

from app.audit.models import AuditAction
from app.audit.service import DetailValue, RequestInfo, field_names, record
from app.auth.models import User
from app.auth.permissions import Permission, require
from app.clients.models import CODE_COUNTER, Client, ClientStatus, Counter
from app.clients.schemas import ClientCreate, ClientUpdate
from app.core import clock
from app.core.errors import AppError
from app.therapy.models import Attendance, TherapySession


async def _log(
    db: AsyncSession,
    action: AuditAction,
    user: User,
    client: Client,
    request: RequestInfo,
    detail: dict[str, DetailValue] | None = None,
) -> None:
    await record(
        db,
        action=action,
        request=request,
        user_id=user.id,
        entity_type="client",
        entity_id=client.id,
        client_id=client.id,
        detail=detail,
    )


async def _find(db: AsyncSession, client_id: uuid.UUID) -> Client:
    client = await db.get(Client, client_id)
    if client is None:
        raise AppError(404, "Not found.")
    return client


async def _next_code(db: AsyncSession) -> str:
    # Updating first locks the counter until the commit, so two requests cannot get one number.
    number = await db.scalar(
        update(Counter)
        .where(Counter.name == CODE_COUNTER)
        .values(value=Counter.value + 1)
        .returning(Counter.value)
    )
    if number is None:
        raise RuntimeError("The client code counter is missing")
    return f"PC-{number:04d}"


def _apply_consent(client: Client, had_consent: bool) -> None:
    if not client.ai_consent:
        client.ai_consent_at = None
        client.ai_consent_scope = None
    elif not had_consent:
        client.ai_consent_at = clock.now()


def _search(term: str) -> ColumnElement[bool]:
    text = term.lower()
    matches = [
        func.lower(column).contains(text, autoescape=True)
        for column in (Client.full_name, Client.preferred_name, Client.code)
    ]
    # Phone numbers match however the spaces were typed.
    digits = term.replace(" ", "")
    if digits.removeprefix("+").isdigit():
        matches.append(func.replace(Client.phone, " ", "").contains(digits, autoescape=True))
    return or_(*matches)


async def list_clients(
    db: AsyncSession,
    user: User,
    *,
    q: str | None = None,
    status: ClientStatus | None = None,
    flagged: bool | None = None,
    page: int = 1,
    page_size: int = 25,
) -> tuple[Sequence[Client], int]:
    require(user, Permission.CLINICAL_READ)
    where: list[ColumnElement[bool]] = []
    if q and q.strip():
        where.append(_search(q.strip()))
    if status is not None:
        where.append(Client.status == status)
    if flagged is not None:
        where.append(Client.risk_flag.is_(flagged))
    total = await db.scalar(select(func.count()).select_from(Client).where(*where))
    query = (
        select(Client)
        .where(*where)
        .order_by(func.lower(Client.full_name), Client.code)
        .limit(page_size)
        .offset((page - 1) * page_size)
    )
    return (await db.scalars(query)).all(), total or 0


@dataclass(frozen=True)
class SessionTimes:
    last: datetime | None = None
    next: datetime | None = None


async def session_times(
    db: AsyncSession, user: User, client_ids: Sequence[uuid.UUID]
) -> dict[uuid.UUID, SessionTimes]:
    """For list rows: the last attended session and the next one still to come."""
    require(user, Permission.CLINICAL_READ)

    async def pick(
        chosen: ColumnElement[datetime], *where: ColumnElement[bool]
    ) -> dict[uuid.UUID, datetime]:
        query = (
            select(TherapySession.client_id, chosen)
            .where(TherapySession.client_id.in_(client_ids), *where)
            .group_by(TherapySession.client_id)
        )
        return {client_id: at for client_id, at in await db.execute(query)}

    last = await pick(
        func.max(TherapySession.starts_at), TherapySession.attendance == Attendance.ATTENDED
    )
    upcoming = await pick(
        func.min(TherapySession.starts_at),
        TherapySession.attendance == Attendance.SCHEDULED,
        TherapySession.starts_at >= clock.now(),
    )
    return {i: SessionTimes(last.get(i), upcoming.get(i)) for i in client_ids}


async def create_client(
    db: AsyncSession, user: User, data: ClientCreate, request: RequestInfo
) -> Client:
    require(user, Permission.CLINICAL_WRITE)
    client = Client(**data.model_dump(), code=await _next_code(db), created_by_id=user.id)
    _apply_consent(client, had_consent=False)
    db.add(client)
    await db.flush()
    await _log(db, AuditAction.CLIENT_CREATED, user, client, request)
    await db.commit()
    return client


async def view_client(
    db: AsyncSession, user: User, client_id: uuid.UUID, request: RequestInfo
) -> Client:
    require(user, Permission.CLINICAL_READ)
    client = await _find(db, client_id)
    await _log(db, AuditAction.CLIENT_VIEWED, user, client, request)
    await db.commit()
    return client


async def update_client(
    db: AsyncSession,
    user: User,
    client_id: uuid.UUID,
    data: ClientUpdate,
    request: RequestInfo,
) -> Client:
    require(user, Permission.CLINICAL_WRITE)
    client = await _find(db, client_id)
    sent = data.model_dump(exclude_unset=True)
    if "status" in sent and client.status == ClientStatus.CLOSED:
        raise AppError(409, "Reopen the file before changing its status.")
    had_consent = client.ai_consent
    before = {name: getattr(client, name) for name in type(data).model_fields}
    for name, value in sent.items():
        setattr(client, name, value)
    _apply_consent(client, had_consent)
    changed = [name for name, value in before.items() if getattr(client, name) != value]
    if changed:
        await _log(db, AuditAction.CLIENT_UPDATED, user, client, request, field_names(changed))
    # Sending a client's details back is a read even when nothing changed.
    else:
        await _log(db, AuditAction.CLIENT_VIEWED, user, client, request)
    await db.commit()
    return client


async def close_client(
    db: AsyncSession, user: User, client_id: uuid.UUID, reason: str, request: RequestInfo
) -> Client:
    require(user, Permission.CLINICAL_WRITE)
    client = await _find(db, client_id)
    if client.status == ClientStatus.CLOSED:
        raise AppError(409, "This file is already closed.")
    client.status = ClientStatus.CLOSED
    client.closed_at = clock.now()
    client.closed_reason = reason
    await _log(db, AuditAction.CLIENT_CLOSED, user, client, request)
    await db.commit()
    return client


async def reopen_client(
    db: AsyncSession, user: User, client_id: uuid.UUID, request: RequestInfo
) -> Client:
    require(user, Permission.CLINICAL_WRITE)
    client = await _find(db, client_id)
    if client.status != ClientStatus.CLOSED:
        raise AppError(409, "This file is not closed.")
    client.status = ClientStatus.ACTIVE
    client.closed_at = None
    client.closed_reason = None
    await _log(db, AuditAction.CLIENT_REOPENED, user, client, request)
    await db.commit()
    return client


async def delete_client(
    db: AsyncSession, user: User, client_id: uuid.UUID, request: RequestInfo
) -> None:
    """Removes the file for good, with everything that belongs to it. The log entries stay."""
    require(user, Permission.HARD_DELETE)
    client = await _find(db, client_id)
    await _log(db, AuditAction.CLIENT_DELETED, user, client, request, {"code": client.code})
    await db.delete(client)
    await db.commit()
