"""Audit log routes."""

from typing import Annotated
from uuid import UUID

from fastapi import APIRouter, Depends, Query
from sqlalchemy.ext.asyncio import AsyncSession

from backend.app.db import get_db
from backend.app.dependencies import get_current_user
from backend.app.models import AuditLog, User
from backend.app.schemas.audit import AuditLogResponse
from backend.app.services import audit as audit_service

router = APIRouter(prefix="/audit", tags=["audit"])


@router.get("", response_model=list[AuditLogResponse])
async def list_audit_events(
    session: Annotated[AsyncSession, Depends(get_db)],
    current_user: Annotated[User, Depends(get_current_user)],
    run_id: Annotated[UUID | None, Query()] = None,
    limit: Annotated[int, Query(ge=1, le=1000)] = 200,
) -> list[AuditLog]:
    """List recent audit events for the authenticated user's runs."""
    return await audit_service.list_audit_logs(
        session,
        current_user,
        run_id=run_id,
        limit=limit,
    )
