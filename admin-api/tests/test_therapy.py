import asyncio
import uuid
from collections.abc import AsyncIterator
from pathlib import Path
from typing import Any

import pytest
from alembic.config import Config
from fastapi import FastAPI
from sqlalchemy import func, make_url, select, text
from sqlalchemy.exc import IntegrityError

from app.audit.models import AuditEvent
from app.audit.service import RequestInfo
from app.auth.models import Role, User
from app.core import clock as app_clock
from app.core.errors import AppError
from app.main import create_app
from app.therapy import service
from app.therapy.models import NoteAddendum, SessionNote, TherapySession
from tests.auth_support import ADMIN, UMA, Browser, Clock, create_account, enrol
from tests.conftest import SettingsFactory

pytestmark = pytest.mark.anyio

WHEN = "2026-12-07T10:30:00+05:30"
TEXTS = {
    "client_shared": "very-private-shared",
    "observations": "very-private-observed",
    "interventions": "very-private-done",
    "plan_homework": "very-private-plan",
}
ADDENDUM = "very-private-addendum"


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
async def client_id(uma: Browser) -> str:
    response = await uma.post("/clients", {"full_name": "Test Client", "phone": "9000000001"})
    value: str = response.json()["id"]
    return value


async def new_session(browser: Browser, client_id: str, **fields: Any) -> dict[str, Any]:
    response = await browser.post(f"/clients/{client_id}/sessions", {"starts_at": WHEN, **fields})
    assert response.status_code == 201, response.text
    result: dict[str, Any] = response.json()
    return result


def draft(version: int = 1, **changes: Any) -> dict[str, Any]:
    return {"version": version, **TEXTS, "risk_concern": False, **changes}


async def save(browser: Browser, session: dict[str, Any], body: dict[str, Any]) -> Any:
    return await browser.send("PUT", f"/sessions/{session['id']}/note", body)


async def signed_note(browser: Browser, client_id: str, **changes: Any) -> dict[str, Any]:
    session = await new_session(browser, client_id)
    assert (await save(browser, session, draft(**changes))).status_code == 200
    response = await browser.post(f"/sessions/{session['id']}/note/sign", {"version": 2})
    assert response.status_code == 200, response.text
    return session


async def actions(app: FastAPI, client_id: str) -> list[str]:
    async with app.state.database.sessions() as db:
        query = (
            select(AuditEvent.action)
            .where(AuditEvent.client_id == uuid.UUID(client_id))
            .order_by(AuditEvent.at, AuditEvent.created_at)
        )
        return list((await db.scalars(query)).all())


async def test_a_new_session_has_an_empty_draft_note(uma: Browser, client_id: str) -> None:
    session = await new_session(uma, client_id)
    assert session["session_number"] == 1
    assert (session["duration_minutes"], session["mode"]) == (50, "in_person")
    assert (session["attendance"], session["note_status"]) == ("scheduled", "draft")
    assert session["starts_at"] == "2026-12-07T05:00:00Z"
    note = (await uma.get(f"/sessions/{session['id']}/note")).json()
    assert (note["status"], note["version"], note["addenda"]) == ("draft", 1, [])
    assert all(note[field] is None for field in TEXTS)
    assert note["ai_generated"] is False


async def test_session_numbers_count_per_client(uma: Browser, client_id: str) -> None:
    sessions = await asyncio.gather(*(new_session(uma, client_id) for _ in range(8)))
    assert sorted(s["session_number"] for s in sessions) == list(range(1, 9))
    other = (await uma.post("/clients", {"full_name": "Other", "phone": "9000000002"})).json()
    assert (await new_session(uma, other["id"]))["session_number"] == 1


async def test_sessions_are_listed_newest_first(uma: Browser, client_id: str) -> None:
    for day in ("01", "03", "02"):
        await new_session(uma, client_id, starts_at=f"2026-12-{day}T10:00:00Z")
    listed = (await uma.get(f"/clients/{client_id}/sessions?page_size=2")).json()
    assert listed["total"] == 3
    assert [s["starts_at"][8:10] for s in listed["items"]] == ["03", "02"]


