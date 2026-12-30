"""Approval queue for sensitive actions."""

from __future__ import annotations

import logging
from dataclasses import dataclass, field
from threading import Lock
from typing import Any
from uuid import UUID, uuid4

logger = logging.getLogger(__name__)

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

    def consume_approved(self, *, action: str, run_id: str | None) -> ApprovalRequest | None:
        """Consume one approved in-memory request for an action and run."""
        with self._lock:
            for request in self._requests.values():
                if (
                    request.status == "approved"
                    and request.action == action
                    and request.run_id == run_id
                ):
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
            if request is None:
                return None
            request.status = "approved" if approved else "rejected"
            if by is not None:
                request.metadata["approved_by"] = by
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

    try:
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
                status="pending",
                run_id=run_id,
            )
    except Exception:  # pragma: no cover - defensive fallback for local runs
        logger.exception("Could not persist approval request; using in-memory store")
        return approval_store.create(
            action=action,
            agent=agent,
            metadata=metadata,
            run_id=run_id,
        )


async def consume_approved_request(
    *,
    action: str,
    run_id: str | None,
) -> ApprovalRequest | None:
    """Consume one previously approved request so a resumed run can proceed once."""
    if _session_factory is None:
        return approval_store.consume_approved(action=action, run_id=run_id)

    run_uuid = _run_id_uuid(run_id)
    if run_uuid is None:
        return approval_store.consume_approved(action=action, run_id=run_id)

    try:
        from sqlalchemy import select

        from backend.app.models import Approval

        async with _session_factory() as session:
            row = await session.scalar(
                select(Approval)
                .where(
                    Approval.run_id == run_uuid,
                    Approval.action == action,
                    Approval.status == "approved",
                )
                .order_by(Approval.decided_at.asc())
                .limit(1)
            )
            if row is None:
                return None
            row.status = "consumed"
            await session.commit()
            return ApprovalRequest(
                request_id=str(row.id),
                action=row.action,
                agent=row.agent,
                metadata=dict(row.payload or {}),
                status="consumed",
                run_id=run_id,
            )
    except Exception:  # pragma: no cover - defensive fallback for local runs
        logger.exception("Could not consume approved request from the database")
        return approval_store.consume_approved(action=action, run_id=run_id)
