"""Tests for the debug agent."""

from typing import Any

import pytest

from backend.agents.debug.graph import build_graph
from models.serving.schemas import LLMResponse


def model_response(text: str) -> LLMResponse:
    """Build model metadata for debug responses."""
    return LLMResponse(
        text=text,
        model="qwen2.5-coder:7b",
        prompt_tokens=5,
        completion_tokens=6,
        latency_ms=7,
    )


async def test_debug_graph_returns_typed_fix_suggestions(
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    """The debug graph returns safe relative fix suggestions."""
    from backend.agents.debug import nodes

    async def fake_llm(prompt: str, **_kwargs: Any) -> LLMResponse:
        assert "BEGIN UNTRUSTED FILE CONTENT" in prompt
        return model_response(
            '{"fixes":[{"file":"calculator.py","patch":"--- a\\n+++ b\\n",'
            '"explanation":"Guard against non-numbers."}]}'
        )

    monkeypatch.setattr(nodes, "call_llm", fake_llm)

    result = await build_graph().ainvoke(
        {
            "run_id": "debug-run",
            "errors": [],
            "files": [
                {"path": "calculator.py", "content": "def add(a, b):\n    return a + b\n"}
            ],
            "test_results": {
                "test_generation": {
                    "passed": 0,
                    "failed": 1,
                    "failing_test_names": ["test_calculator.py::test_add"],
                }
            },
        }
    )

    fixes = result["debug_report"]["debug"]["fixes"]
    assert [fix["file"] for fix in fixes] == ["calculator.py"]
    assert result["debug_report"]["debug"]["attempts"] == 1
    assert result["debug_report"]["prompt_version"] == "debug-v1"


async def test_debug_graph_rejects_path_traversal(
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    """Unsafe fix paths are dropped instead of reaching the sandbox."""
    from backend.agents.debug import nodes

    async def fake_llm(_prompt: str, **_kwargs: Any) -> LLMResponse:
        return model_response(
            '{"fixes":[{"file":"../evil.py","patch":"x","explanation":"bad"}]}'
        )

    monkeypatch.setattr(nodes, "call_llm", fake_llm)

    result = await build_graph().ainvoke(
        {
            "run_id": "debug-traversal",
            "errors": [],
            "files": [{"path": "sample.py", "content": "value = 1\n"}],
        }
    )

    assert result["debug_report"]["debug"]["fixes"] == []


async def test_debug_graph_retries_sandbox_verification_twice(
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    """Verification re-runs in the sandbox and stops after the bounded retry."""
    from backend.agents.debug import nodes

    llm_calls = 0
    tool_calls = 0

    async def fake_llm(_prompt: str, **_kwargs: Any) -> LLMResponse:
        nonlocal llm_calls
        llm_calls += 1
        return model_response(
            '{"fixes":[{"file":"sample.py","patch":"x","explanation":"fix",'
            '"fixed_content":"value = 2\\n"}]}'
        )

    async def fake_tool(
        _name: str,
        _arguments: dict[str, Any] | None = None,
        **_kwargs: Any,
    ) -> dict[str, Any]:
        nonlocal tool_calls
        tool_calls += 1
        passed = tool_calls >= 2
        return {
            "exit_code": 0 if passed else 1,
            "passed": passed,
            "stdout": "1 passed" if passed else "1 failed",
            "stderr": "",
            "timed_out": False,
        }

    monkeypatch.setattr(nodes, "call_llm", fake_llm)
    monkeypatch.setattr(nodes, "call_tool", fake_tool)

    result = await build_graph().ainvoke(
        {
            "run_id": "debug-retry",
            "errors": [],
            "files": [{"path": "sample.py", "content": "value = 1\n"}],
            "sandbox_files": {"sample.py": "value = 1\n", "test_sample.py": "def test(): pass\n"},
            "test_results": {
                "test_generation": {"passed": 0, "failed": 1, "failing_test_names": ["test"]}
            },
        }
    )

    assert llm_calls == 2
    assert tool_calls == 2
    assert result["debug_report"]["debug"]["attempts"] == 2
    assert result["test_results"]["test_generation"]["passed"] == 1