async def test_client_rows_show_the_last_and_next_session(
    uma: Browser, client_id: str, clock: Clock
) -> None:
    async def row() -> tuple[str | None, str | None]:
        item = (await uma.get("/clients")).json()["items"][0]
        return item["last_session_at"], item["next_session_at"]

    assert await row() == (None, None)
    for when, attendance in (
        ("2026-12-01T09:00:00Z", "attended"),
        ("2026-12-03T09:00:00Z", "attended"),
        ("2026-12-05T09:00:00Z", "no_show"),
        ("2026-12-04T09:00:00Z", "scheduled"),
        ("2026-12-20T09:00:00Z", "scheduled"),
        ("2026-12-10T09:00:00Z", "scheduled"),
        ("2026-12-08T09:00:00Z", "cancelled"),
    ):
        await new_session(uma, client_id, starts_at=when, attendance=attendance)
    assert await row() == ("2026-12-03T09:00:00Z", "2026-12-10T09:00:00Z")


async def test_session_details_can_change(app: FastAPI, uma: Browser, client_id: str) -> None:
    session = await new_session(uma, client_id)
    path = f"/sessions/{session['id']}"
    changed = (await uma.send("PATCH", path, {"attendance": "attended", "mode": "online"})).json()
    assert (changed["attendance"], changed["mode"]) == ("attended", "online")
    assert (await uma.send("PATCH", path, {"mode": "online"})).status_code == 200
    assert (await uma.get(path)).json()["attendance"] == "attended"
    assert (await actions(app, client_id)).count("session.updated") == 1


@pytest.mark.parametrize(
    "bad",
    [
        {},
        {"starts_at": "2026-12-07T10:30:00"},
        {"starts_at": WHEN, "duration_minutes": 0},
        {"starts_at": WHEN, "mode": "letter"},
        {"starts_at": WHEN, "session_number": 7},
    ],
)
async def test_invalid_sessions_are_refused(
    uma: Browser, client_id: str, bad: dict[str, Any]
) -> None:
    assert (await uma.post(f"/clients/{client_id}/sessions", bad)).status_code == 422


async def test_empty_changes_are_refused(uma: Browser, client_id: str) -> None:
    session = await new_session(uma, client_id)
    response = await uma.send("PATCH", f"/sessions/{session['id']}", {"starts_at": None})
    assert response.status_code == 422


async def test_closed_files_take_no_new_sessions(uma: Browser, client_id: str) -> None:
    await uma.post(f"/clients/{client_id}/close", {"reason": "done"})
    response = await uma.post(f"/clients/{client_id}/sessions", {"starts_at": WHEN})
    assert response.status_code == 409


async def test_autosave_keeps_text_as_typed_and_counts_versions(
    uma: Browser, client_id: str
) -> None:
    session = await new_session(uma, client_id)
    first = (await save(uma, session, draft(observations="  two lines\n\n"))).json()
    assert (first["version"], first["observations"]) == (2, "  two lines\n\n")
    second = (await save(uma, session, draft(2, observations=None))).json()
    assert (second["version"], second["observations"]) == (3, None)


async def test_a_stale_version_is_refused(uma: Browser, client_id: str) -> None:
    session = await new_session(uma, client_id)
    assert (await save(uma, session, draft())).status_code == 200
    stale = await save(uma, session, draft(observations="from the other device"))
    assert stale.status_code == 409
    assert "changed elsewhere" in stale.json()["detail"]
    sign = await uma.post(f"/sessions/{session['id']}/note/sign", {"version": 1})
    assert sign.status_code == 409
    note = (await uma.get(f"/sessions/{session['id']}/note")).json()
    assert (note["version"], note["status"]) == (2, "draft")
    assert note["observations"] == TEXTS["observations"]


