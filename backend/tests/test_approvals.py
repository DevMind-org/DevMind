"""Tests for the approval queue API."""

from uuid import UUID

from httpx import AsyncClient

from backend.app.main import app
from backend.app.models import Approval


async def _create_project_and_run(client: AsyncClient, email: str) -> tuple[str, str]:
    """Register a user, create a project, and start a run for it."""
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
        json={"name": "Approval project", "repo_url": None},
        headers={"Authorization": f"Bearer {token}"},
    )
    run = await client.post(
        "/runs",
        json={"project_id": project.json()["id"]},
        headers={"Authorization": f"Bearer {token}"},
    )
    return token, run.json()["id"]


async def _insert_approval(run_id: str, action: str = "github.push") -> str:
    """Insert a pending approval directly for the given run."""
    async with app.state.session_factory() as session:
        approval = Approval(
            run_id=UUID(run_id),
            action=action,
            agent="devops",
            payload={"repo": "demo/repo"},
            status="pending",
        )
        session.add(approval)
        await session.commit()
        await session.refresh(approval)
        return str(approval.id)


async def test_list_and_approve_pending_approval(client: AsyncClient, monkeypatch) -> None:
    """An owner can list and approve a pending action once."""
    from backend.agents.code_analysis import nodes

    async def fake_generate(_prompt: str, **_kwargs: object):
        from models.serving.schemas import LLMResponse

        return LLMResponse(
            text='{"summary":"ok","findings":[],"complexity_notes":[]}',
            model="qwen2.5-coder:7b",
            prompt_tokens=1,
            completion_tokens=1,
            latency_ms=1,
        )

    monkeypatch.setattr(nodes, "call_llm", fake_generate)
    token, run_id = await _create_project_and_run(client, "approval-owner@example.com")
    approval_id = await _insert_approval(run_id)
    headers = {"Authorization": f"Bearer {token}"}

    listed = await client.get("/approvals", headers=headers)
    assert listed.status_code == 200
    assert [item["id"] for item in listed.json()] == [approval_id]

    approved = await client.post(f"/approvals/{approval_id}/approve", headers=headers)
    assert approved.status_code == 200
    assert approved.json()["status"] == "approved"

    second = await client.post(f"/approvals/{approval_id}/reject", headers=headers)
    assert second.status_code == 409

    after = await client.get("/approvals", headers=headers)
    assert after.json() == []


async def test_approvals_are_hidden_from_other_users(client: AsyncClient, monkeypatch) -> None:
    """Another user cannot see or decide an approval from a different owner."""
    from backend.agents.code_analysis import nodes

    async def fake_generate(_prompt: str, **_kwargs: object):
        from models.serving.schemas import LLMResponse

        return LLMResponse(
            text='{"summary":"ok","findings":[],"complexity_notes":[]}',
            model="qwen2.5-coder:7b",
            prompt_tokens=1,
            completion_tokens=1,
            latency_ms=1,
        )

    monkeypatch.setattr(nodes, "call_llm", fake_generate)
    _, run_id = await _create_project_and_run(client, "approval-first@example.com")
    approval_id = await _insert_approval(run_id)

    await client.post(
        "/auth/register",
        json={"email": "approval-second@example.com", "password": "secure-test-password"},
    )
    login = await client.post(
        "/auth/login",
        json={"email": "approval-second@example.com", "password": "secure-test-password"},
    )
    headers = {"Authorization": f"Bearer {login.json()['access_token']}"}

    assert (await client.get("/approvals", headers=headers)).json() == []
    hidden = await client.post(f"/approvals/{approval_id}/approve", headers=headers)
    assert hidden.status_code == 404
