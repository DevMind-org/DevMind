"""Tests for the Phase 8 orchestrator, final report, cancel, and resume."""

from typing import Any
from uuid import UUID, uuid4

from httpx import AsyncClient
from sqlalchemy import select

from backend.app.main import app
from backend.app.models import AnalysisRun, Approval, Project
from backend.tests.agent_mocks import model_response, patch_pipeline


async def _auth_and_project(client: AsyncClient, email: str) -> tuple[dict[str, str], str]:
    """Register a user and create a project, returning auth headers and project id."""
    await client.post(
        "/auth/register",
        json={"email": email, "password": "secure-test-password"},
    )
    login = await client.post(
        "/auth/login",
        json={"email": email, "password": "secure-test-password"},
    )
    headers = {"Authorization": f"Bearer {login.json()['access_token']}"}
    project = await client.post(
        "/projects",
        json={"name": "Orchestrator project", "repo_url": None},
        headers=headers,
    )
    return headers, project.json()["id"]


async def _start_run(
    client: AsyncClient, headers: dict[str, str], project_id: str
) -> dict[str, Any]:
    """Start a pipeline run and return its created response."""
    created = await client.post(
        "/runs", json={"project_id": project_id}, headers=headers
    )
    assert created.status_code == 202
    return created.json()


async def test_report_endpoints_return_json_and_markdown(
    client: AsyncClient, monkeypatch
) -> None:
    """A completed run is exposed through /report and /report.md."""
    patch_pipeline(monkeypatch)
    headers, project_id = await _auth_and_project(client, "report-owner@example.com")
    run = await _start_run(client, headers, project_id)

    report = await client.get(f"/runs/{run['id']}/report", headers=headers)
    assert report.status_code == 200
    body = report.json()
    assert body["run_id"] == run["id"]
    assert body["status"] == "completed"
    assert body["analysis"]["summary"] == "Analysis complete"
    assert body["review"]["verdict"] == "approve"
    assert body["tests"]["passed"] == 1
    assert body["quality_gate"]["available"] is False
    assert body["devops"]["ci_workflow_suggestions"] == ["Add pytest workflow"]
    assert body["documentation"]["readme_sections"][0]["title"] == "Usage"
    assert {item["agent"] for item in body["step_usage"]} >= {
        "code_analysis",
        "review",
        "test_generation",
        "devops",
        "documentation",
    }

    markdown = await client.get(f"/runs/{run['id']}/report.md", headers=headers)
    assert markdown.status_code == 200
    assert markdown.headers["content-type"].startswith("text/markdown")
    assert "# Analysis report" in markdown.text
    assert "Analysis complete" in markdown.text


async def test_report_hidden_from_other_users(client: AsyncClient, monkeypatch) -> None:
    """Another user cannot read a run report."""
    patch_pipeline(monkeypatch)
    headers, project_id = await _auth_and_project(client, "report-first@example.com")
    run = await _start_run(client, headers, project_id)

    other_headers, _ = await _auth_and_project(client, "report-second@example.com")
    hidden = await client.get(f"/runs/{run['id']}/report", headers=other_headers)
    assert hidden.status_code == 404


async def test_cancel_pending_run_and_reject_completed_cancel(
    client: AsyncClient, monkeypatch
) -> None:
    """A pending run can be cancelled; a completed run cannot."""
    patch_pipeline(monkeypatch)
    headers, project_id = await _auth_and_project(client, "cancel-owner@example.com")
    completed = await _start_run(client, headers, project_id)

    refused = await client.post(
        f"/runs/{completed['id']}/cancel", headers=headers
    )
    assert refused.status_code == 409

    async with app.state.session_factory() as session:
        pending = AnalysisRun(
            id=uuid4(),
            project_id=UUID(project_id),
            status="pending",
            options={},
        )
        session.add(pending)
        await session.commit()
        pending_id = str(pending.id)

    cancelled = await client.post(f"/runs/{pending_id}/cancel", headers=headers)
    assert cancelled.status_code == 200
    assert cancelled.json()["status"] == "cancelled"
    assert app.state.redis.values[f"run:{pending_id}:status"] == "cancelled"

    # A report does not exist yet for the cancelled pending run.
    report = await client.get(f"/runs/{pending_id}/report", headers=headers)
    assert report.status_code == 409