async def test_only_one_of_two_simultaneous_saves_wins(uma: Browser, client_id: str) -> None:
    session = await new_session(uma, client_id)
    results = await asyncio.gather(*(save(uma, session, draft()) for _ in range(5)))
    assert sorted(r.status_code for r in results) == [200, 409, 409, 409, 409]


@pytest.mark.parametrize(
    "bad", [{"version": 0}, {"observations": "x" * 20_001}, {"status": "signed"}]
)
async def test_invalid_notes_are_refused_without_echo(
    uma: Browser, client_id: str, bad: dict[str, Any]
) -> None:
    session = await new_session(uma, client_id)
    response = await save(uma, session, {**draft(), **bad})
    assert response.status_code == 422
    assert "very-private" not in response.text


async def test_a_signed_note_cannot_be_edited_or_signed_again(
    app: FastAPI, uma: Browser, client_id: str, clock: Clock
) -> None:
    session = await signed_note(uma, client_id)
    path = f"/sessions/{session['id']}/note"
    note = (await uma.get(path)).json()
    assert note["status"] == "signed" and note["signed_at"] and note["signed_by_id"]
    for response in (
        await save(uma, session, draft(note["version"])),
        await uma.post(f"{path}/sign", {"version": note["version"]}),
    ):
        assert response.status_code == 409
        assert "signed" in response.json()["detail"]
    assert (await uma.get(f"/sessions/{session['id']}")).json()["note_status"] == "signed"


async def test_addenda_only_on_signed_notes(uma: Browser, client_id: str, clock: Clock) -> None:
    session = await new_session(uma, client_id)
    path = f"/sessions/{session['id']}/note"
    assert (await uma.post(f"{path}/addenda", {"body": ADDENDUM})).status_code == 409
    await uma.post(f"{path}/sign", {"version": 1})
    assert (await uma.post(f"{path}/addenda", {"body": " "})).status_code == 422
    for body in (ADDENDUM, "second"):
        assert (await uma.post(f"{path}/addenda", {"body": body})).status_code == 201
    addenda = (await uma.get(path)).json()["addenda"]
    assert [a["body"] for a in addenda] == [ADDENDUM, "second"]


@pytest.mark.parametrize(("concern", "flagged"), [(True, True), (False, False)])
async def test_a_risk_concern_flags_the_client_when_signed(
    app: FastAPI, uma: Browser, client_id: str, concern: bool, flagged: bool
) -> None:
    session = await new_session(uma, client_id)
    await save(uma, session, draft(risk_concern=concern))
    assert (await uma.get(f"/clients/{client_id}")).json()["risk_flag"] is False
    await uma.post(f"/sessions/{session['id']}/note/sign", {"version": 2})
    assert (await uma.get(f"/clients/{client_id}")).json()["risk_flag"] is flagged
    assert ("client.updated" in await actions(app, client_id)) is flagged


async def test_signing_without_a_concern_keeps_an_existing_flag(
    uma: Browser, client_id: str
) -> None:
    await signed_note(uma, client_id, risk_concern=True)
    await signed_note(uma, client_id, risk_concern=False)
    assert (await uma.get(f"/clients/{client_id}")).json()["risk_flag"] is True


@pytest.mark.parametrize(
    "statement",
    [
        "UPDATE session_notes SET risk_concern = 1",
        "UPDATE session_notes SET status = 'draft'",
        "DELETE FROM session_notes",
        "DELETE FROM therapy_sessions",
        "INSERT OR REPLACE INTO session_notes SELECT * FROM session_notes",
        "UPDATE note_addenda SET body = 'x'",
        "DELETE FROM note_addenda",
        "INSERT OR REPLACE INTO note_addenda SELECT * FROM note_addenda",
    ],
)
async def test_the_database_itself_protects_signed_notes(
    app: FastAPI, uma: Browser, client_id: str, statement: str
) -> None:
    session = await signed_note(uma, client_id)
    await uma.post(f"/sessions/{session['id']}/note/addenda", {"body": ADDENDUM})
    async with app.state.database.sessions() as db:
        with pytest.raises(IntegrityError, match="signed note cannot change"):
            await db.execute(text(statement))


