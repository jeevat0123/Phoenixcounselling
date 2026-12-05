import asyncio
import re
from collections.abc import AsyncIterator, Callable
from datetime import timedelta
from typing import Annotated

import pytest
from alembic.config import Config
from argon2 import PasswordHasher
from fastapi import Depends, FastAPI
from sqlalchemy import select, text

from app.audit.models import AuditEvent
from app.auth import passwords, ratelimit
from app.auth.dependencies import requires
from app.auth.models import Role, User
from app.auth.permissions import Permission
from app.core import clock as app_clock
from app.main import create_app
from tests.auth_support import (
    ADMIN,
    PASSWORD,
    UMA,
    Browser,
    Clock,
    code_for,
    create_account,
    enrol,
    secret_from,
    sign_in,
)
from tests.conftest import SettingsFactory

pytestmark = pytest.mark.anyio

BrowserFactory = Callable[..., Browser]
WRONG = "wrong-password-here"


@pytest.fixture
def clock(monkeypatch: pytest.MonkeyPatch) -> Clock:
    value = Clock()
    monkeypatch.setattr(app_clock, "now", value.now)
    return value


@pytest.fixture
async def app(alembic_config: Config, make_settings: SettingsFactory) -> AsyncIterator[FastAPI]:
    application = create_app(make_settings())

    @application.get("/api/test/clinical")
    def clinical(
        user: Annotated[User, Depends(requires(Permission.CLINICAL_READ))],
    ) -> str:
        return user.email

    @application.get("/api/test/admin")
    def admin_only(
        user: Annotated[User, Depends(requires(Permission.MANAGE_USERS))],
    ) -> str:
        return user.email

    async with application.router.lifespan_context(application):
        yield application


@pytest.fixture
async def new_browser(app: FastAPI) -> AsyncIterator[BrowserFactory]:
    opened: list[Browser] = []

    def factory(address: str = "127.0.0.1") -> Browser:
        opened.append(Browser(app, address))
        return opened[-1]

    yield factory
    for browser in opened:
        await browser.http.aclose()


@pytest.fixture
async def browser(app: FastAPI, new_browser: BrowserFactory, clock: Clock) -> Browser:
    await create_account(app)
    return new_browser()


async def events(app: FastAPI) -> list[AuditEvent]:
    async with app.state.database.sessions() as db:
        return list((await db.scalars(select(AuditEvent).order_by(AuditEvent.at))).all())


# Passwords


async def test_wrong_password_and_unknown_email_look_the_same(
    browser: Browser, monkeypatch: pytest.MonkeyPatch
) -> None:
    checks: list[str] = []
    real = passwords.verify_secret

    async def counting(stored: str, secret: str) -> bool:
        checks.append(stored[:9])
        return await real(stored, secret)

    monkeypatch.setattr(passwords, "verify_secret", counting)
    wrong = await browser.login(UMA, WRONG)
    unknown = await browser.login("nobody@example.test", WRONG)
    assert wrong.status_code == unknown.status_code == 401
    assert wrong.json() == unknown.json()
    assert "set-cookie" not in wrong.headers and "set-cookie" not in unknown.headers
    # Both did the same hashing work, so timing gives nothing away.
    assert checks == ["$argon2id", "$argon2id"]


async def test_email_is_not_case_sensitive(browser: Browser) -> None:
    assert (await browser.login(f"  {UMA.upper()} ")).status_code == 200


async def test_password_is_rehashed_when_parameters_change(
    app: FastAPI, browser: Browser, monkeypatch: pytest.MonkeyPatch
) -> None:
    monkeypatch.setattr(passwords, "hasher", PasswordHasher(time_cost=2, memory_cost=64))
    assert (await browser.login()).status_code == 200
    async with app.state.database.sessions() as db:
        stored = (await db.scalars(select(User.password_hash))).one()
    assert "t=2" in stored


def test_library_defaults_are_argon2id() -> None:
    assert PasswordHasher().hash("x").startswith("$argon2id$")


@pytest.mark.parametrize("path", ["/auth/login", "/auth/password"])
async def test_extra_or_missing_fields_are_rejected_without_echo(
    app: FastAPI, browser: Browser, clock: Clock, path: str
) -> None:
    await enrol(browser, clock)
    response = await browser.post(path, {"surprise": PASSWORD})
    assert response.status_code == 422
    assert PASSWORD not in response.text


