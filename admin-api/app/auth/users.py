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
    temporary: bool = False,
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
        must_change_password=temporary,
    )
    db.add(user)
    await db.flush()
    await _log(db, user, request, actor, "created")
    await db.commit()
    return user


# The functions below change one account and leave the commit to the caller.


async def remove_mfa(
    db: AsyncSession, user: User, request: RequestInfo, actor: uuid.UUID | None = None
) -> None:
    """The user sets up an authenticator again at their next sign-in."""
    user.totp_secret = None
    user.totp_last_step = None
    user.mfa_enabled_at = None
    await db.execute(delete(RecoveryCode).where(RecoveryCode.user_id == user.id))
    await revoke_all_access(db, user.id)
    await _log(db, user, request, actor, "mfa_reset")


async def disable(
    db: AsyncSession, user: User, request: RequestInfo, actor: uuid.UUID | None = None
) -> None:
    user.is_active = False
    await revoke_all_access(db, user.id)
    await _log(db, user, request, actor, "disabled")


async def enable(
    db: AsyncSession, user: User, request: RequestInfo, actor: uuid.UUID | None = None
) -> None:
    user.is_active = True
    await _log(db, user, request, actor, "enabled")


async def change_role(
    db: AsyncSession,
    user: User,
    role: Role,
    request: RequestInfo,
    actor: uuid.UUID | None = None,
) -> None:
    user.role = role
    await _log(db, user, request, actor, f"role_{role}")


async def reset_mfa(db: AsyncSession, *, email: str, request: RequestInfo) -> None:
    await remove_mfa(db, await get_by_email(db, email), request)
    await db.commit()


async def reset_password(
    db: AsyncSession, *, email: str, password: str, request: RequestInfo, temporary: bool = False
) -> None:
    """For a forgotten password. Signs the account out everywhere; the authenticator stays."""
    passwords.check_new_password(password)
    user = await get_by_email(db, email)
    user.password_hash = await passwords.hash_secret(password)
    user.must_change_password = temporary
    await revoke_all_access(db, user.id)
    await _log(db, user, request, None, "password_reset")
    await db.commit()


async def disable_user(db: AsyncSession, *, email: str, request: RequestInfo) -> None:
    await disable(db, await get_by_email(db, email), request)
    await db.commit()
