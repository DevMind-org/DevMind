"""Analysis run request and response schemas."""

from datetime import datetime
from typing import Literal
from uuid import UUID

from pydantic import BaseModel, ConfigDict, Field, model_validator

from backend.agents.prompt_options import OPTIONS
from backend.agents.adapter_tasks import AdapterTask, AGENTS


TargetAgent = Literal[
    "code_analysis",
    "review",
    "test_generation",
    "debug",
    "quality",
    "devops",
    "documentation",
]

# Only offer previous outputs that are actually consumed by this agent.
HANDOFF_INPUTS = {
    "code_analysis": (),
    "review": ("code_analysis",),
    "test_generation": ("code_analysis",),
    "debug": ("code_analysis", "test_generation"),
    "quality": (),
    "devops": ("code_analysis", "review", "test_generation"),
    "documentation": ("code_analysis", "review"),
}


ADAPTER_INPUTS = {
    **HANDOFF_INPUTS,
    "test_generation": ("code_analysis", "review"),
    "debug": ("test_generation",),
    "quality": ("code_analysis", "test_generation"),
    "documentation": ("code_analysis", "review", "test_generation", "quality"),
    "devops": ("code_analysis", "review", "test_generation", "quality"),
}


class AnalysisRunCreate(BaseModel):
    """Request to start an analysis for an owned project."""

    engine: Literal["ollama", "adapter"] = "ollama"
    adapter_task: AdapterTask | None = None
    preview: bool = False
    test_route: Literal["t2", "t2_ft"] = "t2"
    project_id: UUID
    target_agent: TargetAgent | None = None
    context_run_id: UUID | None = None
    input_handoffs: dict[TargetAgent, UUID | Literal["latest"] | None] | None = Field(
        default=None,
        description="Choose outputs by producer. An empty object ignores all previous runs.",
    )
    prompt_option: str = "default"

    @model_validator(mode="after")
    def supported_option(self):
        if self.adapter_task:
            if (
                self.engine != "adapter"
                or self.preview
                or self.context_run_id
                or self.input_handoffs is not None
                or self.prompt_option != "default"
            ):
                raise ValueError("A single adapter task only accepts its project and parameters")
            agent = AGENTS[self.adapter_task.key]
            if self.target_agent and self.target_agent != agent:
                raise ValueError("Incompatible task and agent")
            self.target_agent = agent
        if self.preview and (self.target_agent or self.engine != "adapter"):
            raise ValueError("Preview requires the full adapter workflow")
        if self.engine == "adapter" and (self.context_run_id or self.prompt_option != "default"):
            raise ValueError("Use explicit source runs and the adapter prompt")
        if self.input_handoffs is not None:
            if self.context_run_id or not self.target_agent:
                raise ValueError("Handoffs require a target agent and no legacy context run")
            inputs = ADAPTER_INPUTS if self.engine == "adapter" else HANDOFF_INPUTS
            for agent, selected in self.input_handoffs.items():
                if selected is not None and agent not in inputs[self.target_agent]:
                    raise ValueError(f"{self.target_agent} does not consume {agent} output")
        if self.target_agent:
            if self.prompt_option not in OPTIONS[self.target_agent]:
                raise ValueError("Unknown prompt option for this agent")
        elif self.prompt_option != "default" or self.context_run_id:
            raise ValueError("Select an agent for a manual run")
        return self


class AnalysisRunResponse(BaseModel):
    """Public status and structured result for an analysis run."""

    model_config = ConfigDict(from_attributes=True)

    id: UUID
    project_id: UUID
    target_agent: TargetAgent | None
    adapter_key: str | None = None
    prompt_option: str
    source_run_ids: dict[str, UUID]
    status: Literal[
        "pending",
        "running",
        "completed",
        "failed",
        "approval_required",
        "cancelled",
    ]
    report: dict[str, object] | None
    created_at: datetime
    finished_at: datetime | None


class AgentStepResponse(BaseModel):
    """Public persisted lifecycle of one pipeline step."""

    model_config = ConfigDict(from_attributes=True)

    id: UUID
    run_id: UUID
    agent: str
    source_run_ids: dict[str, UUID] = Field(default_factory=dict)
    status: str
    model: str | None
    prompt_version: str | None
    prompt_tokens: int | None
    completion_tokens: int | None
    latency_ms: int | None
    started_at: datetime | None
    finished_at: datetime | None
    created_at: datetime
