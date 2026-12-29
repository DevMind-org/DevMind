"""Assemble and render the final report from the shared run state."""

from __future__ import annotations

from datetime import UTC, datetime
from typing import Any

from backend.agents.report.schemas import FinalReport, StepUsage
from backend.agents.state import RunState


def _dump(value: Any) -> dict[str, Any]:
    """Return a JSON-compatible mapping for a typed model or dict."""
    if value is None:
        return {}
    if hasattr(value, "model_dump"):
        return value.model_dump(mode="json")
    return dict(value) if isinstance(value, dict) else {}


def _step_usage(state: RunState) -> list[StepUsage]:
    """Validate accumulated per-step usage records."""
    usage: list[StepUsage] = []
    for item in state.get("step_usage") or []:
        if not isinstance(item, dict):
            continue
        try:
            usage.append(StepUsage.model_validate(item))
        except ValueError:
            continue
    return usage


def _test_summary(state: RunState) -> dict[str, Any]:
    raw = state.get("test_results") or {}
    if isinstance(raw, dict) and isinstance(raw.get("test_generation"), dict):
        return dict(raw["test_generation"])
    return dict(raw) if isinstance(raw, dict) else {}


def _quality_summary(state: RunState) -> dict[str, Any]:
    explicit = state.get("quality_gate")
    if isinstance(explicit, dict):
        return explicit
    sonar = state.get("sonarqube_data")
    if isinstance(sonar, dict) and sonar:
        return sonar
    return {"available": False, "reason": "No SonarQube data for this run"}


def _errors(state: RunState) -> list[dict[str, Any]]:
    errors = [dict(item) for item in state.get("errors") or [] if isinstance(item, dict)]
    fatal = state.get("fatal_error")
    if isinstance(fatal, dict) and fatal not in errors:
        errors.append(dict(fatal))
    return errors


def _summary(
    analysis: dict[str, Any],
    review: dict[str, Any],
    tests: dict[str, Any],
    fixes: dict[str, Any],
    quality: dict[str, Any],
) -> str:
    findings = analysis.get("findings") or []
    verdict = review.get("verdict") or "not run"
    passed = tests.get("passed", 0)
    failed = tests.get("failed", 0)
    fix_count = len(fixes.get("fixes") or [])
    gate = quality.get("quality_gate") or quality.get("status") or "unavailable"
    return (
        f"{len(findings)} code findings; review verdict: {verdict}; "
        f"tests passed: {passed}, failed: {failed}; fix suggestions: {fix_count}; "
        f"quality gate: {gate}."
    )


def build_final_report(state: RunState, *, status: str = "completed") -> dict[str, Any]:
    """Aggregate every agent output into one JSON-compatible report."""
    analysis = _dump(state.get("analysis"))
    review = _dump(state.get("review"))
    debug = _dump(state.get("debug_report"))
    fixes = debug.get("debug") or {}
    devops = _dump(state.get("devops"))
    documentation = _dump(state.get("documentation"))
    tests = _test_summary(state)
    quality = _quality_summary(state)
    errors = _errors(state)
    if status == "completed" and errors:
        status = "partial"

    report = FinalReport(
        run_id=str(state.get("run_id") or ""),
        project_id=str(state.get("project_id") or ""),
        status=status,  # type: ignore[arg-type]
        summary=_summary(analysis, review, tests, fixes, quality),
        analysis=analysis,
        findings=list(analysis.get("findings") or []),
        review=review,
        tests=tests,
        fixes=fixes,
        quality_gate=quality,
        devops=devops,
        documentation=documentation,
        audit_summary=dict(state.get("audit_summary") or {}),
        step_usage=_step_usage(state),
        errors=errors,
        generated_at=datetime.now(UTC),
    )
    payload = report.model_dump(mode="json")
    payload.update(
        {
            "file_metrics": state.get("file_metrics", {}),
            "source": state.get("source", "fixture"),
            "source_fallback_reason": state.get("source_fallback_reason"),
            "github": state.get("github_data"),
            # Semgrep is the primary detector; SonarQube stays complementary.
            "semgrep": state.get("semgrep_data"),
            "sonarqube": state.get("sonarqube_data"),
            "review_report": state.get("review_report"),
            "debug_report": state.get("debug_report"),
            "devops_report": state.get("devops_report"),
            "documentation_report": state.get("documentation_report"),
        }
    )
    return payload


