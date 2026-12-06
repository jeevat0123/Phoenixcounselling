"""Signing in and out, sessions, authenticator setup, trusted devices and password changes."""

import hashlib
import secrets
import uuid
from collections.abc import Sequence
from dataclasses import dataclass
from datetime import timedelta
from typing import Any, cast

from sqlalchemy import CursorResult, delete, func, or_, select, update
from sqlalchemy.ext.asyncio import AsyncSession

from app.audit.models import USER_AGENT_LENGTH, AuditAction
from app.audit.service import RequestInfo, record
from app.auth import passwords, ratelimit, totp
from app.auth.models import AuthSession, LoginStep, RecoveryCode, SessionState, TrustedDevice, User
from app.core import clock
from app.core.config import Settings
from app.core.errors import AppError

PENDING_LIFETIME = timedelta(minutes=5)
DEVICE_LIFETIME = timedelta(days=30)
TOKEN_BYTES = 32

BAD_LOGIN = "Email or password is incorrect."
BAD_CODE = "That code is not valid."


@dataclass(frozen=True)
class IssuedSession:
    """A new session. The tokens exist only here and in the browser's cookies."""

    token: str
    csrf_token: str
    state: SessionState


@dataclass(frozen=True)
class LoginResult:
    session: IssuedSession
    mfa_setup_required: bool


@dataclass(frozen=True)
class SignedIn:
    user: User
    session: AuthSession


def hash_token(token: str) -> str:
    return hashlib.sha256(token.encode()).hexdigest()


def normalise_email(email: str) -> str:
    return email.strip().lower()


async def _audit(
    db: AsyncSession,
    action: AuditAction,
    request: RequestInfo,
    user: User | None,
    **detail: str,
) -> None:
    user_id = user.id if user else None
    await record(
        db,
        action=action,
        request=request,
        user_id=user_id,
        entity_type="user" if user_id else None,
        entity_id=user_id,
        detail=detail,
    )


def _open_session(
    db: AsyncSession,
    settings: Settings,
    user: User,
    request: RequestInfo,
    state: SessionState,
) -> IssuedSession:
    now = clock.now()
    token = secrets.token_urlsafe(TOKEN_BYTES)
    lifetime = (
        PENDING_LIFETIME
        if state is SessionState.MFA_PENDING
        else timedelta(hours=settings.session_max_hours)
    )
    db.add(
        AuthSession(
            user_id=user.id,
            token_hash=hash_token(token),
            state=state,
            created_at=now,
            last_seen_at=now,
            expires_at=now + lifetime,
            ip=request.ip,
            user_agent=(request.user_agent or "")[:USER_AGENT_LENGTH] or None,
        )
    )
    if state is SessionState.ACTIVE:
        user.last_login_at = now
    return IssuedSession(token, secrets.token_urlsafe(TOKEN_BYTES), state)


async def _revoke_token(db: AsyncSession, token: str | None) -> None:
    if token:
        await db.execute(
            update(AuthSession)
            .where(AuthSession.token_hash == hash_token(token), AuthSession.revoked_at.is_(None))
            .values(revoked_at=clock.now())
        )


async def revoke_all_access(db: AsyncSession, user_id: uuid.UUID) -> None:
    """End every session and forget every trusted device. The caller commits."""
    now = clock.now()
    for model in (AuthSession, TrustedDevice):
        await db.execute(
            update(model)
            .where(model.user_id == user_id, model.revoked_at.is_(None))
            .values(revoked_at=now)
        )


async def _trusted_device(db: AsyncSession, user: User, token: str | None) -> TrustedDevice | None:
    if not token:
        return None
    return await db.scalar(
        select(TrustedDevice).where(
            TrustedDevice.token_hash == hash_token(token),
            TrustedDevice.user_id == user.id,
            TrustedDevice.revoked_at.is_(None),
            TrustedDevice.expires_at > clock.now(),
        )
    )


