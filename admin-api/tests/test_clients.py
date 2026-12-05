import asyncio
import uuid
from collections.abc import AsyncIterator
from pathlib import Path
from typing import Any

import pytest
from alembic.config import Config
from fastapi import FastAPI
from sqlalchemy import make_url, select

from app.audit.models import AuditEvent
from app.audit.service import RequestInfo
from app.auth.models import Role, User
from app.clients import service
from app.clients.schemas import ClientCreate
from app.core import clock as app_clock
from app.core.errors import AppError
from app.main import create_app
from tests.auth_support import ADMIN, UMA, Browser, Clock, create_account, enrol
from tests.conftest import SettingsFactory

pytestmark = pytest.mark.anyio

MINIMUM = {"full_name": "Test Client", "phone": "+91 90000 00001"}
CONCERNS = "very-private-concern"
RISK = "very-private-risk"
REASON = "very-private-reason"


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
async def uma(app: FastAPI, clock: Clock) -> AsyncIterator[Browser]:
    browser = await signed_in(app, clock, UMA, Role.COUNSELLOR)
    yield browser
    await browser.http.aclose()


@pytest.fixture
async def admin(app: FastAPI, clock: Clock) -> AsyncIterator[Browser]:
    browser = await signed_in(app, clock, ADMIN, Role.ADMIN)
    yield browser
    await browser.http.aclose()


async def add(browser: Browser, **fields: Any) -> dict[str, Any]:
    response = await browser.post("/clients", {**MINIMUM, **fields})
    assert response.status_code == 201, response.text
    result: dict[str, Any] = response.json()
    return result


async def names(browser: Browser, query: str) -> list[str]:
    response = await browser.get(f"/clients?{query}")
    assert response.status_code == 200, response.text
    return [item["full_name"] for item in response.json()["items"]]


async def log_for(app: FastAPI, client_id: str) -> list[AuditEvent]:
    async with app.state.database.sessions() as db:
        query = (
            select(AuditEvent)
            .where(AuditEvent.client_id == uuid.UUID(client_id))
            .order_by(AuditEvent.at, AuditEvent.created_at)
        )
        return list((await db.scalars(query)).all())


async def test_only_name_and_phone_are_needed(uma: Browser) -> None:
    client = await add(uma)
    assert client["code"] == "PC-0001"
    assert client["status"] == "active"
    assert client["risk_flag"] is False
    assert client["tags"] == []
    assert client["email"] is None
    assert client["ai_consent"] is False


async def test_all_fields_round_trip_and_blanks_become_empty(uma: Browser) -> None:
    sent = {
        "preferred_name": " Tess ",
        "email": "tess@example.test",
        "date_of_birth": "1990-05-04",
        "gender": "woman",
        "guardian_name": "",
        "emergency_name": "Test Contact",
        "emergency_phone": "044 1234 5678",
        "emergency_relation": "friend",
        "referral_source": "website",
        "presenting_concerns": CONCERNS,
        "status": "enquiry",
        "tags": ["eap", " eap ", "weekly"],
    }
    client = await add(uma, **sent)
    assert client["preferred_name"] == "Tess"
    assert client["guardian_name"] is None
    assert client["tags"] == ["eap", "weekly"]
    assert client["presenting_concerns"] == CONCERNS
    fetched = (await uma.get(f"/clients/{client['id']}")).json()
    assert fetched["date_of_birth"] == "1990-05-04"
    assert fetched["status"] == "enquiry"


@pytest.mark.parametrize(
    "bad",
    [
        {"full_name": " "},
        {"phone": "call me"},
        {"phone": "12345"},
        {"phone": "90000-00001"},
        {"phone": "90000+00001"},
        {"guardian_phone": "abc"},
        {"email": "not-an-email"},
        {"date_of_birth": "2027-01-01"},
        {"date_of_birth": "1800-01-01"},
        {"status": "closed"},
        {"tags": ["x" * 33]},
        {"presenting_concerns": "x" * 10_001},
        {"code": "PC-9999"},
    ],
)
async def test_invalid_input_is_refused_without_echo(uma: Browser, bad: dict[str, Any]) -> None:
    response = await uma.post("/clients", {**MINIMUM, "presenting_concerns": CONCERNS, **bad})
    assert response.status_code == 422
    assert CONCERNS not in response.text
    assert (await uma.get("/clients")).json()["total"] == 0


@pytest.mark.parametrize("missing", ["full_name", "phone"])
async def test_name_and_phone_are_required(uma: Browser, missing: str) -> None:
    body = {k: v for k, v in MINIMUM.items() if k != missing}
    assert (await uma.post("/clients", body)).status_code == 422


