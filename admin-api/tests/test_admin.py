import uuid
from collections.abc import AsyncIterator
from datetime import UTC, datetime
from typing import Any

import pytest
from alembic import command
from alembic.config import Config
from anyio import to_thread
from fastapi import FastAPI
from sqlalchemy import func, select

from app.admin import service
from app.admin.schemas import UserCreate, UserUpdate
from app.audit import query
from app.audit.service import RequestInfo
from app.auth.models import AuthSession, Role, User
from app.core import clock as app_clock
from app.core.errors import AppError
from app.main import create_app
from tests.auth_support import ADMIN, UMA, Browser, Clock, create_account, enrol, secret_from
from tests.auth_support import code_for as totp_code
from tests.conftest import SettingsFactory

pytestmark = pytest.mark.anyio

NEW_EMAIL = "new@example.test"


@pytest.fixture
def clock(monkeypatch: pytest.MonkeyPatch) -> Clock:
    value = Clock()
    monkeypatch.setattr(app_clock, "now", value.now)
    return value


@pytest.fixture
async def app(alembic_config: Config, make_settings: SettingsFactory) -> AsyncIterator[FastAPI]:
    application = create_app(make_settings())
    async with application.router.lifespan_context(application):
        yield application


async def signed_in(app: FastAPI, clock: Clock, email: str, role: Role) -> Browser:
    await create_account(app, email, role)
    browser = Browser(app)
    await enrol(browser, clock, email)
    return browser


@pytest.fixture
async def admin(app: FastAPI, clock: Clock) -> AsyncIterator[Browser]:
    browser = await signed_in(app, clock, ADMIN, Role.ADMIN)
    yield browser
    await browser.http.aclose()


@pytest.fixture
async def uma(app: FastAPI, clock: Clock) -> AsyncIterator[Browser]:
    browser = await signed_in(app, clock, UMA, Role.COUNSELLOR)
    yield browser
    await browser.http.aclose()


async def user_id(browser: Browser) -> str:
    value: str = (await browser.get("/auth/me")).json()["id"]
    return value


async def make(admin: Browser) -> dict[str, Any]:
    body = {"email": NEW_EMAIL, "full_name": "New Person", "role": "counsellor"}
    response = await admin.post("/admin/users", body)
    assert response.status_code == 201, response.text
    result: dict[str, Any] = response.json()
    return result


@pytest.mark.parametrize(
    ("method", "path", "body"),
    [
        ("GET", "/admin/users", None),
        ("POST", "/admin/users", {"email": NEW_EMAIL, "full_name": "x", "role": "admin"}),
        ("PATCH", "/admin/users/{id}", {"is_active": False}),
        ("GET", "/admin/audit", None),
    ],
)
async def test_the_counsellor_cannot_use_admin_routes(
    uma: Browser, method: str, path: str, body: dict[str, Any] | None
) -> None:
    response = await uma.send(method, path.replace("{id}", str(uuid.uuid4())), body)
    assert response.status_code == 403


async def test_services_check_the_role_themselves(app: FastAPI) -> None:
    counsellor = User(id=uuid.uuid4(), role=Role.COUNSELLOR)
    info = RequestInfo()
    async with app.state.database.sessions() as db:
        calls = [
            service.list_users(db, counsellor),
            service.create_user(
                db, counsellor, UserCreate(email="a@b.test", full_name="x", role=Role.ADMIN), info
            ),
            service.update_user(db, counsellor, uuid.uuid4(), UserUpdate(reset_mfa=True), info),
            query.list_events(db, counsellor, query.Filters()),
        ]
        for call in calls:
            with pytest.raises(AppError) as error:
                await call
            assert error.value.status_code == 403


async def test_a_temporary_password_must_be_changed(
    app: FastAPI, admin: Browser, clock: Clock
) -> None:
    created = await make(admin)
    temporary = created["temporary_password"]
    assert len(temporary) >= 12
    assert created["user"]["must_change_password"] is True
    assert temporary not in (await admin.get("/admin/users")).text

    person = Browser(app)
    assert (await person.login(NEW_EMAIL, temporary)).status_code == 200
    secret = secret_from((await person.post("/auth/mfa/setup")).json()["otpauth_uri"])
    await person.post("/auth/mfa/confirm", {"code": totp_code(secret, clock)})
    assert (await person.get("/auth/me")).json()["must_change_password"] is True
    for path in ("/clients", "/dashboard/today", "/auth/devices"):
        response = await person.get(path)
        assert response.status_code == 403
        assert "temporary password" in response.json()["detail"]
    same = {"current_password": temporary, "new_password": temporary}
    assert (await person.post("/auth/password", same)).status_code == 400
    change = {"current_password": temporary, "new_password": "my-own-new-password"}
    assert (await person.post("/auth/password", change)).status_code == 204
    assert (await person.get("/auth/me")).json()["must_change_password"] is False
    assert (await person.get("/clients")).status_code == 200
    await person.http.aclose()


async def test_accounts_made_on_the_command_line_need_no_change(admin: Browser) -> None:
    assert (await admin.get("/auth/me")).json()["must_change_password"] is False


