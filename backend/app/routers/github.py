"""GitHub repository listing via MCP (read-only)."""

from typing import Annotated

from fastapi import APIRouter, Depends, HTTPException, Query, status
from pydantic import BaseModel, ConfigDict

from backend.app.config import Settings, get_settings
from backend.app.dependencies import get_current_user
from backend.app.models import User

router = APIRouter(prefix="/github", tags=["github"])


class GitHubStatus(BaseModel):
    configured: bool


def _configured(settings: Settings) -> bool:
    token = settings.github_personal_access_token
    return bool(token and token.get_secret_value().strip())


@router.get("/status")
async def github_status(
    current_user: Annotated[User, Depends(get_current_user)],
    settings: Annotated[Settings, Depends(get_settings)],
) -> GitHubStatus:
    """Report local token configuration without contacting GitHub or exposing credentials."""
    return GitHubStatus(configured=_configured(settings))


class GitHubRepoResponse(BaseModel):
    """One repository accessible to the configured GitHub token."""

    model_config = ConfigDict(from_attributes=True)

    full_name: str
    name: str
    html_url: str | None = None
    description: str | None = None
    language: str | None = None
    private: bool = False
    default_branch: str | None = None
    updated_at: str | None = None


@router.get("/repos", response_model=list[GitHubRepoResponse])
async def list_github_repos(
    current_user: Annotated[User, Depends(get_current_user)],
    settings: Annotated[Settings, Depends(get_settings)],
    query: Annotated[str, Query(min_length=1)] = "user:@me",
) -> list[GitHubRepoResponse]:
    """List repositories visible to the backend GitHub token via MCP.

    Uses the secured runtime (`github.search_repositories`, allow-listed for
    `code_analysis`) so policy and audit apply as for agent tool calls.
    Without credentials the list is empty. When configured, an MCP
    failure surfaces as 502 without exposing the upstream error.
    """
    if not _configured(settings):
        return []

    from backend.agents.runtime import call_tool

    try:
        result = await call_tool(
            "github.search_repositories",
            {"query": query},
            agent="code_analysis",
            run_id=None,
        )
    except Exception as exc:  # noqa: BLE001 - surfaced as a clean API error below
        raise HTTPException(
            status_code=status.HTTP_502_BAD_GATEWAY,
            detail="GitHub is unavailable. Check the server configuration or retry later.",
        ) from exc

    items = result.get("items") if isinstance(result, dict) else None
    if not isinstance(items, list):
        return []

    repos: list[GitHubRepoResponse] = []
    for item in items:
        if not isinstance(item, dict):
            continue
        full_name = item.get("full_name") or item.get("name")
        if not isinstance(full_name, str) or not full_name:
            continue
        repos.append(
            GitHubRepoResponse(
                full_name=full_name,
                name=str(item.get("name") or full_name.split("/")[-1]),
                html_url=item.get("html_url") if isinstance(item.get("html_url"), str) else None,
                description=(
                    item.get("description")
                    if isinstance(item.get("description"), str)
                    else None
                ),
                language=item.get("language") if isinstance(item.get("language"), str) else None,
                private=bool(item.get("private", False)),
                default_branch=(
                    item.get("default_branch")
                    if isinstance(item.get("default_branch"), str)
                    else None
                ),
                updated_at=(
                    item.get("updated_at") if isinstance(item.get("updated_at"), str) else None
                ),
            )
        )
    return repos
