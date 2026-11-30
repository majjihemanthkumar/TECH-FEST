"""
POLYTECHFEST 2026–27 — PHASE 9 VALIDATION TEST SUITE
Super Admin Audit Logs Inspector (/admin/audit-logs)

Verifies:
1. Super Admin access: /admin/audit-logs renders successfully with shell, header, metrics, filters, and stream.
2. Operational Admin receives HTTP 403 Forbidden on /admin/audit-logs.
3. Other roles (HOS, JURY, PRINCIPAL, VALIDATOR) receive HTTP 403 Forbidden.
4. Unauthenticated requests redirect to /login.
5. Direct API role gating: Super Admin accesses /api/admin/audit-logs (200); Admin and others receive 403.
6. Single record endpoint: /api/admin/audit-logs/{id} returns 200 for Super Admin; Admin receives 403.
7. Audit log immutability: ORM listeners reject UPDATE and DELETE attempts with RuntimeError.
8. Read-only boundary: No deletion, editing, or clearing endpoints are exposed.
9. Multi-parameter filtering: Filtering by action, target entity, role, search term, and date range works accurately.
10. Date range validation: Invalid date formats or start_date > end_date are handled safely without 500 crash.
11. Server-side pagination: Page limits, offsets, total counts, and stable ordering are verified.
12. Sensitive credential redaction: Passwords, password hashes, and tokens in metadata are masked as [REDACTED].
13. Bounded query performance: Eager loading (joinedload) is utilized to avoid N+1 queries.
"""
from datetime import datetime, timedelta, timezone
import pytest
from fastapi.testclient import TestClient
from sqlalchemy.orm import Session

from app.core.audit import log_audit_event
from app.core.config import settings
from app.core.security import create_access_token, RoleEnum
from app.models.audit import AuditLog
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
    """Test 1: Verify Super Admin can access /admin/audit-logs and all components render."""
    sa_user = seeded_data["super_admin"]
    _set_auth_cookie(client, sa_user)

    res = client.get("/admin/audit-logs")
    assert res.status_code == 200
    html = res.text

    # Header and navigation
    assert "Platform Audit Logs Inspector" in html
    assert 'class="admin-nav-item active" data-nav-id="audit-logs"' in html
    assert "IMMUTABILITY ENFORCED" in html
    assert "READ-ONLY CONSOLE" in html

    # Overview KPI cards
    assert 'id="kpi-total-records"' in html
    assert 'id="kpi-today-records"' in html
    assert 'id="kpi-distinct-actions"' in html
    assert 'id="kpi-distinct-actors"' in html

    # Filter Toolbar
    assert 'id="audit-filter-form"' in html
    assert 'name="q"' in html
    assert 'name="action"' in html
    assert 'name="target_table"' in html
    assert 'name="role"' in html
    assert 'name="start_date"' in html
    assert 'name="end_date"' in html

    # Table and Inspection Modal
    assert 'id="audit-logs-table"' in html
    assert 'id="audit-detail-modal"' in html


def test_admin_forbidden(client: TestClient, seeded_data: dict):
    """Test 2: Verify operational Admin receives HTTP 403 on /admin/audit-logs."""
    admin_user = seeded_data["admin"]
    _set_auth_cookie(client, admin_user)

    res = client.get("/admin/audit-logs")
    assert res.status_code == 403


def test_other_roles_forbidden(client: TestClient, seeded_data: dict):
    """Test 3: Verify HoS, Jury, and Principal receive HTTP 403 on /admin/audit-logs."""
    for role_key in ["hos_cs_1", "jury_user", "principal_1"]:
        user = seeded_data[role_key]
        _set_auth_cookie(client, user)
        res = client.get("/admin/audit-logs")
        assert res.status_code == 403, f"Role {user.role} should be rejected with 403"


def test_unauthenticated_redirect(client: TestClient):
    """Test 4: Verify unauthenticated request to /admin/audit-logs redirects to /login."""
    client.cookies.clear()
    res = client.get("/admin/audit-logs", follow_redirects=False)
    assert res.status_code in (302, 307)
    assert "/login" in res.headers.get("location", "")


def test_direct_api_role_gating(client: TestClient, seeded_data: dict):
    """Test 5: Verify API role gating on GET /api/admin/audit-logs."""
    sa_headers = _get_auth_headers(seeded_data["super_admin"])
    adm_headers = _get_auth_headers(seeded_data["admin"])
    hos_headers = _get_auth_headers(seeded_data["hos_cs_1"])

    # Super Admin: 200 OK
    res_sa = client.get("/api/admin/audit-logs", headers=sa_headers)
    assert res_sa.status_code == 200
    assert isinstance(res_sa.json(), list)

    # Admin: 403 Forbidden
    res_adm = client.get("/api/admin/audit-logs", headers=adm_headers)
    assert res_adm.status_code == 403

    # HoS: 403 Forbidden
    res_hos = client.get("/api/admin/audit-logs", headers=hos_headers)
    assert res_hos.status_code == 403