async def test_failing_node_still_produces_partial_report(
    client: AsyncClient, monkeypatch
) -> None:
    """SLM failure degrades to the deterministic fallback, not a lost run.

    Test generation falls back to a smoke test when the LLM raises, so the
    sandbox still runs and the report is produced. Because the SLM error is
    recorded, the report status is honestly `partial` (not fully completed,
    not empty) — the fallback error must survive collect_results.
    """
    patch_pipeline(monkeypatch)
    from backend.agents.test_generation import nodes as test_generation

    async def exploding_llm(_prompt: str, **_kwargs: Any):
        raise RuntimeError("model unavailable")

    monkeypatch.setattr(test_generation, "call_llm", exploding_llm)

    headers, project_id = await _auth_and_project(client, "partial-owner@example.com")
    run = await _start_run(client, headers, project_id)

    read = await client.get(f"/runs/{run['id']}", headers=headers)
    assert read.status_code == 200
    assert read.json()["status"] == "completed"
    report = read.json()["report"]
    assert report["status"] == "partial"
    assert report["analysis"]["summary"] == "Analysis complete"
    assert report["tests"]["passed"] == 1
    assert any(
        error["step"] == "generate_tests" for error in report["errors"]
    )

    report_response = await client.get(f"/runs/{run['id']}/report", headers=headers)
    assert report_response.status_code == 200
    assert report_response.json()["status"] == "partial"


async def test_failing_tests_route_through_debug_agent(
    client: AsyncClient, monkeypatch
) -> None:
    """When generated tests fail, the debug agent runs before DevOps."""
    failed = {
        "exit_code": 1,
        "passed": False,
        "stdout": "FAILED test_calculator.py::test_ok - AssertionError\n1 failed in 0.01s",
        "stderr": "",
        "timed_out": False,
    }
    calls = patch_pipeline(monkeypatch, sandbox_results=[failed])
    headers, project_id = await _auth_and_project(client, "debug-route@example.com")
    run = await _start_run(client, headers, project_id)

    report_response = await client.get(f"/runs/{run['id']}/report", headers=headers)
    assert report_response.status_code == 200
    report = report_response.json()
    assert report["tests"]["failed"] == 1
    assert report["debug_report"] is not None
    assert report["debug_report"]["debug"]["attempts"] >= 1
    assert calls["count"] >= 1


async def test_passing_tests_skip_debug_agent(client: AsyncClient, monkeypatch) -> None:
    """When all tests pass, the debug agent is skipped."""
    patch_pipeline(monkeypatch)
    headers, project_id = await _auth_and_project(client, "skip-debug@example.com")
    run = await _start_run(client, headers, project_id)

    report_response = await client.get(f"/runs/{run['id']}/report", headers=headers)
    assert report_response.status_code == 200
    assert report_response.json()["debug_report"] is None


async def test_devops_proposal_stays_local_and_run_completes(
    client: AsyncClient, monkeypatch
) -> None:
    """DevOps comment text stays local: no approval pause, run completes."""
    patch_pipeline(monkeypatch)
    from backend.agents.devops import nodes as devops

    async def devops_llm(_prompt: str, **_kwargs: Any):
        return model_response(
            '{"ci_workflow_suggestions":[],"dockerfile_observations":[],'
            '"deployment_readiness":[],"proposed_pr_comment":"Please review CI."}'
        )

    monkeypatch.setattr(devops, "call_llm", devops_llm)

    headers, project_id = await _auth_and_project(client, "resume-owner@example.com")
    run = await _start_run(client, headers, project_id)

    read = await client.get(f"/runs/{run['id']}", headers=headers)
    assert read.json()["status"] == "completed"
    report = read.json()["report"]
    assert report["status"] in ("completed", "partial")
    assert report["devops"]["proposed_pr_comment"] == "Please review CI."
    # No remote approval was created for a local-only recommendation.
    approvals = await client.get("/approvals", headers=headers)
    assert approvals.json() == []


async def test_step_events_are_published_to_redis(
    client: AsyncClient, monkeypatch
) -> None:
    """Step and completion events are published on run:{id}:events."""
    import json

    patch_pipeline(monkeypatch)
    headers, project_id = await _auth_and_project(client, "events-owner@example.com")
    run = await _start_run(client, headers, project_id)

    events = [
        json.loads(message)
        for channel, message in app.state.redis.events
        if channel == f"run:{run['id']}:events"
    ]
    kinds = {event.get("event") for event in events}
    assert "step_started" in kinds
    assert "step_completed" in kinds
    assert "run_completed" in kinds
    assert any(event.get("step") == "code_analysis.ingest_repo" for event in events)


async def test_no_approval_rows_leak_between_runs(
    client: AsyncClient, monkeypatch
) -> None:
    """Approvals are scoped to their own run IDs in the database."""
    patch_pipeline(monkeypatch)
    headers, project_id = await _auth_and_project(client, "scope-owner@example.com")
    run = await _start_run(client, headers, project_id)

    async with app.state.session_factory() as session:
        rows = list(
            (
                await session.scalars(
                    select(Approval).where(Approval.run_id == UUID(run["id"]))
                )
            ).all()
        )
        project = await session.get(Project, UUID(project_id))
    assert rows == []
    assert project is not None
