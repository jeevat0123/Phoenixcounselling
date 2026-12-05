import uuid
from collections.abc import AsyncIterator
from pathlib import Path

import pytest
from alembic import command
from alembic.config import Config
from fastapi import Request
from sqlalchemy import delete, func, select, text, update
from sqlalchemy.exc import IntegrityError
from sqlalchemy.ext.asyncio import AsyncSession

from app.audit.models import AuditAction, AuditEvent
from app.audit.service import RequestInfo, record
from app.core.database import Database

pytestmark = pytest.mark.anyio

ROOT = Path(__file__).resolve().parent.parent
INFO = RequestInfo(ip="127.0.0.1", user_agent="test-browser")


@pytest.fixture
def alembic_config(database_url: str) -> Config:
    """A database built by the real migrations, so that the triggers exist."""
    config = Config(str(ROOT / "alembic.ini"))
    config.set_main_option("sqlalchemy.url", database_url)
    command.upgrade(config, "head")
    return config


@pytest.fixture
async def db(alembic_config: Config, database_url: str) -> AsyncIterator[AsyncSession]:
    database = Database(database_url)
    async with database.sessions() as session:
        yield session
    await database.dispose()


async def add_event(db: AsyncSession) -> uuid.UUID:
    event = await record(db, action=AuditAction.LOGIN_FAILED, request=INFO)
    await db.commit()
    return event.id


async def count(db: AsyncSession) -> int:
    return (await db.execute(select(func.count()).select_from(AuditEvent))).scalar_one()


async def test_record_saves_the_event(db: AsyncSession) -> None:
    user, client = uuid.uuid4(), uuid.uuid4()
    await record(
        db,
        action=AuditAction.CLIENT_VIEWED,
        request=INFO,
        user_id=user,
        entity_type="client",
        entity_id=client,
        client_id=client,
        detail={"tab": "overview"},
    )
    await db.commit()
    db.expunge_all()
    event = (await db.execute(select(AuditEvent))).scalar_one()
    assert (event.action, event.user_id, event.client_id) == ("client.viewed", user, client)
    assert (event.entity_type, event.entity_id) == ("client", client)
    assert (event.ip, event.user_agent) == ("127.0.0.1", "test-browser")
    assert event.detail == {"tab": "overview"}
    assert event.at.utcoffset() is not None


async def test_record_leaves_the_commit_to_the_caller(db: AsyncSession) -> None:
    await record(db, action=AuditAction.LOGOUT, request=RequestInfo())
    await db.rollback()
    assert await count(db) == 0


@pytest.mark.parametrize(
    "detail",
    [{"text": "x" * 65}, {"x" * 65: 1}, {str(n): n for n in range(11)}, {"nested": ["a"]}],
)
async def test_detail_rejects_anything_like_free_text(db: AsyncSession, detail: dict) -> None:  # type: ignore[type-arg]
    with pytest.raises(ValueError, match="short values"):
        await record(db, action=AuditAction.LOGOUT, request=INFO, detail=detail)
    assert await count(db) == 0


async def test_events_cannot_be_updated(db: AsyncSession) -> None:
    await add_event(db)
    with pytest.raises(IntegrityError, match="append-only"):
        await db.execute(update(AuditEvent).values(action="logout"))


async def test_events_cannot_be_deleted(db: AsyncSession) -> None:
    await add_event(db)
    with pytest.raises(IntegrityError, match="append-only"):
        await db.execute(delete(AuditEvent))
    await db.rollback()
    assert await count(db) == 1


async def test_events_cannot_be_replaced(db: AsyncSession) -> None:
    await add_event(db)
    with pytest.raises(IntegrityError, match="append-only"):
        await db.execute(
            text("INSERT OR REPLACE INTO audit_events SELECT * FROM audit_events LIMIT 1")
        )


def test_request_info_is_read_and_long_values_are_cut() -> None:
    scope = {"type": "http", "headers": [(b"user-agent", b"a" * 500)], "client": ("10.0.0.1", 1)}
    info = RequestInfo.from_request(Request(scope))
    assert info.ip == "10.0.0.1"
    assert info.user_agent == "a" * 500
    assert RequestInfo.from_request(Request({"type": "http", "headers": []})) == RequestInfo()


async def test_long_user_agent_is_truncated(db: AsyncSession) -> None:
    info = RequestInfo(user_agent="a" * 500)
    event = await record(db, action=AuditAction.LOGOUT, request=info)
    assert event.user_agent == "a" * 300


def test_models_match_the_migrations(alembic_config: Config) -> None:
    command.check(alembic_config)