# Cookies


async def test_cookie_flags(browser: Browser, clock: Clock) -> None:
    account = await enrol(browser, clock)
    assert (await browser.login()).status_code == 200
    body = {"code": code_for(account.secret, clock), "trust_device": True}
    response = await browser.post("/auth/mfa/verify", body)
    cookies = {c.split("=")[0]: c.lower() for c in response.headers.get_list("set-cookie")}
    for name in ("phoenix_session", "phoenix_csrf", "phoenix_device"):
        assert "samesite=strict" in cookies[name]
        assert "path=/" in cookies[name]
        assert "secure" in cookies[name]
    assert "httponly" in cookies["phoenix_session"]
    assert "httponly" in cookies["phoenix_device"]
    assert "httponly" not in cookies["phoenix_csrf"]
    assert "max-age" not in cookies["phoenix_session"]
    assert "max-age=2592000" in cookies["phoenix_device"]


async def test_secure_flag_can_be_off_locally(
    alembic_config: Config, make_settings: SettingsFactory
) -> None:
    app = create_app(make_settings(cookie_secure=False))
    async with app.router.lifespan_context(app):
        await create_account(app)
        browser = Browser(app)
        response = await browser.login()
        await browser.http.aclose()
    assert all("secure" not in c.lower() for c in response.headers.get_list("set-cookie"))


# Pending sessions and authenticator setup


async def test_pending_session_reaches_only_the_mfa_endpoints(
    browser: Browser, clock: Clock
) -> None:
    response = await browser.login()
    assert response.json() == {"mfa_required": True, "mfa_setup_required": True}
    for path in ("/auth/me", "/auth/devices", "/test/clinical"):
        assert (await browser.get(path)).status_code == 401
    assert (await browser.post("/auth/logout")).status_code == 401
    change = {"current_password": PASSWORD, "new_password": "another-long-one"}
    assert (await browser.post("/auth/password", change)).status_code == 401
    assert (await browser.post("/auth/mfa/setup")).status_code == 200


async def test_pending_session_expires_after_five_minutes(browser: Browser, clock: Clock) -> None:
    await browser.login()
    clock.advance(minutes=5, seconds=1)
    assert (await browser.post("/auth/mfa/setup")).status_code == 401


async def test_enrolment_signs_in_with_a_new_token(browser: Browser, clock: Clock) -> None:
    await browser.login()
    pending = browser.cookie("phoenix_session")
    uri = (await browser.post("/auth/mfa/setup")).json()["otpauth_uri"]
    assert uri.startswith("otpauth://totp/Phoenix%20Admin:")
    response = await browser.post("/auth/mfa/confirm", {"code": code_for(secret_from(uri), clock)})
    codes = response.json()["recovery_codes"]
    assert len(set(codes)) == 10
    assert browser.cookie("phoenix_session") != pending
    me = (await browser.get("/auth/me")).json()
    assert (me["email"], me["role"], me["mfa_enabled"]) == (UMA, "counsellor", True)
    assert (me["recovery_codes_left"], me["idle_seconds_left"]) == (10, 900)
    assert (await browser.get("/test/clinical")).status_code == 200


async def test_setup_steps_must_happen_in_order(browser: Browser, clock: Clock) -> None:
    await browser.login()
    assert (await browser.post("/auth/mfa/confirm", {"code": "123456"})).status_code == 409
    assert (await browser.post("/auth/mfa/verify", {"code": "123456"})).status_code == 409
    await browser.post("/auth/mfa/setup")
    assert (await browser.post("/auth/mfa/confirm", {"code": "abcdef"})).status_code == 401


async def test_password_alone_cannot_replace_an_authenticator(
    browser: Browser, new_browser: BrowserFactory, clock: Clock
) -> None:
    await enrol(browser, clock)
    thief = new_browser()
    assert (await thief.login()).json()["mfa_setup_required"] is False
    assert (await thief.post("/auth/mfa/setup")).status_code == 409
    assert (await thief.post("/auth/mfa/confirm", {"code": "123456"})).status_code == 409


# Codes


