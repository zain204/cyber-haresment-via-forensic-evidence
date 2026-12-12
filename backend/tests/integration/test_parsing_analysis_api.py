import zipfile
from datetime import datetime
from io import BytesIO
from zoneinfo import ZoneInfo

import pytest
from fastapi import HTTPException

from app.core.config import settings
from app.services import ai_client


def url(evidence, suffix=""):
    return f"/api/v1/evidence/{evidence['id']}{suffix}"


def make_zip(files: dict[str, bytes]) -> bytes:
    buffer = BytesIO()
    with zipfile.ZipFile(buffer, "w", zipfile.ZIP_DEFLATED) as archive:
        for name, content in files.items():
            archive.writestr(name, content)
    return buffer.getvalue()


def parse(client, admin, evidence):
    response = client.post(url(evidence, "/parse"), headers=admin.headers)
    assert response.status_code == 200, response.text
    return response.json()


# ---------- parsing ----------

def test_whatsapp_chat_is_parsed(client, admin, complainant, chat_evidence):
    evidence = chat_evidence["evidence"]
    result = parse(client, admin, evidence)
    assert result["parser"] == "whatsapp_chat" and result["message_count"] == 4
    assert {"phone", "url", "amount"} <= set(result["entities_by_type"])
    assert any("timezone" in warning for warning in result["warnings"])

    messages = client.get(url(evidence, "/messages"), headers=complainant.headers).json()
    assert [m["sender"] for m in messages] == [None, "+92 300 1234567", "+92 300 1234567", "Ayesha"]
    assert "https://example.com/pay" in messages[2]["message_text"]
    expected = datetime(2026, 1, 12, 22, 15, tzinfo=ZoneInfo("Asia/Karachi"))
    assert datetime.fromisoformat(messages[0]["sent_at"]) == expected

    phones = client.get(url(evidence, "/entities?entity_type=phone"), headers=admin.headers).json()
    assert "+923001234567" in {item["value"] for item in phones}

    stored = client.get(url(evidence), headers=admin.headers).json()["parsed_metadata"]
    assert stored["parser"] == "whatsapp_chat" and stored["summary"]["date_order"] == "DMY"


def test_parsing_twice_replaces_the_earlier_result(client, admin, chat_evidence):
    evidence = chat_evidence["evidence"]
    first, second = parse(client, admin, evidence), parse(client, admin, evidence)
    assert first["entity_count"] == second["entity_count"]
    assert len(client.get(url(evidence, "/messages"), headers=admin.headers).json()) == 4


def test_only_admins_and_investigators_can_parse(client, complainant, chat_evidence):
    assert client.post(url(chat_evidence["evidence"], "/parse"), headers=complainant.headers).status_code == 403


def test_email_is_parsed_with_header_analysis(client, admin, complainant, new_case, upload, email_bytes):
    case = new_case(complainant)
    evidence = upload(complainant, case["id"], "threat.eml", email_bytes, platform="email").json()
    result = parse(client, admin, evidence)
    assert result["parser"] == "email" and result["message_count"] == 1
    assert {"email", "phone", "username", "amount"} <= set(result["entities_by_type"])

    metadata = client.get(url(evidence), headers=admin.headers).json()["parsed_metadata"]
    analysis = metadata["header_analysis"]
    assert analysis["originating_ip_candidate"]["ip"] == "151.101.1.69"
    assert {"spf_failed", "dmarc_failed", "reply_to_differs_from_sender"} <= set(analysis["flags"])
    assert metadata["summary"]["subject"] == "Last warning"


def test_chat_inside_a_zip_is_parsed(client, admin, complainant, new_case, upload, chat_bytes):
    case = new_case(complainant)
    data = make_zip({"WhatsApp Chat with Test.txt": chat_bytes, "IMG-1.jpg": b"x"})
    evidence = upload(complainant, case["id"], "export.zip", data).json()
    result = parse(client, admin, evidence)
    assert result["message_count"] == 4
    stored = client.get(url(evidence), headers=admin.headers).json()["parsed_metadata"]
    assert stored["summary"]["source_file"] == "WhatsApp Chat with Test.txt"


