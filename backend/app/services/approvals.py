"""Approval persistence and ownership checks."""

from datetime import UTC, datetime
from uuid import UUID

from sqlalchemy import select, update
from sqlalchemy.ext.asyncio import AsyncSession

from backend.app.models import AnalysisRun, Approval, Project, User


def _owned_approval_query(owner: User):
    """Build a query restricted to approvals of runs owned by the caller."""
    return (
        select(Approval)
        .join(AnalysisRun, Approval.run_id == AnalysisRun.id)
        .join(Project, AnalysisRun.project_id == Project.id)
        .where(Project.owner_id == owner.id)
    )


async def list_pending_approvals(session: AsyncSession, owner: User) -> list[Approval]:
    """Return pending approvals for the caller's runs."""
    result = await session.scalars(
        _owned_approval_query(owner)
        .where(Approval.status == "pending")
        .order_by(Approval.created_at.desc())
    )
    return list(result.all())


async def resolve_approval(
    session: AsyncSession,
    owner: User,
    approval_id: UUID,
    *,
    approved: bool,
) -> tuple[Approval | None, bool]:
    """Approve or reject one owned approval and report whether it was still pending."""
    approval = await session.scalar(_owned_approval_query(owner).where(Approval.id == approval_id))
    if approval is None or approval.status != "pending":
        return approval, False

    if approval.action == "release.preview":
        run = await session.get(AnalysisRun, approval.run_id, with_for_update=True)
        if (
            not run
            or run.status != "approval_required"
            or (run.report or {}).get("approval_id") != str(approval.id)
        ):
            return approval, False
    claimed = await session.scalar(
        update(Approval)
        .where(Approval.id == approval.id, Approval.status == "pending")
        .values(
            status="approved" if approved else "rejected",
            decided_by=owner.id,
            decided_at=datetime.now(UTC),
        )
        .returning(Approval.id)
    )
    if claimed is None:
        return approval, False
    await session.commit()
    await session.refresh(approval)
    return approval, True
