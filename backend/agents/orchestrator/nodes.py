"""Nodes for the full multi-agent pipeline."""

from __future__ import annotations

from typing import Any, Awaitable, Callable

from backend.agents.code_analysis.nodes import (
    analyze as code_analysis_node,
    finish as code_analysis_finish,
    ingest_repo as ingest_repo_node,
    parse_result as code_analysis_parse,
)
from backend.agents.code_analysis.prompts import PROMPT_VERSION as CODE_ANALYSIS_VERSION
from backend.agents.debug.nodes import (
    finish as debug_finish,
    prepare_context as debug_prepare,
    propose_fixes as debug_propose,
    route_after_propose,
    route_after_verify,
    verify_fixes,
)
from backend.agents.debug.prompts import PROMPT_VERSION as DEBUG_VERSION
from backend.agents.devops.nodes import (
    assess_devops,
    finish as devops_finish,
    prepare_context as devops_prepare,
    propose_github_action,
)
from backend.agents.devops.prompts import PROMPT_VERSION as DEVOPS_VERSION
from backend.agents.documentation.nodes import (
    document_code,
    finish as documentation_finish,
    prepare_context as documentation_prepare,
)
from backend.agents.documentation.prompts import PROMPT_VERSION as DOCUMENTATION_VERSION
from backend.agents.report.nodes import build_final_report
from backend.agents.review.nodes import (
    ensure_files,
    finish as review_finish,
    review_code,
)
from backend.agents.review.prompts import PROMPT_VERSION as REVIEW_VERSION
from backend.agents.runtime import (
    emit_step_event,
    get_event_callback,
    raise_if_cancelled,
)
from backend.agents.state import RunState, StepError
from backend.agents.test_generation.nodes import (
    collect_results,
    generate_tests,
    run_tests,
    select_targets,
    write_tests,
)
from backend.agents.test_generation.prompts import PROMPT_VERSION as TEST_VERSION
from backend.security.approval import ApprovalRequiredError

PROMPT_VERSIONS = {
    "code_analysis": CODE_ANALYSIS_VERSION,
    "review": REVIEW_VERSION,
    "test_generation": TEST_VERSION,
    "debug": DEBUG_VERSION,
    "devops": DEVOPS_VERSION,
    "documentation": DOCUMENTATION_VERSION,
}

Runner = Callable[[RunState], Awaitable[dict[str, Any]]]


def _callback(state: RunState):
    return state.get("event_callback") or get_event_callback(state.get("run_id"))


async def _scoped_callback(state: RunState, agent: str):
    base = _callback(state)

    async def scoped(step: str, status: str) -> None:
        await emit_step_event(base, f"{agent}.{step}", status)

    return scoped


async def _run_direct(state: RunState, agent: str, node) -> dict[str, Any]:
    """Run one node function with events prefixed by the owning agent."""
    child = dict(state)
    child["event_callback"] = await _scoped_callback(state, agent)
    result = await node(child)
    result.pop("event_callback", None)
    return result


async def _run_sequence(state: RunState, agent: str, nodes: list) -> dict[str, Any]:
    """Run a linear agent workflow without nesting a checkpointed subgraph."""
    current = dict(state)
    for node in nodes:
        current.update(await _run_direct(current, agent, node))
    return current


async def _run_debug_sequence(state: RunState) -> dict[str, Any]:
    """Run the debug agent with its bounded propose/verify loop."""
    current = dict(state)
    current.update(await _run_direct(current, "debug", debug_prepare))
    current.update(await _run_direct(current, "debug", debug_propose))
    while route_after_propose(current) == "verify_fixes":
        current.update(await _run_direct(current, "debug", verify_fixes))
        if route_after_verify(current) != "propose_fixes":
            break
        current.update(await _run_direct(current, "debug", debug_propose))
    current.update(await _run_direct(current, "debug", debug_finish))
    return current


def _record_usage(state: RunState, agent: str, result: dict[str, Any]) -> dict[str, Any]:
    """Append token/latency accounting when the step actually called a model."""
    model = result.get("model")
    if not model or result.get("prompt_tokens") is None:
        return result
    usage = [dict(item) for item in state.get("step_usage") or [] if isinstance(item, dict)]
    usage.append(
        {
            "step": agent,
            "agent": agent,
            "model": model,
            "prompt_version": PROMPT_VERSIONS.get(agent),
            "prompt_tokens": result.get("prompt_tokens"),
            "completion_tokens": result.get("completion_tokens"),
            "latency_ms": result.get("latency_ms"),
        }
    )
    updated = dict(result)
    updated["step_usage"] = usage
    return updated


