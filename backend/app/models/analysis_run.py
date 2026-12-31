"""Analysis run database model."""

from datetime import datetime
from typing import Any
from uuid import UUID, uuid4

from sqlalchemy import DateTime, ForeignKey, JSON, String, Uuid, func
from sqlalchemy.orm import Mapped, mapped_column

from backend.app.models.base import Base


class AnalysisRun(Base):
    """A workflow execution associated with a project."""

    __tablename__ = "analysis_runs"

    id: Mapped[UUID] = mapped_column(Uuid(as_uuid=True), primary_key=True, default=uuid4)
    project_id: Mapped[UUID] = mapped_column(
        Uuid(as_uuid=True),
        ForeignKey("projects.id", ondelete="CASCADE"),
        nullable=False,
        index=True,
    )
    status: Mapped[str] = mapped_column(String(32), default="pending", nullable=False)
    options: Mapped[dict[str, Any]] = mapped_column(JSON, default=dict, nullable=False)
    report: Mapped[dict[str, Any] | None] = mapped_column(JSON, nullable=True)
    created_at: Mapped[datetime] = mapped_column(
        DateTime(timezone=True),
        server_default=func.now(),
        nullable=False,
    )
    finished_at: Mapped[datetime | None] = mapped_column(DateTime(timezone=True), nullable=True)

    @property
    def target_agent(self) -> str | None:
        invocation = (self.report or {}).get("invocation") or {}
        return (self.options or {}).get("target_agent") or invocation.get("agent")

    @property
    def adapter_key(self) -> str | None:
        return ((self.options or {}).get("adapter_task") or {}).get("key")

    @property
    def prompt_option(self) -> str:
        invocation = (self.report or {}).get("invocation") or {}
        return (self.options or {}).get("prompt_option") or invocation.get("prompt", "default")

    @property
    def source_run_ids(self) -> dict[str, str]:
        return (self.options or {}).get("source_run_ids", {})
