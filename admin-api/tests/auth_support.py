"""A pretend browser and a controllable clock for the sign-in tests."""

from dataclasses import dataclass
from datetime import UTC, datetime, timedelta
from typing import Any
from urllib.parse import parse_qs, urlsplit

import pyotp
from fastapi import FastAPI
from httpx import ASGITransport, AsyncClient, Response

from app.audit.service import RequestInfo
from app.auth import users
from app.auth.models import Role, User

PASSWORD = "correct-horse-battery"
UMA = "counsellor@example.test"
ADMIN = "admin@example.test"


class Clock:
    def __init__(self) -> None:
        self.value = datetime(2026, 12, 6, 9, 0, tzinfo=UTC)

    def now(self) -> datetime:
        return self.value

    def advance(self, **amount: float) -> None:
        self.value += timedelta(**amount)


class Browser:
    """Keeps cookies and sends the CSRF header the way the web app will."""

    def __init__(self, app: FastAPI, address: str = "127.0.0.1") -> None:
        # https, so that Secure cookies are sent back.
        transport = ASGITransport(app=app, client=(address, 50000))
        self.http = AsyncClient(transport=transport, base_url="https://test")

    def cookie(self, name: str) -> str | None:
        return self.http.cookies.get(name)

    async def get(self, path: str) -> Response:
        return await self.http.get(f"/api{path}")

    async def send(self, method: str, path: str, body: dict[str, Any] | None = None) -> Response:
        headers = {"X-CSRF-Token": self.cookie("phoenix_csrf") or ""}
        return await self.http.request(method, f"/api{path}", json=body, headers=headers)

    async def post(self, path: str, body: dict[str, Any] | None = None) -> Response:
        return await self.send("POST", path, body)

    async def login(self, email: str = UMA, password: str = PASSWORD) -> Response:
        return await self.post("/auth/login", {"email": email, "password": password})


@dataclass
class Account:
    secret: str
    recovery_codes: list[str]


def code_for(secret: str, clock: Clock, offset_steps: int = 0) -> str:
    return pyotp.TOTP(secret).at(int(clock.now().timestamp()) + 30 * offset_steps)


def secret_from(uri: str) -> str:
    return parse_qs(urlsplit(uri).query)["secret"][0]


async def create_account(app: FastAPI, email: str = UMA, role: Role = Role.COUNSELLOR) -> User:
    async with app.state.database.sessions() as db:
        return await users.create_user(
            db,
            email=email,
            full_name="Test Person",
            role=role,
            password=PASSWORD,
            request=RequestInfo(),
        )


async def enrol(browser: Browser, clock: Clock, email: str = UMA) -> Account:
    """First sign-in: password, authenticator setup and confirmation. Ends signed in."""
    assert (await browser.login(email)).status_code == 200
    secret = secret_from((await browser.post("/auth/mfa/setup")).json()["otpauth_uri"])
    response = await browser.post("/auth/mfa/confirm", {"code": code_for(secret, clock)})
    assert response.status_code == 200, response.text
    # The code just used cannot be used again, so move to the next one.
    clock.advance(seconds=30)
    return Account(secret, response.json()["recovery_codes"])


async def sign_in(
    browser: Browser, clock: Clock, account: Account, email: str = UMA, trust: bool = False
) -> None:
    assert (await browser.login(email)).json()["mfa_required"] is True
    body = {"code": code_for(account.secret, clock), "trust_device": trust}
    assert (await browser.post("/auth/mfa/verify", body)).status_code == 204
    clock.advance(seconds=30)
