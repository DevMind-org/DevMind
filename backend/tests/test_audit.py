"""Tests for the audit API."""

from uuid import UUID, uuid4

from httpx import AsyncClient

from backend.app.main import app
from backend.app.models import AnalysisRun, AuditLog


async def _register_and_project(client: AsyncClient, email: str) -> tuple[str, str]:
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
        json={"name": "Audit project", "repo_url": None},
        headers={"Authorization": f"Bearer {token}"},
    )
    return token, project.json()["id"]


async def _insert_audit_event(project_id: str) -> str:
    """Insert a run and one audit event for it, returning the run id."""
    async with app.state.session_factory() as session:
        run = AnalysisRun(
            id=uuid4(),
            project_id=UUID(project_id),
            status="completed",
            options={},
        )
        session.add(run)
        await session.flush()
        session.add(
            AuditLog(
                run_id=run.id,
                agent="code_analysis",
                action="llm_call",
                args_redacted={"token": "[REDACTED]"},
                decision="allowed",
                status="completed",
            )
        )
        await session.commit()
        return str(run.id)


async def test_audit_events_are_listed_for_owned_runs(client: AsyncClient) -> None:
    """The owner sees audit events and can filter by run id."""
    token, project_id = await _register_and_project(client, "audit-owner@example.com")
    run_id = await _insert_audit_event(project_id)
    headers = {"Authorization": f"Bearer {token}"}

    response = await client.get("/audit", headers=headers)
    assert response.status_code == 200
    events = response.json()
    assert len(events) == 1
    assert events[0]["agent"] == "code_analysis"
    assert events[0]["run_id"] == run_id
    assert events[0]["args_redacted"] == {"token": "[REDACTED]"}

    filtered = await client.get(f"/audit?run_id={run_id}", headers=headers)
    assert len(filtered.json()) == 1

    other_run = await client.get(
        "/audit?run_id=00000000-0000-0000-0000-000000000000",
        headers=headers,
    )
    assert other_run.json() == []


async def test_audit_events_are_hidden_from_other_users(client: AsyncClient) -> None:
    """Another user cannot read another owner's audit events."""
    _, project_id = await _register_and_project(client, "audit-first@example.com")
    await _insert_audit_event(project_id)

    await client.post(
        "/auth/register",
        json={"email": "audit-second@example.com", "password": "secure-test-password"},
    )
    login = await client.post(
        "/auth/login",
        json={"email": "audit-second@example.com", "password": "secure-test-password"},
    )
    headers = {"Authorization": f"Bearer {login.json()['access_token']}"}

    response = await client.get("/audit", headers=headers)
    assert response.status_code == 200
    assert response.json() == []
