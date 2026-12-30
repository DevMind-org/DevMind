"""Redis client construction for run state and event pub/sub."""

from fastapi import Request
from redis.asyncio import Redis


def create_redis_client(redis_url: str) -> Redis:
    """Create an async Redis client from the configured URL."""
    return Redis.from_url(redis_url, decode_responses=True)


def get_redis(request: Request) -> Redis:
    """Return the Redis client initialized for the application lifetime."""
    client = getattr(request.app.state, "redis", None)
    if client is None:
        raise RuntimeError("Redis client is not initialized")
    return client