async def test_deleting_a_client_removes_sessions_notes_and_addenda(
    app: FastAPI, uma: Browser, client_id: str, clock: Clock
) -> None:
    session = await signed_note(uma, client_id)
    await uma.post(f"/sessions/{session['id']}/note/addenda", {"body": ADDENDUM})
    await new_session(uma, client_id)
    admin = await signed_in(app, clock, ADMIN, Role.ADMIN)
    assert (await admin.send("DELETE", f"/clients/{client_id}")).status_code == 204
    await admin.http.aclose()
    async with app.state.database.sessions() as db:
        for model in (TherapySession, SessionNote, NoteAddendum):
            assert await db.scalar(select(func.count()).select_from(model)) == 0
    assert "note.signed" in await actions(app, client_id)


@pytest.mark.parametrize(
    ("method", "path", "body"),
    [
        ("GET", "/clients/{id}/sessions", None),
        ("POST", "/clients/{id}/sessions", {"starts_at": WHEN}),
        ("GET", "/sessions/{id}", None),
        ("PATCH", "/sessions/{id}", {"mode": "phone"}),
        ("GET", "/sessions/{id}/note", None),
        ("PUT", "/sessions/{id}/note", draft()),
        ("POST", "/sessions/{id}/note/sign", {"version": 1}),
        ("POST", "/sessions/{id}/note/addenda", {"body": "x"}),
    ],
)
async def test_unknown_records_are_not_found(
    uma: Browser, method: str, path: str, body: dict[str, Any] | None
) -> None:
    response = await uma.send(method, path.replace("{id}", str(uuid.uuid4())), body)
    assert response.status_code == 404


async def test_services_check_the_role_themselves(app: FastAPI) -> None:
    stranger = User(id=uuid.uuid4(), role="visitor")
    info, missing = RequestInfo(), uuid.uuid4()
    async with app.state.database.sessions() as db:
        calls = [
            service.list_sessions(db, stranger, missing),
            service.get_session(db, stranger, missing),
            service.view_note(db, stranger, missing, info),
            service.sign_note(db, stranger, missing, 1, info),
            service.add_addendum(db, stranger, missing, "x", info),
        ]
        for call in calls:
            with pytest.raises(AppError) as error:
                await call
            assert error.value.status_code == 403


async def test_note_reads_and_changes_are_logged_without_content(
    app: FastAPI, uma: Browser, client_id: str, clock: Clock
) -> None:
    session = await new_session(uma, client_id)
    path = f"/sessions/{session['id']}/note"
    for step in (
        uma.get(path),
        uma.send("PUT", path, draft()),
        uma.post(f"{path}/sign", {"version": 2}),
        uma.post(f"{path}/addenda", {"body": ADDENDUM}),
        uma.get(path),
    ):
        clock.advance(seconds=1)
        assert (await step).status_code < 300
    assert (await actions(app, client_id))[1:] == [
        "session.created",
        "note.viewed",
        "note.updated",
        "note.signed",
        "addendum.created",
        "note.viewed",
    ]
    async with app.state.database.sessions() as db:
        written = repr((await db.scalars(select(AuditEvent.detail))).all())
    assert "very-private" not in written


async def test_all_note_text_is_encrypted_in_the_database_file(
    uma: Browser, client_id: str, database_url: str
) -> None:
    session = await signed_note(uma, client_id)
    await uma.post(f"/sessions/{session['id']}/note/addenda", {"body": ADDENDUM})
    path = Path(str(make_url(database_url).database))
    stored = b"".join(p.read_bytes() for p in path.parent.glob(f"{path.name}*"))
    assert b"Test Client" in stored
    assert b"very-private" not in stored
