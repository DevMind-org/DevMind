import os
from dataclasses import dataclass
from pathlib import Path
from typing import Optional
from urllib.parse import urlparse

try:
    from dotenv import load_dotenv
except ImportError:
    load_dotenv = None


if load_dotenv is not None:
    load_dotenv(Path(__file__).with_name(".env"), override=False)


def _positive_number(name: str, default: str, cast):
    value = cast(os.getenv(name, default))
    if value <= 0:
        raise ValueError(f"{name} must be greater than zero")
    return value


@dataclass(frozen=True)
class SonarQubeConfig:
    url: str
    bootstrap_token: Optional[str]
    scanner_command: str
    docker_command: str
    mcp_image: str
    request_timeout_seconds: int
    scanner_timeout_seconds: int
    analysis_timeout_seconds: int
    poll_interval_seconds: float

    @classmethod
    def from_environment(cls) -> "SonarQubeConfig":
        url = os.getenv("SONARQUBE_URL", "http://localhost:9000").strip().rstrip("/")
        parsed_url = urlparse(url)
        if parsed_url.scheme not in {"http", "https"} or not parsed_url.netloc:
            raise ValueError("SONARQUBE_URL must be an absolute HTTP(S) URL")

        token = os.getenv("SONARQUBE_BOOTSTRAP_TOKEN") or os.getenv("SONARQUBE_TOKEN")
        return cls(
            url=url,
            bootstrap_token=token.strip() if token else None,
            scanner_command=os.getenv("SONAR_SCANNER_COMMAND", "sonar-scanner"),
            docker_command=os.getenv("DOCKER_COMMAND", "docker"),
            mcp_image=os.getenv("SONARQUBE_MCP_IMAGE", "sonarsource/sonarqube-mcp:latest"),
            request_timeout_seconds=_positive_number("SONARQUBE_REQUEST_TIMEOUT", "30", int),
            scanner_timeout_seconds=_positive_number("SONARQUBE_SCANNER_TIMEOUT", "900", int),
            analysis_timeout_seconds=_positive_number("SONARQUBE_ANALYSIS_TIMEOUT", "600", int),
            poll_interval_seconds=_positive_number("SONARQUBE_POLL_INTERVAL", "2", float),
        )

    def require_bootstrap_token(self) -> str:
        if not self.bootstrap_token:
            raise ValueError(
                "Set SONARQUBE_BOOTSTRAP_TOKEN (or SONARQUBE_TOKEN) in the environment"
            )
        return self.bootstrap_token


SONARQUBE_CONFIG = SonarQubeConfig.from_environment()
SONARQUBE_URL = SONARQUBE_CONFIG.url
SONARQUBE_TOKEN = SONARQUBE_CONFIG.bootstrap_token