"""Role and object-scope regression coverage against disposable PostgreSQL."""

from uuid import uuid4


def test_case_forensic_endpoint_authorization_matrix(
    client, admin, complainant, other_complainant, investigator, other_investigator,
    chat_evidence, assign, fake_ai,
):
    case = chat_evidence["case"]["id"]
    evidence = chat_evidence["evidence"]["id"]
    assignment = assign(case, investigator)
    case_path = f"/api/v1/cases/{case}"
    evidence_path = f"/api/v1/evidence/{evidence}"
    assert client.post(f"{evidence_path}/parse", headers=admin.headers).status_code == 200
    result = client.post(f"{evidence_path}/analyze", headers=admin.headers)
    assert result.status_code == 201
    analysis_path = f"/api/v1/analysis/{result.json()['id']}"
    report = client.post(f"{case_path}/reports", headers=admin.headers)
    assert report.status_code == 201
    report_path = f"/api/v1/reports/{report.json()['id']}"
    scoped = [
        case_path, f"{case_path}/evidence", evidence_path, f"{evidence_path}/custody",
        f"{evidence_path}/messages", f"{evidence_path}/entities",
    ]
    privileged = [
        f"{case_path}/assignments", f"{case_path}/timeline", f"{case_path}/reports",
        f"{evidence_path}/download", f"{evidence_path}/analysis",
        f"/api/v1/verification/evidence/{evidence}", analysis_path, f"{analysis_path}/reviews",
        report_path, f"{report_path}/download", f"{report_path}/verify",
    ]
    assert assignment["is_active"]
    for path in scoped + privileged:
        assert client.get(path).status_code == 401, path
        assert client.get(path, headers=admin.headers).status_code == 200, path
        assert client.get(path, headers=investigator.headers).status_code == 200, path
        assert client.get(path, headers=other_investigator.headers).status_code == 404, path
        if path in scoped:
            assert client.get(path, headers=complainant.headers).status_code == 200, path
            assert client.get(path, headers=other_complainant.headers).status_code == 404, path
        else:
            assert client.get(path, headers=complainant.headers).status_code == 403, path
            assert client.get(path, headers=other_complainant.headers).status_code == 403, path

    for actor in (complainant, investigator):
        assert client.get("/api/v1/admin/stats", headers=actor.headers).status_code == 403
        assert client.patch(
            f"/api/v1/admin/users/{actor.id}", headers=actor.headers, json={"role": "admin"},
        ).status_code == 403
        assert client.post(
            f"{case_path}/assignments", headers=actor.headers,
            json={"investigator_id": str(uuid4())},
        ).status_code == 403
    assert client.delete(
        f"{case_path}/assignments/{investigator.id}", headers=admin.headers,
    ).status_code == 204
    for path in scoped + privileged:
        assert client.get(path, headers=investigator.headers).status_code == 404, path

    assert client.patch(
        f"/api/v1/admin/users/{complainant.id}", headers=admin.headers, json={"is_active": False},
    ).status_code == 200
    for path in scoped:
        assert client.get(path, headers=complainant.headers).status_code == 401, path


def test_public_api_models_omit_secret_and_private_storage_fields(client, admin, chat_evidence):
    case = chat_evidence["case"]["id"]
    reports = client.post(f"/api/v1/cases/{case}/reports", headers=admin.headers)
    assert reports.status_code == 201
    account = client.get("/api/v1/users/me", headers=admin.headers)
    assert account.status_code == 200
    evidence = client.get(f"/api/v1/cases/{case}/evidence", headers=admin.headers)
    assert evidence.status_code == 200

    sensitive = {"password", "password_hash", "token_hash", "encryption_key",
                 "storage_path", "stored_filename", "file_path"}
    for record in (account.json(), evidence.json()[0], reports.json()):
        assert sensitive.isdisjoint(record)
