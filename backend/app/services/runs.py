"""Analysis run persistence and background execution."""

from collections.abc import Awaitable, Callable, Mapping
import json
import logging
from datetime import UTC, datetime
from typing import Literal
from uuid import UUID

from redis.asyncio import Redis
from sqlalchemy import func, select
from sqlalchemy.ext.asyncio import AsyncSession, async_sessionmaker

from backend.agents.prompt_options import selected_prompt
from backend.agents.orchestrator.graph import build_resumable_graph, build_target_graph
from backend.agents.runtime import (
    usage_log,
    clear_event_callback,
    register_cancel_check,
    register_event_callback,
)
from backend.agents.state import RunState
from backend.app.models import AgentStep, AnalysisRun, AuditLog, Project, User
from backend.app.models.project import LocalSource
from backend.app.schemas.runs import HANDOFF_INPUTS, AgentStepResponse
from backend.security.approval import ApprovalRequiredError

logger = logging.getLogger(__name__)
SessionFactory = async_sessionmaker[AsyncSession]

_EVENT_NAMES = {
    "running": "step_started",
    "completed": "step_completed",
    "failed": "step_failed",
}


class HandoffUnavailable(ValueError):
    """An owned run does not contain a usable output of the requested agent."""


async def create_run(
    session: AsyncSession,
    owner: User,
    project_id: UUID,
    *,
    engine: str = "ollama",
    adapter_task: dict | None = None,
    preview: bool = False,
    test_route: str = "t2",
    target_agent: str | None = None,
    context_run_id: UUID | None = None,
    select_context: bool = False,
    prompt_option: str = "default",
    input_handoffs: Mapping[str, UUID | Literal["latest"] | None] | None = None,
) -> AnalysisRun | None:
    """Create a pending run only for a project owned by the caller."""
    project = await session.scalar(
        select(Project).where(Project.id == project_id, Project.owner_id == owner.id)
    )
    if project is None:
        return None

    options: dict[str, object] = {}
    if engine == "adapter":
        options.update(engine=engine, preview=preview, test_route=test_route, source_run_ids={})
    if adapter_task:
        options["adapter_task"] = adapter_task
    if target_agent is not None:
        options["target_agent"] = target_agent
        options["prompt_option"] = prompt_option
        if input_handoffs is not None:
            # Resolve 'latest' before scheduling. A newer run must never change this selection.
            sources = {}
            for agent, selector in input_handoffs.items():
                if selector is None:
                    continue
                selected_id = None if selector == "latest" else selector
                matches = await list_runs(
                    session,
                    owner,
                    project_id=project_id,
                    output_agent=agent,
                    output_engine=engine,
                    run_id=selected_id,
                    limit=1,
                )
                if not matches and selected_id:
                    parent = await get_run(session, owner, selected_id)
                    if parent is None or parent.project_id != project_id:
                        return None
                if engine == "adapter" and (
                    not matches or not (matches[0].report or {}).get("snapshot")
                ):
                    raise HandoffUnavailable("Select an adapter run with a verified snapshot")
                if not matches or (engine != "adapter" and not _handoff_state(matches[0], agent)):
                    raise HandoffUnavailable(f"No completed {agent} output for this selection")
                sources[agent] = str(matches[0].id)
            # An explicitly empty map always means project sources only.
            options["source_run_ids"] = sources
        elif select_context:
            options["context_run_id"] = str(context_run_id) if context_run_id else None
    run = AnalysisRun(project_id=project.id, status="pending", options=options)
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


OUTPUT_SECTIONS = {
    "code_analysis": "analysis",
    "test_generation": "tests",
    "review": "review",
    "quality": "quality_gate",
    "devops": "devops",
    "documentation": "documentation",
    "debug": "fixes",
}


def has_output(run: AnalysisRun, agent: str) -> bool:
    """Inherited sections are context, never fresh outputs of a different agent."""
    report = run.report
    if (
        run.status != "completed"
        or not isinstance(report, dict)
        or report.get("status") == "failed"
    ):
        return False
    source = run.target_agent
    if source and source != agent:
        return False
    section = report.get(OUTPUT_SECTIONS[agent])
    return isinstance(section, dict) and bool(section)


