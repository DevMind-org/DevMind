import argparse
import asyncio
import base64
import json
import logging
import re
from typing import Any, Dict, Iterable, List, Optional, Sequence, Tuple
from urllib.parse import quote

from .client import GitHubMCPClient, GitHubMCPError
from .config import GITHUB_CONFIG, GitHubConfig


logger = logging.getLogger(__name__)

IMPORTANT_ROOT_FILES = {
	"readme.md": 0,
	"readme.rst": 1,
	"package.json": 2,
	"package-lock.json": 3,
	"pnpm-lock.yaml": 4,
	"yarn.lock": 5,
	"requirements.txt": 6,
	"pyproject.toml": 7,
	"poetry.lock": 8,
	"pom.xml": 9,
	"build.gradle": 10,
	"build.gradle.kts": 11,
	"dockerfile": 12,
	"docker-compose.yml": 13,
	"docker-compose.yaml": 14,
	"makefile": 15,
	"ansible.cfg": 16,
}
MAX_IMPORTANT_FILES = 24
MAX_PULL_REQUEST_DIFFS = 5
SOURCE_EXTENSIONS = {
	".c",
	".cc",
	".cpp",
	".cs",
	".go",
	".h",
	".hpp",
	".java",
	".js",
	".jsx",
	".kt",
	".php",
	".py",
	".rb",
	".rs",
	".scala",
	".sh",
	".swift",
	".ts",
	".tsx",
}
IGNORED_SOURCE_DIRS = {
	".git",
	".venv",
	"build",
	"coverage",
	"dist",
	"node_modules",
	"vendor",
	"__pycache__",
}


class GitHubAnalysisError(RuntimeError):
	pass


def _validate_repository(owner: str, repo: str) -> None:
	if not owner or not re.fullmatch(r"[A-Za-z0-9_.-]+", owner):
		raise ValueError("owner must be a GitHub user or organization name")
	if not repo or not re.fullmatch(r"[A-Za-z0-9_.-]+", repo):
		raise ValueError("repo must be a GitHub repository name")


def _find_tool(tools: Sequence[Dict[str, Any]], names: Sequence[str]) -> Optional[Dict[str, Any]]:
	by_name = {tool["name"]: tool for tool in tools}
	for name in names:
		if name in by_name:
			return by_name[name]
	return None


def _enum_value(schema: Dict[str, Any], preferred: Sequence[str]) -> Optional[str]:
	enum_values = schema.get("enum") or []
	for value in preferred:
		if value in enum_values:
			return value
	return None


def _build_arguments(
	tool: Dict[str, Any],
	owner: str,
	repo: str,
	config: GitHubConfig,
	*,
	path: Optional[str] = None,
	branch: Optional[str] = None,
	state: Optional[str] = None,
	action_mode: Optional[str] = None,
) -> Tuple[Dict[str, Any], List[str]]:
	schema = tool.get("input_schema") or {}
	properties = schema.get("properties") or {}
	required = schema.get("required") or []
	values: Dict[str, Any] = {
		"owner": owner,
		"repo": repo,
		"repository": repo,
		"path": path,
		"branch": branch,
		"ref": branch,
		"sha": branch,
		"state": state,
		"perPage": config.max_items,
		"per_page": config.max_items,
		"pageSize": config.max_items,
		"page_size": config.max_items,
		"limit": config.max_items,
		"page": 1,
		"pageIndex": 1,
		"sort": "updated",
		"direction": "desc",
		"query": f"repo:{owner}/{repo}",
	}
	arguments: Dict[str, Any] = {}
	missing: List[str] = []
	for name, definition in properties.items():
		value = values.get(name)
		if name == "method":
			if action_mode == "workflows":
				preferred_methods = ("workflows", "list_workflows", "list")
				keywords = ("workflow",)
			elif action_mode == "runs":
				preferred_methods = ("runs", "list_runs", "workflow_runs", "list_workflow_runs")
				keywords = ("run",)
			elif action_mode == "issues":
				preferred_methods = ("list", "search", "issues")
				keywords = ("list", "search")
			elif action_mode == "pull_requests":
				preferred_methods = ("list", "search", "pull_requests")
				keywords = ("list", "search")
			else:
				preferred_methods = ("list",)
				keywords = ()
			value = _enum_value(definition, preferred_methods)
			if value is None and keywords:
				value = next(
					(
						option
						for option in definition.get("enum", [])
						if any(keyword in option.lower() for keyword in keywords)
						and "list" in option.lower()
					),
					None,
				)
		if value is not None or name == "path" and name in required:
			arguments[name] = value
		elif name in required:
			missing.append(name)
	for name in required:
		if name not in arguments and name not in missing:
			missing.append(name)
	return arguments, missing


