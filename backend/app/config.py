"""Application settings loaded from environment variables."""

from functools import lru_cache

from pydantic import Field, SecretStr
from pydantic_settings import BaseSettings, SettingsConfigDict


class Settings(BaseSettings):
    """Configuration for the API and its backing services."""

    model_config = SettingsConfigDict(
        env_file=".env",
        env_file_encoding="utf-8",
        extra="ignore",
    )

    database_url: str = "postgresql+asyncpg://localhost/assistant"
    redis_url: str = "redis://localhost:6379/0"
    jwt_secret: SecretStr = SecretStr("")
    jwt_expire_minutes: int = Field(default=60, gt=0)
    frontend_origin: str = "http://localhost:5173"
    app_env: str = "development"
    ollama_base_url: str = "http://localhost:11434"
    ollama_timeout_seconds: float = Field(default=120, gt=0)


@lru_cache
def get_settings() -> Settings:
    """Return cached application settings."""
    return Settings()
