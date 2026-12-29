"""Semgrep MCP configuration (local container, no token required)."""

from dataclasses import dataclass

from backend.app.config import Settings, get_settings


@dataclass(frozen=True)
class SemgrepConfig:
    docker_command: str
    mcp_image: str
    config: str
    timeout_seconds: int

    @classmethod
    def from_settings(cls, settings: Settings | None = None) -> "SemgrepConfig":
        settings = settings or get_settings()
        return cls(
            docker_command=settings.docker_command,
            mcp_image=settings.semgrep_mcp_image,
            config=settings.semgrep_config,
            timeout_seconds=settings.semgrep_timeout_seconds,
        )

    @classmethod
    def from_environment(cls) -> "SemgrepConfig":
        return cls.from_settings()


SEMGREP_CONFIG = SemgrepConfig.from_settings()
