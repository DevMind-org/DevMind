"""Tests for the test-generation agent."""

from typing import Any

import pytest

from backend.agents.test_generation.graph import build_graph
from models.serving.schemas import LLMResponse


def model_response(text: str) -> LLMResponse:
    """Build model metadata for test-generation responses."""
    return LLMResponse(
        text=text,
        model="qwen2.5-coder:7b",
        prompt_tokens=5,
        completion_tokens=6,
        latency_ms=7,
    )


async def test_test_generation_graph_runs_generated_tests_in_sandbox(
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    """The graph generates, copies, and executes tests only through the sandbox tool."""
    from backend.agents.test_generation import nodes

    tool_calls: list[tuple[str, dict[str, Any]]] = []

    async def fake_llm(prompt: str, **_kwargs: Any) -> LLMResponse:
        assert "BEGIN UNTRUSTED FILE CONTENT" in prompt
        return model_response(
            '{"generated_tests":{"test_calculator.py":"def test_one():\\\\n    assert 1 == 1\\\\n"}}'
        )

    async def fake_tool(
        name: str,
        arguments: dict[str, Any] | None = None,
        **_kwargs: Any,
    ) -> dict[str, Any]:
        tool_calls.append((name, arguments or {}))
        return {
            "exit_code": 0,
            "passed": True,
            "stdout": "1 passed in 0.01s",
            "stderr": "",
            "timed_out": False,
        }

    monkeypatch.setattr(nodes, "call_llm", fake_llm)
    monkeypatch.setattr(nodes, "call_tool", fake_tool)

    result = await build_graph().ainvoke(
        {
            "run_id": "test-run",
            "errors": [],
            "files": [
                {"path": "calculator.py", "content": "def add(left, right):\n    return left + right\n"}
            ],
        }
    )

    assert result["test_targets"] == ["calculator.py"]
    assert result["test_results"]["test_generation"]["passed"] == 1
    assert result["test_results"]["test_generation"]["generated_test_files"] == [
        "test_calculator.py"
    ]
    assert tool_calls[0][0] == "sandbox.run_tests"
    assert "test_calculator.py" in tool_calls[0][1]["files"]


async def test_test_generation_rejects_source_files_and_uses_fallback(
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    """A model that echoes source paths must not overwrite sources; pytest gets a smoke test."""
    from backend.agents.test_generation import nodes

    async def fake_llm(_prompt: str, **_kwargs: Any) -> LLMResponse:
        return model_response(
            '{"files":{"calculator.py":"def add(a, b): return a + b"}}'
        )

    async def fake_tool(
        _name: str,
        arguments: dict[str, Any] | None = None,
        **_kwargs: Any,
    ) -> dict[str, Any]:
        files = (arguments or {}).get("files", {})
        assert files.get("calculator.py") == "def add(left, right):\n    return left + right\n"
        assert "test_calculator.py" in files
        return {
            "exit_code": 0,
            "passed": True,
            "stdout": "1 passed in 0.01s",
            "stderr": "",
            "timed_out": False,
        }

    monkeypatch.setattr(nodes, "call_llm", fake_llm)
    monkeypatch.setattr(nodes, "call_tool", fake_tool)

    result = await build_graph().ainvoke(
        {
            "run_id": "fallback-run",
            "errors": [],
            "files": [
                {
                    "path": "calculator.py",
                    "content": "def add(left, right):\n    return left + right\n",
                }
            ],
        }
    )

    assert result["test_results"]["test_generation"]["generated_test_files"] == [
        "test_calculator.py"
    ]
    assert result["test_results"]["test_generation"]["passed"] == 1


async def test_test_generation_malformed_output_safe_and_retry(
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    """Malformed model output is retried once and then replaced by a smoke-test fallback."""
    from backend.agents.test_generation import nodes

    attempts = 0

    async def fake_llm(_prompt: str, **_kwargs: Any) -> LLMResponse:
        nonlocal attempts
        attempts += 1
        return model_response("not JSON")

    async def fake_tool(
        _name: str,
        _arguments: dict[str, Any] | None = None,
        **_kwargs: Any,
    ) -> dict[str, Any]:
        return {
            "exit_code": 0,
            "passed": True,
            "stdout": "0 passed in 0.01s",
            "stderr": "",
            "timed_out": False,
        }

    monkeypatch.setattr(nodes, "call_llm", fake_llm)
    monkeypatch.setattr(nodes, "call_tool", fake_tool)

    result = await build_graph().ainvoke(
        {
            "run_id": "malformed-run",
            "errors": [],
            "files": [{"path": "sample.py", "content": "value = 1\n"}],
        }
    )

    assert attempts == 2
    assert result["test_results"]["test_generation"]["generated_test_files"] == [
        "test_sample.py"
    ]
    assert result["test_results"]["test_generation"]["passed"] == 0


async def test_test_generation_tool_failure_returns_typed_partial_result(
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    """Sandbox tool failure yields a partial typed result instead of crashing."""
    from backend.agents.test_generation import nodes

    async def fake_llm(_prompt: str, **_kwargs: Any) -> LLMResponse:
        return model_response('{"generated_tests":{"test_sample.py":"def test_ok(): assert True"}}')

    async def fake_tool(
        _name: str,
        _arguments: dict[str, Any] | None = None,
        **_kwargs: Any,
    ) -> dict[str, Any]:
        raise RuntimeError("sandbox unavailable")

    monkeypatch.setattr(nodes, "call_llm", fake_llm)
    monkeypatch.setattr(nodes, "call_tool", fake_tool)

    result = await build_graph().ainvoke(
        {
            "run_id": "failed-run",
            "errors": [],
            "files": [{"path": "sample.py", "content": "value = 1\n"}],
        }
    )

    assert result["test_results"]["test_generation"]["failed"] == 1
    assert "sandbox unavailable" in result["test_results"]["test_generation"]["stderr"]
