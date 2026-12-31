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


def _finding_line(item: dict[str, Any]) -> str:
    source = item.get("source") or ""
    rule = item.get("rule_id") or ""
    suffix = f" [{source}]" if source else ""
    if rule:
        suffix += f" ({rule})"
    return (
        f"- `{item.get('file')}:{item.get('line')}` **{item.get('severity')}**{suffix} — "
        f"{item.get('message')}"
    )


def _recommendations_for(findings: list[dict[str, Any]]) -> list[str]:
    """Deterministic, human-readable next steps derived from proven findings."""
    recs: list[str] = []
    seen: set[str] = set()

    def _add(text: str) -> None:
        if text not in seen:
            seen.add(text)
            recs.append(text)

    for item in findings:
        if not isinstance(item, dict):
            continue
        rule = str(item.get("rule_id") or "")
        msg = str(item.get("message") or "").lower()
        if "hardcoded-secret" in rule or "secret" in msg:
            _add("Move the hardcoded secret to an environment variable / secret manager and rotate the exposed value.")
        elif "shell-true" in rule or "shell=true" in msg:
            _add("Replace `shell=True` with an argument list (no shell) so user input cannot inject commands.")
        elif "dangerous-eval" in rule or "eval(" in msg:
            _add("Remove `eval()`/`exec()` on data; parse explicitly or use a safe literal parser.")
        elif "sql" in rule:
            _add("Use parameterized queries instead of building SQL with string formatting/concatenation.")
        elif "pickle" in rule:
            _add("Do not unpickle untrusted data; prefer JSON or a signed format.")
        elif "divide" in msg or "division by zero" in msg:
            _add("Guard divisions against zero (explicit check or exception handling).")
    return recs


