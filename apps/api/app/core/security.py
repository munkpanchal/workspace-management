import asyncio
import hashlib
import secrets
import uuid
from datetime import UTC, datetime, timedelta

import jwt
from argon2 import PasswordHasher
from argon2.exceptions import InvalidHashError, VerificationError

from app.core.config import Settings
from app.core.errors import AppError, unauthorized

_hasher = PasswordHasher()  # argon2id by default
_DUMMY_HASH = _hasher.hash("timing-equalisation-only")
JWT_ALG = "HS256"


async def hash_password(password: str) -> str:
    return await asyncio.to_thread(_hasher.hash, password)


async def verify_password(stored_hash: str | None, password: str) -> bool:
    """Always spends one argon2 verification so unknown users take as long as known ones."""
    target = stored_hash or _DUMMY_HASH
    try:
        ok = await asyncio.to_thread(_hasher.verify, target, password)
    except (VerificationError, InvalidHashError):
        return False
    return ok and stored_hash is not None


def sha256_hex(value: str) -> str:
    return hashlib.sha256(value.encode()).hexdigest()


def new_opaque_token() -> str:
    return secrets.token_urlsafe(32)  # 256 bits


def create_access_token(settings: Settings, user_id: uuid.UUID) -> str:
    now = datetime.now(UTC)
    claims = {
        "sub": str(user_id),
        "iat": now,
        "exp": now + timedelta(minutes=settings.access_token_ttl_minutes),
        "jti": uuid.uuid4().hex,
    }
    return jwt.encode(claims, settings.jwt_secret, algorithm=JWT_ALG)


def decode_access_token(settings: Settings, token: str) -> uuid.UUID:
    try:
        claims = jwt.decode(
            token,
            settings.jwt_secret,
            algorithms=[JWT_ALG],
            options={"require": ["sub", "iat", "exp", "jti"]},
        )
        return uuid.UUID(claims["sub"])
    except (jwt.PyJWTError, ValueError) as exc:
        raise unauthorized("Invalid or expired token") from exc


def csrf_guard_ok(origin: str | None, header: str | None, allowed: frozenset[str]) -> bool:
    return header == "fetch" and origin is not None and origin in allowed


def require_csrf(origin: str | None, header: str | None, allowed: frozenset[str]) -> None:
    if not csrf_guard_ok(origin, header, allowed):
        raise AppError(403, "csrf_rejected", "Request origin was rejected")
