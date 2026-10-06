import json
import logging
from typing import Any, Dict, Iterable, List, Optional, Tuple

from mcp import ClientSession, StdioServerParameters
from mcp.client.stdio import stdio_client

from .config import SONARQUBE_CONFIG, SonarQubeConfig

logger = logging.getLogger(__name__)


class SonarQubeMCPError(RuntimeError):
    pass


def _decode_tool_result(result: Any) -> Any:
    if getattr(result, "isError", False):
        messages = [
            getattr(item, "text", "")
            for item in getattr(result, "content", [])
            if getattr(item, "text", None)
        ]
        raise SonarQubeMCPError("SonarQube MCP tool failed: " + "; ".join(messages))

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
    session: ClientSession,
    tool_name: str,
    arguments: Dict[str, Any],
    collection_keys: Iterable[str],
) -> Any:
    arguments = {**arguments, "pageIndex": 1, "pageSize": 500}
    payload = _decode_tool_result(await session.call_tool(tool_name, arguments))
    collection_key, records, first_page = _records(payload, collection_keys)
    if not records:
        return payload

    pagination = first_page.get("paging", {}) if isinstance(first_page, dict) else {}
    total = pagination.get("total") if isinstance(pagination, dict) else None
    page_size = pagination.get("pageSize", arguments["pageSize"]) if isinstance(pagination, dict) else arguments["pageSize"]
    if not isinstance(total, int) or total <= len(records) or page_size <= 0:
        return payload

    all_records = list(records)
    for page_index in range(2, (total + page_size - 1) // page_size + 1):
        page_arguments = {**arguments, "pageIndex": page_index}
        page_payload = _decode_tool_result(await session.call_tool(tool_name, page_arguments))
        _, page_records, _ = _records(page_payload, (collection_key, *collection_keys))
        all_records.extend(page_records)

    combined = dict(first_page)
    combined[collection_key] = all_records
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
) -> Dict[str, Any]:
    mcp_token = token or config.require_bootstrap_token()
    server_params = StdioServerParameters(
        command=config.docker_command,
        args=[
            "run", "--rm", "-i", "--network", "host",
            "-e", "SONARQUBE_URL",
            "-e", "SONARQUBE_TOKEN",
            config.mcp_image,
        ],
        env={"SONARQUBE_URL": config.url, "SONARQUBE_TOKEN": mcp_token},
    )

    logger.info("Retrieving analysis results through the official SonarQube MCP server")
    async with stdio_client(server_params) as (read, write):
        async with ClientSession(read, write) as session:
            await session.initialize()
            quality_gate = _decode_tool_result(
                await session.call_tool(
                    "get_project_quality_gate_status",
                    {"projectKey": project_key},
                )
            )
            measures = _decode_tool_result(
                await session.call_tool(
                    "get_component_measures",
                    {
                        "projectKey": project_key,
                        "metricKeys": [
                            "bugs", "vulnerabilities", "code_smells", "security_hotspots",
                            "coverage", "duplicated_lines_density", "ncloc", "complexity",
                            "violations", "reliability_rating", "security_rating", "sqale_rating",
                        ],
                    },
                )
            )
            issues_payload = await _fetch_pages(
                session,
                "search_sonar_issues_in_projects",
                {"projectKeys": [project_key]},
                ("issues", "results"),
            )
            _, issues, _ = _records(issues_payload, ("issues", "results"))
            hotspots = await _fetch_pages(
                session,
                "search_security_hotspots",
                {"projectKey": project_key},
                ("hotspots", "securityHotspots", "security_hotspots", "results"),
            )
            duplications = _decode_tool_result(
                await session.call_tool(
                    "search_duplicated_files",
                    {"projectKey": project_key},
                )
            )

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