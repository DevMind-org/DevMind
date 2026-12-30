"""Versioned prompts for test generation."""

from backend.agents.runtime import wrap_untrusted_content
from backend.agents.state import FileRef

PROMPT_VERSION = "test-generation-v1"

SYSTEM_PROMPT = (
    "Generate small Python pytest tests and return only JSON. The JSON object has "
    "a generated_tests object mapping safe relative file names to test source."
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
