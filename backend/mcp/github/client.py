import argparse
import asyncio
import json
import logging
import os
from contextlib import AsyncExitStack
from typing import Any, Dict, List, Optional, Sequence

from mcp import ClientSession, StdioServerParameters
from mcp.client.stdio import stdio_client

from .config import GITHUB_CONFIG, GitHubConfig


logger = logging.getLogger(__name__)


class GitHubMCPError(RuntimeError):
	pass


def _decode_result(result: Any, token: Optional[str] = None) -> Any:
	if getattr(result, "isError", False):
		content = getattr(result, "content", [])
		message = "; ".join(
			item.text for item in content if getattr(item, "text", None)
		) or "The official GitHub MCP server reported a tool error"
		if token:
			message = message.replace(token, "[REDACTED]")
		raise GitHubMCPError(message)

	structured = getattr(result, "structuredContent", None)
	if structured is not None:
		return structured

	content = getattr(result, "content", [])
	text_parts = [item.text for item in content if getattr(item, "text", None)]
	if len(text_parts) == 1:
		try:
			return json.loads(text_parts[0])
		except json.JSONDecodeError:
			return text_parts[0]
	if text_parts:
		return text_parts

	normalized = []
	for item in content:
		if hasattr(item, "model_dump"):
			normalized.append(item.model_dump(mode="json"))
		else:
			normalized.append(str(item))
	return normalized


