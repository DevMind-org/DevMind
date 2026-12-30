"""Typed outputs for the DevOps agent."""

from typing import Literal

from pydantic import BaseModel, Field


class ReadinessItem(BaseModel):
    """One deployment-readiness checklist item."""

    item: str
    status: Literal["ok", "partial", "missing"] = "missing"
    notes: str = ""


class StaticFinding(BaseModel):
    """One local, evidence-backed DevOps observation (no remote execution)."""

    rule_id: str
    file: str
    line: int = Field(default=1, ge=1)
    severity: str = "medium"
    message: str = ""
    source: str = "devops-static"


class DevOpsResult(BaseModel):
    """Structured DevOps assessment and proposed GitHub action text."""

    ci_workflow_suggestions: list[str] = Field(default_factory=list)
    dockerfile_observations: list[str] = Field(default_factory=list)
    deployment_readiness: list[ReadinessItem] = Field(default_factory=list)
    proposed_pr_comment: str = ""
    # Deterministic local checks (inventory + findings). Optional in the
    # LLM schema so the model never has to invent them; code fills them.
    static_findings: list[StaticFinding] = Field(default_factory=list)
    inventory: dict = Field(default_factory=dict)


def empty_devops_result() -> DevOpsResult:
    """Return a valid empty assessment when model output cannot be parsed."""
    return DevOpsResult()
