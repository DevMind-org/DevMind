"""Shared MCP client manager for configured servers."""

from __future__ import annotations

import asyncio
from typing import Any

from backend.mcp.github.client import GitHubMCPClient
from backend.mcp.github.config import GITHUB_CONFIG, GitHubConfig
from backend.mcp.semgrep.client import SemgrepMCPClient
from backend.mcp.semgrep.config import SEMGREP_CONFIG, SemgrepConfig
from backend.mcp.sonarqube.client import SonarQubeMCPClient
from backend.mcp.sonarqube.config import SONARQUBE_CONFIG, SonarQubeConfig
from backend.security.audit import create_audit_logger
from backend.security.secrets import redact_object


class MCPClientError(RuntimeError):
    """Raised when an MCP server cannot be discovered or invoked."""


class MCPClientManager:
    """Own and reuse one MCP client connection per configured server."""

    def __init__(
        self,
        *,
        github_config: GitHubConfig = GITHUB_CONFIG,
        sonarqube_config: SonarQubeConfig = SONARQUBE_CONFIG,
        semgrep_config: SemgrepConfig = SEMGREP_CONFIG,
        clients: dict[str, Any] | None = None,
    ) -> None:
        self.github_config = github_config
        self.sonarqube_config = sonarqube_config
        self.semgrep_config = semgrep_config
        self._clients = dict(clients or {})
        self._tools: dict[str, list[dict[str, Any]]] = {}
        self._client_locks = {
            server: asyncio.Lock() for server in ("github", "sonarqube", "semgrep")
        }
        self._discovery_locks = {
            server: asyncio.Lock() for server in ("github", "sonarqube", "semgrep")
        }

    async def _client(self, server: str) -> Any:
        lock = self._client_locks.get(server)
        if lock is None:
            raise MCPClientError(f"Unsupported MCP server: {server}")
        async with lock:
            client = self._clients.get(server)
            if client is None:
                if server == "github":
                    client = GitHubMCPClient(self.github_config)
                elif server == "semgrep":
                    client = SemgrepMCPClient(self.semgrep_config)
                else:
                    client = SonarQubeMCPClient(self.sonarqube_config)
                self._clients[server] = client
            await client.connect()
            return client

    async def list_tools(
        self,
        server: str,
        *,
        agent: str | None = None,
        run_id: str | None = None,
        refresh: bool = False,
    ) -> list[dict[str, Any]]:
        """Discover configured server tools and record the discovery action."""
        lock = self._discovery_locks.get(server)
        if lock is None:
            raise MCPClientError(f"Unsupported MCP server: {server}")
        try:
            async with lock:
                discovered = server not in self._tools or refresh
                if discovered:
                    client = await self._client(server)
                    self._tools[server] = await client.list_tools(refresh=refresh)
                tools = list(self._tools[server])
        except Exception as exc:
            await create_audit_logger().log_event(
                run_id=run_id,
                agent=agent,
                action="mcp_list_tools",
                decision="allowed",
                status="failed",
                args={"server": server},
                result={"error": redact_object(str(exc))},
            )
            raise

        if discovered:
            await create_audit_logger().log_event(
                run_id=run_id,
                agent=agent,
                action="mcp_list_tools",
                decision="allowed",
                status="completed",
                args={"server": server},
                result={"tool_count": len(tools)},
            )
        return tools

    async def invoke(
        self,
        server: str,
        tool: str,
        arguments: dict[str, Any],
        *,
        agent: str | None = None,
        run_id: str | None = None,
    ) -> Any:
        """Invoke a discovered MCP tool; authorization and auditing happen in runtime."""
        tools = await self.list_tools(server, agent=agent, run_id=run_id)
        if tool not in {item.get("name") for item in tools}:
            raise MCPClientError(f"MCP tool was not discovered on {server}: {tool}")
        client = await self._client(server)
        return await client.call_tool(tool, arguments)

    async def close(self) -> None:
        """Close all persistent server connections (best-effort per client)."""
        clients, self._clients = self._clients, {}
        self._tools.clear()
        for server, client in clients.items():
            try:
                await client.close()
            except Exception:  # noqa: BLE001 - shutdown must never fail on one MCP client
                import logging

                logging.getLogger(__name__).exception(
                    "MCP %s client failed to close cleanly; continuing shutdown", server
                )


class RuntimeMCPClient:
    """Adapter that sends analyzer tool calls back through the secured runtime."""

    def __init__(
        self,
        manager: MCPClientManager,
        server: str,
        *,
        agent: str,
        run_id: str | None = None,
    ) -> None:
        self.manager = manager
        self.server = server
        self.agent = agent
        self.run_id = run_id

    async def list_tools(self, refresh: bool = False) -> list[dict[str, Any]]:
        return await self.manager.list_tools(
            self.server,
            agent=self.agent,
            run_id=self.run_id,
            refresh=refresh,
        )

    async def call_tool(self, name: str, arguments: dict[str, Any]) -> Any:
        from backend.agents.runtime import call_tool

        return await call_tool(
            f"{self.server}.{name}",
            arguments,
            agent=self.agent,
            run_id=self.run_id,
        )


_manager: MCPClientManager | None = None


def get_mcp_manager() -> MCPClientManager:
    """Return the process-wide manager, creating it lazily."""
    global _manager
    if _manager is None:
        _manager = MCPClientManager()
    return _manager


async def close_mcp_manager() -> None:
    """Close the process-wide manager when the application shuts down."""
    global _manager
    if _manager is not None:
        manager, _manager = _manager, None
        await manager.close()
