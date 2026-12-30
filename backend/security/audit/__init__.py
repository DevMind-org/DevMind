"""Append-only audit logging helpers."""

from __future__ import annotations

import json
import logging
from datetime import UTC, datetime
from pathlib import Path
from typing import Any
from uuid import UUID

from backend.security.secrets import redact_object

logger = logging.getLogger(__name__)

_session_factory: Any | None = None


def configure_audit_session_factory(session_factory: Any | None) -> None:
    """Configure optional database persistence for audit events."""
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


class AuditLogger:
    """Persist a JSON-line audit trail of security decisions."""

    def __init__(self, log_path: str | Path | None = None) -> None:
        self.log_path = Path(log_path) if log_path else Path(__file__).resolve().with_name("audit.log")
        self.log_path.parent.mkdir(parents=True, exist_ok=True)

    async def log_event(
        self,
        *,
        run_id: str | None,
        agent: str | None,
        action: str,
        decision: str,
        status: str,
        args: Any | None = None,
        result: Any | None = None,
    ) -> dict[str, Any]:
        """Append a redacted event to the log and optional database, then return it."""
        entry = {
            "timestamp": datetime.now(UTC).isoformat(),
            "run_id": run_id,
            "agent": agent,
            "action": action,
            "decision": decision,
            "status": status,
            "args": redact_object(args or {}),
            "result": redact_object(result or {}),
        }
        with self.log_path.open("a", encoding="utf-8") as handle:
            handle.write(json.dumps(entry, separators=(",", ":"), sort_keys=True))
            handle.write("\n")
        await self._persist(entry)
        return entry

    async def _persist(self, entry: dict[str, Any]) -> None:
        """Best-effort database persistence; audit failures never break a run."""
        if _session_factory is None:
            return
        try:
            from backend.app.models import AuditLog

            async with _session_factory() as session:
                session.add(
                    AuditLog(
                        run_id=_run_id_uuid(entry.get("run_id")),
                        agent=str(entry.get("agent") or "default"),
                        action=str(entry.get("action") or "unknown"),
                        args_redacted=entry.get("args") if isinstance(entry.get("args"), dict) else {},
                        decision=str(entry.get("decision") or "unknown"),
                        status=str(entry.get("status") or "unknown"),
                    )
                )
                await session.commit()
        except Exception:  # pragma: no cover - defensive fallback for local runs
            logger.exception("Could not persist audit event to the database")

    def read_events(self) -> list[dict[str, Any]]:
        """Read all JSON lines from the log file."""
        if not self.log_path.exists():
            return []
        events: list[dict[str, Any]] = []
        with self.log_path.open("r", encoding="utf-8") as handle:
            for line in handle:
                text = line.strip()
                if text:
                    try:
                        events.append(json.loads(text))
                    except json.JSONDecodeError:
                        continue
        return events


def create_audit_logger() -> AuditLogger:
    """Build the default app-wide audit logger."""
    return AuditLogger()
