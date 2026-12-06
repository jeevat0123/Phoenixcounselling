"""Database engine and sessions. The only place with database-specific behaviour."""

import contextlib
import os
import sqlite3
from collections.abc import AsyncIterator
from pathlib import Path
from typing import Any

from fastapi import Request
from sqlalchemy import event, literal, make_url, select
from sqlalchemy.ext.asyncio import (
    AsyncEngine,
    AsyncSession,
    async_sessionmaker,
    create_async_engine,
)

SQLITE_PRAGMAS = (
    "PRAGMA foreign_keys=ON",
    "PRAGMA journal_mode=WAL",
    "PRAGMA busy_timeout=5000",
    "PRAGMA synchronous=NORMAL",
)


def secure_sqlite_file(url: str) -> None:
    """Create the SQLite file, if needed, readable and writable by its owner only."""
    parsed = make_url(url)
    if parsed.get_backend_name() != "sqlite" or parsed.database in (None, "", ":memory:"):
        return
    path = Path(str(parsed.database))
    path.parent.mkdir(mode=0o700, parents=True, exist_ok=True)
    os.close(os.open(path, os.O_CREAT | os.O_RDWR, 0o600))
    path.chmod(0o600)


def backup_sqlite(url: str, destination: Path) -> None:
    """A complete copy, safe to take while the API is running, readable by its owner only."""
    parsed = make_url(url)
    if parsed.get_backend_name() != "sqlite" or parsed.database in (None, "", ":memory:"):
        raise ValueError("Only a SQLite file can be backed up this way.")
    source = Path(str(parsed.database))
    if not source.is_file():
        raise ValueError("There is no database yet.")
    try:
        os.close(os.open(destination, os.O_CREAT | os.O_EXCL | os.O_WRONLY, 0o600))
    except FileExistsError:
        raise ValueError("That file already exists. Choose a new name.") from None
    except OSError:
        raise ValueError("That file cannot be created. Check the folder.") from None
    try:
        with (
            contextlib.closing(sqlite3.connect(source)) as live,
            contextlib.closing(sqlite3.connect(destination)) as copy,
        ):
            live.backup(copy)
    except sqlite3.Error:
        destination.unlink()
        raise ValueError("The backup failed. Nothing was saved.") from None


def _apply_sqlite_pragmas(dbapi_connection: Any, _record: object) -> None:
    cursor = dbapi_connection.cursor()
    try:
        for pragma in SQLITE_PRAGMAS:
            cursor.execute(pragma)
    finally:
        cursor.close()


def create_engine(url: str) -> AsyncEngine:
    # hide_parameters keeps values such as clinical text out of error messages and logs.
    engine = create_async_engine(url, hide_parameters=True)
    if engine.dialect.name == "sqlite":
        event.listen(engine.sync_engine, "connect", _apply_sqlite_pragmas)
    return engine


class Database:
    def __init__(self, url: str) -> None:
        # An unusable path must not stop start-up: the readiness check reports it.
        with contextlib.suppress(OSError):
            secure_sqlite_file(url)
        self.engine = create_engine(url)
        self.sessions = async_sessionmaker(self.engine, expire_on_commit=False)

    async def ping(self) -> None:
        async with self.engine.connect() as connection:
            await connection.execute(select(literal(1)))

    async def dispose(self) -> None:
        await self.engine.dispose()


async def get_session(request: Request) -> AsyncIterator[AsyncSession]:
    """FastAPI dependency: one database session per request. Services commit explicitly."""
    database: Database = request.app.state.database
    async with database.sessions() as session:
        yield session