async def login(
    db: AsyncSession,
    settings: Settings,
    *,
    email: str,
    password: str,
    request: RequestInfo,
    old_token: str | None = None,
    device_token: str | None = None,
) -> LoginResult:
    email = normalise_email(email)
    attempt = await ratelimit.start_attempt(db, email, request, LoginStep.PASSWORD)
    user = await db.scalar(select(User).where(User.email == email))
    if user is None:
        await passwords.waste_time_like_a_check(password)
        correct = False
    else:
        correct = await passwords.verify_secret(user.password_hash, password)
    if user is None or not correct or not user.is_active:
        await _audit(db, AuditAction.LOGIN_FAILED, request, user, step=LoginStep.PASSWORD)
        await db.commit()
        raise AppError(401, BAD_LOGIN)

    attempt.succeeded = True
    if passwords.needs_rehash(user.password_hash):
        user.password_hash = await passwords.hash_secret(password)
    await _revoke_token(db, old_token)

    device = await _trusted_device(db, user, device_token) if user.mfa_enabled else None
    if device is not None:
        device.last_used_at = clock.now()
        issued = _open_session(db, settings, user, request, SessionState.ACTIVE)
        await _audit(db, AuditAction.LOGIN_SUCCEEDED, request, user, method="trusted_device")
    else:
        issued = _open_session(db, settings, user, request, SessionState.MFA_PENDING)
    await db.commit()
    return LoginResult(issued, mfa_setup_required=not user.mfa_enabled)


async def resolve_session(db: AsyncSession, settings: Settings, token: str) -> SignedIn | None:
    """The user behind a session cookie, if the session is still good. Counts as activity."""
    now = clock.now()
    row = (
        await db.execute(
            select(AuthSession, User)
            .join(User, User.id == AuthSession.user_id)
            .where(
                AuthSession.token_hash == hash_token(token),
                AuthSession.revoked_at.is_(None),
                AuthSession.expires_at > now,
                AuthSession.last_seen_at > now - timedelta(minutes=settings.session_idle_minutes),
                User.is_active.is_(True),
            )
        )
    ).first()
    if row is None:
        return None
    session, user = row
    session.last_seen_at = now
    await db.commit()
    return SignedIn(user, session)


async def logout(db: AsyncSession, signed_in: SignedIn, request: RequestInfo) -> None:
    signed_in.session.revoked_at = clock.now()
    await _audit(db, AuditAction.LOGOUT, request, signed_in.user)
    await db.commit()


async def _use_totp(db: AsyncSession, user: User, code: str) -> bool:
    if user.totp_secret is None:
        return False
    step = totp.matching_step(user.totp_secret, code, clock.now())
    if step is None:
        return False
    # One statement, so that the same code sent twice at once is accepted only once.
    result = await db.execute(
        update(User)
        .where(User.id == user.id, or_(User.totp_last_step.is_(None), User.totp_last_step < step))
        .values(totp_last_step=step)
    )
    return cast(CursorResult[Any], result).rowcount == 1


async def _use_recovery_code(db: AsyncSession, user: User, code: str) -> bool:
    code = totp.normalise_recovery_code(code)
    if len(code) != totp.RECOVERY_CODE_LENGTH:
        return False
    unused = await db.scalars(
        select(RecoveryCode).where(RecoveryCode.user_id == user.id, RecoveryCode.used_at.is_(None))
    )
    for candidate in unused.all():
        if await passwords.verify_secret(candidate.code_hash, code):
            result = await db.execute(
                update(RecoveryCode)
                .where(RecoveryCode.id == candidate.id, RecoveryCode.used_at.is_(None))
                .values(used_at=clock.now())
            )
            return cast(CursorResult[Any], result).rowcount == 1
    return False


async def verify_mfa(
    db: AsyncSession,
    settings: Settings,
    signed_in: SignedIn,
    *,
    code: str,
    trust_device: bool,
    request: RequestInfo,
) -> tuple[IssuedSession, str | None]:
    """Finish signing in. Returns the new session and, if asked for, a trusted device token."""
    user = signed_in.user
    if signed_in.session.state != SessionState.MFA_PENDING or not user.mfa_enabled:
        raise AppError(409, "A code is not expected now.")
    attempt = await ratelimit.start_attempt(db, user.email, request, LoginStep.MFA)
    code = code.strip()
    if totp.looks_like_totp(code):
        method = "totp"
        correct = await _use_totp(db, user, code)
    else:
        method = "recovery_code"
        correct = await _use_recovery_code(db, user, code)
    if not correct:
        await _audit(db, AuditAction.LOGIN_FAILED, request, user, step=LoginStep.MFA)
        await db.commit()
        raise AppError(401, BAD_CODE)

    attempt.succeeded = True
    signed_in.session.revoked_at = clock.now()
    issued = _open_session(db, settings, user, request, SessionState.ACTIVE)
    device_token = None
    if trust_device:
        device_token = secrets.token_urlsafe(TOKEN_BYTES)
        now = clock.now()
        db.add(
            TrustedDevice(
                user_id=user.id,
                token_hash=hash_token(device_token),
                label=(request.user_agent or "Unknown device")[:USER_AGENT_LENGTH],
                last_used_at=now,
                expires_at=now + DEVICE_LIFETIME,
            )
        )
        await _audit(db, AuditAction.MFA_CHANGED, request, user, change="device_trusted")
    await _audit(db, AuditAction.LOGIN_SUCCEEDED, request, user, method=method)
    await db.commit()
    return issued, device_token


