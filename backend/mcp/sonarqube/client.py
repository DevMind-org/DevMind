import asyncio
import json
import logging
import os
from contextlib import AsyncExitStack
from typing import Any, Dict, Iterable, List, Optional, Tuple

from mcp import ClientSession, StdioServerParameters
from mcp.client.stdio import stdio_client

from .config import SONARQUBE_CONFIG, SonarQubeConfig

logger = logging.getLogger(__name__)
_MAX_ISSUE_RESULTS = 1_000
_MCP_PAGE_SIZE = 100


class SonarQubeMCPError(RuntimeError):
    pass


def _decode_tool_result(result: Any, token: str | None = None) -> Any:
    if isinstance(result, (dict, list, str)):
        return result
    if getattr(result, "isError", False):
        messages = [
            getattr(item, "text", "")
            for item in getattr(result, "content", [])
            if getattr(item, "text", None)
        ]
        message = "; ".join(messages)
        if token:
            message = message.replace(token, "[REDACTED]")
        raise SonarQubeMCPError("SonarQube MCP tool failed: " + message)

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


class SonarQubeMCPClient:
    """Async client for the official SonarQube MCP server over Docker stdio."""

    def __init__(
        self,
        config: SonarQubeConfig = SONARQUBE_CONFIG,
        token: Optional[str] = None,
    ) -> None:
        self.config = config
        self.token = token
        self._exit_stack: Optional[AsyncExitStack] = None
        self._session: Optional[ClientSession] = None
        self._tools: Optional[List[Dict[str, Any]]] = None

    async def connect(self) -> "SonarQubeMCPClient":
        if self._session is not None:
            return self

        token = self.token or self.config.require_read_token()
        server_params = StdioServerParameters(
            command=self.config.docker_command,
            args=[
                "run",
                "--init",
                "--rm",
                "-i",
                "--network",
                "host",
                "-e",
                "SONARQUBE_TOKEN",
                "-e",
                "SONARQUBE_URL",
                self.config.mcp_image,
            ],
            env={
                "PATH": os.environ.get("PATH", ""),
                "SONARQUBE_URL": self.config.url,
                "SONARQUBE_TOKEN": token,
            },
        )
        exit_stack = AsyncExitStack()
        try:
            read_stream, write_stream = await asyncio.wait_for(
                exit_stack.enter_async_context(stdio_client(server_params)),
                timeout=self.config.request_timeout_seconds,
            )
            session = ClientSession(read_stream, write_stream)
            await asyncio.wait_for(
                exit_stack.enter_async_context(session),
                timeout=self.config.request_timeout_seconds,
            )
            await asyncio.wait_for(
                session.initialize(),
                timeout=self.config.request_timeout_seconds,
            )
        except FileNotFoundError as exc:
            await exit_stack.aclose()
            raise SonarQubeMCPError(
                f"Docker executable not found: {self.config.docker_command}"
            ) from exc
        except asyncio.TimeoutError as exc:
            await exit_stack.aclose()
            raise SonarQubeMCPError(
                "SonarQube MCP server did not initialize before the request timeout"
            ) from exc
        except Exception as exc:
            await exit_stack.aclose()
            message = str(exc).replace(token, "[REDACTED]")
            raise SonarQubeMCPError(f"Could not initialize SonarQube MCP: {message}") from exc

        self._exit_stack = exit_stack
        self._session = session
        logger.info("SonarQube MCP connected")
        return self

    async def list_tools(self, refresh: bool = False) -> List[Dict[str, Any]]:
        if self._session is None:
            raise SonarQubeMCPError("Connect to SonarQube MCP before listing tools")
        if self._tools is not None and not refresh:
            return list(self._tools)
        try:
            response = await asyncio.wait_for(
                self._session.list_tools(),
                timeout=self.config.request_timeout_seconds,
            )
        except asyncio.TimeoutError as exc:
            raise SonarQubeMCPError("Timed out while discovering SonarQube MCP tools") from exc
        except Exception as exc:
            token = self.token or self.config.read_token or self.config.bootstrap_token or ""
            message = str(exc).replace(token, "[REDACTED]") if token else str(exc)
            raise SonarQubeMCPError(f"Could not discover SonarQube MCP tools: {message}") from exc
        self._tools = [
            {
                "name": tool.name,
                "description": getattr(tool, "description", None) or "",
                "input_schema": getattr(tool, "inputSchema", {}) or {},
            }
            for tool in response.tools
        ]
        logger.info("Discovered %d SonarQube MCP tools", len(self._tools))
        return list(self._tools)

    async def call_tool(self, name: str, arguments: Dict[str, Any]) -> Any:
        if self._session is None:
            raise SonarQubeMCPError("Connect to SonarQube MCP before calling a tool")
        try:
            result = await asyncio.wait_for(
                self._session.call_tool(name, arguments),
                timeout=self.config.request_timeout_seconds,
            )
        except asyncio.TimeoutError as exc:
            raise SonarQubeMCPError(f"SonarQube MCP tool '{name}' timed out") from exc
        except Exception as exc:
            token = self.token or self.config.read_token or self.config.bootstrap_token or ""
            message = str(exc).replace(token, "[REDACTED]") if token else str(exc)
            raise SonarQubeMCPError(f"SonarQube MCP tool '{name}' failed: {message}") from exc
        return _decode_tool_result(result, self.token or self.config.read_token)

    async def close(self) -> None:
        if self._exit_stack is not None:
            exit_stack, self._exit_stack = self._exit_stack, None
            self._session = None
            self._tools = None
            try:
                await asyncio.wait_for(exit_stack.aclose(), timeout=10)
            except Exception:  # noqa: BLE001 - stdio cancel-scope cleanup can race on shutdown
                logger.exception("SonarQube MCP stdio cleanup raised; continuing shutdown")
            logger.info("SonarQube MCP disconnected")


