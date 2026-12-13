import hashlib

import pytest

from app.core.config import settings


def evidence_url(evidence, suffix=""):
    return f"/api/v1/evidence/{evidence['id']}{suffix}"


def test_upload_stores_an_encrypted_file_and_hashes_the_content(
    complainant, new_case, upload, chat_bytes, evidence_dir
):
    case = new_case(complainant)
    response = upload(complainant, case["id"], "chat.txt", chat_bytes)
    assert response.status_code == 201, response.text
    body = response.json()
    assert body["sha256_hash"] == hashlib.sha256(chat_bytes).hexdigest()
    assert body["evidence_number"].startswith("EVD-")
    assert body["evidence_type"] == "chat_export" and body["file_size"] == len(chat_bytes)
    assert body["is_encrypted"] is True and body["integrity_status"] == "unverified"
    assert "storage_path" not in body and "stored_filename" not in body

    files = list(evidence_dir.glob("*.enc"))
    assert len(files) == 1
    stored = files[0].read_bytes()
    assert stored != chat_bytes and b"Rs. 50,000" not in stored


def test_unsafe_filenames_are_cleaned(complainant, new_case, upload, chat_bytes):
    case = new_case(complainant)
    response = upload(complainant, case["id"], "../../evil.txt", chat_bytes)
    assert response.status_code == 201 and response.json()["original_filename"] == "evil.txt"


@pytest.mark.parametrize(
    "filename,content",
    [("run.exe", b"MZ\x90\x00"), ("fake.png", b"this is not a png"), ("empty.txt", b"")],
)
def test_invalid_files_are_rejected(complainant, new_case, upload, evidence_dir, filename, content):
    case = new_case(complainant)
    assert upload(complainant, case["id"], filename, content).status_code == 400
    assert list(evidence_dir.glob("*")) == []  # nothing was stored


def test_oversized_files_are_rejected(complainant, new_case, upload, monkeypatch):
    monkeypatch.setattr(settings, "MAX_UPLOAD_MB", 1)
    case = new_case(complainant)
    response = upload(complainant, case["id"], "big.txt", b"a" * (1024 * 1024 + 1))
    assert response.status_code == 413


def test_duplicates_are_rejected_only_within_the_same_case(complainant, new_case, upload, chat_bytes):
    first_case, second_case = new_case(complainant), new_case(complainant)
    assert upload(complainant, first_case["id"], "chat.txt", chat_bytes).status_code == 201
    assert upload(complainant, first_case["id"], "again.txt", chat_bytes).status_code == 409
    assert upload(complainant, second_case["id"], "chat.txt", chat_bytes).status_code == 201


def test_upload_access_rules(client, admin, complainant, other_complainant, new_case, upload, chat_bytes):
    case = new_case(complainant)
    assert upload(None, case["id"], "chat.txt", chat_bytes).status_code == 401
    assert upload(other_complainant, case["id"], "chat.txt", chat_bytes).status_code == 404

    client.patch(f"/api/v1/cases/{case['id']}", json={"status": "closed"}, headers=admin.headers)
    assert upload(complainant, case["id"], "chat.txt", chat_bytes).status_code == 409


def test_evidence_visibility(client, complainant, other_complainant, chat_evidence):
    case, evidence = chat_evidence["case"], chat_evidence["evidence"]
    assert client.get(evidence_url(evidence), headers=complainant.headers).status_code == 200
    assert client.get(evidence_url(evidence), headers=other_complainant.headers).status_code == 404
    listed = client.get(f"/api/v1/cases/{case['id']}/evidence", headers=complainant.headers).json()
    assert [item["id"] for item in listed] == [evidence["id"]]
    assert client.get(f"/api/v1/cases/{case['id']}/evidence", headers=other_complainant.headers).status_code == 404


def test_download_roles_and_content(
    client, admin, investigator, other_investigator, complainant, chat_evidence, assign, chat_bytes
):
    case, evidence = chat_evidence["case"], chat_evidence["evidence"]
    url = evidence_url(evidence, "/download")
    assert client.get(url, headers=complainant.headers).status_code == 403
    assert client.get(url, headers=investigator.headers).status_code == 404  # not assigned yet

    assign(case["id"], investigator)
    response = client.get(url, headers=investigator.headers)
    assert response.status_code == 200 and response.content == chat_bytes
    assert "attachment" in response.headers["content-disposition"]
    assert response.headers["x-content-type-options"] == "nosniff"
    assert client.get(url, headers=other_investigator.headers).status_code == 404
    assert client.get(url, headers=admin.headers).content == chat_bytes


def test_custody_log_records_every_action_in_order(client, admin, complainant, chat_evidence):
    evidence = chat_evidence["evidence"]
    client.get(evidence_url(evidence, "/download"), headers=admin.headers)
    client.post(evidence_url(evidence, "/verify"), headers=admin.headers)
    log = client.get(evidence_url(evidence, "/custody"), headers=complainant.headers).json()
    assert [entry["action"] for entry in log] == ["uploaded", "downloaded", "verified"]
    assert all("performed_by" not in entry and "ip_address" not in entry for entry in log)


def test_verify_passes_for_untouched_evidence(client, admin, chat_evidence):
    evidence = chat_evidence["evidence"]
    result = client.post(evidence_url(evidence, "/verify"), headers=admin.headers).json()
    assert result["matches"] is True and result["integrity_status"] == "verified"
    assert result["stored_hash"] == result["computed_hash"]


def test_complainant_cannot_verify(client, complainant, chat_evidence):
    response = client.post(evidence_url(chat_evidence["evidence"], "/verify"), headers=complainant.headers)
    assert response.status_code == 403


def test_a_modified_file_is_detected_and_blocked(client, admin, chat_evidence, evidence_dir, tamper):
    evidence = chat_evidence["evidence"]
    tamper(next(evidence_dir.glob("*.enc")))

    result = client.post(evidence_url(evidence, "/verify"), headers=admin.headers).json()
    assert result["matches"] is False and result["integrity_status"] == "tampered"
    assert client.get(evidence_url(evidence), headers=admin.headers).json()["integrity_status"] == "tampered"
    assert client.get(evidence_url(evidence, "/download"), headers=admin.headers).status_code == 409

    log = client.get(evidence_url(evidence, "/custody"), headers=admin.headers).json()
    assert any("FAILED" in (entry["description"] or "") for entry in log)


def test_a_missing_file_is_detected(client, admin, chat_evidence, evidence_dir):
    next(evidence_dir.glob("*.enc")).unlink()
    result = client.post(evidence_url(chat_evidence["evidence"], "/verify"), headers=admin.headers).json()
    assert result["matches"] is False and "missing" in result["reason"]