def _section(title: str, body: str) -> str:
    return f"## {title}\n\n{body.strip() or '_No data._'}\n"


def render_markdown(report: dict[str, Any]) -> str:
    """Render a final report as human-readable Markdown."""
    lines = [
        "# Analysis report",
        "",
        f"- Run: `{report.get('run_id')}`",
        f"- Status: **{report.get('status')}**",
        "",
        report.get("summary") or "",
        "",
    ]

    analysis = report.get("analysis") or {}
    findings = report.get("findings") or []
    finding_lines = [
        f"- `{item.get('file')}:{item.get('line')}` **{item.get('severity')}** — "
        f"{item.get('message')}"
        for item in findings
        if isinstance(item, dict)
    ]
    lines.append(
        _section(
            "Code analysis",
            (analysis.get("summary") or "") + "\n\n" + "\n".join(finding_lines),
        )
    )

    review = report.get("review") or {}
    comments = [
        f"- `{item.get('file')}:{item.get('line')}` **{item.get('severity')}** — "
        f"{item.get('message')}"
        for item in review.get("comments") or []
        if isinstance(item, dict)
    ]
    lines.append(
        _section(
            "Review",
            f"Verdict: **{review.get('verdict', 'not run')}**\n\n" + "\n".join(comments),
        )
    )

    tests = report.get("tests") or {}
    lines.append(
        _section(
            "Tests",
            f"- Passed: {tests.get('passed', 0)}\n"
            f"- Failed: {tests.get('failed', 0)}\n"
            f"- Files: {', '.join(tests.get('generated_test_files') or []) or 'none'}",
        )
    )

    fixes = report.get("fixes") or {}
    fix_lines = [
        f"- `{item.get('file')}` — {item.get('explanation')}"
        for item in fixes.get("fixes") or []
        if isinstance(item, dict)
    ]
    lines.append(_section("Fix suggestions", "\n".join(fix_lines)))

    quality = report.get("quality_gate") or {}
    lines.append(_section("Quality gate", f"```json\n{quality}\n```"))

    semgrep = report.get("semgrep") or {}
    semgrep_findings = semgrep.get("findings") if isinstance(semgrep, dict) else []
    semgrep_lines = [
        f"- `{item.get('file')}:{item.get('line')}` **{item.get('severity')}** "
        f"({item.get('rule_id')}) — {item.get('message')}"
        for item in (semgrep_findings or [])
        if isinstance(item, dict)
    ]
    lines.append(
        _section(
            "Semgrep (primary detector)",
            "\n".join(semgrep_lines)
            or f"available={semgrep.get('available') if isinstance(semgrep, dict) else 'unknown'}",
        )
    )

    devops = report.get("devops") or {}
    readiness = [
        f"- {item.get('item')}: **{item.get('status')}** — {item.get('notes')}"
        for item in devops.get("deployment_readiness") or []
        if isinstance(item, dict)
    ]
    lines.append(
        _section(
            "DevOps",
            "\n".join(devops.get("ci_workflow_suggestions") or [])
            + "\n\n"
            + "\n".join(readiness),
        )
    )

    documentation = report.get("documentation") or {}
    sections = [
        f"### {item.get('title')}\n\n{item.get('content')}"
        for item in documentation.get("readme_sections") or []
        if isinstance(item, dict)
    ]
    lines.append(_section("Documentation", "\n\n".join(sections)))

    usage = report.get("step_usage") or []
    usage_lines = [
        f"- {item.get('agent')} / {item.get('step')}: "
        f"{item.get('model') or 'n/a'}, "
        f"{item.get('prompt_tokens') or 0}+{item.get('completion_tokens') or 0} tokens, "
        f"{item.get('latency_ms') or 0} ms"
        for item in usage
        if isinstance(item, dict)
    ]
    lines.append(_section("Step usage", "\n".join(usage_lines)))

    errors = report.get("errors") or []
    error_lines = [f"- {item.get('step')}: {item.get('message')}" for item in errors]
    lines.append(_section("Errors", "\n".join(error_lines)))
    return "\n".join(lines)
