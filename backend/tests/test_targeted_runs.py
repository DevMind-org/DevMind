"""Tests for targeted single-agent runs (target_agent)."""

from uuid import UUID

from httpx import AsyncClient
from sqlalchemy import select

from backend.app.main import app
from backend.app.models import AnalysisRun
from backend.tests.agent_mocks import patch_pipeline


async def _setup(client: AsyncClient, email: str) -> tuple[dict[str, str], str]:
    """Register/login and create a project, returning (headers, project_id)."""
    await client.post("/auth/register", json={"email": email, "password": "secure-test-password"})
    login = await client.post(
        "/auth/login", json={"email": email, "password": "secure-test-password"}
    )
    headers = {"Authorization": f"Bearer {login.json()['access_token']}"}
    project = await client.post(
        "/projects", json={"name": "Targeted project", "repo_url": None}, headers=headers
    )
    return headers, project.json()["id"]


async def _seed_completed_run(project_id: str, *, tests_failed: int = 0) -> str:
    """Insert a completed run whose report carries reusable context."""
    async with app.state.session_factory() as session:
        run = AnalysisRun(
            project_id=UUID(project_id),
            status="completed",
            options={},
            report={
                "status": "completed",
                "source": "fixture",
                "summary": "previous",
                "analysis": {
                    "summary": "Previous analysis summary",
                    "findings": [],
                    "complexity_notes": [],
                },
                "findings": [],
                "review": {"comments": [], "verdict": "approve", "maintainability_notes": []},
                "tests": {
                    "generated_test_files": [],
                    "passed": 1 if tests_failed == 0 else 0,
                    "failed": tests_failed,
                    "failing_test_names": ["test_x.py::test_y"] if tests_failed else [],
                    "stdout": "1 passed" if not tests_failed else "1 failed",
                    "stderr": "",
                    "coverage_percent": None,
                },
                "fixes": {"fixes": []},
                "quality_gate": {"available": False},
                "devops": {},
                "documentation": {},
            },
        )
        session.add(run)
        await session.commit()
        await session.refresh(run)
        return str(run.id)


async def _trace_agents(run_id: str) -> set[str]:
    async with app.state.session_factory() as session:
        steps = list(
            (
                await session.scalars(
                    select(
                        __import__("backend.app.models", fromlist=["AgentStep"]).AgentStep
                    ).where(
                        __import__("backend.app.models", fromlist=["AgentStep"]).AgentStep.run_id
                        == UUID(run_id)
                    )
                )
            ).all()
        )
    return {step.agent.split(".")[0] for step in steps}


async def test_targeted_review_reuses_context_and_skips_other_agents(
    client: AsyncClient, monkeypatch
) -> None:
    """target_agent=review rehydrates analysis and runs only review (+ingest)."""
    patch_pipeline(monkeypatch)
    headers, project_id = await _setup(client, "target-review@example.com")
    context_id = await _seed_completed_run(project_id)

    created = await client.post(
        "/runs",
        json={"project_id": project_id, "target_agent": "review"},
        headers=headers,
    )
    assert created.status_code == 202
    run_id = created.json()["id"]

    read = await client.get(f"/runs/{run_id}", headers=headers)
    assert read.json()["status"] == "completed"
    report = read.json()["report"]
    assert report["review"]["verdict"] == "approve"
    # Reused context survives into the new report.
    assert report["analysis"]["summary"] == "Previous analysis summary"

    agents = await _trace_agents(run_id)
    assert "review" in agents
    assert "test_generation" not in agents
    assert "devops" not in agents
    assert "documentation" not in agents

    async with app.state.session_factory() as session:
        run_row = await session.get(AnalysisRun, UUID(run_id))
    assert run_row is not None
    assert run_row.options.get("target_agent") == "review"
    assert run_row.options.get("context_run_id") == context_id


async def test_targeted_debug_without_failures_is_honest_noop(
    client: AsyncClient, monkeypatch
) -> None:
    """target_agent=debug with tests passing yields no fixes and no failures."""
    patch_pipeline(monkeypatch)
    headers, project_id = await _setup(client, "target-debug-ok@example.com")
    await _seed_completed_run(project_id, tests_failed=0)

    created = await client.post(
        "/runs",
        json={"project_id": project_id, "target_agent": "debug"},
        headers=headers,
    )
    assert created.status_code == 202
    run_id = created.json()["id"]

    read = await client.get(f"/runs/{run_id}", headers=headers)
    assert read.json()["status"] == "completed"
    report = read.json()["report"]
    # Reused passing tests are carried over; debug proposes nothing.
    assert report["tests"]["passed"] == 1
    assert (report.get("fixes") or {}).get("fixes", []) == []


async def test_targeted_invalid_agent_is_422(client: AsyncClient, monkeypatch) -> None:
    """An unknown target_agent is rejected by schema validation."""
    patch_pipeline(monkeypatch)
    headers, project_id = await _setup(client, "target-invalid@example.com")

    created = await client.post(
        "/runs",
        json={"project_id": project_id, "target_agent": "not_an_agent"},
        headers=headers,
    )
    assert created.status_code == 422


