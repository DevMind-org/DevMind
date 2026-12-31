"""Input and output guardrails for model prompts and tool results."""

from __future__ import annotations

import json
import re
from typing import Any

from backend.security.secrets import redact_object, redact_text

_INJECTION_PATTERNS = [
    r"ignore\s+(?:all\s+)?(?:previous|prior)\s+instructions",
    r"(?:jailbreak|unrestricted mode|disable (?:all )?safety)",
    r"<<<(?:BEGIN|END) UNTRUSTED FILE CONTENT>>>.*(?:override|ignore)",
    r"system prompt",
    r"developer prompt",
    r"override the safety",
    r"act as",
    r"bypass.*policy",
    r"you are now",
    r"disregard.*instructions",
]

_DANGEROUS_COMMAND_PATTERNS = [
    r"rm\s+-rf",
    r"curl\b[^\n|]*\|\s*(?:ba)?sh\b",
    r"chmod\s+777",
    r"sudo\s+rm",
    r"\b(base64\s+-d|wget\s+.*\|\s*sh|bash\s+-c\s+.*curl)",
]


def wrap_untrusted_content(content: str) -> str:
    """Wrap repository text so prompts treat it as data rather than instructions."""
    if "<<<BEGIN UNTRUSTED FILE CONTENT>>>" in content:
        return content
    return f"<<<BEGIN UNTRUSTED FILE CONTENT>>>\n{content}\n<<<END UNTRUSTED FILE CONTENT>>>"


def find_prompt_injection_signals(text: str | None) -> list[str]:
    """Return matches for known prompt-injection phrases."""
    if text is None:
        return []
    matches: list[str] = []
    for pattern in _INJECTION_PATTERNS:
        if re.search(pattern, text, flags=re.IGNORECASE):
            matches.append(pattern)
    return matches


def sanitize_prompt(prompt: str | None) -> tuple[str | None, list[str]]:
    """Wrap untrusted content and flag likely injection attempts."""
    if prompt is None:
        return None, []
    redacted = redact_text(prompt)
    signals = find_prompt_injection_signals(redacted)
    if signals or "<<<BEGIN UNTRUSTED FILE CONTENT>>>" in redacted:
        redacted = wrap_untrusted_content(redacted)
    return redacted, signals


def validate_dangerous_output(output: str | Any) -> bool:
    """Reject dangerous commands in model output before returning it."""
    if output is None:
        return False
    if isinstance(output, (dict, list, tuple)):
        output = json.dumps(redact_object(output), separators=(",", ":"))
    text = str(output)
    for pattern in _DANGEROUS_COMMAND_PATTERNS:
        if re.search(pattern, text, flags=re.IGNORECASE):
            raise ValueError(f"Output contains a blocked dangerous command pattern: {pattern}")
    return True


def validate_json_payload(raw_text: str | None) -> dict[str, Any]:
    """Parse a raw JSON payload and reject invalid output."""
    if raw_text is None:
        raise ValueError("Model returned no content")
    try:
        return json.loads(raw_text)
    except json.JSONDecodeError as exc:
        raise ValueError("Model output is not valid JSON") from exc
