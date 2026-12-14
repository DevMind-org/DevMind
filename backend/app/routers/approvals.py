"""Approval queue routes."""

from typing import Annotated
from uuid import UUID

from fastapi import APIRouter, Depends, HTTPException, status
from sqlalchemy.ext.asyncio import AsyncSession

from backend.app.db import get_db
from backend.app.dependencies import get_current_user
from backend.app.models import Approval, User
from backend.app.schemas.approvals import ApprovalResponse
from backend.app.services import approvals as approval_service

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
    return approval


@router.post("/{approval_id}/approve", response_model=ApprovalResponse)
async def approve(
    approval_id: UUID,
    session: Annotated[AsyncSession, Depends(get_db)],
    current_user: Annotated[User, Depends(get_current_user)],
) -> Approval:
    """Approve one pending sensitive action."""
    return await _decide(approval_id, session, current_user, approved=True)


@router.post("/{approval_id}/reject", response_model=ApprovalResponse)
async def reject(
    approval_id: UUID,
    session: Annotated[AsyncSession, Depends(get_db)],
    current_user: Annotated[User, Depends(get_current_user)],
) -> Approval:
    """Reject one pending sensitive action."""
    return await _decide(approval_id, session, current_user, approved=False)
