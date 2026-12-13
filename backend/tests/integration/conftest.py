"""Fixtures for tests that use the real application and a PostgreSQL test database."""

import itertools
from dataclasses import dataclass
from io import BytesIO

import pytest
from fastapi.testclient import TestClient
from PIL import Image
from sqlalchemy import text
from sqlalchemy.engine import make_url

import app.models  # noqa: F401  (registers every model with SQLAlchemy)
from app.core import storage
from app.core.config import settings
from app.core.constants import HarassmentCategory, Language, Severity, UserRole
from app.core.database import Base, SessionLocal, engine
from app.main import app as fastapi_app
from app.services import ai_client, user_service

PASSWORD = "Passw0rd123"

CHAT_TEXT = (
    "12/01/2026, 10:15 pm - Messages and calls are end-to-end encrypted. "
    "No one outside of this chat, not even WhatsApp, can read or listen to them.\n"
    "12/01/2026, 10:16 pm - +92 300 1234567: Tum ne baat nahi mani to tumhari photos sab ko bhej dunga\n"
    "12/01/2026, 10:17 pm - +92 300 1234567: Rs. 50,000 bhejo warna dekhna. Mera number 03001234567 hai\n"
    "ya yahan likho: https://example.com/pay\n"
    "13/01/2026, 09:05 am - Ayesha: Mujhe tang karna band karo\n"
)

EMAIL_TEXT = (
    'From: "Unknown Person" <hacker123@example.com>\n'
    "To: victim@example.org\n"
    "Reply-To: other-address@example.net\n"
    "Subject: Last warning\n"
    "Date: Mon, 12 Jan 2026 22:20:00 +0500\n"
    "Message-ID: <abc123@example.com>\n"
    "Received: from mail.example.com ([93.184.216.34]) by mx.example.org with ESMTP; "
    "Mon, 12 Jan 2026 22:20:05 +0500\n"
    "Received: from [192.168.1.5] (unknown [151.101.1.69]) by mail.example.com; "
    "Mon, 12 Jan 2026 22:19:58 +0500\n"
    "Authentication-Results: mx.example.org; spf=fail smtp.mailfrom=example.com; "
    "dkim=none; dmarc=fail\n"
    "Content-Type: text/plain; charset=utf-8\n"
    "\n"
    "Send Rs 100000 or I will leak your pictures. Contact @blackmailer99 or +92 321 7654321\n"
)


@pytest.fixture(scope="session", autouse=True)
def _database():
    url = make_url(settings.DATABASE_URL)
    if "test" not in (url.database or "").lower():
        pytest.exit("Refusing to run: the test database name must contain 'test'.", returncode=2)
    Base.metadata.drop_all(engine)
    Base.metadata.create_all(engine)
    yield
    Base.metadata.drop_all(engine)


@pytest.fixture(autouse=True)
def _clean_state(tmp_path, monkeypatch):
    """Empty every table and send evidence and report files to a temporary folder."""
    names = ", ".join(f'"{table.name}"' for table in Base.metadata.sorted_tables)
    with engine.begin() as conn:
        conn.execute(text(f"TRUNCATE TABLE {names} RESTART IDENTITY CASCADE"))
    monkeypatch.setattr(storage, "EVIDENCE_DIR", tmp_path / "evidence")
    monkeypatch.setattr(storage, "REPORTS_DIR", tmp_path / "reports")


@pytest.fixture
def evidence_dir():
    return storage.EVIDENCE_DIR


@pytest.fixture
def reports_dir():
    return storage.REPORTS_DIR


@pytest.fixture
def client():
    return TestClient(fastapi_app)


@pytest.fixture
def run_sql():
    def _run(sql: str, **params):
        with engine.begin() as conn:
            result = conn.execute(text(sql), params)
            return result.fetchall() if result.returns_rows else None

    return _run


@pytest.fixture
def tamper():
    def _tamper(path):
        """Change one byte in the middle of an encrypted file."""
        data = bytearray(path.read_bytes())
        index = len(data) // 2
        data[index] = ord("A") if data[index] != ord("A") else ord("B")
        path.write_bytes(bytes(data))

    return _tamper


@dataclass
class Actor:
    id: str
    email: str
    password: str
    headers: dict


