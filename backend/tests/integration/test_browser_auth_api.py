from concurrent.futures import ThreadPoolExecutor
from threading import Barrier

from fastapi.testclient import TestClient

from app.api.browser_session import REFRESH_COOKIE
from app.core.config import settings
from app.core.security import decode_access_token
from app.main import app

LOGIN = "/api/v1/auth/login"
REFRESH = "/api/v1/auth/refresh"
LOGOUT = "/api/v1/auth/logout"
ME = "/api/v1/users/me"
ORIGIN = "http://localhost:5173"
HEADERS = {"Origin": ORIGIN, "X-CHFS-Session": "browser"}


def browser_login(client, actor, headers=HEADERS):
    return client.post(
        LOGIN, data={"username": actor.email, "password": actor.password}, headers=headers
    )


def access(response):
    return {"Authorization": f"Bearer {response.json()['access_token']}"}


def test_browser_login_cookie_rotation_and_logout(complainant):
    with TestClient(app, base_url="https://localhost") as client:
        first = browser_login(client, complainant)
        assert first.status_code == 200
        assert "refresh_token" not in first.json()
        headers = first.headers["set-cookie"].lower()
        for attribute in ("httponly", "secure", "samesite=strict", "path=/", "max-age="):
            assert attribute in headers
        assert "domain=" not in headers
        old_cookie = client.cookies[REFRESH_COOKIE]
        assert client.get(ME).status_code == 401
        assert client.get(ME, headers=access(first)).status_code == 200
        second = client.post(REFRESH, headers=HEADERS)
        assert second.status_code == 200
        assert "refresh_token" not in second.json()
        assert client.cookies[REFRESH_COOKIE] != old_cookie
        signed_out = client.post(LOGOUT, headers=HEADERS)
        assert signed_out.status_code == 200
        assert "max-age=0" in signed_out.headers["set-cookie"].lower()
        assert REFRESH_COOKIE not in client.cookies
        assert client.get(ME, headers=access(first)).status_code == 401
        assert client.get(ME, headers=access(second)).status_code == 401
        assert client.post(REFRESH, headers=HEADERS).status_code == 401


def test_browser_csrf_and_cors(complainant):
    with TestClient(app, base_url="https://localhost") as client:
        assert browser_login(client, complainant, {"X-CHFS-Session": "browser"}).status_code == 403
        foreign = {**HEADERS, "Origin": "https://untrusted.example"}
        assert browser_login(client, complainant, foreign).status_code == 403
        first = browser_login(client, complainant)
        assert first.status_code == 200
        for endpoint in (REFRESH, LOGOUT):
            assert client.post(endpoint, headers=foreign).status_code == 403
            assert client.post(endpoint, headers={"Origin": ORIGIN}).status_code == 422
        assert client.get(ME, headers=access(first)).status_code == 200

        preflight = {
            "Origin": ORIGIN,
            "Access-Control-Request-Method": "POST",
            "Access-Control-Request-Headers": "X-CHFS-Session",
        }
        allowed = client.options(REFRESH, headers=preflight)
        assert allowed.status_code == 200
        assert allowed.headers["access-control-allow-origin"] == ORIGIN
        assert allowed.headers["access-control-allow-credentials"] == "true"
        blocked = client.options(REFRESH, headers={**preflight, "Origin": foreign["Origin"]})
        assert blocked.status_code == 400
        assert "access-control-allow-origin" not in blocked.headers


def test_new_browser_login_revokes_the_previous_session(complainant, other_complainant):
    with TestClient(app, base_url="https://localhost") as client:
        first = browser_login(client, complainant)
        assert first.status_code == 200
        second = browser_login(client, other_complainant)
        assert second.status_code == 200
        assert client.get(ME, headers=access(first)).status_code == 401
        assert client.get(ME, headers=access(second)).json()["id"] == other_complainant.id


def test_production_browser_auth_requires_configured_https_origin(complainant, monkeypatch):
    production = "https://forensics.example"
    monkeypatch.setattr(settings, "DEBUG", False)
    monkeypatch.setattr(settings, "AUTH_BROWSER_ORIGINS", [production, ORIGIN])
    with TestClient(app, base_url=production) as client:
        assert browser_login(client, complainant).status_code == 403
        response = browser_login(client, complainant, {**HEADERS, "Origin": production})
        assert response.status_code == 200
        assert "secure" in response.headers["set-cookie"].lower()


def test_concurrent_refresh_consumes_one_token_and_revokes_replayed_session(complainant):
    with TestClient(app, base_url="https://localhost") as client:
        first = browser_login(client, complainant)
        assert first.status_code == 200
        cookie = client.cookies[REFRESH_COOKIE]
        barrier = Barrier(2)

        def rotate():
            with TestClient(app, base_url="https://localhost") as contender:
                contender.cookies.set(REFRESH_COOKIE, cookie)
                barrier.wait(timeout=10)
                return contender.post(REFRESH, headers=HEADERS)

        with ThreadPoolExecutor(max_workers=2) as workers:
            outcomes = list(workers.map(lambda _: rotate(), range(2)))

        assert sorted(response.status_code for response in outcomes) == [200, 401]
        winner = next(response for response in outcomes if response.status_code == 200)
        assert client.get(ME, headers=access(winner)).status_code == 401
        assert client.get(ME, headers=access(first)).status_code == 401
        assert client.post(REFRESH, headers=HEADERS).status_code == 401


def test_expired_server_session_and_access_token_are_rejected(complainant, run_sql, monkeypatch):
    with TestClient(app, base_url="https://localhost") as client:
        first = browser_login(client, complainant)
        assert first.status_code == 200
        session_id = decode_access_token(first.json()["access_token"])["sid"]
        run_sql(
            "UPDATE refresh_tokens SET expires_at = now() WHERE id = :session_id",
            session_id=session_id,
        )
        assert client.get(ME, headers=access(first)).status_code == 401
        assert client.post(REFRESH, headers=HEADERS).status_code == 401
        monkeypatch.setattr(settings, "ACCESS_TOKEN_EXPIRE_MINUTES", 0)
        second = browser_login(client, complainant)
        assert second.status_code == 200
        assert client.get(ME, headers=access(second)).status_code == 401
        monkeypatch.setattr(settings, "ACCESS_TOKEN_EXPIRE_MINUTES", 5)
        refreshed = client.post(REFRESH, headers=HEADERS)
        assert refreshed.status_code == 200
        assert client.get(ME, headers=access(refreshed)).status_code == 200
