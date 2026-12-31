"""Offline, isolated API tests for consent accounting and selected inputs."""

from datetime import UTC, datetime, timedelta
from uuid import UUID

import pytest

from backend.agents.workspace import digest
from backend.app.main import app
from backend.app.models import AnalysisRun, Project
from backend.security.verification import example
from backend.tests.test_runs import _create_project


async def prepare(client):
    token, p = await _create_project(client, "handoff-test@example.org")
    headers = {"Authorization": "Bearer " + token}
    async with app.state.session_factory() as session:
        project = await session.get(Project, UUID(p))
        project.repo_url = None
        await session.commit()
    return headers, p


@pytest.mark.parametrize(
    ("test_state", "severity", "available", "expected"),
    [
        ("pass", "low", True, "pass"),
        ("pass", "low", False, "unavailable"),
        ("fail", "low", True, "fail"),
        ("pass", "HIGH", True, "fail"),
    ],
)
async def test_selected_quality_uses_correct_engine_and_original_suite(
    client, test_state, severity, available, expected
):
    headers, p = await prepare(client)
    sha = digest(example())
    async with app.state.session_factory() as session:
        adapter = AnalysisRun(
            project_id=UUID(p),
            status="completed",
            report={
                "engine": "adapter",
                "analysis": {"findings": [{"severity": severity}]},
                "tests": {"status": test_state},
                "fixes": {"rerun": {"status": "pass"}},
                "semgrep": {"available": available},
                "snapshot": sha,
                "revision": sha,
            },
        )
        newer = AnalysisRun(
            project_id=UUID(p),
            status="completed",
            created_at=datetime.now(UTC) + timedelta(seconds=10),
            report={"tests": {"status": "pass"}, "analysis": {"findings": []}},
        )
        session.add_all([adapter, newer])
        await session.commit()
        original = str(adapter.id)
    body = {
        "project_id": p,
        "engine": "adapter",
        "target_agent": "quality",
        "input_handoffs": {"code_analysis": "latest", "test_generation": "latest"},
    }
    started = await client.post("/runs", json=body, headers=headers)
    assert started.status_code == 202
    result = (await client.get("/runs/" + started.json()["id"], headers=headers)).json()
    assert result["source_run_ids"] == {"code_analysis": original, "test_generation": original}
    assert result["report"]["quality_gate"]["status"] == expected
    assert result["report"]["quality_gate"]["semgrep_available"] == available
    assert result["report"]["inputs"]["test_generation"] == digest({"status": test_state})
    assert result["report"]["inputs"]["semgrep"] == digest({"available": available})
    assert result["report"]["tests"] == {}
    assert result["report"]["step_usage"] == []


async def test_rejected_preview_keeps_all_attempts(client, monkeypatch):
    from backend.agents import workspace

    headers, p = await prepare(client)

    async def fake_scan(state):
        return [], {"available": True}

    async def fake_call(report, agent, route, **data):
        report["step_usage"].append(
            dict(
                step=route,
                agent=agent,
                model="unit-test",
                prompt_version="test",
                prompt_tokens=5,
                completion_tokens=2,
                latency_ms=11,
                http=502 if "retry_feedback" not in data else 200,
            )
        )
        return None

    monkeypatch.setattr(workspace, "_run_semgrep_detection", fake_scan)
    monkeypatch.setattr(workspace, "infer", fake_call)
    monkeypatch.setattr(
        "backend.mcp.workspace.verify", lambda files: {"status": "pass", "passed": 1}
    )
    started = await client.post(
        "/runs", headers=headers, json={"project_id": p, "engine": "adapter", "preview": True}
    )
    path = "/runs/" + started.json()["id"]
    first = (await client.get(path, headers=headers)).json()
    assert first["status"] == "approval_required"

    async def trace():
        rows = (await client.get(path + "/trace", headers=headers)).json()
        return next(x for x in rows if x["agent"] == "test_generation")

    paused = await trace()
    assert (paused["prompt_tokens"], paused["completion_tokens"], paused["latency_ms"]) == (
        10,
        4,
        22,
    )
    reject = "/approvals/" + first["report"]["approval_id"] + "/reject"
    assert (await client.post(reject, headers=headers)).status_code == 200
    assert (await client.post(reject, headers=headers)).status_code == 409
    cancelled = (await client.get(path, headers=headers)).json()
    assert cancelled["status"] == "cancelled" and cancelled["finished_at"]
    assert await trace() == paused
    assert (
        cancelled["report"]["audit_summary"]["event_count"]
        == first["report"]["audit_summary"]["event_count"] + 1
    )
    assert cancelled["report"]["step_usage"] == first["report"]["step_usage"]


async def test_selected_review_reaches_doc_and_devops(client, monkeypatch):
    from backend.agents import workspace

    headers, p = await prepare(client)
    sha = digest(example())
    async with app.state.session_factory() as session:
        source = AnalysisRun(
            project_id=UUID(p),
            status="completed",
            report={
                "engine": "adapter",
                "snapshot": sha,
                "revision": sha,
                "review": {"summary": "Check integer totals"},
                "quality_gate": {"status": "fail"},
            },
        )
        session.add(source)
        await session.commit()
    seen = {}

    async def capture(report, agent, route, **data):
        seen[agent] = data["prior_results"]
        return "unit test"

    monkeypatch.setattr(workspace, "infer", capture)
    for target in ("documentation", "devops"):
        res = await client.post(
            "/runs",
            headers=headers,
            json={
                "project_id": p,
                "engine": "adapter",
                "target_agent": target,
                "input_handoffs": {"review": "latest", "quality": "latest"},
            },
        )
        assert res.status_code == 202
        assert "Check integer totals" in seen[target] and "fail" in seen[target]


async def test_collection_failure_keeps_model_and_contract_results_separate(client, monkeypatch):
    from backend.agents import workspace

    headers, p = await prepare(client)

    async def generate(report, agent, route, **data):
        return "from src.service import checkout\ndef test_fee(): assert checkout(0) == 5"

    def verify(files):
        if "test_dm_model.py" in files:
            return {
                "status": "fail",
                "collection_errors": 1,
                "model_cases": {"passed": 0, "failed": 0},
            }
        if "test_dm_contract.py" in files:
            return {"status": "fail", "passed": 7, "failed": 1}
        return {"status": "pass", "passed": 1}

    monkeypatch.setattr(workspace, "infer", generate)
    monkeypatch.setattr("backend.mcp.workspace.verify", verify)
    res = await client.post(
        "/runs",
        headers=headers,
        json={"project_id": p, "engine": "adapter", "target_agent": "test_generation"},
    )
    assert res.status_code == 202
    run = (await client.get("/runs/" + res.json()["id"], headers=headers)).json()
    tests = run["report"]["tests"]
    assert tests["model_submitted"] and not tests["model_executed"]
    assert tests["after"]["collection_errors"] == 1
    assert tests["contract_original"]["failed"] == 1
    assert tests["status"] == "fail"
