"""Tests for the async Ollama client and development endpoint."""

import json

import httpx
import pytest
from pydantic import BaseModel

from backend.app.config import Settings, get_settings
from backend.app.main import app
from backend.app.routers import llm as llm_router
from models.serving import client as ollama_client
from models.serving.model_config import AVAILABLE_MODELS, DEFAULT_MODEL, PHI4_MINI_MODEL
from models.serving.schemas import LLMResponse


def make_settings(**overrides: object) -> Settings:
    """Create isolated Ollama client settings for tests."""
    return Settings(
        jwt_secret="test-secret-that-is-long-enough-for-the-tests",
        ollama_base_url="http://ollama.test/",
        ollama_timeout_seconds=1,
        **overrides,
    )


def ollama_response(model: str, text: str = "generated") -> dict[str, object]:
    """Build a representative non-streaming Ollama chat response."""
    return {
        "model": model,
        "message": {"role": "assistant", "content": text},
        "prompt_eval_count": 12,
        "eval_count": 7,
    }


@pytest.mark.parametrize("model", [DEFAULT_MODEL, PHI4_MINI_MODEL])
async def test_generate_sends_configured_model_and_returns_usage(model: str) -> None:
    """The client returns typed output and usage for each configured model."""
    requests: list[httpx.Request] = []

    def handler(request: httpx.Request) -> httpx.Response:
        requests.append(request)
        return httpx.Response(200, json=ollama_response(model))

    async with httpx.AsyncClient(transport=httpx.MockTransport(handler)) as client:
        result = await ollama_client.generate(
            "hello",
            system="be concise",
            model=model,
            settings=make_settings(),
            http_client=client,
            temperature=0.25,
            num_predict=64,
        )

    payload = json.loads(requests[0].content)
    assert str(requests[0].url) == "http://ollama.test/api/chat"
    assert payload["model"] == model
    assert payload["messages"] == [
        {"role": "system", "content": "be concise"},
        {"role": "user", "content": "hello"},
    ]
    assert payload["options"] == {"temperature": 0.25, "num_predict": 64}
    assert isinstance(result, LLMResponse)
    assert result.text == "generated"
    assert result.model == model
    assert result.prompt_tokens == 12
    assert result.completion_tokens == 7
    assert result.latency_ms >= 0


async def test_generate_rejects_unconfigured_models_without_network_call() -> None:
    """Only model tags from model_config.py can be selected."""
    with pytest.raises(ValueError, match="Unsupported model"):
        await ollama_client.generate(
            "hello",
            model="unconfigured-model",
            settings=make_settings(),
        )

    assert len(AVAILABLE_MODELS) == 2


async def test_generate_retries_one_connection_error() -> None:
    """A transient connection error is retried once before succeeding."""
    attempts = 0

    def handler(_request: httpx.Request) -> httpx.Response:
        nonlocal attempts
        attempts += 1
        if attempts == 1:
            raise httpx.ConnectError("unavailable")
        return httpx.Response(200, json=ollama_response(DEFAULT_MODEL))

    async with httpx.AsyncClient(transport=httpx.MockTransport(handler)) as client:
        result = await ollama_client.generate(
            "hello",
            settings=make_settings(),
            http_client=client,
        )

    assert attempts == 2
    assert result.text == "generated"


async def test_no_replay_after_generation_read_timeout() -> None:
    attempts = 0

    def timeout(_request: httpx.Request) -> httpx.Response:
        nonlocal attempts
        attempts += 1
        raise httpx.ReadTimeout("model still generating")

    async with httpx.AsyncClient(transport=httpx.MockTransport(timeout)) as client:
        with pytest.raises(ollama_client.OllamaConnectionError, match="generation timed out"):
            await ollama_client.generate("hello", settings=make_settings(), http_client=client)
    assert attempts == 1


async def test_generate_returns_clear_error_after_connection_retries() -> None:
    """Connection failures surface a stable client error after one retry."""
    attempts = 0

    def handler(_request: httpx.Request) -> httpx.Response:
        nonlocal attempts
        attempts += 1
        raise httpx.ConnectError("private connection details")

    async with httpx.AsyncClient(transport=httpx.MockTransport(handler)) as client:
        with pytest.raises(ollama_client.OllamaConnectionError, match="Could not connect"):
            await ollama_client.generate(
                "hello",
                settings=make_settings(),
                http_client=client,
            )

    assert attempts == 2


