import logging

import pytest
from fastapi import FastAPI
from httpx import AsyncClient
from pydantic import BaseModel

from app.core.middleware import DOCS_CSP, SECURITY_HEADERS
from app.main import create_app
from tests.conftest import SettingsFactory, client_for

pytestmark = pytest.mark.anyio

SECRET = "very-private-text"


def assert_secure(headers: object) -> None:
    for name, value in SECURITY_HEADERS.items():
        assert headers[name] == value  # type: ignore[index]


@pytest.mark.parametrize("path", ["/api/health/live", "/api/does-not-exist", "/"])
async def test_security_headers_on_every_response(client: AsyncClient, path: str) -> None:
    response = await client.get(path)
    assert_secure(response.headers)
    assert response.headers["X-Request-ID"]


async def test_hsts_only_outside_local(make_settings: SettingsFactory) -> None:
    async for client in client_for(create_app(make_settings())):
        assert "Strict-Transport-Security" not in (await client.get("/api/health/live")).headers
    async for client in client_for(create_app(make_settings(environment="production"))):
        assert "Strict-Transport-Security" in (await client.get("/api/health/live")).headers


@pytest.mark.parametrize("path", ["/api/docs", "/api/openapi.json"])
async def test_api_docs_only_in_local(make_settings: SettingsFactory, path: str) -> None:
    async for client in client_for(create_app(make_settings())):
        assert (await client.get(path)).status_code == 200
    async for client in client_for(create_app(make_settings(environment="production"))):
        assert (await client.get(path)).status_code == 404


async def test_only_the_local_docs_page_relaxes_the_content_policy(
    make_settings: SettingsFactory,
) -> None:
    strict = SECURITY_HEADERS["Content-Security-Policy"]
    async for client in client_for(create_app(make_settings())):
        assert (await client.get("/api/docs")).headers["Content-Security-Policy"] == DOCS_CSP
        for path in ["/api/openapi.json", "/api/health/live", "/api/docs/extra"]:
            assert (await client.get(path)).headers["Content-Security-Policy"] == strict
    async for client in client_for(create_app(make_settings(environment="production"))):
        assert (await client.get("/api/docs")).headers["Content-Security-Policy"] == strict


async def test_validation_errors_do_not_echo_input(app: FastAPI) -> None:
    class Body(BaseModel):
        count: int

    @app.post("/api/test-validation")
    async def endpoint(body: Body) -> None:
        return None

    async for client in client_for(app):
        response = await client.post("/api/test-validation", json={"count": SECRET})
        assert response.status_code == 422
        assert SECRET not in response.text
        assert response.json()["errors"] == [{"field": "body.count", "type": "int_parsing"}]


async def test_unexpected_errors_are_generic_and_do_not_leak(
    app: FastAPI, caplog: pytest.LogCaptureFixture
) -> None:
    @app.get("/api/test-crash")
    async def endpoint() -> None:
        raise RuntimeError(SECRET)

    async for client in client_for(app):
        with caplog.at_level(logging.ERROR):
            response = await client.get("/api/test-crash")
        assert response.status_code == 500
        assert response.json() == {"detail": "Something went wrong."}
        assert_secure(response.headers)
        assert "RuntimeError" in caplog.text
        # The traceback shows source lines, but never the exception's message.
        assert SECRET not in caplog.text
