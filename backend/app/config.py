"""Application settings loaded from environment variables."""

from functools import lru_cache

from pydantic import AliasChoices, Field, SecretStr
from pydantic_settings import BaseSettings, SettingsConfigDict


class Settings(BaseSettings):
    """Configuration for the API and its backing services."""

    model_config = SettingsConfigDict(
        env_file=".env",
        env_file_encoding="utf-8",
        extra="ignore",
        populate_by_name=True,
    )

    database_url: str = "postgresql+asyncpg://localhost/assistant"
    redis_url: str = "redis://localhost:6379/0"
    jwt_secret: SecretStr = SecretStr("")
    jwt_expire_minutes: int = Field(default=60, gt=0)
    frontend_origin: str = "http://localhost:5173"
    app_env: str = "development"
    ollama_base_url: str = "http://localhost:11434"
    ollama_timeout_seconds: float = Field(default=120, gt=0)
    docker_command: str = "docker"
    sandbox_image: str = "efficient-slm-sandbox:local"
    sandbox_timeout_s: int = Field(default=30, ge=1, le=300)
    sandbox_mem_mb: int = Field(default=512, ge=64, le=4096)
    github_personal_access_token: SecretStr | None = Field(
        default=None,
        validation_alias=AliasChoices("GITHUB_PERSONAL_ACCESS_TOKEN", "GITHUB_TOKEN"),
    )
    github_toolsets: str = "context,repos,issues,pull_requests"
    github_mcp_image: str = "ghcr.io/github/github-mcp-server"
    github_mcp_timeout_seconds: int = Field(
        default=60,
        gt=0,
        validation_alias="GITHUB_MCP_TIMEOUT_SECONDS",
    )
    github_mcp_max_items: int = Field(default=100, gt=0)
    github_mcp_max_file_chars: int = Field(default=20_000, gt=0)
    github_owner: str | None = None
    github_repo: str | None = None
    sonarqube_url: str = "http://localhost:9000"
    sonarqube_token: SecretStr | None = None
    sonarqube_bootstrap_token: SecretStr | None = None
    sonarqube_project_key: str | None = None
    sonarqube_mcp_image: str = "sonarsource/sonarqube-mcp:latest"
    sonar_scanner_command: str = "sonar-scanner"
    sonarqube_request_timeout: int = Field(default=30, gt=0)
    sonarqube_scanner_timeout: int = Field(default=900, gt=0)
    sonarqube_analysis_timeout: int = Field(default=600, gt=0)
    sonarqube_poll_interval: float = Field(default=2, gt=0)
    # Semgrep is the primary detector (local MCP container, no token).
    semgrep_mcp_image: str = "efficient-slm-semgrep-mcp:local"
    semgrep_config: str = "/app/rules"
    semgrep_timeout_seconds: int = Field(default=120, gt=0)


@lru_cache
def get_settings() -> Settings:
    """Return cached application settings."""
    return Settings()
