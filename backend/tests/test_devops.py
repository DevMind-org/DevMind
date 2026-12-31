"""Tests for the DevOps agent."""

from typing import Any
from uuid import UUID, uuid4

import pytest
from httpx import AsyncClient

from backend.agents.devops.graph import build_graph
from backend.app.main import app
from backend.app.models import AnalysisRun
from models.serving.schemas import LLMResponse


def model_response(text: str) -> LLMResponse:
    """Build model metadata for DevOps responses."""
    return LLMResponse(
        text=text,
        model="qwen2.5-coder:7b",
        prompt_tokens=5,
        completion_tokens=6,
        latency_ms=7,
    )


DEVOPS_JSON = (
    '{"ci_workflow_suggestions":["Add pytest workflow"],'
    '"dockerfile_observations":["Pin base image"],'
    '"deployment_readiness":[{"item":"tests","status":"yes","notes":"pytest present"}],'
    '"proposed_pr_comment":"Please review the CI changes."}'
)


async def test_devops_graph_keeps_comment_local_and_never_calls_github(
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    """The comment stays a local recommendation; no GitHub tool is ever called."""
    from backend.agents.devops import nodes

    async def fake_llm(prompt: str, **_kwargs: Any) -> LLMResponse:
        assert "BEGIN UNTRUSTED FILE CONTENT" in prompt
        return model_response(DEVOPS_JSON)

    async def fake_tool(*_args: Any, **_kwargs: Any) -> Any:
        raise AssertionError("DevOps must never call GitHub write tools")

    monkeypatch.setattr(nodes, "call_llm", fake_llm)
    monkeypatch.setattr(nodes, "call_tool", fake_tool)

    result = await build_graph().ainvoke(
        {
            "run_id": "devops-run",
            "errors": [],
            "files": [{"path": "Dockerfile", "content": "FROM python:3.11\n"}],
        }
    )

    report = result["devops_report"]
    assert report["approval_required"] is False
    assert report["approval_id"] is None
    assert report["github_action"] == "local_recommendation_only"
    assert report["proposed_local_comment"] == "Please review the CI changes."
    assert report["devops"]["deployment_readiness"][0]["status"] == "ok"
    # Static local checks ran without any remote call (pinned base image is clean).
    assert report["devops"]["inventory"]["dockerfiles"] == ["Dockerfile"]
    assert report["prompt_version"] == "devops-v1"


async def test_devops_graph_skips_approval_without_comment(
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    """No proposed comment means local-only mode with no remote action."""
    from backend.agents.devops import nodes

    async def fake_llm(_prompt: str, **_kwargs: Any) -> LLMResponse:
        return model_response('{"ci_workflow_suggestions":[],"proposed_pr_comment":""}')

    async def fake_tool(*_args: Any, **_kwargs: Any) -> Any:
        raise AssertionError("No GitHub write should be attempted")

    monkeypatch.setattr(nodes, "call_llm", fake_llm)
    monkeypatch.setattr(nodes, "call_tool", fake_tool)

    result = await build_graph().ainvoke(
        {
            "run_id": "devops-no-comment",
            "errors": [],
            "files": [{"path": "sample.py", "content": "value = 1\n"}],
        }
    )

    assert result["devops_report"]["approval_required"] is False
    assert result["devops_report"]["github_action"] == "none"


async def test_devops_proposal_creates_no_remote_approval(
    client: AsyncClient,
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    """Local-only DevOps creates no persistent GitHub approval row."""
    from backend.agents.devops import nodes

    await client.post(
        "/auth/register",
        json={"email": "devops-owner@example.com", "password": "secure-test-password"},
    )
    login = await client.post(
        "/auth/login",
        json={"email": "devops-owner@example.com", "password": "secure-test-password"},
    )
    token = login.json()["access_token"]
    headers = {"Authorization": f"Bearer {token}"}
    project = await client.post(
        "/projects",
        json={"name": "DevOps project", "repo_url": None},
        headers=headers,
    )
    async with app.state.session_factory() as session:
        run = AnalysisRun(
            id=uuid4(),
            project_id=UUID(project.json()["id"]),
            status="running",
            options={},
        )
        session.add(run)
        await session.commit()
        run_id = str(run.id)

    async def fake_llm(_prompt: str, **_kwargs: Any) -> LLMResponse:
        return model_response(DEVOPS_JSON)

    monkeypatch.setattr(nodes, "call_llm", fake_llm)

    await build_graph().ainvoke(
        {
            "run_id": run_id,
            "errors": [],
            "files": [{"path": "Dockerfile", "content": "FROM python:3.11\n"}],
        }
    )

    listed = await client.get("/approvals", headers=headers)
    assert listed.status_code == 200
    assert listed.json() == []
