import asyncio
import logging
from collections.abc import AsyncIterator
from typing import Any
from uuid import uuid4

from sqlalchemy import text
from sqlalchemy.ext.asyncio import (
    AsyncEngine,
    AsyncSession,
    async_sessionmaker,
    create_async_engine,
)

from app.core.config import Settings

log = logging.getLogger(__name__)


def make_engine(settings: Settings) -> AsyncEngine:
    connect_args: dict[str, Any] = {}
    if settings.db_transaction_pooler:
        # No statement cache, and unique names so two clients sharing a server never collide.
        connect_args = {
            "statement_cache_size": 0,
            "prepared_statement_cache_size": 0,
            "prepared_statement_name_func": lambda: f"__asyncpg_{uuid4()}__",
        }
    return create_async_engine(
        str(settings.database_url), pool_pre_ping=True, connect_args=connect_args
    )


async def wait_for_db(engine: AsyncEngine, attempts: int, backoff: float) -> None:
    """Compose start order is not reliable under Podman, so retry with backoff."""
    for attempt in range(1, attempts + 1):
        try:
            async with engine.connect() as conn:
                await conn.execute(text("SELECT 1"))
            return
        except Exception:
            if attempt == attempts:
                raise
            log.warning("database not ready, retrying (attempt %s/%s)", attempt, attempts)
            await asyncio.sleep(min(backoff * 2 ** (attempt - 1), 10))


async def require_rls_bound_role(engine: AsyncEngine) -> None:
    """Refuse a role that row level security does not restrain, such as a provider's owner."""
    async with engine.connect() as conn:
        privileged = await conn.scalar(
            text(
                "SELECT EXISTS (SELECT 1 FROM pg_roles WHERE (rolsuper OR rolbypassrls) "
                "AND pg_has_role(current_user, oid, 'member')) "
                "OR EXISTS (SELECT 1 FROM pg_tables WHERE schemaname = 'public' "
                "AND pg_has_role(current_user, tableowner, 'member'))"
            )
        )
    if privileged:
        raise RuntimeError(
            "DATABASE_URL uses a role that can bypass row level security. Use app_runtime."
        )


async def session_scope(factory: async_sessionmaker[AsyncSession]) -> AsyncIterator[AsyncSession]:
    async with factory() as session:
        yield session