async def test_targeted_quality_without_context(client: AsyncClient, monkeypatch) -> None:
    """target_agent=quality runs ingest+quality even with no prior report."""
    patch_pipeline(monkeypatch)
    headers, project_id = await _setup(client, "target-quality@example.com")

    created = await client.post(
        "/runs",
        json={"project_id": project_id, "target_agent": "quality"},
        headers=headers,
    )
    assert created.status_code == 202
    run_id = created.json()["id"]

    read = await client.get(f"/runs/{run_id}", headers=headers)
    assert read.json()["status"] == "completed"
    assert read.json()["report"]["quality_gate"]["available"] is False

    agents = await _trace_agents(run_id)
    # assess_quality only writes state (no step event), so the trace shows
    # ingest + report; crucially no downstream agent ran.
    assert "quality_assessment" not in agents
    assert "devops" not in agents
    assert "review" not in agents
    assert "test_generation" not in agents


async def test_selected_analysis_reaches_test_prompt(client: AsyncClient, monkeypatch):
    from backend.agents.runtime import call_llm
    from backend.agents.test_generation import nodes
    from backend.tests.agent_mocks import TESTS_JSON, model_response

    patch_pipeline(monkeypatch)
    prompts = []

    async def generate(prompt, **kwargs):
        prompts.append(prompt)
        return model_response(TESTS_JSON)

    monkeypatch.setattr(nodes, "call_llm", call_llm)
    monkeypatch.setattr("backend.agents.runtime.generate", generate)
    headers, project_id = await _setup(client, "manual-agent@example.com")
    selected_id = await _seed_completed_run(project_id)
    await _seed_completed_run(project_id)
    request = {
        "project_id": project_id,
        "target_agent": "test_generation",
        "context_run_id": selected_id,
        "prompt_option": "boundary",
    }
    result = await client.post("/runs", json=request, headers=headers)
    assert result.status_code == 202
    saved = (await client.get("/runs/" + result.json()["id"], headers=headers)).json()
    assert saved["report"]["invocation"]["context_run_id"] == selected_id
    assert any("Previous analysis summary" in p and "Prioritize edge cases" in p for p in prompts)
    trace = (await client.get("/runs/" + saved["id"] + "/trace", headers=headers)).json()
    assert "code_analysis.analyze" not in {step["agent"] for step in trace}
    prompts.clear()
    independent = await client.post(
        "/runs", json={**request, "context_run_id": None}, headers=headers
    )
    assert independent.status_code == 202
    assert prompts and all("Previous analysis summary" not in p for p in prompts)
    assert (
        await client.post("/runs", json={**request, "prompt_option": "freeform"}, headers=headers)
    ).status_code == 422
    other, _ = await _setup(client, "separate-project@example.com")
    assert (await client.post("/runs", json=request, headers=other)).status_code == 404


async def test_output_filter_respects_producer_project_and_owner(client: AsyncClient):
    owner, project = await _setup(client, "outputs@example.com")
    other, other_project = await _setup(client, "other-outputs@example.com")
    original = await _seed_completed_run(project)
    inherited = await _seed_completed_run(project)
    async with app.state.session_factory() as session:
        run = await session.get(AnalysisRun, UUID(inherited))
        run.report = {**run.report, "invocation": {"agent": "devops"}, "devops": {"ready": True}}
        await session.commit()

    query = f"/runs?project_id={project}&output_agent=test_generation&limit=1"
    assert (await client.get(query)).status_code == 401
    assert (await client.get(query, headers=other)).json() == []
    assert (await client.get(query + f"&run_id={inherited}", headers=owner)).json() == []
    assert (await client.get(f"/runs?project_id={other_project}&run_id={original}", headers=owner)).json() == []
    assert (await client.get(query, headers=owner)).json()[0]["id"] == original
    assert (await client.get(query.replace("test_generation", "devops"), headers=owner)).json()[0]["id"] == inherited
    assert (await client.get("/runs?output_agent=unknown", headers=owner)).status_code == 422