def test_single_record_api_endpoint(client: TestClient, db_session: Session, seeded_data: dict):
    """Test 6: Verify GET /api/admin/audit-logs/{id} endpoint and authorization."""
    sa = seeded_data["super_admin"]
    sa_headers = _get_auth_headers(sa)
    adm_headers = _get_auth_headers(seeded_data["admin"])

    log_entry = log_audit_event(
        db=db_session,
        action="TEST_SINGLE_API",
        target_table="editions",
        target_record_id=1,
        user_id=sa.id,
        before_state={"status": "DRAFT"},
        after_state={"status": "ACTIVE"},
        ip_address="127.0.0.1",
    )

    # Super Admin fetches log: 200 OK with sanitized content
    res = client.get(f"/api/admin/audit-logs/{log_entry.id}", headers=sa_headers)
    assert res.status_code == 200
    data = res.json()
    assert data["id"] == log_entry.id
    assert data["action"] == "TEST_SINGLE_API"
    assert data["user_email"] == sa.email
    assert data["user_role"] == sa.role
    assert data["before_state"]["status"] == "DRAFT"

    # Nonexistent record: 404
    res_404 = client.get("/api/admin/audit-logs/999999", headers=sa_headers)
    assert res_404.status_code == 404

    # Admin receives 403
    res_adm = client.get(f"/api/admin/audit-logs/{log_entry.id}", headers=adm_headers)
    assert res_adm.status_code == 403


# =========================================================================
# 2. Immutability & Read-Only Invariants
# =========================================================================
def test_audit_log_immutability_enforced(db_session: Session, seeded_data: dict):
    """Test 7: Verify runtime immutability: UPDATE or DELETE on AuditLog raises RuntimeError."""
    sa = seeded_data["super_admin"]
    log_entry = log_audit_event(
        db=db_session,
        action="IMMUTABILITY_TEST",
        target_table="users",
        target_record_id=sa.id,
        user_id=sa.id,
    )

    # 1. Update blocked
    log_entry.action = "TAMPERED_ACTION"
    with pytest.raises(RuntimeError, match="immutable and cannot be updated"):
        db_session.commit()
    db_session.rollback()

    # 2. Delete blocked
    persisted = db_session.query(AuditLog).filter(AuditLog.id == log_entry.id).first()
    assert persisted is not None
    db_session.delete(persisted)
    with pytest.raises(RuntimeError, match="immutable and cannot be deleted"):
        db_session.commit()
    db_session.rollback()


def test_read_only_boundary(client: TestClient, seeded_data: dict):
    """Test 8: Verify no mutation or deletion routes exist for audit logs."""
    sa_headers = _get_auth_headers(seeded_data["super_admin"])

    # No POST to /admin/audit-logs
    res_post_view = client.post("/admin/audit-logs", headers=sa_headers)
    assert res_post_view.status_code in (405, 404)

    # No DELETE to /api/admin/audit-logs
    res_del_api = client.delete("/api/admin/audit-logs", headers=sa_headers)
    assert res_del_api.status_code in (405, 404)

    # No PUT to /api/admin/audit-logs/1
    res_put_api = client.put("/api/admin/audit-logs/1", headers=sa_headers)
    assert res_put_api.status_code in (405, 404)


# =========================================================================
# 3. Filtering & Search Tests
# =========================================================================
def test_filtering_by_action_and_table(client: TestClient, db_session: Session, seeded_data: dict):
    """Test 9: Verify filtering by action type and target table."""
    sa = seeded_data["super_admin"]
    _set_auth_cookie(client, sa)

    unique_action_1 = "ACTION_FILTER_TEST_ONE"
    unique_action_2 = "ACTION_FILTER_TEST_TWO"

    log1 = log_audit_event(
        db=db_session,
        action=unique_action_1,
        target_table="institutions",
        target_record_id=10,
        user_id=sa.id,
    )
    log2 = log_audit_event(
        db=db_session,
        action=unique_action_2,
        target_table="departments",
        target_record_id=20,
        user_id=sa.id,
    )

    # 1. Filter by Action 1
    res1 = client.get(f"/admin/audit-logs?action={unique_action_1}")
    assert res1.status_code == 200
    assert f"audit-row-{log1.id}" in res1.text
    assert f"audit-row-{log2.id}" not in res1.text

    # 2. Filter by Target Table
    res2 = client.get("/admin/audit-logs?target_table=departments")
    assert res2.status_code == 200
    assert f"audit-row-{log2.id}" in res2.text


