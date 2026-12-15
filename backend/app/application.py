"""Puts the pieces together."""

from collections.abc import AsyncIterator
from contextlib import asynccontextmanager

from alembic.config import Config
from alembic.script import ScriptDirectory
from fastapi import FastAPI

from app.api import auth, health, todos
from app.core.config import ENV_FILE, Settings
from app.core.errors import register_error_handlers
from app.core.middleware import RequestContextMiddleware, RequestGuardMiddleware
from app.core.rate_limit import RateLimiter
from app.db.session import build_engine, build_session_factory

API_PREFIX = "/api/v1"


def create_app(settings: Settings) -> FastAPI:
    engine = build_engine(settings)

    @asynccontextmanager
    async def lifespan(app: FastAPI) -> AsyncIterator[None]:
        yield
        engine.dispose()

    development = settings.app_env == "development"
    app = FastAPI(
        title="Todo API",
        lifespan=lifespan,
        docs_url="/docs" if development else None,
        redoc_url=None,
        openapi_url="/openapi.json" if development else None,
    )
    app.state.settings = settings
    app.state.session_factory = build_session_factory(engine)
    app.state.rate_limiter = RateLimiter(
        settings.auth_rate_limit_attempts, settings.auth_rate_limit_window_seconds
    )
    alembic_config = Config(str(ENV_FILE.parent / "alembic.ini"))
    app.state.schema_head = ScriptDirectory.from_config(alembic_config).get_current_head()

    # The last one added runs first.
    app.add_middleware(
        RequestGuardMiddleware,
        allowed_origins=settings.origins,
        max_body_bytes=settings.max_body_bytes,
    )
    app.add_middleware(RequestContextMiddleware)
    register_error_handlers(app)

    app.include_router(auth.router, prefix=API_PREFIX)
    app.include_router(todos.router, prefix=API_PREFIX)
    app.include_router(health.router, prefix=API_PREFIX)
    return app
