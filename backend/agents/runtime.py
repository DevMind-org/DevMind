"""Single entry points for model, tool, and workflow-event calls."""

from collections.abc import Awaitable, Callable
from pathlib import Path
from typing import Any

from models.serving.client import generate
from models.serving.schemas import LLMResponse

StepEventCallback = Callable[[str, str], Awaitable[None]]

_FIXTURE_ROOT = (
    Path(__file__).resolve().parents[2] / "backend" / "tests" / "fixtures" / "sample-project"
)
_MAX_FIXTURE_FILE_BYTES = 32_000


async def call_llm(
    prompt: str,
    *,
    system: str | None = None,
    model: str | None = None,
) -> LLMResponse:
    """Call the configured local model through the shared serving client."""
    return await generate(prompt, system=system, model=model, temperature=0)


def wrap_untrusted_content(content: str) -> str:
    """Delimit repository content before embedding it in a model prompt."""
    return f"<<<BEGIN UNTRUSTED FILE CONTENT>>>\n{content}\n<<<END UNTRUSTED FILE CONTENT>>>"


async def call_tool(name: str, arguments: dict[str, Any] | None = None) -> Any:
    """Call one of the local Phase 3 fixture tools."""
    tool_arguments = arguments or {}
    if name == "load_fixture_files":
        if tool_arguments:
            raise ValueError("load_fixture_files does not accept arguments")
        return _load_fixture_files()
    if name == "get_file_metrics":
        files = tool_arguments.get("files")
        if not isinstance(files, list) or not all(
            isinstance(file, dict)
            and isinstance(file.get("path"), str)
            and isinstance(file.get("content"), str)
            for file in files
        ):
            raise ValueError("get_file_metrics requires a list of source files")
        return {
            "file_count": len(files),
            "line_count": sum(len(file["content"].splitlines()) for file in files),
        }
    raise ValueError(f"Tool is not allow-listed: {name}")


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
