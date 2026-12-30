"""LangGraph nodes for the DevOps agent."""

from typing import Any
from urllib.parse import urlsplit

from backend.agents.devops.prompts import (
    PROMPT_VERSION,
    SYSTEM_PROMPT,
    build_devops_prompt,
)
from backend.agents.devops.schemas import DevOpsResult, empty_devops_result
from backend.agents.parsing import as_string_list, extract_json_object
from backend.agents.runtime import call_llm, call_tool, emit_step_event
from backend.agents.state import FileRef, RunState, StepEventCallback, StepError
from backend.security.approval import ApprovalRequiredError

_STATUS_ALIASES = {
    "yes": "ok",
    "done": "ok",
    "ready": "ok",
    "in_progress": "partial",
    "incomplete": "partial",
    "warning": "partial",
    "no": "missing",
    "absent": "missing",
    "not_started": "missing",
    "failed": "missing",
}


async def _emit(state: RunState, step: str, status: str) -> None:
    callback: StepEventCallback | None = state.get("event_callback")
    await emit_step_event(callback, step, status)


def _analysis_summary(analysis: Any) -> str:
    if isinstance(analysis, dict):
        return str(analysis.get("summary") or "")
    return str(getattr(analysis, "summary", "") or "")


def _review_summary(state: RunState) -> str:
    review = state.get("review")
    if isinstance(review, dict):
        return f"verdict={review.get('verdict')}; comments={len(review.get('comments') or [])}"
    if review is not None:
        comments = getattr(review, "comments", []) or []
        return f"verdict={getattr(review, 'verdict', 'comment')}; comments={len(comments)}"
    return ""


def _test_summary(state: RunState) -> str:
    raw = state.get("test_results") or {}
    if isinstance(raw, dict) and isinstance(raw.get("test_generation"), dict):
        raw = raw["test_generation"]
    if not isinstance(raw, dict):
        return ""
    return (
        f"passed={raw.get('passed', 0)}; failed={raw.get('failed', 0)}; "
        f"files={len(raw.get('generated_test_files') or [])}"
    )


def _sonar_issues(sonarqube_data: Any) -> list[dict[str, Any]]:
    if not isinstance(sonarqube_data, dict):
        return []
    issues = sonarqube_data.get("issues")
    if isinstance(issues, dict):
        issues = issues.get("issues") or issues.get("results")
    return [item for item in issues if isinstance(item, dict)] if isinstance(issues, list) else []


def _normalize_status(value: Any) -> str:
    text = str(value or "missing").strip().lower()
    text = _STATUS_ALIASES.get(text, text)
    return text if text in {"ok", "partial", "missing"} else "missing"


def _normalize_payload(payload: dict[str, Any]) -> dict[str, Any]:
    readiness: list[dict[str, Any]] = []
    raw_items = payload.get("deployment_readiness")
    for item in raw_items if isinstance(raw_items, list) else []:
        if not isinstance(item, dict):
            continue
        readiness.append(
            {
                "item": str(item.get("item") or item.get("name") or "unnamed"),
                "status": _normalize_status(item.get("status")),
                "notes": str(item.get("notes") or item.get("details") or ""),
            }
        )
    return {
        "ci_workflow_suggestions": as_string_list(payload.get("ci_workflow_suggestions")),
        "dockerfile_observations": as_string_list(payload.get("dockerfile_observations")),
        "deployment_readiness": readiness,
        "proposed_pr_comment": str(payload.get("proposed_pr_comment") or ""),
    }


def _parse_devops(raw_text: str) -> DevOpsResult | None:
    payload = extract_json_object(raw_text)
    if payload is None:
        return None
    try:
        return DevOpsResult.model_validate(_normalize_payload(payload))
    except ValueError:
        return None


def _repo_target(state: RunState) -> tuple[str, str]:
    """Extract owner/repo from the run URL or GitHub data without trusting it."""
    repo_url = state.get("repo_url")
    if isinstance(repo_url, str):
        parsed = urlsplit(repo_url)
        parts = [part for part in parsed.path.strip("/").split("/") if part]
        if parsed.hostname == "github.com" and len(parts) >= 2:
            return parts[0], parts[1].removesuffix(".git")
    data = state.get("github_data")
    if isinstance(data, dict):
        repository = data.get("repository")
        if isinstance(repository, dict):
            owner = repository.get("owner") or {}
            if isinstance(owner, dict) and owner.get("login"):
                return str(owner["login"]), str(repository.get("name") or "unknown")
    return "unknown", "unknown"


async def prepare_context(state: RunState) -> dict[str, Any]:
    """Load fixture files when the DevOps agent runs standalone."""
    if state.get("files"):
        return {}
    await _emit(state, "ensure_files", "running")
    files: list[FileRef] = await call_tool(
        "load_fixture_files",
        agent="devops",
        run_id=state.get("run_id"),
    )
    await _emit(state, "ensure_files", "completed")
    return {"files": files, "source": state.get("source") or "fixture"}


def _static_devops_payload(state: RunState) -> tuple[list[dict[str, Any]], dict[str, Any]]:
    """Run local deterministic checks; never raises."""
    from backend.agents.devops.static_checks import static_devops_checks

    try:
        outcome = static_devops_checks(list(state.get("files", [])))
    except Exception:  # noqa: BLE001 - static checks must degrade, not crash
        return [], {}
    return list(outcome.get("findings") or []), dict(outcome.get("inventory") or {})