def render_markdown(report: dict[str, Any]) -> str:
    """Render a final report as a clear, human-readable Markdown document.

    One section per agent, in pipeline order, each ending with concrete
    recommendations when proven findings exist. No raw JSON payloads.
    """
    if report.get("engine")=="adapter":
        import json
        def block(value):
            return "\n".join("    "+line for line in json.dumps(value,indent=2,ensure_ascii=False).splitlines())
        parts=["# DevMind verification", str(report.get("run_id")),str(report.get("summary",""))]
        for key,value in report.items():
            if key not in {"summary","run_id"}:
                parts.extend(["## "+key.replace("_"," ").title(), block(value)])
        return "\n\n".join(parts)
    lines = [
        "# Analysis report",
        "",
        f"- Run: `{report.get('run_id')}`",
        f"- Status: **{report.get('status')}**",
        f"- Source: **{report.get('source', 'unknown')}**",
        f"- Revision or content digest: {report.get('revision','unavailable')}",
        "",
        report.get("summary") or "",
        "",
        "> How to read this report: each section is one agent's verified result. "
        "Findings marked `[semgrep]` were proven by the detector; the SLM only explains them. "
        "`N/A` means the measurement was not available — not zero.",
        "",
    ]

    # --- Code Analysis (Semgrep proofs + SLM explanation) ---
    analysis = report.get("analysis") or {}
    findings = [f for f in (report.get("findings") or []) if isinstance(f, dict)]
    techs = analysis.get("technologies_detected") or []
    tech_lines = [
        f"- **{t.get('name')}** ({t.get('kind', 'language')}) — evidence: "
        f"{', '.join(t.get('evidence') or []) or '—'}"
        for t in techs
        if isinstance(t, dict)
    ]
    semgrep = report.get("semgrep") or {}
    semgrep_findings = semgrep.get("findings") if isinstance(semgrep, dict) else []
    semgrep_lines = [_finding_line(i) for i in (semgrep_findings or []) if isinstance(i, dict)]
    analysis_body = "\n\n".join(
        part
        for part in [
            analysis.get("summary") or "",
            ("**Detected technologies**\n" + "\n".join(tech_lines)) if tech_lines else "",
            ("**Proven Semgrep findings**\n" + "\n".join(semgrep_lines))
            if semgrep_lines
            else (
                "Semgrep ran successfully and found nothing on these files."
                if isinstance(semgrep, dict) and semgrep.get("available") is True
                else "Semgrep was unavailable for this run."
            ),
            ("**All findings (Semgrep + AI)**\n" + "\n".join(_finding_line(f) for f in findings))
            if findings
            else "No findings in this report.",
        ]
        if part
    )
    analysis_recs = _recommendations_for(findings)
    if analysis_recs:
        analysis_body += "\n\n**Recommendations**\n" + "\n".join(f"- {r}" for r in analysis_recs)
    lines.append(_section("1. Code Analysis — what was found", analysis_body))

    # --- Review ---
    review = report.get("review") or {}
    comments = [
        _finding_line(c) for c in (review.get("comments") or []) if isinstance(c, dict)
    ]
    notes = [f"- {n}" for n in (review.get("maintainability_notes") or []) if isinstance(n, str)]
    review_body = (
        f"**Verdict: {review.get('verdict', 'not run')}**\n\n"
        + ("\n".join(comments) if comments else "No review comments in this report.")
        + (("\n\n**Maintainability notes**\n" + "\n".join(notes)) if notes else "")
    )
    lines.append(_section("2. Code Review — verdict and comments", review_body))

    # --- Tests ---
    tests = report.get("tests") or {}
    passed = tests.get("passed", 0)
    failed = tests.get("failed", 0)
    total = (passed or 0) + (failed or 0)
    pass_rate = tests.get("pass_rate_percent")
    if pass_rate is None and total > 0:
        pass_rate = round(passed / total * 100, 1)
    coverage = tests.get("coverage_percent")
    failing = tests.get("failing_test_names") or []
    tests_body = (
        f"- Passed: **{passed}**\n"
        f"- Failed: **{failed}**\n"
        f"- Pass rate: **{f'{pass_rate}%' if pass_rate is not None else 'N/A'}** "
        f"({'passed / (passed + failed)' if pass_rate is not None else 'no tests counted'})\n"
        f"- Coverage: **{f'{coverage}%' if coverage is not None else 'N/A'}** "
        f"({'coverage.py measurement' if coverage is not None else 'not measured — pass rate is not coverage'})\n"
        f"- Generated files: {', '.join(tests.get('generated_test_files') or []) or 'none'}"
    )
    if failing:
        tests_body += "\n\n**Failing tests**\n" + "\n".join(f"- `{name}`" for name in failing)
    if tests.get("stdout"):
        tests_body += f"\n\n```text\n{str(tests['stdout']).strip()[:2000]}\n```"
    lines.append(_section("3. Tests — execution results (sandbox, no network)", tests_body))

    # --- Debug / fixes ---
    fixes = report.get("fixes") or {}
    fix_items = fixes.get("fixes") or []
    fix_lines = [
        f"- `{item.get('file')}` — {item.get('explanation')}"
        for item in fix_items
        if isinstance(item, dict)
    ]
    fix_body = (
        "\n".join(fix_lines)
        if fix_lines
        else "No fix suggestions. Debug only runs when generated tests fail; suggestions are never applied automatically."
    )
    for item in fix_items:
        if isinstance(item, dict) and item.get("patch"):
            fix_body += f"\n\n<details><summary>Patch for `{item.get('file')}`</summary>\n\n```diff\n{str(item['patch']).strip()}\n```\n\n</details>"
    lines.append(_section("4. Debug — suggested fixes (review before applying)", fix_body))

    # --- Quality gate (human sentences, no raw JSON) ---
    quality = report.get("quality_gate") or {}
    gate = quality.get("quality_gate") if isinstance(quality, dict) else {}
    gate_status = (gate or {}).get("status") if isinstance(gate, dict) else None
    conditions = (gate or {}).get("conditions") if isinstance(gate, dict) else []
    if gate_status:
        quality_body = f"SonarQube quality gate: **{gate_status}**."
        for cond in conditions or []:
            if isinstance(cond, dict):
                quality_body += (
                    f"\n- `{cond.get('metricKey')}`: **{cond.get('status')}** "
                    f"(threshold {cond.get('errorThreshold')}, actual {cond.get('actualValue')})"
                )
        quality_body += "\n\nSonarQube is complementary (quality gate + measures); Semgrep above remains the primary detector."
    else:
        reason = quality.get("reason") if isinstance(quality, dict) else None
        quality_body = f"SonarQube quality gate unavailable for this run ({reason or 'no data'}). Semgrep results above remain valid."
    lines.append(_section("5. Quality Gate — SonarQube (complementary)", quality_body))

    # --- DevOps (local static checks first, then assessment) ---
    devops = report.get("devops") or {}
    devops_report = report.get("devops_report") or {}
    static_findings = devops.get("static_findings") or []
    inventory = devops.get("inventory") or {}
    devops_parts: list[str] = []
    if inventory:
        inv_lines = [
            f"- Dockerfiles: {', '.join(inventory.get('dockerfiles') or []) or 'none found'}",
            f"- Compose files: {', '.join(inventory.get('compose_files') or []) or 'none found'}",
            f"- CI workflows: {', '.join(inventory.get('workflows') or []) or 'none found'}",
            f"- Terraform: {', '.join(inventory.get('terraform_files') or []) or 'none found'}",
            f"- Kubernetes manifests: {', '.join(inventory.get('k8s_manifests') or []) or 'none found'}",
        ]
        devops_parts.append("**Local inventory (inspected files, nothing executed remotely)**\n" + "\n".join(inv_lines))
    if static_findings:
        sf_lines = [
            f"- `{i.get('file')}:{i.get('line')}` **{i.get('severity')}** ({i.get('rule_id')}) — {i.get('message')}"
            for i in static_findings
            if isinstance(i, dict)
        ]
        devops_parts.append("**Static DevOps findings**\n" + "\n".join(sf_lines))
    readiness = [
        f"- {item.get('item')}: **{item.get('status')}** — {item.get('notes')}"
        for item in devops.get("deployment_readiness") or []
        if isinstance(item, dict)
    ]
    if readiness:
        devops_parts.append("**Readiness**\n" + "\n".join(readiness))
    suggestions = devops.get("ci_workflow_suggestions") or []
    if suggestions:
        devops_parts.append("**CI suggestions**\n" + "\n".join(f"- {s}" for s in suggestions if isinstance(s, str)))
    local_comment = (
        devops_report.get("proposed_local_comment")
        or devops.get("proposed_pr_comment")
        or ""
    )
    if local_comment:
        devops_parts.append(
            "**Local recommendation (not posted to GitHub — copy it yourself if useful)**\n\n"
            f"> {str(local_comment).replace(chr(10), chr(10) + '> ')}"
        )
    lines.append(
        _section(
            "6. DevOps — local checks and recommendations",
            "\n\n".join(devops_parts) if devops_parts else "No DevOps data in this report. Nothing was executed remotely.",
        )
    )

    # --- Documentation ---
    documentation = report.get("documentation") or {}
    doc_parts: list[str] = []
    for section in documentation.get("readme_sections") or []:
        if isinstance(section, dict):
            doc_parts.append(f"### {section.get('title')}\n\n{section.get('content') or ''}")
    doc_suggestions = documentation.get("docstring_suggestions") or []
    if doc_suggestions:
        doc_parts.append(
            "**Docstring suggestions**\n"
            + "\n".join(
                f"- `{s.get('file')}` ({s.get('symbol') or 'module'}) — {s.get('suggestion')}"
                for s in doc_suggestions
                if isinstance(s, dict)
            )
        )
    api_notes = [n for n in (documentation.get("api_notes") or []) if isinstance(n, str)]
    if api_notes:
        doc_parts.append("**API notes**\n" + "\n".join(f"- {n}" for n in api_notes))
    lines.append(
        _section(
            "7. Documentation — generated sections",
            "\n\n".join(doc_parts) if doc_parts else "No documentation generated in this run (the Documentation agent may have timed out — see Errors).",
        )
    )

    # --- Usage + errors (appendix) ---
    usage = report.get("step_usage") or []
    def measured(item,key):
        return item[key] if item.get(key) is not None else "unavailable"
    usage_lines = [
        f"- {item.get('agent')} / {item.get('step')}: "
        f"{item.get('model') or 'n/a'}, "
        f"{measured(item,'prompt_tokens')}+{measured(item,'completion_tokens')} tokens, "
        f"{measured(item,'latency_ms')} ms"
        for item in usage
        if isinstance(item, dict)
    ]
    lines.append(_section("Appendix — Step usage", "\n".join(usage_lines) or "No usage recorded."))

    errors = report.get("errors") or []
    error_lines = [f"- {item.get('step')}: {item.get('message')}" for item in errors if isinstance(item, dict)]
    lines.append(_section("Appendix — Errors and limitations", "\n".join(error_lines) or "None."))
    return "\n".join(lines)
