from pathlib import Path

import pytest
from httpx import AsyncClient

from app.main import create_app
from tests.conftest import SettingsFactory, client_for

pytestmark = pytest.mark.anyio


async def test_live(client: AsyncClient) -> None:
    response = await client.get("/api/health/live")
    assert response.status_code == 200
    assert response.json() == {"status": "ok"}


async def test_ready_when_database_works(client: AsyncClient) -> None:
    response = await client.get("/api/health/ready")
    assert response.status_code == 200


async def test_ready_is_503_without_details_when_database_is_unreachable(
    make_settings: SettingsFactory, tmp_path: Path
) -> None:
    blocker = tmp_path / "a-file"
    blocker.write_text("not a folder")
    app = create_app(make_settings(database_url=f"sqlite+aiosqlite:///{blocker}/db.sqlite"))
    async for client in client_for(app):
        response = await client.get("/api/health/ready")
        assert response.status_code == 503
        assert response.json() == {"detail": "Database unavailable."}
        assert str(tmp_path) not in response.text
