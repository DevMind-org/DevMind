"""Development-only local model test route."""

from typing import Annotated

from fastapi import APIRouter, Depends, HTTPException, status
from pydantic import BaseModel, Field

from backend.app.config import Settings, get_settings
from backend.app.schemas.llm import LLMTestRequest, LLMTestResponse
from models.serving.client import OllamaError, generate

router = APIRouter(prefix="/llm", tags=["llm"])


class _ModelListItem(BaseModel):
    """One Ollama model entry in OpenAI-compatible list format."""

    id: str
    object: str = "model"
    created: int = 0
    owned_by: str = "library"


class _ModelListResponse(BaseModel):
    """OpenAI-compatible `GET /v1/models` payload."""

    object: str = "list"
    data: list[_ModelListItem] = Field(default_factory=list)


@router.get("/v1/models", response_model=_ModelListResponse)
async def list_models(settings: Settings = Depends(get_settings)) -> _ModelListResponse:
    """List locally served Ollama models (OpenAI-compatible shape).

    Some clients probe `/v1/models` against the API port; answer from
    Ollama instead of 404 so those probes succeed silently.
    """
    import httpx

    base = settings.ollama_base_url.rstrip("/")
    try:
        async with httpx.AsyncClient(timeout=5) as client:
            response = await client.get(f"{base}/v1/models")
            response.raise_for_status()
            payload = response.json()
    except Exception:  # noqa: BLE001 - Ollama down: honest empty list, logged by caller
        return _ModelListResponse(data=[])

    items: list[_ModelListItem] = []
    for entry in payload.get("data", []) if isinstance(payload, dict) else []:
        if not isinstance(entry, dict) or not entry.get("id"):
            continue
        items.append(
            _ModelListItem(
                id=str(entry["id"]),
                created=int(entry.get("created") or 0),
                owned_by=str(entry.get("owned_by") or "library"),
            )
        )
    return _ModelListResponse(data=items)


@router.post("/test", response_model=LLMTestResponse)
async def test_model(
    request: LLMTestRequest,
    settings: Annotated[Settings, Depends(get_settings)],
) -> LLMTestResponse:
    """Send a prompt to a configured local model in development only."""
    if settings.app_env != "development":
        raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail="Not found")

    try:
        response = await generate(
            request.prompt,
            system=request.system,
            model=request.model,
            settings=settings,
            temperature=request.temperature,
            num_predict=request.num_predict,
        )
    except OllamaError as error:
        raise HTTPException(
            status_code=status.HTTP_502_BAD_GATEWAY,
            detail=str(error),
        ) from error

    return LLMTestResponse.model_validate(response.model_dump())
