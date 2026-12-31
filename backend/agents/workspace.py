"""Project-scoped adapter graph. The model never chooses tools or dispatches writes."""

import ast
import hashlib
import json
import re
from datetime import UTC, datetime
from pathlib import Path

from langgraph.graph import StateGraph, START, END

from backend.agents.adapter_tasks import AdapterTask, parameters, source_warnings
from slm_server.config import ADAPTERS
from backend.agents.code_analysis.nodes import _run_semgrep_detection
from backend.agents.report.schemas import FinalReport
from backend.agents.runtime import raise_if_cancelled
from backend.mcp.workspace import invoke
from backend.security.approval import (
    ApprovalRequiredError,
    consume_approved_request,
    create_approval_request,
)
from backend.security.audit import create_audit_logger
from backend.security.lab_client import infer
from backend.security.verification import contract_tests, proposed_fix, prepare_pytest

ORDER = (
    "code_analysis",
    "review",
    "test_generation",
    "debug",
    "quality",
    "documentation",
    "devops",
)


def digest(value):
    return hashlib.sha256(json.dumps(value, sort_keys=True).encode()).hexdigest()


def inspect_python(files):
    """Small, explicit AST rules. Complexity is a branch-count proxy per function."""
    scores = []
    issues = []
    for path, text in files.items():
        if not path.endswith(".py"):
            continue

        def flag(line, rule, message):
            issues.append(
                dict(
                    source="python-ast",
                    rule_id=rule,
                    file=path,
                    line=line,
                    severity="low",
                    message=message,
                    category="maintainability",
                )
            )

        try:
            tree = ast.parse(text)
        except (ValueError, SyntaxError, RecursionError) as exc:
            flag(getattr(exc, "lineno", 1) or 1, "PY001", "Unable to parse Python")
            continue
        for i, line in enumerate(text.splitlines(), 1):
            if len(line) > 100:
                flag(i, "STYLE100", "Line exceeds 100 characters")
            if "TODO" in line or "FIXME" in line:
                flag(i, "DEBT01", "Unresolved maintenance note")
        for node in ast.walk(tree):
            if isinstance(node, (ast.FunctionDef, ast.AsyncFunctionDef)):
                score = 1 + sum(
                    isinstance(
                        n,
                        (
                            ast.If,
                            ast.For,
                            ast.While,
                            ast.IfExp,
                            ast.ExceptHandler,
                            ast.BoolOp,
                            ast.comprehension,
                        ),
                    )
                    for n in ast.walk(node)
                )
                scores.append(
                    dict(file=path, line=node.lineno, function=node.name, complexity=score)
                )
                if score > 8:
                    flag(node.lineno, "BRANCH8", "Split complex function")
                if not ast.get_docstring(node) and not node.name.startswith(("_", "test")):
                    flag(node.lineno, "DOC01", "Missing public function docstring")
    return scores, issues[:100]


def failure_context(tests):
    """Pass the first failing function and assertion, excluding unrelated test output."""
    text = tests.get("log", "")
    match = re.search(r"(?m)^([\w./-]+\.py):\d+: in (test_\w+)", text)
    if match:
        path, name = match.groups()
        code = tests.get("generated", {}).get(path, "")
        try:
            for node in ast.parse(code).body:
                if isinstance(node, ast.FunctionDef) and node.name == name:
                    return (ast.get_source_segment(code, node) or "")[:900], "\n".join(
                        text[match.start() :].splitlines()[:4]
                    )[:650]
        except (SyntaxError, ValueError, RecursionError):
            pass
    return "", text[:650]


def proposal(report):
    return {
        "revision": report["revision"],
        "snapshot": report["snapshot"],
        "gate": report["quality_gate"].get("status", "unavailable"),
        "operation": "Compile the original snapshot in a disposable offline container only",
        "report_hash": digest(
            {k: report.get(k) for k in ("tests", "fixes", "devops", "quality_gate")}
        ),
    }


