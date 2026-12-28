"""File storage behind one small interface: S3-compatible or Vercel Blob when hosted, a directory in
dev/tests.

Keys are always built by the caller from the organization id (see `org_key`), never from user
input, and are validated here so a bad key cannot escape the storage root.
"""

import base64
import hashlib
import hmac
import re
import time
import uuid
from functools import lru_cache
from pathlib import Path
from typing import Protocol

import boto3
from botocore.config import Config
from vercel.blob import sync as blob

from app.core.config import Settings, get_settings

_KEY = re.compile(r"^orgs/[0-9a-f-]{36}/[a-z0-9_]+/[A-Za-z0-9._-]+$")


def org_key(org_id: uuid.UUID, kind: str, name: str) -> str:
    key = f"orgs/{org_id}/{kind}/{name}"
    if not _KEY.fullmatch(key):
        raise ValueError("invalid storage key")
    return key


def key_org(key: str) -> uuid.UUID:
    """The organization a key belongs to; callers compare it with the caller's organization."""
    if not _KEY.fullmatch(key):
        raise ValueError("invalid storage key")
    return uuid.UUID(key.split("/")[1])


class Storage(Protocol):
    def put(self, key: str, data: bytes, content_type: str) -> None: ...
    def get(self, key: str) -> bytes | None: ...
    def download_url(self, key: str, filename: str, ttl_seconds: int) -> str: ...


def _sign(secret: str, key: str, expires: int, filename: str) -> str:
    msg = f"{key}\n{expires}\n{filename}".encode()
    return base64.urlsafe_b64encode(
        hmac.new(secret.encode(), msg, hashlib.sha256).digest()
    ).decode()


class SignedLinkStorage:
    """Downloads go through /api/v1/files with HMAC-signed expiring URLs."""

    def __init__(self, secret: str) -> None:
        self._secret = secret

    def get(self, key: str) -> bytes | None:
        raise NotImplementedError

    def download_url(self, key: str, filename: str, ttl_seconds: int) -> str:
        from urllib.parse import quote

        expires = int(time.time()) + ttl_seconds
        sig = _sign(self._secret, key, expires, filename)
        return (
            f"/api/v1/files?key={quote(key, safe='')}&expires={expires}"
            f"&filename={quote(filename, safe='')}&sig={quote(sig, safe='')}"
        )

    def verify(self, key: str, expires: int, filename: str, sig: str) -> bool:
        if expires < time.time():
            return False
        return hmac.compare_digest(sig, _sign(self._secret, key, expires, filename))


class LocalStorage(SignedLinkStorage):
    """A directory of files."""

    def __init__(self, root: Path, secret: str) -> None:
        super().__init__(secret)
        self._root = root.resolve()

    def _path(self, key: str) -> Path:
        if not _KEY.fullmatch(key):
            raise ValueError("invalid storage key")
        path = (self._root / key).resolve()
        if not path.is_relative_to(self._root):
            raise ValueError("invalid storage key")
        return path

    def put(self, key: str, data: bytes, content_type: str) -> None:  # noqa: ARG002
        path = self._path(key)
        path.parent.mkdir(parents=True, exist_ok=True)
        tmp = path.with_name(f".{path.name}.{uuid.uuid4().hex}.tmp")
        tmp.write_bytes(data)
        tmp.replace(path)  # atomic: readers never see a half-written file

    def get(self, key: str) -> bytes | None:
        path = self._path(key)
        return path.read_bytes() if path.is_file() else None


class BlobStorage(SignedLinkStorage):
    """A private Vercel Blob store. The SDK reads BLOB_READ_WRITE_TOKEN from the environment.

    Blobs are never linked to directly, so every download passes the signed-URL check.
    """

    def put(self, key: str, data: bytes, content_type: str) -> None:
        if not _KEY.fullmatch(key):
            raise ValueError("invalid storage key")
        blob.put_blob(key, data, access="private", content_type=content_type, allow_overwrite=True)

    def get(self, key: str) -> bytes | None:
        if not _KEY.fullmatch(key):
            raise ValueError("invalid storage key")
        try:
            return blob.get_blob(key, access="private").body
        except blob.BlobNotFoundError:
            return None


class S3Storage:
    def __init__(self, settings: Settings) -> None:
        if not (settings.s3_bucket and settings.s3_access_key and settings.s3_secret_key):
            raise RuntimeError("S3 storage needs S3_BUCKET, S3_ACCESS_KEY and S3_SECRET_KEY")
        self._bucket = settings.s3_bucket
        self._client = boto3.client(
            "s3",
            endpoint_url=settings.s3_endpoint_url,
            region_name=settings.s3_region,
            aws_access_key_id=settings.s3_access_key.get_secret_value(),
            aws_secret_access_key=settings.s3_secret_key.get_secret_value(),
            config=Config(signature_version="s3v4", s3={"addressing_style": "path"}),
        )

    def put(self, key: str, data: bytes, content_type: str) -> None:
        self._client.put_object(Bucket=self._bucket, Key=key, Body=data, ContentType=content_type)

    def get(self, key: str) -> bytes | None:
        try:
            return self._client.get_object(Bucket=self._bucket, Key=key)["Body"].read()
        except self._client.exceptions.NoSuchKey:
            return None

    def download_url(self, key: str, filename: str, ttl_seconds: int) -> str:
        return self._client.generate_presigned_url(
            "get_object",
            Params={
                "Bucket": self._bucket,
                "Key": key,
                "ResponseContentDisposition": f'attachment; filename="{filename}"',
            },
            ExpiresIn=ttl_seconds,
        )


@lru_cache
def get_storage() -> Storage:
    settings = get_settings()
    if settings.storage_backend == "blob":
        return BlobStorage(settings.jwt_secret)
    if settings.storage_backend == "s3":
        return S3Storage(settings)
    return LocalStorage(Path(settings.storage_local_dir), settings.jwt_secret)
