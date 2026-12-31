"""Approval queue routes."""

from typing import Annotated
from uuid import UUID

from fastapi import (
    APIRouter,
    BackgroundTasks,
    Depends,
    HTTPException,
    Request,
    status,
)
from redis.asyncio import Redis
from sqlalchemy.ext.asyncio import AsyncSession, async_sessionmaker

from backend.app.db import SessionLocal, get_db
from backend.app.dependencies import get_current_user
from backend.app.models import AnalysisRun, Approval, Project, User
from backend.app.redis_client import get_redis
from backend.app.schemas.approvals import ApprovalResponse
from backend.app.services import approvals as approval_service
from backend.app.services import runs as run_service

router = APIRouter(prefix="/approvals", tags=["approvals"])


@router.get("", response_model=list[ApprovalResponse])
async def list_approvals(
    session: Annotated[AsyncSession, Depends(get_db)],
    current_user: Annotated[User, Depends(get_current_user)],
) -> list[Approval]:
    """List pending approvals belonging to the authenticated user's runs."""
    return await approval_service.list_pending_approvals(session, current_user)


async def _decide(
    approval_id: UUID,
    session: AsyncSession,
    current_user: User,
    *,
    approved: bool,
    request: Request,
    background_tasks: BackgroundTasks,
    redis: Redis,
) -> Approval:
    """Apply one approval decision and translate missing/duplicate states to HTTP errors."""
    approval, decided = await approval_service.resolve_approval(
        session,
        current_user,
        approval_id,
        approved=approved,
    )
    if approval is None:
        raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail="Approval not found")
    if not decided:
        raise HTTPException(
            status_code=status.HTTP_409_CONFLICT,
            detail="Approval has already been decided",
        )
    from backend.security.audit import create_audit_logger

    await create_audit_logger().log_event(
        run_id=str(approval.run_id),
        agent=approval.agent,
        action=approval.action,
        decision=approval.status,
        status="decided",
        args={"approval_id": str(approval.id)},
    )
    await _apply_decision_side_effects(
        approval,
        session,
        approved=approved,
        request=request,
        background_tasks=background_tasks,
        redis=redis,
    )
    return approval


async def _apply_decision_side_effects(
    approval: Approval,
    session: AsyncSession,
    *,
    approved: bool,
    request: Request,
    background_tasks: BackgroundTasks,
    redis: Redis,
) -> None:
    """Resume an approval-paused run, or cancel it when the action was rejected."""
    if approval.run_id is None:
        return
    run = await session.get(AnalysisRun, approval.run_id)
    if run is None or run.status != "approval_required":
        return

    if not approved:
        from datetime import UTC, datetime

        run.finished_at = datetime.now(UTC)
        if (run.report or {}).get("engine") == "adapter":
            run.report = {
                **run.report,
                "audit_summary": await run_service._audit_summary(
                    getattr(request.app.state, "session_factory", SessionLocal), run.id
                ),
            }
        run.status = "cancelled"
        run.report = {
            **(run.report or {}),
            "approval_required": False,
            "error": "The requested sensitive action was rejected.",
        }
        await session.commit()
        await redis.set(f"run:{run.id}:status", "cancelled")
        await redis.publish(
            f"run:{run.id}:events",
            f'{{"run_id": "{run.id}", "event": "run_cancelled", "status": "cancelled"}}',
        )
        return

    project = await session.get(Project, run.project_id)
    if project is None:
        return
    session_factory = getattr(request.app.state, "session_factory", SessionLocal)
    if not isinstance(session_factory, async_sessionmaker):
        return
    background_tasks.add_task(
        run_service.resume_run,
        run.id,
        run.project_id,
        project.repo_url,
        session_factory,
        redis,
    )


@router.post("/{approval_id}/approve", response_model=ApprovalResponse)
async def approve(
    approval_id: UUID,
    request: Request,
    background_tasks: BackgroundTasks,
    session: Annotated[AsyncSession, Depends(get_db)],
    current_user: Annotated[User, Depends(get_current_user)],
    redis: Annotated[Redis, Depends(get_redis)],
) -> Approval:
    """Approve one pending sensitive action and resume its paused run."""
    return await _decide(
        approval_id,
        session,
        current_user,
        approved=True,
        request=request,
        background_tasks=background_tasks,
        redis=redis,
    )


@router.post("/{approval_id}/reject", response_model=ApprovalResponse)
async def reject(
    approval_id: UUID,
    request: Request,
    background_tasks: BackgroundTasks,
    session: Annotated[AsyncSession, Depends(get_db)],
    current_user: Annotated[User, Depends(get_current_user)],
    redis: Annotated[Redis, Depends(get_redis)],
) -> Approval:
    """Reject one pending sensitive action and cancel its paused run."""
    return await _decide(
        approval_id,
        session,
        current_user,
        approved=False,
        request=request,
        background_tasks=background_tasks,
        redis=redis,
    )
