"""Analysis run request and response schemas."""

from datetime import datetime
from typing import Literal
from uuid import UUID

from pydantic import BaseModel, ConfigDict, model_validator

from backend.agents.prompt_options import OPTIONS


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
    context_run_id: UUID | None = None
    prompt_option: str = "default"

    @model_validator(mode="after")
    def supported_option(self):
        if self.target_agent:
            if self.prompt_option not in OPTIONS[self.target_agent]:
                raise ValueError("Unknown prompt option for this agent")
        elif self.prompt_option != "default" or self.context_run_id:
            raise ValueError("Select an agent for a manual run")
        return self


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
