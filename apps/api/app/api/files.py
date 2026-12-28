from typing import Annotated

from fastapi import APIRouter, Query, Response

from app.core.errors import not_found
from app.core.storage import SignedLinkStorage, get_storage

router = APIRouter(tags=["files"])


@router.get("/files", include_in_schema=False)
async def download(
    key: Annotated[str, Query(max_length=300)],
    expires: int,
    filename: Annotated[str, Query(max_length=100, pattern=r"^[A-Za-z0-9._-]+$")],
    sig: Annotated[str, Query(max_length=100)],
) -> Response:
    """Signed link for local and Blob storage: valid for minutes, tied to one file.

    The URL is only ever issued after an authorization check, and the HMAC covers the key, the
    expiry and the file name, so none of them can be altered.
    """
    storage = get_storage()
    if not isinstance(storage, SignedLinkStorage) or not storage.verify(
        key, expires, filename, sig
    ):
        raise not_found()
    data = storage.get(key)
    if data is None:
        raise not_found()
    return Response(
        data,
        media_type="application/pdf",
        headers={
            "Content-Disposition": f'attachment; filename="{filename}"',
            "Cache-Control": "private, no-store",
            "X-Content-Type-Options": "nosniff",
        },
    )