def _require_not_enrolled(user: User) -> None:
    # Otherwise someone holding only the password could replace the authenticator.
    if user.mfa_enabled:
        raise AppError(409, "An authenticator is already set up.")


async def start_mfa_setup(db: AsyncSession, signed_in: SignedIn) -> str:
    user = signed_in.user
    _require_not_enrolled(user)
    secret = totp.new_secret()
    user.totp_secret = secret
    user.totp_last_step = None
    await db.commit()
    return totp.provisioning_uri(secret, user.email)


async def confirm_mfa_setup(
    db: AsyncSession,
    settings: Settings,
    signed_in: SignedIn,
    *,
    code: str,
    request: RequestInfo,
) -> tuple[IssuedSession, list[str]]:
    user = signed_in.user
    _require_not_enrolled(user)
    if user.totp_secret is None:
        raise AppError(409, "Start the setup first.")
    attempt = await ratelimit.start_attempt(db, user.email, request, LoginStep.MFA)
    if not await _use_totp(db, user, code.strip()):
        await _audit(db, AuditAction.LOGIN_FAILED, request, user, step=LoginStep.MFA)
        await db.commit()
        raise AppError(401, BAD_CODE)

    attempt.succeeded = True
    user.mfa_enabled_at = clock.now()
    codes = totp.new_recovery_codes()
    await db.execute(delete(RecoveryCode).where(RecoveryCode.user_id == user.id))
    for plain in codes:
        hashed = await passwords.hash_secret(totp.normalise_recovery_code(plain))
        db.add(RecoveryCode(user_id=user.id, code_hash=hashed))
    signed_in.session.revoked_at = clock.now()
    issued = _open_session(db, settings, user, request, SessionState.ACTIVE)
    await _audit(db, AuditAction.MFA_CHANGED, request, user, change="enrolled")
    await _audit(db, AuditAction.LOGIN_SUCCEEDED, request, user, method="totp")
    await db.commit()
    return issued, codes


async def recovery_codes_left(db: AsyncSession, user: User) -> int:
    query = select(func.count()).where(
        RecoveryCode.user_id == user.id, RecoveryCode.used_at.is_(None)
    )
    return (await db.scalar(query)) or 0


async def list_devices(db: AsyncSession, user: User) -> Sequence[TrustedDevice]:
    query = (
        select(TrustedDevice)
        .where(
            TrustedDevice.user_id == user.id,
            TrustedDevice.revoked_at.is_(None),
            TrustedDevice.expires_at > clock.now(),
        )
        .order_by(TrustedDevice.last_used_at.desc())
    )
    return (await db.scalars(query)).all()


async def revoke_device(
    db: AsyncSession, user: User, device_id: uuid.UUID, request: RequestInfo
) -> None:
    device = await db.get(TrustedDevice, device_id)
    if device is None or device.user_id != user.id or device.revoked_at is not None:
        raise AppError(404, "Not found.")
    device.revoked_at = clock.now()
    await _audit(db, AuditAction.MFA_CHANGED, request, user, change="device_revoked")
    await db.commit()


async def change_password(
    db: AsyncSession,
    settings: Settings,
    signed_in: SignedIn,
    *,
    current: str,
    new: str,
    request: RequestInfo,
) -> IssuedSession:
    """Signs out everywhere else, forgets trusted devices and starts a fresh session."""
    user = signed_in.user
    attempt = await ratelimit.start_attempt(db, user.email, request, LoginStep.PASSWORD)
    if not await passwords.verify_secret(user.password_hash, current):
        await db.commit()
        raise AppError(400, "The current password is incorrect.")
    attempt.succeeded = True
    try:
        passwords.check_new_password(new)
        if new == current:
            raise ValueError("The new password must be different.")
    except ValueError as error:
        await db.commit()
        raise AppError(400, str(error)) from None
    user.password_hash = await passwords.hash_secret(new)
    user.must_change_password = False
    await revoke_all_access(db, user.id)
    issued = _open_session(db, settings, user, request, SessionState.ACTIVE)
    await _audit(db, AuditAction.PASSWORD_CHANGED, request, user)
    await db.commit()
    return issued