def test_zip_bomb_is_refused(client, admin, complainant, new_case, upload, monkeypatch):
    monkeypatch.setattr(settings, "MAX_ZIP_UNCOMPRESSED_MB", 1)
    case = new_case(complainant)
    evidence = upload(complainant, case["id"], "bomb.zip", make_zip({"chat.txt": b"a" * 2_000_000})).json()
    assert client.post(url(evidence, "/parse"), headers=admin.headers).status_code == 422


def test_screenshot_metadata_is_read(client, admin, complainant, new_case, upload, png_bytes):
    case = new_case(complainant)
    evidence = upload(complainant, case["id"], "shot.png", png_bytes).json()
    assert parse(client, admin, evidence)["parser"] == "image"
    summary = client.get(url(evidence), headers=admin.headers).json()["parsed_metadata"]["summary"]
    assert summary["width"] == 10 and summary["height"] == 10


def test_files_that_cannot_be_parsed(client, admin, complainant, new_case, upload):
    case = new_case(complainant)
    plain = upload(complainant, case["id"], "notes.txt", b"just some text, not a chat").json()
    assert client.post(url(plain, "/parse"), headers=admin.headers).status_code == 422
    pdf = upload(complainant, case["id"], "doc.pdf", b"%PDF-1.7 content").json()
    assert client.post(url(pdf, "/parse"), headers=admin.headers).status_code == 400


def test_modified_evidence_is_not_parsed(client, admin, chat_evidence, evidence_dir, tamper):
    evidence = chat_evidence["evidence"]
    tamper(next(evidence_dir.glob("*.enc")))
    assert client.post(url(evidence, "/parse"), headers=admin.headers).status_code == 409
    assert client.get(url(evidence), headers=admin.headers).json()["integrity_status"] == "tampered"


# ---------- AI analysis and review ----------

def analyze(client, admin, evidence):
    response = client.post(url(evidence, "/analyze"), headers=admin.headers)
    assert response.status_code == 201, response.text
    return response.json()


def test_chat_analysis_uses_only_real_messages(client, admin, chat_evidence, fake_ai):
    evidence = chat_evidence["evidence"]
    parse(client, admin, evidence)
    result = analyze(client, admin, evidence)
    assert result["category"] == "blackmail" and result["severity"] == "high"
    assert result["review_status"] == "pending" and result["effective_category"] == "blackmail"
    assert result["details"]["messages_analyzed"] == 3 and result["details"]["source"] == "text"

    sent = fake_ai["classify"][0]
    assert "Tum ne baat nahi mani" in sent and "end-to-end encrypted" not in sent
    assert client.get(url(evidence), headers=admin.headers).json()["status"] == "analyzed"


def test_analysis_needs_parsing_first(client, admin, chat_evidence, fake_ai):
    assert client.post(url(chat_evidence["evidence"], "/analyze"), headers=admin.headers).status_code == 409
    assert fake_ai["classify"] == []


def test_screenshot_analysis_uses_ocr(client, admin, complainant, new_case, upload, png_bytes, fake_ai):
    case = new_case(complainant)
    evidence = upload(complainant, case["id"], "shot.png", png_bytes).json()
    result = analyze(client, admin, evidence)
    assert fake_ai["ocr"] == 1 and result["ocr_text"].startswith("tum paisay")
    assert result["details"]["source"] == "image" and result["details"]["ocr_model_version"] == "fake-ocr-1.0"


def test_process_parses_and_analyzes_in_one_call(client, admin, chat_evidence, fake_ai):
    response = client.post(url(chat_evidence["evidence"], "/process"), headers=admin.headers)
    assert response.status_code == 200, response.text
    assert response.json()["parse"]["message_count"] == 4
    assert response.json()["analysis"]["category"] == "blackmail"


