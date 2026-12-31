"""Single entry points for model, tool, and workflow-event calls."""

from collections.abc import Awaitable, Callable
import json
import hashlib
import time
from contextvars import ContextVar
from pathlib import Path
from typing import Any

from backend.agents.prompt_options import apply_focus
from backend.security.approval import (
    ApprovalRequiredError,
    consume_approved_request,
    create_approval_request,
)
from backend.security.audit import create_audit_logger
from backend.security.guardrails import (
    sanitize_prompt,
    validate_dangerous_output,
    wrap_untrusted_content as guardrail_wrap_untrusted_content,
)
from backend.security.policy import PolicyEngine
from backend.security.secrets import redact_object, redact_text
from models.serving.client import generate
from models.serving.model_config import DEFAULT_MODEL
from models.serving.schemas import LLMResponse

usage_log: ContextVar[list | None] = ContextVar("usage_log", default=None)

StepEventCallback = Callable[[str, str], Awaitable[None]]

_EVENT_CALLBACKS: dict[str, StepEventCallback] = {}
_CANCEL_CHECKS: dict[str, Callable[[], Awaitable[bool]]] = {}


class RunCancelledError(Exception):
    """Raised between pipeline steps when the owner cancelled the run."""


def register_event_callback(run_id: str | None, callback: StepEventCallback) -> None:
    """Bind a step callback to a run without putting callables in checkpointed state."""
    if run_id:
        _EVENT_CALLBACKS[str(run_id)] = callback


def clear_event_callback(run_id: str | None) -> None:
    """Remove a run callback after execution."""
    if run_id:
        _EVENT_CALLBACKS.pop(str(run_id), None)
        _CANCEL_CHECKS.pop(str(run_id), None)


def get_event_callback(run_id: str | None) -> StepEventCallback | None:
    """Return the callback bound to a run, if any."""
    return _EVENT_CALLBACKS.get(str(run_id)) if run_id else None


def register_cancel_check(run_id: str | None, check: Callable[[], Awaitable[bool]]) -> None:
    """Bind an async cancellation check to a run."""
    if run_id:
        _CANCEL_CHECKS[str(run_id)] = check


async def raise_if_cancelled(run_id: str | None) -> None:
    """Abort the pipeline when the cancellation flag is set."""
    check = _CANCEL_CHECKS.get(str(run_id)) if run_id else None
    if check is not None and await check():
        raise RunCancelledError("Run was cancelled by its owner")


_FIXTURE_ROOT = (
    Path(__file__).resolve().parents[2] / "backend" / "tests" / "fixtures" / "sample-project"
)
_MAX_FIXTURE_FILE_BYTES = 32_000


def _default_agent_name(name: str | None) -> str:
    """Return the explicit agent name or the deny-by-default policy name."""
    return name or "default"


async def call_llm(
    prompt: str,
    *,
    system: str | None = None,
    model: str | None = None,
    agent: str | None = None,
    run_id: str | None = None,
    **kwargs: Any,
) -> LLMResponse:
    """Call the configured local model through the shared serving client."""
    agent_name = _default_agent_name(agent)
    model = model or DEFAULT_MODEL
    policy = PolicyEngine()
    policy.ensure_allowed_model(agent_name, model)

    prompt = apply_focus(prompt)
    safe_prompt, signals = sanitize_prompt(redact_text(prompt))
    safe_system, _ = sanitize_prompt(redact_text(system))
    logger = create_audit_logger()
    started = time.perf_counter()
    calls = usage_log.get()
    trace = {
        "agent": agent_name,
        "step": agent_name,
        "model": model,
        "input_sha256": hashlib.sha256(json.dumps([safe_system, safe_prompt]).encode()).hexdigest(),
        "prompt_tokens": None,
        "completion_tokens": None,
        "latency_ms": None,
        "status": "blocked" if signals else "failed",
    }
    if calls is not None:
        trace["attempt"] = len(calls) + 1
        calls.append(trace)
    if signals:
        await logger.log_event(
            run_id=run_id,
            agent=agent_name,
            action="llm_call",
            decision="denied",
            status="blocked",
            args={"model": model},
            result={"signals": len(signals)},
        )
        raise PermissionError("Input guard refused suspected instructions")
    await logger.log_event(
        run_id=run_id,
        agent=agent_name,
        action="llm_call",
        decision="allowed",
        status="preflight",
        args={"model": model, "prompt_chars": len(prompt)},
    )

    try:
        response = await generate(
            safe_prompt or prompt,
            system=safe_system,
            model=model,
            temperature=0,
            **kwargs,
        )
        trace.update(
            prompt_tokens=response.prompt_tokens,
            completion_tokens=response.completion_tokens,
            latency_ms=response.latency_ms,
        )
        sanitized_response_text = redact_text(response.text)
        validate_dangerous_output(sanitized_response_text)
        safe_response = response.model_copy(update={"text": sanitized_response_text})
        trace["status"] = "completed"
    except Exception as exc:
        trace["latency_ms"] = round((time.perf_counter() - started) * 1000)
        await logger.log_event(
            run_id=run_id,
            agent=agent_name,
            action="llm_call",
            decision="allowed",
            status="failed",
            args={"model": model},
            result={"error": redact_text(str(exc))},
        )
        raise
    await logger.log_event(
        run_id=run_id,
        agent=agent_name,
        action="llm_call",
        decision="allowed",
        status="completed",
        args={"model": model},
        result={
            "model": safe_response.model,
            "prompt_tokens": safe_response.prompt_tokens,
            "completion_tokens": safe_response.completion_tokens,
            "latency_ms": safe_response.latency_ms,
        },
    )
    return safe_response


