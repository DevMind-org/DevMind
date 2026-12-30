"""Typed model-serving response schemas."""

from pydantic import BaseModel, ConfigDict, Field


class LLMResponse(BaseModel):
    """Text and usage metadata returned by a local language model."""

    model_config = ConfigDict(frozen=True)

    text: str
    model: str
    prompt_tokens: int = Field(ge=0)
    completion_tokens: int = Field(ge=0)
    latency_ms: int = Field(ge=0)
