"""Tests for the shared MCP client manager."""

import pytest

from backend.app.config import Settings
from backend.mcp.client import MCPClientError, MCPClientManager, RuntimeMCPClient
from backend.mcp.github.config import GitHubConfig
from backend.mcp.sonarqube.config import SonarQubeConfig


class FakeClient:
    def __init__(self) -> None:
        self.connected = False
        self.discovery_count = 0
        self.calls: list[tuple[str, dict[str, object]]] = []

    async def connect(self) -> "FakeClient":
        self.connected = True
        return self

    async def list_tools(self, refresh: bool = False) -> list[dict[str, object]]:
        self.discovery_count += 1
        return [{"name": "get_repository", "input_schema": {}}]

    async def call_tool(self, name: str, arguments: dict[str, object]) -> object:
        self.calls.append((name, arguments))
        return {"repository": "octo/project"}

    async def close(self) -> None:
        self.connected = False


@pytest.mark.asyncio
async def test_manager_reuses_connection_and_tool_discovery() -> None:
    client = FakeClient()
    manager = MCPClientManager(clients={"github": client})

    result = await manager.invoke(
        "github",
        "get_repository",
        {"owner": "octo", "repo": "project"},
    )
    await manager.list_tools("github")

    assert result == {"repository": "octo/project"}
    assert client.connected
    assert client.discovery_count == 1
    assert client.calls == [("get_repository", {"owner": "octo", "repo": "project"})]


@pytest.mark.asyncio
async def test_manager_rejects_undiscovered_tools() -> None:
    client = FakeClient()
    manager = MCPClientManager(clients={"github": client})

    with pytest.raises(MCPClientError, match="was not discovered"):
        await manager.invoke("github", "delete_repository", {})

    assert client.calls == []


@pytest.mark.asyncio
async def test_manager_rejects_unknown_servers() -> None:
    manager = MCPClientManager(clients={})

    with pytest.raises(MCPClientError, match="Unsupported MCP server"):
        await manager.list_tools("unknown")


@pytest.mark.asyncio
async def test_runtime_adapter_routes_calls_through_runtime(monkeypatch) -> None:
    client = FakeClient()
    manager = MCPClientManager(clients={"github": client})
    adapter = RuntimeMCPClient(
        manager,
        "github",
        agent="code_analysis",
        run_id="run-1",
    )
    calls: list[tuple[str, dict[str, object], dict[str, object]]] = []

    async def fake_call_tool(name, arguments, **kwargs):
        calls.append((name, arguments, kwargs))
        return {"ok": True}

    monkeypatch.setattr("backend.agents.runtime.call_tool", fake_call_tool)

    result = await adapter.call_tool("get_repository", {"owner": "octo"})

    assert result == {"ok": True}
    assert calls == [
        (
            "github.get_repository",
            {"owner": "octo"},
            {"agent": "code_analysis", "run_id": "run-1"},
        )
    ]
    assert client.calls == []


def test_mcp_configs_read_tokens_from_application_settings() -> None:
    settings = Settings(
        _env_file=None,
        github_personal_access_token="github-test-token",
        sonarqube_token="sonar-test-token",
        sonarqube_project_key="octo:project",
    )

    github = GitHubConfig.from_settings(settings)
    sonar = SonarQubeConfig.from_settings(settings)

    assert github.token == "github-test-token"
    assert github.toolsets == ("context", "repos", "issues", "pull_requests")
    assert sonar.read_token == "sonar-test-token"
    assert sonar.project_key == "octo:project"
    assert "sonar-test-token" not in repr(sonar)