def test_analysis_is_only_for_admins_and_investigators(client, complainant, chat_evidence, fake_ai):
    evidence = chat_evidence["evidence"]
    assert client.post(url(evidence, "/analyze"), headers=complainant.headers).status_code == 403
    assert client.get(url(evidence, "/analysis"), headers=complainant.headers).status_code == 403


def test_ai_failure_is_reported_and_nothing_is_saved(client, admin, chat_evidence, monkeypatch):
    evidence = chat_evidence["evidence"]
    parse(client, admin, evidence)

    def broken(text_value):
        raise HTTPException(status_code=503, detail="The AI service is not available right now")

    monkeypatch.setattr(ai_client, "classify_text", broken)
    assert client.post(url(evidence, "/analyze"), headers=admin.headers).status_code == 503
    assert client.get(url(evidence, "/analysis"), headers=admin.headers).json() == []
    assert client.get(url(evidence), headers=admin.headers).json()["status"] != "analyzed"


def test_review_changes_the_effective_result(client, admin, investigator, chat_evidence, assign, fake_ai):
    evidence = chat_evidence["evidence"]
    assign(chat_evidence["case"]["id"], investigator)
    parse(client, admin, evidence)
    analysis = analyze(client, investigator, evidence)
    reviews = f"/api/v1/analysis/{analysis['id']}/reviews"

    modified = client.post(
        reviews,
        json={"decision": "modified", "final_severity": "critical", "comments": "More serious"},
        headers=investigator.headers,
    )
    assert modified.status_code == 201, modified.text
    assert modified.json()["final_category"] == "blackmail"  # kept from the AI result
    assert modified.json()["final_severity"] == "critical"

    current = client.get(f"/api/v1/analysis/{analysis['id']}", headers=investigator.headers).json()
    assert current["review_status"] == "modified" and current["effective_severity"] == "critical"
    # The original AI result is never overwritten
    assert current["category"] == "blackmail" and current["severity"] == "high"

    rejected = client.post(
        reviews,
        json={"decision": "rejected", "comments": "The AI result is wrong here"},
        headers=admin.headers,
    )
    assert rejected.status_code == 201
    current = client.get(f"/api/v1/analysis/{analysis['id']}", headers=admin.headers).json()
    assert current["review_status"] == "rejected" and current["effective_category"] is None
    assert len(current["reviews"]) == 2
    assert len(client.get(reviews, headers=admin.headers).json()) == 2


@pytest.mark.parametrize(
    "body",
    [
        {"decision": "confirmed", "final_category": "threat"},
        {"decision": "modified"},
        {"decision": "rejected"},
        {"decision": "rejected", "comments": "no", "final_severity": "low"},
        {"decision": "maybe"},
    ],
)
def test_invalid_reviews_are_rejected(client, admin, chat_evidence, fake_ai, body):
    evidence = chat_evidence["evidence"]
    parse(client, admin, evidence)
    analysis = analyze(client, admin, evidence)
    response = client.post(f"/api/v1/analysis/{analysis['id']}/reviews", json=body, headers=admin.headers)
    assert response.status_code == 422


def test_review_access_and_custody(client, admin, complainant, investigator, chat_evidence, fake_ai):
    evidence = chat_evidence["evidence"]
    parse(client, admin, evidence)
    analysis = analyze(client, admin, evidence)
    reviews = f"/api/v1/analysis/{analysis['id']}/reviews"

    assert client.post(reviews, json={"decision": "confirmed"}, headers=complainant.headers).status_code == 403
    # An investigator who is not assigned cannot even see that the result exists
    assert client.get(f"/api/v1/analysis/{analysis['id']}", headers=investigator.headers).status_code == 404
    assert client.post(reviews, json={"decision": "confirmed"}, headers=admin.headers).status_code == 201

    custody = client.get(url(evidence, "/custody"), headers=complainant.headers).json()
    assert "reviewed" in [entry["action"] for entry in custody]
    # Complainants can read the custody log, so the AI result must not appear in it
    assert all("blackmail" not in (entry["description"] or "") for entry in custody)