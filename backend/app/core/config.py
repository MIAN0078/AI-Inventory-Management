from pathlib import Path
from urllib.parse import urlsplit

from pydantic import Field, field_validator
from pydantic_settings import BaseSettings, SettingsConfigDict

PROJECT_ROOT = Path(__file__).resolve().parents[3]


class Settings(BaseSettings):
    database_url: str = "postgresql+psycopg://inventory_user:local_dev_change_me@localhost:5432/inventory_db"
    redis_url: str = "redis://:local_redis_change_me@localhost:6379/0"
    jwt_secret_key: str = Field(min_length=32)
    jwt_algorithm: str = "HS256"
    access_token_expire_minutes: int = Field(default=30, ge=1, le=1440)
    access_token_cookie_name: str = "stockwise_access_token"
    secure_cookies: bool = True
    frontend_origin: str = "http://localhost:3000"

    @field_validator("jwt_secret_key")
    @classmethod
    def reject_placeholder_jwt_secret(cls, value: str) -> str:
        normalized = value.strip().lower()
        if any(marker in normalized for marker in ("replace", "development_only", "change_me")):
            raise ValueError("JWT_SECRET_KEY must be a generated secret, not an example placeholder")
        return value

    @field_validator("jwt_algorithm")
    @classmethod
    def restrict_jwt_algorithm(cls, value: str) -> str:
        if value not in {"HS256", "HS384", "HS512"}:
            raise ValueError("JWT_ALGORITHM must be HS256, HS384, or HS512")
        return value

    @field_validator("frontend_origin")
    @classmethod
    def validate_frontend_origin(cls, value: str) -> str:
        parsed = urlsplit(value)
        if (
            parsed.scheme not in {"http", "https"}
            or not parsed.hostname
            or parsed.username is not None
            or parsed.password is not None
            or parsed.path not in {"", "/"}
            or parsed.query
            or parsed.fragment
        ):
            raise ValueError("FRONTEND_ORIGIN must be one exact HTTP(S) origin")
        return value.rstrip("/")

    model_config = SettingsConfigDict(
        env_file=(str(PROJECT_ROOT / "backend" / ".env"), str(PROJECT_ROOT / ".env")),
        env_file_encoding="utf-8",
        extra="ignore",
    )


settings = Settings()
