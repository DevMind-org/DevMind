"""Development-only local model test route."""

from typing import Annotated

from fastapi import APIRouter, Depends, HTTPException, status

from backend.app.config import Settings, get_settings
from backend.app.schemas.llm import LLMTestRequest, LLMTestResponse
from models.serving.client import OllamaError, generate

router = APIRouter(prefix="/llm", tags=["llm"])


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
