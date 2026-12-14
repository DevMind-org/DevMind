"""Analysis run routes."""

from typing import Annotated
from datetime import UTC, datetime
import json
from uuid import UUID

from fastapi import APIRouter, BackgroundTasks, Depends, HTTPException, Request, status
from fastapi.responses import PlainTextResponse
from redis.asyncio import Redis
from sqlalchemy.ext.asyncio import AsyncSession, async_sessionmaker

from backend.agents.report.nodes import render_markdown
from backend.agents.report.schemas import FinalReport
from backend.app.db import SessionLocal, get_db
from backend.app.dependencies import get_current_user
from backend.app.models import AnalysisRun, Project, User
from backend.app.redis_client import get_redis
from backend.app.schemas.runs import AnalysisRunCreate, AnalysisRunResponse
from backend.app.services import runs as run_service

router = APIRouter(prefix="/runs", tags=["runs"])


@router.post(
    "",
    response_model=AnalysisRunResponse,
    status_code=status.HTTP_202_ACCEPTED,
)
async def create_analysis_run(
    request_data: AnalysisRunCreate,
    background_tasks: BackgroundTasks,
    request: Request,
    session: Annotated[AsyncSession, Depends(get_db)],
    current_user: Annotated[User, Depends(get_current_user)],
    redis: Annotated[Redis, Depends(get_redis)],
) -> AnalysisRun:
    """Create an analysis run and schedule its graph outside the request handler."""
    run = await run_service.create_run(session, current_user, request_data.project_id)
    if run is None:
        raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail="Project not found")

    project = await session.get(Project, run.project_id)
    if project is None:
        raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail="Project not found")

    session_factory = getattr(request.app.state, "session_factory", SessionLocal)
    if not isinstance(session_factory, async_sessionmaker):
        raise RuntimeError("Application database session factory is invalid")
    background_tasks.add_task(
        run_service.execute_run,
        run.id,
        run.project_id,
        project.repo_url,
        session_factory,
        redis,
    )
    await redis.set(f"run:{run.id}:status", "pending")
    return run


@router.get("/{run_id}", response_model=AnalysisRunResponse)
async def read_analysis_run(
    run_id: UUID,
    session: Annotated[AsyncSession, Depends(get_db)],
    current_user: Annotated[User, Depends(get_current_user)],
) -> AnalysisRun:
    """Return status and structured result for an owned analysis run."""
    run = await run_service.get_run(session, current_user, run_id)
    if run is None:
        raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail="Run not found")
    return run


@router.get("/{run_id}/report", response_model=FinalReport)
async def read_analysis_report(
    run_id: UUID,
    session: Annotated[AsyncSession, Depends(get_db)],
    current_user: Annotated[User, Depends(get_current_user)],
) -> dict[str, object]:
    """Return the final report for an owned run."""
    run = await run_service.get_run(session, current_user, run_id)
    if run is None:
        raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail="Run not found")
    if not isinstance(run.report, dict) or "analysis" not in run.report:
        raise HTTPException(
            status_code=status.HTTP_409_CONFLICT,
            detail="Report is not available yet",
        )
    return run.report


@router.get("/{run_id}/report.md", response_class=PlainTextResponse)
async def read_analysis_report_markdown(
    run_id: UUID,
    session: Annotated[AsyncSession, Depends(get_db)],
    current_user: Annotated[User, Depends(get_current_user)],
) -> PlainTextResponse:
    """Return the final report as Markdown for humans."""
    run = await run_service.get_run(session, current_user, run_id)
    if run is None:
        raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail="Run not found")
    if not isinstance(run.report, dict) or "analysis" not in run.report:
        raise HTTPException(
            status_code=status.HTTP_409_CONFLICT,
            detail="Report is not available yet",
        )
    return PlainTextResponse(render_markdown(run.report), media_type="text/markdown")


@router.post("/{run_id}/cancel", response_model=AnalysisRunResponse)
async def cancel_analysis_run(
    run_id: UUID,
    session: Annotated[AsyncSession, Depends(get_db)],
    current_user: Annotated[User, Depends(get_current_user)],
    redis: Annotated[Redis, Depends(get_redis)],
) -> AnalysisRun:
    """Cancel a run that has not finished yet."""
    run = await run_service.get_run(session, current_user, run_id)
    if run is None:
        raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail="Run not found")
    if run.status in {"completed", "failed", "cancelled"}:
        raise HTTPException(
            status_code=status.HTTP_409_CONFLICT,
            detail=f"Run is already {run.status}",
        )

    run.status = "cancelled"
    run.finished_at = datetime.now(UTC)
    await session.commit()
    await session.refresh(run)
    await redis.set(f"run:{run_id}:cancel", "1")
    await redis.set(f"run:{run_id}:status", "cancelled")
    await redis.publish(
        f"run:{run_id}:events",
        json.dumps(
            {"run_id": str(run_id), "event": "run_cancelled", "status": "cancelled"}
        ),
    )
    return run
