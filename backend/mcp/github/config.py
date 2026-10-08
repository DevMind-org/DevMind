import os
from dataclasses import dataclass, field
from typing import Optional, Tuple


DEFAULT_TOOLSETS = (
	"context",
	"repos",
	"issues",
	"pull_requests",
	"actions",
	"code_security",
	"dependabot",
)
SUPPORTED_TOOLSETS = frozenset(DEFAULT_TOOLSETS)


def _positive_int(name: str, default: str) -> int:
	value = int(os.getenv(name, default))
	if value <= 0:
		raise ValueError(f"{name} must be greater than zero")
	return value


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
	def from_environment(cls) -> "GitHubConfig":
		requested_toolsets = tuple(
			item.strip()
			for item in os.getenv("GITHUB_TOOLSETS", ",".join(DEFAULT_TOOLSETS)).split(",")
			if item.strip()
		)
		unsupported = set(requested_toolsets) - SUPPORTED_TOOLSETS
		if unsupported:
			raise ValueError(
				"Unsupported GITHUB_TOOLSETS: " + ", ".join(sorted(unsupported))
			)

		token = os.getenv("GITHUB_PERSONAL_ACCESS_TOKEN")
		return cls(
			token=token.strip() if token else None,
			docker_command=os.getenv("DOCKER_COMMAND", "docker"),
			mcp_image=os.getenv("GITHUB_MCP_IMAGE", "ghcr.io/github/github-mcp-server"),
			toolsets=requested_toolsets,
			timeout_seconds=_positive_int("GITHUB_MCP_TIMEOUT_SECONDS", "60"),
			max_items=_positive_int("GITHUB_MCP_MAX_ITEMS", "100"),
			max_file_chars=_positive_int("GITHUB_MCP_MAX_FILE_CHARS", "20000"),
			owner=os.getenv("GITHUB_OWNER"),
			repo=os.getenv("GITHUB_REPO"),
		)

	def require_token(self) -> str:
		if not self.token:
			raise ValueError(
				"Set GITHUB_PERSONAL_ACCESS_TOKEN in the environment before connecting"
			)
		return self.token


GITHUB_CONFIG = GitHubConfig.from_environment()