def _records(payload: Any, keys: Iterable[str]) -> Tuple[str, List[Any], Dict[str, Any]]:
    if isinstance(payload, list):
        return "items", payload, {}
    if not isinstance(payload, dict):
        return "items", [], {"raw": payload}
    for key in keys:
        value = payload.get(key)
        if isinstance(value, list):
            return key, value, payload
    return "items", [], payload


async def _fetch_pages(
    session: Any,
    tool_name: str,
    arguments: Dict[str, Any],
    collection_keys: Iterable[str],
) -> Any:
    arguments = {**arguments, "pageIndex": 1, "pageSize": _MCP_PAGE_SIZE}
    payload = _decode_tool_result(await session.call_tool(tool_name, arguments))
    collection_key, records, first_page = _records(payload, collection_keys)
    if not records:
        return payload

    pagination = first_page.get("paging", {}) if isinstance(first_page, dict) else {}
    total = pagination.get("total") if isinstance(pagination, dict) else None
    page_size = (
        pagination.get("pageSize", arguments["pageSize"])
        if isinstance(pagination, dict)
        else arguments["pageSize"]
    )
    if (
        not isinstance(total, int)
        or isinstance(total, bool)
        or not isinstance(page_size, int)
        or isinstance(page_size, bool)
        or total <= len(records)
        or page_size <= 0
    ):
        return payload

    all_records = list(records[:_MAX_ISSUE_RESULTS])
    total_pages = (total + page_size - 1) // page_size
    max_pages = (_MAX_ISSUE_RESULTS + page_size - 1) // page_size
    for page_index in range(2, min(total_pages, max_pages) + 1):
        page_arguments = {**arguments, "pageIndex": page_index}
        page_payload = _decode_tool_result(await session.call_tool(tool_name, page_arguments))
        _, page_records, _ = _records(page_payload, (collection_key, *collection_keys))
        remaining = _MAX_ISSUE_RESULTS - len(all_records)
        all_records.extend(page_records[:remaining])

    combined = dict(first_page)
    combined[collection_key] = all_records
    combined["truncated"] = len(all_records) < total
    return combined


def _categorize_issues(issues: List[Any]) -> Dict[str, List[Any]]:
    categorized: Dict[str, List[Any]] = {
        "bugs": [],
        "vulnerabilities": [],
        "code_smells": [],
        "other": [],
    }
    type_categories = {
        "BUG": "bugs",
        "VULNERABILITY": "vulnerabilities",
        "CODE_SMELL": "code_smells",
    }
    impact_categories = {
        "RELIABILITY": "bugs",
        "SECURITY": "vulnerabilities",
        "MAINTAINABILITY": "code_smells",
    }
    for issue in issues:
        if not isinstance(issue, dict):
            categorized["other"].append(issue)
            continue
        category = type_categories.get(str(issue.get("type", "")).upper())
        if not category:
            impacts = issue.get("impacts") or issue.get("impactSoftwareQualities") or []
            if isinstance(impacts, dict):
                impacts = [impacts]
            for impact in impacts:
                quality = impact.get("softwareQuality") if isinstance(impact, dict) else impact
                category = impact_categories.get(str(quality).upper())
                if category:
                    break
        categorized[category or "other"].append(issue)
    return categorized


async def get_analysis_data(
    project_key: str,
    config: SonarQubeConfig = SONARQUBE_CONFIG,
    token: Optional[str] = None,
    client: Any | None = None,
) -> Dict[str, Any]:
    own_client = client is None
    client = client or SonarQubeMCPClient(config, token=token)
    if own_client:
        await client.connect()

    try:
        logger.info("Retrieving analysis results through the official SonarQube MCP server")
        quality_gate = await client.call_tool(
            "get_project_quality_gate_status",
            {"projectKey": project_key},
        )
        measures = await client.call_tool(
            "get_component_measures",
            {
                "projectKey": project_key,
                "metricKeys": [
                    "bugs",
                    "vulnerabilities",
                    "code_smells",
                    "security_hotspots",
                    "coverage",
                    "duplicated_lines_density",
                    "ncloc",
                    "complexity",
                    "violations",
                    "reliability_rating",
                    "security_rating",
                    "sqale_rating",
                ],
            },
        )
        issues_payload = await _fetch_pages(
            client,
            "search_sonar_issues_in_projects",
            {"projectKeys": [project_key]},
            ("issues", "results"),
        )
        _, issues, _ = _records(issues_payload, ("issues", "results"))
        hotspots = await _fetch_pages(
            client,
            "search_security_hotspots",
            {"projectKey": project_key},
            ("hotspots", "securityHotspots", "security_hotspots", "results"),
        )
        duplications = await client.call_tool(
            "search_duplicated_files",
            {"projectKey": project_key},
        )
    finally:
        if own_client:
            await client.close()

    categorized_issues = _categorize_issues(issues)
    _, hotspot_records, _ = _records(
        hotspots,
        ("hotspots", "securityHotspots", "security_hotspots", "results"),
    )
    return {
        "quality_gate": quality_gate,
        "bugs": categorized_issues["bugs"],
        "vulnerabilities": categorized_issues["vulnerabilities"],
        "code_smells": categorized_issues["code_smells"],
        "other_issues": categorized_issues["other"],
        "security_hotspots": hotspot_records if hotspot_records else hotspots,
        "measures": measures,
        "duplications": duplications,
    }
