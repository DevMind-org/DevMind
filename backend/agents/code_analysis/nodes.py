"""LangGraph nodes for the code-analysis workflow."""

import base64
import json
import re
from urllib.parse import urlsplit
from typing import Any

from backend.mcp.client import RuntimeMCPClient, get_mcp_manager
from backend.mcp.github.analyzer import analyze_repository
from backend.mcp.github.config import GITHUB_CONFIG
from backend.mcp.sonarqube.client import get_analysis_data
from backend.mcp.sonarqube.config import SONARQUBE_CONFIG
from backend.security.secrets import redact_text
from backend.agents.code_analysis.prompts import (
    PROMPT_VERSION,
    SYSTEM_PROMPT,
    build_analysis_prompt,
)
from backend.agents.code_analysis.schemas import CodeAnalysisResult, empty_analysis_result
from backend.agents.runtime import call_llm, call_tool, emit_step_event
from backend.agents.state import FileRef, RunState, StepEventCallback, StepError

_SEVERITIES = {"low", "medium", "high", "critical"}
_SEVERITY_ALIASES = {
    "info": "low",
    "informational": "low",
    "minor": "low",
    "warning": "medium",
    "moderate": "medium",
    "error": "high",
    "major": "high",
    "severe": "critical",
    "blocker": "critical",
}


async def _emit(state: RunState, step: str, status: str) -> None:
    callback: StepEventCallback | None = state.get("event_callback")
    await emit_step_event(callback, step, status)


def _github_repository(repo_url: str | None) -> tuple[str, str] | None:
    """Accept only canonical public GitHub repository URLs."""
    if not repo_url:
        return None
    parsed = urlsplit(repo_url)
    if (
        parsed.scheme != "https"
        or parsed.hostname != "github.com"
        or parsed.username
        or parsed.password
        or parsed.query
        or parsed.fragment
    ):
        return None
    parts = [part for part in parsed.path.strip("/").split("/") if part]
    if len(parts) != 2:
        return None
    owner, repo = parts
    if repo.lower().endswith(".git"):
        repo = repo[:-4]
    if not re.fullmatch(r"[A-Za-z0-9_.-]+", owner) or not re.fullmatch(r"[A-Za-z0-9_.-]+", repo):
        return None
    return owner, repo


_DOWNLOAD_NOTICE_RE = re.compile(
    r"^successfully downloaded (?:text |binary )?file \(SHA: [0-9a-fA-F]{7,64}\)\s*$",
    re.IGNORECASE,
)


def _is_download_notice_text(value: Any) -> bool:
    """True when a file payload is only the MCP download receipt, not content."""
    if isinstance(value, str):
        return bool(_DOWNLOAD_NOTICE_RE.match(value.strip()))
    if isinstance(value, dict):
        for key in ("content", "text"):
            inner = value.get(key)
            if isinstance(inner, str) and _DOWNLOAD_NOTICE_RE.match(inner.strip()):
                return True
    return False


def _file_text(value: Any) -> str | None:
    """Extract bounded text returned by the GitHub MCP file-content tool."""
    if _is_download_notice_text(value):
        return None
    if isinstance(value, str):
        return value
    if not isinstance(value, dict):
        return None
    content = value.get("content") or value.get("text")
    if not isinstance(content, str):
        return None
    if str(value.get("encoding", "")).lower() == "base64":
        try:
            return base64.b64decode(content, validate=True).decode("utf-8", errors="replace")
        except (ValueError, UnicodeDecodeError):
            return None
    return content


def _sonar_metrics(sonar_data: dict[str, Any] | None) -> dict[str, int]:
    """Extract numeric SonarQube measures into the analysis prompt's metric shape."""
    if not sonar_data:
        return {}
    measures = sonar_data.get("measures")
    if isinstance(measures, dict):
        component = measures.get("component")
        measures = (
            component.get("measures") if isinstance(component, dict) else measures.get("measures")
        )
    if not isinstance(measures, list):
        return {}
    result: dict[str, int] = {}
    for measure in measures:
        if not isinstance(measure, dict):
            continue
        name, value = measure.get("metric"), measure.get("value")
        if not isinstance(name, str) or not isinstance(value, (str, int, float)):
            continue
        try:
            result[name] = int(float(value))
        except (ValueError, OverflowError):
            continue
    return result


def _repository_files(repository_data: dict[str, Any]) -> list[FileRef]:
    """Convert bounded GitHub file responses into typed prompt inputs."""
    file_payloads = repository_data.get("important_files", {}).get("files", {})
    if not isinstance(file_payloads, dict):
        return []
    files = [
        {"path": path, "content": content}
        for path, payload in file_payloads.items()
        if isinstance(path, str) and (content := _file_text(payload)) is not None
    ]
    return files


