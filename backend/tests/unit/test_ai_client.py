import json

import httpx
import pytest
from fastapi import HTTPException

from app.core.config import settings
from app.core.constants import HarassmentCategory, Severity
from app.services import ai_client

REAL_CLIENT = httpx.Client
GOOD_CLASSIFY = {
    "category": "blackmail",
    "severity": "high",
    "confidence": 0.87,
    "language": "roman_urdu",
    "model_version": "clf-1.0",
    "scores": {"blackmail": 0.87},
}


def use_handler(monkeypatch, handler):
    transport = httpx.MockTransport(handler)
    monkeypatch.setattr(
        ai_client.httpx, "Client", lambda **kwargs: REAL_CLIENT(transport=transport, **kwargs)
    )


def test_classify_sends_the_text_and_reads_the_answer(monkeypatch):
    seen = {}

    def handler(request: httpx.Request) -> httpx.Response:
        seen["path"], seen["body"] = request.url.path, json.loads(request.content)
        return httpx.Response(200, json=GOOD_CLASSIFY)

    use_handler(monkeypatch, handler)
    result = ai_client.classify_text("hello")
    assert seen == {"path": "/classify", "body": {"text": "hello"}}
    assert result.category == HarassmentCategory.BLACKMAIL
    assert result.severity == Severity.HIGH and result.scores == {"blackmail": 0.87}


def test_api_key_is_sent_only_when_configured(monkeypatch):
    headers = []

    def handler(request: httpx.Request) -> httpx.Response:
        headers.append(request.headers.get("x-api-key"))
        return httpx.Response(200, json=GOOD_CLASSIFY)

    use_handler(monkeypatch, handler)
    ai_client.classify_text("a")
    monkeypatch.setattr(settings, "AI_SERVICE_API_KEY", "secret-key")
    ai_client.classify_text("b")
    assert headers == [None, "secret-key"]


def test_ocr_sends_the_file_and_reads_the_answer(monkeypatch):
    def handler(request: httpx.Request) -> httpx.Response:
        assert request.url.path == "/ocr" and b"evidence.png" in request.content
        return httpx.Response(200, json={"text": "hi", "model_version": "ocr-1.0"})

    use_handler(monkeypatch, handler)
    result = ai_client.run_ocr(b"image-bytes", "evidence.png", "image/png")
    assert result.text == "hi" and result.model_version == "ocr-1.0"


@pytest.mark.parametrize(
    "response",
    [
        httpx.Response(500, text="boom"),
        httpx.Response(200, content=b"not json"),
        httpx.Response(200, json={**GOOD_CLASSIFY, "category": "unknown-category"}),
        httpx.Response(200, json={**GOOD_CLASSIFY, "confidence": 1.5}),
    ],
)
def test_bad_answers_become_a_502(monkeypatch, response):
    use_handler(monkeypatch, lambda request: response)
    with pytest.raises(HTTPException) as error:
        ai_client.classify_text("hello")
    assert error.value.status_code == 502


@pytest.mark.parametrize("failure", [httpx.ConnectError("refused"), httpx.ConnectTimeout("slow")])
def test_an_unreachable_service_becomes_a_503(monkeypatch, failure):
    def handler(request: httpx.Request):
        raise failure

    use_handler(monkeypatch, handler)
    with pytest.raises(HTTPException) as error:
        ai_client.classify_text("hello")
    assert error.value.status_code == 503
    assert "127.0.0.1" not in str(error.value.detail)  # internal addresses are not exposed