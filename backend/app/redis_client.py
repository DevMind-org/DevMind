"""Redis client construction for run state and event pub/sub."""

from redis.asyncio import Redis


def create_redis_client(redis_url: str) -> Redis:
    """Create an async Redis client from the configured URL."""
    return Redis.from_url(redis_url, decode_responses=True)
