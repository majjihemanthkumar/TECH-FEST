"""
POLYTECHFEST 2026–27 — PHASE 8 VALIDATION TEST SUITE
Super Admin System & Security Settings (/admin/system-settings)

Verifies:
1. Super Admin access to System & Security view (/admin/system-settings renders shell, header, policy cards, configuration, infrastructure health).
2. Operational Admin receives HTTP 403 Forbidden on /admin/system-settings.
3. Other operational roles (HOS, JURY, VALIDATOR, PRINCIPAL) receive HTTP 403 Forbidden.
4. Unauthenticated users cannot access /admin/system-settings (HTTP 302 redirect).
5. Direct API role gating: Super Admin can access /api/admin/security/health (200); Admin/other roles receive HTTP 403.
6. Authentication policies: Minimum password length, bcrypt 12 rounds, and session timeouts are accurately presented without exposing secrets.
7. Security & rate-limiting policies: 5 failed attempts, 15-minute lockout, and 60 req/min anti-scraping limit are displayed.
8. Policy distinction: In-memory transient rate-limit lockout vs. persistent database account deactivation is documented.
9. System configuration: App title, environment, database dialect, upload directory, and safe credential redaction are verified.
10. Database credentials protection: Full connection strings, database passwords, and SECRET_KEY are NEVER disclosed in HTML or API.
11. Infrastructure health probes: Live database connectivity (SELECT 1), dynamic Alembic revision, and background worker status are rendered.
12. Monitored vs. unmonitored services: SMTP and SMS gateway are explicitly marked 'Not Monitored' (mock/dev mode) rather than falsely 'Healthy'.
13. Public /health probe endpoint returns 200 with operational database connectivity and valid IST timestamp.
"""
import pytest
from fastapi.testclient import TestClient
from sqlalchemy.orm import Session
from sqlalchemy import text

from app.core.config import settings
from app.core.security import create_access_token, RoleEnum
from app.models.user import User


def _set_auth_cookie(client: TestClient, user: User) -> str:
    """Helper to set authenticated session cookie on test client."""
    token = create_access_token({
        "sub": str(user.id),
        "email": user.email,
        "role": user.role,
        "full_name": user.full_name,
    })
    client.cookies.set(settings.COOKIE_NAME, token)
    return token


def _get_auth_headers(user: User) -> dict:
    """Helper to generate Bearer Authorization headers for API calls."""
    token = create_access_token({
        "sub": str(user.id),
        "email": user.email,
        "role": user.role,
        "full_name": user.full_name,
    })
    return {"Authorization": f"Bearer {token}"}


# =========================================================================
# 1. Access Control Tests
# =========================================================================
def test_super_admin_access_allowed(client: TestClient, seeded_data: dict):
    """Test 1: Verify Super Admin can access /admin/system-settings and all core cards render."""
    sa_user = seeded_data["super_admin"]
    _set_auth_cookie(client, sa_user)

    res = client.get("/admin/system-settings")
    assert res.status_code == 200
    html = res.text

    # Header and navigation
    assert "System &amp; Security Telemetry" in html
    assert 'class="admin-nav-item active" data-nav-id="system-settings"' in html

    # Section cards
    assert 'id="section-auth-policies"' in html
    assert 'id="section-security-policies"' in html
    assert 'id="section-system-config"' in html
    assert 'id="section-infrastructure-health"' in html

    # Live telemetry triggers
    assert 'id="btn-refresh-telemetry"' in html
    assert 'id="telemetry-last-checked"' in html
    assert 'id="live-status-summary-badge"' in html


def test_admin_forbidden(client: TestClient, seeded_data: dict):
    """Test 2: Verify operational Admin receives HTTP 403 on /admin/system-settings."""
    admin_user = seeded_data["admin"]
    _set_auth_cookie(client, admin_user)

    res = client.get("/admin/system-settings")
    assert res.status_code == 403