async def list_runs(
    session: AsyncSession,
    owner: User,
    *,
    project_id: UUID | None = None,
    limit: int = 50,
    output_agent: str | None = None,
    output_engine: str | None = None,
    run_id: UUID | None = None,
) -> list[AnalysisRun]:
    """List recent runs for projects owned by the caller."""
    query = (
        select(AnalysisRun)
        .join(Project, AnalysisRun.project_id == Project.id)
        .where(Project.owner_id == owner.id)
        .order_by(
            AnalysisRun.created_at.desc(), AnalysisRun.finished_at.desc(), AnalysisRun.id.desc()
        )
    )
    if project_id is not None:
        query = query.where(AnalysisRun.project_id == project_id)
    if run_id is not None:
        query = query.where(AnalysisRun.id == run_id)
    if not output_agent:
        return list(await session.scalars(query.limit(limit)))
    # Apply the limit after filtering. A busy agent must not hide older outputs.
    producer = func.coalesce(
        AnalysisRun.options["target_agent"].as_string(),
        AnalysisRun.report["invocation"]["agent"].as_string(),
    )
    query = query.where(
        AnalysisRun.status == "completed",
        (producer == output_agent) | producer.is_(None),
    )
    rows = await session.stream_scalars(query.execution_options(yield_per=25))
    matches = []
    try:
        async for candidate in rows:
            if output_engine and (candidate.report or {}).get("engine", "ollama") != output_engine:
                continue
            if has_output(candidate, output_agent):
                matches.append(candidate)
                if len(matches) == limit:
                    break
    finally:
        await rows.close()
    return matches


async def list_run_steps(
    session: AsyncSession,
    owner: User,
    run_id: UUID,
) -> list[AgentStepResponse] | None:
    """List persisted steps for an owned run, or None when not owned/found."""
    run = await get_run(session, owner, run_id)
    if run is None:
        return None
    result = await session.scalars(
        select(AgentStep).where(AgentStep.run_id == run_id).order_by(AgentStep.created_at.asc())
    )
    sources = {agent: UUID(value) for agent, value in run.source_run_ids.items()}
    return [
        AgentStepResponse.model_validate(step).model_copy(update={"source_run_ids": sources})
        for step in result
    ]


async def stream_run_events(
    run_id: UUID,
    redis: Redis,
    send: Callable[[str], Awaitable[None]],
) -> None:
    """Relay Redis pub/sub messages for one run to a caller-provided sink.

    Stops when ``send`` raises (client disconnect) and always unsubscribes.
    """
    channel = f"run:{run_id}:events"
    pubsub = redis.pubsub(ignore_subscribe_messages=True)
    try:
        await pubsub.subscribe(channel)
        async for message in pubsub.listen():
            if message.get("type") != "message":
                continue
            data = message.get("data")
            if isinstance(data, (bytes, bytearray)):
                data = data.decode("utf-8", errors="replace")
            if data is not None:
                try:
                    await send(str(data))
                except Exception:  # noqa: BLE001 - client disconnected; stop relaying
                    break
    finally:
        try:
            await pubsub.unsubscribe(channel)
        except Exception:  # pragma: no cover - best-effort cleanup
            logger.debug("Could not unsubscribe from %s", channel, exc_info=True)
        try:
            await pubsub.aclose()
        except Exception:  # pragma: no cover - best-effort cleanup
            logger.debug("Could not close pubsub for %s", channel, exc_info=True)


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


def _rehydrate_context_state(report: dict) -> dict[str, object]:
    """Rebuild typed agent sections from a persisted previous report.

    Returns only the keys that validate; corrupt/missing sections are
    skipped so a targeted run never fails because of stale context.
    """
    from backend.agents.code_analysis.schemas import CodeAnalysisResult
    from backend.agents.debug.schemas import FixSuggestion
    from backend.agents.devops.schemas import DevOpsResult
    from backend.agents.documentation.schemas import DocumentationResult
    from backend.agents.review.schemas import ReviewResult

    state: dict[str, object] = {}

    def _try(key: str, model, payload: object) -> None:
        if not isinstance(payload, dict):
            return
        try:
            state[key] = model.model_validate(payload)
        except Exception:  # noqa: BLE001 - stale context must never break a targeted run
            logger.debug("Skipping invalid context section %s", key, exc_info=True)

    _try("analysis", CodeAnalysisResult, report.get("analysis"))
    _try("review", ReviewResult, report.get("review"))
    _try("devops", DevOpsResult, report.get("devops"))
    _try("documentation", DocumentationResult, report.get("documentation"))

    tests = report.get("tests")
    if isinstance(tests, dict):
        state["test_results"] = {"test_generation": tests}

    fixes_payload = report.get("fixes")
    if isinstance(fixes_payload, dict) and isinstance(fixes_payload.get("fixes"), list):
        fixes: list[FixSuggestion] = []
        for item in fixes_payload["fixes"]:
            if not isinstance(item, dict):
                continue
            try:
                fixes.append(FixSuggestion.model_validate(item))
            except Exception:  # noqa: BLE001
                continue
        state["fixes"] = fixes

    for key in ("review_report", "debug_report", "devops_report", "documentation_report"):
        if isinstance(report.get(key), dict):
            state[key] = report[key]
    if isinstance(report.get("quality_gate"), dict):
        state["quality_gate"] = report["quality_gate"]
    if isinstance(report.get("file_metrics"), dict):
        state["file_metrics"] = report["file_metrics"]
    if isinstance(report.get("source"), str):
        state["source"] = report["source"]
    if isinstance(report.get("source_fallback_reason"), str):
        state["source_fallback_reason"] = report["source_fallback_reason"]
    if isinstance(report.get("github"), dict):
        state["github_data"] = report["github"]
    if isinstance(report.get("sonarqube"), dict):
        state["sonarqube_data"] = report["sonarqube"]
    findings = report.get("findings")
    if isinstance(findings, list):
        state["issues"] = [item for item in findings if isinstance(item, dict)]
    return state


