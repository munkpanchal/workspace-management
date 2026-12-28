"""Superadmin operations. The database functions re-check the superadmin themselves."""

import uuid

from sqlalchemy import text
from sqlalchemy.ext.asyncio import AsyncSession

from app.core.errors import not_found
from app.core.logging import request_id_var
from app.schemas.common import Page
from app.schemas.platform import PlatformOrgOut


async def list_orgs(
    s: AsyncSession, *, q: str | None, page: int, limit: int
) -> Page[PlatformOrgOut]:
    rows = (
        await s.execute(
            text("SELECT * FROM platform_list_orgs(:q, :limit, :offset)"),
            {"q": q or None, "limit": limit, "offset": (page - 1) * limit},
        )
    ).all()
    return Page(
        items=[PlatformOrgOut.model_validate(r, from_attributes=True) for r in rows],
        total=rows[0].total if rows else 0,
        page=page,
        limit=limit,
    )


async def set_suspended(s: AsyncSession, org_id: uuid.UUID, suspended: bool) -> None:
    found = await s.scalar(
        text("SELECT platform_set_org_suspended(:org, :suspended, :request_id)"),
        {"org": org_id, "suspended": suspended, "request_id": request_id_var.get()},
    )
    if not found:
        raise not_found()
    await s.commit()
