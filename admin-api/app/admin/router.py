"""/api/admin/users. Thin: the rules live in service.py."""

import uuid
from typing import Annotated

from fastapi import APIRouter, Query

from app.admin import schemas, service
from app.auth.dependencies import CurrentUser, Db, Info

router = APIRouter(prefix="/admin/users", tags=["admin"])


@router.get("")
async def list_users(
    db: Db,
    user: CurrentUser,
    page: Annotated[int, Query(ge=1, le=100_000)] = 1,
    page_size: Annotated[int, Query(ge=1, le=100)] = 50,
) -> schemas.UserList:
    items, total = await service.list_users(db, user, page=page, page_size=page_size)
    return schemas.UserList(
        items=[schemas.UserOut.model_validate(item) for item in items], total=total
    )


@router.post("", status_code=201)
async def create_user(
    body: schemas.UserCreate, db: Db, user: CurrentUser, info: Info
) -> schemas.UserCreated:
    created, password = await service.create_user(db, user, body, info)
    return schemas.UserCreated(
        user=schemas.UserOut.model_validate(created), temporary_password=password
    )


@router.patch("/{user_id}")
async def update_user(
    user_id: uuid.UUID, body: schemas.UserUpdate, db: Db, user: CurrentUser, info: Info
) -> schemas.UserOut:
    return schemas.UserOut.model_validate(await service.update_user(db, user, user_id, body, info))
