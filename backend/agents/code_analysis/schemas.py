"""Typed code-analysis agent inputs and outputs."""

from typing import Literal

from pydantic import BaseModel, Field


class Finding(BaseModel):
    """One issue reported in a source file."""

    file: str
    line: int = Field(ge=1)
    severity: Literal["low", "medium", "high", "critical"]
    message: str
    # Provenance (additive, backward compatible): semgrep is primary.
    source: str = "ai"
    rule_id: str | None = None
    category: str | None = None
    ai_explanation: str | None = None


class DetectedTechnology(BaseModel):
    """One technology detected from file evidence (no LLM involved)."""

    name: str
    kind: str = "language"
    evidence: list[str] = Field(default_factory=list)


class CodeAnalysisResult(BaseModel):
    """Structured result returned by the code-analysis graph."""

    summary: str
    findings: list[Finding] = Field(default_factory=list)
    complexity_notes: list[str] = Field(default_factory=list)
    technologies_detected: list[DetectedTechnology] = Field(default_factory=list)


def empty_analysis_result() -> CodeAnalysisResult:
    """Return a valid empty result for malformed model output."""
    return CodeAnalysisResult(summary="", findings=[], complexity_notes=[])
