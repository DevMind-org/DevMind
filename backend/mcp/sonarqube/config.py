from dataclasses import dataclass, field
from typing import Optional
from urllib.parse import urlparse

from backend.app.config import Settings, get_settings


@dataclass(frozen=True)
class SonarQubeConfig:
    url: str
    bootstrap_token: Optional[str] = field(repr=False)
    scanner_command: str
    docker_command: str
    mcp_image: str
    request_timeout_seconds: int
    scanner_timeout_seconds: int
    analysis_timeout_seconds: int
    poll_interval_seconds: float
    read_token: Optional[str] = field(default=None, repr=False)
    project_key: Optional[str] = None

    @classmethod
    def from_settings(cls, settings: Settings | None = None) -> "SonarQubeConfig":
        settings = settings or get_settings()
        url = settings.sonarqube_url.strip().rstrip("/")
        parsed_url = urlparse(url)
        if parsed_url.scheme not in {"http", "https"} or not parsed_url.netloc:
            raise ValueError("SONARQUBE_URL must be an absolute HTTP(S) URL")

        read_token = settings.sonarqube_token
        bootstrap_token = settings.sonarqube_bootstrap_token or read_token
        return cls(
            url=url,
            bootstrap_token=(bootstrap_token.get_secret_value() if bootstrap_token else None),
            scanner_command=settings.sonar_scanner_command,
            docker_command=settings.docker_command,
            mcp_image=settings.sonarqube_mcp_image,
            request_timeout_seconds=settings.sonarqube_request_timeout,
            scanner_timeout_seconds=settings.sonarqube_scanner_timeout,
            analysis_timeout_seconds=settings.sonarqube_analysis_timeout,
            poll_interval_seconds=settings.sonarqube_poll_interval,
            read_token=read_token.get_secret_value() if read_token else None,
            project_key=settings.sonarqube_project_key,
        )

    @classmethod
    def from_environment(cls) -> "SonarQubeConfig":
        """Compatibility alias for settings-backed MCP configuration."""
        return cls.from_settings()

    def require_bootstrap_token(self) -> str:
        if not self.bootstrap_token:
            raise ValueError(
                "Set SONARQUBE_BOOTSTRAP_TOKEN (or SONARQUBE_TOKEN) in application settings"
            )
        return self.bootstrap_token

    def require_read_token(self) -> str:
        """Return the least-privilege SonarQube token used by MCP read calls."""
        if not self.read_token:
            raise ValueError("Set SONARQUBE_TOKEN to a read-only token in application settings")
        return self.read_token


SONARQUBE_CONFIG = SonarQubeConfig.from_settings()
SONARQUBE_URL = SONARQUBE_CONFIG.url
SONARQUBE_TOKEN = SONARQUBE_CONFIG.bootstrap_token
