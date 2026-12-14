"""Typed inputs and outputs for the code-review agent."""

from typing import Literal

from pydantic import BaseModel, Field


class ReviewComment(BaseModel):
    """One actionable review comment tied to a file and line."""

    file: str
    line: int = Field(ge=1)
    severity: Literal["low", "medium", "high", "critical"]
    message: str


class ReviewResult(BaseModel):
    """Structured review produced by the review agent."""

    comments: list[ReviewComment] = Field(default_factory=list)
    verdict: Literal["approve", "request_changes", "comment"] = "comment"
    maintainability_notes: list[str] = Field(default_factory=list)


def empty_review_result() -> ReviewResult:
    """Return a valid empty review when model output cannot be parsed."""
    return ReviewResult()
