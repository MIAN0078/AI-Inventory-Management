from app.core.config import settings


class RedisUnavailable(RuntimeError):
    """Raised when Redis cannot be reached or its client dependency is missing."""


def ping_redis() -> bool:
    """Check Redis using the configured URL without connecting during app import."""
    try:
        from redis import Redis
        from redis.exceptions import RedisError
    except ImportError as exc:
        raise RedisUnavailable("The redis package is not installed") from exc

    client = Redis.from_url(settings.redis_url, decode_responses=True)
    try:
        return bool(client.ping())
    except RedisError as exc:
        raise RedisUnavailable("Redis is unavailable") from exc
    finally:
        client.close()