def _collection(payload: Any) -> List[Any]:
	if isinstance(payload, list):
		return payload
	if not isinstance(payload, dict):
		return []
	for key in (
		"items", "repositories", "tree", "entries", "files", "branches", "commits",
		"issues", "pull_requests", "pullRequests", "workflows", "workflow_runs",
		"workflowRuns", "alerts", "results",
	):
		value = payload.get(key)
		if isinstance(value, list):
			return value
	return []


def _matching_repository(payload: Any, owner: str, repo: str) -> Optional[Dict[str, Any]]:
	candidates = _collection(payload) or [payload]
	if isinstance(payload, dict):
		nested = payload.get("repository")
		if isinstance(nested, dict):
			candidates.insert(0, nested)
	expected_full_name = f"{owner}/{repo}".casefold()
	for candidate in candidates:
		if not isinstance(candidate, dict):
			continue
		full_name = candidate.get("full_name") or candidate.get("nameWithOwner")
		candidate_name = candidate.get("name")
		candidate_owner = candidate.get("owner")
		if isinstance(candidate_owner, dict):
			candidate_owner = candidate_owner.get("login")
		if full_name and str(full_name).casefold() == expected_full_name:
			return candidate
		if (
			str(candidate_name or "").casefold() == repo.casefold()
			and str(candidate_owner or "").casefold() == owner.casefold()
		):
			return candidate
	return None


def _walk_paths(payload: Any) -> List[Tuple[str, str]]:
	paths: List[Tuple[str, str]] = []
	visited: set[int] = set()

	def walk(value: Any, parent: str = "") -> None:
		if isinstance(value, dict):
			if id(value) in visited:
				return
			visited.add(id(value))
			raw_path = value.get("path") or value.get("name")
			current = str(raw_path) if raw_path else parent
			item_type = str(value.get("type") or value.get("kind") or "").lower()
			if current and item_type in {"file", "blob"}:
				paths.append((current, "file"))
			elif current and item_type in {"dir", "directory", "tree"}:
				paths.append((current, "directory"))
			elif current and ("size" in value or "download_url" in value):
				paths.append((current, "file"))
			elif current and "content" in value:
				paths.append((current, "file"))
			for key, child in value.items():
				if key not in {"content", "text", "description"}:
					walk(child, current)
		elif isinstance(value, list):
			for item in value:
				walk(item, parent)

	walk(payload)
	unique: Dict[Tuple[str, str], None] = {}
	for entry in paths:
		unique[entry] = None
	return list(unique)


def _important_paths(paths: Iterable[Tuple[str, str]]) -> List[str]:
	selected: List[str] = []
	for path, kind in paths:
		normalized = path.replace("\\", "/").strip("/")
		lower_path = normalized.lower()
		name = lower_path.rsplit("/", 1)[-1]
		parts = set(lower_path.split("/"))
		is_important = (
			name in IMPORTANT_ROOT_FILES
			or lower_path.startswith(".github/workflows/") and name.endswith((".yml", ".yaml"))
			or name.endswith((".tf", ".tfvars"))
			or name in {"playbook.yml", "playbook.yaml", "site.yml", "site.yaml"}
		)
		is_source = (
			"." in name
			and f".{name.rsplit('.', 1)[-1]}" in SOURCE_EXTENSIONS
			and not parts.intersection(IGNORED_SOURCE_DIRS)
		)
		if kind == "file" and (is_important or is_source):
			selected.append(normalized)
	return sorted(
		set(selected),
		key=lambda path: (
			IMPORTANT_ROOT_FILES.get(path.lower(), 99)
			if path.lower().rsplit("/", 1)[-1] in IMPORTANT_ROOT_FILES
			else 100,
			path,
		),
	)[:MAX_IMPORTANT_FILES]


