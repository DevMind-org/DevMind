"""Analysis run request and response schemas."""

from datetime import datetime
from typing import Literal
from uuid import UUID

from pydantic import BaseModel, ConfigDict


TargetAgent = Literal[
    "code_analysis",
    "review",
    "test_generation",
    "debug",
    "quality",
    "devops",
    "documentation",
]


class AnalysisRunCreate(BaseModel):
    """Request to start an analysis for an owned project."""

    project_id: UUID
    target_agent: TargetAgent | None = None


class AnalysisRunResponse(BaseModel):
    """Public status and structured result for an analysis run."""

    model_config = ConfigDict(from_attributes=True)

    id: UUID
    project_id: UUID
    status: Literal[
        "pending",
        "running",
        "completed",
        "failed",
        "approval_required",
        "cancelled",
    ]
    report: dict[str, object] | None
    created_at: datetime
    finished_at: datetime | None


class AgentStepResponse(BaseModel):
    """Public persisted lifecycle of one pipeline step."""

    model_config = ConfigDict(from_attributes=True)

    id: UUID
    run_id: UUID
    agent: str
    status: str
    model: str | None
    prompt_version: str | None
    prompt_tokens: int | None
    completion_tokens: int | None
    latency_ms: int | None
    started_at: datetime | None
    finished_at: datetime | None
    created_at: datetime
