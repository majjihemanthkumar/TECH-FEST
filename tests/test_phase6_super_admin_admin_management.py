"""
POLYTECHFEST 2026–27 — PHASE 6 VALIDATION TEST SUITE
Super Admin Admin Management & Account Governance (/admin/admins)
Verifies:
1. Super Admin access to Admin Management view (/admin/admins renders shell, stats, table, modals).
2. Admin receives HTTP 403 Forbidden on /admin/admins.
3. Unauthenticated users cannot access /admin/admins (302/307 redirect).
4. Super Admin can provision an operational Admin account.
5. Duplicate account creation is rejected (400 Bad Request).
6. Invalid inputs (invalid email, password < 8 chars) are rejected (422/400).
7. Admin cannot promote themselves to Super Admin (403 Forbidden).
8. Admin cannot create another Admin account (403 Forbidden).
9. Super Admin can activate and deactivate Admin accounts with audit logging.
10. Super Admin accounts cannot be modified through Admin Management (exclusion, self-deactivation block, admin protection).
11. Password reset works securely without exposing plaintext passwords or hashes.
12. Account activation status (User.is_active) is strictly independent of temporary rate-limit lockouts.
13. Unauthorized direct API requests from other roles (HOS, JURY, Unauthenticated) are rejected.
"""
import pytest
from datetime import datetime, timezone
from fastapi.testclient import TestClient
from sqlalchemy.orm import Session

from app.core.config import settings
from app.core.security import create_access_token, verify_password, RoleEnum
from app.core.rate_limiter import RateLimiter, _login_failures
from app.models.edition import Edition
from app.models.user import User
from app.models.audit import AuditLog


def _set_auth_cookie(client: TestClient, user):
    """Helper to set authenticated session cookie on test client."""
    token = create_access_token({
        "sub": str(user.id),
        "email": user.email,
        "role": user.role,
        "full_name": user.full_name,
    })
    client.cookies.set(settings.COOKIE_NAME, token)
    return token


def _get_auth_headers(user):
    """Helper to generate Bearer Authorization headers for API calls."""
    token = create_access_token({
        "sub": str(user.id),
        "email": user.email,
        "role": user.role,
        "full_name": user.full_name,
    })
    return {"Authorization": f"Bearer {token}"}


# =========================================================================
# 1. Super Admin Access & UI Rendering
# =========================================================================
def test_super_admin_admins_view_renders_shell_and_modals(client: TestClient, seeded_data: dict):
    """
    Test 1: Verify Super Admin access to /admin/admins renders the shared shell,
    page title, statistics cards, admin catalog table, and all 4 governance modals.
    """
    sa_user = seeded_data["super_admin"]
    _set_auth_cookie(client, sa_user)

    res = client.get("/admin/admins")
    assert res.status_code == 200
    html = res.text

    # Shell elements & active navigation highlighting
    assert "admin-shell-container" in html
    assert "Admin Management &amp; Account Governance" in html
    assert 'class="admin-nav-item active" data-nav-id="admins"' in html

    # Stat Cards
    assert 'id="stat-total-admins"' in html
    assert 'id="stat-active-admins"' in html
    assert 'id="stat-inactive-admins"' in html
    assert 'id="stat-season-admins"' in html

    # Catalog Table & Toolbar
    assert 'id="table-admins"' in html
    assert 'id="admin-search-input"' in html
    assert 'id="admin-status-filter"' in html

    # Modals presence
    assert 'id="modal-create-admin"' in html
    assert 'id="modal-admin-details"' in html
    assert 'id="modal-reset-password"' in html
    assert 'id="modal-confirm-status"' in html

    # Security policy banner
    assert "Account Status vs. Temporary Lockout" in html

    # Script linkage
    assert "/static/js/administration/super_admin/admin_mgmt.js" in html


# =========================================================================
# 2. Strict Role Gating: Admin receives 403
# =========================================================================
def test_admin_receives_http_403_on_admin_management(client: TestClient, seeded_data: dict):
    """
    Test 2: Operational Admin (RoleEnum.ADMIN) receives HTTP 403 Forbidden.
    """
    admin_user = seeded_data["admin"]
    _set_auth_cookie(client, admin_user)

    res = client.get("/admin/admins")
    assert res.status_code == 403
    assert "Super Admin governance only" in res.text


# =========================================================================
# 3. Unauthenticated User Access Blocked
# =========================================================================
def test_unauthenticated_user_redirected_to_login(client: TestClient):
    """
    Test 3: Unauthenticated request to /admin/admins is redirected to /login.
    """
    client.cookies.clear()
    res = client.get("/admin/admins", follow_redirects=False)
    assert res.status_code in (302, 307)
    assert "/login" in res.headers.get("location", "")


