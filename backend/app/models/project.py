"""Project database model."""

from datetime import datetime
from uuid import UUID, uuid4

from sqlalchemy import JSON, DateTime, ForeignKey, String, Uuid, func
from sqlalchemy.orm import Mapped, mapped_column, relationship

from backend.app.models.base import Base


class Project(Base):
    """A repository registered by a user."""

    __tablename__ = "projects"

    id: Mapped[UUID] = mapped_column(Uuid(as_uuid=True), primary_key=True, default=uuid4)
    owner_id: Mapped[UUID] = mapped_column(
        Uuid(as_uuid=True),
        ForeignKey("users.id", ondelete="CASCADE"),
        nullable=False,
        index=True,
    )
    name: Mapped[str] = mapped_column(String(150), nullable=False)
    repo_url: Mapped[str | None] = mapped_column(String(2048), nullable=True)
    created_at: Mapped[datetime] = mapped_column(
        DateTime(timezone=True),
        server_default=func.now(),
        nullable=False,
    )
    local_source: Mapped["LocalSource | None"] = relationship(
        lazy="selectin", cascade="all, delete-orphan", single_parent=True
    )

    @property
    def local_paths(self) -> list[str] | None:
        return self.local_source.paths if self.local_source else None


class LocalSource(Base):
    """A project-owned snapshot. Project lists load the manifest only."""

    __tablename__ = "local_sources"

    project_id: Mapped[UUID] = mapped_column(
        Uuid(as_uuid=True), ForeignKey("projects.id", ondelete="CASCADE"), primary_key=True
    )
    paths: Mapped[list[str]] = mapped_column(JSON, nullable=False)
    files: Mapped[dict[str, str]] = mapped_column(JSON, nullable=False, deferred=True)
