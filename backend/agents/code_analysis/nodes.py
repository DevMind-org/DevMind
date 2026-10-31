"""LangGraph nodes for the Phase 3 code-analysis workflow."""

import json
from typing import Any

from backend.agents.code_analysis.prompts import (
    PROMPT_VERSION,
    SYSTEM_PROMPT,
    build_analysis_prompt,
)
from backend.agents.code_analysis.schemas import CodeAnalysisResult, empty_analysis_result
from backend.agents.runtime import call_llm, call_tool, emit_step_event
from backend.agents.state import RunState, StepEventCallback, StepError


async def _emit(state: RunState, step: str, status: str) -> None:
    callback: StepEventCallback | None = state.get("event_callback")
    await emit_step_event(callback, step, status)


async def load_files(state: RunState) -> dict[str, Any]:
    """Load fixture source and call the stub metrics tool."""
    await _emit(state, "load_files", "running")
    try:
        files = await call_tool("load_fixture_files")
        if not isinstance(files, list):
            raise TypeError("Fixture loader returned an invalid file list")
        metrics = await call_tool("get_file_metrics", {"files": files})
        if not isinstance(metrics, dict) or not all(
            isinstance(value, int) and not isinstance(value, bool) for value in metrics.values()
        ):
            raise TypeError("Metrics tool returned invalid metrics")
    except Exception:
        await _emit(state, "load_files", "failed")
        raise
    await _emit(state, "load_files", "completed")
    return {"files": files, "file_metrics": metrics}


async def analyze(state: RunState) -> dict[str, Any]:
    """Request a structured analysis from the configured SLM."""
    await _emit(state, "analyze", "running")
    try:
        prompt = build_analysis_prompt(
            state.get("files", []),
            state.get("file_metrics", {}),
        )
        response = await call_llm(prompt, system=SYSTEM_PROMPT)
        if _parse_analysis(response.text) is None:
            response = await call_llm(
                f"{prompt}\n\nYour previous response was invalid. "
                "Return a corrected JSON object matching the requested fields.",
                system=SYSTEM_PROMPT,
            )
    except Exception:
        await _emit(state, "analyze", "failed")
        raise
    await _emit(state, "analyze", "completed")
    return {
        "raw_analysis": response.text,
        "model": response.model,
        "prompt_tokens": response.prompt_tokens,
        "completion_tokens": response.completion_tokens,
        "latency_ms": response.latency_ms,
    }


def _parse_analysis(raw_text: str) -> CodeAnalysisResult | None:
    """Parse model JSON, allowing a surrounding prose or Markdown wrapper."""
    try:
        return CodeAnalysisResult.model_validate_json(raw_text)
    except ValueError:
        start = raw_text.find("{")
        if start < 0:
            return None
        try:
            parsed, _ = json.JSONDecoder().raw_decode(raw_text[start:])
            return CodeAnalysisResult.model_validate(parsed)
        except (json.JSONDecodeError, ValueError):
            return None


async def parse_result(state: RunState) -> dict[str, Any]:
    """Validate model output and provide a safe empty result when it is malformed."""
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
        "errors": state.get("errors", []),
        "model": state.get("model"),
        "prompt_tokens": state.get("prompt_tokens"),
        "completion_tokens": state.get("completion_tokens"),
        "latency_ms": state.get("latency_ms"),
        "prompt_version": PROMPT_VERSION,
    }
    await _emit(state, "finish", "completed")
    return {"final_report": report}
