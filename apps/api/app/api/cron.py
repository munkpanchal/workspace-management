"""Scheduled jobs over HTTP, for hosts with no beat process (Vercel Cron).

Off unless CRON_SECRET is set. The scheduler sends it as a bearer token.
"""

import hmac
import logging

from fastapi import APIRouter, Depends, Request
from sqlalchemy import text

from app.api.deps import SettingsDep
from app.core.errors import not_found, unauthorized
from app.services.retainer_billing import run_billing

log = logging.getLogger(__name__)


def _authorize(request: Request, settings: SettingsDep) -> None:
    if settings.cron_secret is None:
        raise not_found()
    expected = f"Bearer {settings.cron_secret.get_secret_value()}"
    given = request.headers.get("authorization", "")
    if not hmac.compare_digest(given.encode(), expected.encode()):
        raise unauthorized()


router = APIRouter(prefix="/cron", include_in_schema=False, dependencies=[Depends(_authorize)])


@router.get("/bill-retainers")
async def bill_retainers(request: Request) -> dict[str, int]:
    summary = await run_billing(request.app.state.session_factory)
    result = {
        "created": len(summary.created),
        "issued": summary.issued,
        "failed": summary.failed,
        "missed": summary.missed,
    }
    log.info("retainer billing run: %s", result)
    return result


@router.get("/purge-idempotency-keys")
async def purge_idempotency_keys(request: Request) -> dict[str, int]:
    async with request.app.state.engine.begin() as conn:
        removed = int((await conn.execute(text("SELECT purge_idempotency_keys()"))).scalar_one())
    log.info("purged %d expired idempotency keys", removed)
    return {"removed": removed}