# =========================================================================
# 4. Super Admin Can Provision an Admin Account
# =========================================================================
def test_super_admin_can_provision_admin_account(client: TestClient, db_session: Session, seeded_data: dict):
    """
    Test 4: Super Admin can provision a new Admin account.
    Verifies that the response omits plaintext passwords and password hashes.
    """
    sa_user = seeded_data["super_admin"]
    sa_headers = _get_auth_headers(sa_user)
    edition = seeded_data["edition"]

    payload = {
        "edition_id": edition.id,
        "email": "deputy.operations@polytechfest.in",
        "full_name": "Deputy Operations Admin",
        "role": "ADMIN",
        "password": "SecureAdminKey2026!",
    }

    res = client.post("/api/admin/users", json=payload, headers=sa_headers)
    assert res.status_code == 201
    data = res.json()

    assert data["email"] == "deputy.operations@polytechfest.in"
    assert data["full_name"] == "Deputy Operations Admin"
    assert data["role"] == "ADMIN"
    assert data["is_active"] is True
    assert "password" not in data, "Plaintext password must NEVER be in response"
    assert "password_hash" not in data, "Password hash must NEVER be in response"

    # Verify user in database
    db_user = db_session.query(User).filter(User.email == "deputy.operations@polytechfest.in").first()
    assert db_user is not None
    assert db_user.role == "ADMIN"
    assert verify_password("SecureAdminKey2026!", db_user.password_hash) is True


# =========================================================================
# 5. Duplicate Account Creation is Rejected
# =========================================================================
def test_duplicate_admin_account_creation_rejected(client: TestClient, seeded_data: dict):
    """
    Test 5: Attempting to create an Admin with an existing email returns 400 Bad Request.
    """
    sa_user = seeded_data["super_admin"]
    sa_headers = _get_auth_headers(sa_user)
    edition = seeded_data["edition"]

    # Try creating with seeded admin's email
    existing_email = seeded_data["admin"].email
    payload = {
        "edition_id": edition.id,
        "email": existing_email,
        "full_name": "Duplicate Admin Attempt",
        "role": "ADMIN",
        "password": "ValidPassword2026!",
    }

    res = client.post("/api/admin/users", json=payload, headers=sa_headers)
    assert res.status_code == 400
    assert "already exists" in res.json()["detail"].lower()


# =========================================================================
# 6. Invalid Input & Weak Passwords Rejected
# =========================================================================
def test_invalid_input_and_weak_passwords_rejected(client: TestClient, seeded_data: dict):
    """
    Test 6: Invalid email format and weak passwords (< 8 chars) are rejected.
    """
    sa_user = seeded_data["super_admin"]
    sa_headers = _get_auth_headers(sa_user)
    edition = seeded_data["edition"]

    # 1. Invalid email format
    invalid_email_payload = {
        "edition_id": edition.id,
        "email": "not-an-email-address",
        "full_name": "Test User",
        "role": "ADMIN",
        "password": "ValidPassword2026!",
    }
    res_email = client.post("/api/admin/users", json=invalid_email_payload, headers=sa_headers)
    assert res_email.status_code in (400, 422)

    # 2. Weak password (< 8 chars)
    weak_pwd_payload = {
        "edition_id": edition.id,
        "email": "weak.pwd@polytechfest.in",
        "full_name": "Weak Pwd Admin",
        "role": "ADMIN",
        "password": "short",
    }
    res_pwd = client.post("/api/admin/users", json=weak_pwd_payload, headers=sa_headers)
    assert res_pwd.status_code in (400, 422)


# =========================================================================
# 7. Admin Cannot Promote Themselves to Super Admin
# =========================================================================
def test_admin_cannot_promote_themselves_to_super_admin(client: TestClient, seeded_data: dict):
    """
    Test 7: Operational Admin attempting to promote themselves or another user to
    SUPER_ADMIN receives HTTP 403 Forbidden.
    """
    admin_user = seeded_data["admin"]
    admin_headers = _get_auth_headers(admin_user)

    # Self-promotion
    res_self = client.patch(
        f"/api/admin/users/{admin_user.id}/role",
        json={"role": "SUPER_ADMIN"},
        headers=admin_headers,
    )
    assert res_self.status_code == 403

    # Promoting another user (e.g. an HoS) to SUPER_ADMIN
    hos_id = seeded_data["hos_cs_1"].id
    res_promo = client.patch(
        f"/api/admin/users/{hos_id}/role",
        json={"role": "SUPER_ADMIN"},
        headers=admin_headers,
    )
    assert res_promo.status_code == 403


