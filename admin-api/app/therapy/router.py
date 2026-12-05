"""Sessions and notes. Thin: the rules live in service.py."""

import uuid
from typing import Annotated

from fastapi import APIRouter, Query

from app.auth.dependencies import CurrentUser, Db, Info
from app.therapy import schemas, service

router = APIRouter(tags=["therapy sessions"])


def _session(found: service.SessionWithStatus) -> schemas.SessionOut:
    session = found.session
    return schemas.SessionOut.model_validate(
        {
            **{name: getattr(session, name, None) for name in schemas.SessionOut.model_fields},
            "note_status": found.note_status,
        }
    )


def _note(found: service.NoteWithAddenda) -> schemas.NoteOut:
    note = schemas.NoteOut.model_validate(found.note)
    note.addenda = [schemas.AddendumOut.model_validate(item) for item in found.addenda]
    return note


@router.get("/clients/{client_id}/sessions")
async def list_sessions(
    client_id: uuid.UUID,
    db: Db,
    user: CurrentUser,
    page: Annotated[int, Query(ge=1, le=100_000)] = 1,
    page_size: Annotated[int, Query(ge=1, le=100)] = 25,
) -> schemas.SessionList:
    items, total = await service.list_sessions(db, user, client_id, page=page, page_size=page_size)
    return schemas.SessionList(items=[_session(item) for item in items], total=total)


@router.post("/clients/{client_id}/sessions", status_code=201)
async def create_session(
    client_id: uuid.UUID, body: schemas.SessionCreate, db: Db, user: CurrentUser, info: Info
) -> schemas.SessionOut:
    return _session(await service.create_session(db, user, client_id, body, info))


@router.get("/sessions/{session_id}")
async def get_session(session_id: uuid.UUID, db: Db, user: CurrentUser) -> schemas.SessionOut:
    return _session(await service.get_session(db, user, session_id))


@router.patch("/sessions/{session_id}")
async def update_session(
    session_id: uuid.UUID, body: schemas.SessionUpdate, db: Db, user: CurrentUser, info: Info
) -> schemas.SessionOut:
    return _session(await service.update_session(db, user, session_id, body, info))


@router.get("/sessions/{session_id}/note")
async def view_note(
    session_id: uuid.UUID, db: Db, user: CurrentUser, info: Info
) -> schemas.NoteOut:
    return _note(await service.view_note(db, user, session_id, info))


@router.put("/sessions/{session_id}/note")
async def save_note(
    session_id: uuid.UUID, body: schemas.NoteSave, db: Db, user: CurrentUser, info: Info
) -> schemas.NoteOut:
    return _note(await service.save_note(db, user, session_id, body, info))


@router.post("/sessions/{session_id}/note/sign")
async def sign_note(
    session_id: uuid.UUID, body: schemas.SignIn, db: Db, user: CurrentUser, info: Info
) -> schemas.NoteOut:
    return _note(await service.sign_note(db, user, session_id, body.version, info))


@router.post("/sessions/{session_id}/note/addenda", status_code=201)
async def add_addendum(
    session_id: uuid.UUID, body: schemas.AddendumIn, db: Db, user: CurrentUser, info: Info
) -> schemas.AddendumOut:
    addendum = await service.add_addendum(db, user, session_id, body.body, info)
    return schemas.AddendumOut.model_validate(addendum)
