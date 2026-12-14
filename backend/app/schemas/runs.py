"""Analysis run request and response schemas."""

from datetime import datetime
from typing import Literal
from uuid import UUID

from pydantic import BaseModel, ConfigDict


class AnalysisRunCreate(BaseModel):
    """Request to start an analysis for an owned project."""

    project_id: UUID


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
