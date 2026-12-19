import asyncio
import logging

from sqlalchemy import text
from sqlalchemy.ext.asyncio import create_async_engine

from app.core.config import get_settings
from app.tasks.celery_app import celery_app

log = logging.getLogger(__name__)


# The 7-day retention lives in the database function from migration 0007, which is the real limit.
async def purge_idempotency_keys() -> int:
    engine = create_async_engine(str(get_settings().database_url))
    try:
        async with engine.begin() as conn:
            return int((await conn.execute(text("SELECT purge_idempotency_keys()"))).scalar_one())
    finally:
        await engine.dispose()


@celery_app.task(name="maintenance.purge_idempotency_keys")  # type: ignore[untyped-decorator]
def purge_idempotency_keys_task() -> int:
    removed = asyncio.run(purge_idempotency_keys())
    log.info("purged %d expired idempotency keys", removed)
    return removed
