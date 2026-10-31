"""Tests for the code-analysis graph."""

from typing import Any

import pytest

from backend.agents.code_analysis import nodes
from backend.agents.code_analysis.graph import build_graph
from models.serving.schemas import LLMResponse


def model_response(text: str) -> LLMResponse:
    """Build model metadata around a test response."""
    return LLMResponse(
        text=text,
        model="qwen2.5-coder:7b",
        prompt_tokens=4,
        completion_tokens=5,
        latency_ms=6,
    )


async def test_graph_returns_typed_analysis_and_uses_tool_path(
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    """The graph combines fixture loading, metrics, and model output."""
    tool_calls: list[str] = []

    async def fake_tool(name: str, _arguments: dict[str, Any] | None = None) -> Any:
        tool_calls.append(name)
        if name == "load_fixture_files":
            return [{"path": "calculator.py", "content": "return left / right"}]
        return {"file_count": 1, "line_count": 1}

    async def fake_llm(prompt: str, **_kwargs: Any) -> LLMResponse:
        assert "BEGIN UNTRUSTED FILE CONTENT" in prompt
        return model_response(
            '{"summary":"Found a possible edge case","findings":['
            '{"file":"calculator.py","line":2,"severity":"medium",'
            '"message":"Division by zero is not handled."}],"complexity_notes":[]}'
        )

    monkeypatch.setattr(nodes, "call_tool", fake_tool)
    monkeypatch.setattr(nodes, "call_llm", fake_llm)

    result = await build_graph().ainvoke({"run_id": "test-run", "errors": []})

    assert result["analysis"].summary == "Found a possible edge case"
    assert result["analysis"].findings[0].file == "calculator.py"
    assert result["file_metrics"] == {"file_count": 1, "line_count": 1}
    assert result["final_report"]["model"] == "qwen2.5-coder:7b"
    assert tool_calls == ["load_fixture_files", "get_file_metrics"]


async def test_graph_returns_empty_analysis_for_malformed_model_output(
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    """Malformed model text is recorded without failing the graph."""
    attempts = 0

    async def fake_tool(name: str, _arguments: dict[str, Any] | None = None) -> Any:
        if name == "load_fixture_files":
            return [{"path": "sample.py", "content": "pass"}]
        return {"file_count": 1, "line_count": 1}

    async def fake_llm(_prompt: str, **_kwargs: Any) -> LLMResponse:
        nonlocal attempts
        attempts += 1
        return model_response("not valid JSON")

    monkeypatch.setattr(nodes, "call_tool", fake_tool)
    monkeypatch.setattr(nodes, "call_llm", fake_llm)

    result = await build_graph().ainvoke({"run_id": "test-run", "errors": []})

    assert result["analysis"].summary == ""
    assert result["analysis"].findings == []
    assert result["errors"][0]["step"] == "parse_result"
    assert result["final_report"]["analysis"]["findings"] == []
    assert attempts == 2


async def test_graph_retries_malformed_output_once(monkeypatch: pytest.MonkeyPatch) -> None:
    """A corrected response on the single retry is parsed into the result."""
    responses = iter(
        [
            model_response("not valid JSON"),
            model_response('{"summary":"Recovered","findings":[],"complexity_notes":[]}'),
        ]
    )

    async def fake_tool(name: str, _arguments: dict[str, Any] | None = None) -> Any:
        if name == "load_fixture_files":
            return [{"path": "sample.py", "content": "pass"}]
        return {"file_count": 1, "line_count": 1}

    async def fake_llm(_prompt: str, **_kwargs: Any) -> LLMResponse:
        return next(responses)

    monkeypatch.setattr(nodes, "call_tool", fake_tool)
    monkeypatch.setattr(nodes, "call_llm", fake_llm)

    result = await build_graph().ainvoke({"run_id": "test-run", "errors": []})

    assert result["analysis"].summary == "Recovered"
    assert result["errors"] == []


async def test_graph_surfaces_fixture_tool_failure(monkeypatch: pytest.MonkeyPatch) -> None:
    """Tool failures are not hidden as successful empty analyses."""

    async def failing_tool(_name: str, _arguments: dict[str, Any] | None = None) -> Any:
        raise RuntimeError("fixture tool failed")

    monkeypatch.setattr(nodes, "call_tool", failing_tool)

    with pytest.raises(RuntimeError, match="fixture tool failed"):
        await build_graph().ainvoke({"run_id": "test-run", "errors": []})
