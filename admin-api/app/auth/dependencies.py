"""What routes depend on to know who is asking. Every non-public route must use one of these."""

import hmac
from collections.abc import Callable
from typing import Annotated

from fastapi import Depends, Request
from sqlalchemy.ext.asyncio import AsyncSession

from app.audit.service import RequestInfo
from app.auth import service
from app.auth.cookies import CSRF_COOKIE, SESSION_COOKIE
from app.auth.models import SessionState, User
from app.auth.permissions import Permission, require
from app.core.config import Settings
from app.core.database import get_session
from app.core.errors import AppError

CSRF_HEADER = "X-CSRF-Token"
SAFE_METHODS = frozenset({"GET", "HEAD", "OPTIONS"})
# Signing in cannot carry a token: it is what creates one.
CSRF_EXEMPT_PATHS = frozenset({"/api/auth/login"})


def check_csrf(request: Request) -> None:
    if request.method in SAFE_METHODS or request.url.path in CSRF_EXEMPT_PATHS:
        return
    cookie = request.cookies.get(CSRF_COOKIE, "")
    header = request.headers.get(CSRF_HEADER, "")
    if not cookie or not hmac.compare_digest(cookie.encode(), header.encode()):
        raise AppError(403, "Request refused. Reload the page and try again.")


def get_settings(request: Request) -> Settings:
    settings: Settings = request.app.state.settings
    return settings


Db = Annotated[AsyncSession, Depends(get_session)]
AppSettings = Annotated[Settings, Depends(get_settings)]
Info = Annotated[RequestInfo, Depends(RequestInfo.from_request)]


async def current_session(request: Request, db: Db, settings: AppSettings) -> service.SignedIn:
    """Any live session, including one still waiting for a code. For the MFA endpoints only."""
    token = request.cookies.get(SESSION_COOKIE)
    signed_in = await service.resolve_session(db, settings, token) if token else None
    if signed_in is None:
        raise AppError(401, "Sign in required.")
    return signed_in


AnySession = Annotated[service.SignedIn, Depends(current_session)]


def active_session(signed_in: AnySession) -> service.SignedIn:
    if signed_in.session.state != SessionState.ACTIVE:
        raise AppError(401, "Sign in required.")
    return signed_in


ActiveSession = Annotated[service.SignedIn, Depends(active_session)]


def current_user(signed_in: ActiveSession) -> User:
    """A fully signed-in user. Someone with a temporary password may only change it first."""
    if signed_in.user.must_change_password:
        raise AppError(403, "Change your temporary password first.")
    return signed_in.user


CurrentUser = Annotated[User, Depends(current_user)]


def requires(permission: Permission) -> Callable[[User], User]:
    """For routes. Services still call require() themselves."""

    def dependency(user: CurrentUser) -> User:
        require(user, permission)
        return user

    return dependency
