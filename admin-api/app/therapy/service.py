"""Rules for sessions and notes. Every function checks who is asking and writes the access log."""

import uuid
from collections.abc import Sequence
from dataclasses import dataclass
from typing import Any, cast

from sqlalchemy import CursorResult, func, select, update
from sqlalchemy.ext.asyncio import AsyncSession

from app.audit.models import AuditAction
from app.audit.service import DetailValue, RequestInfo, field_names, record
from app.auth.models import User
from app.auth.permissions import Permission, require
from app.clients.models import Client, ClientStatus
from app.core import clock
from app.core.errors import AppError
from app.therapy.models import NoteAddendum, NoteStatus, SessionNote, TherapySession
from app.therapy.schemas import NoteSave, SessionCreate, SessionUpdate

SIGNED = "This note is signed and cannot be changed."
CHANGED_ELSEWHERE = "This note changed elsewhere. Reload it before saving."


@dataclass(frozen=True)
class SessionWithStatus:
    session: TherapySession
    note_status: str


@dataclass(frozen=True)
class NoteWithAddenda:
    note: SessionNote
    addenda: Sequence[NoteAddendum]


async def _log(
    db: AsyncSession,
    action: AuditAction,
    user: User,
    request: RequestInfo,
    client_id: uuid.UUID,
    entity_type: str,
    entity_id: uuid.UUID,
    detail: dict[str, DetailValue] | None = None,
) -> None:
    await record(
        db,
        action=action,
        request=request,
        user_id=user.id,
        entity_type=entity_type,
        entity_id=entity_id,
        client_id=client_id,
        detail=detail,
    )


async def _find_client(db: AsyncSession, client_id: uuid.UUID) -> Client:
    client = await db.get(Client, client_id)
    if client is None:
        raise AppError(404, "Not found.")
    return client


async def _find_session(db: AsyncSession, session_id: uuid.UUID) -> SessionWithStatus:
    row = (
        await db.execute(
            select(TherapySession, SessionNote.status)
            .join(SessionNote, SessionNote.therapy_session_id == TherapySession.id)
            .where(TherapySession.id == session_id)
        )
    ).first()
    if row is None:
        raise AppError(404, "Not found.")
    session, status = row
    return SessionWithStatus(session, status)


async def _find_note(db: AsyncSession, session_id: uuid.UUID) -> tuple[TherapySession, SessionNote]:
    row = (
        await db.execute(
            select(TherapySession, SessionNote)
            .join(SessionNote, SessionNote.therapy_session_id == TherapySession.id)
            .where(TherapySession.id == session_id)
        )
    ).first()
    if row is None:
        raise AppError(404, "Not found.")
    session, note = row
    return session, note


async def _with_addenda(db: AsyncSession, note: SessionNote) -> NoteWithAddenda:
    query = (
        select(NoteAddendum)
        .where(NoteAddendum.session_note_id == note.id)
        .order_by(NoteAddendum.created_at, NoteAddendum.id)
    )
    return NoteWithAddenda(note, (await db.scalars(query)).all())


async def list_sessions(
    db: AsyncSession, user: User, client_id: uuid.UUID, *, page: int = 1, page_size: int = 25
) -> tuple[list[SessionWithStatus], int]:
    require(user, Permission.CLINICAL_READ)
    await _find_client(db, client_id)
    where = TherapySession.client_id == client_id
    total = await db.scalar(select(func.count()).select_from(TherapySession).where(where))
    rows = await db.execute(
        select(TherapySession, SessionNote.status)
        .join(SessionNote, SessionNote.therapy_session_id == TherapySession.id)
        .where(where)
        .order_by(TherapySession.starts_at.desc(), TherapySession.session_number.desc())
        .limit(page_size)
        .offset((page - 1) * page_size)
    )
    return [SessionWithStatus(session, status) for session, status in rows], total or 0


async def create_session(
    db: AsyncSession,
    user: User,
    client_id: uuid.UUID,
    data: SessionCreate,
    request: RequestInfo,
) -> SessionWithStatus:
    require(user, Permission.CLINICAL_WRITE)
    client = await _find_client(db, client_id)
    if client.status == ClientStatus.CLOSED:
        raise AppError(409, "Reopen the file before adding a session.")
    # Writing first locks until the commit, so two requests cannot take the same number.
    await db.execute(
        update(Client).where(Client.id == client_id).values(updated_at=Client.updated_at)
    )
    highest = await db.scalar(
        select(func.max(TherapySession.session_number)).where(TherapySession.client_id == client_id)
    )
    session = TherapySession(
        **data.model_dump(), client_id=client_id, session_number=(highest or 0) + 1
    )
    db.add(session)
    await db.flush()
    db.add(SessionNote(therapy_session_id=session.id))
    await _log(
        db, AuditAction.SESSION_CREATED, user, request, client_id, "therapy_session", session.id
    )
    await db.commit()
    return SessionWithStatus(session, NoteStatus.DRAFT)


