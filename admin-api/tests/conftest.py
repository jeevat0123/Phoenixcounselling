import base64
import os
from collections.abc import AsyncIterator, Callable, Iterator
from pathlib import Path
from typing import Any

import pytest
from alembic import command
from alembic.config import Config
from argon2 import PasswordHasher
from fastapi import FastAPI
from httpx import ASGITransport, AsyncClient

from app.auth import passwords
from app.core import crypto
from app.core.config import Settings
from app.main import create_app

# A fixed key for tests only. It protects nothing.
TEST_KEY = base64.b64encode(b"t" * 32).decode()

SettingsFactory = Callable[..., Settings]
ROOT = Path(__file__).resolve().parent.parent


@pytest.fixture(autouse=True)
def cheap_hashing(monkeypatch: pytest.MonkeyPatch) -> Iterator[None]:
    """Real Argon2id, with tiny costs so that the tests stay quick."""
    monkeypatch.setattr(passwords, "hasher", PasswordHasher(time_cost=1, memory_cost=64))
    passwords._dummy_hash.cache_clear()
    yield
    passwords._dummy_hash.cache_clear()


@pytest.fixture
def anyio_backend() -> str:
    return "asyncio"


@pytest.fixture(autouse=True)
def isolated_environment(monkeypatch: pytest.MonkeyPatch) -> None:
    """Tests never pick up the developer's own ADMIN_* variables."""
    for name in list(os.environ):
        if name.startswith("ADMIN_"):
            monkeypatch.delenv(name)


@pytest.fixture(autouse=True)
def unconfigured_encryption() -> Iterator[None]:
    """The keyring is process-wide: no test may rely on another having set it."""
    crypto.configure(None)
    yield
    crypto.configure(None)


@pytest.fixture
def database_url(tmp_path: Path) -> str:
    return f"sqlite+aiosqlite:///{tmp_path / 'data' / 'test.db'}"


@pytest.fixture
def alembic_config(database_url: str) -> Config:
    """A database built by the real migrations, so that the triggers exist."""
    config = Config(str(ROOT / "alembic.ini"))
    config.set_main_option("sqlalchemy.url", database_url)
    command.upgrade(config, "head")
    return config


@pytest.fixture
def make_settings(database_url: str) -> SettingsFactory:
    def factory(**overrides: Any) -> Settings:
        values: dict[str, Any] = {
            "environment": "local",
            "database_url": database_url,
            "data_keys": {"k1": TEST_KEY},
            "active_key_id": "k1",
            **overrides,
        }
        return Settings(_env_file=None, **values)

    return factory


@pytest.fixture
def app(make_settings: SettingsFactory) -> FastAPI:
    return create_app(make_settings())


async def client_for(app: FastAPI) -> AsyncIterator[AsyncClient]:
    async with (
        app.router.lifespan_context(app),
        AsyncClient(transport=ASGITransport(app=app), base_url="http://test") as client,
    ):
        yield client


@pytest.fixture
async def client(app: FastAPI) -> AsyncIterator[AsyncClient]:
    async for value in client_for(app):
        yield value