def _handoff_state(run: AnalysisRun, agent: str) -> dict[str, object]:
    """Hydrate just the selected section, ignoring any inherited context on this run."""
    if not has_output(run, agent):
        return {}
    section = OUTPUT_SECTIONS[agent]
    return _rehydrate_context_state({section: run.report[section]})


async def _latest_completed_report(
    session_factory: SessionFactory,
    project_id: UUID,
    *,
    exclude_run_id: UUID,
    selected_id: str | None = None,
) -> tuple[UUID, dict] | None:
    """Latest completed report of a project (context for targeted runs)."""
    async with session_factory() as session:
        run = await session.scalar(
            select(AnalysisRun)
            .where(
                AnalysisRun.project_id == project_id,
                AnalysisRun.status == "completed",
                AnalysisRun.id != exclude_run_id,
                *([AnalysisRun.id == UUID(selected_id)] if selected_id else []),
                AnalysisRun.report.is_not(None),
            )
            .order_by(AnalysisRun.created_at.desc())
            .limit(1)
        )
        if run is None or not isinstance(run.report, dict) or not run.report:
            return None
        return run.id, dict(run.report)


async def _cancelled(session_factory: SessionFactory, run_id: UUID) -> bool:
    """Return True when the run was cancelled while executing."""
    async with session_factory() as session:
        run = await session.get(AnalysisRun, run_id)
        return run is not None and run.status == "cancelled"