async def test_handoffs_pin_latest_and_explicit_outputs_without_replaying_agents(
    client: AsyncClient, monkeypatch,
):
    from backend.agents.devops import nodes
    from backend.agents.runtime import call_llm
    from backend.tests.agent_mocks import DEVOPS_JSON, model_response

    patch_pipeline(monkeypatch)
    prompts = []

    async def generate(prompt, **kwargs):
        prompts.append(prompt)
        return model_response(DEVOPS_JSON)

    monkeypatch.setattr(nodes, "call_llm", call_llm)
    monkeypatch.setattr("backend.agents.runtime.generate", generate)
    headers, project = await _setup(client, "handoff-devops@example.com")
    analysis = await _seed_completed_run(project)
    tests = await _seed_completed_run(project, tests_failed=1)
    async with app.state.session_factory() as session:
        parent = await session.get(AnalysisRun, UUID(tests))
        parent.options = {"target_agent": "test_generation"}
        parent.report = {**parent.report, "analysis": {"summary": "Unselected analysis"}}
        await session.commit()
    selected = {"code_analysis": analysis, "test_generation": tests}
    request = {
        "project_id": project,
        "target_agent": "devops",
        "prompt_option": "ci",
        "input_handoffs": {"code_analysis": "latest", "test_generation": tests, "review": None},
    }
    response = await client.post("/runs", json=request, headers=headers)
    assert response.status_code == 202
    created = response.json()
    assert created["target_agent"] == "devops"
    assert created["prompt_option"] == "ci"
    assert created["source_run_ids"] == selected
    assert "options" not in created
    path = "/runs/" + created["id"]
    saved = (await client.get(path, headers=headers)).json()
    assert saved["status"] == "completed"
    assert saved["source_run_ids"] == selected
    report = (await client.get(path + "/report", headers=headers)).json()
    assert report["invocation"]["source_run_ids"] == selected
    assert report["review"] == {} and report["fixes"] == {}
    assert report["analysis"]["summary"] == "Previous analysis summary"
    assert report["tests"]["failed"] == 1
    assert len(prompts) == 1
    assert "Focus on build and test" in prompts[0]
    assert "Previous analysis summary" in prompts[0] and "failed=1" in prompts[0]
    assert "Unselected analysis" not in prompts[0] and "verdict=approve" not in prompts[0]
    trace = (await client.get(path + "/trace", headers=headers)).json()
    assert trace and all(step["source_run_ids"] == selected for step in trace)
    assert {step["agent"].split(".")[0] for step in trace} == {"code_analysis", "devops", "report"}
    assert "code_analysis.analyze" not in {step["agent"] for step in trace}


async def test_handoffs_only_include_requested_analysis_or_no_context(
    client: AsyncClient, monkeypatch,
):
    from backend.agents.test_generation import nodes
    from backend.tests.agent_mocks import TESTS_JSON, model_response

    patch_pipeline(monkeypatch)
    prompts = []

    async def generate(prompt, **kwargs):
        prompts.append(prompt)
        return model_response(TESTS_JSON)

    monkeypatch.setattr(nodes, "call_llm", generate)
    headers, project = await _setup(client, "handoff-tests@example.com")
    parent = await _seed_completed_run(project)
    for choices in ({}, {"code_analysis": None}, {"code_analysis": parent}):
        request = {
            "project_id": project,
            "target_agent": "test_generation",
            "input_handoffs": choices,
        }
        created = (await client.post("/runs", json=request, headers=headers)).json()
        report = (await client.get("/runs/" + created["id"], headers=headers)).json()["report"]
        assert report["review"] == {}
        if choices.get("code_analysis"):
            assert "Previous analysis summary" in prompts[-1]
            assert created["source_run_ids"] == choices
        else:
            assert "Previous analysis summary" not in prompts[-1]
            assert report["analysis"] == {} and created["source_run_ids"] == {}


async def test_handoffs_reject_inaccessible_missing_invalid_or_incomplete_outputs(
    client: AsyncClient,
):
    headers, project = await _setup(client, "handoff-owner@example.com")
    other, other_project = await _setup(client, "handoff-other@example.com")
    sibling = (await client.post("/projects", json={"name": "Sibling"}, headers=headers)).json()
    foreign = await _seed_completed_run(other_project)
    different_project = await _seed_completed_run(sibling["id"])
    wrong = await _seed_completed_run(project)
    pending = await _seed_completed_run(project)
    async with app.state.session_factory() as session:
        (await session.get(AnalysisRun, UUID(wrong))).options = {"target_agent": "devops"}
        (await session.get(AnalysisRun, UUID(pending))).status = "running"
        await session.commit()
    request = {"project_id": project, "target_agent": "test_generation"}

    async def post(selection, auth=headers, **extra):
        payload = {**request, "input_handoffs": {"code_analysis": selection}, **extra}
        return (await client.post("/runs", json=payload, headers=auth)).status_code

    assert await post("latest", auth={}) == 401
    assert await post("latest", auth=other) == 404
    assert await post(foreign) == 404
    assert await post(different_project) == 404
    assert await post(wrong) == 409
    assert await post(pending) == 409
    assert await post("latest") == 409
    assert await post("invalid") == 422
    assert await post(wrong, context_run_id=wrong) == 422
    assert await post(wrong, target_agent=None) == 422
    assert await post(wrong, input_handoffs={"review": "latest"}) == 422
    assert await post(wrong, input_handoffs={"unknown": "latest"}) == 422
    # All invalid selections are rejected before creating a pending run.
    assert len((await client.get(f"/runs?project_id={project}", headers=headers)).json()) == 2
