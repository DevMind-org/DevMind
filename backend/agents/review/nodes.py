"""LangGraph nodes for code review."""

from typing import Any

from backend.agents.parsing import (
    as_string_list,
    clamp_line,
    extract_json_object,
    normalize_severity,
)
from backend.agents.review.prompts import (
    PROMPT_VERSION,
    SYSTEM_PROMPT,
    build_review_prompt,
)
from backend.agents.review.schemas import ReviewResult, empty_review_result
from backend.agents.runtime import call_llm, call_tool, emit_step_event
from backend.agents.state import FileRef, RunState, StepEventCallback, StepError

_VERDICT_ALIASES = {
    "approved": "approve",
    "accept": "approve",
    "lgtm": "approve",
    "changes_requested": "request_changes",
    "request-changes": "request_changes",
    "reject": "request_changes",
    "needs_work": "request_changes",
    "note": "comment",
    "neutral": "comment",
}


async def _emit(state: RunState, step: str, status: str) -> None:
    callback: StepEventCallback | None = state.get("event_callback")
    await emit_step_event(callback, step, status)


def _analysis_context(analysis: Any) -> tuple[str, list[dict[str, Any]]]:
    """Read analysis fields from either a typed result or a plain dict."""
    if analysis is None:
        return "", []
    if isinstance(analysis, dict):
        summary = str(analysis.get("summary") or "")
        raw_findings = analysis.get("findings") or []
    else:
        summary = str(getattr(analysis, "summary", "") or "")
        raw_findings = getattr(analysis, "findings", []) or []
    findings: list[dict[str, Any]] = []
    for item in raw_findings:
        if hasattr(item, "model_dump"):
            findings.append(item.model_dump())
        elif isinstance(item, dict):
            findings.append(item)
    return summary, findings


def _sonar_issues(sonarqube_data: Any) -> list[dict[str, Any]]:
    """Extract issues from a SonarQube payload when present."""
    if not isinstance(sonarqube_data, dict):
        return []
    issues = sonarqube_data.get("issues")
    if isinstance(issues, dict):
        issues = issues.get("issues") or issues.get("results")
    return [item for item in issues if isinstance(item, dict)] if isinstance(issues, list) else []


def _normalize_payload(payload: dict[str, Any]) -> dict[str, Any]:
    """Coerce small-model deviations into the strict review schema."""
    comments: list[dict[str, Any]] = []
    raw_comments = payload.get("comments")
    for item in raw_comments if isinstance(raw_comments, list) else []:
        if not isinstance(item, dict):
            continue
        comments.append(
            {
                "file": str(item.get("file") or item.get("path") or "unknown"),
                "line": clamp_line(item.get("line")),
                "severity": normalize_severity(item.get("severity")),
                "message": str(item.get("message") or item.get("description") or ""),
            }
        )
    verdict = str(payload.get("verdict") or "comment").strip().lower()
    verdict = _VERDICT_ALIASES.get(verdict, verdict)
    if verdict not in {"approve", "request_changes", "comment"}:
        verdict = "comment"
    notes = payload.get("maintainability_notes")
    return {
        "comments": comments,
        "verdict": verdict,
        "maintainability_notes": as_string_list(notes),
    }


def _parse_review(raw_text: str) -> ReviewResult | None:
    """Parse and normalize review JSON, tolerating prose and Markdown fences."""
    payload = extract_json_object(raw_text)
    if payload is None:
        return None
    try:
        return ReviewResult.model_validate(_normalize_payload(payload))
    except ValueError:
        return None


async def ensure_files(state: RunState) -> dict[str, Any]:
    """Load the local fixture when the review runs standalone."""
    if state.get("files"):
        return {}
    await _emit(state, "ensure_files", "running")
    files: list[FileRef] = await call_tool(
        "load_fixture_files",
        agent="review",
        run_id=state.get("run_id"),
    )
    await _emit(state, "ensure_files", "completed")
    return {"files": files, "source": state.get("source") or "fixture"}


async def review_code(state: RunState) -> dict[str, Any]:
    """Ask the model for a structured review and handle malformed output safely."""
    await _emit(state, "review", "running")
    summary, findings = _analysis_context(state.get("analysis"))
    prompt = build_review_prompt(
        state.get("files", []),
        summary,
        findings,
        _sonar_issues(state.get("sonarqube_data")),
    )
    errors: list[StepError] = list(state.get("errors", []))
    try:
        response = await call_llm(
            prompt,
            system=SYSTEM_PROMPT,
            agent="review",
            run_id=state.get("run_id"),
            format=ReviewResult.model_json_schema(),
        )
        review = _parse_review(response.text)
        if review is None:
            response = await call_llm(
                prompt + "\n\nReturn corrected JSON matching the review schema.",
                system=SYSTEM_PROMPT,
                agent="review",
                run_id=state.get("run_id"),
                format=ReviewResult.model_json_schema(),
            )
            review = _parse_review(response.text)
        if review is None:
            review = empty_review_result()
            errors.append(
                {
                    "step": "review",
                    "message": "Model output could not be parsed as a review result.",
                }
            )
    except Exception as exc:
        await _emit(state, "review", "failed")
        errors.append({"step": "review", "message": str(exc)})
        return {
            "review_report": {
                "review": empty_review_result().model_dump(mode="json"),
                "prompt_version": PROMPT_VERSION,
                "errors": errors,
            },
            "errors": errors,
        }
    await _emit(state, "review", "completed")
    return {
        "review": review,
        "raw_review": response.text,
        "model": response.model,
        "prompt_tokens": response.prompt_tokens,
        "completion_tokens": response.completion_tokens,
        "latency_ms": response.latency_ms,
        "errors": errors,
    }


async def finish(state: RunState) -> dict[str, Any]:
    """Assemble the review report stored by the parent workflow."""
    await _emit(state, "finish", "running")
    review = state.get("review") or empty_review_result()
    report = {
        "review": review.model_dump(mode="json"),
        "prompt_version": PROMPT_VERSION,
        "model": state.get("model"),
        "prompt_tokens": state.get("prompt_tokens"),
        "completion_tokens": state.get("completion_tokens"),
        "latency_ms": state.get("latency_ms"),
    }
    await _emit(state, "finish", "completed")
    return {"review_report": report, "errors": list(state.get("errors", []))}
