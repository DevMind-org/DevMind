"""Schemas for the development-only model test endpoint."""

from typing import Literal

from pydantic import BaseModel, ConfigDict, Field

from models.serving.model_config import DEFAULT_MODEL, PHI4_MINI_MODEL
from models.serving.schemas import LLMResponse


class LLMTestRequest(BaseModel):
    """Prompt and generation options for a local model test."""

    model_config = ConfigDict(extra="forbid")

    prompt: str = Field(min_length=1, max_length=20_000)
    system: str | None = Field(default=None, max_length=5_000)
    model: Literal[DEFAULT_MODEL, PHI4_MINI_MODEL] = DEFAULT_MODEL
    temperature: float = Field(default=0, ge=0, le=2)
    num_predict: int = Field(default=250, ge=1, le=8192)


class LLMTestResponse(LLMResponse):
    """Response from a model test request."""