# =========================================================================
# 8. Admin Cannot Create Another Admin Account
# =========================================================================
def test_admin_cannot_create_another_admin_account(client: TestClient, seeded_data: dict):
    """
    Test 8: Operational Admin cannot create another Admin account (HTTP 403 Forbidden).
    """
    admin_user = seeded_data["admin"]
    admin_headers = _get_auth_headers(admin_user)
    edition = seeded_data["edition"]

    payload = {
        "edition_id": edition.id,
        "email": "rogue.admin@polytechfest.in",
        "full_name": "Rogue Operational Admin",
        "role": "ADMIN",
        "password": "ValidPassword2026!",
    }

    res = client.post("/api/admin/users", json=payload, headers=admin_headers)
    assert res.status_code == 403
    assert "Admins cannot create Admin accounts" in res.json()["detail"]


# =========================================================================
# 9. Super Admin Can Activate and Deactivate Admin Accounts
# =========================================================================
def test_super_admin_activate_and_deactivate_admin(client: TestClient, db_session: Session, seeded_data: dict):
    """
    Test 9: Super Admin can suspend (deactivate) and reactivate Admin accounts.
    Verifies audit log recording for USER_STATUS_UPDATED.
    """
    sa_user = seeded_data["super_admin"]
    sa_headers = _get_auth_headers(sa_user)
    admin_user = seeded_data["admin"]

    # 1. Suspend Admin
    res_deact = client.patch(
        f"/api/admin/users/{admin_user.id}/status",
        json={"is_active": False},
        headers=sa_headers,
    )
    assert res_deact.status_code == 200
    assert res_deact.json()["is_active"] is False
    db_session.refresh(admin_user)
    assert admin_user.is_active is False

    # 2. Reactivate Admin
    res_act = client.patch(
        f"/api/admin/users/{admin_user.id}/status",
        json={"is_active": True},
        headers=sa_headers,
    )
    assert res_act.status_code == 200
    assert res_act.json()["is_active"] is True
    db_session.refresh(admin_user)
    assert admin_user.is_active is True

    # 3. Check audit trail
    audit_entry = (
        db_session.query(AuditLog)
        .filter(
            AuditLog.action == "USER_STATUS_UPDATED",
            AuditLog.target_record_id == admin_user.id,
        )
        .order_by(AuditLog.id.desc())
        .first()
    )
    assert audit_entry is not None
    assert audit_entry.user_id == sa_user.id


# =========================================================================
# 10. Super Admin Accounts Cannot Be Modified Through Admin Management
# =========================================================================
def test_super_admin_accounts_protected_from_modification(client: TestClient, seeded_data: dict):
    """
    Test 10:
    - Super Admin accounts are excluded from the Admin Management catalog.
    - Self-deactivation of logged-in Super Admin is blocked (403).
    - Operational Admin cannot deactivate or modify a Super Admin account (403).
    """
    sa_user = seeded_data["super_admin"]
    sa_headers = _get_auth_headers(sa_user)
    admin_headers = _get_auth_headers(seeded_data["admin"])

    # 1. Verify /admin/admins catalog does NOT contain the Super Admin in its table
    _set_auth_cookie(client, sa_user)
    res_ui = client.get("/admin/admins")
    assert res_ui.status_code == 200
    assert f'data-admin-id="{sa_user.id}"' not in res_ui.text, "Super Admin must NOT be in Admin Management table"

    # 2. Self-deactivation blocked
    res_self_deact = client.patch(
        f"/api/admin/users/{sa_user.id}/status",
        json={"is_active": False},
        headers=sa_headers,
    )
    assert res_self_deact.status_code == 403
    assert "cannot deactivate their own account" in res_self_deact.json()["detail"].lower()

    # 3. Operational Admin cannot deactivate Super Admin
    res_admin_attack = client.patch(
        f"/api/admin/users/{sa_user.id}/status",
        json={"is_active": False},
        headers=admin_headers,
    )
    assert res_admin_attack.status_code == 403
    assert "Super Admin" in res_admin_attack.json()["detail"]


