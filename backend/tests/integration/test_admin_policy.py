from concurrent.futures import ThreadPoolExecutor
from secrets import token_urlsafe
from threading import Barrier

import pytest
from fastapi.testclient import TestClient
from pydantic import SecretStr

from app.core.config import settings
from app.core.constants import UserRole
from app.core.database import SessionLocal
from app.core.security import decode_access_token
from app.main import app
from app.repositories import user_repository
from app.seeders.admin_recovery import recover_admin
from app.seeders.admin_seeder import seed_admin

SETUP = "/api/v1/auth/admin-setup"
LOGIN = "/api/v1/auth/login"
REFRESH = "/api/v1/auth/refresh"
LOGOUT = "/api/v1/auth/logout"
ME = "/api/v1/users/me"


@pytest.fixture
def setup_payload(monkeypatch):
    key = token_urlsafe(32)
    monkeypatch.setattr(settings, "ADMIN_SETUP_KEY", SecretStr(key))
    password = f"A9-{token_urlsafe(16)}"
    return {"full_name": "Synthetic Administrator", "email": "central@example.org", "password": password,
            "confirm_password": password, "setup_key": key}


def bearer(token):
    return {"Authorization": f"Bearer {token}"}


def credentials(actor):
    return {"username": actor.email, "password": actor.password, "portal": "admin"}


def test_setup_requires_secret_and_does_not_issue_session(client, setup_payload, run_sql):
    state = client.get(SETUP)
    assert state.json() == {"state": "available"} and state.headers["cache-control"] == "no-store"
    invalid = {**setup_payload, "setup_key": token_urlsafe(32)}
    missing = {key: value for key, value in setup_payload.items() if key != "setup_key"}
    assert client.post(SETUP, json=missing).status_code == 422
    assert client.post(SETUP, json={**setup_payload, "confirm_password": "different"}).status_code == 422
    denied = client.post(SETUP, json=invalid)
    assert denied.status_code == 403 and invalid["setup_key"] not in denied.text
    denied_origin = client.post(SETUP, json=setup_payload, headers={"X-CHFS-Session": "browser", "Origin": "https://invalid.example"})
    assert denied_origin.status_code == 403
    assert run_sql("SELECT count(*) FROM users WHERE role='admin'")[0][0] == 0

    created = client.post(SETUP, json=setup_payload)
    assert created.status_code == 201 and "set-cookie" not in created.headers
    assert set(created.json()) == {"message"}
    assert run_sql("SELECT count(*) FROM refresh_tokens")[0][0] == 0
    assert client.get(SETUP).json() == {"state": "closed"}
    assert client.post(SETUP, json={**setup_payload, "email": "other@example.org"}).status_code == 409

    login = client.post(LOGIN, data={"username": setup_payload["email"], "password": setup_payload["password"], "portal": "admin"})
    assert login.status_code == 200
    assert client.get(ME, headers=bearer(login.json()["access_token"])).json()["role"] == "admin"


def test_setup_is_disabled_without_operator_key(client, setup_payload, monkeypatch):
    monkeypatch.setattr(settings, "ADMIN_SETUP_KEY", None)
    assert client.get(SETUP).json() == {"state": "unconfigured"}
    assert client.post(SETUP, json=setup_payload).status_code == 403


def test_concurrent_provisioning_registers_only_one_admin(client, setup_payload, run_sql, monkeypatch):
    gate = Barrier(2)
    lock = user_repository.lock_admin_provisioning

    def synchronized(db):
        gate.wait(timeout=15)
        lock(db)

    monkeypatch.setattr(user_repository, "lock_admin_provisioning", synchronized)

    def setup(email):
        with TestClient(app) as worker:
            return worker.post(SETUP, json={**setup_payload, "email": email}).status_code

    with ThreadPoolExecutor(max_workers=2) as workers:
        assert sorted(workers.map(setup, ["first@example.org", "second@example.org"])) == [201, 409]
    assert run_sql("SELECT count(*) FROM users WHERE role='admin'")[0][0] == 1


