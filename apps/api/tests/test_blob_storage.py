import uuid
from typing import Any

import pytest
from vercel.blob import sync as blob

from app.core.storage import BlobStorage, org_key

SECRET = "s" * 32
KEY = org_key(uuid.uuid4(), "invoices", "a.pdf")


def test_blob_files_are_private_and_may_be_rewritten(monkeypatch: pytest.MonkeyPatch) -> None:
    calls: list[tuple[tuple[Any, ...], dict[str, Any]]] = []
    monkeypatch.setattr(blob, "put_blob", lambda *a, **k: calls.append((a, k)))
    BlobStorage(SECRET).put(KEY, b"%PDF", "application/pdf")
    assert calls == [
        (
            (KEY, b"%PDF"),
            {"access": "private", "content_type": "application/pdf", "allow_overwrite": True},
        )
    ]


def test_a_missing_blob_is_none(monkeypatch: pytest.MonkeyPatch) -> None:
    def missing(*_: object, **__: object) -> None:
        raise blob.BlobNotFoundError()

    monkeypatch.setattr(blob, "get_blob", missing)
    assert BlobStorage(SECRET).get(KEY) is None


def test_blob_links_are_signed_and_keys_are_validated() -> None:
    storage = BlobStorage(SECRET)
    assert storage.download_url(KEY, "a.pdf", 60).startswith("/api/v1/files?key=orgs%2F")
    with pytest.raises(ValueError):
        storage.put("../escape", b"x", "application/pdf")
    with pytest.raises(ValueError):
        storage.get("orgs/../x")
