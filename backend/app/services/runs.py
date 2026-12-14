"""Analysis run persistence and background execution."""

import json
import logging
from datetime import UTC, datetime
from uuid import UUID

from redis.asyncio import Redis
from sqlalchemy import func, select
from sqlalchemy.ext.asyncio import AsyncSession, async_sessionmaker

from backend.agents.orchestrator.graph import build_resumable_graph
from backend.agents.runtime import (
    clear_event_callback,
    register_cancel_check,
    register_event_callback,
)
from backend.agents.state import RunState
from backend.app.models import AgentStep, AnalysisRun, AuditLog, Project, User
from backend.security.approval import ApprovalRequiredError

logger = logging.getLogger(__name__)
SessionFactory = async_sessionmaker[AsyncSession]

_EVENT_NAMES = {
    "running": "step_started",
    "completed": "step_completed",
    "failed": "step_failed",
}


async def create_run(
    session: AsyncSession,
    owner: User,
    project_id: UUID,
) -> AnalysisRun | None:
    """Create a pending run only for a project owned by the caller."""
    project = await session.scalar(
        select(Project).where(Project.id == project_id, Project.owner_id == owner.id)
    )
    if project is None:
        return None

    run = AnalysisRun(project_id=project.id, status="pending", options={})
    session.add(run)
    await session.commit()
    await session.refresh(run)
    return run


async def get_run(
    session: AsyncSession,
    owner: User,
    run_id: UUID,
) -> AnalysisRun | None:
    """Get a run only when its associated project belongs to the caller."""
    return await session.scalar(
        select(AnalysisRun)
        .join(Project, AnalysisRun.project_id == Project.id)
        .where(AnalysisRun.id == run_id, Project.owner_id == owner.id)
    )


async def _publish(redis: Redis, run_id: UUID, payload: dict[str, object]) -> None:
    """Publish one run event for live consumers."""
    await redis.publish(
        f"run:{run_id}:events",
        json.dumps({"run_id": str(run_id), **payload}),
    )


async def _record_step_event(
    run_id: UUID,
    step_name: str,
    status: str,
    session_factory: SessionFactory,
    redis: Redis,
) -> None:
    """Persist one node's lifecycle and publish it for live consumers."""
    now = datetime.now(UTC)
    async with session_factory() as session:
        step = await session.scalar(
            select(AgentStep).where(
                AgentStep.run_id == run_id,
                AgentStep.agent == step_name,
            )
        )
        if step is None:
            step = AgentStep(run_id=run_id, agent=step_name)
            session.add(step)
        step.status = status
        if status == "running" and step.started_at is None:
            step.started_at = now
        if status in {"completed", "failed"}:
            step.finished_at = now
        await session.commit()

    await _publish(
        redis,
        run_id,
        {
            "event": _EVENT_NAMES.get(status, "step_updated"),
            "step": step_name,
            "status": status,
        },
    )


async def _audit_summary(session_factory: SessionFactory, run_id: UUID) -> dict[str, object]:
    """Count persisted audit events for the run without failing the run."""
    try:
        async with session_factory() as session:
            count = await session.scalar(
                select(func.count()).select_from(AuditLog).where(AuditLog.run_id == run_id)
            )
        return {"available": True, "event_count": int(count or 0)}
    except Exception:  # pragma: no cover - audit must never break a run
        logger.exception("Could not summarize audit events for run %s", run_id)
        return {"available": False, "event_count": 0}


async def _cancelled(session_factory: SessionFactory, run_id: UUID) -> bool:
    """Return True when the run was cancelled while executing."""
    async with session_factory() as session:
        run = await session.get(AnalysisRun, run_id)
        return run is not None and run.status == "cancelled"


async def execute_run(
    run_id: UUID,
    project_id: UUID,
    repo_url: str | None,
    session_factory: SessionFactory,
    redis: Redis,
    *,
    resume: bool = False,
) -> None:
    """Execute the full pipeline and persist its result, failure, or approval pause."""
    async with session_factory() as session:
        run = await session.get(AnalysisRun, run_id)
        if run is None:
            logger.error("Analysis run %s disappeared before execution", run_id)
            return
        if run.status == "cancelled":
            await redis.set(f"run:{run_id}:status", "cancelled")
            return
        run.status = "running"
        await session.commit()

    await redis.set(f"run:{run_id}:status", "running")
    await redis.delete(f"run:{run_id}:cancel")

    async def on_step_event(step_name: str, step_status: str) -> None:
        await _record_step_event(run_id, step_name, step_status, session_factory, redis)

    async def is_cancelled() -> bool:
        return await redis.get(f"run:{run_id}:cancel") == "1"

    register_event_callback(str(run_id), on_step_event)
    register_cancel_check(str(run_id), is_cancelled)

    graph = build_resumable_graph()
    config = {"configurable": {"thread_id": str(run_id)}}
    initial_state: RunState = {
        "run_id": str(run_id),
        "project_id": str(project_id),
        "repo_url": repo_url,
        "errors": [],
    }

    try:
        result = await graph.ainvoke(None if resume else initial_state, config)
        report = result.get("final_report")
        if not isinstance(report, dict):
            raise RuntimeError("Orchestrator didn't produce a final report")
    except ApprovalRequiredError as exc:
        async with session_factory() as session:
            run = await session.get(AnalysisRun, run_id)
            if run is not None and run.status != "cancelled":
                run.status = "approval_required"
                run.report = {
                    "approval_required": True,
                    "approval_id": exc.request_id,
                    "errors": [{"step": "approval", "message": str(exc)}],
                }
                await session.commit()
        await redis.set(f"run:{run_id}:status", "approval_required")
        await _publish(
            redis,
            run_id,
            {"event": "approval_required", "step": "devops", "status": "pending"},
        )
        clear_event_callback(str(run_id))
        return
    except Exception:
        logger.exception("Analysis run %s failed", run_id)
        if not await _cancelled(session_factory, run_id):
            async with session_factory() as session:
                run = await session.get(AnalysisRun, run_id)
                if run is not None:
                    run.status = "failed"
                    run.report = {"error": "Analysis run failed. Check the backend logs."}
                    run.finished_at = datetime.now(UTC)
                    await session.commit()
            await redis.set(f"run:{run_id}:status", "failed")
            await _publish(redis, run_id, {"event": "run_failed"})
        clear_event_callback(str(run_id))
        return

    if await _cancelled(session_factory, run_id):
        clear_event_callback(str(run_id))
        return

    report = dict(report)
    report["audit_summary"] = await _audit_summary(session_factory, run_id)
    async with session_factory() as session:
        run = await session.get(AnalysisRun, run_id)
        if run is None:
            logger.error("Analysis run %s disappeared after execution", run_id)
            clear_event_callback(str(run_id))
            return
        if run.status == "cancelled":
            clear_event_callback(str(run_id))
            return
        run.status = "completed"
        run.report = report
        run.finished_at = datetime.now(UTC)
        await session.commit()

    await redis.set(f"run:{run_id}:status", "completed")
    await _publish(redis, run_id, {"event": "run_completed", "status": "completed"})
    clear_event_callback(str(run_id))


async def resume_run(
    run_id: UUID,
    project_id: UUID,
    repo_url: str | None,
    session_factory: SessionFactory,
    redis: Redis,
) -> None:
    """Resume a run blocked on a human approval decision."""
    await execute_run(
        run_id,
        project_id,
        repo_url,
        session_factory,
        redis,
        resume=True,
    )
