from fastapi.testclient import TestClient
from app.core.config import settings
from app.core.security import hash_password, verify_password


def test_password_hashing():
    """Verify native bcrypt produces secure, verifiable hashes."""
    pwd = "APTechFest2026!"
    hashed = hash_password(pwd)
    assert hashed != pwd
    assert verify_password(pwd, hashed) is True
    assert verify_password("WrongPassword", hashed) is False


def test_login_success_sets_token_and_cookie(client: TestClient, seeded_data: dict):
    """Verify login authenticates valid user, returns JWT and sets HTTP-only cookie."""
    resp = client.post(
        "/api/auth/login",
        json={"email": "hos.cs@gpt01.ac.in", "password": "SecurePass123!"}
    )
    assert resp.status_code == 200
    data = resp.json()
    assert "access_token" in data
    assert data["role"] == "HOS"
    assert data["full_name"] == "HoS Computer GPT01"

    # Verify HTTP-only session cookie is set
    assert settings.COOKIE_NAME in resp.cookies
    cookie_val = resp.cookies[settings.COOKIE_NAME]
    assert len(cookie_val) > 20


def test_login_failed_wrong_password(client: TestClient, seeded_data: dict):
    """Verify wrong password returns 401 Unauthorized."""
    resp = client.post(
        "/api/auth/login",
        json={"email": "hos.cs@gpt01.ac.in", "password": "WrongPassword!"}
    )
    assert resp.status_code == 401
    assert "Incorrect email or password" in resp.json()["detail"]


def test_login_failed_nonexistent_user(client: TestClient):
    """Verify non-existent email returns 401 Unauthorized."""
    resp = client.post(
        "/api/auth/login",
        json={"email": "ghost@polytechfest.in", "password": "AnyPassword123!"}
    )
    assert resp.status_code == 401


def test_login_inactive_user_forbidden(client: TestClient, seeded_data: dict):
    """Verify inactive account is blocked with 403 Forbidden."""
    resp = client.post(
        "/api/auth/login",
        json={"email": "inactive@polytechfest.in", "password": "SecurePass123!"}
    )
    assert resp.status_code == 403
    assert "inactive" in resp.json()["detail"].lower()


def test_auth_me_with_bearer_token(client: TestClient, seeded_data: dict):
    """Verify /api/auth/me resolves current user profile using Bearer Authorization header."""
    login_resp = client.post(
        "/api/auth/login",
        json={"email": "principal@gpt01.ac.in", "password": "SecurePass123!"}
    )
    token = login_resp.json()["access_token"]

    me_resp = client.get(
        "/api/auth/me",
        headers={"Authorization": f"Bearer {token}"}
    )
    assert me_resp.status_code == 200
    user_info = me_resp.json()
    assert user_info["email"] == "principal@gpt01.ac.in"
    assert user_info["role"] == "PRINCIPAL"
    assert user_info["institution_name"] == "Govt Polytechnic Vijayawada"


def test_auth_me_with_session_cookie(client: TestClient, seeded_data: dict):
    """Verify /api/auth/me resolves current user profile using signed session cookie."""
    login_resp = client.post(
        "/api/auth/login",
        json={"email": "jury.verma@polytechfest.in", "password": "SecurePass123!"}
    )
    cookie_token = login_resp.cookies[settings.COOKIE_NAME]

    client.cookies.set(settings.COOKIE_NAME, cookie_token)
    me_resp = client.get("/api/auth/me")
    assert me_resp.status_code == 200
    assert me_resp.json()["role"] == "JURY"
    assert me_resp.json()["full_name"] == "Dr. K. Verma (Jury)"


def test_logout_clears_cookie(client: TestClient, seeded_data: dict):
    """Verify logout clears session cookie."""
    login_resp = client.post(
        "/api/auth/login",
        json={"email": "admin@polytechfest.in", "password": "SecurePass123!"}
    )
    token = login_resp.json()["access_token"]

    logout_resp = client.post(
        "/api/auth/logout",
        headers={"Authorization": f"Bearer {token}"}
    )
    assert logout_resp.status_code == 200
    # Cookie is deleted
    assert logout_resp.cookies.get(settings.COOKIE_NAME) is None or logout_resp.cookies.get(settings.COOKIE_NAME) == ""