async def test_codes_stay_unique_when_created_together(uma: Browser) -> None:
    clients = await asyncio.gather(*(add(uma) for _ in range(12)))
    assert sorted(c["code"] for c in clients) == [f"PC-{n:04d}" for n in range(1, 13)]


async def test_a_deleted_clients_code_is_not_reused(admin: Browser) -> None:
    first = await add(admin)
    assert (await admin.send("DELETE", f"/clients/{first['id']}")).status_code == 204
    assert (await add(admin))["code"] == "PC-0002"


async def test_search(uma: Browser) -> None:
    await add(uma, full_name="Anitha Test", phone="+91 98400 11111", preferred_name="Anu")
    await add(uma, full_name="bala test", phone="98400 22222")
    await add(uma, full_name="Chitra 100% Test", phone="98400 33333")
    assert await names(uma, "") == ["Anitha Test", "bala test", "Chitra 100% Test"]
    assert await names(uma, "q=ANITHA") == ["Anitha Test"]
    assert await names(uma, "q=anu") == ["Anitha Test"]
    assert await names(uma, "q=pc-0002") == ["bala test"]
    assert await names(uma, "q=9840022222") == ["bala test"]
    assert await names(uma, "q=%2B919840011") == ["Anitha Test"]
    # Wildcards are searched for literally.
    assert await names(uma, "q=%25") == ["Chitra 100% Test"]
    assert await names(uma, "q=_") == []
    assert await names(uma, "q=nobody") == []


async def test_filters_and_pages(uma: Browser) -> None:
    await add(uma, full_name="A", risk_flag=True)
    await add(uma, full_name="B", status="paused")
    closed = await add(uma, full_name="C")
    await uma.post(f"/clients/{closed['id']}/close", {"reason": REASON})
    assert await names(uma, "status=active") == ["A"]
    assert await names(uma, "status=paused") == ["B"]
    assert await names(uma, "status=closed") == ["C"]
    assert await names(uma, "flagged=true") == ["A"]
    assert await names(uma, "flagged=false") == ["B", "C"]
    assert await names(uma, "page=2&page_size=2") == ["C"]
    assert (await uma.get("/clients?page_size=2")).json()["total"] == 3
    for bad in ("page=0", "page_size=101", "status=gone"):
        assert (await uma.get(f"/clients?{bad}")).status_code == 422


async def test_lists_leave_out_clinical_text(uma: Browser) -> None:
    await add(uma, presenting_concerns=CONCERNS, risk_details=RISK)
    response = await uma.get("/clients")
    assert CONCERNS not in response.text and RISK not in response.text


async def test_update_changes_only_what_is_sent(uma: Browser) -> None:
    client = await add(uma, email="a@example.test", tags=["one"], risk_flag=True)
    path = f"/clients/{client['id']}"
    updated = (await uma.send("PATCH", path, {"gender": "man"})).json()
    assert (updated["gender"], updated["email"], updated["risk_flag"]) == (
        "man",
        "a@example.test",
        True,
    )
    assert updated["tags"] == ["one"]
    cleared = (await uma.send("PATCH", path, {"email": None, "tags": []})).json()
    assert cleared["email"] is None and cleared["tags"] == []
    for bad in ({"full_name": None}, {"phone": ""}, {"status": "closed"}, {"risk_flag": None}):
        assert (await uma.send("PATCH", path, bad)).status_code == 422


async def test_ai_consent_is_dated_and_withdrawal_clears_it(uma: Browser, clock: Clock) -> None:
    client = await add(uma, ai_consent_scope="ignored without consent")
    assert client["ai_consent_scope"] is None
    path = f"/clients/{client['id']}"
    body = {"ai_consent": True, "ai_consent_scope": "note drafts"}
    given = (await uma.send("PATCH", path, body)).json()
    assert given["ai_consent_at"] and given["ai_consent_scope"] == "note drafts"
    clock.advance(minutes=1)
    again = (await uma.send("PATCH", path, {"ai_consent": True})).json()
    assert again["ai_consent_at"] == given["ai_consent_at"]
    withdrawn = (await uma.send("PATCH", path, {"ai_consent": False})).json()
    assert withdrawn["ai_consent_at"] is None and withdrawn["ai_consent_scope"] is None


async def test_close_and_reopen(uma: Browser) -> None:
    client = await add(uma)
    path = f"/clients/{client['id']}"
    assert (await uma.post(f"{path}/reopen")).status_code == 409
    assert (await uma.post(f"{path}/close", {"reason": " "})).status_code == 422
    closed = (await uma.post(f"{path}/close", {"reason": REASON})).json()
    assert (closed["status"], closed["closed_reason"]) == ("closed", REASON)
    assert closed["closed_at"]
    assert (await uma.post(f"{path}/close", {"reason": REASON})).status_code == 409
    assert (await uma.send("PATCH", path, {"status": "active"})).status_code == 409
    assert (await uma.send("PATCH", path, {"phone": "90000 00009"})).status_code == 200
    reopened = (await uma.post(f"{path}/reopen")).json()
    assert (reopened["status"], reopened["closed_at"], reopened["closed_reason"]) == (
        "active",
        None,
        None,
    )