async def _record_usage(session: AsyncSession, run_id: UUID, report: dict) -> None:
    """Persist the same attempt totals both at an approval pause and at completion."""
    for step in await session.scalars(select(AgentStep).where(AgentStep.run_id == run_id)):
        calls = [c for c in report.get("step_usage", []) if c["agent"] == step.agent]
        if calls:
            step.model = calls[0]["model"]
            step.prompt_version = calls[0]["prompt_version"]
            for key in ("prompt_tokens", "completion_tokens", "latency_ms"):
                values = [c.get(key) for c in calls if c.get(key) is not None]
                setattr(step, key, sum(values) if values else None)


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
    target_agent: str | None = None
    async with session_factory() as session:
        run = await session.get(AnalysisRun, run_id)
        if run is None:
            logger.error("Analysis run %s disappeared before execution", run_id)
            return
        if run.status == "cancelled":
            await redis.set(f"run:{run_id}:status", "cancelled")
            return
        options = run.options if isinstance(run.options, dict) else {}
        local_files = await session.scalar(
            select(LocalSource.files).where(LocalSource.project_id == run.project_id)
        )
        raw_target = options.get("target_agent")
        target_agent = raw_target if isinstance(raw_target, str) and raw_target else None
        paused = dict(run.report or {}) if resume else None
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

    graph = build_resumable_graph() if target_agent is None else build_target_graph(target_agent)
    config = {"configurable": {"thread_id": str(run_id)}}
    initial_state: RunState = {
        "run_id": str(run_id),
        "project_id": str(project_id),
        "repo_url": repo_url,
        "errors": [],
    }

    if local_files is not None:
        initial_state["local_files"] = local_files
    context_run_id: UUID | None = None
    source_run_ids = options.get("source_run_ids", {})
    if (
        target_agent is not None
        and not resume
        and "source_run_ids" not in options
        and ("context_run_id" not in options or options["context_run_id"])
    ):
        found = await _latest_completed_report(
            session_factory,
            project_id,
            exclude_run_id=run_id,
            selected_id=options.get("context_run_id"),
        )
        if found is not None:
            context_run_id, previous_report = found
            initial_state.update(_rehydrate_context_state(previous_report))
            source_run_ids = {
                name: str(context_run_id)
                for name in HANDOFF_INPUTS[target_agent]
                if previous_report.get(OUTPUT_SECTIONS[name])
            }
            async with session_factory() as session:
                current = await session.get(AnalysisRun, run_id)
                if current is not None:
                    merged = dict(current.options or {})
                    merged["context_run_id"] = str(context_run_id)
                    merged["source_run_ids"] = source_run_ids
                    current.options = merged
                    await session.commit()

    try:
        adapter_engine = options.get("engine") == "adapter"
        if not adapter_engine and not resume and "source_run_ids" in options and source_run_ids:
            async with session_factory() as session:
                for agent, source_id in source_run_ids.items():
                    parent = await session.get(AnalysisRun, UUID(source_id))
                    if parent is None or parent.project_id != project_id:
                        raise HandoffUnavailable("Source run no longer available")
                    context = _handoff_state(parent, agent)
                    if not context:
                        raise HandoffUnavailable(f"Source output no longer available for {agent}")
                    initial_state.update(context)
        if adapter_engine:
            from backend.agents.workspace import run_workspace

            async def history():
                selected = {}
                async with session_factory() as session:
                    for agent, source_id in source_run_ids.items():
                        parent = await session.get(AnalysisRun, UUID(source_id))
                        if (
                            not parent
                            or parent.project_id != project_id
                            or not has_output(parent, agent)
                        ):
                            raise HandoffUnavailable("Source unavailable")
                        selected[agent] = {
                            "value": parent.report[OUTPUT_SECTIONS[agent]],
                            "scan": parent.report.get("semgrep")
                            if agent == "code_analysis"
                            else None,
                            "revision": parent.report["revision"],
                            "snapshot": parent.report["snapshot"],
                        }
                return selected

            report = await run_workspace(
                str(run_id),
                str(project_id),
                repo_url,
                options,
                on_step_event,
                history,
                paused,
                local_files=local_files,
            )
        else:
            from backend.agents.orchestrator.nodes import PROMPT_VERSIONS
            from backend.agents.workspace import digest

            calls = []
            token = usage_log.set(calls)
            try:
                with selected_prompt(target_agent, options.get("prompt_option", "default")):
                    result = await graph.ainvoke(None if resume else initial_state, config)
            finally:
                usage_log.reset(token)
            report = result.get("final_report")
            if isinstance(report, dict):
                snapshot = digest(result.get("files", []))
                report["revision"] = (
                    digest(local_files)
                    if local_files
                    else (result.get("github_data") or {}).get("revision") or snapshot
                )
                if calls:
                    for call in calls:
                        call.update(
                            prompt_version=PROMPT_VERSIONS.get(call["agent"]), dataset=snapshot
                        )
                    report["step_usage"] = calls
        if not isinstance(report, dict):
            raise RuntimeError("Orchestrator didn't produce a final report")
    except ApprovalRequiredError as exc:
        async with session_factory() as session:
            run = await session.get(AnalysisRun, run_id)
            if run is not None and run.status != "cancelled":
                if adapter_engine:
                    await _record_usage(session, run_id, exc.report)
                    exc.report["audit_summary"] = await _audit_summary(session_factory, run_id)
                run.status = "approval_required"
                run.report = {
                    **getattr(
                        exc, "report", {"errors": [{"step": "approval", "message": str(exc)}]}
                    ),
                    "approval_required": True,
                    "approval_id": exc.request_id,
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
    if target_agent:
        report["invocation"] = {
            "agent": target_agent,
            "prompt": options.get("prompt_option", "default"),
            "source_run_ids": source_run_ids,
            "context_run_id": str(context_run_id)
            if context_run_id
            else options.get("context_run_id"),
        }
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
        final_status = (
            "failed" if adapter_engine and report.get("status") == "failed" else "completed"
        )
        run.status = final_status
        if adapter_engine:
            await _record_usage(session, run_id, report)
        run.report = report
        run.finished_at = datetime.now(UTC)
        await session.commit()

    await redis.set(f"run:{run_id}:status", final_status)
    await _publish(redis, run_id, {"event": f"run_{final_status}", "status": final_status})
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
