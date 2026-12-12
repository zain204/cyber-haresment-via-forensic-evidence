LEDGER = "/api/v1/verification/ledger"


def authenticity(client, evidence, headers):
    response = client.get(f"/api/v1/verification/evidence/{evidence['id']}", headers=headers)
    assert response.status_code == 200, response.text
    return response.json()


def use_evidence(client, admin, evidence):
    """Verify and then download, so the ledger gets three records in total."""
    client.post(f"/api/v1/evidence/{evidence['id']}/verify", headers=admin.headers)
    client.get(f"/api/v1/evidence/{evidence['id']}/download", headers=admin.headers)


def test_empty_ledger_is_valid(client, admin):
    result = client.get(LEDGER, headers=admin.headers).json()
    assert result["valid"] is True and result["total_records"] == 0


def test_ledger_records_upload_verify_and_download_as_a_chain(client, admin, chat_evidence, run_sql):
    use_evidence(client, admin, chat_evidence["evidence"])
    result = client.get(LEDGER, headers=admin.headers).json()
    assert result["valid"] is True and result["total_records"] == 3 and result["head_hash"]

    rows = run_sql(
        "SELECT event_type, previous_hash, record_hash FROM blockchain_records ORDER BY created_at"
    )
    assert [row.event_type for row in rows] == ["uploaded", "verified", "transferred"]
    assert rows[0].previous_hash is None
    assert rows[1].previous_hash == rows[0].record_hash
    assert rows[2].previous_hash == rows[1].record_hash


def test_ledger_never_stores_real_case_ids(chat_evidence, run_sql):
    rows = run_sql("SELECT anonymized_case_id FROM blockchain_records")
    assert len(rows) == 1
    assert rows[0].anonymized_case_id != chat_evidence["case"]["id"] and len(rows[0].anonymized_case_id) == 64


def test_untouched_evidence_is_authentic(client, admin, chat_evidence):
    result = authenticity(client, chat_evidence["evidence"], admin.headers)
    assert result["verdict"] == "authentic"
    assert result["file_matches_database"] and result["ledger_record_found"] and result["ledger_matches_file"]


def test_modified_file_is_reported_as_tampered(client, admin, chat_evidence, evidence_dir, tamper):
    tamper(next(evidence_dir.glob("*.enc")))
    result = authenticity(client, chat_evidence["evidence"], admin.headers)
    assert result["verdict"] == "tampered" and result["file_matches_database"] is False


def test_modified_ledger_record_is_detected(client, admin, chat_evidence, run_sql):
    use_evidence(client, admin, chat_evidence["evidence"])
    run_sql(
        "UPDATE blockchain_records SET data_hash = repeat('a', 64) "
        "WHERE id = (SELECT id FROM blockchain_records ORDER BY created_at LIMIT 1)"
    )
    ledger = client.get(LEDGER, headers=admin.headers).json()
    assert ledger["valid"] is False and ledger["broken_at_record_id"] is not None
    assert authenticity(client, chat_evidence["evidence"], admin.headers)["verdict"] == "tampered"


def test_removed_ledger_record_is_detected(client, admin, chat_evidence, run_sql):
    use_evidence(client, admin, chat_evidence["evidence"])
    run_sql(
        "DELETE FROM blockchain_records "
        "WHERE id = (SELECT id FROM blockchain_records ORDER BY created_at OFFSET 1 LIMIT 1)"
    )
    ledger = client.get(LEDGER, headers=admin.headers).json()
    assert ledger["valid"] is False and ledger["verified_records"] < ledger["total_records"]
    assert authenticity(client, chat_evidence["evidence"], admin.headers)["verdict"] == "ledger_compromised"


def test_evidence_without_a_ledger_record_is_not_anchored(client, admin, chat_evidence, run_sql):
    run_sql("TRUNCATE TABLE blockchain_records")
    assert authenticity(client, chat_evidence["evidence"], admin.headers)["verdict"] == "not_anchored"


def test_ledger_endpoints_are_for_admins_and_investigators(client, complainant, chat_evidence):
    assert client.get(LEDGER, headers=complainant.headers).status_code == 403
    url = f"/api/v1/verification/evidence/{chat_evidence['evidence']['id']}"
    assert client.get(url, headers=complainant.headers).status_code == 403
    assert client.get(LEDGER).status_code == 401