async def test_totp_signs_in_and_cannot_be_replayed(
    browser: Browser, new_browser: BrowserFactory, clock: Clock
) -> None:
    account = await enrol(browser, clock)
    code = code_for(account.secret, clock)
    await browser.login()
    assert (await browser.post("/auth/mfa/verify", {"code": code})).status_code == 204
    assert (await browser.post("/auth/mfa/verify", {"code": code})).status_code == 409
    other = new_browser()
    await other.login()
    assert (await other.post("/auth/mfa/verify", {"code": code})).status_code == 401


@pytest.mark.parametrize(("offset", "status"), [(-2, 401), (-1, 204), (1, 204), (2, 401)])
async def test_totp_allows_one_step_of_clock_drift(
    browser: Browser, clock: Clock, offset: int, status: int
) -> None:
    account = await enrol(browser, clock)
    clock.advance(minutes=2)
    await browser.login()
    code = code_for(account.secret, clock, offset)
    assert (await browser.post("/auth/mfa/verify", {"code": code})).status_code == status


async def test_recovery_code_works_once(browser: Browser, clock: Clock) -> None:
    account = await enrol(browser, clock)
    code = account.recovery_codes[3]
    await browser.login()
    typed = f" {code.upper()} "
    assert (await browser.post("/auth/mfa/verify", {"code": typed})).status_code == 204
    assert (await browser.get("/auth/me")).json()["recovery_codes_left"] == 9
    await browser.login()
    assert (await browser.post("/auth/mfa/verify", {"code": code})).status_code == 401
    assert (await browser.post("/auth/mfa/verify", {"code": "zz"})).status_code == 401


# Lockouts


def test_lock_lasts_from_the_failure_that_triggered_it() -> None:
    start = Clock().now()
    failures = [start] * 4 + [start + timedelta(minutes=14)]
    assert ratelimit.is_locked(failures, 5, start + timedelta(minutes=28))
    assert not ratelimit.is_locked(failures, 5, start + timedelta(minutes=29))
    assert not ratelimit.is_locked(failures[:4], 5, start)
    spread = [start + timedelta(minutes=4 * n) for n in range(5)]
    assert not ratelimit.is_locked(spread, 5, spread[-1])


@pytest.mark.parametrize("email", [UMA, "nobody@example.test"])
async def test_email_locks_after_five_failures(browser: Browser, clock: Clock, email: str) -> None:
    for _ in range(5):
        assert (await browser.login(email, WRONG)).status_code == 401
    assert (await browser.login(email)).status_code == 429
    clock.advance(minutes=14)
    # Refused attempts do not make the lock longer.
    assert (await browser.login(email, WRONG)).status_code == 429
    clock.advance(minutes=1, seconds=1)
    assert (await browser.login(email)).status_code == (200 if email == UMA else 401)


async def test_address_blocks_after_twenty_failures(
    browser: Browser, new_browser: BrowserFactory
) -> None:
    attacker = new_browser("10.0.0.9")
    for number in range(20):
        assert (await attacker.login(f"x{number}@example.test", WRONG)).status_code == 401
    assert (await attacker.login(UMA)).status_code == 429
    assert (await browser.login(UMA)).status_code == 200


async def test_parallel_guesses_cannot_pass_the_limit(
    browser: Browser, new_browser: BrowserFactory
) -> None:
    guesses = [new_browser().login(UMA, WRONG) for _ in range(20)]
    statuses = [r.status_code for r in await asyncio.gather(*guesses)]
    assert statuses.count(401) <= ratelimit.EMAIL_LIMIT
    assert set(statuses) <= {401, 429}


async def test_wrong_codes_lock_the_account_even_with_the_right_password(
    browser: Browser, clock: Clock
) -> None:
    account = await enrol(browser, clock)
    for _ in range(5):
        # A correct password between guesses does not wipe the count.
        assert (await browser.login()).status_code == 200
        assert (await browser.post("/auth/mfa/verify", {"code": "abcdef"})).status_code == 401
    right = {"code": code_for(account.secret, clock)}
    assert (await browser.post("/auth/mfa/verify", right)).status_code == 429
    assert (await browser.login()).status_code == 429


# Sessions


async def test_idle_session_ends_but_activity_keeps_it(browser: Browser, clock: Clock) -> None:
    await enrol(browser, clock)
    for _ in range(3):
        clock.advance(minutes=14)
        assert (await browser.get("/auth/me")).status_code == 200
    clock.advance(minutes=15, seconds=1)
    assert (await browser.get("/auth/me")).status_code == 401


