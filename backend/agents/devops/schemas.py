"""Typed outputs for the DevOps agent."""

from typing import Literal

from pydantic import BaseModel, Field


class ReadinessItem(BaseModel):
    """One deployment-readiness checklist item."""

    item: str
    status: Literal["ok", "partial", "missing"] = "missing"
    notes: str = ""


class DevOpsResult(BaseModel):
    """Structured DevOps assessment and proposed GitHub action text."""

    ci_workflow_suggestions: list[str] = Field(default_factory=list)
    dockerfile_observations: list[str] = Field(default_factory=list)
    deployment_readiness: list[ReadinessItem] = Field(default_factory=list)
    proposed_pr_comment: str = ""


def empty_devops_result() -> DevOpsResult:
    """Return a valid empty assessment when model output cannot be parsed."""
    return DevOpsResult()
