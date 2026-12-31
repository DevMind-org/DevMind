"""Secret detection and redaction helpers."""

from __future__ import annotations

import re
from collections.abc import Mapping
from typing import Any

_SOURCE_PATTERNS = [
    re.compile(r"(?i)\bbearer\s+[\w.~-]{8,}"),
    re.compile(
        r"""(?i)\b(?:api[_-]?key|access[_-]?token|secret[_-]?key|client_secret)\b['"]?\s*[:=]\s*['"]?[^'"\s,}]+"""
    ),
    re.compile(r"(?i)(?:gh[pousr]_[A-Za-z0-9]{20,}|github_pat_[A-Za-z0-9_]+)"),
    re.compile(r"(?i)(?:sk-[A-Za-z0-9]{16,}|xox[baprs]-[A-Za-z0-9-]+)"),
    re.compile(r"(?i)(?:AKIA[0-9A-Z]{16}|ASIA[0-9A-Z]{16})"),
    re.compile(r"(?i)-----BEGIN [A-Z ]*PRIVATE KEY-----"),
    re.compile(r"(?i)password\s*[:=]\s*['\"]?[^\s,'\"]+"),
]


def has_source_secret(value: str) -> bool:
    """Treat variable assignments as code. Still reject credential literals."""
    return any(pattern.search(value) for pattern in _SOURCE_PATTERNS) or bool(
        re.search(
            r"""(?i)\b[\w]*(?:passw(?:or)?d|secret|token|api_?key|private_key)\b['"]?\s*[:=]\s*['"][^'"\n]+""",
            value,
        )
    )


_SECRET_PATTERNS = [
    *_SOURCE_PATTERNS,
    re.compile(r"(?im)^[A-Z_][A-Z0-9_]*\s*=\s*['\"][^\n]*['\"]?"),
]


def redact_text(value: str | None) -> str | None:
    """Scrub common secret formats from a string."""
    if value is None:
        return None
    redacted = value
    for pattern in _SECRET_PATTERNS:
        redacted = pattern.sub("[REDACTED]", redacted)
    return redacted


def redact_object(value: Any) -> Any:
    """Recursively redact secret-like values in nested containers."""
    if isinstance(value, str):
        return redact_text(value)
    if isinstance(value, Mapping):
        return {str(key): redact_object(item) for key, item in value.items()}
    if isinstance(value, list):
        return [redact_object(item) for item in value]
    if isinstance(value, tuple):
        return tuple(redact_object(item) for item in value)
    return value


def find_secrets(value: Any) -> list[str]:
    """Return matched secret strings for the supplied value."""
    if value is None:
        return []
    text = value if isinstance(value, str) else str(value)
    matches: list[str] = []
    for pattern in _SECRET_PATTERNS:
        for match in pattern.findall(text):
            if isinstance(match, tuple):
                matches.extend(filter(None, match))
            else:
                matches.append(match)
    return matches
