from concurrent.futures import ThreadPoolExecutor
from secrets import token_hex, token_urlsafe
from threading import Barrier, Event

import pytest
from fastapi.testclient import TestClient

from app.core.config import settings
from app.core.constants import UserRole
from app.core.database import SessionLocal
from app.main import app
from app.repositories import user_repository
from app.services import auth_service, user_service

PROFILE = "/api/v1/admin/profile"
LOGIN = "/api/v1/auth/login"
BROWSER = {"Origin": "http://localhost:5173", "X-CHFS-Session": "browser"}
NEW_EMAIL = "updated-admin@example.org"


@pytest.fixture
def test_password():
    return f"A9-{token_urlsafe(24)}"


def login(client, email, password):
    return client.post(LOGIN, data={"username": email, "password": password, "portal": "admin"})


def test_name_only_preserves_current_session(client, admin):
    result = client.patch(PROFILE, headers=admin.headers, json={"full_name": "  Updated Administrator  "})
    assert result.status_code == 200
    assert result.json()["reauthentication_required"] is False
    assert result.json()["user"]["full_name"] == "Updated Administrator"
    assert client.get("/api/v1/users/me", headers=admin.headers).status_code == 200


@pytest.mark.parametrize(("change_email", "change_password"), [(True, False), (False, True), (True, True)])
def test_changes_revoke_session_and_require_new_credentials(
    client, make_actor, run_sql, change_email, change_password, test_password,
):
    admin = make_actor(UserRole.ADMIN, signed_in=False)
    issued = login(client, admin.email, admin.password).json()
    headers = {"Authorization": f"Bearer {issued['access_token']}"}
    change = {"current_password": admin.password}
    if change_email:
        change["email"] = f"  {NEW_EMAIL.upper()}  "
    if change_password:
        change.update(new_password=test_password, confirm_password=test_password)
    result = client.patch(PROFILE, headers={**headers, **BROWSER}, json=change)
    assert result.status_code == 200
    assert result.json() == {"reauthentication_required": True, "user": None}
    assert "Max-Age=0" in result.headers["set-cookie"]
    assert client.get("/api/v1/users/me", headers=headers).status_code == 401
    refresh = client.post("/api/v1/auth/refresh", json={"refresh_token": issued["refresh_token"]})
    assert refresh.status_code == 401
    assert login(client, admin.email, admin.password).status_code == 401
    new_login = login(client, NEW_EMAIL if change_email else admin.email, test_password if change_password else admin.password)
    assert new_login.status_code == 200
    assert run_sql("SELECT count(*) FROM users WHERE role='admin'")[0][0] == 1
    row = run_sql("SELECT details FROM audit_logs WHERE action='auth.admin_profile_updated'")[0][0]
    assert row == {"request_id": result.headers["x-request-id"], "name_changed": False,
                   "email_changed": change_email, "password_changed": change_password}


def test_invalid_updates_leave_existing_profile_and_session_untouched(client, admin, complainant, test_password):
    headers = admin.headers
    assert client.patch(PROFILE, headers=headers, json={"email": NEW_EMAIL}).status_code == 422
    assert client.patch(PROFILE, headers=headers, json={"email": "invalid", "current_password": admin.password}).status_code == 422
    weak_password = token_hex(2)
    for new, confirmation in ((weak_password, weak_password), (test_password, f"B9-{token_urlsafe(24)}")):
        assert client.patch(PROFILE, headers=headers, json={
            "current_password": admin.password, "new_password": new, "confirm_password": confirmation,
        }).status_code == 422
    duplicate = client.patch(PROFILE, headers=headers, json={"email": complainant.email.upper(), "current_password": admin.password})
    assert duplicate.status_code == 409 and duplicate.json()["detail"]["code"] == "email_unavailable"
    assert client.get("/api/v1/users/me", headers=headers).json()["email"] == admin.email