async def test_only_the_admin_can_hard_delete(uma: Browser, admin: Browser) -> None:
    client = await add(uma)
    path = f"/clients/{client['id']}"
    assert (await uma.send("DELETE", path)).status_code == 403
    assert (await uma.get(path)).status_code == 200
    assert (await admin.send("DELETE", path)).status_code == 204
    assert (await uma.get(path)).status_code == 404
    assert (await admin.send("DELETE", path)).status_code == 404


@pytest.mark.parametrize(
    ("method", "suffix", "body"),
    [
        ("GET", "", None),
        ("PATCH", "", {"gender": "x"}),
        ("POST", "/close", {"reason": "x"}),
        ("POST", "/reopen", None),
    ],
)
async def test_unknown_client_is_not_found(
    uma: Browser, method: str, suffix: str, body: dict[str, Any] | None
) -> None:
    path = f"/clients/{uuid.uuid4()}{suffix}"
    assert (await uma.send(method, path, body)).status_code == 404


async def test_services_check_the_role_themselves(app: FastAPI) -> None:
    stranger = User(id=uuid.uuid4(), role="visitor")
    info = RequestInfo()
    async with app.state.database.sessions() as db:
        calls = [
            service.list_clients(db, stranger),
            service.create_client(db, stranger, ClientCreate(**MINIMUM), info),
            service.view_client(db, stranger, uuid.uuid4(), info),
            service.delete_client(db, stranger, uuid.uuid4(), info),
        ]
        for call in calls:
            with pytest.raises(AppError) as error:
                await call
            assert error.value.status_code == 403


async def test_every_read_and_change_is_logged_without_content(
    app: FastAPI, uma: Browser, admin: Browser, clock: Clock
) -> None:
    client = await add(uma, presenting_concerns=CONCERNS)
    path = f"/clients/{client['id']}"
    steps = [
        uma.get(path),
        uma.send("PATCH", path, {"risk_flag": True, "risk_details": RISK}),
        uma.send("PATCH", path, {"risk_flag": True}),
        uma.post(f"{path}/close", {"reason": REASON}),
        uma.post(f"{path}/reopen"),
        admin.send("DELETE", path),
    ]
    for step in steps:
        clock.advance(seconds=1)
        assert (await step).status_code < 300
    log = await log_for(app, client["id"])
    assert [e.action for e in log] == [
        "client.created",
        "client.viewed",
        "client.updated",
        "client.viewed",
        "client.closed",
        "client.reopened",
        "client.deleted",
    ]
    assert all(e.user_id and e.entity_type == "client" for e in log)
    assert log[2].detail == {"fields_1": "risk_details,risk_flag"}
    written = repr([e.detail for e in log])
    for secret in (CONCERNS, RISK, REASON, MINIMUM["full_name"]):
        assert secret not in written


async def test_a_change_to_many_fields_is_still_logged(app: FastAPI, uma: Browser) -> None:
    client = await add(uma)
    everything = {
        "full_name": "New Name",
        "phone": "90000 00002",
        "preferred_name": "New",
        "email": "new@example.test",
        "date_of_birth": "1980-01-01",
        "gender": "x",
        "guardian_name": "x",
        "guardian_phone": "900000",
        "emergency_name": "x",
        "emergency_phone": "900000",
        "emergency_relation": "x",
        "referral_source": "x",
        "presenting_concerns": "x",
        "status": "paused",
        "risk_flag": True,
        "risk_details": "x",
        "tags": ["x"],
        "ai_consent": True,
        "ai_consent_scope": "x",
    }
    assert (await uma.send("PATCH", f"/clients/{client['id']}", everything)).status_code == 200
    detail = (await log_for(app, client["id"]))[-1].detail
    logged = ",".join(str(detail[key]) for key in sorted(detail))
    assert logged.split(",") == sorted(everything)


async def test_clinical_text_is_encrypted_in_the_database_file(
    uma: Browser, database_url: str
) -> None:
    client = await add(uma, presenting_concerns=CONCERNS, risk_details=RISK)
    await uma.post(f"/clients/{client['id']}/close", {"reason": REASON})
    path = Path(str(make_url(database_url).database))
    stored = b"".join(p.read_bytes() for p in path.parent.glob(f"{path.name}*"))
    # Names are plain on purpose, which also shows that these are the right files.
    assert MINIMUM["full_name"].encode() in stored
    for secret in (CONCERNS, RISK, REASON):
        assert secret.encode() not in stored
