"""/api/clients. Thin: the rules live in service.py."""

import uuid
from typing import Annotated

from fastapi import APIRouter, Query

from app.auth.dependencies import CurrentUser, Db, Info
from app.clients import schemas, service
from app.clients.models import ClientStatus

router = APIRouter(prefix="/clients", tags=["clients"])


@router.get("")
async def list_clients(
    db: Db,
    user: CurrentUser,
    q: Annotated[str | None, Query(max_length=100)] = None,
    status: ClientStatus | None = None,
    flagged: bool | None = None,
    page: Annotated[int, Query(ge=1, le=100_000)] = 1,
    page_size: Annotated[int, Query(ge=1, le=100)] = 25,
) -> schemas.ClientRowList:
    items, total = await service.list_clients(
        db, user, q=q, status=status, flagged=flagged, page=page, page_size=page_size
    )
    times = await service.session_times(db, user, [item.id for item in items])
    rows = []
    for item in items:
        row = schemas.ClientRow.model_validate(item)
        row.last_session_at, row.next_session_at = times[item.id].last, times[item.id].next
        rows.append(row)
    return schemas.ClientRowList(items=rows, total=total)


@router.post("", status_code=201)
async def create_client(
    body: schemas.ClientCreate, db: Db, user: CurrentUser, info: Info
) -> schemas.ClientOut:
    return schemas.ClientOut.model_validate(await service.create_client(db, user, body, info))


@router.get("/{client_id}")
async def view_client(
    client_id: uuid.UUID, db: Db, user: CurrentUser, info: Info
) -> schemas.ClientOut:
    return schemas.ClientOut.model_validate(await service.view_client(db, user, client_id, info))


@router.patch("/{client_id}")
async def update_client(
    client_id: uuid.UUID, body: schemas.ClientUpdate, db: Db, user: CurrentUser, info: Info
) -> schemas.ClientOut:
    client = await service.update_client(db, user, client_id, body, info)
    return schemas.ClientOut.model_validate(client)


@router.post("/{client_id}/close")
async def close_client(
    client_id: uuid.UUID, body: schemas.CloseIn, db: Db, user: CurrentUser, info: Info
) -> schemas.ClientOut:
    client = await service.close_client(db, user, client_id, body.reason, info)
    return schemas.ClientOut.model_validate(client)


@router.post("/{client_id}/reopen")
async def reopen_client(
    client_id: uuid.UUID, db: Db, user: CurrentUser, info: Info
) -> schemas.ClientOut:
    return schemas.ClientOut.model_validate(await service.reopen_client(db, user, client_id, info))


@router.delete("/{client_id}", status_code=204)
async def delete_client(client_id: uuid.UUID, db: Db, user: CurrentUser, info: Info) -> None:
    await service.delete_client(db, user, client_id, info)
