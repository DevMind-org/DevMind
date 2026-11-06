"""Single entry points for model, tool, and workflow-event calls."""

from collections.abc import Awaitable, Callable
from pathlib import Path
from typing import Any

from backend.security.approval import ApprovalRequiredError, approval_store
from backend.security.audit import create_audit_logger
from backend.security.guardrails import (
    sanitize_prompt,
    validate_dangerous_output,
    wrap_untrusted_content as guardrail_wrap_untrusted_content,
)
from backend.security.policy import PolicyEngine
from backend.security.secrets import redact_object, redact_text
from models.serving.client import generate
from models.serving.schemas import LLMResponse

StepEventCallback = Callable[[str, str], Awaitable[None]]

_FIXTURE_ROOT = (
    Path(__file__).resolve().parents[2] / "backend" / "tests" / "fixtures" / "sample-project"
)
_MAX_FIXTURE_FILE_BYTES = 32_000


def _default_agent_name(name: str | None) -> str:
    """Use the code-analysis policy as the default when no agent is specified."""
    if name in {"load_fixture_files", "get_file_metrics"}:
        return "code_analysis"
    return "default"


async def call_llm(
    prompt: str,
    *,
    system: str | None = None,
    model: str | None = None,
    agent: str | None = None,
    **kwargs: Any,
) -> LLMResponse:
    """Call the configured local model through the shared serving client."""
    agent_name = _default_agent_name(agent)
    policy = PolicyEngine()
    policy.ensure_allowed_model(agent_name, model)

    safe_prompt, _ = sanitize_prompt(redact_text(prompt))
    safe_system, _ = sanitize_prompt(redact_text(system))
    logger = create_audit_logger()
    logger.log_event(
        run_id=None,
        agent=agent_name,
        action="llm_call",
        decision="allowed",
        status="preflight",
        args={"model": model, "prompt": redact_text(prompt), "system": redact_text(system)},
    )

    response = await generate(safe_prompt or prompt, system=safe_system, model=model, temperature=0, **kwargs)
    sanitized_response_text = redact_text(response.text)
    validate_dangerous_output(sanitized_response_text)
    safe_response = response.model_copy(update={"text": sanitized_response_text})
    logger.log_event(
        run_id=None,
        agent=agent_name,
        action="llm_call",
        decision="allowed",
        status="completed",
        args={"model": model},
        result={"model": safe_response.model, "text": safe_response.text[:200]},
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
) -> Any:
    """Call a tool only if it is explicitly allow-listed and not blocked by policy."""
    agent_name = _default_agent_name(name) if agent is None else agent
    policy = PolicyEngine()
    if not policy.allow_tool(agent_name, name):
        logger = create_audit_logger()
        logger.log_event(
            run_id=None,
            agent=agent_name,
            action="tool_call",
            decision="denied",
            status="blocked",
            args={"tool": name, "arguments": redact_object(arguments or {})},
            result={"reason": "tool_not_allowlisted"},
        )
        raise PermissionError(f"Tool is not allow-listed: {name}")
    if policy.require_approval(agent_name, name):
        request = approval_store.create(action=name, agent=agent_name, arguments=redact_object(arguments or {}))
        logger = create_audit_logger()
        logger.log_event(
            run_id=None,
            agent=agent_name,
            action="tool_call",
            decision="approval_required",
            status="pending_approval",
            args={"tool": name, "arguments": redact_object(arguments or {})},
            result={"approval_id": request.request_id},
        )
        raise ApprovalRequiredError(f"Approval required for tool '{name}' ({request.request_id})")

    tool_arguments = redact_object(arguments or {})
    logger = create_audit_logger()
    logger.log_event(
        run_id=None,
        agent=agent_name,
        action="tool_call",
        decision="allowed",
        status="preflight",
        args={"tool": name, "arguments": tool_arguments},
    )

    if name == "load_fixture_files":
        if tool_arguments:
            raise ValueError("load_fixture_files does not accept arguments")
        result = _load_fixture_files()
    elif name == "get_file_metrics":
        files = tool_arguments.get("files")
        if not isinstance(files, list) or not all(
            isinstance(file, dict)
            and isinstance(file.get("path"), str)
            and isinstance(file.get("content"), str)
            for file in files
        ):
            raise ValueError("get_file_metrics requires a list of source files")
        result = {
            "file_count": len(files),
            "line_count": sum(len(file["content"].splitlines()) for file in files),
        }
    else:
        raise ValueError(f"Tool is not allow-listed: {name}")

    safe_result = redact_object(result)
    if isinstance(safe_result, str):
        validate_dangerous_output(safe_result)
    logger.log_event(
        run_id=None,
        agent=agent_name,
        action="tool_call",
        decision="allowed",
        status="completed",
        args={"tool": name},
        result=safe_result,
    )
    return safe_result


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
