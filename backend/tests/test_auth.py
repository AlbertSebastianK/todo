"""Phase 2 checks: register, log in, log out, and the protections around them."""

import pytest
from fastapi.testclient import TestClient
from sqlalchemy import text

from app.api.deps import SESSION_COOKIE
from app.core.security import hash_token

PASSWORD = "correct-horse-battery"
ALICE = {"username": "alice", "password": PASSWORD}


def register(client, **changes):
    return client.post("/api/v1/auth/register", json={**ALICE, **changes})


def login(client, **changes):
    return client.post("/api/v1/auth/login", json={**ALICE, **changes})


def test_register_stores_only_a_hash(client, db):
    response = register(client)
    assert response.status_code == 201
    assert response.json()["username"] == "alice"
    assert set(response.json()) == {"id", "username"}
    stored = db.execute(text("SELECT password_hash FROM users")).scalar_one()
    assert stored.startswith("$argon2id$")
    assert PASSWORD not in stored


def test_username_is_unique_ignoring_case(client):
    register(client)
    assert register(client, username="ALICE").status_code == 409


@pytest.mark.parametrize(
    "changes",
    [
        {"username": "ab"},
        {"username": "a b c"},
        {"username": "a" * 31},
        {"password": "short"},
        {"password": "x" * 129},
        {"is_admin": True},
    ],
)
def test_invalid_registration_is_rejected_without_echoing_input(client, changes):
    response = register(client, **changes)
    assert response.status_code == 422
    assert PASSWORD not in response.text
    assert "short" not in response.json().get("detail", "")


def test_login_me_logout(client, db):
    register(client)
    response = login(client)
    assert response.status_code == 204
    cookie = response.headers["set-cookie"].lower()
    assert "httponly" in cookie and "samesite=lax" in cookie and "path=/api" in cookie

    token = client.cookies[SESSION_COOKIE]
    stored = db.execute(text("SELECT token_hash FROM sessions")).scalar_one()
    assert bytes(stored) == hash_token(token)

    assert client.get("/api/v1/auth/me").json()["username"] == "alice"
    assert client.post("/api/v1/auth/logout").status_code == 204

    # The old token must not work, even if someone kept a copy of it.
    client.cookies.set(SESSION_COOKIE, token)
    assert client.get("/api/v1/auth/me").status_code == 401


def test_expired_session_is_refused(client, db):
    register(client)
    db.execute(
        text(
            "INSERT INTO sessions (token_hash, user_id, created_at, expires_at) "
            "SELECT :hash, id, now() - interval '2 days', now() - interval '1 day' FROM users"
        ),
        {"hash": hash_token("old-token")},
    )
    client.cookies.set(SESSION_COOKIE, "old-token")
    assert client.get("/api/v1/auth/me").status_code == 401


def test_wrong_password_and_unknown_user_look_the_same(client):
    register(client)
    wrong = login(client, password="not-the-password")
    unknown = login(client, username="nobody")
    assert wrong.status_code == unknown.status_code == 401
    assert wrong.json()["detail"] == unknown.json()["detail"]
    assert "set-cookie" not in wrong.headers


def test_too_many_attempts_are_blocked(client):
    client.app.state.rate_limiter.attempts = 3
    for _ in range(3):
        assert login(client).status_code == 401
    response = login(client)
    assert response.status_code == 429
    assert int(response.headers["retry-after"]) > 0


@pytest.mark.parametrize("origin", ["http://evil.example", ""])
def test_other_origins_cannot_change_data(client, origin):
    response = client.post("/api/v1/auth/register", json=ALICE, headers={"Origin": origin})
    assert response.status_code == 403


def test_body_must_be_json_and_small(client):
    form = client.post("/api/v1/auth/login", data=ALICE)
    assert form.status_code == 415
    assert register(client, password="x" * 5000).status_code == 413


def test_errors_have_one_shape_and_a_request_id(client):
    response = client.get("/api/v1/nothing-here")
    assert response.headers["content-type"] == "application/problem+json"
    assert response.json()["request_id"] == response.headers["x-request-id"]


def test_proxy_request_id_is_kept_only_when_well_formed(client):
    good = "a" * 32
    kept = client.get("/api/v1/health/live", headers={"X-Request-ID": good})
    assert kept.headers["x-request-id"] == good
    for bad in ["short", "A" * 32, "x" * 33, 'a"}\n{"fake":1' + "a" * 20]:
        replaced = client.get("/api/v1/health/live", headers={"X-Request-ID": bad})
        assert replaced.headers["x-request-id"] != bad
        assert len(replaced.headers["x-request-id"]) == 32


def test_health(client):
    assert client.get("/api/v1/health/live").status_code == 200
    assert client.get("/api/v1/health/ready").status_code == 200


def test_readiness_fails_when_schema_is_old(client):
    client.app.state.schema_head = "9999"
    assert client.get("/api/v1/health/ready").status_code == 503


def test_api_docs_are_off_in_production(app_settings):
    from app.application import create_app

    production = app_settings.model_copy(update={"app_env": "production"})
    with TestClient(create_app(production)) as client:
        assert client.get("/docs").status_code == 404
        assert client.get("/openapi.json").status_code == 404
