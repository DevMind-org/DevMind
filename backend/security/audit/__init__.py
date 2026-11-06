"""Append-only audit logging helpers."""

from __future__ import annotations

import json
from datetime import datetime, timezone
from pathlib import Path
from typing import Any

from backend.security.secrets import redact_object


class AuditLogger:
    """Persist a JSON-line audit trail of security decisions."""

    def __init__(self, log_path: str | Path | None = None) -> None:
        self.log_path = Path(log_path) if log_path else Path(__file__).resolve().with_name("audit.log")
        self.log_path.parent.mkdir(parents=True, exist_ok=True)

    def log_event(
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
        """Append a redacted event to the audit log and return the stored payload."""
        entry = {
            "timestamp": datetime.now(timezone.utc).isoformat(),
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
        return entry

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
