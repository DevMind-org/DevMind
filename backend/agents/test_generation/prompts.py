"""Versioned prompts for test generation."""

from backend.agents.runtime import wrap_untrusted_content
from backend.agents.state import FileRef

PROMPT_VERSION = "test-generation-v2"

_INSTRUCTIONS = (
    "Write one short pytest module named test_regression.py with up to two focused tests. "
    "Import functions from the project. Use simple, inert inputs. "
    "Base expectations on the supplied code and any explicit requirements. "
    "For expected exceptions, import pytest and use pytest.raises with the specific exception. "
    "Do not invent return values or undocumented behavior. "
    "Do not repeat the source or run external commands. "
    "Keep the entire test module under 20 lines. "
)
SOURCE_PROMPT = _INSTRUCTIONS + "Output only executable Python source. Omit Markdown and JSON."
SYSTEM_PROMPT = (
    _INSTRUCTIONS + "Return only a JSON object with a "
    "generated_tests object mapping the file name to its Python source string."
)


def build_test_generation_prompt(files: list[FileRef], targets: list[str]) -> str:
    """Build a prompt whose repository content is clearly marked untrusted."""
    sections = [
        "Generate pytest tests for these target files.",
        f"Targets: {targets}",
    ]
    for file in files:
        if file["path"] in targets:
            sections.extend(
                [
                    f"File: {file['path']}",
                    wrap_untrusted_content(file["content"]),
                ]
            )
    return "\n\n".join(sections)
