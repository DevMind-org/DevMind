"""Async Ollama client with bounded retries and typed responses."""

import asyncio
import json
import time
from typing import Any, TypeVar

import httpx
from pydantic import BaseModel, ValidationError

from backend.app.config import Settings, get_settings
from models.serving.model_config import AVAILABLE_MODELS, DEFAULT_MODEL
from models.serving.schemas import LLMResponse

T = TypeVar("T", bound=BaseModel)
MAX_RETRIES = 1


class OllamaError(RuntimeError):
    """Base error for Ollama request and response failures."""


class OllamaConnectionError(OllamaError):
    """Ollama could not be reached within the configured retry limit."""


class OllamaResponseError(OllamaError):
    """Ollama returned a response that does not match the expected schema."""


def _validate_model(model: str | None) -> str:
    """Reject model tags not declared in the local model configuration."""
    selected_model = model or DEFAULT_MODEL
    if selected_model not in AVAILABLE_MODELS:
        raise ValueError(f"Unsupported model. Choose one of: {', '.join(AVAILABLE_MODELS)}")
    return selected_model


def _chat_payload(
    prompt: str,
    system: str | None,
    model: str,
    params: dict[str, Any],
) -> dict[str, Any]:
    """Build the Ollama chat payload from messages and generation options."""
    format_schema = params.pop("format", None)
    messages = []
    if system:
        messages.append({"role": "system", "content": system})
    messages.append({"role": "user", "content": prompt})

    payload: dict[str, Any] = {
        "model": model,
        "messages": messages,
        "stream": False,
        "think": False,
    }
    if format_schema is not None:
        payload["format"] = format_schema
    if params:
        payload["options"] = params
    return payload


async def _post_chat(
    client: httpx.AsyncClient,
    url: str,
    payload: dict[str, Any],
) -> dict[str, Any]:
    """Send a chat request, retrying one transient connection/server failure."""
    for attempt in range(MAX_RETRIES + 1):
        try:
            response = await client.post(url, json=payload)
        except httpx.ReadTimeout as error:
            # Inference was submitted. Replaying it can double the latency and compute.
            raise OllamaConnectionError("Ollama generation timed out") from error
        except httpx.TimeoutException as error:
            if attempt == MAX_RETRIES:
                raise OllamaConnectionError("Ollama request timed out") from error
            await asyncio.sleep(0.1)
            continue
        except httpx.RequestError as error:
            if attempt == MAX_RETRIES:
                raise OllamaConnectionError("Could not connect to Ollama") from error
            await asyncio.sleep(0.1)
            continue

        if response.is_server_error:
            if attempt == MAX_RETRIES:
                raise OllamaConnectionError(
                    f"Ollama returned a server error (HTTP {response.status_code})"
                )
            await asyncio.sleep(0.1)
            continue
        if response.is_error:
            raise OllamaError(f"Ollama rejected the request (HTTP {response.status_code})")

        try:
            data = response.json()
        except (json.JSONDecodeError, ValueError) as error:
            raise OllamaResponseError("Ollama returned invalid JSON") from error
        if not isinstance(data, dict):
            raise OllamaResponseError("Ollama returned an invalid response")
        return data

    raise OllamaConnectionError("Ollama request failed")


def _parse_response(data: dict[str, Any], model: str, latency_ms: int) -> LLMResponse:
    """Validate Ollama's chat response and expose usage metadata."""
    message = data.get("message")
    if not isinstance(message, dict) or not isinstance(message.get("content"), str):
        raise OllamaResponseError("Ollama response is missing message text")

    prompt_tokens = data.get("prompt_eval_count")
    completion_tokens = data.get("eval_count")
    if (
        not isinstance(prompt_tokens, int)
        or isinstance(prompt_tokens, bool)
        or prompt_tokens < 0
        or not isinstance(completion_tokens, int)
        or isinstance(completion_tokens, bool)
        or completion_tokens < 0
    ):
        raise OllamaResponseError("Ollama response is missing valid token counts")

    return LLMResponse(
        text=message["content"],
        model=model,
        prompt_tokens=prompt_tokens,
        completion_tokens=completion_tokens,
        latency_ms=latency_ms,
    )


async def generate(
    prompt: str,
    system: str | None = None,
    model: str | None = None,
    *,
    settings: Settings | None = None,
    http_client: httpx.AsyncClient | None = None,
    **params: Any,
) -> LLMResponse:
    """Generate a response from an allow-listed local Ollama model."""
    if not prompt.strip():
        raise ValueError("Prompt must not be empty")

    selected_model = _validate_model(model)
    current_settings = settings or get_settings()
    payload = _chat_payload(prompt, system, selected_model, dict(params))
    url = f"{current_settings.ollama_base_url.rstrip('/')}/api/chat"

    started_at = time.perf_counter()
    if http_client is None:
        timeout = httpx.Timeout(current_settings.ollama_timeout_seconds, connect=5.0)
        async with httpx.AsyncClient(timeout=timeout) as client:
            data = await _post_chat(client, url, payload)
    else:
        data = await _post_chat(http_client, url, payload)
    latency_ms = round((time.perf_counter() - started_at) * 1000)
    return _parse_response(data, selected_model, latency_ms)


async def generate_json(prompt: str, schema: type[T], *, model: str | None = None) -> T:
    """Generate and validate structured JSON, retrying once after malformed output."""
    schema_json = schema.model_json_schema()
    system = (
        "Return only a JSON object that conforms to this JSON Schema. "
        f"Do not include Markdown or additional text.\n{json.dumps(schema_json)}"
    )
    retry_prompt = prompt
    for attempt in range(MAX_RETRIES + 1):
        response = await generate(
            retry_prompt,
            system=system,
            model=model,
            format=schema_json,
            temperature=0,
        )
        try:
            return schema.model_validate_json(response.text)
        except (ValidationError, ValueError) as error:
            if attempt == MAX_RETRIES:
                raise OllamaResponseError(
                    "Ollama response did not match the requested JSON schema"
                ) from error
            retry_prompt = (
                f"{prompt}\n\nYour previous response was invalid. "
                "Return a corrected JSON object matching the requested schema."
            )

    raise OllamaResponseError("Ollama could not produce valid structured output")