def test_profile_requires_admin_and_browser_origin_validation(client, admin, complainant, investigator):
    change = {"full_name": "Updated Administrator"}
    assert client.patch(PROFILE, json=change).status_code == 401
    for actor in (complainant, investigator):
        assert client.patch(PROFILE, headers=actor.headers, json=change).status_code == 403
    assert client.patch(PROFILE, headers={**admin.headers, "Origin": BROWSER["Origin"]}, json=change).status_code == 403
    assert client.patch(PROFILE, headers={**admin.headers, **BROWSER, "Origin": "https://elsewhere.example"}, json=change).status_code == 403
    assert client.patch(PROFILE, headers=admin.headers, json={"role": "complainant"}).status_code == 422


def test_wrong_current_password_is_counted_without_logging_credentials(client, admin, monkeypatch, run_sql, test_password):
    monkeypatch.setattr(settings, "MAX_FAILED_LOGINS", 2)
    wrong = {"email": NEW_EMAIL, "current_password": test_password}
    for _ in range(2):
        result = client.patch(PROFILE, headers=admin.headers, json=wrong)
        assert result.status_code == 403 and result.json()["detail"]["code"] == "current_password_incorrect"
        password_disclosed = test_password in result.text
        assert not password_disclosed
    blocked = client.patch(PROFILE, headers=admin.headers, json={**wrong, "current_password": admin.password})
    assert blocked.status_code == 429
    events = run_sql("SELECT details FROM audit_logs WHERE action='auth.admin_profile_verification_failed'")
    assert len(events) == 2 and all(set(details) == {"request_id"} for (details,) in events)
    assert client.get("/api/v1/users/me", headers=admin.headers).status_code == 200


def test_two_credential_updates_cannot_reuse_the_same_session(admin, monkeypatch):
    gate = Barrier(2)
    lock = user_repository.lock_by_id

    def synchronized(db, user_id):
        gate.wait(timeout=15)
        return lock(db, user_id)

    monkeypatch.setattr(user_repository, "lock_by_id", synchronized)

    def update(email):
        with TestClient(app) as worker:
            return worker.patch(PROFILE, headers=admin.headers, json={"email": email, "current_password": admin.password}).status_code

    with ThreadPoolExecutor(max_workers=2) as workers:
        assert sorted(workers.map(update, (NEW_EMAIL, "another-admin@example.org"))) == [200, 401]


def test_login_using_previous_email_is_rechecked_after_account_lock(client, admin, monkeypatch):
    checked = Event()
    resume = Event()
    verify = auth_service.verify_password

    def pause_login(password, hashed):
        valid = verify(password, hashed)
        checked.set()
        assert resume.wait(15)
        return valid

    monkeypatch.setattr(auth_service, "verify_password", pause_login)

    def outdated_login():
        with TestClient(app) as worker:
            return login(worker, admin.email, admin.password).status_code

    with ThreadPoolExecutor(max_workers=1) as workers:
        pending = workers.submit(outdated_login)
        try:
            assert checked.wait(15)
            result = client.patch(PROFILE, headers=admin.headers, json={"email": NEW_EMAIL, "current_password": admin.password})
            assert result.status_code == 200
        finally:
            resume.set()
        assert pending.result(timeout=15) == 401
    assert login(client, NEW_EMAIL, admin.password).status_code == 200


def test_database_email_uniqueness_race_rolls_back_revocation(client, admin, monkeypatch, test_password):
    lookup = user_repository.get_by_email
    inserted = False

    def add_competing_user(db, email):
        nonlocal inserted
        found = lookup(db, email)
        if email == NEW_EMAIL and not inserted:
            inserted = True
            with SessionLocal() as competitor:
                user_service.create_user(competitor, full_name="Synthetic Candidate", email=email,
                                         password=test_password, role=UserRole.COMPLAINANT)
        return found

    monkeypatch.setattr(user_repository, "get_by_email", add_competing_user)
    result = client.patch(PROFILE, headers=admin.headers, json={"email": NEW_EMAIL, "current_password": admin.password})
    assert result.status_code == 409 and result.json()["detail"]["code"] == "email_unavailable"
    assert client.get("/api/v1/users/me", headers=admin.headers).json()["email"] == admin.email
