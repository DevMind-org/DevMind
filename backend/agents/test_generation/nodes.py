"""LangGraph nodes for test generation and sandbox execution."""

import ast
import json
import re
from pathlib import Path, PurePosixPath
from typing import Any

from backend.agents.runtime import call_llm, call_tool, emit_step_event
from backend.agents.state import RunState, StepEventCallback, StepError
from backend.agents.test_generation.prompts import (
    PROMPT_VERSION,
    SOURCE_PROMPT,
    SYSTEM_PROMPT,
    build_test_generation_prompt,
)
from backend.agents.test_generation.schemas import TestGenerationPayload, TestRunResult
from models.serving.schemas import LLMResponse


async def _emit(state: RunState, step: str, status: str) -> None:
    callback: StepEventCallback | None = state.get("event_callback")
    await emit_step_event(callback, step, status)


async def select_targets(state: RunState) -> dict[str, Any]:
    """Choose small Python source targets, excluding test modules."""
    await _emit(state, "select_targets", "running")
    targets = [
        file["path"]
        for file in state.get("files", [])
        if file["path"].endswith(".py")
        and not file["path"].startswith("test")
        and "test_" not in file["path"]
    ][:3]
    await _emit(state, "select_targets", "completed")
    return {"test_targets": targets}


def _test_path(path: str, content: str) -> PurePosixPath | None:
    """Repair misnamed pytest modules only when the model supplied actual tests."""
    relative = PurePosixPath(path.replace("\\", "/"))
    if relative.is_absolute() or ".." in relative.parts or ":" in path or "\x00" in path:
        return None
    if relative.suffix != ".py":
        return None

    def test_function(node: ast.AST) -> bool:
        return isinstance(node, (ast.FunctionDef, ast.AsyncFunctionDef)) and node.name.startswith("test_")

    try:
        body = ast.parse(content).body
    except (SyntaxError, ValueError, RecursionError):
        return None
    for node in body:
        if test_function(node) or (
            isinstance(node, ast.ClassDef)
            and node.name.startswith("Test")
            and any(test_function(method) for method in node.body)
        ):
            if relative.name.startswith("test_") or relative.name.endswith("_test.py"):
                return relative
            return relative.with_name("test_" + relative.name)
    return None


def _reserve_path(path: PurePosixPath, occupied: set[str]) -> str:
    """Disambiguate collisions with repository files or other model outputs."""
    candidate = path
    suffix = 2
    while candidate.as_posix().casefold() in occupied:
        candidate = path.with_name(f"test_generated_{suffix}_{path.name}")
        suffix += 1
    occupied.add(candidate.as_posix().casefold())
    return candidate.as_posix()


def _generated_mapping(payload: Any) -> dict[str, Any] | None:
    """Accept the documented key or common small-model alternatives."""
    if not isinstance(payload, dict):
        return None
    for key in ("generated_tests", "tests", "files"):
        value = payload.get(key)
        if isinstance(value, dict):
            return value
    if all(isinstance(key, str) and isinstance(value, str) for key, value in payload.items()):
        return payload
    return None


def _parse_generated_tests(raw_text: str) -> dict[str, str] | None:
    """Defensively parse generated test-file mappings."""
    try:
        payload = json.loads(raw_text)
    except json.JSONDecodeError:
        start = raw_text.find("{")
        if start < 0:
            return None
        try:
            payload = json.JSONDecoder().raw_decode(raw_text[start:])[0]
        except (json.JSONDecodeError, ValueError):
            return None
    mapping = _generated_mapping(payload)
    if mapping is None:
        return None
    generated: dict[str, str] = {}
    occupied: set[str] = set()
    for path, content in mapping.items():
        if not isinstance(path, str) or not isinstance(content, str):
            continue
        safe_path = _test_path(path, content)
        if safe_path is not None:
            generated[_reserve_path(safe_path, occupied)] = content
    return generated


def _parse_source_retry(text: str) -> dict[str, str] | None:
    """Accept a complete pytest module from the one short, source-only retry."""
    source = text.strip()
    fence = re.fullmatch(r"```(?:python|py)?[ \t]*\n(.*?)\n```", source, re.DOTALL | re.IGNORECASE)
    if fence:
        source = fence[1]
    filename = "test_regression.py"
    if _test_path(filename, source):
        return {filename: source}
    return _parse_generated_tests(text)


def _fallback_tests(state: RunState) -> dict[str, str]:
    """Provide a runnable smoke test when the model produces no usable tests."""
    targets = state.get("test_targets", [])
    if not targets:
        return {}
    target = targets[0]
    module = target[:-3].replace("/", ".") if target.endswith(".py") else target
    test_name = f"test_{Path(target).stem}.py"
    return {
        test_name: (
            "import importlib\n\n"
            "def test_smoke_import():\n"
            f"    assert importlib.import_module({module!r}) is not None\n"
        )
    }