async def _guarded(state: RunState, agent: str, runner: Runner) -> dict[str, Any]:
    """Run one step and convert fatal errors into a partial-report marker."""
    if state.get("fatal_error"):
        return {}
    await raise_if_cancelled(state.get("run_id"))
    try:
        result = await runner(state)
    except ApprovalRequiredError:
        raise
    except Exception as exc:  # noqa: BLE001 - recorded for the final partial report
        errors: list[StepError] = list(state.get("errors") or [])
        errors.append({"step": agent, "message": str(exc)})
        return {
            "fatal_error": {"step": agent, "message": str(exc)},
            "errors": errors,
        }
    return _record_usage(state, agent, result)


async def run_ingest(state: RunState) -> dict[str, Any]:
    """Load repository files through the code-analysis ingestion step."""
    return await _guarded(
        state,
        "code_analysis",
        lambda current: _run_direct(current, "code_analysis", ingest_repo_node),
    )


async def run_code_analysis(state: RunState) -> dict[str, Any]:
    """Run the analysis steps after ingestion."""
    return await _guarded(
        state,
        "code_analysis",
        lambda current: _run_sequence(
            current,
            "code_analysis",
            [code_analysis_node, code_analysis_parse, code_analysis_finish],
        ),
    )


async def run_review(state: RunState) -> dict[str, Any]:
    """Run the review agent on the repository and analysis results."""
    return await _guarded(
        state,
        "review",
        lambda current: _run_sequence(
            current,
            "review",
            [ensure_files, review_code, review_finish],
        ),
    )


async def run_test_generation(state: RunState) -> dict[str, Any]:
    """Generate tests, execute them in the sandbox, and collect results."""
    return await _guarded(
        state,
        "test_generation",
        lambda current: _run_sequence(
            current,
            "test_generation",
            [select_targets, generate_tests, write_tests, run_tests, collect_results],
        ),
    )


async def run_debug(state: RunState) -> dict[str, Any]:
    """Propose fixes and verify them in the sandbox when tests failed."""
    return await _guarded(state, "debug", _run_debug_sequence)


def _quality_summary(state: RunState) -> dict[str, Any]:
    """Normalize SonarQube data already gathered during ingestion."""
    sonar = state.get("sonarqube_data")
    if not isinstance(sonar, dict) or not sonar:
        return {"available": False, "reason": "No SonarQube analysis data for this run"}
    if sonar.get("available") is False:
        return {
            "available": False,
            "reason": sonar.get("reason") or sonar.get("error") or "SonarQube unavailable",
        }
    quality_gate = sonar.get("quality_gate") or sonar.get("qualityGate")
    issues = sonar.get("issues") or sonar.get("categorized_issues") or []
    return {
        "available": True,
        "quality_gate": quality_gate,
        "issue_count": len(issues) if isinstance(issues, list) else None,
        "raw": sonar,
    }


async def assess_quality(state: RunState) -> dict[str, Any]:
    """Summarize the SonarQube quality gate gathered during ingestion."""
    if state.get("fatal_error"):
        return {}
    await raise_if_cancelled(state.get("run_id"))
    return {"quality_gate": _quality_summary(state)}


async def run_devops(state: RunState) -> dict[str, Any]:
    """Assess DevOps readiness; pause the run when a GitHub write needs approval."""

    async def runner(current: RunState) -> dict[str, Any]:
        result = await _run_sequence(
            current,
            "devops",
            [devops_prepare, assess_devops, propose_github_action, devops_finish],
        )
        if result.get("approval_required"):
            raise ApprovalRequiredError(
                "Approval required before executing a GitHub write",
                request_id=result.get("approval_id"),
            )
        return result

    return await _guarded(state, "devops", runner)


async def run_documentation(state: RunState) -> dict[str, Any]:
    """Produce README and docstring proposals."""
    return await _guarded(
        state,
        "documentation",
        lambda current: _run_sequence(
            current,
            "documentation",
            [documentation_prepare, document_code, documentation_finish],
        ),
    )


async def build_report(state: RunState) -> dict[str, Any]:
    """Assemble the complete final report."""
    await emit_step_event(_callback(state), "report.completed", "completed")
    return {"final_report": build_final_report(state, status="completed")}


async def error_report(state: RunState) -> dict[str, Any]:
    """Assemble a partial report after a fatal failure or cancellation."""
    await emit_step_event(_callback(state), "report.partial", "completed")
    return {"final_report": build_final_report(state, status="partial")}


def _test_failed(state: RunState) -> bool:
    raw = state.get("test_results") or {}
    if isinstance(raw, dict) and isinstance(raw.get("test_generation"), dict):
        raw = raw["test_generation"]
    if not isinstance(raw, dict):
        return False
    try:
        return int(raw.get("failed") or 0) > 0
    except (TypeError, ValueError):
        return False


def _route(next_node: str):
    def route(state: RunState) -> str:
        return "error_report" if state.get("fatal_error") else next_node

    return route


def route_after_tests(state: RunState) -> str:
    """Skip debug when all generated tests pass."""
    if state.get("fatal_error"):
        return "error_report"
    return "debug_agent" if _test_failed(state) else "quality_assessment"
