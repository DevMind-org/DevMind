"""Audit log queries scoped to the authenticated user."""

from uuid import UUID

from sqlalchemy import select
from sqlalchemy.ext.asyncio import AsyncSession

from backend.app.models import AnalysisRun, AuditLog, Project, User


async def list_audit_logs(
    session: AsyncSession,
    owner: User,
    *,
    run_id: UUID | None = None,
    limit: int = 200,
) -> list[AuditLog]:
    """Return recent audit events for runs owned by the caller."""
    query = (
        select(AuditLog)
        .join(AnalysisRun, AuditLog.run_id == AnalysisRun.id)
        .join(Project, AnalysisRun.project_id == Project.id)
        .where(Project.owner_id == owner.id)
        .order_by(AuditLog.created_at.desc())
        .limit(min(max(limit, 1), 1000))
    )
    if run_id is not None:
        query = query.where(AuditLog.run_id == run_id)
    result = await session.scalars(query)
    return list(result.all())