async def generate_tests(state: RunState) -> dict[str, Any]:
    """Ask the model for bounded pytest source files."""
    await _emit(state, "generate_tests", "running")
    targets = state.get("test_targets", [])
    prompt = build_test_generation_prompt(state.get("files", []), targets)
    analysis = state.get("analysis")
    if analysis is not None:
        context = analysis.model_dump() if hasattr(analysis, "model_dump") else analysis
        prompt += (
            "\nRepository analysis (context):\n" + json.dumps(context, ensure_ascii=False)[:16000]
        )
    # A bounded module prevents open-ended JSON dictionaries on small local models.
    schema = TestGenerationPayload.model_json_schema()
    schema["required"] = ["generated_tests"]
    schema["properties"]["generated_tests"] = {
        "type": "object",
        "properties": {"test_regression.py": {"type": "string"}},
        "required": ["test_regression.py"],
        "additionalProperties": False,
    }
    constraints = {"format": schema, "num_predict": 512}
    try:
        response: LLMResponse = await call_llm(
            prompt,
            system=SYSTEM_PROMPT,
            agent="test_generation",
            run_id=state.get("run_id"),
            **constraints,
        )
        generated = _parse_generated_tests(response.text)
        if not generated:
            # Avoid repeating the same escaped-JSON failure on a deterministic model.
            response = await call_llm(
                prompt + "\n\nReturn only a short Python pytest module.",
                system=SOURCE_PROMPT,
                agent="test_generation",
                run_id=state.get("run_id"),
                num_predict=256,
            )
            generated = _parse_source_retry(response.text)
        if not generated:
            raise ValueError("No usable pytest file in the response")
    except Exception as exc:
        # SLM timeout/failure must not lose the whole step: fall back to a
        # deterministic smoke test so the sandbox still proves importability.
        fallback = _fallback_tests(state)
        if not fallback:
            await _emit(state, "generate_tests", "failed")
            raise
        errors: list[StepError] = list(state.get("errors", []))
        errors.append(
            {
                "step": "generate_tests",
                "message": f"SLM test generation failed, using deterministic fallback: {exc}",
            }
        )
        await _emit(state, "generate_tests", "completed")
        return {
            "generated_test_files": fallback,
            "errors": errors,
        }
    await _emit(state, "generate_tests", "completed")
    return {
        "generated_test_files": generated,
        "model": response.model,
        "prompt_tokens": response.prompt_tokens,
        "completion_tokens": response.completion_tokens,
        "latency_ms": response.latency_ms,
    }


async def write_tests(state: RunState) -> dict[str, Any]:
    """Prepare generated tests as files for the sandbox copy."""
    await _emit(state, "write_tests", "running")
    sandbox_files: dict[str, str] = {}
    for file in state.get("files", []):
        sandbox_files[file["path"]] = file["content"]
    occupied = {PurePosixPath(path.replace("\\", "/")).as_posix().casefold() for path in sandbox_files}
    generated = {
        _reserve_path(PurePosixPath(path), occupied): content
        for path, content in state.get("generated_test_files", {}).items()
    }
    sandbox_files.update(generated)
    await _emit(state, "write_tests", "completed")
    return {"sandbox_files": sandbox_files, "generated_test_files": generated}


async def run_tests(state: RunState) -> dict[str, Any]:
    """Execute tests only through the policy-wrapped sandbox tool."""
    await _emit(state, "run_tests", "running")
    try:
        result = await call_tool(
            "sandbox.run_tests",
            {
                "files": state.get("sandbox_files", {}),
                "command": ["python", "-m", "pytest", "-q"],
            },
            agent="test_generation",
            run_id=state.get("run_id"),
        )
    except Exception as exc:
        await _emit(state, "run_tests", "failed")
        return {
            "test_run_output": {
                "exit_code": None,
                "passed": False,
                "stdout": "",
                "stderr": str(exc),
                "timed_out": False,
            },
            "test_errors": [{"step": "run_tests", "message": str(exc)}],
        }
    await _emit(state, "run_tests", "completed")
    return {"test_run_output": result}


def _failed_test_names(stdout: str) -> list[str]:
    """Extract bounded failing-test names from pytest short output."""
    names: list[str] = []
    for match in re.finditer(r"(?:^|\n)FAILED ([^\n]+)", stdout):
        names.append(match.group(1).strip())
    return names[:100]


async def collect_results(state: RunState) -> dict[str, Any]:
    """Convert raw sandbox output into a typed TestRunResult."""
    await _emit(state, "collect_results", "running")
    output = state.get("test_run_output", {})
    stdout = str(output.get("stdout", ""))
    stderr = str(output.get("stderr", ""))
    failed_names = _failed_test_names(stdout)
    failed_match = re.search(r"(\d+) failed", stdout)
    passed_match = re.search(r"(\d+) passed", stdout)
    generated_files = list(state.get("generated_test_files", {}).keys())
    failed = (
        int(failed_match.group(1))
        if failed_match
        else (0 if output.get("passed") else (1 if generated_files or stderr else 0))
    )
    passed = (
        int(passed_match.group(1))
        if passed_match
        else (1 if output.get("passed") and generated_files else 0)
    )

    total = passed + failed
    pass_rate = (round(passed / total * 100, 1) if total > 0 else None)
    result = TestRunResult(
        generated_test_files=generated_files,
        passed=passed,
        failed=failed,
        failing_test_names=failed_names,
        stdout=stdout,
        stderr=stderr,
        pass_rate_percent=pass_rate,
    )
    report = {
        "test_generation": result.model_dump(mode="json"),
        "prompt_version": PROMPT_VERSION,
        "model": state.get("model"),
        "prompt_tokens": state.get("prompt_tokens"),
        "completion_tokens": state.get("completion_tokens"),
        "latency_ms": state.get("latency_ms"),
    }
    await _emit(state, "collect_results", "completed")
    # Preserve earlier step errors (e.g. generate_tests fallback) instead of
    # overwriting them with only run_tests errors.
    errors: list[StepError] = list(state.get("errors", []))
    for item in state.get("test_errors", []):
        if isinstance(item, dict) and item not in errors:
            errors.append(item)
    return {
        "test_results": report,
        "errors": errors,
    }