@pytest.fixture
def login(client):
    def _login(email: str, password: str = PASSWORD) -> dict:
        response = client.post(
            "/api/v1/auth/login", data={"username": email, "password": password}
        )
        assert response.status_code == 200, response.text
        return {"Authorization": f"Bearer {response.json()['access_token']}"}

    return _login


@pytest.fixture
def make_actor(login):
    counter = itertools.count(1)

    def _make(role: UserRole, *, signed_in: bool = True) -> Actor:
        number = next(counter)
        email = f"{role.value}{number}@fyp-tests.org"
        with SessionLocal() as db:
            identity = {"full_name": f"Test {role.value.title()} {number}", "email": email, "password": PASSWORD}
            if role == UserRole.ADMIN:
                user = user_service.create_initial_admin(db, **identity)
            else:
                user = user_service.create_user(db, **identity, role=role)
            user_id = str(user.id)
        return Actor(user_id, email, PASSWORD, login(email) if signed_in else {})

    return _make


@pytest.fixture
def admin(make_actor):
    return make_actor(UserRole.ADMIN)


@pytest.fixture
def investigator(make_actor):
    return make_actor(UserRole.INVESTIGATOR)


@pytest.fixture
def other_investigator(make_actor):
    return make_actor(UserRole.INVESTIGATOR)


@pytest.fixture
def complainant(make_actor):
    return make_actor(UserRole.COMPLAINANT)


@pytest.fixture
def other_complainant(make_actor):
    return make_actor(UserRole.COMPLAINANT)


@pytest.fixture
def new_case(client):
    def _create(actor: Actor, **overrides) -> dict:
        payload = {
            "title": "Harassment through messages",
            "description": "Repeated threatening messages were received.",
        }
        payload.update(overrides)
        response = client.post("/api/v1/cases", json=payload, headers=actor.headers)
        assert response.status_code == 201, response.text
        return response.json()

    return _create


@pytest.fixture
def assign(client, admin):
    def _assign(case_id: str, investigator_actor: Actor) -> dict:
        response = client.post(
            f"/api/v1/cases/{case_id}/assignments",
            json={"investigator_id": investigator_actor.id},
            headers=admin.headers,
        )
        assert response.status_code == 201, response.text
        return response.json()

    return _assign


@pytest.fixture
def upload(client):
    def _upload(actor, case_id, filename, content, platform="whatsapp", **form):
        return client.post(
            f"/api/v1/cases/{case_id}/evidence",
            headers=actor.headers if actor else {},
            files={"file": (filename, content, "application/octet-stream")},
            data={"source_platform": platform, **form},
        )

    return _upload


@pytest.fixture
def chat_bytes() -> bytes:
    return CHAT_TEXT.encode("utf-8")


@pytest.fixture
def email_bytes() -> bytes:
    return EMAIL_TEXT.encode("utf-8")


@pytest.fixture
def png_bytes() -> bytes:
    buffer = BytesIO()
    Image.new("RGB", (10, 10), "white").save(buffer, "PNG")
    return buffer.getvalue()


@pytest.fixture
def chat_evidence(complainant, new_case, upload, chat_bytes) -> dict:
    case = new_case(complainant)
    response = upload(complainant, case["id"], "chat.txt", chat_bytes)
    assert response.status_code == 201, response.text
    return {"case": case, "evidence": response.json()}


@pytest.fixture
def fake_ai(monkeypatch) -> dict:
    """Replace the AI service. The returned dict records what was sent to it."""
    calls = {"ocr": 0, "classify": []}

    def classify(text_value: str):
        calls["classify"].append(text_value)
        return ai_client.ClassifyResponse(
            category=HarassmentCategory.BLACKMAIL,
            severity=Severity.HIGH,
            confidence=0.9,
            language=Language.ROMAN_URDU,
            model_version="fake-1.0",
            scores={"blackmail": 0.9, "threat": 0.05},
        )

    def ocr(data: bytes, filename: str, mime_type: str):
        calls["ocr"] += 1
        return ai_client.OcrResponse(
            text="tum paisay bhejo warna photos viral kar dunga",
            language=Language.ROMAN_URDU,
            confidence=0.8,
            model_version="fake-ocr-1.0",
        )

    monkeypatch.setattr(ai_client, "classify_text", classify)
    monkeypatch.setattr(ai_client, "run_ocr", ocr)
    return calls
