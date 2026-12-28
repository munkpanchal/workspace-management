from collections.abc import AsyncIterator
from contextlib import asynccontextmanager

from fastapi import FastAPI
from redis.asyncio import Redis
from sqlalchemy.ext.asyncio import async_sessionmaker

from app.api import (
    audit,
    auth,
    clients,
    cron,
    exports,
    files,
    health,
    invoices,
    me,
    payments,
    platform,
    projects,
    reports,
    retainers,
    settings,
    team,
)
from app.core.config import get_settings
from app.core.errors import ErrorResponse, install_error_handlers
from app.core.logging import configure_logging
from app.core.middleware import ApiHeadersMiddleware, RequestIdMiddleware
from app.db.session import make_engine, require_rls_bound_role, wait_for_db


@asynccontextmanager
async def lifespan(app: FastAPI) -> AsyncIterator[None]:
    settings = get_settings()
    configure_logging(settings.log_level)
    engine = make_engine(settings)
    await wait_for_db(engine, settings.db_connect_attempts, settings.db_connect_backoff_seconds)
    if settings.env == "production":
        await require_rls_bound_role(engine)
    app.state.engine = engine
    app.state.session_factory = async_sessionmaker(engine, expire_on_commit=False)
    app.state.redis = Redis.from_url(str(settings.redis_url))
    yield
    await app.state.redis.aclose()
    await engine.dispose()


def create_app() -> FastAPI:
    production = get_settings().env == "production"
    app = FastAPI(
        title="Lekha Jokha API",
        version="0.1.0",
        lifespan=lifespan,
        # The schema and the interactive docs are for development; production does not serve them.
        docs_url=None if production else "/docs",
        redoc_url=None if production else "/redoc",
        openapi_url=None if production else "/openapi.json",
        responses={"default": {"model": ErrorResponse}},
    )
    app.add_middleware(ApiHeadersMiddleware)
    app.add_middleware(RequestIdMiddleware)
    install_error_handlers(app)
    # Probes live at the root for containers; the same routes are in the versioned,
    # documented API so the typed web client can reach them through the single origin.
    app.include_router(health.router, include_in_schema=False)
    app.include_router(health.router, prefix="/api/v1")
    for router in (
        auth.router,
        me.router,
        team.router,
        settings.router,
        clients.router,
        projects.router,
        invoices.router,
        payments.router,
        reports.router,
        exports.router,
        audit.router,
        retainers.router,
        files.router,
        platform.router,
        cron.router,
    ):
        app.include_router(router, prefix="/api/v1")
    return app


app = create_app()
