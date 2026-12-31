"""Typed final report shared by the orchestrator and the API."""

from datetime import datetime
from typing import Any, Literal

from pydantic import BaseModel, ConfigDict, Field


class StepUsage(BaseModel):
    """Token and latency accounting for one pipeline step."""

    model_config = ConfigDict(extra='allow')
    step: str
    agent: str
    model: str | None = None
    prompt_version: str | None = None
    prompt_tokens: int | None = None
    completion_tokens: int | None = None
    latency_ms: int | None = None


class FinalReport(BaseModel):
    """Complete result of one orchestrated analysis run."""

    model_config = ConfigDict(extra="allow")

    run_id: str
    project_id: str
    status: Literal["completed", "partial", "failed"] = "completed"
    summary: str = ""
    analysis: dict[str, Any] = Field(default_factory=dict)
    findings: list[dict[str, Any]] = Field(default_factory=list)
    review: dict[str, Any] = Field(default_factory=dict)
    tests: dict[str, Any] = Field(default_factory=dict)
    fixes: dict[str, Any] = Field(default_factory=dict)
    quality_gate: dict[str, Any] = Field(default_factory=dict)
    devops: dict[str, Any] = Field(default_factory=dict)
    documentation: dict[str, Any] = Field(default_factory=dict)
    audit_summary: dict[str, Any] = Field(default_factory=dict)
    step_usage: list[StepUsage] = Field(default_factory=list)
    errors: list[dict[str, Any]] = Field(default_factory=list)
    generated_at: datetime


def empty_report(run_id: str, project_id: str, *, status: str = "failed") -> FinalReport:
    """Return a valid partial report when nothing else can be assembled."""
    return FinalReport(
        run_id=run_id,
        project_id=project_id,
        status=status,
        summary="No pipeline result was produced.",
        generated_at=datetime.now(),
    )
