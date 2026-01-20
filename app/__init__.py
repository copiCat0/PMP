"""PMP MCP Server application package."""

import redis

import config

# Redis connection pool
_redis_client = None


def get_redis() -> redis.Redis:
    """Get Redis client instance (singleton)."""
    global _redis_client
    if _redis_client is None:
        _redis_client = redis.from_url(
            config.REDIS_URL,
            decode_responses=True
        )
    return _redis_client
