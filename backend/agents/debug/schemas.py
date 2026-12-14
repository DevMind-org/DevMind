"""Typed outputs for the debug agent."""

from pydantic import BaseModel, Field


class FixSuggestion(BaseModel):
    """One proposed fix. It is never applied to the host repository."""

    file: str
    patch: str = ""
    explanation: str = ""
    fixed_content: str | None = None


class DebugPayload(BaseModel):
    """Model output contract for a bounded list of fixes."""

    fixes: list[FixSuggestion] = Field(default_factory=list)


def empty_debug_payload() -> DebugPayload:
    """Return a valid empty payload when model output cannot be parsed."""
    return DebugPayload()
