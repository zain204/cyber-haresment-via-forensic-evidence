def case_url(case, suffix=""):
    return f"/api/v1/cases/{case['id']}{suffix}"


def test_complainant_creates_a_case(client, complainant, new_case):
    case = new_case(complainant)
    assert case["status"] == "submitted" and case["priority"] == "medium"
    assert case["case_number"].startswith("CASE-") and case["complainant_id"] == complainant.id


def test_case_creation_rules(client, admin, investigator, complainant, other_complainant, new_case):
    payload = {"title": "Harassment case", "description": "Details of the harassment."}
    assert client.post("/api/v1/cases", json=payload, headers=investigator.headers).status_code == 403
    assert client.post("/api/v1/cases", json=payload).status_code == 401
    assert client.post(
        "/api/v1/cases", json={**payload, "complainant_id": other_complainant.id}, headers=complainant.headers
    ).status_code == 403
    # An admin must say who the complainant is
    assert client.post("/api/v1/cases", json=payload, headers=admin.headers).status_code == 400
    case = new_case(admin, complainant_id=complainant.id)
    assert case["complainant_id"] == complainant.id


def test_complainants_see_only_their_own_cases(client, complainant, other_complainant, new_case):
    mine = new_case(complainant)
    new_case(other_complainant)
    listed = client.get("/api/v1/cases", headers=complainant.headers).json()
    assert [item["id"] for item in listed] == [mine["id"]]
    other_view = client.get(case_url(mine), headers=other_complainant.headers)
    assert other_view.status_code == 404  # not 403, so IDs cannot be discovered


def test_assignment_gives_an_investigator_access(
    client, admin, investigator, other_investigator, complainant, new_case, assign
):
    case = new_case(complainant)
    assert client.get("/api/v1/cases", headers=investigator.headers).json() == []
    assert client.get(case_url(case), headers=investigator.headers).status_code == 404

    assign(case["id"], investigator)
    assert client.get(case_url(case), headers=investigator.headers).json()["status"] == "under_investigation"
    assert len(client.get("/api/v1/cases", headers=investigator.headers).json()) == 1
    assert client.get(case_url(case), headers=other_investigator.headers).status_code == 404


def test_assignment_rules(client, admin, investigator, complainant, other_complainant, new_case, assign):
    case = new_case(complainant)
    body = {"investigator_id": investigator.id}
    assert client.post(case_url(case, "/assignments"), json=body, headers=complainant.headers).status_code == 403
    assert client.post(
        case_url(case, "/assignments"), json={"investigator_id": other_complainant.id}, headers=admin.headers
    ).status_code == 400
    assign(case["id"], investigator)
    assert client.post(case_url(case, "/assignments"), json=body, headers=admin.headers).status_code == 409


def test_removed_investigator_loses_access(client, admin, investigator, complainant, new_case, assign):
    case = new_case(complainant)
    assign(case["id"], investigator)
    response = client.delete(case_url(case, f"/assignments/{investigator.id}"), headers=admin.headers)
    assert response.status_code == 204
    assert client.get(case_url(case), headers=investigator.headers).status_code == 404
    # Assigning again is possible
    assign(case["id"], investigator)
    assert client.get(case_url(case), headers=investigator.headers).status_code == 200


def test_complainant_can_edit_only_before_the_investigation(
    client, complainant, investigator, new_case, assign
):
    case = new_case(complainant)
    edited = client.patch(case_url(case), json={"title": "A better title"}, headers=complainant.headers)
    assert edited.status_code == 200 and edited.json()["title"] == "A better title"
    assert client.patch(case_url(case), json={"priority": "high"}, headers=complainant.headers).status_code == 403
    assign(case["id"], investigator)
    assert client.patch(case_url(case), json={"title": "Too late now"}, headers=complainant.headers).status_code == 403


def test_investigator_can_change_status_and_priority_only(
    client, investigator, complainant, new_case, assign
):
    case = new_case(complainant)
    assign(case["id"], investigator)
    headers = investigator.headers
    assert client.patch(case_url(case), json={"priority": "high"}, headers=headers).json()["priority"] == "high"
    assert client.patch(case_url(case), json={"title": "Another title"}, headers=headers).status_code == 403
    assert client.patch(case_url(case), json={}, headers=headers).status_code == 400
    assert client.patch(case_url(case), json={"status": "submitted"}, headers=headers).status_code == 400

    resolved = client.patch(case_url(case), json={"status": "resolved"}, headers=headers)
    assert resolved.status_code == 200 and resolved.json()["closed_at"] is None
    closed = client.patch(case_url(case), json={"status": "closed"}, headers=headers)
    assert closed.status_code == 200 and closed.json()["closed_at"] is not None
    assert client.patch(case_url(case), json={"status": "resolved"}, headers=headers).status_code == 400


def test_closed_case_accepts_no_new_investigator(client, admin, investigator, complainant, new_case):
    case = new_case(complainant)
    client.patch(case_url(case), json={"status": "closed"}, headers=admin.headers)
    response = client.post(
        case_url(case, "/assignments"), json={"investigator_id": investigator.id}, headers=admin.headers
    )
    assert response.status_code == 409


def test_cases_can_be_filtered(client, admin, complainant, new_case):
    first = new_case(complainant)
    new_case(complainant)
    client.patch(case_url(first), json={"priority": "high"}, headers=admin.headers)
    high = client.get("/api/v1/cases?priority=high", headers=admin.headers).json()
    assert [item["id"] for item in high] == [first["id"]]
    assert len(client.get("/api/v1/cases?status=submitted", headers=admin.headers).json()) == 2