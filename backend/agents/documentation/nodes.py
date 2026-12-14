"""LangGraph nodes for the documentation agent."""

from typing import Any

from backend.agents.documentation.prompts import (
    PROMPT_VERSION,
    SYSTEM_PROMPT,
    build_documentation_prompt,
)
from backend.agents.documentation.schemas import (
    DocumentationResult,
    empty_documentation_result,
)
from backend.agents.parsing import as_string_list, extract_json_object, safe_relative_path
from backend.agents.runtime import call_llm, call_tool, emit_step_event
from backend.agents.state import FileRef, RunState, StepEventCallback, StepError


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


def _sonar_issues(sonarqube_data: Any) -> list[dict[str, Any]]:
    if not isinstance(sonarqube_data, dict):
        return []
    issues = sonarqube_data.get("issues")
    if isinstance(issues, dict):
        issues = issues.get("issues") or issues.get("results")
    return [item for item in issues if isinstance(item, dict)] if isinstance(issues, list) else []


def _normalize_payload(payload: dict[str, Any]) -> dict[str, Any]:
    sections: list[dict[str, Any]] = []
    raw_sections = payload.get("readme_sections") or payload.get("sections")
    for item in raw_sections if isinstance(raw_sections, list) else []:
        if isinstance(item, dict):
            sections.append(
                {
                    "title": str(item.get("title") or item.get("heading") or "Section"),
                    "content": str(item.get("content") or item.get("body") or ""),
                }
            )
        elif isinstance(item, str):
            sections.append({"title": "Section", "content": item})
    suggestions: list[dict[str, Any]] = []
    raw_suggestions = payload.get("docstring_suggestions") or payload.get("docstrings")
    for item in raw_suggestions if isinstance(raw_suggestions, list) else []:
        if not isinstance(item, dict):
            continue
        path = safe_relative_path(item.get("file") or item.get("path"))
        if path is None:
            continue
        suggestions.append(
            {
                "file": path,
                "symbol": str(item.get("symbol") or item.get("name") or ""),
                "suggestion": str(item.get("suggestion") or item.get("docstring") or ""),
            }
        )
    return {
        "readme_sections": sections,
        "docstring_suggestions": suggestions,
        "api_notes": as_string_list(payload.get("api_notes") or payload.get("notes")),
    }


def _parse_documentation(raw_text: str) -> DocumentationResult | None:
    payload = extract_json_object(raw_text)
    if payload is None:
        return None
    try:
        return DocumentationResult.model_validate(_normalize_payload(payload))
    except ValueError:
        return None


async def prepare_context(state: RunState) -> dict[str, Any]:
    """Load fixture files when the documentation agent runs standalone."""
    if state.get("files"):
        return {}
    await _emit(state, "ensure_files", "running")
    files: list[FileRef] = await call_tool(
        "load_fixture_files",
        agent="documentation",
        run_id=state.get("run_id"),
    )
    await _emit(state, "ensure_files", "completed")
    return {"files": files, "source": state.get("source") or "fixture"}


async def document_code(state: RunState) -> dict[str, Any]:
    """Ask the model for structured documentation."""
    await _emit(state, "document", "running")
    prompt = build_documentation_prompt(
        state.get("files", []),
        _analysis_summary(state.get("analysis")),
        _review_summary(state),
        _sonar_issues(state.get("sonarqube_data")),
    )
    errors: list[StepError] = list(state.get("errors", []))
    try:
        response = await call_llm(
            prompt,
            system=SYSTEM_PROMPT,
            agent="documentation",
            run_id=state.get("run_id"),
            format=DocumentationResult.model_json_schema(),
        )
        result = _parse_documentation(response.text)
        if result is None:
            response = await call_llm(
                prompt + "\n\nReturn corrected JSON matching the documentation schema.",
                system=SYSTEM_PROMPT,
                agent="documentation",
                run_id=state.get("run_id"),
                format=DocumentationResult.model_json_schema(),
            )
            result = _parse_documentation(response.text)
        if result is None:
            result = empty_documentation_result()
            errors.append(
                {
                    "step": "document",
                    "message": "Model output could not be parsed as documentation.",
                }
            )
    except Exception as exc:
        await _emit(state, "document", "failed")
        errors.append({"step": "document", "message": str(exc)})
        return {"documentation": empty_documentation_result(), "errors": errors}
    await _emit(state, "document", "completed")
    return {
        "documentation": result,
        "model": response.model,
        "prompt_tokens": response.prompt_tokens,
        "completion_tokens": response.completion_tokens,
        "latency_ms": response.latency_ms,
        "errors": errors,
    }


async def finish(state: RunState) -> dict[str, Any]:
    """Assemble the documentation report."""
    await _emit(state, "finish", "running")
    documentation = state.get("documentation") or empty_documentation_result()
    report = {
        "documentation": documentation.model_dump(mode="json"),
        "prompt_version": PROMPT_VERSION,
        "model": state.get("model"),
        "prompt_tokens": state.get("prompt_tokens"),
        "completion_tokens": state.get("completion_tokens"),
        "latency_ms": state.get("latency_ms"),
    }
    await _emit(state, "finish", "completed")
    return {"documentation_report": report, "errors": list(state.get("errors", []))}
