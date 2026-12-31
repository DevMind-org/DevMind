"""Tests for the test-generation agent."""

import json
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
        assert _kwargs["num_predict"] == 512
        schema = _kwargs["format"]["properties"]["generated_tests"]
        assert schema["required"] == ["test_regression.py"]
        return model_response(
            '{"generated_tests":{"test_calculator.py":"def test_one():\\n    assert 1 == 1\\n"}}'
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


async def test_misnamed_tests_are_collected_without_replacing_sources_or_existing_tests(
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    from backend.agents.test_generation import nodes

    generated = {
        "calculator.py": "def test_add(): assert 1 + 2 == 3",
        "test_calculator.py": "def test_subtract(): assert 2 - 1 == 1",
        "units\\edges.py": "class TestEdges:\n    def test_zero(self): assert 0 == 0",
    }
    existing = {"calculator.py": "value = 1", "test_calculator.py": "def test_old(): pass"}

    async def fake_llm(*_args, **_kwargs):
        return model_response(json.dumps({"generated_tests": generated}))

    monkeypatch.setattr(nodes, "call_llm", fake_llm)
    state = {"files": [{"path": key, "content": value} for key, value in existing.items()]}
    state.update(await nodes.generate_tests(state))
    written = await nodes.write_tests(state)
    assert existing.items() <= written["sandbox_files"].items()
    tests = written["generated_test_files"]
    assert len(tests) == 3 and set(tests.values()) == set(generated.values())
    assert "units/test_edges.py" in tests
    assert all(name.split("/")[-1].startswith("test_") for name in tests)


def test_generated_test_paths_reject_unsafe_paths_and_source_echoes() -> None:
    from backend.agents.test_generation.nodes import _parse_generated_tests

    test = "def test_valid(): pass"
    files = {
        "calculator.py": "def add(a, b): return a + b",
        "broken.py": "def test_broken(:",
        "test_regression.py": "def test_broken(): assert 'unfinished",
        "test_empty.py": "# no tests here",
        "docs.txt": test,
        "../test_parent.py": test,
        "C:\\test_drive.py": test,
        "/test_abs.py": test,
        "ok_test.py": test,
    }
    assert _parse_generated_tests(json.dumps({"files": files})) == {"ok_test.py": test}


async def test_invalid_python_is_retried_before_sandbox(monkeypatch: pytest.MonkeyPatch) -> None:
    from backend.agents.test_generation import nodes

    valid = "def test_one(): assert 1 == 1"
    attempts = iter(["def test_one(): assert 'unfinished", valid])

    async def fake_llm(_prompt: str, **_kwargs: Any) -> LLMResponse:
        return model_response(json.dumps({"generated_tests": {"test_regression.py": next(attempts)}}))

    monkeypatch.setattr(nodes, "call_llm", fake_llm)
    result = await nodes.generate_tests({"test_targets": ["sample.py"]})
    assert result["generated_test_files"] == {"test_regression.py": valid}
    assert "errors" not in result


async def test_truncated_mapping_retries_with_short_source_only(monkeypatch: pytest.MonkeyPatch) -> None:
    from backend.agents.test_generation import nodes

    calls = []
    test = "def test_one(): assert 1 == 1"

    async def fake_llm(_prompt: str, **kwargs: Any) -> LLMResponse:
        calls.append(kwargs)
        if len(calls) == 1:
            return model_response('{"generated_tests":{"test_regression.py":"def')
        return model_response(f"```python\n{test}\n```")

    monkeypatch.setattr(nodes, "call_llm", fake_llm)
    result = await nodes.generate_tests({"test_targets": ["sample.py"]})
    assert result["generated_test_files"] == {"test_regression.py": test}
    assert len(calls) == 2
    assert calls[1]["num_predict"] == 256 and "format" not in calls[1]
    assert nodes._parse_source_retry("def test_broken(:") is None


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
    assert "deterministic fallback" in result["errors"][0]["message"]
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
