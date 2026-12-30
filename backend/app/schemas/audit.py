"""Audit log response schemas."""

from datetime import datetime
from typing import Any
from uuid import UUID

from pydantic import BaseModel, ConfigDict


class AuditLogResponse(BaseModel):
    """Public view of one persisted audit event."""

    model_config = ConfigDict(from_attributes=True)

    id: UUID
    run_id: UUID | None
    agent: str
    action: str
    args_redacted: dict[str, Any]
    decision: str
    status: str
    created_at: datetime