class GitHubMCPClient:
	"""Async client for the official GitHub MCP server over Docker stdio."""

	def __init__(self, config: GitHubConfig = GITHUB_CONFIG) -> None:
		self.config = config
		self._exit_stack: Optional[AsyncExitStack] = None
		self._session: Optional[ClientSession] = None
		self._tools: Optional[List[Dict[str, Any]]] = None

	async def connect(self) -> "GitHubMCPClient":
		if self._session is not None:
			return self

		token = self.config.require_token()
		process_environment = {
			"PATH": os.environ.get("PATH", ""),
			"GITHUB_PERSONAL_ACCESS_TOKEN": token,
			"GITHUB_TOOLSETS": ",".join(self.config.toolsets),
			"GITHUB_READ_ONLY": "1",
		}
		server_params = StdioServerParameters(
			command=self.config.docker_command,
			args=[
				"run",
				"--rm",
				"-i",
				"-e",
				"GITHUB_PERSONAL_ACCESS_TOKEN",
				"-e",
				"GITHUB_TOOLSETS",
				"-e",
				"GITHUB_READ_ONLY",
				self.config.mcp_image,
			],
			env=process_environment,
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
			raise GitHubMCPError(
				f"Docker executable not found: {self.config.docker_command}"
			) from exc
		except asyncio.TimeoutError as exc:
			await exit_stack.aclose()
			raise GitHubMCPError(
				f"GitHub MCP server did not initialize within {self.config.timeout_seconds} seconds"
			) from exc
		except Exception as exc:
			await exit_stack.aclose()
			message = str(exc).replace(token, "[REDACTED]")
			raise GitHubMCPError(f"Could not initialize GitHub MCP: {message}") from exc

		self._exit_stack = exit_stack
		self._session = session
		logger.info("GitHub MCP connected")
		return self

	async def list_tools(self, refresh: bool = False) -> List[Dict[str, Any]]:
		if self._session is None:
			raise GitHubMCPError("Connect to GitHub MCP before listing tools")
		if self._tools is not None and not refresh:
			return list(self._tools)

		try:
			response = await asyncio.wait_for(
				self._session.list_tools(),
				timeout=self.config.timeout_seconds,
			)
		except asyncio.TimeoutError as exc:
			raise GitHubMCPError("Timed out while discovering GitHub MCP tools") from exc
		except Exception as exc:
			token = self.config.token or ""
			message = str(exc).replace(token, "[REDACTED]") if token else str(exc)
			raise GitHubMCPError(f"Could not discover GitHub MCP tools: {message}") from exc

		self._tools = [
			{
				"name": tool.name,
				"description": getattr(tool, "description", None) or "",
				"input_schema": getattr(tool, "inputSchema", {}) or {},
			}
			for tool in response.tools
		]
		logger.info("Discovered %d GitHub MCP tools", len(self._tools))
		return list(self._tools)

	async def call_tool(self, name: str, arguments: Dict[str, Any]) -> Any:
		if self._session is None:
			raise GitHubMCPError("Connect to GitHub MCP before calling a tool")
		try:
			result = await asyncio.wait_for(
				self._session.call_tool(name, arguments),
				timeout=self.config.timeout_seconds,
			)
		except asyncio.TimeoutError as exc:
			raise GitHubMCPError(f"GitHub MCP tool '{name}' timed out") from exc
		except Exception as exc:
			token = self.config.token or ""
			message = str(exc).replace(token, "[REDACTED]") if token else str(exc)
			raise GitHubMCPError(f"GitHub MCP tool '{name}' failed: {message}") from exc
		return _decode_result(result, self.config.token)

	async def close(self) -> None:
		if self._exit_stack is not None:
			exit_stack, self._exit_stack = self._exit_stack, None
			self._session = None
			self._tools = None
			try:
				await asyncio.wait_for(exit_stack.aclose(), timeout=10)
			except Exception:  # noqa: BLE001 - stdio cancel-scope cleanup can race on shutdown
				logger.exception("GitHub MCP stdio cleanup raised; continuing shutdown")
			logger.info("GitHub MCP disconnected")

	async def __aenter__(self) -> "GitHubMCPClient":
		return await self.connect()

	async def __aexit__(self, exc_type: Any, exc: Any, traceback: Any) -> None:
		await self.close()


def _tool_arguments(
	tool: Dict[str, Any],
	owner: str,
	repo: str,
) -> Dict[str, Any]:
	schema = tool.get("input_schema") or {}
	properties = schema.get("properties") or {}
	required = schema.get("required") or []
	candidates = {
		"owner": owner,
		"repo": repo,
		"path": "",
		"query": f"repo:{owner}/{repo}",
	}
	arguments = {
		name: candidates[name]
		for name in properties
		if name in candidates and (name in required or name in {"owner", "repo", "path"})
	}
	missing = [name for name in required if name not in arguments]
	if missing:
		raise GitHubMCPError(
			f"Connectivity tool '{tool['name']}' requires unsupported arguments: "
			+ ", ".join(missing)
		)
	return arguments


def _find_tool(
	tools: Sequence[Dict[str, Any]],
	names: Sequence[str],
) -> Optional[Dict[str, Any]]:
	by_name = {tool["name"]: tool for tool in tools}
	for name in names:
		if name in by_name:
			return by_name[name]
	return None


async def run_connectivity_demo(owner: str, repo: str) -> Dict[str, Any]:
	async with GitHubMCPClient() as client:
		tools = await client.list_tools()
		repository_tool = _find_tool(
			tools,
			("get_file_contents", "get_repository_tree", "search_repositories"),
		)
		if repository_tool is None:
			raise GitHubMCPError(
				"No repository inspection tool was discovered; check the repos toolset"
			)
		arguments = _tool_arguments(repository_tool, owner, repo)
		result = await client.call_tool(repository_tool["name"], arguments)
		return {
			"connected": True,
			"tools_discovered": len(tools),
			"repository_tool": repository_tool["name"],
			"repository_result": result,
		}


async def _main_async(owner: str, repo: str) -> int:
	result = await run_connectivity_demo(owner, repo)
	print(json.dumps(result, indent=2, default=str))
	return 0


def main() -> int:
	parser = argparse.ArgumentParser(description="Check connectivity to the official GitHub MCP server")
	parser.add_argument("--owner", default=GITHUB_CONFIG.owner, help="GitHub user or organization")
	parser.add_argument("--repo", default=GITHUB_CONFIG.repo, help="Repository name")
	args = parser.parse_args()
	if not args.owner or not args.repo:
		parser.error("provide --owner and --repo, or set GITHUB_OWNER and GITHUB_REPO")

	logging.basicConfig(level=logging.INFO, format="%(levelname)s %(name)s: %(message)s")
	try:
		return asyncio.run(_main_async(args.owner, args.repo))
	except Exception as exc:
		logger.error("GitHub MCP connectivity failed: %s", exc)
		return 1


if __name__ == "__main__":
	raise SystemExit(main())
