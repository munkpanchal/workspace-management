import asyncio
import logging

from sqlalchemy.ext.asyncio import async_sessionmaker

from app.core.config import get_settings
from app.db.session import make_engine
from app.services.retainer_billing import run_billing
from app.tasks.celery_app import celery_app

log = logging.getLogger(__name__)


async def _run() -> dict[str, int]:
    engine = make_engine(get_settings())
    try:
        summary = await run_billing(async_sessionmaker(engine, expire_on_commit=False))
    finally:
        await engine.dispose()
    return {
        "created": len(summary.created),
        "issued": summary.issued,
        "failed": summary.failed,
        "missed": summary.missed,
    }


@celery_app.task(name="retainers.bill_due")  # type: ignore[untyped-decorator]
def bill_due_retainers() -> dict[str, int]:
    result = asyncio.run(_run())
    log.info("retainer billing run: %s", result)
    return result
