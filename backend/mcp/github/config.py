from dataclasses import dataclass, field
from typing import Optional, Tuple

from backend.app.config import Settings, get_settings


DEFAULT_TOOLSETS = (
	"context",
	"repos",
	"issues",
	"pull_requests",
)
SUPPORTED_TOOLSETS = frozenset(DEFAULT_TOOLSETS)


@dataclass(frozen=True)
class GitHubConfig:
	token: Optional[str] = field(default=None, repr=False)
	docker_command: str = "docker"
	mcp_image: str = "ghcr.io/github/github-mcp-server"
	toolsets: Tuple[str, ...] = DEFAULT_TOOLSETS
	read_only: bool = True
	timeout_seconds: int = 60
	max_items: int = 100
	max_file_chars: int = 20000
	owner: Optional[str] = None
	repo: Optional[str] = None

	@classmethod
	def from_settings(cls, settings: Settings | None = None) -> "GitHubConfig":
		settings = settings or get_settings()
		requested_toolsets = tuple(
			item.strip()
			for item in settings.github_toolsets.split(",")
			if item.strip()
		)
		unsupported = set(requested_toolsets) - SUPPORTED_TOOLSETS
		if unsupported:
			raise ValueError("Unsupported GITHUB_TOOLSETS: " + ", ".join(sorted(unsupported)))

		token = settings.github_personal_access_token
		return cls(
			token=token.get_secret_value() if token else None,
			docker_command=settings.docker_command,
			mcp_image=settings.github_mcp_image,
			toolsets=requested_toolsets,
			timeout_seconds=settings.github_mcp_timeout_seconds,
			max_items=settings.github_mcp_max_items,
			max_file_chars=settings.github_mcp_max_file_chars,
			owner=settings.github_owner,
			repo=settings.github_repo,
		)

	@classmethod
	def from_environment(cls) -> "GitHubConfig":
		"""Compatibility alias for settings-backed MCP configuration."""
		return cls.from_settings()

	def require_token(self) -> str:
		if not self.token:
			raise ValueError(
				"Set GITHUB_TOKEN (or GITHUB_PERSONAL_ACCESS_TOKEN) before connecting"
			)
		return self.token


GITHUB_CONFIG = GitHubConfig.from_settings()