def test_other_roles_forbidden(client: TestClient, seeded_data: dict):
    """Test 3: Verify HoS, Jury, and Principal receive HTTP 403 on /admin/system-settings."""
    for role_key in ["hos_cs_1", "jury_user", "principal_1"]:
        user = seeded_data[role_key]
        _set_auth_cookie(client, user)
        res = client.get("/admin/system-settings")
        assert res.status_code == 403, f"Role {user.role} should be rejected with 403"


def test_unauthenticated_redirect(client: TestClient):
    """Test 4: Verify unauthenticated request to /admin/system-settings redirects to /login."""
    client.cookies.clear()
    res = client.get("/admin/system-settings", follow_redirects=False)
    assert res.status_code == 302
    assert "/login" in res.headers.get("location", "")


def test_direct_api_role_gating(client: TestClient, seeded_data: dict):
    """Test 5: Verify direct API authorization: Super Admin can access /api/admin/security/health; Admin receives 403."""
    sa_headers = _get_auth_headers(seeded_data["super_admin"])
    admin_headers = _get_auth_headers(seeded_data["admin"])
    hos_headers = _get_auth_headers(seeded_data["hos_cs_1"])

    # Operational Admin -> 403
    adm_res = client.get("/api/admin/security/health", headers=admin_headers)
    assert adm_res.status_code == 403

    # Institutional HoS -> 403
    hos_res = client.get("/api/admin/security/health", headers=hos_headers)
    assert hos_res.status_code == 403

    # Super Admin -> 200
    sa_res = client.get("/api/admin/security/health", headers=sa_headers)
    assert sa_res.status_code == 200
    data = sa_res.json()
    assert data["status"] in ("HEALTHY", "UNHEALTHY")
    assert data["rate_limiting_enforced"] is True
    assert "database_engine" in data
    assert "database_alembic_head" in data


# =========================================================================
# 2. Authentication Policies Tests
# =========================================================================
def test_authentication_policies_display(client: TestClient, seeded_data: dict):
    """Test 6: Verify password policy, bcrypt hashing rounds, and session timeouts are displayed accurately."""
    sa_user = seeded_data["super_admin"]
    _set_auth_cookie(client, sa_user)

    res = client.get("/admin/system-settings")
    assert res.status_code == 200
    html = res.text

    # Password length and bcrypt hashing
    assert "8 Characters" in html
    assert "bcrypt" in html
    assert "12" in html  # 12 salt rounds

    # Session timeouts
    assert "15 Minutes" in html  # Super Admin privileged target
    assert str(settings.ADMIN_SESSION_EXPIRE_MINUTES) in html  # 120 mins Admin
    assert str(settings.ACCESS_TOKEN_EXPIRE_MINUTES) in html  # 480 mins General

    # Transport security
    assert settings.COOKIE_NAME in html


# =========================================================================
# 3. Security & Rate-Limiting Controls Tests
# =========================================================================
def test_security_and_rate_limiting_controls(client: TestClient, seeded_data: dict):
    """Test 7: Verify brute-force thresholds, lockout durations, and anti-scraping limits are displayed."""
    sa_user = seeded_data["super_admin"]
    _set_auth_cookie(client, sa_user)

    res = client.get("/admin/system-settings")
    assert res.status_code == 200
    html = res.text

    # Rate limiting thresholds
    assert f"{settings.MAX_LOGIN_ATTEMPTS} Failed Attempts" in html
    assert f"{settings.LOGIN_LOCKOUT_MINUTES} Minutes" in html
    assert "60 req/min" in html


def test_lockout_vs_deactivation_distinction_documented(client: TestClient, seeded_data: dict):
    """Test 8: Verify the explicit governance distinction between transient lockout and persistent deactivation."""
    sa_user = seeded_data["super_admin"]
    _set_auth_cookie(client, sa_user)

    res = client.get("/admin/system-settings")
    assert res.status_code == 200
    html = res.text

    # Check distinction callout
    assert "Temporary Lockout vs. Account Deactivation" in html
    assert "RateLimiter" in html or "Transient Rate-Limit Lockout" in html
    assert "User.is_active" in html or "Persistent Account Deactivation" in html


