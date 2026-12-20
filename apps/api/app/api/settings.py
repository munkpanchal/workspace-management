from typing import Annotated

from fastapi import APIRouter, Depends, Request

from app.api.deps import TenantContext, require, tenant_context
from app.core.errors import AppError
from app.schemas.settings import SettingsOut, SettingsUpdate
from app.services import logo as logo_image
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


@router.put(
    "/settings/logo",
    operation_id="uploadLogo",
    openapi_extra={
        "requestBody": {
            "required": True,
            "content": {"image/png": {"schema": {"type": "string", "format": "binary"}}},
        }
    },
)
async def upload_logo(
    request: Request, ctx: Annotated[TenantContext, require("org:manage")]
) -> SettingsOut:
    """The image is the raw request body (PNG or JPEG), so no multipart dependency is needed."""
    if request.headers.get("content-type", "").split(";")[0].strip() not in {
        "image/png",
        "image/jpeg",
    }:
        raise AppError(415, "unsupported_media_type", "Send the logo as image/png or image/jpeg")
    chunks: list[bytes] = []
    size = 0
    async for chunk in request.stream():
        size += len(chunk)
        if size > logo_image.MAX_UPLOAD_BYTES:
            # Stop reading: an oversized body is refused before it is buffered in full.
            raise AppError(413, "payload_too_large", "Logo must be 512 KB or smaller")
        chunks.append(chunk)
    return await svc.set_logo(ctx, b"".join(chunks))


@router.delete("/settings/logo", operation_id="deleteLogo")
async def delete_logo(ctx: Annotated[TenantContext, require("org:manage")]) -> SettingsOut:
    return await svc.clear_logo(ctx)
