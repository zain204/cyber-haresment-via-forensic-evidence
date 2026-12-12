import hashlib
from datetime import datetime


def url(evidence, suffix=""):
    return f"/api/v1/evidence/{evidence['id']}{suffix}"


def prepare(client, admin, chat_evidence):
    """Parse and analyze the evidence, so the report has all the sections."""
    evidence = chat_evidence["evidence"]
    assert client.post(url(evidence, "/parse"), headers=admin.headers).status_code == 200
    assert client.post(url(evidence, "/analyze"), headers=admin.headers).status_code == 201
    return chat_evidence["case"], evidence


def create_report(client, admin, case, **body):
    return client.post(f"/api/v1/cases/{case['id']}/reports", json=body, headers=admin.headers)


# ---------- reports ----------

def test_report_is_generated_downloaded_and_verified(client, admin, chat_evidence, fake_ai):
    case, evidence = prepare(client, admin, chat_evidence)
    response = create_report(client, admin, case, title="Forensic report for the case", summary="Short summary")
    assert response.status_code == 201, response.text
    report = response.json()
    assert report["report_number"].startswith("RPT-") and report["status"] == "final"
    assert len(report["file_sha256"]) == 64 and "file_path" not in report

    download = client.get(f"/api/v1/reports/{report['id']}/download", headers=admin.headers)
    assert download.status_code == 200
    assert download.headers["content-type"] == "application/pdf"
    assert download.content.startswith(b"%PDF")
    assert hashlib.sha256(download.content).hexdigest() == report["file_sha256"]

    verified = client.get(f"/api/v1/reports/{report['id']}/verify", headers=admin.headers).json()
    assert verified["verdict"] == "authentic" and verified["ledger_matches_file"] is True


def test_report_generation_is_recorded_everywhere(client, admin, chat_evidence, fake_ai, run_sql):
    case, evidence = prepare(client, admin, chat_evidence)
    report = create_report(client, admin, case).json()  # every field is optional

    custody = client.get(url(evidence, "/custody"), headers=admin.headers).json()
    assert "report_generated" in [entry["action"] for entry in custody]
    rows = run_sql("SELECT count(*) AS total FROM blockchain_records WHERE event_type = 'report_generated'")
    assert rows[0].total == 1
    assert client.get("/api/v1/verification/ledger", headers=admin.headers).json()["valid"] is True

    listed = client.get(f"/api/v1/cases/{case['id']}/reports", headers=admin.headers).json()
    assert [item["id"] for item in listed] == [report["id"]]
    assert client.get(f"/api/v1/reports/{report['id']}", headers=admin.headers).status_code == 200


def test_report_survives_urdu_text_and_emoji(client, admin, complainant, new_case, upload):
    case = new_case(complainant)
    chat = "12/01/2026, 10:16 pm - Sender: \u0633\u0644\u0627\u0645 \U0001F600 hello\n".encode("utf-8")
    evidence = upload(complainant, case["id"], "urdu.txt", chat).json()
    assert client.post(url(evidence, "/parse"), headers=admin.headers).status_code == 200
    assert create_report(client, admin, case).status_code == 201


def test_report_needs_evidence(client, admin, complainant, new_case):
    assert create_report(client, admin, new_case(complainant)).status_code == 409


def test_report_access_rules(client, complainant, investigator, chat_evidence, admin, fake_ai):
    case, _ = prepare(client, admin, chat_evidence)
    assert create_report(client, complainant, case).status_code == 403
    assert create_report(client, investigator, case).status_code == 404  # not assigned
    report = create_report(client, admin, case).json()
    assert client.get(f"/api/v1/reports/{report['id']}", headers=investigator.headers).status_code == 404
    assert client.get(f"/api/v1/reports/{report['id']}/download", headers=complainant.headers).status_code == 403


def test_modified_report_is_detected(client, admin, chat_evidence, fake_ai, reports_dir, tamper):
    case, _ = prepare(client, admin, chat_evidence)
    report = create_report(client, admin, case).json()
    tamper(next(reports_dir.glob("*.enc")))

    verified = client.get(f"/api/v1/reports/{report['id']}/verify", headers=admin.headers).json()
    assert verified["verdict"] == "tampered" and verified["file_matches_database"] is False
    assert client.get(f"/api/v1/reports/{report['id']}/download", headers=admin.headers).status_code == 409


def test_report_records_a_failed_evidence_check(client, admin, chat_evidence, fake_ai, evidence_dir, tamper):
    case, evidence = prepare(client, admin, chat_evidence)
    tamper(next(evidence_dir.glob("*.enc")))
    assert create_report(client, admin, case).status_code == 201  # the report says the evidence failed
    assert client.get(url(evidence), headers=admin.headers).json()["integrity_status"] == "tampered"


# ---------- timeline ----------

def test_timeline_is_ordered_and_marks_the_time_source(client, admin, chat_evidence, fake_ai):
    case, _ = prepare(client, admin, chat_evidence)
    response = client.get(f"/api/v1/cases/{case['id']}/timeline", headers=admin.headers)
    assert response.status_code == 200, response.text
    body = response.json()

    types = {event["event_type"] for event in body["events"]}
    assert {"case_created", "evidence_uploaded", "message", "custody", "analysis"} <= types
    assert sum(event["event_type"] == "message" for event in body["events"]) == 3
    assert all(
        event["time_source"] == ("content" if event["event_type"] == "message" else "system")
        for event in body["events"]
    )
    times = [datetime.fromisoformat(event["occurred_at"]) for event in body["events"]]
    assert times == sorted(times)
    assert body["undated_message_count"] == 0 and body["truncated"] is False and body["notes"]


def test_timeline_options(client, admin, chat_evidence, fake_ai):
    case, _ = prepare(client, admin, chat_evidence)
    base = f"/api/v1/cases/{case['id']}/timeline"
    without = client.get(f"{base}?include_messages=false", headers=admin.headers).json()
    assert all(event["event_type"] != "message" for event in without["events"])

    page = client.get(f"{base}?limit=2&offset=1", headers=admin.headers).json()
    assert page["returned_events"] == 2 and page["total_events"] > 2


def test_timeline_access_rules(client, complainant, investigator, chat_evidence):
    path = f"/api/v1/cases/{chat_evidence['case']['id']}/timeline"
    assert client.get(path, headers=complainant.headers).status_code == 403
    assert client.get(path, headers=investigator.headers).status_code == 404
    assert client.get(path).status_code == 401