async def test_session_ends_after_twelve_hours_whatever_happens(
    browser: Browser, clock: Clock
) -> None:
    await enrol(browser, clock)
    for _ in range(71):
        clock.advance(minutes=10)
        assert (await browser.get("/auth/me")).status_code == 200
    clock.advance(minutes=10)
    assert (await browser.get("/auth/me")).status_code == 401


async def test_signing_in_again_replaces_the_old_session(
    browser: Browser, new_browser: BrowserFactory, clock: Clock
) -> None:
    account = await enrol(browser, clock)
    old = browser.cookie("phoenix_session")
    assert old
    await sign_in(browser, clock, account)
    replay = new_browser()
    replay.http.cookies.set("phoenix_session", old)
    assert (await replay.get("/auth/me")).status_code == 401


async def test_logout_revokes_the_session(
    browser: Browser, new_browser: BrowserFactory, clock: Clock
) -> None:
    await enrol(browser, clock)
    token = browser.cookie("phoenix_session")
    assert token
    assert (await browser.post("/auth/logout")).status_code == 204
    assert browser.cookie("phoenix_session") is None
    assert browser.cookie("phoenix_csrf") is None
    replay = new_browser()
    replay.http.cookies.set("phoenix_session", token)
    assert (await replay.get("/auth/me")).status_code == 401


@pytest.mark.parametrize(
    ("method", "path"),
    [
        ("POST", "/auth/logout"),
        ("POST", "/auth/password"),
        ("POST", "/auth/mfa/setup"),
        ("POST", "/auth/mfa/confirm"),
        ("POST", "/auth/mfa/verify"),
        ("DELETE", "/auth/devices/00000000-0000-0000-0000-000000000000"),
    ],
)
@pytest.mark.parametrize("header", [None, "", "wrong", "wröng"])
async def test_changes_need_the_csrf_header(
    browser: Browser, clock: Clock, method: str, path: str, header: str | None
) -> None:
    await enrol(browser, clock)
    headers = {} if header is None else {"X-CSRF-Token": header.encode("latin-1")}
    response = await browser.http.request(method, f"/api{path}", headers=headers)
    assert response.status_code == 403
    assert (await browser.get("/auth/me")).status_code == 200


async def test_everything_needs_a_session_unless_listed(app: FastAPI, browser: Browser) -> None:
    """Guards routes added later: a new public route has to be listed here on purpose."""
    public = {"/api/health/live", "/api/health/ready", "/api/auth/login"}
    browser.http.cookies.set("phoenix_csrf", "t")
    paths = app.openapi()["paths"]
    assert len(paths) > len(public)
    for path, operations in paths.items():
        if path in public:
            continue
        url = re.sub(r"\{[^}]+\}", "00000000-0000-0000-0000-000000000000", path)
        for method in operations:
            response = await browser.send(method.upper(), url.removeprefix("/api"), {})
            assert response.status_code == 401, f"{method} {path}"


# Trusted devices


async def test_trusted_device_skips_the_code_but_never_the_password(
    browser: Browser, clock: Clock
) -> None:
    account = await enrol(browser, clock)
    await sign_in(browser, clock, account, trust=True)
    assert (await browser.login(UMA, WRONG)).status_code == 401
    response = await browser.login()
    assert response.json() == {"mfa_required": False, "mfa_setup_required": False}
    assert (await browser.get("/auth/me")).status_code == 200
    clock.advance(days=30)
    assert (await browser.login()).json()["mfa_required"] is True


async def test_trusted_device_belongs_to_one_account(
    app: FastAPI, browser: Browser, new_browser: BrowserFactory, clock: Clock
) -> None:
    await create_account(app, ADMIN, Role.ADMIN)
    uma = await enrol(browser, clock)
    other = new_browser()
    await enrol(other, clock, ADMIN)
    await sign_in(browser, clock, uma, trust=True)
    assert (await browser.login(ADMIN)).json()["mfa_required"] is True