async def test_generate_rejects_missing_usage_metadata() -> None:
    """Malformed model responses fail explicitly rather than inventing token counts."""
    async with httpx.AsyncClient(
        transport=httpx.MockTransport(
            lambda _request: httpx.Response(
                200,
                json={"message": {"content": "generated"}},
            )
        )
    ) as client:
        with pytest.raises(ollama_client.OllamaResponseError, match="token counts"):
            await ollama_client.generate(
                "hello",
                settings=make_settings(),
                http_client=client,
            )


class ExamplePayload(BaseModel):
    """Schema used to test defensive structured output parsing."""

    answer: int


async def test_generate_json_retries_invalid_json(monkeypatch: pytest.MonkeyPatch) -> None:
    """Invalid structured output receives one corrective generation attempt."""
    responses = iter(
        [
            LLMResponse(
                text="not json",
                model=DEFAULT_MODEL,
                prompt_tokens=1,
                completion_tokens=1,
                latency_ms=1,
            ),
            LLMResponse(
                text='{"answer": 42}',
                model=DEFAULT_MODEL,
                prompt_tokens=1,
                completion_tokens=1,
                latency_ms=1,
            ),
        ]
    )
    prompts: list[str] = []

    async def fake_generate(prompt: str, **_kwargs: object) -> LLMResponse:
        prompts.append(prompt)
        return next(responses)

    monkeypatch.setattr(ollama_client, "generate", fake_generate)

    result = await ollama_client.generate_json("answer the question", ExamplePayload)

    assert result == ExamplePayload(answer=42)
    assert len(prompts) == 2
    assert "previous response was invalid" in prompts[1]


async def test_llm_test_endpoint_calls_both_allow_listed_models(
    client: httpx.AsyncClient,
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    """The dev endpoint routes model selection and returns populated usage."""
    selected_models: list[str] = []

    async def fake_generate(
        _prompt: str,
        *,
        model: str,
        **_kwargs: object,
    ) -> LLMResponse:
        selected_models.append(model)
        return LLMResponse(
            text=f"response from {model}",
            model=model,
            prompt_tokens=10,
            completion_tokens=5,
            latency_ms=12,
        )

    monkeypatch.setattr(llm_router, "generate", fake_generate)

    for model in (DEFAULT_MODEL, PHI4_MINI_MODEL):
        # OpenAI-compatible probe used by some clients against the API port.
        models = await client.get("/llm/v1/models")
        assert models.status_code == 200
        payload = models.json()
        assert payload["object"] == "list"
        assert all(item["id"] for item in payload["data"])

        response = await client.post("/llm/test", json={"prompt": "hello", "model": model})
        assert response.status_code == 200
        assert response.json()["model"] == model
        assert response.json()["text"] == f"response from {model}"
        assert response.json()["prompt_tokens"] == 10
        assert response.json()["completion_tokens"] == 5
        assert response.json()["latency_ms"] == 12

    assert selected_models == [DEFAULT_MODEL, PHI4_MINI_MODEL]


async def test_llm_test_endpoint_is_dev_only_and_validates_model(
    client: httpx.AsyncClient,
) -> None:
    """The endpoint rejects invalid model tags and is absent outside development."""
    invalid_model = await client.post(
        "/llm/test",
        json={"prompt": "hello", "model": "unconfigured-model"},
    )
    assert invalid_model.status_code == 422

    app.dependency_overrides[get_settings] = lambda: make_settings(app_env="production")
    disabled = await client.post("/llm/test", json={"prompt": "hello"})
    assert disabled.status_code == 404


@pytest.mark.integration
@pytest.mark.parametrize("model", [DEFAULT_MODEL, PHI4_MINI_MODEL])
async def test_local_ollama_integration(model: str) -> None:
    """Optionally verify each installed model against a running host Ollama."""
    response = await ollama_client.generate(
        "Reply with a short greeting.",
        model=model,
    )

    assert response.text
    assert response.model == model
    assert response.prompt_tokens >= 0
    assert response.completion_tokens >= 0
    assert response.latency_ms >= 0