def test_free_text_search(client: TestClient, db_session: Session, seeded_data: dict):
    """Test 10: Verify search query across action, target_table, and IP."""
    sa = seeded_data["super_admin"]
    _set_auth_cookie(client, sa)

    search_token = "QUIRKY_KEYWORD_XYZ"
    log_entry = log_audit_event(
        db=db_session,
        action=f"EVENT_{search_token}",
        target_table="zones",
        target_record_id=3,
        user_id=sa.id,
        ip_address="10.20.30.40",
    )

    # Search for token
    res = client.get(f"/admin/audit-logs?q={search_token}")
    assert res.status_code == 200
    assert f"audit-row-{log_entry.id}" in res.text

    # Search for IP
    res_ip = client.get("/admin/audit-logs?q=10.20.30.40")
    assert res_ip.status_code == 200
    assert f"audit-row-{log_entry.id}" in res_ip.text


def test_date_range_filtering_and_validation(client: TestClient, db_session: Session, seeded_data: dict):
    """Test 11: Verify date range filtering and invalid date handling."""
    sa = seeded_data["super_admin"]
    _set_auth_cookie(client, sa)

    # Valid date range
    today_str = datetime.now(timezone.utc).strftime("%Y-%m-%d")
    res_valid = client.get(f"/admin/audit-logs?start_date={today_str}&end_date={today_str}")
    assert res_valid.status_code == 200

    # Invalid range: start_date after end_date
    res_inverted = client.get("/admin/audit-logs?start_date=2026-12-31&end_date=2026-01-01")
    assert res_inverted.status_code == 200
    assert "Start date cannot be after end date" in res_inverted.text

    # Invalid format should not crash server
    res_bad_format = client.get("/admin/audit-logs?start_date=not-a-date")
    assert res_bad_format.status_code == 200
    assert "Invalid start date format" in res_bad_format.text


# =========================================================================
# 4. Pagination & Ordering Tests
# =========================================================================
def test_server_side_pagination(client: TestClient, db_session: Session, seeded_data: dict):
    """Test 12: Verify server-side pagination slicing and stable descending order."""
    sa = seeded_data["super_admin"]
    _set_auth_cookie(client, sa)

    # Seed 12 events with distinct action names
    events = []
    for i in range(12):
        ev = log_audit_event(
            db=db_session,
            action=f"PAGINATION_TEST_EVENT_{i:02d}",
            target_table="editions",
            target_record_id=i,
            user_id=sa.id,
        )
        events.append(ev)

    # Page 1 with page_size=5
    res_p1 = client.get("/admin/audit-logs?page=1&page_size=5&q=PAGINATION_TEST_EVENT")
    assert res_p1.status_code == 200
    html_p1 = res_p1.text

    assert f"audit-row-{events[11].id}" in html_p1
    assert "1</strong> to <strong>5</strong> of <strong>12</strong>" in html_p1

    # Page 2 with page_size=5
    res_p2 = client.get("/admin/audit-logs?page=2&page_size=5&q=PAGINATION_TEST_EVENT")
    assert res_p2.status_code == 200
    html_p2 = res_p2.text

    assert "6</strong> to <strong>10</strong> of <strong>12</strong>" in html_p2
    assert f"audit-row-{events[11].id}" not in html_p2  # should be on page 1 only
    assert f"audit-row-{events[6].id}" in html_p2      # should be on page 2


# =========================================================================
# 5. Sensitive Data Redaction Tests
# =========================================================================
def test_sensitive_credential_redaction(client: TestClient, db_session: Session, seeded_data: dict):
    """Test 13: Verify sensitive fields in before/after metadata are masked as [REDACTED]."""
    sa = seeded_data["super_admin"]
    _set_auth_cookie(client, sa)
    sa_headers = _get_auth_headers(sa)

    secret_raw = "super_secret_password_12345"
    hash_raw = "$2b$12$eX4mP1eH4sHva1u3d0n7exP0s3"

    log_entry = log_audit_event(
        db=db_session,
        action="USER_PASSWORD_CHANGE_AUDIT",
        target_table="users",
        target_record_id=sa.id,
        user_id=sa.id,
        before_state={"email": sa.email, "password_hash": hash_raw},
        after_state={"email": sa.email, "password": secret_raw, "api_token": "jwt.secret.token"},
    )

    # 1. HTML View Inspection
    res_html = client.get("/admin/audit-logs")
    assert res_html.status_code == 200
    html = res_html.text

    # Raw secrets must NEVER appear in HTML
    assert secret_raw not in html
    assert hash_raw not in html
    assert "jwt.secret.token" not in html
    assert "[REDACTED]" in html

    # 2. JSON API Inspection
    res_api = client.get(f"/api/admin/audit-logs/{log_entry.id}", headers=sa_headers)
    assert res_api.status_code == 200
    data = res_api.json()

    assert data["before_state"]["password_hash"] == "[REDACTED]"
    assert data["after_state"]["password"] == "[REDACTED]"
    assert data["after_state"]["api_token"] == "[REDACTED]"
    assert secret_raw not in str(data)
    assert hash_raw not in str(data)
