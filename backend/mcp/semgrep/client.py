"""Semgrep MCP client over Docker stdio (mirrors the SonarQube client)."""

from __future__ import annotations

import asyncio
import json
import logging
import os
from contextlib import AsyncExitStack
from typing import Any, Dict, List, Optional

from mcp import ClientSession, StdioServerParameters
from mcp.client.stdio import stdio_client

from .config import SEMGREP_CONFIG, SemgrepConfig

logger = logging.getLogger(__name__)


class SemgrepMCPError(RuntimeError):
    pass


def _decode_tool_result(result: Any) -> Any:
    if isinstance(result, (dict, list, str)):
        return result
    if getattr(result, "isError", False):
        messages = [
            getattr(item, "text", "")
            for item in getattr(result, "content", [])
            if getattr(item, "text", None)
        ]
        raise SemgrepMCPError("Semgrep MCP tool failed: " + "; ".join(messages))
    structured = getattr(result, "structuredContent", None)
    if structured is not None:
        return structured
    content = getattr(result, "content", [])
    text_parts = [item.text for item in content if getattr(item, "text", None)]
    if not text_parts:
        return content
    text = "\n".join(text_parts)
    try:
        return json.loads(text)
    except json.JSONDecodeError:
        return text


class SemgrepMCPClient:
    """Async client for the local Semgrep MCP server over Docker stdio."""

    def __init__(self, config: SemgrepConfig = SEMGREP_CONFIG) -> None:
        self.config = config
        self._exit_stack: Optional[AsyncExitStack] = None
        self._session: Optional[ClientSession] = None
        self._tools: Optional[List[Dict[str, Any]]] = None

    async def connect(self) -> "SemgrepMCPClient":
        if self._session is not None:
            return self

        server_params = StdioServerParameters(
            command=self.config.docker_command,
            args=[
                "run",
                "--rm",
                "-i",
                "--network",
                "none",
                "-e",
                "SEMGREP_CONFIG",
                "-e",
                "SEMGREP_TIMEOUT_S",
                self.config.mcp_image,
            ],
            env={
                "PATH": os.environ.get("PATH", ""),
                "SEMGREP_CONFIG": self.config.config,
                "SEMGREP_TIMEOUT_S": str(self.config.timeout_seconds),
            },
        )
        exit_stack = AsyncExitStack()
        try:
            read_stream, write_stream = await asyncio.wait_for(
                exit_stack.enter_async_context(stdio_client(server_params)),
                timeout=self.config.timeout_seconds,
            )
            session = ClientSession(read_stream, write_stream)
            await asyncio.wait_for(
                exit_stack.enter_async_context(session),
                timeout=self.config.timeout_seconds,
            )
            await asyncio.wait_for(
                session.initialize(),
                timeout=self.config.timeout_seconds,
            )
        except FileNotFoundError as exc:
            await exit_stack.aclose()
            raise SemgrepMCPError(
                f"Docker executable not found: {self.config.docker_command}"
            ) from exc
        except asyncio.TimeoutError as exc:
            await exit_stack.aclose()
            raise SemgrepMCPError("Semgrep MCP server did not initialize in time") from exc
        except Exception as exc:
            await exit_stack.aclose()
            raise SemgrepMCPError(f"Could not initialize Semgrep MCP: {exc}") from exc

        self._exit_stack = exit_stack
        self._session = session
        logger.info("Semgrep MCP connected")
        return self

    async def list_tools(self, refresh: bool = False) -> List[Dict[str, Any]]:
        if self._session is None:
            raise SemgrepMCPError("Connect to Semgrep MCP before listing tools")
        if self._tools is not None and not refresh:
            return list(self._tools)
        try:
            response = await asyncio.wait_for(
                self._session.list_tools(),
                timeout=self.config.timeout_seconds,
            )
        except asyncio.TimeoutError as exc:
            raise SemgrepMCPError("Timed out while discovering Semgrep MCP tools") from exc
        self._tools = [
            {
                "name": tool.name,
                "description": getattr(tool, "description", None) or "",
                "input_schema": getattr(tool, "inputSchema", {}) or {},
            }
            for tool in response.tools
        ]
        logger.info("Discovered %d Semgrep MCP tools", len(self._tools))
        return list(self._tools)

    async def call_tool(self, name: str, arguments: Dict[str, Any]) -> Any:
        if self._session is None:
            raise SemgrepMCPError("Connect to Semgrep MCP before calling a tool")
        try:
            result = await asyncio.wait_for(
                self._session.call_tool(name, arguments),
                timeout=self.config.timeout_seconds + 30,
            )
        except asyncio.TimeoutError as exc:
            raise SemgrepMCPError(f"Semgrep MCP tool '{name}' timed out") from exc
        return _decode_tool_result(result)

    async def close(self) -> None:
        if self._exit_stack is not None:
            exit_stack, self._exit_stack = self._exit_stack, None
            self._session = None
            self._tools = None
            try:
                await asyncio.wait_for(exit_stack.aclose(), timeout=10)
            except Exception:  # noqa: BLE001 - stdio cancel-scope cleanup can race on shutdown
                logger.exception("Semgrep MCP stdio cleanup raised; continuing shutdown")
            logger.info("Semgrep MCP disconnected")

    async def __aenter__(self) -> "SemgrepMCPClient":
        return await self.connect()

    async def __aexit__(self, exc_type: Any, exc: Any, traceback: Any) -> None:
        await self.close()


async def get_semgrep_findings(
    files: dict[str, str],
    *,
    config_name: str | None = None,
    client: Any | None = None,
) -> dict[str, Any]:
    """Scan in-memory files through the secured MCP runtime path if available.

    When called from agent code, prefer the RuntimeMCPClient (policy+audit).
    This helper is for direct client use in tests/tools.
    """
    own_client = client is None
    client = client or SemgrepMCPClient()
    if own_client:
        await client.connect()
    try:
        result = await client.call_tool(
            "scan_files",
            {"files": files, "config": config_name or SEMGREP_CONFIG.config},
        )
        return result if isinstance(result, dict) else {"available": False, "findings": [], "raw": result}
    finally:
        if own_client:
            await client.close()
