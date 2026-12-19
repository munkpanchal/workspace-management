from collections.abc import Awaitable, Callable
from typing import Annotated, Any

from fastapi import Header, Request
from fastapi.responses import JSONResponse

from app.api.deps import TenantContext
from app.schemas.common import StrictModel
from app.services import idempotency

IdempotencyKey = Annotated[
    str | None,
    Header(alias="Idempotency-Key", min_length=8, max_length=200, description="Retry-safe key"),
]


async def run_once(
    ctx: TenantContext,
    request: Request,
    body: StrictModel,
    key: str | None,
    work: Callable[[TenantContext], Awaitable[Any]],
) -> Any:
    """Runs `work` with the key claimed, or replays the stored response of an earlier success."""
    if key is None:
        return await work(ctx)
    digest = idempotency.request_hash(request.method, request.url.path, body)
    try:
        claimed = await idempotency.claim(ctx, key, digest)
    except idempotency.Replay as replay:
        return JSONResponse(replay.body, status_code=replay.status_code)
    return await work(claimed)
