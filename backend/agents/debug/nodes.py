"""LangGraph nodes for the debug agent."""

from typing import Any

from backend.agents.debug.prompts import (
    PROMPT_VERSION,
    SYSTEM_PROMPT,
    build_debug_prompt,
)
from backend.agents.debug.schemas import DebugPayload, FixSuggestion
from backend.agents.parsing import extract_json_object, safe_relative_path
from backend.agents.runtime import call_llm, call_tool, emit_step_event
from backend.agents.state import FileRef, RunState, StepEventCallback, StepError

MAX_DEBUG_ATTEMPTS = 2


async def _emit(state: RunState, step: str, status: str) -> None:
    callback: StepEventCallback | None = state.get("event_callback")
    await emit_step_event(callback, step, status)


def _test_summary(state: RunState) -> tuple[int, int, list[str], str, str]:
    """Read pass/fail details from the shared test-generation report."""
    raw = state.get("test_results") or {}
    if isinstance(raw, dict) and isinstance(raw.get("test_generation"), dict):
        raw = raw["test_generation"]
    if not isinstance(raw, dict):
        raw = {}
    return (
        int(raw.get("passed") or 0),
        int(raw.get("failed") or 0),
        [str(name) for name in raw.get("failing_test_names") or []],
        str(raw.get("stdout") or ""),
        str(raw.get("stderr") or ""),
    )


def _analysis_summary(analysis: Any) -> str:
    """Read a summary from a typed analysis or a plain dict."""
    if isinstance(analysis, dict):
        return str(analysis.get("summary") or "")
    return str(getattr(analysis, "summary", "") or "")


def _normalize_fix(item: dict[str, Any]) -> dict[str, Any] | None:
    """Keep only safe repository-relative fixes."""
    path = safe_relative_path(item.get("file") or item.get("path"))
    if path is None:
        return None
    fixed_content = item.get("fixed_content")
    return {
        "file": path,
        "patch": str(item.get("patch") or item.get("diff") or ""),
        "explanation": str(item.get("explanation") or item.get("message") or ""),
        "fixed_content": str(fixed_content) if isinstance(fixed_content, str) else None,
    }


def _parse_fixes(raw_text: str) -> list[FixSuggestion] | None:
    """Parse model fixes and reject unsafe paths."""
    payload = extract_json_object(raw_text)
    if payload is None:
        return None
    raw_fixes = payload.get("fixes")
    if not isinstance(raw_fixes, list):
        return None
    fixes: list[FixSuggestion] = []
    for item in raw_fixes:
        if not isinstance(item, dict):
            continue
        normalized = _normalize_fix(item)
        if normalized is not None:
            fixes.append(FixSuggestion(**normalized))
    return fixes


async def prepare_context(state: RunState) -> dict[str, Any]:
    """Load fixture files and initialize the bounded attempt counter."""
    files: list[FileRef] = list(state.get("files", []))
    if not files:
        await _emit(state, "ensure_files", "running")
        files = await call_tool(
            "load_fixture_files",
            agent="debug",
            run_id=state.get("run_id"),
        )
        await _emit(state, "ensure_files", "completed")
    return {"files": files, "debug_attempts": int(state.get("debug_attempts") or 0)}


async def propose_fixes(state: RunState) -> dict[str, Any]:
    """Ask the model for fix suggestions and tolerate malformed JSON."""
    await _emit(state, "propose_fixes", "running")
    passed, failed, failing_tests, stdout, stderr = _test_summary(state)
    prompt = build_debug_prompt(
        state.get("files", []),
        failing_tests,
        passed,
        failed,
        stdout,
        stderr,
        _analysis_summary(state.get("analysis")),
    )
    errors: list[StepError] = list(state.get("errors", []))
    attempts = int(state.get("debug_attempts") or 0) + 1
    try:
        response = await call_llm(
            prompt,
            system=SYSTEM_PROMPT,
            agent="debug",
            run_id=state.get("run_id"),
            format=DebugPayload.model_json_schema(),
        )
        fixes = _parse_fixes(response.text)
        if fixes is None:
            response = await call_llm(
                prompt + "\n\nReturn corrected JSON with a fixes array.",
                system=SYSTEM_PROMPT,
                agent="debug",
                run_id=state.get("run_id"),
                format=DebugPayload.model_json_schema(),
            )
            fixes = _parse_fixes(response.text)
        if fixes is None:
            fixes = []
            errors.append(
                {
                    "step": "propose_fixes",
                    "message": "Model output could not be parsed as fix suggestions.",
                }
            )
    except Exception as exc:
        await _emit(state, "propose_fixes", "failed")
        errors.append({"step": "propose_fixes", "message": str(exc)})
        return {"fixes": [], "debug_attempts": attempts, "errors": errors}
    await _emit(state, "propose_fixes", "completed")
    return {
        "fixes": fixes,
        "debug_attempts": attempts,
        "model": response.model,
        "prompt_tokens": response.prompt_tokens,
        "completion_tokens": response.completion_tokens,
        "latency_ms": response.latency_ms,
        "errors": errors,
    }


