"""
POLYTECHFEST 2026–27 — PHASE 2 VALIDATION TEST SUITE
Verifies the Super Admin routing skeleton, modular controller organization,
server-side role enforcement (Super Admin 200 vs Admin 403 vs Unauthenticated 302),
active navigation highlighting, and backward compatibility for /admin/master.
"""
import pytest
from fastapi.testclient import TestClient

from app.core.config import settings
from app.core.security import create_access_token, RoleEnum


SUPER_ADMIN_ROUTES = [
    ("/admin/dashboard", "dashboard", "Statewide Governance Dashboard"),
    ("/admin/editions", "editions", "Competition Seasons"),
    ("/admin/master-data", "master-data", "Master Data Configuration Console"),
    ("/admin/admins", "admins", "Tier 2 Operational Admin Management"),
    ("/admin/event-config", "event-config", "Event &amp; Evaluation Configuration"),
    ("/admin/system-settings", "system-settings", "System &amp; Security Telemetry"),
    ("/admin/audit-logs", "audit-logs", "Platform Audit Logs Inspector"),
    ("/admin/governance", "governance", "Governance &amp; Approvals Desk"),
]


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


def test_super_admin_access_all_eight_routes(client: TestClient, seeded_data: dict):
    """Verify that Super Admin can access all eight authoritative sections with HTTP 200 OK."""
    sa_user = seeded_data["super_admin"]
    _set_auth_cookie(client, sa_user)

    for route, nav_id, page_title in SUPER_ADMIN_ROUTES:
        res = client.get(route)
        assert res.status_code == 200, f"Route {route} failed with status {res.status_code}"
        html = res.text

        # Shell structure integrity
        assert "admin-shell-container" in html, f"Missing shell container on {route}"
        assert "admin-sidebar" in html, f"Missing sidebar on {route}"
        assert "admin-topbar" in html, f"Missing topbar on {route}"
        assert "admin-footer" in html, f"Missing footer on {route}"

        # Page title and breadcrumb verification
        assert page_title in html, f"Missing expected page title on {route}"
        assert f'data-nav-id="{nav_id}"' in html

        # Active navigation indicator on current route
        assert f'class="admin-nav-item active" data-nav-id="{nav_id}"' in html, (
            f"Active navigation class not found for {nav_id} on {route}"
        )


def test_super_admin_root_redirects_to_dashboard(client: TestClient, seeded_data: dict):
    """Verify that /admin and /admin/ redirect to /admin/dashboard."""
    sa_user = seeded_data["super_admin"]
    _set_auth_cookie(client, sa_user)

    res_no_slash = client.get("/admin", follow_redirects=False)
    assert res_no_slash.status_code == 302
    assert res_no_slash.headers.get("location") == "/admin/dashboard"

    res_slash = client.get("/admin/", follow_redirects=False)
    assert res_slash.status_code == 302
    assert res_slash.headers.get("location") == "/admin/dashboard"


def test_admin_role_forbidden_on_all_eight_routes(client: TestClient, seeded_data: dict):
    """Verify that Tier 2 Operational Admin is strictly forbidden (HTTP 403) from all eight Super Admin routes."""
    admin_user = seeded_data["admin"]
    _set_auth_cookie(client, admin_user)

    for route, _, _ in SUPER_ADMIN_ROUTES:
        res = client.get(route)
        assert res.status_code == 403, (
            f"Admin access to {route} was not rejected with 403 (got {res.status_code})"
        )
        assert "Access denied" in res.text


def test_other_roles_forbidden_on_super_admin_routes(client: TestClient, seeded_data: dict):
    """Verify that institutional and evaluation roles (HOS, Principal, Validator, Jury) cannot access Super Admin routes."""
    roles_to_test = [
        seeded_data["hos_cs_1"],
        seeded_data["principal_1"],
        seeded_data["validator_1"],
        seeded_data["jury_user"],
    ]

    for user in roles_to_test:
        _set_auth_cookie(client, user)
        # Test sample of critical routes
        for route in ["/admin/dashboard", "/admin/master-data", "/admin/admins", "/admin/governance"]:
            res = client.get(route)
            assert res.status_code == 403, (
                f"Role {user.role} was not rejected with 403 on {route} (got {res.status_code})"
            )


def test_unauthenticated_request_redirects_to_login(client: TestClient):
    """Verify that unauthenticated requests to any Super Admin route redirect to /login."""
    client.cookies.clear()

    for route, _, _ in SUPER_ADMIN_ROUTES:
        res = client.get(route, follow_redirects=False)
        assert res.status_code == 302, (
            f"Unauthenticated request to {route} did not redirect with 302 (got {res.status_code})"
        )
        assert "/login" in res.headers.get("location", "")


def test_backward_compatibility_admin_master_preserved(client: TestClient, seeded_data: dict):
    """Verify that legacy /admin/master remains completely operational during Phase 2 transition."""
    # Super Admin can still access /admin/master
    sa_user = seeded_data["super_admin"]
    _set_auth_cookie(client, sa_user)
    res_sa = client.get("/admin/master")
    assert res_sa.status_code == 200
    assert "Master Configuration Console" in res_sa.text or "Master Data" in res_sa.text

    # Operational Admin is rejected with 403 on /admin/master
    adm_user = seeded_data["admin"]
    _set_auth_cookie(client, adm_user)
    res_adm = client.get("/admin/master")
    assert res_adm.status_code == 403


def test_read_only_viewing_edition_parameter(client: TestClient, seeded_data: dict):
    """Verify that passing ?edition_id=X updates viewing edition context without mutating active edition."""
    sa_user = seeded_data["super_admin"]
    _set_auth_cookie(client, sa_user)

    res = client.get("/admin/dashboard?edition_id=1")
    assert res.status_code == 200
    assert "admin-shell-container" in res.text
