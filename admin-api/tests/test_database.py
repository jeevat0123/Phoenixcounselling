import stat
from datetime import UTC, datetime, timedelta, timezone
from pathlib import Path
from types import SimpleNamespace

import pytest
from alembic import command
from alembic.config import Config
from sqlalchemy import make_url, text
from sqlalchemy.dialects import sqlite

from app.core.database import Database, get_session
from app.core.models import UTCDateTime

ROOT = Path(__file__).resolve().parent.parent


@pytest.mark.anyio
async def test_pragmas_are_applied(database_url: str) -> None:
    database = Database(database_url)
    async with database.engine.connect() as connection:
        values = {
            name: (await connection.execute(text(f"PRAGMA {name}"))).scalar()
            for name in ("foreign_keys", "journal_mode", "busy_timeout", "synchronous")
        }
    await database.dispose()
    assert values == {
        "foreign_keys": 1,
        "journal_mode": "wal",
        "busy_timeout": 5000,
        "synchronous": 1,
    }


def test_database_file_is_private(database_url: str) -> None:
    Database(database_url)
    path = Path(str(make_url(database_url).database))
    assert stat.S_IMODE(path.stat().st_mode) == 0o600


@pytest.mark.anyio
async def test_get_session_yields_a_working_session(database_url: str) -> None:
    database = Database(database_url)
    state = SimpleNamespace(database=database)
    request = SimpleNamespace(app=SimpleNamespace(state=state))
    async for session in get_session(request):  # type: ignore[arg-type]
        assert (await session.execute(text("select 1"))).scalar() == 1
    await database.dispose()


def test_utc_datetime_converts_and_rejects_naive_values() -> None:
    column, dialect = UTCDateTime(), sqlite.dialect()
    india = datetime(2026, 12, 6, 11, 30, tzinfo=timezone(timedelta(hours=5, minutes=30)))
    stored = column.process_bind_param(india, dialect)
    assert stored == datetime(2026, 12, 6, 6, 0)
    assert column.process_result_value(stored, dialect) == datetime(2026, 12, 6, 6, 0, tzinfo=UTC)
    assert column.process_bind_param(None, dialect) is None
    assert column.process_result_value(None, dialect) is None
    with pytest.raises(ValueError, match="timezone"):
        column.process_bind_param(datetime(2026, 12, 6), dialect)


def test_migrations_apply_and_revert(database_url: str) -> None:
    config = Config(str(ROOT / "alembic.ini"))
    config.set_main_option("sqlalchemy.url", database_url)
    command.upgrade(config, "head")
    command.downgrade(config, "base")
    command.upgrade(config, "head")
