"""Tests for the documentation agent."""

from typing import Any

import pytest

from backend.agents.documentation.graph import build_graph
from models.serving.schemas import LLMResponse


def model_response(text: str) -> LLMResponse:
    """Build model metadata for documentation responses."""
    return LLMResponse(
        text=text,
        model="qwen2.5-coder:7b",
        prompt_tokens=5,
        completion_tokens=6,
        latency_ms=7,
    )


async def test_documentation_graph_returns_typed_result(
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    """The documentation graph returns README sections and docstring suggestions."""
    from backend.agents.documentation import nodes

    async def fake_llm(prompt: str, **_kwargs: Any) -> LLMResponse:
        assert "BEGIN UNTRUSTED FILE CONTENT" in prompt
        return model_response(
            '{"readme_sections":[{"title":"Usage","content":"Call add(a, b)."}],'
            '"docstring_suggestions":[{"file":"calculator.py","symbol":"add",'
            '"suggestion":"Add a docstring."}],"api_notes":["add is public"]}'
        )

    monkeypatch.setattr(nodes, "call_llm", fake_llm)

    result = await build_graph().ainvoke(
        {
            "run_id": "docs-run",
            "errors": [],
            "files": [
                {"path": "calculator.py", "content": "def add(a, b):\n    return a + b\n"}
            ],
        }
    )

    docs = result["documentation_report"]["documentation"]
    assert docs["readme_sections"][0]["title"] == "Usage"
    assert docs["docstring_suggestions"][0]["file"] == "calculator.py"
    assert docs["api_notes"] == ["add is public"]
    assert result["documentation_report"]["prompt_version"] == "documentation-v1"


async def test_documentation_graph_retries_malformed_output_safely(
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    """Malformed output is retried once and becomes a valid empty result."""
    from backend.agents.documentation import nodes

    attempts = 0

    async def fake_llm(_prompt: str, **_kwargs: Any) -> LLMResponse:
        nonlocal attempts
        attempts += 1
        return model_response("not JSON")

    monkeypatch.setattr(nodes, "call_llm", fake_llm)

    result = await build_graph().ainvoke(
        {
            "run_id": "docs-bad",
            "errors": [],
            "files": [{"path": "sample.py", "content": "value = 1\n"}],
        }
    )

    assert attempts == 2
    assert result["documentation_report"]["documentation"]["readme_sections"] == []
    assert result["errors"][0]["step"] == "document"
