"""/api/admin/audit."""

import uuid
from datetime import date, datetime
from typing import Annotated

from fastapi import APIRouter, Query
from pydantic import BaseModel

from app.audit import query
from app.audit.models import AuditAction
from app.auth.dependencies import CurrentUser, Db

router = APIRouter(prefix="/admin/audit", tags=["admin"])

# Kept inside the range that can be turned into a time.
Day = Annotated[date | None, Query(ge=date(2000, 1, 1), le=date(9000, 1, 1))]


class EventOut(BaseModel):
    id: uuid.UUID
    at: datetime
    action: str
    user_id: uuid.UUID | None
    user_name: str | None
    entity_type: str | None
    entity_id: uuid.UUID | None
    client_id: uuid.UUID | None
    client_code: str | None
    client_name: str | None
    ip: str | None
    user_agent: str | None
    detail: dict[str, str | int | bool | None]


class EventList(BaseModel):
    items: list[EventOut]
    total: int


def _out(entry: query.Entry) -> EventOut:
    names = {"user_name", "client_code", "client_name"}
    values = {n: getattr(entry.event, n) for n in EventOut.model_fields if n not in names}
    values.update({n: getattr(entry, n) for n in names})
    return EventOut.model_validate(values)


@router.get("")
async def list_events(
    db: Db,
    user: CurrentUser,
    user_id: uuid.UUID | None = None,
    client_id: uuid.UUID | None = None,
    action: AuditAction | None = None,
    date_from: Day = None,
    date_to: Day = None,
    page: Annotated[int, Query(ge=1, le=100_000)] = 1,
    page_size: Annotated[int, Query(ge=1, le=100)] = 50,
) -> EventList:
    filters = query.Filters(user_id, client_id, action, date_from, date_to)
    items, total = await query.list_events(db, user, filters, page=page, page_size=page_size)
    return EventList(items=[_out(item) for item in items], total=total)
