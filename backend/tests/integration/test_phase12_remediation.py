"""Regression tests for Phase 12 changes using synthetic data and isolated storage."""

import hashlib
import logging
from concurrent.futures import ThreadPoolExecutor
from threading import Barrier

from fastapi.testclient import TestClient
from sqlalchemy.exc import StatementError

from app.core.database import engine
from app.core.security import decode_access_token
from app.main import app
from app.repositories import evidence_repository, user_repository
from app.services import user_service

LOGIN = "/api/v1/auth/login"


def credentials(actor):
    return {"username": actor.email, "password": actor.password}


def test_valid_upload_at_configured_file_limit(client, complainant, new_case, upload, evidence_dir):
    case = new_case(complainant)
    content = b"a" * (25 * 1024 * 1024)
    uploaded = upload(complainant, case["id"], "synthetic.txt", content)
    assert uploaded.status_code == 201
    assert uploaded.json()["file_size"] == len(content)
    assert uploaded.json()["sha256_hash"] == hashlib.sha256(content).hexdigest()
    assert len(list(evidence_dir.glob("*.enc"))) == 1


def test_database_exception_values_and_raw_request_target_are_not_logged(client, admin, monkeypatch, caplog):
    marker = "synthetic-private-log-marker"
    assert engine.hide_parameters

    def fail(*_args, **_kwargs):
        raise StatementError("Synthetic database failure", "SELECT :private", {"private": marker}, RuntimeError(marker))

    monkeypatch.setattr(user_service, "list_users", fail)
    log = logging.getLogger("app")
    log.addHandler(caplog.handler)
    try:
        response = client.get(f"/api/v1/users?synthetic={marker}", headers=admin.headers)
        assert response.status_code == 500
        request_id = response.headers["x-request-id"]
        assert response.json()["request_id"] == request_id
        assert client.get(f"/api/v1/unknown/{marker}").status_code == 404
    finally:
        log.removeHandler(caplog.handler)

    records = [record for record in caplog.records if record.name.startswith("app.")]
    assert any(request_id in record.message and "StatementError" in record.message for record in records)
    assert any(request_id in record.message and " GET /users 500 " in record.message for record in records)
    assert any(" GET <unmatched> 404 " in record.message for record in records)
    assert all(marker not in record.message and record.exc_info is None for record in records)
    assert marker not in response.text


def test_lifespan_suppresses_uvicorn_raw_access_logs(monkeypatch):
    access_logger = logging.getLogger("uvicorn.access")
    monkeypatch.setattr(access_logger, "disabled", False)
    with TestClient(app):
        assert access_logger.disabled


def test_role_change_revokes_preexisting_access_and_refresh_tokens(client, admin, complainant):
    issued = client.post(LOGIN, data=credentials(complainant)).json()
    path = f"/api/v1/admin/users/{complainant.id}"
    assert client.patch(path, headers=admin.headers, json={"role": "investigator"}).status_code == 200
    assert client.get("/api/v1/users/me", headers=complainant.headers).status_code == 401
    stale = {"Authorization": f"Bearer {issued['access_token']}"}
    assert client.get("/api/v1/users/me", headers=stale).status_code == 401
    refresh = client.post("/api/v1/auth/refresh", json={"refresh_token": issued["refresh_token"]})
    assert refresh.status_code == 401
    new = client.post(LOGIN, data=credentials(complainant))
    assert new.status_code == 200
    fresh = {"Authorization": f"Bearer {new.json()['access_token']}"}
    response = client.get("/api/v1/users/me", headers=fresh)
    assert response.status_code == 200 and response.json()["role"] == "investigator"


def test_concurrent_sign_in_cannot_keep_pre_promotion_session(client, admin, complainant, monkeypatch):
    together = Barrier(2)
    lock_by_id = user_repository.lock_by_id

    def synchronized(db, user_id):
        if str(user_id) == complainant.id:
            together.wait(timeout=15)
        return lock_by_id(db, user_id)

    monkeypatch.setattr(user_repository, "lock_by_id", synchronized)
    path = f"/api/v1/admin/users/{complainant.id}"

    def sign_in():
        with TestClient(app) as worker:
            return worker.post(LOGIN, data=credentials(complainant))

    with ThreadPoolExecutor(max_workers=2) as workers:
        login = workers.submit(sign_in)
        change = workers.submit(client.patch, path, headers=admin.headers, json={"role": "investigator"})
        response = login.result(timeout=30)
        assert change.result(timeout=30).status_code == 200
    assert response.status_code == 200
    issued = response.json()
    token = issued["access_token"]
    status = client.get("/api/v1/users/me", headers={"Authorization": f"Bearer {token}"}).status_code
    if decode_access_token(token)["role"] == "complainant":
        assert status == 401
        assert client.post(
            "/api/v1/auth/refresh", json={"refresh_token": issued["refresh_token"]},
        ).status_code == 401
    else:
        assert status == 200


def test_custody_private_fields_are_only_available_to_scoped_staff(
    client, admin, investigator, other_investigator, complainant, other_complainant, chat_evidence, assign,
):
    case = chat_evidence["case"]["id"]
    evidence_id = chat_evidence["evidence"]["id"]
    assign(case, investigator)
    path = f"/api/v1/evidence/{evidence_id}/custody"
    response = client.get(path, headers=complainant.headers)
    assert response.status_code == 200
    assert set(response.json()[0]) == {"id", "evidence_id", "action", "description", "created_at"}
    assert response.json()[0]["description"] is None
    for actor in (admin, investigator):
        staff = client.get(path, headers=actor.headers)
        assert staff.status_code == 200
        assert staff.json()[0]["performed_by"] == complainant.id
        assert staff.json()[0]["ip_address"]
        assert staff.json()[0]["description"]
    for actor in (other_complainant, other_investigator):
        assert client.get(path, headers=actor.headers).status_code == 404


def test_concurrent_duplicates_store_one_encrypted_original(
    client, admin, complainant, new_case, chat_bytes, evidence_dir, monkeypatch,
):
    case = new_case(complainant)
    together = Barrier(2)
    lock_case_hash = evidence_repository.lock_case_hash

    def synchronized(db, case_id, digest):
        together.wait(timeout=15)
        lock_case_hash(db, case_id, digest)

    monkeypatch.setattr(evidence_repository, "lock_case_hash", synchronized)
    case_path = f"/api/v1/cases/{case['id']}/evidence"

    def upload(filename):
        with TestClient(app) as worker:
            return worker.post(
                case_path, headers=complainant.headers,
                files={"file": (filename, chat_bytes, "text/plain")}, data={"source_platform": "whatsapp"},
            ).status_code

    with ThreadPoolExecutor(max_workers=2) as workers:
        requests = [workers.submit(upload, name) for name in ("first.txt", "second.txt")]
        assert sorted(result.result(timeout=30) for result in requests) == [201, 409]
    evidence = client.get(case_path, headers=admin.headers).json()
    assert len(evidence) == 1 and len(list(evidence_dir.glob("*.enc"))) == 1
    record = evidence[0]
    assert record["sha256_hash"] == hashlib.sha256(chat_bytes).hexdigest()
    path = f"/api/v1/evidence/{record['id']}"
    assert client.get(f"{path}/download", headers=admin.headers).content == chat_bytes
    entries = client.get(f"{path}/custody", headers=admin.headers).json()
    assert [entry["action"] for entry in entries] == ["uploaded", "downloaded"]
