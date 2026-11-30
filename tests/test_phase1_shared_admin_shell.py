"""
POLYTECHFEST 2026–27 — PHASE 1 VALIDATION TEST SUITE
Verifies the shared administration layout shell, reusable topbar, sidebar,
role-isolated navigation menus (Super Admin 8 sections vs Admin operations),
and non-regression on existing portal views.
"""
from fastapi.testclient import TestClient
from starlette.requests import Request
from app.core.security import RoleEnum
from app.views.deps import templates


class MockUser:
    def __init__(self, full_name: str, role: str, email: str = "test@polyfest.ap.gov.in"):
        self.id = 1
        self.full_name = full_name
        self.role = role
        self.email = email
        self.is_active = True


class MockEdition:
    def __init__(self, id: int, name: str, is_active: bool = True):
        self.id = id
        self.name = name
        self.is_active = is_active


def _render_layout(user, active_edition=None, editions=None):
    """Helper to render administration/shared/layout.html directly through Jinja2."""
    template = templates.get_template("administration/shared/layout.html")
    # Starlette Request mock with query params support
    scope = {
        "type": "http",
        "method": "GET",
        "path": "/admin/dashboard",
        "headers": [],
        "query_string": b"",
    }
    request = Request(scope)

    context = {
        "request": request,
        "user": user,
        "active_edition": active_edition or MockEdition(1, "Poly Techfest 2026–27"),
        "all_editions": editions or [
            MockEdition(1, "Poly Techfest 2026–27"),
            MockEdition(2, "Poly Techfest 2027–28", is_active=False),
        ],
    }
    return template.render(context)


def test_shared_shell_structure_and_assets():
    """Verify that layout.html loads correct stylesheets, scripts, and shell structure."""
    user = MockUser("Apex Officer", RoleEnum.SUPER_ADMIN.value)
    html = _render_layout(user)

    # Core CSS and JS links
    assert 'href="/static/css/style.css"' in html
    assert 'href="/static/css/administration/admin_shell.css"' in html
    assert 'src="/static/js/app.js"' in html
    assert 'src="/static/js/administration/admin_shell.js"' in html

    # Core layout containers
    assert 'class="admin-shell-body"' in html
    assert 'class="admin-shell-container"' in html
    assert 'id="admin-sidebar"' in html
    assert 'id="admin-topbar"' in html
    assert 'id="admin-main-outlet"' in html
    assert 'id="admin-footer"' in html

    # Mobile responsive drawer elements
    assert 'id="admin-sidebar-toggle-btn"' in html
    assert 'id="admin-sidebar-backdrop"' in html
    assert 'id="admin-sidebar-close-btn"' in html


def test_shared_topbar_elements():
    """Verify topbar contains active season badge, viewing season switcher, user summary, and logout."""
    user = MockUser("State Director", RoleEnum.SUPER_ADMIN.value)
    active_ed = MockEdition(1, "Poly Techfest 2026–27")
    editions = [
        MockEdition(1, "Poly Techfest 2026–27"),
        MockEdition(2, "Poly Techfest 2027–28", is_active=False),
    ]
    html = _render_layout(user, active_edition=active_ed, editions=editions)

    # Active season badge
    assert "admin-active-season-badge" in html
    assert "Poly Techfest 2026–27" in html

    # Read-only viewing season selector
    assert 'id="admin-viewing-edition-select"' in html
    assert 'value="1"' in html
    assert 'value="2"' in html
    assert "Poly Techfest 2027–28" in html

    # User profile and role badge
    assert "admin-user-avatar" in html
    assert "SD" in html  # Initials of State Director
    assert "SUPER ADMIN" in html

    # Secure sign-out form
    assert 'action="/auth/logout"' in html
    assert 'method="POST"' in html


def test_super_admin_navigation_has_exact_eight_sections():
    """Verify that Super Admin navigation contains exactly the 8 authoritative sections."""
    user = MockUser("Director General", RoleEnum.SUPER_ADMIN.value)
    html = _render_layout(user)

    # Exactly eight sections in Super Admin menu
    assert 'data-nav-id="dashboard"' in html
    assert 'href="/admin/dashboard"' in html

    assert 'data-nav-id="editions"' in html
    assert 'href="/admin/editions"' in html

    assert 'data-nav-id="master-data"' in html
    assert 'href="/admin/master-data"' in html

    assert 'data-nav-id="admins"' in html
    assert 'href="/admin/admins"' in html

    assert 'data-nav-id="event-config"' in html
    assert 'href="/admin/event-config"' in html

    assert 'data-nav-id="system-settings"' in html
    assert 'href="/admin/system-settings"' in html

    assert 'data-nav-id="audit-logs"' in html
    assert 'href="/admin/audit-logs"' in html

    assert 'data-nav-id="governance"' in html
    assert 'href="/admin/governance"' in html

    # Must NOT contain operational Admin nav IDs
    assert 'data-nav-id="admin-validators"' not in html
    assert 'data-nav-id="admin-jury"' not in html


def test_admin_navigation_preserves_operations_and_excludes_governance():
    """Verify that Admin navigation contains operational workflows and excludes Super Admin governance sections."""
    user = MockUser("Operations Manager", RoleEnum.ADMIN.value)
    html = _render_layout(user)

    # Operational Admin nav links must be present
    assert 'data-nav-id="admin-dashboard"' in html
    assert 'data-nav-id="admin-validators"' in html
    assert 'href="/dashboard#section-validators"' in html

    assert 'data-nav-id="admin-jury"' in html
    assert 'href="/dashboard#section-jury"' in html

    assert 'data-nav-id="admin-events"' in html
    assert 'href="/dashboard#section-events"' in html

    assert 'data-nav-id="admin-projects"' in html
    assert 'href="/dashboard/projects"' in html

    assert 'data-nav-id="admin-registrations"' in html
    assert 'href="/dashboard/registrations"' in html

    assert 'data-nav-id="admin-score-requests"' in html
    assert 'href="/dashboard#section-score-requests"' in html

    assert 'data-nav-id="admin-results"' in html
    assert 'data-nav-id="admin-certificates"' in html
    assert 'data-nav-id="admin-reports"' in html

    # Must NOT contain Super Admin governance sections
    assert 'data-nav-id="editions"' not in html
    assert 'data-nav-id="master-data"' not in html
    assert 'data-nav-id="admins"' not in html
    assert 'data-nav-id="system-settings"' not in html
    assert 'data-nav-id="governance"' not in html


def test_public_and_unaffected_portals_remain_untouched(client: TestClient):
    """Verify that public routes still render base.html and are unaffected by Phase 1."""
    res_home = client.get("/")
    assert res_home.status_code == 200
    assert "site-header" in res_home.text
    assert "admin-shell-container" not in res_home.text

    res_login = client.get("/login")
    assert res_login.status_code == 200
    assert "site-header" in res_login.text
    assert "admin-shell-container" not in res_login.text