async def run_workspace(
    run_id, project_id, url, options, event, history, paused=None, *, local_files=None
):
    fixture = not url and local_files is None
    task = (
        AdapterTask.model_validate(options["adapter_task"]) if options.get("adapter_task") else None
    )
    target = options.get("target_agent")
    report = paused or FinalReport(
        run_id=run_id, project_id=project_id, generated_at=datetime.now(UTC)
    ).model_dump(mode="json")
    report.update(engine="adapter", source_run_ids=options.get("source_run_ids", {}))

    async def read_snapshot():
        language = "python"
        if task and url:
            if task.key.startswith("t"):
                language = "python" if task.framework == "pytest" else "java"
            elif task.file.endswith(".java"):
                language = "java"
            elif task.file.endswith(".js"):
                language = "javascript"
        snap = await invoke(
            "ingest", "snapshot", run_id, url=url, local_files=local_files, language=language
        )
        files = snap["files"]
        sha = digest(files)
        return files, snap.get("revision", sha), sha

    if paused:
        await raise_if_cancelled(run_id)
        approval = await consume_approved_request(
            action="release.preview", run_id=run_id, agent="deployment", payload=proposal(report)
        )
        files, revision, sha = await read_snapshot()
        if not approval or sha != report["snapshot"] or revision != report["revision"]:
            raise PermissionError("Snapshot changed or authorization unavailable")
        await event("deployment", "running")
        result = await invoke(
            "deployment", "preview", run_id, revision=revision, files=files, approved=approval
        )
        report["deployment"] = {
            "mode": "dry run",
            "status": "pass" if result["passed"] else "fail",
            "elapsed_ms": result["elapsed_ms"],
            "published": False,
        }
        await event("deployment", "completed" if result["passed"] else "failed")
        report["approval_required"] = False
        if not result["passed"]:
            report["status"] = "partial"
        return report

    async def ingest(state):
        files, revision, sha = await read_snapshot()
        report.update(
            source="local folder" if local_files is not None else url or "postage fixture",
            revision=revision,
            snapshot=sha,
            paths=list(files),
            dataset_version="workspace-v1",
        )
        prior = await invoke("ingest", "history", run_id, history=history, revision=revision)
        for item in prior.values():
            if item["revision"] != revision or item["snapshot"] != sha:
                raise ValueError("Stale source run. Repeat the producer on this revision.")
        context = {}
        if (
            not task
            and local_files is None
            and (not target or target in {"review", "code_analysis", "documentation"})
        ):
            for name in ("documentation", "issues"):
                try:
                    context[name] = await invoke("ingest", name, run_id, url=url, revision=revision)
                except Exception:
                    context[name] = []
                    report["errors"].append(
                        {"step": name, "message": "Context unavailable or blocked"}
                    )
        report["inputs"] = {key: digest(value) for key, value in context.items()}
        report["inputs"].update({key: digest(data["value"]) for key, data in prior.items()})
        if target == "quality" and "code_analysis" in prior:
            report["inputs"]["semgrep"] = digest(prior["code_analysis"].get("scan"))
        python_files = [path for path in files if path.endswith(".py")]
        focal = next(
            (
                path
                for path in python_files
                if not Path(path).name.startswith("test") and Path(path).name != "__init__.py"
            ),
            python_files[0] if python_files else next(iter(files)),
        )
        return {"files": files, "prior": prior, "context": context, "focal": focal}

    def prior_results(state):
        items = {key: entry["value"] for key, entry in state["prior"].items()}
        items.update(
            {
                key: report[key]
                for key in ("analysis", "review", "tests", "fixes", "quality_gate")
                if report[key]
            }
        )
        return json.dumps({key: json.dumps(value)[:450] for key, value in items.items()})[:2400]

    def selected(state, agent):
        return state["prior"].get(agent, {}).get("value", {})

    def selected_context(state):
        """Bound excerpts, keeping untrusted review text separate from the code."""
        data = {}
        if "review" in state["prior"]:
            data["review"] = str(selected(state, "review").get("summary", ""))[:280]
        if "quality" in state["prior"]:
            data["quality"] = selected(state, "quality").get("status", "unavailable")
        if "code_analysis" in state["prior"]:
            data["analysis"] = str(selected(state, "code_analysis").get("summary", ""))[:200]
        return data

    async def run_task(state):
        route = "t2_ft" if task.key == "t2" else task.key
        detail = report["adapter_task"] = {
            "key": task.key,
            "route": route,
            "status": "failed",
            "output": None,
            "parameters": task.model_dump(exclude={"key"}, exclude_defaults=True)
            | (
                {"framework": task.framework}
                if task.key.startswith("t")
                else {"operation": task.devops_task}
                if task.key == "devops_v1"
                else {}
            ),
        }
        try:
            path, data = parameters(state["files"], task)
        except ValueError as exc:
            report["errors"].append({"step": task.key, "message": str(exc)})
            return state
        if task.key not in {"stage1", "devops_v1"}:
            detail["file"] = path
        output = await infer(report, target, route, **data)
        if output is not None:
            telemetry = report["step_usage"][-1].get("telemetry", {})
            if telemetry.get("adapter_sha256") != ADAPTERS[task.key]["sha256"]:
                report["errors"].append(
                    {"step": task.key, "message": "Adapter identity could not be verified"}
                )
            else:
                detail.update(
                    output=output,
                    status="completed",
                    warnings=source_warnings(task.key, output, state["files"]),
                )
        return state

    async def analyze(state):
        files = state["files"]
        scores, issues = inspect_python(files)
        findings, scan = await _run_semgrep_detection(
            {"run_id": run_id, "files": [{"path": p, "content": s} for p, s in files.items()]}
        )
        report["findings"] = findings + issues
        report["semgrep"] = scan
        if not scan or not scan.get("available"):
            report["errors"].append({"step": "semgrep", "message": "Semgrep unavailable"})
        report["analysis"] = {
            "summary": f"{len(files)} files · {len(scores)} Python functions"
            if local_files is not None
            else f"{len(files)} Python files · {len(scores)} functions",
            "findings": report["findings"],
            "functions": scores,
            "debt_count": len(issues),
            "complexity_notes": [
                f"Maximum branch score {max((s['complexity'] for s in scores), default=0)}"
            ],
        }
        report["analysis"]["architecture"] = await infer(
            report,
            "code_analysis",
            "stage1",
            context_pack="Describe the repository as one JSON object. Required fields are "
            "languages, frameworks, services and entry_points (arrays of strings), "
            "architecture_style, business_domain and confidence (strings).\n"
            + ("Project files\n" if local_files is not None else "Python repository\n")
            + "\n".join(
                f"{name}  " + ", ".join(s["function"] for s in scores if s["file"] == name)
                for name in files
            )[:1600]
            + "\n"
            + "\n".join(state["context"].get("documentation", []))[:500],
        )
        return state

    async def review(state):
        result = await infer(
            report,
            "review",
            "base_review",
            context=json.dumps(state["files"])[:3800],
            prior_results=prior_results(state) + "\n" + json.dumps(state["context"])[:700],
        )
        report["review"] = {"summary": result or "Review unavailable", "available": bool(result)}
        return state

    async def tests(state):
        files = state["files"]
        focal = state["focal"]
        if not focal.endswith(".py"):
            report["tests"] = {"status": "unavailable", "reason": "Pytest requires Python source."}
            report["errors"].append(
                {"step": "test_generation", "message": "No Python source for pytest."}
            )
            return state

        async def run(data):
            return await invoke(
                "test_generation", "pytest_run", run_id, files=data, revision=report["revision"]
            )

        section = report["tests"] = {"before": await run(files)}
        route = options.get("test_route", "t2")
        code = await infer(
            report,
            "test_generation",
            route,
            source_file=focal,
            focal_code=files[focal][:3200],
            prior_results=json.dumps(
                {
                    "source_file": focal,
                    "functions": [
                        s["function"]
                        for s in (
                            report["analysis"]
                            or state["prior"].get("code_analysis", {}).get("value", {})
                        ).get("functions", [])
                        if s["file"] == focal
                    ],
                    "review_available": bool(report["review"] or selected(state, "review")),
                    **(
                        {"review": selected_context(state)["review"]}
                        if "review" in state["prior"]
                        else {}
                    ),
                }
            )[:500],
        )
        if not code and report["step_usage"][-1].get("http") == 502:
            code = await infer(
                report,
                "test_generation",
                route,
                source_file=focal,
                focal_code=files[focal][:3200],
                retry_feedback="Return a short valid pytest module. Only two tests.",
            )
        generated = {}
        if code:
            try:
                module = prepare_pytest(code)
                if code != module:
                    section["normalization"] = "Added missing import pytest. Assertions unchanged."
                    section["raw_model_sha256"] = hashlib.sha256(code.encode()).hexdigest()
                generated["test_dm_model.py"] = module
            except (ValueError, SyntaxError, RecursionError):
                report["errors"].append(
                    {
                        "step": "test_generation",
                        "message": "Rejected non-behavioral or unsafe module",
                    }
                )
        if fixture:
            generated["test_dm_contract.py"] = contract_tests()
        if files.keys() & generated.keys():
            raise ValueError("Generated test filename collision")
        section["generated"] = generated
        section["after"] = await run({**files, **generated}) if generated else None
        section.update(section["after"] or section["before"])
        section["model_submitted"] = "test_dm_model.py" in generated
        section["model_executed"] = any(section.get("model_cases", {}).values())
        if fixture and section["model_submitted"] and section.get("collection_errors"):
            section["contract_original"] = await run(
                {**files, "test_dm_contract.py": generated["test_dm_contract.py"]}
            )
        section["passed_count"] = section.get("passed")
        section["failed_count"] = section.get("failed")
        return state

    async def debug(state):
        tests = report["tests"] or state["prior"].get("test_generation", {}).get("value", {})
        if tests.get("status") != "fail":
            report["fixes"] = {"status": "no failing execution", "fixes": []}
            return state
        generated = tests.get("generated", {})
        fix = proposed_fix(state["files"]) if fixture else None
        snippet, failure = failure_context(tests)
        triage = await infer(
            report,
            "debug",
            "t3",
            focal_code=state["files"][state["focal"]][:2000],
            test=snippet,
            traceback=failure,
        )
        report["fixes"] = {
            "triage": triage,
            "fixes": [fix] if fix else [],
            "applied_to_host": False,
        }
        if fix:
            patched = {**state["files"], **generated}
            path = fix["file"]
            patched[path] = patched[path].replace(fix["before"], fix["after"], 1)
            report["fixes"]["rerun"] = await invoke(
                "debug", "pytest_run", run_id, files=patched, revision=report["revision"]
            )
            if "test_dm_model.py" in generated and fixture:
                report["fixes"]["contract_rerun"] = await invoke(
                    "debug",
                    "pytest_run",
                    run_id,
                    files={p: v for p, v in patched.items() if p != "test_dm_model.py"},
                    revision=report["revision"],
                )
        return state

    async def quality(state):
        tests = report["tests"] or selected(state, "test_generation")
        findings = report["findings"] or selected(state, "code_analysis").get("findings", [])
        scan = report.get("semgrep") or state["prior"].get("code_analysis", {}).get("scan") or {}
        critical = sum(str(f.get("severity", "")).lower() in ("high", "critical") for f in findings)
        status = (
            "fail"
            if critical or tests.get("status") == "fail"
            else "pass"
            if tests.get("status") == "pass" and scan.get("available")
            else "unavailable"
        )
        scores, issues = inspect_python(state["files"])
        report["quality_gate"] = {
            "status": status,
            "available": status != "unavailable",
            "high_or_critical": critical,
            "tested_status": tests.get("status", "unavailable"),
            "semgrep_available": bool(scan.get("available")),
            "max_complexity": max((x["complexity"] for x in scores), default=0),
            "debt_count": len(issues),
            "reason": "Original snapshot only. Isolated repairs do not change this gate.",
        }
        return state

    async def document(state):
        text = await infer(
            report,
            "documentation",
            "base_docs",
            context=json.dumps(state["files"])[:2500],
            prior_results=json.dumps(
                {
                    "analysis": (
                        report["analysis"]
                        or state["prior"].get("code_analysis", {}).get("value", {})
                    ).get("summary"),
                    "tests": (
                        report["tests"]
                        or state["prior"].get("test_generation", {}).get("value", {})
                    ).get("status"),
                    "gate": (report["quality_gate"] or selected(state, "quality")).get("status"),
                    **selected_context(state),
                }
            ),
        )
        report["documentation"] = {"readme": text, "summary": text or "Documentation unavailable"}
        return state

    async def devops(state):
        tests = report["tests"] or state["prior"].get("test_generation", {}).get("value", {})
        log = tests.get("log")
        data = (
            {
                "devops_task": "diagnose",
                "context": "Workflow: CI\nFailed job: pytest\nLog excerpt:\n" + log,
            }
            if log and tests.get("status") == "fail"
            else {
                "devops_task": "workflow",
                "context": "Python 3.11 project. Run pytest on pull_request, read-only permissions.",
            }
        )
        if not state["focal"].endswith(".py"):
            data["context"] = (
                "Provide CI checks for these files with read-only permissions: "
                + ", ".join(state["files"])[:1200]
            )
        if evidence := selected_context(state):
            data["prior_results"] = json.dumps(evidence)
        gate = (report["quality_gate"] or selected(state, "quality")).get("status", "unavailable")
        report["devops"] = {
            "ci": tests.get("status", "unavailable"),
            "quality_gate": gate,
            "guidance": "Keep release blocked until the original revision passes tests and quality checks. Review the diff, rerun CI, stage and verify health before promotion.",
            "proposal": await infer(report, "devops", "devops_v1", **data),
        }
        return state

    nodes = dict(
        ingest=ingest,
        code_analysis=analyze,
        review=review,
        test_generation=tests,
        debug=debug,
        quality=quality,
        documentation=document,
        devops=devops,
    )
    if task:
        nodes[target] = run_task
    graph = StateGraph(dict)
    previous = START

    def guarded(name):
        async def step(state):
            await raise_if_cancelled(run_id)
            await event(name, "running")
            try:
                state = await nodes[name](state)
            except Exception as exc:
                await event(name, "failed")
                report["errors"].append(
                    {
                        "step": name,
                        "message": str(exc)
                        if isinstance(exc, ValueError) and str(exc).startswith("Stale")
                        else type(exc).__name__,
                    }
                )
                if name == "ingest":
                    raise
            else:
                await event(name, "completed")
            return state

        return step

    for name in ["ingest", *([target] if target else ORDER)]:
        graph.add_node(name, guarded(name))
        graph.add_edge(previous, name)
        previous = name
    graph.add_edge(previous, END)
    try:
        await graph.compile().ainvoke({})
    except Exception:
        report.update(
            status="failed", summary="Workflow stopped. Check source access and revision."
        )
        return report
    await raise_if_cancelled(run_id)
    report.update(
        status="partial" if report["errors"] else "completed",
        summary=f"{len(report['paths'])} files · {len(report['findings'])} findings · {len(report['step_usage'])} inference attempts",
    )
    if task:
        report["status"] = "failed" if report["errors"] else "completed"
        report["summary"] = f"{task.key} · {report['status']} · {len(report['paths'])} files"
    if (
        not target
        and options.get("preview")
        and not any(p.endswith(".py") for p in report["paths"])
    ):
        report.update(
            approval_required=False,
            deployment={"status": "unavailable", "mode": "Python compile only", "published": False},
        )
        return report
    if not target and options.get("preview"):
        request = await create_approval_request(
            action="release.preview", agent="deployment", run_id=run_id, payload=proposal(report)
        )
        await create_audit_logger().log_event(
            run_id=run_id,
            agent="deployment",
            action="release.preview",
            status="pending_approval",
            decision="approval_required",
            args=request.metadata,
        )
        exc = ApprovalRequiredError("Approve this isolated compile check", request.request_id)
        exc.report = report
        raise exc
    return report