async def test_bad_or_duplicate_accounts_are_refused(admin: Browser) -> None:
    await make(admin)
    body = {"email": NEW_EMAIL.upper(), "full_name": "x", "role": "counsellor"}
    assert (await admin.post("/admin/users", body)).status_code == 400
    assert (await admin.post("/admin/users", {**body, "email": "bad"})).status_code == 400
    assert (await admin.post("/admin/users", {**body, "role": "owner"})).status_code == 422


async def test_disable_enable_role_and_mfa_reset(
    admin: Browser, uma: Browser, clock: Clock
) -> None:
    path = f"/admin/users/{await user_id(uma)}"
    changed = (await admin.send("PATCH", path, {"role": "admin"})).json()
    assert changed["role"] == "admin"
    # A new role counts from the very next request.
    assert (await uma.get("/admin/users")).status_code == 200
    await admin.send("PATCH", path, {"role": "counsellor"})
    assert (await uma.get("/admin/users")).status_code == 403

    disabled = (await admin.send("PATCH", path, {"is_active": False})).json()
    assert disabled["is_active"] is False
    assert (await uma.get("/auth/me")).status_code == 401
    assert (await uma.login()).status_code == 401
    assert (await admin.send("PATCH", path, {"is_active": True})).json()["is_active"] is True
    assert (await uma.login()).status_code == 200

    reset = (await admin.send("PATCH", path, {"reset_mfa": True})).json()
    assert reset["mfa_enabled"] is False
    assert (await uma.login()).json()["mfa_setup_required"] is True
    log = (await admin.get("/admin/audit?action=user.updated")).json()["items"]
    assert sorted(e["detail"]["change"] for e in log) == [
        "disabled",
        "enabled",
        "mfa_reset",
        "role_admin",
        "role_counsellor",
    ]


async def test_the_admin_cannot_change_their_own_account(admin: Browser) -> None:
    path = f"/admin/users/{await user_id(admin)}"
    for body in ({"is_active": False}, {"role": "counsellor"}, {"reset_mfa": True}):
        assert (await admin.send("PATCH", path, body)).status_code == 409
    assert (await admin.get("/auth/me")).status_code == 200


async def test_empty_changes_and_unknown_users(admin: Browser) -> None:
    path = f"/admin/users/{uuid.uuid4()}"
    assert (await admin.send("PATCH", path, {})).status_code == 422
    assert (await admin.send("PATCH", path, {"reset_mfa": True})).status_code == 404


async def test_the_access_log_can_be_filtered(admin: Browser, uma: Browser, clock: Clock) -> None:
    body = {"full_name": "Logged Client", "phone": "9000000001"}
    client = (await uma.post("/clients", body)).json()
    clock.advance(seconds=1)
    await uma.get(f"/clients/{client['id']}")

    async def log(parameters: str) -> dict[str, Any]:
        response = await admin.get(f"/admin/audit?{parameters}")
        assert response.status_code == 200, response.text
        result: dict[str, Any] = response.json()
        return result

    mine = await log(f"client_id={client['id']}")
    assert mine["total"] == 2
    assert {e["client_code"] for e in mine["items"]} == {"PC-0001"}
    assert mine["items"][0]["client_name"] == "Logged Client"
    assert mine["items"][0]["user_name"] == "Test Person"
    assert (await log(f"user_id={await user_id(uma)}&action=client.viewed"))["total"] == 1
    assert (await log("action=client.created"))["total"] == 1
    everything = await log("page_size=100")
    times = [e["at"] for e in everything["items"]]
    assert times == sorted(times, reverse=True)
    assert len((await log("page_size=2&page=2"))["items"]) == 2

    # Deleting the client keeps its entries, without the name.
    await admin.send("DELETE", f"/clients/{client['id']}")
    after = await log(f"client_id={client['id']}")
    assert after["total"] == 3
    assert {e["client_name"] for e in after["items"]} == {None}


async def test_access_log_dates_are_indian_days(admin: Browser, clock: Clock) -> None:
    session_start = clock.now()
    clock.value = datetime(2026, 12, 9, 18, 45, tzinfo=UTC)  # already 10 December in India
    await admin.login(ADMIN, "a-wrong-password")
    clock.value = session_start

    async def failures(parameters: str) -> int:
        response = await admin.get(f"/admin/audit?action=login.failed&{parameters}")
        total: int = response.json()["total"]
        return total

    assert await failures("date_from=2026-12-10&date_to=2026-12-10") == 1
    assert await failures("date_from=2026-12-11") == 0
    assert await failures("date_to=2026-12-09") == 0
    assert (await admin.get("/admin/audit?date_to=9999-12-31")).status_code == 422


async def test_adding_the_column_keeps_existing_accounts(
    app: FastAPI, admin: Browser, alembic_config: Config
) -> None:
    """Rebuilding the users table must not cascade-delete the rows that point at it."""

    def down_and_up() -> None:
        command.downgrade(alembic_config, "0005")
        command.upgrade(alembic_config, "head")

    await app.state.database.dispose()
    await to_thread.run_sync(down_and_up)
    async with app.state.database.sessions() as db:
        assert await db.scalar(select(func.count()).select_from(User)) == 1
        assert await db.scalar(select(func.count()).select_from(AuthSession)) > 0
    assert (await admin.get("/auth/me")).status_code == 200
