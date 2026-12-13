from secrets import token_urlsafe

import pytest

from app.core.constants import UserRole

LOGIN = "/api/v1/auth/login"
BROWSER = {"X-CHFS-Session": "browser", "Origin": "http://localhost:5173"}


@pytest.mark.parametrize(("actual_role", "selected_role"), [
    (UserRole.COMPLAINANT, UserRole.ADMIN),
    (UserRole.INVESTIGATOR, UserRole.COMPLAINANT),
    (UserRole.ADMIN, UserRole.INVESTIGATOR),
])
def test_wrong_portal_never_creates_a_session(client, make_actor, run_sql, actual_role, selected_role):
    user = make_actor(actual_role)
    existing = run_sql("SELECT COUNT(*) FROM refresh_tokens")
    form = {"username": user.email, "password": user.password, "portal": selected_role.value}

    wrong_portal = client.post(LOGIN, data=form, headers=BROWSER)
    wrong_password = client.post(LOGIN, data={**form, "password": f"A9-{token_urlsafe(24)}"}, headers=BROWSER)

    assert wrong_portal.status_code == wrong_password.status_code == 401
    errors_match = wrong_portal.json() == wrong_password.json()
    assert errors_match
    assert "set-cookie" not in wrong_portal.headers
    assert run_sql("SELECT COUNT(*) FROM refresh_tokens") == existing
    assert client.post("/api/v1/auth/refresh", headers=BROWSER).status_code == 401
    assert client.get("/api/v1/users/me", headers=user.headers).status_code == 200


@pytest.mark.parametrize("role", list(UserRole))
def test_matching_portal_keeps_browser_cookie_and_backend_identity(client, make_actor, role):
    user = make_actor(role, signed_in=False)
    result = client.post(LOGIN, headers=BROWSER, data={
        "username": user.email, "password": user.password, "portal": role.value,
    })
    assert result.status_code == 200
    assert "refresh_token" not in result.json()
    cookie = result.headers["set-cookie"]
    assert "__Host-chfs-refresh=" in cookie
    assert all(attribute in cookie.lower() for attribute in ("httponly", "secure", "samesite=strict"))
    me = client.get("/api/v1/users/me", headers={"Authorization": f"Bearer {result.json()['access_token']}"})
    assert me.status_code == 200
    assert me.json()["role"] == role.value


def test_public_registration_cannot_request_a_privileged_role(client):
    registered = client.post("/api/v1/auth/register", json={
        "full_name": "Synthetic Portal User", "email": "portal-user@example.org",
        "password": f"A9-{token_urlsafe(24)}", "role": "admin", "portal": "admin",
    })
    assert registered.status_code == 201
    assert registered.json()["role"] == "complainant"
