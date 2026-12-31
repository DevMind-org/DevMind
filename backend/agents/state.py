"""Shared typed state for agent workflows."""

from collections.abc import Awaitable, Callable
from typing import Any, TypedDict

from backend.agents.code_analysis.schemas import CodeAnalysisResult
from backend.agents.debug.schemas import FixSuggestion
from backend.agents.devops.schemas import DevOpsResult
from backend.agents.documentation.schemas import DocumentationResult
from backend.agents.review.schemas import ReviewResult

StepEventCallback = Callable[[str, str], Awaitable[None]]


class FileRef(TypedDict):
    """A source file loaded for analysis."""

    path: str
    content: str


class StepError(TypedDict):
    """A non-fatal error recorded during a workflow."""

    step: str
    message: str


class RunState(TypedDict, total=False):
    """Shared data passed between workflow nodes."""

    run_id: str
    project_id: str
    repo_url: str | None
    local_files: dict[str,str]
    files: list[FileRef]
    file_metrics: dict[str, int]
    github_data: dict[str, Any] | None
    sonarqube_data: dict[str, Any] | None
    source: str
    source_fallback_reason: str | None
    analysis: CodeAnalysisResult
    raw_analysis: str
    semgrep_findings: list[dict[str, Any]]
    semgrep_data: dict[str, Any] | None
    review: ReviewResult
    raw_review: str
    review_report: dict[str, Any] | None
    fixes: list[FixSuggestion]
    debug_attempts: int
    debug_report: dict[str, Any] | None
    devops: DevOpsResult
    devops_report: dict[str, Any] | None
    documentation: DocumentationResult
    documentation_report: dict[str, Any] | None
    quality_gate: dict[str, Any] | None
    step_usage: list[dict[str, Any]]
    fatal_error: dict[str, str] | None
    approval_required: bool
    approval_id: str | None
    verify_error: bool
    model: str
    prompt_tokens: int
    completion_tokens: int
    latency_ms: int
    test_results: dict[str, Any] | None
    test_targets: list[str]
    generated_test_files: dict[str, str]
    sandbox_files: dict[str, str]
    test_run_output: dict[str, Any]
    test_errors: list[StepError]
    issues: list[dict[str, Any]]
    final_report: dict[str, Any] | None
    errors: list[StepError]
    event_callback: StepEventCallback
