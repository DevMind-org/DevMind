"""Tests for the run-events WebSocket relay and run listing."""

import asyncio
import json
from typing import Any
from uuid import UUID

from fastapi import WebSocketDisconnect
from httpx import AsyncClient

from backend.app.config import Settings
from backend.app.main import app
from backend.app.models import AnalysisRun
from backend.app.routers.runs import run_events
from backend.app.services.runs import stream_run_events
from backend.tests.agent_mocks import patch_pipeline


async def _auth_and_project(client: AsyncClient, email: str) -> tuple[str, dict[str, str], str]:
    """Register a user and project, returning (token, headers, project_id)."""
    await client.post(
        "/auth/register", json={"email": email, "password": "secure-test-password"}
    )
    login = await client.post(
        "/auth/login", json={"email": email, "password": "secure-test-password"}
    )
    token = login.json()["access_token"]
    headers = {"Authorization": f"Bearer {token}"}
    project = await client.post(
        "/projects", json={"name": "WS project", "repo_url": None}, headers=headers
    )
    return token, headers, project.json()["id"]


class FakeWebSocket:
    """Minimal WebSocket double recording the handler's observable behavior."""

    def __init__(self, *, token: str | None = None, fail_after: int | None = None) -> None:
        self.headers = {"authorization": f"Bearer {token}"} if token else {}
        self.query_params: dict[str, str] = {}
        from types import SimpleNamespace

        self.app = SimpleNamespace(
            state=SimpleNamespace(redis=app.state.redis)
        )
        self.accepted = False
        self.close_code: int | None = None
        self.sent_json: list[Any] = []
        self.sent_text: list[str] = []
        self._fail_after = fail_after

    async def accept(self) -> None:
        self.accepted = True

    async def close(self, code: int = 1000) -> None:
        self.close_code = code

    async def send_json(self, payload: Any) -> None:
        self.sent_json.append(payload)

    async def send_text(self, text: str) -> None:
        self.sent_text.append(text)
        if self._fail_after is not None and len(self.sent_text) >= self._fail_after:
            raise WebSocketDisconnect(code=1000)


TEST_SETTINGS = Settings(
    jwt_secret="test-secret-that-is-long-enough-for-the-tests",
    jwt_expire_minutes=15,
)


async def test_stream_run_events_relays_and_stops_on_disconnect(
    client: AsyncClient, monkeypatch
) -> None:
    """The relay forwards pub/sub messages and unsubscribes on disconnect."""
    patch_pipeline(monkeypatch)
    _token, _headers, project_id = await _auth_and_project(
        client, "stream-owner@example.com"
    )
    run_id = UUID("11111111-1111-1111-1111-111111111111")
    received: list[str] = []

    async def send(text: str) -> None:
        received.append(text)
        raise WebSocketDisconnect(code=1000)

    task = asyncio.create_task(stream_run_events(run_id, app.state.redis, send))
    await asyncio.sleep(0.05)
    await app.state.redis.publish(
        f"run:{run_id}:events", json.dumps({"event": "step_started", "step": "x"})
    )
    await asyncio.wait_for(task, timeout=5)

    assert received == [json.dumps({"event": "step_started", "step": "x"})]
    assert app.state.redis._subscribers.get(f"run:{run_id}:events") in (set(), None)


async def test_run_events_rejects_missing_and_invalid_tokens(
    client: AsyncClient, monkeypatch
) -> None:
    """Unauthenticated WebSocket clients are closed with 4401."""
    patch_pipeline(monkeypatch)
    _token, _headers, project_id = await _auth_and_project(
        client, "ws-anon@example.com"
    )
    async with app.state.session_factory() as session:
        run = AnalysisRun(project_id=UUID(project_id), status="pending", options={})
        session.add(run)
        await session.commit()
        run_id = run.id

    for token in (None, "not-a-real-token"):
        fake = FakeWebSocket(token=token)
        async with app.state.session_factory() as session:
            await run_events(fake, run_id, session, TEST_SETTINGS)
        assert fake.close_code == 4401
        assert not fake.accepted


