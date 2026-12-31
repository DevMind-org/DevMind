"""Analysis run routes."""

from typing import Annotated
from datetime import UTC, datetime
import json
from uuid import UUID

from fastapi import (
    APIRouter,
    BackgroundTasks,
    Depends,
    HTTPException,
    Query,
    Request,
    WebSocket,
    WebSocketDisconnect,
    status,
)
from fastapi.responses import PlainTextResponse
from jwt.exceptions import InvalidTokenError
from redis.asyncio import Redis
from sqlalchemy import select
from sqlalchemy.ext.asyncio import AsyncSession, async_sessionmaker

from backend.agents.prompt_options import OPTIONS
from backend.agents.report.nodes import render_markdown
from backend.agents.report.schemas import FinalReport
from backend.app.config import Settings, get_settings
from backend.app.db import SessionLocal, get_db
from backend.app.dependencies import get_current_user
from backend.app.models import AnalysisRun, Project, User
from backend.app.redis_client import get_redis
from backend.app.schemas.runs import (
    AgentStepResponse,
    AnalysisRunCreate,
    AnalysisRunResponse,
    TargetAgent,
)
from backend.app.services import runs as run_service
from backend.app.services.auth import decode_access_token

router = APIRouter(prefix="/runs", tags=["runs"])


@router.get("/prompt-options")
async def prompt_options():
    return OPTIONS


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
    if request_data.context_run_id:
        parent = await run_service.get_run(session, current_user, request_data.context_run_id)
        if parent is None or parent.project_id != request_data.project_id:
            raise HTTPException(404, "Previous run unavailable in this project")
        if parent.status != "completed" or not parent.report:
            raise HTTPException(409, "Previous run must have a completed report")
    try:
        run = await run_service.create_run(
            session,
            current_user,
            request_data.project_id,
            engine=request_data.engine,
            adapter_task=request_data.adapter_task.model_dump() if request_data.adapter_task else None,
            preview=request_data.preview,
            test_route=request_data.test_route,
            target_agent=request_data.target_agent,
            context_run_id=request_data.context_run_id,
            select_context="context_run_id" in request_data.model_fields_set,
            prompt_option=request_data.prompt_option,
            input_handoffs=request_data.input_handoffs,
        )
    except run_service.HandoffUnavailable as exc:
        raise HTTPException(409, str(exc)) from exc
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


@router.get("", response_model=list[AnalysisRunResponse])
async def list_analysis_runs(
    session: Annotated[AsyncSession, Depends(get_db)],
    current_user: Annotated[User, Depends(get_current_user)],
    project_id: Annotated[UUID | None, Query()] = None,
    output_agent: Annotated[TargetAgent | None, Query()] = None,
    run_id: Annotated[UUID | None, Query()] = None,
    limit: Annotated[int, Query(ge=1, le=200)] = 50,
) -> list[AnalysisRun]:
    """List recent runs owned by the caller, optionally for one project."""
    return await run_service.list_runs(
        session,
        current_user,
        project_id=project_id,
        limit=limit,
        output_agent=output_agent,
        run_id=run_id,
    )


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


@router.get("/{run_id}/trace", response_model=list[AgentStepResponse])
async def read_analysis_trace(
    run_id: UUID,
    session: Annotated[AsyncSession, Depends(get_db)],
    current_user: Annotated[User, Depends(get_current_user)],
) -> list[AgentStepResponse]:
    """Return persisted per-step lifecycle rows for an owned run."""
    steps = await run_service.list_run_steps(session, current_user, run_id)
    if steps is None:
        raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail="Run not found")
    return steps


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


async def _websocket_user(
    websocket: WebSocket,
    session: AsyncSession,
    settings: Settings,
) -> User | None:
    """Authenticate a WebSocket client from the bearer header or access_token query."""
    header = websocket.headers.get("authorization", "")
    token = header[7:].strip() if header.lower().startswith("bearer ") else ""
    token = token or websocket.query_params.get("access_token", "")
    if not token:
        return None
    try:
        user_id = decode_access_token(token, settings)
    except InvalidTokenError:
        return None
    return await session.scalar(select(User).where(User.id == user_id))


@router.websocket("/{run_id}/events")
async def run_events(
    websocket: WebSocket,
    run_id: UUID,
    session: Annotated[AsyncSession, Depends(get_db)],
    settings: Annotated[Settings, Depends(get_settings)],
) -> None:
    """Relay Redis step events for one owned run to the browser.

    Browsers cannot set WebSocket headers, so the access token may be passed
    as the ``access_token`` query parameter as well as a bearer header.
    The Redis client comes from ``app.state`` because ``Depends(get_redis)``
    cannot inject ``Request`` into a WebSocket dependency chain.
    """
    user = await _websocket_user(websocket, session, settings)
    if user is None:
        await websocket.close(code=4401)
        return
    run = await run_service.get_run(session, user, run_id)
    if run is None:
        await websocket.close(code=4404)
        return

    redis = getattr(websocket.app.state, "redis", None)
    if redis is None:
        await websocket.close(code=4500)
        return

    await websocket.accept()
    await websocket.send_json({"event": "subscribed", "run_id": str(run_id), "status": run.status})
    try:
        await run_service.stream_run_events(run_id, redis, websocket.send_text)
    except WebSocketDisconnect:
        return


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
        json.dumps({"run_id": str(run_id), "event": "run_cancelled", "status": "cancelled"}),
    )
    return run
