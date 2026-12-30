"""Tests for the GitHub MCP repository listing endpoint."""

from typing import Any

from httpx import AsyncClient


async def _auth(client: AsyncClient, email: str) -> dict[str, str]:
    """Register/login and return auth headers."""
    await client.post(
        "/auth/register", json={"email": email, "password": "secure-test-password"}
    )
    login = await client.post(
        "/auth/login", json={"email": email, "password": "secure-test-password"}
    )
    return {"Authorization": f"Bearer {login.json()['access_token']}"}


FAKE_MCP_RESULT = {
    "total_count": 2,
    "items": [
        {
            "full_name": "mohamediliasskaddar/efficient-slm-se-assistant",
            "name": "efficient-slm-se-assistant",
            "html_url": "https://github.com/mohamediliasskaddar/efficient-slm-se-assistant",
            "description": "SLM assistant backend",
            "language": "Python",
            "private": False,
            "default_branch": "main",
            "updated_at": "2026-12-29T10:00:00Z",
        },
        {
            "full_name": "mohamediliasskaddar/UBU-CONV",
            "name": "UBU-CONV",
            "html_url": "https://github.com/mohamediliasskaddar/UBU-CONV",
            "description": None,
            "language": "TypeScript",
            "private": True,
            "default_branch": "master",
            "updated_at": "2026-12-20T10:00:00Z",
        },
        {"unexpected": "no full_name"},
        "not-a-dict",
    ],
}


async def test_list_github_repos_requires_auth(client: AsyncClient) -> None:
    """Unauthenticated requests are rejected."""
    response = await client.get("/github/repos")
    assert response.status_code == 401


async def test_list_github_repos_normalizes_mcp_payload(
    client: AsyncClient, monkeypatch
) -> None:
    """The endpoint forwards the query via the runtime and normalizes items."""
    from backend.agents import runtime

    calls: list[tuple[str, dict[str, Any] | None, dict[str, Any]]] = []

    async def fake_call_tool(
        name: str,
        arguments: dict[str, Any] | None = None,
        **kwargs: Any,
    ) -> Any:
        calls.append((name, arguments, kwargs))
        return FAKE_MCP_RESULT

    monkeypatch.setattr(runtime, "call_tool", fake_call_tool)

    headers = await _auth(client, "gh-owner@example.com")
    response = await client.get("/github/repos?query=user:mohamediliasskaddar", headers=headers)

    assert response.status_code == 200
    repos = response.json()
    assert [r["full_name"] for r in repos] == [
        "mohamediliasskaddar/efficient-slm-se-assistant",
        "mohamediliasskaddar/UBU-CONV",
    ]
    assert repos[0]["language"] == "Python"
    assert repos[1]["private"] is True
    assert calls == [
        (
            "github.search_repositories",
            {"query": "user:mohamediliasskaddar"},
            {"agent": "code_analysis", "run_id": None},
        )
    ]


async def test_list_github_repos_mcp_failure_is_502(
    client: AsyncClient, monkeypatch
) -> None:
    """An MCP failure surfaces as 502, never as fabricated repositories."""
    from backend.agents import runtime

    async def failing_call_tool(*_args: Any, **_kwargs: Any) -> Any:
        raise RuntimeError("MCP server unreachable")

    monkeypatch.setattr(runtime, "call_tool", failing_call_tool)

    headers = await _auth(client, "gh-fail@example.com")
    response = await client.get("/github/repos", headers=headers)
    assert response.status_code == 502
    assert "mock" not in response.text.lower()


async def test_delete_project_cascades_and_is_owner_scoped(client: AsyncClient) -> None:
    """DELETE /projects/{id} removes the project (and cascades) only for its owner."""
    headers = await _auth(client, "delete-owner@example.com")
    created = await client.post(
        "/projects", json={"name": "To delete", "repo_url": None}, headers=headers
    )
    assert created.status_code == 201
    project_id = created.json()["id"]

    run = await client.post("/runs", json={"project_id": project_id}, headers=headers)
    assert run.status_code == 202

    other_headers = await _auth(client, "delete-other@example.com")
    foreign = await client.delete(f"/projects/{project_id}", headers=other_headers)
    assert foreign.status_code == 404

    deleted = await client.delete(f"/projects/{project_id}", headers=headers)
    assert deleted.status_code == 204

    gone = await client.get(f"/projects/{project_id}", headers=headers)
    assert gone.status_code == 404
    gone_run = await client.get(f"/runs?project_id={project_id}", headers=headers)
    assert gone_run.json() == []

    again = await client.delete(f"/projects/{project_id}", headers=headers)
    assert again.status_code == 404


async def test_list_github_repos_empty_when_no_items(
    client: AsyncClient, monkeypatch
) -> None:
    """An empty MCP result yields an empty list (honest empty state)."""
    from backend.agents import runtime

    async def empty_call_tool(*_args: Any, **_kwargs: Any) -> Any:
        return {"total_count": 0, "items": []}

    monkeypatch.setattr(runtime, "call_tool", empty_call_tool)

    headers = await _auth(client, "gh-empty@example.com")
    response = await client.get("/github/repos", headers=headers)
    assert response.status_code == 200
    assert response.json() == []
