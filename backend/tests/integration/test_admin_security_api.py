import pytest
from fastapi.testclient import TestClient

from app.core.config import settings
from app.main import app as fastapi_app
from app.services import user_service

LOGIN = "/api/v1/auth/login"
ADMIN_ENDPOINTS = [
    "/api/v1/admin/stats",
    "/api/v1/admin/audit-logs",
    "/api/v1/admin/audit-logs/actions",
    "/api/v1/admin/login-attempts",
    "/api/v1/users",
]


# ---------- admin ----------

@pytest.mark.parametrize("path", ADMIN_ENDPOINTS)
def test_admin_endpoints_reject_everyone_else(client, complainant, investigator, path):
    assert client.get(path).status_code == 401
    assert client.get(path, headers=complainant.headers).status_code == 403
    assert client.get(path, headers=investigator.headers).status_code == 403


def test_stats_count_users_and_cases(client, admin, complainant, new_case):
    new_case(complainant)
    stats = client.get("/api/v1/admin/stats", headers=admin.headers).json()
    assert stats["users_by_role"]["admin"] == 1 and stats["users_by_role"]["complainant"] == 1
    assert stats["users_active"] == 2 and stats["cases_by_status"]["submitted"] == 1
    assert stats["evidence_total"] == 0 and stats["ledger_records"] == 0


def test_audit_log_filters(client, admin, complainant):
    base = "/api/v1/admin/audit-logs"
    logins = client.get(f"{base}?action=auth.login", headers=admin.headers).json()
    assert logins["total"] == 2 and logins["items"][0]["ip_address"] == "testclient"

    prefixed = client.get(f"{base}?action_prefix=auth.", headers=admin.headers).json()
    assert prefixed["total"] >= 2 and all(item["action"].startswith("auth.") for item in prefixed["items"])

    assert "auth.login" in client.get(f"{base}/actions", headers=admin.headers).json()
    future = client.get(base, params={"date_from": "2999-01-01T00:00:00+00:00"}, headers=admin.headers)
    assert future.json()["total"] == 0
    assert client.get(f"{base}?limit=1000", headers=admin.headers).status_code == 422


def test_failed_logins_can_be_listed(client, admin, complainant):
    client.post(LOGIN, data={"username": complainant.email, "password": "Wrong123456"})
    attempts = client.get(
        "/api/v1/admin/login-attempts", params={"success": "false", "email": complainant.email}, headers=admin.headers
    ).json()
    assert attempts["total"] == 1 and attempts["items"][0]["success"] is False
    assert client.get("/api/v1/admin/stats", headers=admin.headers).json()["failed_logins_last_24h"] == 1


def test_admin_can_disable_and_enable_a_user(client, admin, complainant):
    refresh_token = client.post(
        LOGIN, data={"username": complainant.email, "password": complainant.password}
    ).json()["refresh_token"]

    path = f"/api/v1/admin/users/{complainant.id}"
    assert client.patch(path, json={"is_active": False}, headers=admin.headers).json()["is_active"] is False
    # Everything stops working at once
    assert client.get("/api/v1/users/me", headers=complainant.headers).status_code == 401
    assert client.post("/api/v1/auth/refresh", json={"refresh_token": refresh_token}).status_code == 401
    assert client.post(LOGIN, data={"username": complainant.email, "password": complainant.password}).status_code == 403

    assert client.patch(path, json={"is_active": True}, headers=admin.headers).status_code == 200
    assert client.post(LOGIN, data={"username": complainant.email, "password": complainant.password}).status_code == 200
    actions = client.get("/api/v1/admin/audit-logs/actions", headers=admin.headers).json()
    assert "admin.user_update" in actions


def test_admin_can_change_a_role_but_not_their_own_account(client, admin, complainant):
    changed = client.patch(f"/api/v1/admin/users/{complainant.id}", json={"role": "investigator"}, headers=admin.headers)
    assert changed.status_code == 200 and changed.json()["role"] == "investigator"
    assert client.patch(f"/api/v1/admin/users/{admin.id}", json={"is_active": False}, headers=admin.headers).status_code == 400
    assert client.patch(f"/api/v1/admin/users/{complainant.id}", json={}, headers=admin.headers).status_code == 422
    missing = "00000000-0000-0000-0000-000000000000"
    assert client.patch(f"/api/v1/admin/users/{missing}", json={"is_active": False}, headers=admin.headers).status_code == 404


# ---------- security middleware ----------

def test_security_headers_are_on_every_response(client):
    response = client.get("/health")
    assert response.headers["x-content-type-options"] == "nosniff"
    assert response.headers["x-frame-options"] == "DENY"
    assert response.headers["referrer-policy"] == "no-referrer"
    assert "strict-transport-security" not in response.headers  # DEBUG is on in tests


def test_api_responses_are_not_cacheable_and_have_a_strict_csp(client):
    response = client.get("/api/v1/users/me")
    assert response.headers["cache-control"] == "no-store"
    assert "default-src 'none'" in response.headers["content-security-policy"]


def test_every_response_gets_a_unique_request_id(client):
    first, second = client.get("/health"), client.get("/health")
    assert first.headers["x-request-id"] != second.headers["x-request-id"]
    assert len(first.headers["x-request-id"]) == 32


def test_cors_allows_only_the_configured_origin(client):
    request_headers = {"Access-Control-Request-Method": "POST", "Access-Control-Request-Headers": "content-type"}
    allowed = client.options("/api/v1/auth/login", headers={"Origin": "http://localhost:5173", **request_headers})
    assert allowed.status_code == 200
    assert allowed.headers["access-control-allow-origin"] == "http://localhost:5173"
    blocked = client.options("/api/v1/auth/login", headers={"Origin": "http://evil.example", **request_headers})
    assert "access-control-allow-origin" not in blocked.headers


def test_unexpected_errors_do_not_leak_details(client, admin, monkeypatch):
    def boom(*args, **kwargs):
        raise RuntimeError("secret internal detail")

    monkeypatch.setattr(user_service, "list_users", boom)
    response = client.get("/api/v1/users", headers=admin.headers)
    assert response.status_code == 500
    body = response.json()
    assert body["detail"] == "Internal server error"
    assert "secret internal detail" not in response.text and "Traceback" not in response.text
    assert response.headers["x-request-id"] == body["request_id"]


def test_login_rate_limit(monkeypatch):
    monkeypatch.setattr(settings, "RATE_LIMIT_ENABLED", True)
    monkeypatch.setattr(settings, "RATE_LIMIT_LOGIN_PER_MINUTE", 3)
    limited_client = TestClient(fastapi_app, client=("203.0.113.9", 5000))
    responses = [
        limited_client.post(LOGIN, data={"username": "nobody@fyp-tests.org", "password": "Wrong123456"})
        for _ in range(4)
    ]
    assert [response.status_code for response in responses] == [401, 401, 401, 429]
    assert int(responses[-1].headers["retry-after"]) >= 1


def test_api_docs_are_available_in_debug_mode(client):
    assert client.get("/docs").status_code == 200