def _has_failures(state: RunState) -> bool:
    _, failed, _, _, _ = _test_summary(state)
    return failed > 0


def _can_verify(state: RunState) -> bool:
    """Verify only when the model supplied full file replacements and tests exist."""
    fixes = state.get("fixes") or []
    sandbox_files = state.get("sandbox_files") or {}
    return bool(
        _has_failures(state)
        and sandbox_files
        and any(fix.fixed_content for fix in fixes)
        and int(state.get("debug_attempts") or 0) <= MAX_DEBUG_ATTEMPTS
    )


def route_after_propose(state: RunState) -> str:
    """Skip verification when there is nothing runnable to verify."""
    return "verify_fixes" if _can_verify(state) else "finish"


async def verify_fixes(state: RunState) -> dict[str, Any]:
    """Apply full-file fixes in memory, re-run tests in the sandbox, and report results."""
    await _emit(state, "verify_fixes", "running")
    sandbox_files = dict(state.get("sandbox_files") or {})
    applied = 0
    for fix in state.get("fixes") or []:
        if fix.fixed_content and fix.file in sandbox_files:
            sandbox_files[fix.file] = fix.fixed_content
            applied += 1
    if not applied:
        await _emit(state, "verify_fixes", "completed")
        return {"verify_error": True}
    errors: list[StepError] = list(state.get("errors", []))
    try:
        output = await call_tool(
            "sandbox.run_tests",
            {"files": sandbox_files, "command": ["python", "-m", "pytest", "-q"]},
            agent="debug",
            run_id=state.get("run_id"),
        )
    except Exception as exc:
        await _emit(state, "verify_fixes", "failed")
        errors.append({"step": "verify_fixes", "message": str(exc)})
        return {"verify_error": True, "errors": errors}
    passed = int(output.get("passed") and 1 or 0)
    test_results = {
        "test_generation": {
            "generated_test_files": list(state.get("generated_test_files", {}).keys()),
            "passed": passed,
            "failed": 0 if output.get("passed") else 1,
            "failing_test_names": [],
            "stdout": str(output.get("stdout") or ""),
            "stderr": str(output.get("stderr") or ""),
            "coverage_percent": None,
            "pass_rate_percent": 100.0 if output.get("passed") else 0.0,
        }
    }
    await _emit(state, "verify_fixes", "completed")
    return {
        "sandbox_files": sandbox_files,
        "test_run_output": output,
        "test_results": test_results,
        "verify_error": False,
        "errors": errors,
    }


def route_after_verify(state: RunState) -> str:
    """Retry the model at most twice, then finish with the best result."""
    if state.get("verify_error"):
        return "finish"
    if _has_failures(state) and int(state.get("debug_attempts") or 0) < MAX_DEBUG_ATTEMPTS:
        return "propose_fixes"
    return "finish"


async def finish(state: RunState) -> dict[str, Any]:
    """Assemble the debug report."""
    await _emit(state, "finish", "running")
    fixes = state.get("fixes") or []
    report = {
        "debug": {
            "fixes": [
                fix.model_dump(mode="json") if hasattr(fix, "model_dump") else fix
                for fix in fixes
            ],
            "attempts": int(state.get("debug_attempts") or 0),
            "test_results": state.get("test_results"),
        },
        "prompt_version": PROMPT_VERSION,
        "model": state.get("model"),
        "prompt_tokens": state.get("prompt_tokens"),
        "completion_tokens": state.get("completion_tokens"),
        "latency_ms": state.get("latency_ms"),
    }
    await _emit(state, "finish", "completed")
    return {"debug_report": report, "errors": list(state.get("errors", []))}
