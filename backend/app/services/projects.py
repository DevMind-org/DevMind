"""Project persistence operations."""

from uuid import UUID

from sqlalchemy import select
from sqlalchemy.ext.asyncio import AsyncSession

from backend.app.models import Project, User
from backend.app.schemas.projects import ProjectCreate


async def create_project(
    session: AsyncSession,
    owner: User,
    project_data: ProjectCreate,
) -> Project:
    """Create a project owned by the authenticated user."""
    project = Project(
        owner_id=owner.id,
        name=project_data.name,
        repo_url=str(project_data.repo_url) if project_data.repo_url else None,
    )
    session.add(project)
    await session.commit()
    await session.refresh(project)
    return project


async def list_projects(session: AsyncSession, owner: User) -> list[Project]:
    """List projects owned by the authenticated user."""
    result = await session.scalars(
        select(Project).where(Project.owner_id == owner.id).order_by(Project.created_at.desc())
    )
    return list(result.all())


async def get_project(
    session: AsyncSession,
    owner: User,
    project_id: UUID,
) -> Project | None:
    """Get a project only when it belongs to the authenticated user."""
    return await session.scalar(
        select(Project).where(Project.id == project_id, Project.owner_id == owner.id)
    )
