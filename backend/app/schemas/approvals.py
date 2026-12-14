"""Approval request and response schemas."""

from datetime import datetime
from typing import Any
from uuid import UUID

from pydantic import BaseModel, ConfigDict


class ApprovalResponse(BaseModel):
    """Public view of one pending or decided approval."""

    model_config = ConfigDict(from_attributes=True)

    id: UUID
    run_id: UUID | None
    action: str
    agent: str
    payload: dict[str, Any]
    status: str
    decided_by: UUID | None
    created_at: datetime
    decided_at: datetime | None
