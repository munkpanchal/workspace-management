import hashlib
import logging

from redis.asyncio import Redis
from redis.exceptions import RedisError

from app.core.errors import AppError

log = logging.getLogger(__name__)


def email_key(email: str) -> str:
    """Hash so no address is stored in Redis keys."""
    return hashlib.sha256(email.strip().lower().encode()).hexdigest()[:32]


class RateLimiter:
    """Fixed-window counters. Fails closed: if Redis is down, auth endpoints refuse."""

    def __init__(self, redis: Redis) -> None:
        self.redis = redis

    async def hit(self, key: str, limit: tuple[int, int]) -> None:
        max_attempts, window = limit
        try:
            async with self.redis.pipeline(transaction=True) as pipe:
                pipe.incr(key)
                pipe.expire(key, window, nx=True)
                pipe.ttl(key)
                count, _, ttl = await pipe.execute()
        except RedisError as exc:
            log.error("rate limiter unavailable")
            raise AppError(
                503, "rate_limiter_unavailable", "Service temporarily unavailable"
            ) from exc
        if count > max_attempts:
            retry = max(int(ttl), 1)
            raise AppError(
                429,
                "rate_limited",
                "Too many attempts, try again later",
                headers={"Retry-After": str(retry)},
            )
