from app.core.config import Settings
from app.core.config import settings
from app.db.session import engine
from sqlalchemy.engine import make_url
import pytest
from pydantic import ValidationError


def test_database_url_can_be_loaded_from_environment(monkeypatch):
    database_url = "postgresql+psycopg://inventory_user:example@localhost:5432/inventory_db"
    monkeypatch.setenv("DATABASE_URL", database_url)

    assert Settings().database_url == database_url


def test_sqlalchemy_engine_uses_the_configured_database_url():
    assert engine.url.render_as_string(hide_password=True) == make_url(settings.database_url).render_as_string(
        hide_password=True
    )


def test_placeholder_jwt_keys_are_rejected():
    for key in ("replace_with_a_random_secret_at_least_32_characters", "short"):
        try:
            Settings(_env_file=None, jwt_secret_key=key)
        except ValidationError:
            continue
        raise AssertionError("weak or placeholder JWT keys must be rejected")


def test_unsafe_auth_and_cors_settings_are_rejected():
    secure_key = "A" * 48
    for values in (
        {"jwt_secret_key": secure_key, "jwt_algorithm": "none"},
        {"jwt_secret_key": secure_key, "frontend_origin": "*"},
        {"jwt_secret_key": secure_key, "frontend_origin": "https://example.com/path"},
    ):
        with pytest.raises(ValidationError):
            Settings(_env_file=None, **values)
