"""The three cookies: the session, the CSRF token and the trusted device."""

from fastapi import Response

from app.auth.service import DEVICE_LIFETIME, IssuedSession
from app.core.config import Settings

SESSION_COOKIE = "phoenix_session"
CSRF_COOKIE = "phoenix_csrf"
DEVICE_COOKIE = "phoenix_device"


def _set(
    response: Response,
    settings: Settings,
    name: str,
    value: str,
    *,
    http_only: bool,
    max_age: int | None = None,
) -> None:
    response.set_cookie(
        name,
        value,
        max_age=max_age,
        path="/",
        secure=settings.cookie_secure,
        httponly=http_only,
        samesite="strict",
    )


def set_session(response: Response, settings: Settings, issued: IssuedSession) -> None:
    _set(response, settings, SESSION_COOKIE, issued.token, http_only=True)
    # Readable by the page on purpose: it copies the value into the X-CSRF-Token header.
    _set(response, settings, CSRF_COOKIE, issued.csrf_token, http_only=False)


def set_device(response: Response, settings: Settings, token: str) -> None:
    age = int(DEVICE_LIFETIME.total_seconds())
    _set(response, settings, DEVICE_COOKIE, token, http_only=True, max_age=age)


def clear(response: Response, settings: Settings, *names: str) -> None:
    for name in names:
        response.delete_cookie(
            name,
            path="/",
            secure=settings.cookie_secure,
            httponly=name != CSRF_COOKIE,
            samesite="strict",
        )
