"""Creating and disabling accounts. Used by the command line, and by admin screens later.

These functions do not check who is asking: callers must (the command line is already trusted).
"""

import uuid

from sqlalchemy import delete, select
from sqlalchemy.ext.asyncio import AsyncSession

from app.audit.models import AuditAction
from app.audit.service import RequestInfo, record
from app.auth import passwords
from app.auth.models import EMAIL_LENGTH, RecoveryCode, Role, User
from app.auth.service import normalise_email, revoke_all_access


async def _log(
    db: AsyncSession, user: User, request: RequestInfo, actor: uuid.UUID | None, change: str
) -> None:
    created = change == "created"
    await record(
        db,
        action=AuditAction.USER_CREATED if created else AuditAction.USER_UPDATED,
        request=request,
        user_id=actor,
        entity_type="user",
        entity_id=user.id,
        detail={"change": change},
    )


async def get_by_email(db: AsyncSession, email: str) -> User:
    user = await db.scalar(select(User).where(User.email == normalise_email(email)))
    if user is None:
        raise ValueError("No account has that email.")
    return user


async def create_user(
    db: AsyncSession,
    *,
    email: str,
    full_name: str,
    role: Role,
    password: str,
    request: RequestInfo,
    actor: uuid.UUID | None = None,
) -> User:
    email, full_name = normalise_email(email), full_name.strip()
    local, _, domain = email.partition("@")
    if not local or not domain or " " in email or len(email) > EMAIL_LENGTH:
        raise ValueError("That is not a valid email address.")
    if not full_name:
        raise ValueError("A name is required.")
    passwords.check_new_password(password)
    if await db.scalar(select(User.id).where(User.email == email)):
        raise ValueError("An account with that email already exists.")
    user = User(
        email=email,
        full_name=full_name,
        role=role,
        password_hash=await passwords.hash_secret(password),
    )
    db.add(user)
    await db.flush()
    await _log(db, user, request, actor, "created")
    await db.commit()
    return user


async def reset_mfa(
    db: AsyncSession, *, email: str, request: RequestInfo, actor: uuid.UUID | None = None
) -> None:
    """The user sets up an authenticator again at their next sign-in."""
    user = await get_by_email(db, email)
    user.totp_secret = None
    user.totp_last_step = None
    user.mfa_enabled_at = None
    await db.execute(delete(RecoveryCode).where(RecoveryCode.user_id == user.id))
    await revoke_all_access(db, user.id)
    await _log(db, user, request, actor, "mfa_reset")
    await db.commit()


async def disable_user(
    db: AsyncSession, *, email: str, request: RequestInfo, actor: uuid.UUID | None = None
) -> None:
    user = await get_by_email(db, email)
    user.is_active = False
    await revoke_all_access(db, user.id)
    await _log(db, user, request, actor, "disabled")
    await db.commit()
