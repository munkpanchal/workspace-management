"""Logo upload checks. The upload is decoded and re-encoded, never stored as sent.

Re-encoding drops metadata and anything appended to the file, and means only a real raster image
can reach the PDF renderer. SVG is refused on purpose: it can reference external resources.
"""

import hashlib
import uuid
from io import BytesIO

from PIL import Image, UnidentifiedImageError

from app.core.storage import get_storage, key_org
from app.services.common import field_errors

MAX_UPLOAD_BYTES = 512 * 1024
_MAX_SOURCE_SIDE = 4000
_MAX_STORED_SIDE = 800


def normalise(raw: bytes) -> bytes:
    if not raw:
        raise field_errors({"logo": "Choose an image file"})
    if len(raw) > MAX_UPLOAD_BYTES:
        raise field_errors({"logo": "Logo must be 512 KB or smaller"})
    try:
        with Image.open(BytesIO(raw)) as probe:
            if probe.format not in {"PNG", "JPEG"}:
                raise field_errors({"logo": "Use a PNG or JPEG image"})
            if max(probe.size) > _MAX_SOURCE_SIDE or min(probe.size) < 16:
                raise field_errors({"logo": "Image must be between 16 and 4000 pixels"})
            image = probe.convert("RGBA")
    except (UnidentifiedImageError, OSError, Image.DecompressionBombError):
        raise field_errors({"logo": "That file is not a readable PNG or JPEG"}) from None
    image.thumbnail((_MAX_STORED_SIDE, _MAX_STORED_SIDE))
    out = BytesIO()
    image.save(out, format="PNG", optimize=True)
    return out.getvalue()


def digest(png: bytes) -> str:
    return hashlib.sha256(png).hexdigest()[:40]


def stored(key: object, org_id: uuid.UUID) -> bytes | None:
    """A logo's bytes, or None when there is none or the key belongs to another tenant."""
    if not isinstance(key, str) or key_org(key) != org_id:
        return None
    return get_storage().get(key)
