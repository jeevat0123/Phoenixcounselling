"""The Today screen. Names and times only: no note text, so these views are not logged."""

from datetime import datetime, timedelta
from typing import Any

from sqlalchemy import ColumnElement, Select, func, select
from sqlalchemy.ext.asyncio import AsyncSession

from app.auth.models import User
from app.auth.permissions import Permission, require
from app.clients.models import Client, ClientStatus
from app.clients.schemas import ClientSummary
from app.core import clock
from app.dashboard import schemas
from app.therapy.models import Attendance, NoteStatus, SessionNote, TherapySession

GROUP_SIZE = 20
LONGEST_SESSION = timedelta(minutes=600)


def _sessions(*where: ColumnElement[bool]) -> Select[*tuple[Any, ...]]:
    return (
        select(TherapySession, Client, SessionNote.status)
        .join(Client, Client.id == TherapySession.client_id)
        .join(SessionNote, SessionNote.therapy_session_id == TherapySession.id)
        .where(*where)
        .order_by(TherapySession.starts_at, TherapySession.id)
    )


async def _fetch(db: AsyncSession, query: Select[*tuple[Any, ...]]) -> list[schemas.DaySession]:
    return [
        schemas.DaySession(
            session_id=session.id,
            client_id=client.id,
            client_code=client.code,
            client_name=client.full_name,
            risk_flag=client.risk_flag,
            session_number=session.session_number,
            starts_at=session.starts_at,
            duration_minutes=session.duration_minutes,
            mode=session.mode,
            attendance=session.attendance,
            note_status=status,
        )
        for session, client, status in await db.execute(query)
    ]


async def _count(db: AsyncSession, query: Select[*tuple[Any, ...]]) -> int:
    return await db.scalar(select(func.count()).select_from(query.order_by(None).subquery())) or 0


async def _next_session(db: AsyncSession, now: datetime) -> schemas.DaySession | None:
    """The scheduled session that is running now or comes soonest."""
    query = _sessions(
        TherapySession.attendance == Attendance.SCHEDULED,
        TherapySession.starts_at > now - LONGEST_SESSION,
    ).limit(GROUP_SIZE * 3)
    for item in await _fetch(db, query):
        if item.starts_at + timedelta(minutes=item.duration_minutes) > now:
            return item
    return None


async def _drafts(db: AsyncSession, now: datetime) -> schemas.SessionGroup:
    """Notes still to be finished, oldest first, for sessions that have begun."""
    query = _sessions(
        SessionNote.status == NoteStatus.DRAFT,
        TherapySession.starts_at <= now,
        TherapySession.attendance.in_([Attendance.SCHEDULED, Attendance.ATTENDED]),
    )
    return schemas.SessionGroup(
        items=await _fetch(db, query.limit(GROUP_SIZE)), total=await _count(db, query)
    )


async def _flagged(db: AsyncSession) -> schemas.ClientGroup:
    query = (
        select(Client)
        .where(Client.risk_flag.is_(True), Client.status != ClientStatus.CLOSED)
        .order_by(func.lower(Client.full_name), Client.code)
    )
    clients = await db.scalars(query.limit(GROUP_SIZE))
    return schemas.ClientGroup(
        items=[ClientSummary.model_validate(c) for c in clients], total=await _count(db, query)
    )


async def _follow_ups(db: AsyncSession, today_start: datetime) -> schemas.FollowUpGroup:
    """Active clients with nothing booked from today on; longest without a session first."""
    booked = select(TherapySession.client_id).where(
        TherapySession.attendance == Attendance.SCHEDULED,
        TherapySession.starts_at >= today_start,
    )
    last = (
        select(TherapySession.client_id, func.max(TherapySession.starts_at).label("at"))
        .where(TherapySession.attendance == Attendance.ATTENDED)
        .group_by(TherapySession.client_id)
        .subquery()
    )
    query = (
        select(Client, last.c.at)
        .outerjoin(last, last.c.client_id == Client.id)
        .where(Client.status == ClientStatus.ACTIVE, Client.id.not_in(booked))
        .order_by(last.c.at.asc().nulls_first(), Client.code)
    )
    rows = await db.execute(query.limit(GROUP_SIZE))
    return schemas.FollowUpGroup(
        items=[
            schemas.FollowUp(client=ClientSummary.model_validate(client), last_session_at=at)
            for client, at in rows
        ],
        total=await _count(db, query),
    )


async def today(db: AsyncSession, user: User) -> schemas.Today:
    require(user, Permission.CLINICAL_READ)
    now, day = clock.now(), clock.today()
    start = clock.start_of_day(day)
    todays = _sessions(
        TherapySession.starts_at >= start, TherapySession.starts_at < clock.end_of_day(day)
    )
    return schemas.Today(
        date=day,
        next=await _next_session(db, now),
        today=await _fetch(db, todays),
        drafts=await _drafts(db, now),
        flagged=await _flagged(db),
        follow_ups=await _follow_ups(db, start),
    )