def test_admin_cannot_be_added_or_removed_through_account_management(client, admin, complainant, setup_payload, monkeypatch):
    account = {"full_name": setup_payload["full_name"], "email": setup_payload["email"],
               "password": setup_payload["password"], "role": "admin"}
    assert client.post("/api/v1/users", json=account, headers=admin.headers).status_code == 409
    path = f"/api/v1/admin/users/{complainant.id}"
    assert client.patch(path, json={"role": "admin"}, headers=admin.headers).status_code == 409
    assert client.patch(path, json={"role": "admin"}, headers=complainant.headers).status_code == 403
    for change in ({"role": "complainant"}, {"is_active": False}):
        assert client.patch(f"/api/v1/admin/users/{admin.id}", json=change, headers=admin.headers).status_code == 400
    assert client.delete(f"/api/v1/users/{admin.id}", headers=admin.headers).status_code in (404, 405)
    monkeypatch.setattr(settings, "ADMIN_EMAIL", account["email"])
    monkeypatch.setattr(settings, "ADMIN_PASSWORD", account["password"])
    with pytest.raises(SystemExit, match="setup is closed"):
        seed_admin()
    assert client.get(ME, headers=admin.headers).status_code == 200


def test_admin_session_conflict_rotation_logout_and_relogin(client, make_actor):
    admin = make_actor(UserRole.ADMIN, signed_in=False)
    data = credentials(admin)
    first = client.post(LOGIN, data=data).json()
    second = client.post(LOGIN, data=data)
    assert second.status_code == 409 and second.json() == {"detail": {"code": "admin_session_active"}}
    assert "set-cookie" not in second.headers
    assert client.post(LOGIN, data={**data, "password": "WrongSyntheticPassword9"}).status_code == 401
    initial = first["access_token"]
    rotated = client.post(REFRESH, json={"refresh_token": first["refresh_token"]}).json()
    assert decode_access_token(initial)["sid"] == decode_access_token(rotated["access_token"])["sid"]
    assert client.get(ME, headers=bearer(initial)).status_code == 200
    assert client.post(LOGIN, data=data).status_code == 409
    assert client.post(LOGOUT, json={"refresh_token": rotated["refresh_token"]}).status_code == 200
    assert client.get(ME, headers=bearer(initial)).status_code == 401
    assert client.get(ME, headers=bearer(rotated["access_token"])).status_code == 401
    assert client.post(LOGIN, data=data).status_code == 200


def test_concurrent_admin_sign_in_creates_only_one_session(client, make_actor, run_sql, monkeypatch):
    admin = make_actor(UserRole.ADMIN, signed_in=False)
    gate = Barrier(2)
    lock = user_repository.lock_by_id

    def synchronized(db, user_id):
        gate.wait(timeout=15)
        return lock(db, user_id)

    monkeypatch.setattr(user_repository, "lock_by_id", synchronized)

    def sign_in(_index):
        with TestClient(app) as worker:
            return worker.post(LOGIN, data=credentials(admin)).status_code

    with ThreadPoolExecutor(max_workers=2) as workers:
        assert sorted(workers.map(sign_in, range(2))) == [200, 409]
    assert run_sql("SELECT count(*) FROM refresh_tokens WHERE NOT revoked")[0][0] == 1


def test_expired_admin_session_can_be_replaced(client, admin, run_sql):
    run_sql("UPDATE refresh_tokens SET expires_at = now() - interval '1 second' WHERE user_id = :id", id=admin.id)
    assert client.get(ME, headers=admin.headers).status_code == 401
    assert client.post(LOGIN, data=credentials(admin)).status_code == 200


def test_local_operator_can_revoke_abandoned_session_and_reset_password(client, admin):
    replacement = f"A9-{token_urlsafe(16)}"
    with SessionLocal() as db:
        recover_admin(db, replacement)
    assert client.get(ME, headers=admin.headers).status_code == 401
    assert client.post(LOGIN, data=credentials(admin)).status_code == 401
    assert client.post(LOGIN, data={**credentials(admin), "password": replacement}).status_code == 200


@pytest.mark.parametrize("role", [UserRole.COMPLAINANT, UserRole.INVESTIGATOR])
def test_other_roles_keep_multiple_sessions(client, make_actor, role):
    actor = make_actor(role)
    assert client.post(LOGIN, data={"username": actor.email, "password": actor.password}).status_code == 200
    assert client.get(ME, headers=actor.headers).status_code == 200
