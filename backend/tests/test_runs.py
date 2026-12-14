"""Tests for authenticated analysis-run endpoints."""

from uuid import UUID

from httpx import AsyncClient
from sqlalchemy import select

from backend.agents.code_analysis import nodes
from backend.app.main import app
from backend.app.models import AgentStep
from models.serving.schemas import LLMResponse


async def fake_generate(_prompt: str, **_kwargs: object) -> LLMResponse:
    """Return a structured model response without making a network request."""
    return LLMResponse(
        text='{"summary":"Analysis complete","findings":[],"complexity_notes":[]}',
        model="qwen2.5-coder:7b",
        prompt_tokens=8,
        completion_tokens=6,
        latency_ms=10,
    )


async def _create_project(client: AsyncClient, email: str) -> tuple[str, str]:
    """Register a user and create a project, returning token and project id."""
    await client.post(
        "/auth/register",
        json={"email": email, "password": "secure-test-password"},
    )
    login = await client.post(
        "/auth/login",
        json={"email": email, "password": "secure-test-password"},
    )
    token = login.json()["access_token"]
    project = await client.post(
        "/projects",
        json={"name": "Sample project", "repo_url": "https://example.com/sample"},
        headers={"Authorization": f"Bearer {token}"},
    )
    return token, project.json()["id"]


async def test_create_and_read_run_returns_persisted_analysis(
    client: AsyncClient,
    monkeypatch,
) -> None:
    """An authenticated project run completes and exposes structured output."""
    monkeypatch.setattr(nodes, "call_llm", fake_generate)
    token, project_id = await _create_project(client, "run-owner@example.com")

    created = await client.post(
        "/runs",
        json={"project_id": project_id},
        headers={"Authorization": f"Bearer {token}"},
    )

    assert created.status_code == 202
    run_id = created.json()["id"]
    read = await client.get(
        f"/runs/{run_id}",
        headers={"Authorization": f"Bearer {token}"},
    )
    assert read.status_code == 200
    assert read.json()["status"] == "completed"
    assert read.json()["report"]["analysis"]["summary"] == "Analysis complete"
    assert read.json()["report"]["analysis"]["findings"] == []
    assert read.json()["report"]["file_metrics"]["file_count"] == 2
    assert read.json()["report"]["source"] == "fixture"
    assert read.json()["report"]["source_fallback_reason"]
    assert app.state.redis.values[f"run:{run_id}:status"] == "completed"
    assert app.state.redis.events
    async with app.state.session_factory() as session:
        steps = list(
            (await session.scalars(select(AgentStep).where(AgentStep.run_id == UUID(run_id)))).all()
        )
    assert {step.agent for step in steps} == {
        "code_analysis.ingest_repo",
        "code_analysis.analyze",
        "code_analysis.parse_result",
        "code_analysis.finish",
    }
    assert all(step.status == "completed" for step in steps)


async def test_run_routes_require_auth_and_hide_other_users_runs(
    client: AsyncClient,
    monkeypatch,
) -> None:
    """Runs require authentication and remain scoped to their project owner."""
    monkeypatch.setattr(nodes, "call_llm", fake_generate)
    _, project_id = await _create_project(client, "first-owner@example.com")
    unauthorized = await client.post("/runs", json={"project_id": project_id})
    assert unauthorized.status_code == 401

    owner_token, project_id = await _create_project(client, "second-owner@example.com")
    created = await client.post(
        "/runs",
        json={"project_id": project_id},
        headers={"Authorization": f"Bearer {owner_token}"},
    )
    assert created.status_code == 202

    other_token, _ = await _create_project(client, "other-owner@example.com")
    hidden = await client.get(
        f"/runs/{created.json()['id']}",
        headers={"Authorization": f"Bearer {other_token}"},
    )
    assert hidden.status_code == 404


async def test_create_run_rejects_missing_project(client: AsyncClient) -> None:
    """A run cannot be created for an unknown project."""
    token, _ = await _create_project(client, "missing-project@example.com")
    response = await client.post(
        "/runs",
        json={"project_id": "00000000-0000-0000-0000-000000000000"},
        headers={"Authorization": f"Bearer {token}"},
    )
    assert response.status_code == 404
