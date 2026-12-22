import sys
from types import ModuleType

from app.core.config import settings
from app.core.redis import ping_redis


def test_redis_ping_uses_the_configured_url(monkeypatch):
    calls = []

    class RedisError(Exception):
        pass

    class FakeRedis:
        @classmethod
        def from_url(cls, url, **options):
            calls.append((url, options))
            return cls()

        def ping(self):
            return True

        def close(self):
            return None

    redis_module = ModuleType("redis")
    redis_module.__path__ = []
    redis_module.Redis = FakeRedis
    exceptions_module = ModuleType("redis.exceptions")
    exceptions_module.RedisError = RedisError
    monkeypatch.setitem(sys.modules, "redis", redis_module)
    monkeypatch.setitem(sys.modules, "redis.exceptions", exceptions_module)

    assert ping_redis() is True
    assert calls == [(settings.redis_url, {"decode_responses": True})]
