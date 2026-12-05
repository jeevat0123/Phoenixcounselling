"""Lockouts after repeated failed sign-in attempts, by email and by address."""

from collections.abc import Sequence
from datetime import datetime, timedelta

from sqlalchemy import ColumnElement, select
from sqlalchemy.ext.asyncio import AsyncSession

from app.audit.models import IP_LENGTH
from app.audit.service import RequestInfo
from app.auth.models import LoginAttempt, LoginStep
from app.core import clock
from app.core.errors import AppError

WINDOW = timedelta(minutes=15)
LOCK = timedelta(minutes=15)
EMAIL_LIMIT = 5
IP_LIMIT = 20


def is_locked(failures: Sequence[datetime], limit: int, now: datetime) -> bool:
    """Locked for LOCK after any `limit` failures that fell within one WINDOW."""
    ordered = sorted(failures)
    return any(
        ordered[i] - ordered[i - limit + 1] <= WINDOW and now - ordered[i] < LOCK
        for i in range(limit - 1, len(ordered))
    )


async def _failures(
    db: AsyncSession, match: ColumnElement[bool], attempt: LoginAttempt
) -> Sequence[datetime]:
    query = select(LoginAttempt.at).where(
        match,
        LoginAttempt.id != attempt.id,
        LoginAttempt.succeeded.is_(False),
        LoginAttempt.at > attempt.at - WINDOW - LOCK,
    )
    return (await db.scalars(query)).all()


async def start_attempt(
    db: AsyncSession, email: str, request: RequestInfo, step: LoginStep
) -> LoginAttempt:
    """Count the attempt as failed before checking the secret, then raise if locked.

    Saving first means that requests sent in parallel see each other and cannot slip past
    the limit. Call `attempt.succeeded = True` and commit once the secret proves correct.
    """
    attempt = LoginAttempt(
        email=email, ip=(request.ip or "unknown")[:IP_LENGTH], step=step, at=clock.now()
    )
    db.add(attempt)
    await db.commit()
    by_email = await _failures(db, LoginAttempt.email == email, attempt)
    by_ip = await _failures(db, LoginAttempt.ip == attempt.ip, attempt)
    if is_locked(by_email, EMAIL_LIMIT, attempt.at) or is_locked(by_ip, IP_LIMIT, attempt.at):
        # A refused attempt is not counted, so that a lock ends on time.
        await db.delete(attempt)
        await db.commit()
        raise AppError(429, "Too many attempts. Try again later.")
    return attempt
