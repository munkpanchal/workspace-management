from unittest.mock import AsyncMock

import httpx
import pytest
from fastapi import FastAPI

from app.main import create_app


class _FailingEngine:
    def connect(self) -> object:
        raise RuntimeError("db down")


def _app(db_ok: bool, redis_ok: bool) -> FastAPI:
    app = create_app()
    app.state.engine = _FailingEngine() if not db_ok else _OkEngine()
    redis = AsyncMock()
    if not redis_ok:
        redis.ping.side_effect = RuntimeError("redis down")
    app.state.redis = redis
    return app


class _OkConn:
    async def __aenter__(self) -> "_OkConn":
        return self

    async def __aexit__(self, *_: object) -> None:
        return None

    async def execute(self, *_: object) -> None:
        return None


class _OkEngine:
    def connect(self) -> _OkConn:
        return _OkConn()


def _client(app: FastAPI) -> httpx.AsyncClient:
    return httpx.AsyncClient(transport=httpx.ASGITransport(app=app), base_url="http://test")


async def test_healthz_at_root_and_versioned() -> None:
    async with _client(_app(True, True)) as c:
        for path in ("/healthz", "/api/v1/healthz"):
            r = await c.get(path)
            assert r.status_code == 200
            assert r.json() == {"status": "ok"}
            assert r.headers["x-request-id"]


@pytest.mark.parametrize(
    ("db", "redis", "code"), [(True, True, 200), (False, True, 503), (True, False, 503)]
)
async def test_readyz(db: bool, redis: bool, code: int) -> None:
    async with _client(_app(db, redis)) as c:
        r = await c.get("/readyz")
        assert r.status_code == code
        assert r.json()["database"] is db
        assert r.json()["redis"] is redis


async def test_error_shape_has_request_id() -> None:
    async with _client(_app(True, True)) as c:
        r = await c.get("/nope", headers={"x-request-id": "abcdefgh12345"})
        body = r.json()["error"]
        assert r.status_code == 404
        assert set(body) == {"code", "message", "details", "request_id"}
        assert body["request_id"] == "abcdefgh12345"