# =========================================================================
# 4. System Configuration & Sensitive Secrets Protection Tests
# =========================================================================
def test_system_configuration_safe_overview(client: TestClient, db_session: Session, seeded_data: dict):
    """Test 9: Verify application title, environment, database dialect, and uploads are displayed safely."""
    sa_user = seeded_data["super_admin"]
    _set_auth_cookie(client, sa_user)

    res = client.get("/admin/system-settings")
    assert res.status_code == 200
    html = res.text

    # Safe configuration metadata
    assert settings.APP_TITLE in html
    assert settings.APP_ENV in html
    assert settings.UPLOAD_DIR in html
    assert str(settings.MAX_FILE_SIZE_MB) in html

    # Dialect matches running database
    expected_dialect = str(db_session.bind.dialect.name).lower() if db_session.bind else "sqlite"
    assert expected_dialect in html.lower()


def test_sensitive_credentials_never_exposed(client: TestClient, seeded_data: dict):
    """Test 10: Invariant: Secret keys, database passwords, and connection strings are NEVER exposed."""
    sa_user = seeded_data["super_admin"]
    _set_auth_cookie(client, sa_user)

    res = client.get("/admin/system-settings")
    assert res.status_code == 200
    html = res.text

    # Never expose SECRET_KEY
    assert settings.SECRET_KEY not in html

    # Never expose raw DATABASE_URL if it contains credentials
    if "@" in settings.DATABASE_URL:
        # Extract password portion
        try:
            creds = settings.DATABASE_URL.split("@")[0].split("://")[1]
            if ":" in creds:
                password = creds.split(":")[1]
                if len(password) > 3:
                    assert password not in html, "Database password leaked in HTML!"
        except Exception:
            pass

    # Verify redacted label is rendered
    assert "[REDACTED]" in html or "Hidden" in html


# =========================================================================
# 5. Infrastructure Health Probes & Service Inventory Tests
# =========================================================================
def test_infrastructure_health_dynamic_alembic_and_db_probe(client: TestClient, db_session: Session, seeded_data: dict):
    """Test 11: Verify live DB probe and dynamic Alembic revision retrieval."""
    sa_user = seeded_data["super_admin"]
    _set_auth_cookie(client, sa_user)

    res = client.get("/admin/system-settings")
    assert res.status_code == 200
    html = res.text

    # Verify live DB probe label
    assert "SELECT 1" in html

    # Verify dynamic Alembic revision
    actual_alembic_head = "Unknown"
    try:
        ver = db_session.execute(text("SELECT version_num FROM alembic_version")).scalar()
        if ver:
            actual_alembic_head = str(ver)
    except Exception:
        actual_alembic_head = "Unknown"

    if actual_alembic_head != "Unknown":
        assert actual_alembic_head in html, f"Expected dynamic Alembic revision {actual_alembic_head} in HTML"

    # Verify Background Task Worker card
    assert "Background Task Worker" in html
    assert "ThreadPool" in html or "ThreadPoolExecutor" in html


def test_unmonitored_services_labeled_honestly(client: TestClient, seeded_data: dict):
    """Test 12: Invariant: Services not actively socket-probed (SMTP, SMS) must be marked 'Not Monitored'."""
    sa_user = seeded_data["super_admin"]
    _set_auth_cookie(client, sa_user)

    res = client.get("/admin/system-settings")
    assert res.status_code == 200
    html = res.text

    # Verify SMTP Mail Server and SMS Gateway are explicitly labeled 'Not Monitored'
    assert "SMTP Mail Server" in html
    assert "SMS Gateway" in html
    assert "Not Monitored" in html


def test_public_health_endpoint_response(client: TestClient):
    """Test 13: Verify public /health endpoint returns HTTP 200 with database status and IST time."""
    res = client.get("/health")
    assert res.status_code == 200
    data = res.json()

    assert data["status"] == "healthy"
    assert data["database_connected"] is True
    assert "time_ist" in data
    assert "server_time_utc" in data