def _local_file_metrics(files: list[FileRef]) -> dict[str, int]:
    """Provide basic fallback metrics when no SonarQube analysis is available."""
    return {
        "file_count": len(files),
        "line_count": sum(len(file["content"].splitlines()) for file in files),
    }


async def ingest_repo(state: RunState) -> dict[str, Any]:
    """Load GitHub repository files or use the fixed fixture in offline mode."""
    await _emit(state, "ingest_repo", "running")
    repo = _github_repository(state.get("repo_url"))
    github_data: dict[str, Any] | None = None
    sonar_data: dict[str, Any] | None = None
    source = "fixture"
    fallback_reason: str | None = None
    try:
        if state.get("local_files") is not None:
            from backend.mcp.workspace import invoke
            snapshot = await invoke("ingest", "snapshot", state.get("run_id"), local_files=state["local_files"])
            source = "local folder"
            files = [{"path": p, "content": v} for p, v in snapshot["files"].items()]
        elif repo is not None and GITHUB_CONFIG.token:
            manager = get_mcp_manager()
            github_client = RuntimeMCPClient(
                manager,
                "github",
                agent="code_analysis",
                run_id=state.get("run_id"),
            )
            github_data = await analyze_repository(
                *repo,
                config=GITHUB_CONFIG,
                client=github_client,
            )
            files = _repository_files(github_data)
            if not files:
                raise ValueError("GitHub MCP returned no readable repository files")
            source = "github"

            if SONARQUBE_CONFIG.read_token:
                project_key = SONARQUBE_CONFIG.project_key or f"{repo[0]}:{repo[1]}"
                sonar_client = RuntimeMCPClient(
                    manager,
                    "sonarqube",
                    agent="code_analysis",
                    run_id=state.get("run_id"),
                )
                try:
                    sonar_data = await get_analysis_data(
                        project_key,
                        config=SONARQUBE_CONFIG,
                        client=sonar_client,
                    )
                except Exception as exc:
                    sonar_data = {
                        "available": False,
                        "error": redact_text(str(exc)),
                    }
            else:
                sonar_data = {
                    "available": False,
                    "reason": "SonarQube read token is not configured",
                }
        else:
            if repo is None and state.get("repo_url"):
                fallback_reason = "The project URL is not a supported GitHub repository URL"
            elif repo is None:
                fallback_reason = "No GitHub repository URL was provided"
            else:
                from backend.mcp.workspace import invoke
                snapshot = await invoke("ingest","snapshot",state.get("run_id"),url=state["repo_url"])
                source = "github"
                github_data = {"revision":snapshot["revision"],"transport":"public MCP"}
                files = [{"path":p,"content":v} for p,v in snapshot["files"].items()]
            if repo is None:
                files = await call_tool(
                    "load_fixture_files",
                    agent="code_analysis",
                    run_id=state.get("run_id"),
                )

        if not isinstance(files, list) or not all(
            isinstance(file, dict)
            and isinstance(file.get("path"), str)
            and isinstance(file.get("content"), str)
            for file in files
        ):
            raise TypeError("Repository loader returned an invalid file list")
        if isinstance(sonar_data, dict) and "measures" in sonar_data:
            metrics = _sonar_metrics(sonar_data)
            if not metrics:
                metrics = _local_file_metrics(files)
        else:
            metrics = _local_file_metrics(files)
    except Exception:
        await _emit(state, "ingest_repo", "failed")
        raise
    await _emit(state, "ingest_repo", "completed")
    return {
        "files": files,
        "file_metrics": metrics,
        "github_data": github_data,
        "sonarqube_data": sonar_data,
        "source": source,
        "source_fallback_reason": fallback_reason,
    }


def _semgrep_findings_to_models(raw: Any) -> list[dict[str, Any]]:
    """Normalize Semgrep MCP results into finding dicts (dedup by fingerprint)."""
    from backend.agents.code_analysis.schemas import Finding

    items: list[Any] = []
    if isinstance(raw, dict):
        found = raw.get("findings")
        items = found if isinstance(found, list) else []
    seen: set[tuple[str, int, str]] = set()
    out: list[dict[str, Any]] = []
    for item in items:
        if not isinstance(item, dict):
            continue
        # Never drop a proven finding for a severity spelling: map aliases
        # (error->high, warning->medium, ...) and default to medium.
        raw_severity = str(item.get("severity") or "medium").strip().lower()
        severity = _SEVERITY_ALIASES.get(raw_severity, raw_severity)
        if severity not in _SEVERITIES:
            severity = "medium"
        category = item.get("category")
        try:
            finding = Finding.model_validate(
                {
                    "file": str(item.get("file") or "unknown"),
                    "line": int(item.get("line") or 1),
                    "severity": severity,
                    "message": str(item.get("message") or item.get("rule_id") or "Semgrep finding"),
                    "source": "semgrep",
                    "rule_id": str(item.get("rule_id") or "") or None,
                    "category": (category.strip().lower() or None)
                    if isinstance(category, str) else None,
                }
            )
        except Exception:  # noqa: BLE001 - skip truly malformed tool rows only
            continue
        key = (finding.file, finding.line, finding.rule_id or finding.message[:80])
        if key in seen:
            continue
        seen.add(key)
        out.append(finding.model_dump(mode="json"))
    return out


