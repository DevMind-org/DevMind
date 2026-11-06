"""In-memory approval queues for sensitive actions."""

from __future__ import annotations

from dataclasses import dataclass, field
from threading import Lock
from typing import Any


class ApprovalRequiredError(PermissionError):
    """Raised when a tool or action requires a human decision before it can proceed."""


@dataclass
class ApprovalRequest:
    """A pending approval request that pauses a workflow."""

    request_id: str
    action: str
    agent: str
    metadata: dict[str, Any] = field(default_factory=dict)
    status: str = "pending"


class ApprovalStore:
    """Simple thread-safe in-memory store for approval requests."""

    def __init__(self) -> None:
        self._lock = Lock()
        self._requests: dict[str, ApprovalRequest] = {}

    def create(self, *, action: str, agent: str, **metadata: Any) -> ApprovalRequest:
        """Create a new approval request and return it."""
        request_id = f"approval-{len(self._requests) + 1}"
        request = ApprovalRequest(request_id=request_id, action=action, agent=agent, metadata=dict(metadata))
        with self._lock:
            self._requests[request_id] = request
        return request

    def get(self, request_id: str) -> ApprovalRequest | None:
        """Fetch a request by ID."""
        with self._lock:
            return self._requests.get(request_id)

    def list_pending(self) -> list[ApprovalRequest]:
        """Return all pending approvals."""
        with self._lock:
            return [request for request in self._requests.values() if request.status == "pending"]

    def resolve(self, request_id: str, *, approved: bool, by: str | None = None) -> ApprovalRequest | None:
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
