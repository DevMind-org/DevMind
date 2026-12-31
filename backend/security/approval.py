"""Approval queue for sensitive actions."""

from __future__ import annotations

import json
from dataclasses import dataclass, field
from threading import Lock
from typing import Any
from uuid import UUID, uuid4

_session_factory: Any | None = None


class ApprovalRequiredError(PermissionError):
    """Raised when a tool or action requires a human decision before it can proceed."""

    def __init__(self, message: str, request_id: str | None = None) -> None:
        super().__init__(message)
        self.request_id = request_id


@dataclass
class ApprovalRequest:
    """A pending approval request that pauses a workflow."""

    request_id: str
    action: str
    agent: str
    metadata: dict[str, Any] = field(default_factory=dict)
    status: str = "pending"
    decided_by: str | None = None
    persisted: bool = False
    run_id: str | None = None


class ApprovalStore:
    """Simple thread-safe in-memory store for approval requests."""

    def __init__(self) -> None:
        self._lock = Lock()
        self._requests: dict[str, ApprovalRequest] = {}

    def create(
        self,
        *,
        action: str,
        agent: str,
        metadata: dict[str, Any] | None = None,
        run_id: str | None = None,
    ) -> ApprovalRequest:
        """Create a new approval request and return it."""
        request = ApprovalRequest(
            request_id=f"approval-{uuid4().hex}",
            action=action,
            agent=agent,
            metadata=dict(metadata or {}),
            run_id=run_id,
        )
        with self._lock:
            self._requests[request.request_id] = request
        return request

    def consume_approved(
        self, *, action: str, run_id: str | None, agent: str, payload: dict[str, Any]
    ) -> ApprovalRequest | None:
        """Consume only the exact local proposal once."""
        with self._lock:
            for request in self._requests.values():
                if request.run_id != run_id or request.action != action:
                    continue
                if request.status == "approved":
                    if request.agent != agent or not _matches(request.metadata, payload):
                        raise PermissionError("Approved action does not match the proposal")
                    request.status = "consumed"
                    return request
            return None

    def get(self, request_id: str) -> ApprovalRequest | None:
        """Fetch a request by ID."""
        with self._lock:
            return self._requests.get(request_id)

    def list_pending(self) -> list[ApprovalRequest]:
        """Return all pending approvals."""
        with self._lock:
            return [request for request in self._requests.values() if request.status == "pending"]

    def resolve(
        self,
        request_id: str,
        *,
        approved: bool,
        by: str | None = None,
    ) -> ApprovalRequest | None:
        """Approve or reject a pending request."""
        with self._lock:
            request = self._requests.get(request_id)
            if request is None or request.status != "pending":
                return None
            request.status = "approved" if approved else "rejected"
            request.decided_by = by
            return request


approval_store = ApprovalStore()


def configure_approval_session_factory(session_factory: Any | None) -> None:
    """Configure optional database persistence for approval requests."""
    global _session_factory
    _session_factory = session_factory


def _run_id_uuid(run_id: str | None) -> UUID | None:
    """Convert a run id to UUID only when it is valid and database-compatible."""
    if not run_id:
        return None
    try:
        return UUID(str(run_id))
    except (TypeError, ValueError):
        return None


async def create_approval_request(
    *,
    action: str,
    agent: str,
    payload: dict[str, Any] | None = None,
    run_id: str | None = None,
) -> ApprovalRequest:
    """Persist an approval request when a database is configured, else keep it in memory."""
    metadata = dict(payload or {})
    if _session_factory is None:
        return approval_store.create(
            action=action,
            agent=agent,
            metadata=metadata,
            run_id=run_id,
        )

    from backend.app.models import Approval

    async with _session_factory() as session:
        row = Approval(
            run_id=_run_id_uuid(run_id),
            action=action,
            agent=agent,
            payload=metadata,
            status="pending",
        )
        session.add(row)
        await session.commit()
        await session.refresh(row)
        return ApprovalRequest(
            request_id=str(row.id),
            action=action,
            agent=agent,
            metadata=metadata,
            run_id=run_id,
            persisted=True,
        )


def _matches(expected: dict[str, Any], actual: dict[str, Any]) -> bool:
    """Compare JSON types as well as values (particularly booleans and numbers)."""
    return json.dumps(expected, sort_keys=True) == json.dumps(actual, sort_keys=True)


async def consume_approved_request(
    *,
    action: str,
    run_id: str | None,
    agent: str,
    payload: dict[str, Any],
) -> ApprovalRequest | None:
    """Claim the exact reviewed payload before dispatch. Never retry an ambiguous write."""
    if _session_factory is None:
        return approval_store.consume_approved(
            action=action,
            run_id=run_id,
            agent=agent,
            payload=payload,
        )

    from sqlalchemy import select, update
    from backend.app.models import AnalysisRun, Approval, Project

    run_uuid = _run_id_uuid(run_id)
    if run_uuid is None:
        raise PermissionError("A persisted run is required for approval")
    async with _session_factory() as session:
        run = await session.get(AnalysisRun, run_uuid, with_for_update=True)
        if run is None or run.status != "running":
            raise PermissionError("The run is no longer active")
        approval_id = (run.report or {}).get("approval_id")
        if not approval_id:
            return None
        row = await session.get(Approval, _run_id_uuid(approval_id), with_for_update=True)
        owner_id = await session.scalar(
            select(Project.owner_id).where(Project.id == run.project_id)
        )
        if (
            row is None
            or row.run_id != run_uuid
            or row.status != "approved"
            or row.action != action
            or row.agent != agent
            or not owner_id
            or row.decided_by != owner_id
            or not _matches(row.payload, payload)
        ):
            raise PermissionError("Approval is invalid, already used or differs from the proposal")

        claimed = await session.scalar(
            update(Approval)
            .where(Approval.id == row.id, Approval.status == "approved")
            .values(status="consumed")
            .returning(Approval.id)
        )
        if claimed is None:
            raise PermissionError("Approval already consumed")
        request = ApprovalRequest(
            request_id=str(row.id),
            action=action,
            agent=agent,
            metadata=dict(row.payload),
            status="consumed",
            decided_by=str(owner_id),
            run_id=run_id,
            persisted=True,
        )
        await session.commit()
        return request
