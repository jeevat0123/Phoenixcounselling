"""Application factory. Run with: uvicorn app.main:create_app --factory"""

from collections.abc import AsyncIterator
from contextlib import asynccontextmanager

from fastapi import APIRouter, Depends, FastAPI

from app.admin.router import router as admin_router
from app.audit.router import router as audit_router
from app.auth.dependencies import check_csrf
from app.auth.router import router as auth_router
from app.clients.router import router as clients_router
from app.core import crypto
from app.core.config import Settings, load_settings
from app.core.database import Database
from app.core.errors import register_error_handlers
from app.core.middleware import DOCS_PATH, SecurityMiddleware
from app.dashboard.router import router as dashboard_router
from app.health.router import router as health_router
from app.therapy.router import router as therapy_router


def create_app(settings: Settings | None = None) -> FastAPI:
    settings = settings or load_settings()
    crypto.configure(crypto.Keyring.from_settings(settings))
    database = Database(settings.database_url)

    @asynccontextmanager
    async def lifespan(_app: FastAPI) -> AsyncIterator[None]:
        yield
        await database.dispose()

    app = FastAPI(
        title="Phoenix admin API",
        lifespan=lifespan,
        docs_url=DOCS_PATH if settings.is_local else None,
        openapi_url="/api/openapi.json" if settings.is_local else None,
        redoc_url=None,
        swagger_ui_oauth2_redirect_url=None,
    )
    app.state.settings = settings
    app.state.database = database
    app.add_middleware(SecurityMiddleware, hsts=not settings.is_local, local_docs=settings.is_local)
    register_error_handlers(app)

    # The CSRF check sits here so that every route added later is covered by it.
    api = APIRouter(prefix="/api", dependencies=[Depends(check_csrf)])
    api.include_router(health_router)
    api.include_router(auth_router)
    api.include_router(clients_router)
    api.include_router(therapy_router)
    api.include_router(dashboard_router)
    api.include_router(admin_router)
    api.include_router(audit_router)
    app.include_router(api)
    return app