_DOWNLOAD_NOTICE_RE = re.compile(
	r"^successfully downloaded (?:text |binary )?file \(SHA: [0-9a-fA-F]{7,64}\)\s*$",
	re.IGNORECASE,
)


def _is_download_notice(payload: Any) -> bool:
	"""True when the MCP file tool returned only a download receipt, not content."""
	if isinstance(payload, str):
		return bool(_DOWNLOAD_NOTICE_RE.match(payload.strip()))
	if isinstance(payload, list) and len(payload) == 1:
		return _is_download_notice(payload[0])
	if isinstance(payload, dict):
		for key in ("content", "text"):
			value = payload.get(key)
			if isinstance(value, str) and _DOWNLOAD_NOTICE_RE.match(value.strip()):
				return True
	return False


async def _fetch_file_via_rest(
	owner: str,
	repo: str,
	path: str,
	branch: Optional[str],
	config: GitHubConfig,
) -> Optional[str]:
	"""Fallback: fetch real file text via the GitHub REST Contents API."""
	import urllib.error
	import urllib.request

	token = config.require_token()
	url = (
		"https://api.github.com/repos/"
		+ quote(owner, safe="")
		+ "/"
		+ quote(repo, safe="")
		+ "/contents/"
		+ quote(path, safe="/")
	)
	if branch:
		url += "?ref=" + quote(branch, safe="")
	request = urllib.request.Request(
		url,
		headers={
			"Authorization": f"Bearer {token}",
			"Accept": "application/vnd.github+json",
			"User-Agent": "efficient-slm-se-assistant",
		},
	)
	try:
		with urllib.request.urlopen(request, timeout=20) as response:
			payload = json.loads(response.read().decode("utf-8", errors="replace"))
	except Exception as exc:  # noqa: BLE001 - fallback failure must not break ingestion
		logger.warning(
			"REST fallback for %s/%s:%s failed: %s",
			owner, repo, path, str(exc).replace(token, "[REDACTED]"),
		)
		return None
	if not isinstance(payload, dict) or payload.get("type") not in (None, "file"):
		return None
	content = payload.get("content")
	encoding = str(payload.get("encoding") or "").lower()
	if not isinstance(content, str):
		return None
	if encoding == "base64":
		try:
			return base64.b64decode(content, validate=False).decode("utf-8", errors="replace")
		except Exception:  # noqa: BLE001
			return None
	return content


def _limit_file_payload(payload: Any, max_chars: int) -> Tuple[Any, bool]:
	if isinstance(payload, str):
		if len(payload) > max_chars:
			return {"content": payload[:max_chars], "truncated": True}, True
		return payload, False
	if isinstance(payload, list):
		limited = []
		was_truncated = False
		for item in payload:
			bounded, truncated = _limit_file_payload(item, max_chars)
			limited.append(bounded)
			was_truncated = was_truncated or truncated
		return limited, was_truncated
	if isinstance(payload, dict):
		limited = {}
		was_truncated = False
		for key, value in payload.items():
			bounded, truncated = _limit_file_payload(value, max_chars)
			limited[key] = bounded
			was_truncated = was_truncated or truncated
		return limited, was_truncated
	return payload, False


async def _call_section(
	client: GitHubMCPClient,
	tools: Sequence[Dict[str, Any]],
	names: Sequence[str],
	owner: str,
	repo: str,
	config: GitHubConfig,
	*,
	required: bool = False,
	path: Optional[str] = None,
	branch: Optional[str] = None,
	state: Optional[str] = None,
	action_mode: Optional[str] = None,
) -> Dict[str, Any]:
	tool = _find_tool(tools, names)
	if tool is None:
		reason = "No compatible official MCP tool was discovered"
		if required:
			raise GitHubAnalysisError(f"Required tool unavailable: {', '.join(names)}")
		return {"available": False, "reason": reason}

	arguments, missing = _build_arguments(
		tool,
		owner,
		repo,
		config,
		path=path,
		branch=branch,
		state=state,
		action_mode=action_mode,
	)
	if missing:
		reason = "Tool requires unsupported arguments: " + ", ".join(missing)
		if required:
			raise GitHubAnalysisError(f"{tool['name']}: {reason}")
		return {"available": False, "reason": reason, "tool": tool["name"]}

	try:
		data = await client.call_tool(tool["name"], arguments)
	except GitHubMCPError as exc:
		if required:
			raise GitHubAnalysisError(f"Required repository tool '{tool['name']}' failed: {exc}") from exc
		return {"available": False, "reason": str(exc), "tool": tool["name"]}
	return {"available": True, "tool": tool["name"], "data": data}


