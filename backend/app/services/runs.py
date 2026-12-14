"""Analysis run persistence and background execution."""

import json
import logging
from datetime import UTC, datetime
from uuid import UUID

from redis.asyncio import Redis
from sqlalchemy import select
from sqlalchemy.ext.asyncio import AsyncSession, async_sessionmaker

from backend.agents.code_analysis.graph import build_graph
from backend.agents.state import RunState
from backend.app.models import AgentStep, AnalysisRun, Project, User
from backend.security.approval import ApprovalRequiredError

logger = logging.getLogger(__name__)
SessionFactory = async_sessionmaker[AsyncSession]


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
                AgentStep.agent == f"code_analysis.{step_name}",
            )
        )
        if step is None:
            step = AgentStep(run_id=run_id, agent=f"code_analysis.{step_name}")
            session.add(step)
        step.status = status
        if status == "running" and step.started_at is None:
            step.started_at = now
        if status in {"completed", "failed"}:
            step.finished_at = now
        await session.commit()

    await redis.publish(
        f"run:{run_id}:events",
        json.dumps({"run_id": str(run_id), "step": step_name, "status": status}),
    )


async def execute_run(
    run_id: UUID,
    project_id: UUID,
    repo_url: str | None,
    session_factory: SessionFactory,
    redis: Redis,
) -> None:
    """Execute the graph in the background and persist its result or failure."""
    async with session_factory() as session:
        run = await session.get(AnalysisRun, run_id)
        if run is None:
            logger.error("Analysis run %s disappeared before execution", run_id)
            return
        run.status = "running"
        await session.commit()

    await redis.set(f"run:{run_id}:status", "running")

    async def on_step_event(step_name: str, step_status: str) -> None:
        await _record_step_event(run_id, step_name, step_status, session_factory, redis)

    initial_state: RunState = {
        "run_id": str(run_id),
        "project_id": str(project_id),
        "repo_url": repo_url,
        "errors": [],
        "event_callback": on_step_event,
    }

    try:
        result = await build_graph().ainvoke(initial_state)
        report = result.get("final_report")
        if not isinstance(report, dict):
            raise RuntimeError("Code-analysis graph did not produce a final report")
    except ApprovalRequiredError as exc:
        async with session_factory() as session:
            run = await session.get(AnalysisRun, run_id)
            if run is not None:
                run.status = "approval_required"
                run.report = {"approval_required": str(exc)}
                await session.commit()
        await redis.set(f"run:{run_id}:status", "approval_required")
        return
    except Exception:
        logger.exception("Analysis run %s failed", run_id)
        async with session_factory() as session:
            run = await session.get(AnalysisRun, run_id)
            if run is not None:
                run.status = "failed"
                run.report = {"error": "Analysis run failed. Check the backend logs."}
                run.finished_at = datetime.now(UTC)
                await session.commit()
        await redis.set(f"run:{run_id}:status", "failed")
        return

    async with session_factory() as session:
        run = await session.get(AnalysisRun, run_id)
        if run is None:
            logger.error("Analysis run %s disappeared after execution", run_id)
            return
        run.status = "completed"
        run.report = report
        run.finished_at = datetime.now(UTC)
        await session.commit()
    await redis.set(f"run:{run_id}:status", "completed")