async def test_run_events_hides_other_users_runs(
    client: AsyncClient, monkeypatch
) -> None:
    """A run owned by someone else is closed with 4404, like the REST API."""
    patch_pipeline(monkeypatch)
    _token, _headers, project_id = await _auth_and_project(
        client, "ws-first@example.com"
    )
    async with app.state.session_factory() as session:
        run = AnalysisRun(project_id=UUID(project_id), status="pending", options={})
        session.add(run)
        await session.commit()
        run_id = run.id

    other_token, _other_headers, _other_project = await _auth_and_project(
        client, "ws-second@example.com"
    )
    fake = FakeWebSocket(token=other_token)
    async with app.state.session_factory() as session:
        await run_events(fake, run_id, session, TEST_SETTINGS)
    assert fake.close_code == 4404
    assert not fake.accepted


async def test_run_events_relays_to_owner(client: AsyncClient, monkeypatch) -> None:
    """The owner receives the subscription snapshot and relayed step events."""
    patch_pipeline(monkeypatch)
    token, _headers, project_id = await _auth_and_project(
        client, "ws-owner@example.com"
    )
    async with app.state.session_factory() as session:
        run = AnalysisRun(project_id=UUID(project_id), status="running", options={})
        session.add(run)
        await session.commit()
        run_id = run.id

    fake = FakeWebSocket(token=token, fail_after=1)

    async def invoke() -> None:
        async with app.state.session_factory() as session:
            await run_events(fake, run_id, session, TEST_SETTINGS)

    task = asyncio.create_task(invoke())
    await asyncio.sleep(0.1)
    payload = json.dumps({"event": "step_completed", "step": "code_analysis.analyze"})
    await app.state.redis.publish(f"run:{run_id}:events", payload)
    await asyncio.wait_for(task, timeout=5)

    assert fake.accepted
    assert fake.sent_json == [
        {"event": "subscribed", "run_id": str(run_id), "status": "running"}
    ]
    assert fake.sent_text == [payload]


async def test_run_trace_lists_persisted_steps_scoped_to_owner(
    client: AsyncClient, monkeypatch
) -> None:
    """GET /runs/{id}/trace returns persisted steps only to the run owner."""
    patch_pipeline(monkeypatch)
    _token, headers, project_id = await _auth_and_project(
        client, "trace-owner@example.com"
    )
    created = await client.post(
        "/runs", json={"project_id": project_id}, headers=headers
    )
    run_id = created.json()["id"]

    trace = await client.get(f"/runs/{run_id}/trace", headers=headers)
    assert trace.status_code == 200
    agents = {step["agent"] for step in trace.json()}
    assert "code_analysis.ingest_repo" in agents
    assert "report.completed" in agents
    assert all(step["status"] == "completed" for step in trace.json())

    _other_token, other_headers, _other = await _auth_and_project(
        client, "trace-other@example.com"
    )
    hidden = await client.get(f"/runs/{run_id}/trace", headers=other_headers)
    assert hidden.status_code == 404


async def test_list_runs_is_scoped_to_owner(client: AsyncClient, monkeypatch) -> None:
    """GET /runs lists only the caller's runs, newest first, filterable by project."""
    patch_pipeline(monkeypatch)
    _token, headers, project_id = await _auth_and_project(
        client, "list-owner@example.com"
    )
    created = await client.post(
        "/runs", json={"project_id": project_id}, headers=headers
    )
    assert created.status_code == 202
    run_id = created.json()["id"]

    listed = await client.get("/runs", headers=headers)
    assert listed.status_code == 200
    assert [run["id"] for run in listed.json()] == [run_id]

    filtered = await client.get(
        f"/runs?project_id={project_id}", headers=headers
    )
    assert [run["id"] for run in filtered.json()] == [run_id]

    empty = await client.get(
        "/runs?project_id=00000000-0000-0000-0000-000000000000", headers=headers
    )
    assert empty.json() == []

    other_token, other_headers, _ = await _auth_and_project(
        client, "list-other@example.com"
    )
    hidden = await client.get("/runs", headers=other_headers)
    assert hidden.json() == []
    assert other_token  # silence linters about the unused binding pattern
