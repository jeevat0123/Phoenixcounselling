import uuid
from collections.abc import AsyncIterator
from typing import Any

import pytest
from alembic.config import Config
from fastapi import FastAPI

from app.auth.models import Role, User
from app.core import clock as app_clock
from app.core.errors import AppError
from app.dashboard import service
from app.main import create_app
from tests.auth_support import UMA, Browser, Clock, create_account, enrol
from tests.conftest import SettingsFactory

pytestmark = pytest.mark.anyio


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


@pytest.fixture
async def uma(app: FastAPI, clock: Clock) -> AsyncIterator[Browser]:
    await create_account(app, UMA, Role.COUNSELLOR)
    browser = Browser(app)
    await enrol(browser, clock)
    yield browser
    await browser.http.aclose()


async def client(browser: Browser, name: str, **fields: Any) -> str:
    body = {"full_name": name, "phone": "9000000001", **fields}
    value: str = (await browser.post("/clients", body)).json()["id"]
    return value


async def session(browser: Browser, client_id: str, starts_at: str, **fields: Any) -> str:
    body = {"starts_at": starts_at, **fields}
    response = await browser.post(f"/clients/{client_id}/sessions", body)
    assert response.status_code == 201, response.text
    value: str = response.json()["id"]
    return value


async def today(browser: Browser) -> dict[str, Any]:
    response = await browser.get("/dashboard/today")
    assert response.status_code == 200, response.text
    result: dict[str, Any] = response.json()
    return result


async def test_an_empty_day(uma: Browser) -> None:
    data = await today(uma)
    assert (data["date"], data["next"], data["today"]) == ("2026-12-06", None, [])
    for group in ("drafts", "flagged", "follow_ups"):
        assert data[group] == {"items": [], "total": 0}


async def test_today_follows_indian_time(uma: Browser, clock: Clock) -> None:
    who = await client(uma, "A")
    # The clock is 14:30 or so in India on 6 December.
    for when in (
        "2026-12-05T23:59:00+05:30",
        "2026-12-06T00:00:00+05:30",
        "2026-12-06T23:59:00+05:30",
        "2026-12-07T00:00:00+05:30",
    ):
        await session(uma, who, when)
    listed = [s["starts_at"] for s in (await today(uma))["today"]]
    assert listed == ["2026-12-05T18:30:00Z", "2026-12-06T18:29:00Z"]


async def test_next_is_the_running_or_soonest_scheduled_session(uma: Browser, clock: Clock) -> None:
    who = await client(uma, "A")
    now = clock.now().strftime("%H:%M")
    assert now.startswith("09:0")
    await session(uma, who, "2026-12-06T07:00:00Z")  # finished
    await session(uma, who, "2026-12-06T09:30:00Z", attendance="cancelled")
    running = await session(uma, who, "2026-12-06T08:30:00Z", duration_minutes=60)
    await session(uma, who, "2026-12-07T09:00:00Z")
    assert (await today(uma))["next"]["session_id"] == running
    await uma.send("PATCH", f"/sessions/{running}", {"attendance": "attended"})
    assert (await today(uma))["next"]["starts_at"] == "2026-12-07T09:00:00Z"


async def test_drafts_are_past_sessions_with_unsigned_notes(uma: Browser) -> None:
    who = await client(uma, "A")
    old = await session(uma, who, "2026-12-01T09:00:00Z", attendance="attended")
    recent = await session(uma, who, "2026-12-05T09:00:00Z")
    signed = await session(uma, who, "2026-12-02T09:00:00Z", attendance="attended")
    await uma.post(f"/sessions/{signed}/note/sign", {"version": 1})
    await session(uma, who, "2026-12-03T09:00:00Z", attendance="cancelled")
    await session(uma, who, "2026-12-04T09:00:00Z", attendance="no_show")
    await session(uma, who, "2026-12-20T09:00:00Z")
    drafts = (await today(uma))["drafts"]
    assert drafts["total"] == 2
    assert [d["session_id"] for d in drafts["items"]] == [old, recent]


async def test_flagged_clients_leave_out_closed_files(uma: Browser) -> None:
    await client(uma, "Open", risk_flag=True)
    closed = await client(uma, "Shut", risk_flag=True)
    await uma.post(f"/clients/{closed}/close", {"reason": "done"})
    await client(uma, "Calm")
    flagged = (await today(uma))["flagged"]
    assert [c["full_name"] for c in flagged["items"]] == ["Open"]


async def test_follow_ups_are_active_clients_with_nothing_booked(uma: Browser) -> None:
    never = await client(uma, "Never seen")
    recent = await client(uma, "Seen recently")
    long_ago = await client(uma, "Seen long ago")
    booked = await client(uma, "Booked")
    later_today = await client(uma, "Booked earlier today")
    await client(uma, "Paused", status="paused")
    await session(uma, recent, "2026-12-01T09:00:00Z", attendance="attended")
    await session(uma, long_ago, "2026-10-01T09:00:00Z", attendance="attended")
    await session(uma, long_ago, "2026-12-30T09:00:00Z", attendance="cancelled")
    await session(uma, booked, "2026-12-30T09:00:00Z")
    await session(uma, later_today, "2026-12-06T04:00:00Z")
    group = (await today(uma))["follow_ups"]
    assert [f["client"]["id"] for f in group["items"]] == [never, long_ago, recent]
    assert group["items"][0]["last_session_at"] is None
    assert group["items"][1]["last_session_at"] == "2026-10-01T09:00:00Z"


async def test_groups_are_cut_short_but_counted(uma: Browser) -> None:
    for number in range(22):
        await client(uma, f"Client {number:02d}", risk_flag=True)
    data = await today(uma)
    for group in ("flagged", "follow_ups"):
        assert (len(data[group]["items"]), data[group]["total"]) == (20, 22)


async def test_dashboard_holds_no_clinical_text(uma: Browser) -> None:
    who = await client(uma, "A", risk_flag=True, presenting_concerns="very-private")
    await session(uma, who, "2026-12-06T05:00:00Z")
    assert "very-private" not in (await uma.get("/dashboard/today")).text


async def test_search(uma: Browser) -> None:
    await client(uma, "Anitha Test")
    await client(uma, "Bala Test")
    found = (await uma.get("/search?q=anitha")).json()
    assert (found["total"], found["items"][0]["full_name"]) == (1, "Anitha Test")
    assert (await uma.get("/search?q=test&page_size=1")).json()["total"] == 2
    for bad in ("/search", "/search?q=", "/search?q=%20"):
        assert (await uma.get(bad)).status_code == 422


async def test_dashboard_checks_the_role(app: FastAPI) -> None:
    async with app.state.database.sessions() as db:
        with pytest.raises(AppError):
            await service.today(db, User(id=uuid.uuid4(), role="visitor"))
