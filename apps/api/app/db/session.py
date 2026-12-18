import asyncio
import logging
from collections.abc import AsyncIterator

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
    return create_async_engine(str(settings.database_url), pool_pre_ping=True)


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


async def session_scope(factory: async_sessionmaker[AsyncSession]) -> AsyncIterator[AsyncSession]:
    async with factory() as session:
        yield session
