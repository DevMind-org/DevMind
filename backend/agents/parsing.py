"""Shared defensive parsing helpers for small-model JSON output."""

from __future__ import annotations

import json
from typing import Any

SEVERITY_ALIASES = {
    "info": "low",
    "informational": "low",
    "minor": "low",
    "trivial": "low",
    "warning": "medium",
    "moderate": "medium",
    "normal": "medium",
    "error": "high",
    "major": "high",
    "important": "high",
    "severe": "critical",
    "blocker": "critical",
    "critical": "critical",
}

SEVERITIES = {"low", "medium", "high", "critical"}


def extract_json_object(raw_text: str) -> dict[str, Any] | None:
    """Extract a JSON object from raw model text, including fenced Markdown."""
    try:
        parsed = json.loads(raw_text)
    except json.JSONDecodeError:
        start = raw_text.find("{")
        if start < 0:
            return None
        try:
            parsed, _ = json.JSONDecoder().raw_decode(raw_text[start:])
        except (json.JSONDecodeError, ValueError):
            return None
    return parsed if isinstance(parsed, dict) else None


def normalize_severity(value: Any, default: str = "medium") -> str:
    """Coerce common severity spellings into the strict schema values."""
    text = str(value or default).strip().lower()
    text = SEVERITY_ALIASES.get(text, text)
    return text if text in SEVERITIES else default


def clamp_line(value: Any) -> int:
    """Return a positive line number, defaulting to 1 for unusable values."""
    try:
        number = int(value)
    except (TypeError, ValueError):
        return 1
    return max(1, number)


def as_string_list(value: Any) -> list[str]:
    """Accept a string or a list and return a bounded list of strings."""
    if isinstance(value, str):
        return [value] if value.strip() else []
    if not isinstance(value, list):
        return []
    return [str(item) for item in value if str(item).strip()][:100]


def safe_relative_path(value: Any) -> str | None:
    """Normalize a repository-relative path and reject traversal or absolute paths."""
    if not isinstance(value, str):
        return None
    path = value.replace("\\", "/").strip().lstrip("/")
    if not path or ".." in path.split("/") or "\x00" in path:
        return None
    return path
