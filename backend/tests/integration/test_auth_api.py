import pytest

from app.core.config import settings

REGISTER = "/api/v1/auth/register"
LOGIN = "/api/v1/auth/login"
REFRESH = "/api/v1/auth/refresh"
LOGOUT = "/api/v1/auth/logout"


def register_payload(**overrides):
    payload = {"full_name": "Ayesha Khan", "email": "ayesha@fyp-tests.org", "password": "Passw0rd123"}
    payload.update(overrides)
    return payload


def tokens_for(client, actor):
    response = client.post(LOGIN, data={"username": actor.email, "password": actor.password})
    assert response.status_code == 200, response.text
    return response.json()


def test_register_creates_a_complainant(client):
    response = client.post(REGISTER, json=register_payload(role="admin"))
    assert response.status_code == 201, response.text
    body = response.json()
    assert body["role"] == "complainant"  # a role cannot be chosen at registration
    assert body["email"] == "ayesha@fyp-tests.org"
    assert "password" not in body and "password_hash" not in body


def test_register_rejects_a_duplicate_email_in_any_letter_case(client):
    assert client.post(REGISTER, json=register_payload()).status_code == 201
    response = client.post(REGISTER, json=register_payload(email="AYESHA@fyp-tests.org"))
    assert response.status_code == 409


@pytest.mark.parametrize("password", ["Zq9x", "onlyletters", "12345678"])
def test_weak_passwords_are_rejected_and_never_echoed(client, password):
    response = client.post(REGISTER, json=register_payload(password=password))
    assert response.status_code == 422
    assert password not in response.text


def test_login_is_case_insensitive_for_email(client, complainant):
    response = client.post(LOGIN, data={"username": complainant.email.upper(), "password": complainant.password})
    assert response.status_code == 200


def test_current_user_endpoint(client, complainant):
    response = client.get("/api/v1/users/me", headers=complainant.headers)
    assert response.status_code == 200 and response.json()["email"] == complainant.email


def test_wrong_password_and_unknown_email_look_the_same(client, complainant):
    wrong_password = client.post(LOGIN, data={"username": complainant.email, "password": "Wrong123456"})
    unknown_email = client.post(LOGIN, data={"username": "nobody@fyp-tests.org", "password": "Wrong123456"})
    assert wrong_password.status_code == unknown_email.status_code == 401
    assert wrong_password.json() == unknown_email.json()


def test_login_is_locked_after_repeated_failures(client, complainant):
    for _ in range(settings.MAX_FAILED_LOGINS):
        response = client.post(LOGIN, data={"username": complainant.email, "password": "Wrong123456"})
        assert response.status_code == 401
    correct = client.post(LOGIN, data={"username": complainant.email, "password": complainant.password})
    assert correct.status_code == 429


def test_protected_routes_need_a_valid_token(client, complainant):
    assert client.get("/api/v1/users/me").status_code == 401
    assert client.get("/api/v1/users/me", headers={"Authorization": "Bearer garbage"}).status_code == 401
    refresh_token = tokens_for(client, complainant)["refresh_token"]
    # A refresh token must not work as an access token
    assert client.get("/api/v1/users/me", headers={"Authorization": f"Bearer {refresh_token}"}).status_code == 401


def test_refresh_token_can_be_used_only_once(client, complainant):
    old = tokens_for(client, complainant)
    response = client.post(REFRESH, json={"refresh_token": old["refresh_token"]})
    assert response.status_code == 200
    new = response.json()
    assert new["refresh_token"] != old["refresh_token"]
    assert client.post(REFRESH, json={"refresh_token": old["refresh_token"]}).status_code == 401
    assert client.post(REFRESH, json={"refresh_token": new["refresh_token"]}).status_code == 401


def test_logout_revokes_the_refresh_token(client, complainant):
    refresh_token = tokens_for(client, complainant)["refresh_token"]
    assert client.post(LOGOUT, json={"refresh_token": refresh_token}).status_code == 200
    assert client.post(REFRESH, json={"refresh_token": refresh_token}).status_code == 401


def test_only_admins_can_list_and_create_users(client, admin, complainant):
    assert client.get("/api/v1/users", headers=complainant.headers).status_code == 403
    assert len(client.get("/api/v1/users", headers=admin.headers).json()) == 2

    payload = {
        "full_name": "New Investigator",
        "email": "new.investigator@fyp-tests.org",
        "password": "Passw0rd123",
        "role": "investigator",
    }
    assert client.post("/api/v1/users", json=payload, headers=complainant.headers).status_code == 403
    created = client.post("/api/v1/users", json=payload, headers=admin.headers)
    assert created.status_code == 201 and created.json()["role"] == "investigator"
    assert client.post("/api/v1/users", json=payload, headers=admin.headers).status_code == 409
    assert client.post(LOGIN, data={"username": payload["email"], "password": "Passw0rd123"}).status_code == 200
