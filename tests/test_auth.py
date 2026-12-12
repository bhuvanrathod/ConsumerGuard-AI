"""Authentication and access control."""

from datetime import timedelta

import pytest

from backend import auth, database

ADMIN_ROUTES = [
    ("get", "/api/admin/stats"),
    ("get", "/api/admin/documents"),
    ("get", "/api/admin/users"),
    ("post", "/api/admin/reingest"),
    ("post", "/api/admin/fetch-sources"),
    ("post", "/api/admin/diagnostics"),
    ("post", "/api/admin/documents"),
    ("delete", "/api/admin/documents/cpa_2019_consumer_protection_act.pdf"),
]
USER_ROUTES = [
    ("get", "/api/auth/me"),
    ("get", "/api/conversations"),
    ("post", "/api/conversations"),
    ("get", "/api/conversations/1"),
    ("put", "/api/conversations/1/rename"),
    ("delete", "/api/conversations/1"),
    ("post", "/api/chat/analyse"),
    ("post", "/api/chat/followup"),
]


def _register(client, **changes):
    body = {"email": "asha@example.com", "username": "Asha", "password": "secret123", **changes}
    return client.post("/api/auth/register", json=body)


def test_registration_returns_token_and_consumer_role(client):
    response = _register(client)
    assert response.status_code == 201
    assert response.json()["access_token"]
    assert response.json()["is_admin"] is False


def test_registration_cannot_grant_admin(client):
    assert _register(client, is_admin=True).json()["is_admin"] is False


@pytest.mark.parametrize("email", ["asha@example.com", "ASHA@Example.com"])
def test_duplicate_email_is_rejected_case_insensitively(client, email):
    _register(client)
    assert _register(client, email=email).status_code == 409


@pytest.mark.parametrize("changes", [
    {"email": "not-an-email"},
    {"username": "  "},
    {"password": "123"},
    {"password": "x" * 73},
])
def test_invalid_registration_is_rejected(client, changes):
    assert _register(client, **changes).status_code == 422


def test_password_is_stored_hashed(client, db):
    _register(client)
    stored = db.query(database.User).one().hashed_password
    assert "secret123" not in stored
    assert stored.startswith("$2")
    assert auth.verify_password("secret123", stored)


def test_login_success_ignores_email_case(client, db):
    _register(client)
    response = client.post("/api/auth/login", json={"email": "Asha@EXAMPLE.com", "password": "secret123"})
    assert response.status_code == 200
    assert db.query(database.User).one().last_login is not None


@pytest.mark.parametrize("email,password", [
    ("asha@example.com", "wrong-password"),
    ("nobody@example.com", "secret123"),
])
def test_incorrect_credentials_give_the_same_error(client, email, password):
    _register(client)
    response = client.post("/api/auth/login", json={"email": email, "password": password})
    assert response.status_code == 401
    assert response.json()["detail"] == "Invalid email or password"


def test_token_identifies_the_user_across_requests(client, make_user):
    headers, _ = make_user()
    for _ in range(2):
        assert client.get("/api/auth/me", headers=headers).json()["email"] == "asha@example.com"


def test_user_response_never_includes_password_hash(client, make_user):
    headers, _ = make_user()
    assert not any("password" in key for key in client.get("/api/auth/me", headers=headers).json())


@pytest.mark.parametrize("method,path", USER_ROUTES + ADMIN_ROUTES)
def test_protected_routes_require_a_token(client, method, path):
    assert getattr(client, method)(path).status_code in (401, 403)


def test_expired_and_tampered_tokens_are_rejected(client, make_user):
    headers, body = make_user()
    expired = auth.create_access_token({"sub": str(body["user_id"])}, timedelta(minutes=-1))
    for token in (expired, body["access_token"][:-2] + "xx", "garbage"):
        response = client.get("/api/auth/me", headers={"Authorization": f"Bearer {token}"})
        assert response.status_code == 401


def test_deactivated_account_loses_access(client, make_user, db):
    headers, _ = make_user()
    db.query(database.User).update({"is_active": False})
    db.commit()
    assert client.get("/api/auth/me", headers=headers).status_code == 401
    login = client.post("/api/auth/login", json={"email": "asha@example.com", "password": "secret123"})
    assert login.status_code == 403


@pytest.mark.parametrize("method,path", ADMIN_ROUTES)
def test_consumer_is_refused_on_admin_routes(client, make_user, method, path):
    headers, _ = make_user()
    assert getattr(client, method)(path, headers=headers).status_code == 403


def test_admin_login_and_access(client, make_user):
    headers, body = make_user("admin@example.com", "Admin", admin=True)
    assert body["is_admin"] is True
    users = client.get("/api/admin/users", headers=headers)
    assert users.status_code == 200
    assert not any("password" in key for key in users.json()[0])


NEW_ADMIN = {"email": "new-admin@example.com", "username": "New", "password": "secret123"}


def test_create_admin_is_disabled_without_setup_key(client):
    assert client.post("/api/admin/create-admin", json=NEW_ADMIN).status_code == 403


@pytest.mark.parametrize("headers", [{}, {"X-Admin-Setup-Key": "wrong"}])
def test_create_admin_requires_the_correct_key(client, monkeypatch, db, headers):
    monkeypatch.setenv("ADMIN_SETUP_KEY", "right-key")
    response = client.post("/api/admin/create-admin", json=NEW_ADMIN, headers=headers)
    assert response.status_code == 403
    assert db.query(database.User).count() == 0


def test_create_admin_with_correct_key(client, monkeypatch, db):
    monkeypatch.setenv("ADMIN_SETUP_KEY", "right-key")
    response = client.post(
        "/api/admin/create-admin", json=NEW_ADMIN, headers={"X-Admin-Setup-Key": "right-key"}
    )
    assert response.status_code == 200
    assert db.query(database.User).one().is_admin is True


def test_generated_jwt_secret_is_random_and_persistent(monkeypatch, tmp_path):
    monkeypatch.delenv("JWT_SECRET_KEY", raising=False)
    monkeypatch.setattr(auth, "_SECRET_FILE", tmp_path / ".jwt_secret")
    first = auth._load_secret_key()
    assert len(first) >= 40
    assert auth._load_secret_key() == first
