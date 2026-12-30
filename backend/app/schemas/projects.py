"""Project request and response schemas."""

from datetime import datetime
from uuid import UUID

from pydantic import AnyHttpUrl, BaseModel, ConfigDict, Field


class ProjectCreate(BaseModel):
    """Project creation payload."""

    name: str = Field(min_length=1, max_length=150)
    repo_url: AnyHttpUrl | None = None


class ProjectResponse(BaseModel):
    """Public project data."""

    model_config = ConfigDict(from_attributes=True)

    id: UUID
    name: str
    repo_url: str | None
    created_at: datetime
