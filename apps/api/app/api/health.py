import logging
from typing import Literal

from fastapi import APIRouter, Request, Response
from pydantic import BaseModel
from sqlalchemy import text

log = logging.getLogger(__name__)
router = APIRouter(tags=["health"])


class Health(BaseModel):
    status: Literal["ok"]


class Readiness(BaseModel):
    status: Literal["ok", "unavailable"]
    database: bool
    redis: bool


@router.get("/healthz", operation_id="healthz")
async def healthz() -> Health:
    return Health(status="ok")


@router.get("/readyz", operation_id="readyz", responses={503: {"model": Readiness}})
async def readyz(request: Request, response: Response) -> Readiness:
    db_ok = redis_ok = False
    try:
        async with request.app.state.engine.connect() as conn:
            await conn.execute(text("SELECT 1"))
        db_ok = True
    except Exception:
        log.warning("readiness: database check failed")
    try:
        await request.app.state.redis.ping()
        redis_ok = True
    except Exception:
        log.warning("readiness: redis check failed")
    ok = db_ok and redis_ok
    if not ok:
        response.status_code = 503
    return Readiness(status="ok" if ok else "unavailable", database=db_ok, redis=redis_ok)