async def _retrieve_repository(
	client: GitHubMCPClient,
	tools: Sequence[Dict[str, Any]],
	owner: str,
	repo: str,
	config: GitHubConfig,
) -> Dict[str, Any]:
	result = await _call_section(
		client,
		tools,
		("get_repository", "search_repositories"),
		owner,
		repo,
		config,
		required=True,
	)
	metadata = _matching_repository(result["data"], owner, repo)
	if metadata is None:
		raise GitHubAnalysisError(
			f"Repository {owner}/{repo} was not returned; check its name and token permissions"
		)
	return metadata


async def _pull_request_diffs(
	client: GitHubMCPClient,
	tools: Sequence[Dict[str, Any]],
	pull_requests: Any,
	owner: str,
	repo: str,
	config: GitHubConfig,
) -> Dict[str, Any]:
	tool = _find_tool(tools, ("get_pull_request_diff", "pull_request_read"))
	if tool is None:
		return {"available": False, "reason": "No pull request diff tool was discovered"}

	schema = tool.get("input_schema") or {}
	properties = schema.get("properties") or {}
	required = schema.get("required") or []
	method_schema = properties.get("method") or {}
	method = next(
		(
			value
			for value in method_schema.get("enum", [])
			if "diff" in str(value).lower()
		),
		None,
	)
	if "method" in required and method is None:
		return {
			"available": False,
			"reason": "The discovered pull request tool has no diff method",
			"tool": tool["name"],
		}

	requests = _collection(pull_requests)[:MAX_PULL_REQUEST_DIFFS]
	results: List[Dict[str, Any]] = []
	for pull_request in requests:
		if not isinstance(pull_request, dict):
			continue
		number = pull_request.get("number") or pull_request.get("pull_number")
		if not isinstance(number, (str, int)):
			continue
		values: Dict[str, Any] = {
			"owner": owner,
			"repo": repo,
			"repository": repo,
			"pullNumber": number,
			"pull_number": number,
			"number": number,
			"method": method,
		}
		arguments = {
			name: values[name]
			for name in properties
			if name in values and values[name] is not None
		}
		missing = [name for name in required if name not in arguments]
		if missing:
			return {
				"available": False,
				"reason": "The diff tool requires unsupported arguments: " + ", ".join(missing),
				"tool": tool["name"],
			}
		try:
			diff = await client.call_tool(tool["name"], arguments)
		except GitHubMCPError as exc:
			return {
				"available": False,
				"reason": str(exc),
				"tool": tool["name"],
			}
		diff, _ = _limit_file_payload(diff, config.max_file_chars)
		results.append({"number": number, "diff": diff})
	return {
		"available": True,
		"tool": tool["name"],
		"diffs": results,
	}


