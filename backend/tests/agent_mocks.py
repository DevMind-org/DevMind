"""Shared mocks for running the full mocked pipeline in API tests."""

from typing import Any

from models.serving.schemas import LLMResponse

CODE_ANALYSIS_JSON = (
    '{"summary":"Analysis complete","findings":[],"complexity_notes":["Small modules."]}'
)
REVIEW_JSON = (
    '{"comments":[],"verdict":"approve","maintainability_notes":["Keep functions small."]}'
)
TESTS_JSON = (
    '{"generated_tests":{"test_calculator.py":'
    '"def test_ok():\\n    assert True\\n"}}'
)
DEVOPS_JSON = (
    '{"ci_workflow_suggestions":["Add pytest workflow"],'
    '"dockerfile_observations":[],"deployment_readiness":[],"proposed_pr_comment":""}'
)
DOCUMENTATION_JSON = (
    '{"readme_sections":[{"title":"Usage","content":"Call add(a, b)."}],'
    '"docstring_suggestions":[],"api_notes":[]}'
)


def model_response(text: str) -> LLMResponse:
    """Build one deterministic model response."""
    return LLMResponse(
        text=text,
        model="qwen2.5-coder:7b",
        prompt_tokens=6,
        completion_tokens=4,
        latency_ms=5,
    )


def _fake_llm(text: str):
    async def fake(_prompt: str, **_kwargs: Any) -> LLMResponse:
        return model_response(text)

    return fake


def passed_sandbox_result() -> dict[str, Any]:
    """Return a successful sandbox result."""
    return {
        "exit_code": 0,
        "passed": True,
        "stdout": "1 passed in 0.01s",
        "stderr": "",
        "timed_out": False,
    }


def patch_pipeline(monkeypatch, *, sandbox_results: list[dict[str, Any]] | None = None):
    """Patch every agent model call and the sandbox tool with deterministic fakes."""
    from backend.agents.code_analysis import nodes as code_analysis
    from backend.agents.debug import nodes as debug
    from backend.agents.devops import nodes as devops
    from backend.agents.documentation import nodes as documentation
    from backend.agents.review import nodes as review
    from backend.agents.test_generation import nodes as test_generation

    monkeypatch.setattr(code_analysis, "call_llm", _fake_llm(CODE_ANALYSIS_JSON))
    monkeypatch.setattr(review, "call_llm", _fake_llm(REVIEW_JSON))
    monkeypatch.setattr(test_generation, "call_llm", _fake_llm(TESTS_JSON))
    monkeypatch.setattr(devops, "call_llm", _fake_llm(DEVOPS_JSON))
    monkeypatch.setattr(documentation, "call_llm", _fake_llm(DOCUMENTATION_JSON))
    monkeypatch.setattr(debug, "call_llm", _fake_llm("{\"fixes\":[]}"))

    queued = list(sandbox_results or [])
    calls = {"count": 0}

    async def fake_sandbox(_name: str, _arguments: dict[str, Any], **_kwargs: Any):
        calls["count"] += 1
        if queued:
            index = min(calls["count"] - 1, len(queued) - 1)
            return queued[index]
        return passed_sandbox_result()

    monkeypatch.setattr(test_generation, "call_tool", fake_sandbox)
    monkeypatch.setattr(debug, "call_tool", fake_sandbox)
    return calls