async def get_session(db: AsyncSession, user: User, session_id: uuid.UUID) -> SessionWithStatus:
    require(user, Permission.CLINICAL_READ)
    return await _find_session(db, session_id)


async def update_session(
    db: AsyncSession,
    user: User,
    session_id: uuid.UUID,
    data: SessionUpdate,
    request: RequestInfo,
) -> SessionWithStatus:
    require(user, Permission.CLINICAL_WRITE)
    found = await _find_session(db, session_id)
    session = found.session
    changed = []
    for name, value in data.model_dump(exclude_unset=True).items():
        if getattr(session, name) != value:
            setattr(session, name, value)
            changed.append(name)
    if changed:
        await _log(
            db,
            AuditAction.SESSION_UPDATED,
            user,
            request,
            session.client_id,
            "therapy_session",
            session.id,
            field_names(changed),
        )
        await db.commit()
    return found


async def view_note(
    db: AsyncSession, user: User, session_id: uuid.UUID, request: RequestInfo
) -> NoteWithAddenda:
    require(user, Permission.CLINICAL_READ)
    session, note = await _find_note(db, session_id)
    result = await _with_addenda(db, note)
    await _log(
        db, AuditAction.NOTE_VIEWED, user, request, session.client_id, "session_note", note.id
    )
    await db.commit()
    return result


async def _change_draft(
    db: AsyncSession, note: SessionNote, version: int, values: dict[str, Any]
) -> None:
    """One statement that applies only to the draft the caller saw."""
    if note.status == NoteStatus.SIGNED:
        raise AppError(409, SIGNED)
    result = await db.execute(
        update(SessionNote)
        .where(
            SessionNote.id == note.id,
            SessionNote.version == version,
            SessionNote.status == NoteStatus.DRAFT,
        )
        .values(**values, version=version + 1)
        .execution_options(synchronize_session=False)
    )
    if cast(CursorResult[Any], result).rowcount != 1:
        await db.rollback()
        raise AppError(409, CHANGED_ELSEWHERE)
    await db.refresh(note)


async def save_note(
    db: AsyncSession, user: User, session_id: uuid.UUID, data: NoteSave, request: RequestInfo
) -> NoteWithAddenda:
    require(user, Permission.CLINICAL_WRITE)
    session, note = await _find_note(db, session_id)
    client_id = session.client_id
    await _change_draft(db, note, data.version, data.model_dump(exclude={"version"}))
    await _log(db, AuditAction.NOTE_UPDATED, user, request, client_id, "session_note", note.id)
    await db.commit()
    return NoteWithAddenda(note, [])


async def sign_note(
    db: AsyncSession, user: User, session_id: uuid.UUID, version: int, request: RequestInfo
) -> NoteWithAddenda:
    """Locks the note for good. A risk concern also flags the client's file."""
    require(user, Permission.CLINICAL_WRITE)
    session, note = await _find_note(db, session_id)
    client_id = session.client_id
    signature = {"status": NoteStatus.SIGNED, "signed_at": clock.now(), "signed_by_id": user.id}
    await _change_draft(db, note, version, signature)
    await _log(db, AuditAction.NOTE_SIGNED, user, request, client_id, "session_note", note.id)
    if note.risk_concern:
        client = await _find_client(db, client_id)
        if not client.risk_flag:
            client.risk_flag = True
            await _log(
                db,
                AuditAction.CLIENT_UPDATED,
                user,
                request,
                client_id,
                "client",
                client_id,
                field_names(["risk_flag"]),
            )
    await db.commit()
    return NoteWithAddenda(note, [])


async def add_addendum(
    db: AsyncSession, user: User, session_id: uuid.UUID, body: str, request: RequestInfo
) -> NoteAddendum:
    require(user, Permission.CLINICAL_WRITE)
    session, note = await _find_note(db, session_id)
    if note.status != NoteStatus.SIGNED:
        raise AppError(409, "Only a signed note takes an addendum. Edit the draft instead.")
    addendum = NoteAddendum(session_note_id=note.id, body=body, created_by_id=user.id)
    db.add(addendum)
    await db.flush()
    await _log(
        db,
        AuditAction.ADDENDUM_CREATED,
        user,
        request,
        session.client_id,
        "note_addendum",
        addendum.id,
    )
    await db.commit()
    return addendum