async def analyze_repository(
	owner: str,
	repo: str,
	config: GitHubConfig = GITHUB_CONFIG,
	client: Optional[GitHubMCPClient] = None,
) -> Dict[str, Any]:
	"""Collect bounded, read-only repository context through official GitHub MCP tools."""
	_validate_repository(owner, repo)
	config.require_token()
	owns_client = client is None
	client = client or GitHubMCPClient(config)

	if owns_client:
		await client.connect()
	try:
		tools = await client.list_tools()
		repository = await _retrieve_repository(client, tools, owner, repo, config)
		default_branch = repository.get("default_branch") or repository.get("defaultBranch")

		structure = await _call_section(
			client,
			tools,
			("get_repository_tree", "get_file_contents"),
			owner,
			repo,
			config,
			required=True,
			path="",
			branch=default_branch,
		)
		path_entries = _walk_paths(structure["data"])
		important_file_contents: Dict[str, Any] = {}
		files_tool = _find_tool(tools, ("get_file_contents",))
		if files_tool:
			for file_path in _important_paths(path_entries):
				file_section = await _call_section(
					client,
					tools,
					("get_file_contents",),
					owner,
					repo,
					config,
					path=file_path,
					branch=default_branch,
				)
				if not file_section["available"]:
					continue
				data = file_section["data"]
				written_by_placeholder = _is_download_notice(data)
				if written_by_placeholder:
					rest_text = await _fetch_file_via_rest(
						owner, repo, file_path, default_branch, config
					)
					if rest_text is not None:
						data = rest_text
				important_file_contents[file_path], _ = _limit_file_payload(
					data, config.max_file_chars
				)

		branches = await _call_section(
			client, tools, ("list_branches",), owner, repo, config,
		)
		commits = await _call_section(
			client, tools, ("list_commits",), owner, repo, config, branch=default_branch,
		)
		issues = await _call_section(
			client, tools, ("list_issues", "search_issues", "issue_read"),
			owner, repo, config, state="open", action_mode="issues",
		)
		pull_requests = await _call_section(
			client, tools, ("list_pull_requests", "search_pull_requests", "pull_request_read"),
			owner, repo, config, state="all", action_mode="pull_requests",
		)
		pull_request_diffs = await _pull_request_diffs(
			client,
			tools,
			pull_requests.get("data") if pull_requests.get("available") else [],
			owner,
			repo,
			config,
		)
		workflows = await _call_section(
			client, tools, ("list_workflows", "actions_list"),
			owner, repo, config, action_mode="workflows",
		)
		recent_runs = await _call_section(
			client, tools, ("list_workflow_runs", "actions_list"),
			owner, repo, config, action_mode="runs",
		)
		code_scanning = await _call_section(
			client, tools, ("list_code_scanning_alerts", "code_scanning_alerts"),
			owner, repo, config, state="open",
		)
		dependabot = await _call_section(
			client, tools, ("list_dependabot_alerts", "dependabot_alerts"),
			owner, repo, config, state="open",
		)

		structure_payload: Dict[str, Any] = {
			"files": [path for path, kind in path_entries if kind == "file"][:config.max_items],
			"directories": [path for path, kind in path_entries if kind == "directory"][:config.max_items],
			"available": structure["available"],
		}
		if structure.get("tool"):
			structure_payload["tool"] = structure["tool"]

		return {
			"repository": repository,
			"structure": structure_payload,
			"important_files": {
				"available": files_tool is not None,
				"files": important_file_contents,
				**({} if files_tool else {"reason": "get_file_contents was not discovered"}),
			},
			"branches": branches,
			"commits": commits,
			"issues": issues,
			"pull_requests": {**pull_requests, "diffs": pull_request_diffs},
			"actions": {"workflows": workflows, "recent_runs": recent_runs},
			"security": {
				"code_scanning": code_scanning,
				"dependabot": dependabot,
			},
		}
	finally:
		if owns_client:
			await client.close()


async def _run_cli(owner: str, repo: str) -> Dict[str, Any]:
	return await analyze_repository(owner, repo)


def main() -> int:
	parser = argparse.ArgumentParser(description="Analyze a GitHub repository using GitHub MCP")
	parser.add_argument("--owner", default=GITHUB_CONFIG.owner, help="GitHub user or organization")
	parser.add_argument("--repo", default=GITHUB_CONFIG.repo, help="Repository name")
	args = parser.parse_args()
	if not args.owner or not args.repo:
		parser.error("provide --owner and --repo, or set GITHUB_OWNER and GITHUB_REPO")

	logging.basicConfig(level=logging.INFO, format="%(levelname)s %(name)s: %(message)s")
	try:
		result = asyncio.run(_run_cli(args.owner, args.repo))
	except Exception as exc:
		logger.error("GitHub repository analysis failed: %s", exc)
		return 1
	print(json.dumps(result, indent=2, default=str))
	return 0


if __name__ == "__main__":
	raise SystemExit(main())