async def _run_semgrep_detection(state: RunState) -> tuple[list[dict[str, Any]], dict[str, Any] | None]:
    """Run Semgrep via MCP (primary detector). Never raises: returns ([], reason)."""
    files_map = {
        str(f.get("path")): str(f.get("content") or "")
        for f in state.get("files", [])
        if isinstance(f, dict) and str(f.get("path", "")).endswith((".py", ".js", ".ts", ".jsx", ".tsx", ".java", ".go", ".rb", ".php"))
    }
    if not files_map:
        return [], {"available": False, "reason": "no scannable source files", "findings": []}
    try:
        raw = await call_tool(
            "semgrep.scan_files",
            {"files": files_map},
            agent="code_analysis",
            run_id=state.get("run_id"),
        )
    except Exception as exc:  # noqa: BLE001 - detector failure must degrade, not crash the run
        return [], {"available": False, "reason": redact_text(str(exc)), "findings": []}
    if not isinstance(raw, dict):
        return [], {"available": False, "reason": "unexpected Semgrep response", "findings": []}
    if not raw.get("available", True):
        return [], raw
    return _semgrep_findings_to_models(raw), raw


async def analyze(state: RunState) -> dict[str, Any]:
    """Detect with Semgrep first; ask the SLM only to explain/summarize proven findings."""
    await _emit(state, "analyze", "running")
    semgrep_findings, semgrep_raw = await _run_semgrep_detection(state)
    try:
        prompt = build_analysis_prompt(
            state.get("files", []),
            state.get("file_metrics", {}),
            semgrep_findings=semgrep_findings,
        )
        response = await call_llm(
            prompt,
            system=SYSTEM_PROMPT,
            agent="code_analysis",
            run_id=state.get("run_id"),
            format=CodeAnalysisResult.model_json_schema(),
        )
        if _parse_analysis(response.text) is None:
            response = await call_llm(
                f"{prompt}\n\nYour previous response was invalid. "
                "Return a corrected JSON object matching the requested fields.",
                system=SYSTEM_PROMPT,
                agent="code_analysis",
                run_id=state.get("run_id"),
                format=CodeAnalysisResult.model_json_schema(),
            )
    except Exception as exc:
        # Proven Semgrep findings must survive an SLM explanation failure:
        # degrade to detector-only output instead of failing the step.
        if semgrep_findings:
            errors: list[StepError] = list(state.get("errors", []))
            errors.append(
                {"step": "analyze", "message": f"SLM explanation failed, keeping Semgrep findings: {exc}"}
            )
            await _emit(state, "analyze", "completed")
            return {
                "raw_analysis": "",
                "semgrep_findings": semgrep_findings,
                "semgrep_data": semgrep_raw,
                "errors": errors,
            }
        await _emit(state, "analyze", "failed")
        raise
    await _emit(state, "analyze", "completed")
    return {
        "raw_analysis": response.text,
        "semgrep_findings": semgrep_findings,
        "semgrep_data": semgrep_raw,
        "model": response.model,
        "prompt_tokens": response.prompt_tokens,
        "completion_tokens": response.completion_tokens,
        "latency_ms": response.latency_ms,
    }


def _json_object(raw_text: str) -> dict[str, Any] | None:
    """Extract a JSON object from raw model text, including fenced Markdown."""
    try:
        parsed = json.loads(raw_text)
    except json.JSONDecodeError:
        start = raw_text.find("{")
        if start < 0:
            return None
        try:
            parsed, _ = json.JSONDecoder().raw_decode(raw_text[start:])
        except (json.JSONDecodeError, ValueError):
            return None
    return parsed if isinstance(parsed, dict) else None


