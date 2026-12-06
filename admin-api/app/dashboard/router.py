"""The Today screen and the search box."""

from typing import Annotated

from fastapi import APIRouter, Query

from app.auth.dependencies import CurrentUser, Db
from app.clients import schemas as client_schemas
from app.clients import service as clients
from app.dashboard import schemas, service

router = APIRouter(tags=["dashboard"])


@router.get("/dashboard/today")
async def today(db: Db, user: CurrentUser) -> schemas.Today:
    return await service.today(db, user)


@router.get("/search")
async def search(
    db: Db,
    user: CurrentUser,
    q: Annotated[str, Query(min_length=1, max_length=100, pattern=r"\S")],
    page: Annotated[int, Query(ge=1, le=100_000)] = 1,
    page_size: Annotated[int, Query(ge=1, le=100)] = 10,
) -> client_schemas.ClientList:
    items, total = await clients.list_clients(db, user, q=q, page=page, page_size=page_size)
    return client_schemas.ClientList(
        items=[client_schemas.ClientSummary.model_validate(item) for item in items], total=total
    )
