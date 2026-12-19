"""Idempotency-Key support for POST /payments and POST /invoices.

The key is claimed inside the request's own transaction, so the claim, the work and the stored
response commit together or not at all. A retry after a failure therefore runs the work again,
and a retry after success gets the stored response. A concurrent duplicate waits on the unique
index until the first request finishes, then replays its response.
"""

import hashlib
import json
from dataclasses import replace
from typing import Any

from fastapi.encoders import jsonable_encoder
from sqlalchemy import text

from app.api.deps import TenantContext
from app.core.errors import AppError
from app.schemas.common import StrictModel


def request_hash(method: str, path: str, body: StrictModel) -> str:
    canonical = json.dumps(jsonable_encoder(body), sort_keys=True, separators=(",", ":"))
    return hashlib.sha256(f"{method} {path}\n{canonical}".encode()).hexdigest()


class Replay(Exception):
    def __init__(self, status_code: int, body: Any) -> None:
        self.status_code = status_code
        self.body = body


async def claim(ctx: TenantContext, key: str, digest: str) -> TenantContext:
    """Returns a context that remembers the claim. Raises Replay for a finished duplicate."""
    inserted = (
        await ctx.session.execute(
            text(
                "INSERT INTO idempotency_keys (org_id, key, request_hash) "
                "VALUES (:o, :k, :h) ON CONFLICT DO NOTHING RETURNING key"
            ),
            {"o": ctx.org_id, "k": key, "h": digest},
        )
    ).first()
    if inserted is None:
        row = (
            await ctx.session.execute(
                text(
                    "SELECT request_hash, status_code, response FROM idempotency_keys "
                    "WHERE org_id = :o AND key = :k"
                ),
                {"o": ctx.org_id, "k": key},
            )
        ).one()
        if row.request_hash != digest:
            raise AppError(
                422,
                "idempotency_key_reused",
                "This Idempotency-Key was already used for a different request",
            )
        raise Replay(row.status_code, row.response)
    return replace(ctx, idem=(key, digest))


async def commit(ctx: TenantContext, out: Any, status_code: int) -> None:
    """Store the response with the claim (when there is one) and commit."""
    if ctx.idem is not None:
        await ctx.session.execute(
            text(
                "UPDATE idempotency_keys SET status_code = :s, response = CAST(:r AS jsonb) "
                "WHERE org_id = :o AND key = :k"
            ),
            {
                "s": status_code,
                "r": json.dumps(jsonable_encoder(out)),
                "o": ctx.org_id,
                "k": ctx.idem[0],
            },
        )
    await ctx.session.commit()