# =========================================================================
# 11. Password Reset Works Without Exposing Plaintext Passwords or Hashes
# =========================================================================
def test_password_reset_without_exposing_credentials(client: TestClient, db_session: Session, seeded_data: dict):
    """
    Test 11: Super Admin can reset Admin password.
    - Plaintext password and hashes are NEVER returned in response.
    - Password minimum length (8 chars) is enforced.
    - Password hash in DB updates and works.
    - Plaintext password is NOT leaked in AuditLog.
    """
    sa_user = seeded_data["super_admin"]
    sa_headers = _get_auth_headers(sa_user)
    admin_user = seeded_data["admin"]
    old_hash = admin_user.password_hash

    # 1. Short password rejected
    res_short = client.post(
        f"/api/admin/users/{admin_user.id}/reset-password",
        json={"new_password": "short"},
        headers=sa_headers,
    )
    assert res_short.status_code in (400, 422)

    # 2. Valid password reset
    new_secret = "CompletelyNewSecretKey2026!"
    res_reset = client.post(
        f"/api/admin/users/{admin_user.id}/reset-password",
        json={"new_password": new_secret},
        headers=sa_headers,
    )
    assert res_reset.status_code == 200
    data = res_reset.json()
    assert "message" in data
    assert "password" not in data
    assert "password_hash" not in data

    # 3. Verify DB update
    db_session.refresh(admin_user)
    assert admin_user.password_hash != old_hash
    assert verify_password(new_secret, admin_user.password_hash) is True

    # 4. Verify plaintext password is NOT in AuditLog
    audit_entry = (
        db_session.query(AuditLog)
        .filter(
            AuditLog.action == "USER_PASSWORD_RESET",
            AuditLog.target_record_id == admin_user.id,
        )
        .order_by(AuditLog.id.desc())
        .first()
    )
    assert audit_entry is not None
    assert new_secret not in str(audit_entry.after_state)
    assert new_secret not in str(audit_entry.before_state)


# =========================================================================
# 12. Account Activation is Strictly Independent of Rate-Limit Lockout
# =========================================================================
def test_account_activation_independent_of_rate_limiting(client: TestClient, db_session: Session, seeded_data: dict):
    """
    Test 12: Architectural Invariant Verification:
    - User.is_active is persistent in DB and governs account authorization.
    - Rate-limiting lockout is temporary in-memory state.
    - Toggling User.is_active=True does NOT clear an active in-memory lockout.
    """
    admin_user = seeded_data["admin"]
    sa_headers = _get_auth_headers(seeded_data["super_admin"])

    # Simulate in-memory rate-limiter lockout for this admin's email
    rate_key = f"127.0.0.1_{admin_user.email}"
    now = datetime.now(timezone.utc).timestamp()
    _login_failures[rate_key] = (5, now, now + 900)  # Locked for 15 minutes

    # User remains is_active=True in DB
    db_session.refresh(admin_user)
    assert admin_user.is_active is True

    # Verify RateLimiter raises 429
    with pytest.raises(Exception) as exc_info:
        RateLimiter.check_login_rate_limit(rate_key)
    assert exc_info.value.status_code == 429

    # Calling status update to set is_active=True must NOT reset the rate limiter
    client.patch(
        f"/api/admin/users/{admin_user.id}/status",
        json={"is_active": True},
        headers=sa_headers,
    )

    # In-memory rate limit remains intact
    assert rate_key in _login_failures
    with pytest.raises(Exception) as exc_info:
        RateLimiter.check_login_rate_limit(rate_key)
    assert exc_info.value.status_code == 429

    # Clean up rate limit state
    _login_failures.pop(rate_key, None)


# =========================================================================
# 13. Unauthorized Direct API Requests Rejected
# =========================================================================
def test_unauthorized_direct_api_requests_rejected(client: TestClient, seeded_data: dict):
    """
    Test 13: Non-administrative roles (HOS, JURY) and unauthenticated callers
    cannot query or modify admin users via API endpoints.
    """
    hos_headers = _get_auth_headers(seeded_data["hos_cs_1"])

    # 1. HoS cannot list users via admin API
    res_hos = client.get("/api/admin/users?role=ADMIN", headers=hos_headers)
    assert res_hos.status_code == 403

    # 2. HoS cannot reset password
    admin_id = seeded_data["admin"].id
    res_hos_reset = client.post(
        f"/api/admin/users/{admin_id}/reset-password",
        json={"new_password": "HackedPassword2026!"},
        headers=hos_headers,
    )
    assert res_hos_reset.status_code == 403

    # 3. Unauthenticated request to /api/admin/users
    client.cookies.clear()
    res_unauth = client.get("/api/admin/users")
    assert res_unauth.status_code in (401, 403)
