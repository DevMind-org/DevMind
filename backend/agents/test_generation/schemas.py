"""Typed outputs for the test-generation agent."""

from pydantic import BaseModel, Field


class TestGenerationPayload(BaseModel):
    """Model output contract for generated pytest files."""

    generated_tests: dict[str, str] = Field(default_factory=dict)


class TestRunResult(BaseModel):
    """A bounded summary of generated tests executed in the sandbox."""

    generated_test_files: list[str] = Field(default_factory=list)
    passed: int = 0
    failed: int = 0
    failing_test_names: list[str] = Field(default_factory=list)
    stdout: str = ""
    stderr: str = ""
    coverage_percent: float | None = None


def empty_test_run_result() -> TestRunResult:
    """Return a valid result when generation or execution fails."""
    return TestRunResult()