def _normalize_analysis_payload(payload: dict[str, Any]) -> dict[str, Any]:
    """Coerce common small-model deviations into the strict analysis schema."""
    findings: list[dict[str, Any]] = []
    raw_findings = payload.get("findings")
    for item in raw_findings if isinstance(raw_findings, list) else []:
        if not isinstance(item, dict):
            continue
        try:
            line = int(item.get("line", 1))
        except (TypeError, ValueError):
            line = 1
        severity = str(item.get("severity", "medium")).strip().lower()
        severity = _SEVERITY_ALIASES.get(severity, severity)
        findings.append(
            {
                "file": str(item.get("file") or item.get("path") or "unknown"),
                "line": max(1, line),
                "severity": severity if severity in _SEVERITIES else "medium",
                "message": str(item.get("message") or item.get("description") or ""),
                # A model may echo an ID for matching, but cannot certify a tool finding.
                "rule_id": str(item["rule_id"]) if item.get("rule_id") else None,
            }
        )

    notes = payload.get("complexity_notes")
    if isinstance(notes, str):
        notes = [notes]
    elif not isinstance(notes, list):
        notes = []

    return {
        "summary": str(payload.get("summary") or ""),
        "findings": findings,
        "complexity_notes": [str(note) for note in notes],
    }


def _parse_analysis(raw_text: str) -> CodeAnalysisResult | None:
    """Parse model JSON, allowing prose, Markdown fences, and minor field drift."""
    payload = _json_object(raw_text)
    if payload is None:
        return None
    try:
        return CodeAnalysisResult.model_validate(_normalize_analysis_payload(payload))
    except ValueError:
        return None


def _merge_findings(
    semgrep_findings: list[dict[str, Any]],
    ai_result: CodeAnalysisResult,
) -> CodeAnalysisResult:
    """Preserve detector evidence separately from the model's explanations."""
    from backend.agents.code_analysis.schemas import Finding

    merged: dict[tuple[str, int, str], Finding] = {}
    proofs: dict[tuple[str, int], list[tuple[str, int, str]]] = {}

    def _key(f: Finding) -> tuple[str, int, str]:
        return (f.file, f.line, (f.rule_id or f.message[:80]).lower())

    for raw in semgrep_findings:
        try:
            finding = Finding.model_validate(raw)
        except Exception:  # noqa: BLE001
            continue
        key = _key(finding)
        if key not in merged:
            merged[key] = finding
            proofs.setdefault((finding.file, finding.line), []).append(key)

    for finding in ai_result.findings:
        matches = proofs.get((finding.file, finding.line), [])
        if finding.rule_id:
            matches = [key for key in matches if merged[key].rule_id == finding.rule_id]
        if len(matches) == 1:
            key = matches[0]
            message = finding.message.strip()
            if message and message != merged[key].message.strip():
                merged[key] = merged[key].model_copy(update={"ai_explanation": message})
            continue
        observation = finding.model_copy(update={"source": "ai", "rule_id": None, "category": None})
        merged.setdefault(_key(observation), observation)

    return ai_result.model_copy(update={"findings": list(merged.values())})


async def parse_result(state: RunState) -> dict[str, Any]:
    """Validate model output, then fuse proven Semgrep findings (never lost)."""
    await _emit(state, "parse_result", "running")
    result = _parse_analysis(state.get("raw_analysis", ""))
    errors: list[StepError] = list(state.get("errors", []))
    if result is None:
        result = empty_analysis_result()
        errors.append(
            {
                "step": "parse_result",
                "message": "Model output could not be parsed as a code-analysis result.",
            }
        )
    semgrep_findings = state.get("semgrep_findings") or []
    result = _merge_findings(list(semgrep_findings), result)
    # Deterministic technology detection (evidence-backed, no LLM).
    from backend.agents.code_analysis.schemas import DetectedTechnology
    from backend.agents.tech_detection import detect_technologies

    paths = [str(f.get("path")) for f in state.get("files", []) if isinstance(f, dict)]
    detected = detect_technologies(paths)
    if detected:
        validated = [DetectedTechnology.model_validate(d) for d in detected]
        result = result.model_copy(update={"technologies_detected": validated})
    await _emit(state, "parse_result", "completed")
    return {
        "analysis": result,
        "errors": errors,
        "issues": [item.model_dump() for item in result.findings],
    }


async def finish(state: RunState) -> dict[str, Any]:
    """Finalize the graph with a JSON-compatible structured result."""
    await _emit(state, "finish", "running")
    analysis = state.get("analysis", empty_analysis_result())
    report = {
        "analysis": analysis.model_dump(mode="json"),
        "file_metrics": state.get("file_metrics", {}),
        "source": state.get("source", "fixture"),
        "source_fallback_reason": state.get("source_fallback_reason"),
        "github": state.get("github_data"),
        # Semgrep is primary; SonarQube stays complementary (quality gate/measures).
        "semgrep": state.get("semgrep_data"),
        "sonarqube": state.get("sonarqube_data"),
        "errors": state.get("errors", []),
        "model": state.get("model"),
        "prompt_tokens": state.get("prompt_tokens"),
        "completion_tokens": state.get("completion_tokens"),
        "latency_ms": state.get("latency_ms"),
        "prompt_version": PROMPT_VERSION,
    }
    await _emit(state, "finish", "completed")
    return {"final_report": report}