def wrap_untrusted_content(content: str) -> str:
    """Delimit repository content before embedding it in a model prompt."""
    return guardrail_wrap_untrusted_content(content)


async def call_tool(
    name: str,
    arguments: dict[str, Any] | None = None,
    *,
    agent: str | None = None,
    run_id: str | None = None,
) -> Any:
    """Call a tool only if it is explicitly allow-listed and not blocked by policy."""
    agent_name = agent or ("code_analysis" if name == "load_fixture_files" else "default")
    policy = PolicyEngine()
    if not policy.allow_tool(agent_name, name):
        logger = create_audit_logger()
        await logger.log_event(
            run_id=run_id,
            agent=agent_name,
            action="tool_call",
            decision="denied",
            status="blocked",
            args={"tool": name, "arguments": redact_object(arguments or {})},
            result={"reason": "tool_not_allowlisted"},
        )
        raise PermissionError(f"Tool is not allow-listed: {name}")
    if policy.require_approval(agent_name, name):
        approved = await consume_approved_request(
            action=name, run_id=run_id, agent=agent_name, payload=redact_object(arguments or {})
        )
        if approved is None:
            request = await create_approval_request(
                action=name,
                agent=agent_name,
                payload=redact_object(arguments or {}),
                run_id=run_id,
            )
            logger = create_audit_logger()
            await logger.log_event(
                run_id=run_id,
                agent=agent_name,
                action="tool_call",
                decision="approval_required",
                status="pending_approval",
                args={"tool": name, "arguments": redact_object(arguments or {})},
                result={"approval_id": request.request_id},
            )
            raise ApprovalRequiredError(
                f"Approval required for tool '{name}' ({request.request_id})",
                request_id=request.request_id,
            )

    # Semgrep must scan the files as-is: redacting assignment lines
    # (e.g. SECRET_KEY = "...") before the scan would destroy the very
    # patterns it is meant to detect. Audit/preflight still log redacted args.
    _scan_raw_args = name in {"semgrep.scan_files", "sandbox.run_tests"}
    tool_arguments = (arguments or {}) if _scan_raw_args else redact_object(arguments or {})
    logger = create_audit_logger()
    await logger.log_event(
        run_id=run_id,
        agent=agent_name,
        action="tool_call",
        decision="allowed",
        status="preflight",
        args={"tool": name, "keys": sorted(arguments or {})},
    )

    try:
        if name == "load_fixture_files":
            if tool_arguments:
                raise ValueError("load_fixture_files does not accept arguments")
            result = _load_fixture_files()
        elif "." in name:
            if name == "sandbox.run_tests":
                from asyncio import to_thread
                from backend.security.sandbox import run_in_sandbox

                files = tool_arguments.get("files")
                command = tool_arguments.get("command")
                timeout = tool_arguments.get("timeout")
                if not isinstance(files, dict) or not isinstance(command, list):
                    raise ValueError("sandbox.run_tests requires files and a command")
                result = await to_thread(
                    run_in_sandbox,
                    files,
                    command,
                    timeout if isinstance(timeout, int) else None,
                )
            else:
                server, tool = name.split(".", 1)
                from backend.mcp.client import get_mcp_manager

                result = await get_mcp_manager().invoke(
                    server,
                    tool,
                    tool_arguments,
                    agent=agent_name,
                    run_id=run_id,
                )
        else:
            raise ValueError(f"Tool is not allow-listed: {name}")
    except Exception as exc:
        await logger.log_event(
            run_id=run_id,
            agent=agent_name,
            action="tool_call",
            decision="allowed",
            status="failed",
            args={"tool": name},
            result={"error": redact_text(str(exc))},
        )
        raise

    safe_result = redact_object(result)
    # Fixture files are internal state that later feeds the Semgrep scan;
    # redacting them here would erase secret-assignment lines before
    # detection. Audit below still uses the redacted copy. LLM prompts
    # are redacted separately in call_llm.
    return_result = result if name == "load_fixture_files" else safe_result
    audit_result = _bounded_audit_result(safe_result)
    await logger.log_event(
        run_id=run_id,
        agent=agent_name,
        action="tool_call",
        decision="allowed",
        status="completed",
        args={"tool": name},
        result=audit_result,
    )
    return return_result


def _bounded_audit_result(result: Any, max_chars: int = 20_000) -> Any:
    """Keep MCP payloads out of audit logs while preserving a useful preview."""
    try:
        serialized = json.dumps(result, ensure_ascii=True, default=str)
    except (TypeError, ValueError):
        return {"truncated": True, "preview": "[unserializable result]"}
    if len(serialized) <= max_chars:
        return result
    return {"truncated": True, "preview": serialized[:max_chars]}


def _load_fixture_files() -> list[dict[str, str]]:
    """Load bounded Python files from the fixed, local sample project."""
    if not _FIXTURE_ROOT.is_dir():
        raise FileNotFoundError("The sample-project fixture directory does not exist")

    files: list[dict[str, str]] = []
    for path in sorted(_FIXTURE_ROOT.rglob("*.py")):
        if path.is_symlink() or not path.is_file():
            continue
        if path.stat().st_size > _MAX_FIXTURE_FILE_BYTES:
            raise ValueError(f"Fixture file is too large: {path.name}")
        files.append(
            {
                "path": path.relative_to(_FIXTURE_ROOT).as_posix(),
                "content": path.read_text(encoding="utf-8"),
            }
        )
    if not files:
        raise FileNotFoundError("The sample-project fixture contains no Python files")
    return files


async def emit_step_event(
    callback: StepEventCallback | None,
    step: str,
    status: str,
) -> None:
    """Publish a workflow step event when a run callback is configured."""
    if callback is not None:
        await callback(step, status)