async def test_devices_can_be_listed_and_revoked_by_their_owner_only(
    app: FastAPI, browser: Browser, new_browser: BrowserFactory, clock: Clock
) -> None:
    await create_account(app, ADMIN, Role.ADMIN)
    uma = await enrol(browser, clock)
    await sign_in(browser, clock, uma, trust=True)
    listed = (await browser.get("/auth/devices")).json()
    assert listed["total"] == 1
    assert "token_hash" not in listed["items"][0]
    device = listed["items"][0]["id"]
    other = new_browser()
    await enrol(other, clock, ADMIN)
    assert (await other.send("DELETE", f"/auth/devices/{device}")).status_code == 404
    assert (await browser.send("DELETE", f"/auth/devices/{device}")).status_code == 204
    assert (await browser.send("DELETE", f"/auth/devices/{device}")).status_code == 404
    assert (await browser.login()).json()["mfa_required"] is True


# Password change


async def test_changing_the_password_signs_out_everywhere_else(
    browser: Browser, new_browser: BrowserFactory, clock: Clock
) -> None:
    account = await enrol(browser, clock)
    await sign_in(browser, clock, account, trust=True)
    phone = new_browser()
    await sign_in(phone, clock, account)
    new = "a-brand-new-password"
    bad = {"current_password": WRONG, "new_password": new}
    assert (await browser.post("/auth/password", bad)).status_code == 400
    short = {"current_password": PASSWORD, "new_password": "short"}
    assert (await browser.post("/auth/password", short)).status_code == 400
    good = {"current_password": PASSWORD, "new_password": new}
    assert (await browser.post("/auth/password", good)).status_code == 204
    assert (await browser.get("/auth/me")).status_code == 200
    assert (await phone.get("/auth/me")).status_code == 401
    assert browser.cookie("phoenix_device") is None
    assert (await browser.login(UMA, PASSWORD)).status_code == 401
    assert (await browser.login(UMA, new)).json()["mfa_required"] is True


# Permissions, the access log and what is stored


async def test_only_the_admin_has_admin_permissions(
    app: FastAPI, browser: Browser, new_browser: BrowserFactory, clock: Clock
) -> None:
    await create_account(app, ADMIN, Role.ADMIN)
    await enrol(browser, clock)
    assert (await browser.get("/test/admin")).status_code == 403
    admin = new_browser()
    await enrol(admin, clock, ADMIN)
    assert (await admin.get("/test/admin")).status_code == 200
    assert (await admin.get("/test/clinical")).status_code == 200


async def test_sign_ins_failures_and_logout_are_logged(
    app: FastAPI, browser: Browser, clock: Clock
) -> None:
    await browser.login("nobody@example.test", WRONG)
    await browser.login(UMA, WRONG)
    account = await enrol(browser, clock)
    await browser.login()
    await browser.post("/auth/mfa/verify", {"code": "abcdef"})
    await sign_in(browser, clock, account)
    await browser.post("/auth/logout")
    log = await events(app)
    actions = [(e.action, e.detail.get("step") or e.detail.get("method")) for e in log]
    assert actions.count(("login.failed", "password")) == 2
    assert ("login.failed", "mfa") in actions
    assert actions.count(("login.succeeded", "totp")) == 2
    assert ("logout", None) in actions
    assert ("mfa.changed", None) in actions
    unknown = next(e for e in log if e.action == "login.failed")
    assert unknown.user_id is None
    assert all(e.user_id for e in log if e.action == "logout")
    written = repr([(e.detail, e.user_agent) for e in log])
    for secret in (PASSWORD, WRONG, account.secret, *account.recovery_codes):
        assert secret not in written


async def test_no_secret_is_stored_in_plain_text(
    app: FastAPI, browser: Browser, clock: Clock
) -> None:
    account = await enrol(browser, clock)
    await sign_in(browser, clock, account, trust=True)
    dump = []
    async with app.state.database.engine.connect() as connection:
        for table in ("users", "recovery_codes", "auth_sessions", "trusted_devices"):
            dump.append((await connection.execute(text(f"select * from {table}"))).all())  # noqa: S608
    stored = repr(dump)
    secrets = [
        PASSWORD,
        account.secret,
        *account.recovery_codes,
        *(code.replace("-", "") for code in account.recovery_codes),
        browser.cookie("phoenix_session"),
        browser.cookie("phoenix_device"),
    ]
    for secret in secrets:
        assert secret and secret not in stored
