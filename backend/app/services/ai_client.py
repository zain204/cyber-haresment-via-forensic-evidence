import logging
from typing import TypeVar

import httpx
from fastapi import HTTPException, status
from pydantic import BaseModel, Field, ValidationError

from app.core.config import settings
from app.core.constants import HarassmentCategory, Language, Severity

logger = logging.getLogger(__name__)

T = TypeVar("T", bound=BaseModel)


class OcrResponse(BaseModel):
    text: str
    language: Language = Language.UNKNOWN
    confidence: float | None = Field(default=None, ge=0, le=1)
    model_version: str = Field(min_length=1, max_length=50)


class ClassifyResponse(BaseModel):
    category: HarassmentCategory
    severity: Severity
    confidence: float = Field(ge=0, le=1)
    language: Language = Language.UNKNOWN
    model_version: str = Field(min_length=1, max_length=50)
    scores: dict[str, float] | None = None


def _headers() -> dict[str, str]:
    if settings.AI_SERVICE_API_KEY:
        return {"X-API-Key": settings.AI_SERVICE_API_KEY}
    return {}


def _call(path: str, response_model: type[T], **request_kwargs) -> T:
    url = f"{settings.AI_SERVICE_URL.rstrip('/')}{path}"
    try:
        with httpx.Client(timeout=settings.AI_SERVICE_TIMEOUT_SECONDS) as client:
            response = client.post(url, headers=_headers(), **request_kwargs)
    except httpx.RequestError as exc:
        logger.error("AI service request to %s failed: %s", path, exc.__class__.__name__)
        raise HTTPException(
            status_code=status.HTTP_503_SERVICE_UNAVAILABLE,
            detail="The AI service is not available right now",
        ) from exc

    if response.status_code != 200:
        logger.error("AI service returned HTTP %s for %s", response.status_code, path)
        raise HTTPException(
            status_code=status.HTTP_502_BAD_GATEWAY,
            detail="The AI service could not process this request",
        )

    try:
        return response_model.model_validate(response.json())
    except (ValueError, ValidationError) as exc:
        logger.error("AI service returned an invalid response for %s", path)
        raise HTTPException(
            status_code=status.HTTP_502_BAD_GATEWAY,
            detail="The AI service returned an invalid response",
        ) from exc


def run_ocr(data: bytes, filename: str, mime_type: str) -> OcrResponse:
    return _call("/ocr", OcrResponse, files={"file": (filename, data, mime_type)})


def classify_text(text: str) -> ClassifyResponse:
    return _call("/classify", ClassifyResponse, json={"text": text})