"""Tests for the code-review agent."""

from typing import Any

import pytest

from backend.agents.review.graph import build_graph
from models.serving.schemas import LLMResponse


def model_response(text: str) -> LLMResponse:
    """Build model metadata for review responses."""
    return LLMResponse(
        text=text,
        model="qwen2.5-coder:7b",
        prompt_tokens=5,
        completion_tokens=6,
        latency_ms=7,
    )


async def test_review_graph_returns_normalized_typed_result(
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    """The review graph parses, normalizes, and returns a typed review."""
    from backend.agents.review import nodes

    async def fake_llm(prompt: str, **_kwargs: Any) -> LLMResponse:
        assert "BEGIN UNTRUSTED FILE CONTENT" in prompt
        return model_response(
            '{"comments":[{"file":"calculator.py","line":0,"severity":"warning",'
            '"message":"Add type hints."}],"verdict":"approved",'
            '"maintainability_notes":["Keep functions small."]}'
        )

    monkeypatch.setattr(nodes, "call_llm", fake_llm)

    result = await build_graph().ainvoke(
        {
            "run_id": "review-run",
            "errors": [],
            "files": [
                {"path": "calculator.py", "content": "def add(a, b):\n    return a + b\n"}
            ],
        }
    )

    review = result["review_report"]["review"]
    assert review["verdict"] == "approve"
    assert review["comments"][0]["severity"] == "medium"
    assert review["comments"][0]["line"] == 1
    assert review["maintainability_notes"] == ["Keep functions small."]
    assert result["review_report"]["prompt_version"] == "code-review-v1"


async def test_review_graph_retries_malformed_output_safely(
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    """Malformed output is retried once and becomes a valid empty review."""
    from backend.agents.review import nodes

    attempts = 0

    async def fake_llm(_prompt: str, **_kwargs: Any) -> LLMResponse:
        nonlocal attempts
        attempts += 1
        return model_response("not JSON")

    monkeypatch.setattr(nodes, "call_llm", fake_llm)

    result = await build_graph().ainvoke(
        {
            "run_id": "review-bad",
            "errors": [],
            "files": [{"path": "sample.py", "content": "value = 1\n"}],
        }
    )

    assert attempts == 2
    assert result["review_report"]["review"]["comments"] == []
    assert result["errors"][0]["step"] == "review"
