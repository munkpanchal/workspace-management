from typing import Annotated

from fastapi import APIRouter, Depends

from app.api.deps import TenantContext, require, tenant_context
from app.schemas.settings import SettingsOut, SettingsUpdate
from app.services import org_settings as svc

router = APIRouter(prefix="/orgs/{org_id}", tags=["settings"])


@router.get("/settings", operation_id="getSettings")
async def get_settings(ctx: Annotated[TenantContext, Depends(tenant_context)]) -> SettingsOut:
    # Any active member may read: invoice defaults and the prefix are shown across the app.
    return await svc.get_settings(ctx)


@router.put("/settings", operation_id="updateSettings")
async def update_settings(
    body: SettingsUpdate, ctx: Annotated[TenantContext, require("org:manage")]
) -> SettingsOut:
    return await svc.update_settings(ctx, body)
