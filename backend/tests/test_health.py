from fastapi import HTTPException
from sqlalchemy.exc import SQLAlchemyError

from app.main import app, health_check, readiness_check


def test_health_endpoint_is_registered_and_returns_ok():
    assert "/health" in app.openapi()["paths"]
    assert health_check() == {"status": "ok"}


def test_readiness_requires_a_database_connection(monkeypatch):
    from app.main import engine

    def unavailable_connection():
        raise SQLAlchemyError("database unavailable")

    monkeypatch.setattr(engine, "connect", unavailable_connection)
    try:
        readiness_check()
    except HTTPException as exc:
        assert exc.status_code == 503
        assert exc.detail == "A required service is unavailable"
    else:
        raise AssertionError("readiness should fail when the database is unavailable")


def test_readiness_checks_database_and_redis(monkeypatch):
    from app.main import engine

    class Connection:
        def __enter__(self):
            return self

        def __exit__(self, *_args):
            return None

        def execute(self, _statement):
            return 1

    monkeypatch.setattr(engine, "connect", Connection)
    monkeypatch.setattr("app.main.ping_redis", lambda: True)

    assert readiness_check() == {"status": "ready", "database": "ok", "redis": "ok"}
