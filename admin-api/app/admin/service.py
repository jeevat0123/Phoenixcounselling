"""Account management by the admin."""

import secrets
import uuid
from collections.abc import Sequence

from sqlalchemy import func, select
from sqlalchemy.ext.asyncio import AsyncSession

from app.admin.schemas import UserCreate, UserUpdate
from app.audit.service import RequestInfo
from app.auth import users
from app.auth.models import User
from app.auth.permissions import Permission, require
from app.core.errors import AppError

TEMPORARY_PASSWORD_BYTES = 12


async def list_users(
    db: AsyncSession, actor: User, *, page: int = 1, page_size: int = 50
) -> tuple[Sequence[User], int]:
    require(actor, Permission.MANAGE_USERS)
    total = await db.scalar(select(func.count()).select_from(User))
    query = select(User).order_by(func.lower(User.full_name), User.email)
    found = await db.scalars(query.limit(page_size).offset((page - 1) * page_size))
    return found.all(), total or 0


async def create_user(
    db: AsyncSession, actor: User, data: UserCreate, request: RequestInfo
) -> tuple[User, str]:
    """The temporary password is returned once and must be changed at the first sign-in."""
    require(actor, Permission.MANAGE_USERS)
    password = secrets.token_urlsafe(TEMPORARY_PASSWORD_BYTES)
    try:
        user = await users.create_user(
            db,
            email=data.email,
            full_name=data.full_name,
            role=data.role,
            password=password,
            request=request,
            actor=actor.id,
            temporary=True,
        )
    except ValueError as error:
        raise AppError(400, str(error)) from None
    return user, password


async def update_user(
    db: AsyncSession,
    actor: User,
    user_id: uuid.UUID,
    data: UserUpdate,
    request: RequestInfo,
) -> User:
    require(actor, Permission.MANAGE_USERS)
    user = await db.get(User, user_id)
    if user is None:
        raise AppError(404, "Not found.")
    # Stops the only admin from locking everyone out. The command line can still do it.
    if user.id == actor.id:
        raise AppError(409, "Your own account cannot be changed here.")
    if data.role is not None and data.role != user.role:
        await users.change_role(db, user, data.role, request, actor.id)
    if data.is_active is False and user.is_active:
        await users.disable(db, user, request, actor.id)
    if data.is_active is True and not user.is_active:
        await users.enable(db, user, request, actor.id)
    if data.reset_mfa:
        await users.remove_mfa(db, user, request, actor.id)
    await db.commit()
    return user