def _merge_static_into_result(
    result: DevOpsResult, static_findings: list[dict[str, Any]], inventory: dict[str, Any]
) -> DevOpsResult:
    """Static inventory/findings win; SLM text is explanation only."""
    from backend.agents.devops.schemas import StaticFinding

    validated: list[StaticFinding] = []
    for item in static_findings or []:
        try:
            validated.append(StaticFinding.model_validate(item))
        except Exception:  # noqa: BLE001 - skip malformed static rows
            continue
    updates: dict[str, Any] = {}
    if inventory:
        updates["inventory"] = inventory
    if validated:
        updates["static_findings"] = validated
    return result.model_copy(update=updates) if updates else result


async def assess_devops(state: RunState) -> dict[str, Any]:
    """Static local checks first; SLM only explains proven observations."""
    await _emit(state, "assess", "running")
    static_findings, inventory = _static_devops_payload(state)
    prompt = build_devops_prompt(
        state.get("files", []),
        _analysis_summary(state.get("analysis")),
        _review_summary(state),
        _test_summary(state),
        _sonar_issues(state.get("sonarqube_data")),
    )
    errors: list[StepError] = list(state.get("errors", []))
    try:
        response = await call_llm(
            prompt,
            system=SYSTEM_PROMPT,
            agent="devops",
            run_id=state.get("run_id"),
            format=DevOpsResult.model_json_schema(),
        )
        result = _parse_devops(response.text)
        if result is None:
            response = await call_llm(
                prompt + "\n\nReturn corrected JSON matching the DevOps schema.",
                system=SYSTEM_PROMPT,
                agent="devops",
                run_id=state.get("run_id"),
                format=DevOpsResult.model_json_schema(),
            )
            result = _parse_devops(response.text)
        if result is None:
            result = empty_devops_result()
            errors.append(
                {
                    "step": "assess",
                    "message": "Model output could not be parsed as a DevOps result.",
                }
            )
        result = _merge_static_into_result(result, static_findings, inventory)
    except Exception as exc:
        # Static local proofs must survive an SLM timeout (same pattern as Semgrep).
        if static_findings or inventory:
            errors.append({"step": "assess", "message": f"SLM explanation failed, keeping static DevOps checks: {exc}"})
            fallback = _merge_static_into_result(
                empty_devops_result(), static_findings, inventory
            )
            await _emit(state, "assess", "completed")
            return {"devops": fallback, "errors": errors}
        await _emit(state, "assess", "failed")
        errors.append({"step": "assess", "message": str(exc)})
        return {
            "devops": empty_devops_result(),
            "errors": errors,
        }
    await _emit(state, "assess", "completed")
    return {
        "devops": result,
        "model": response.model,
        "prompt_tokens": response.prompt_tokens,
        "completion_tokens": response.completion_tokens,
        "latency_ms": response.latency_ms,
        "errors": errors,
    }


async def propose_github_action(state: RunState) -> dict[str, Any]:
    """Queue the proposed GitHub comment for human approval; never execute it."""
    await _emit(state, "propose_github_action", "running")
    devops = state.get("devops") or empty_devops_result()
    comment = devops.proposed_pr_comment.strip()
    if not comment:
        await _emit(state, "propose_github_action", "completed")
        return {"approval_required": False, "approval_id": None}
    owner, repo = _repo_target(state)
    try:
        await call_tool(
            "github.add_issue_comment",
            {"owner": owner, "repo": repo, "body": comment},
            agent="devops",
            run_id=state.get("run_id"),
        )
    except ApprovalRequiredError as exc:
        await _emit(state, "propose_github_action", "completed")
        return {
            "approval_required": True,
            "approval_id": getattr(exc, "request_id", None),
        }
    except PermissionError as exc:
        errors: list[StepError] = list(state.get("errors", []))
        errors.append({"step": "propose_github_action", "message": str(exc)})
        await _emit(state, "propose_github_action", "failed")
        return {"approval_required": False, "approval_id": None, "errors": errors}
    except Exception as exc:  # noqa: BLE001 - a failed GitHub write must not lose the rest of the report
        errors: list[StepError] = list(state.get("errors", []))
        errors.append({"step": "propose_github_action", "message": str(exc)})
        await _emit(state, "propose_github_action", "failed")
        return {"approval_required": False, "approval_id": None, "errors": errors}
    await _emit(state, "propose_github_action", "completed")
    return {"approval_required": False, "approval_id": None}


async def finish(state: RunState) -> dict[str, Any]:
    """Assemble the DevOps report."""
    await _emit(state, "finish", "running")
    devops = state.get("devops") or empty_devops_result()
    report = {
        "devops": devops.model_dump(mode="json"),
        "approval_required": bool(state.get("approval_required")),
        "approval_id": state.get("approval_id"),
        "prompt_version": PROMPT_VERSION,
        "model": state.get("model"),
        "prompt_tokens": state.get("prompt_tokens"),
        "completion_tokens": state.get("completion_tokens"),
        "latency_ms": state.get("latency_ms"),
    }
    await _emit(state, "finish", "completed")
    return {"devops_report": report, "errors": list(state.get("errors", []))}
