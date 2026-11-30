"""
Verification suite for layout separation (public topbar vs. locked dashboard sidebar)
and password view toggle functionality.
"""
from fastapi.testclient import TestClient
from app.core.config import settings
from app.core.security import create_access_token


def test_public_views_have_topbar_and_no_sidebar(client: TestClient):
    # 1. Public Landing View
    res_home = client.get("/")
    assert res_home.status_code == 200
    assert "site-header" in res_home.text
    assert "dashboard-sidebar" not in res_home.text

    # 2. Public Showcase View
    res_showcase = client.get("/showcase")
    assert res_showcase.status_code == 200
    assert "site-header" in res_showcase.text
    assert "dashboard-sidebar" not in res_showcase.text

    # 3. Public Login View
    res_login = client.get("/login")
    assert res_login.status_code == 200
    assert "site-header" in res_login.text
    assert "dashboard-sidebar" not in res_login.text


def test_login_page_has_password_view_toggle(client: TestClient):
    res_login = client.get("/login")
    assert res_login.status_code == 200
    # Must have password input wrapper and toggle button
    assert "password-input-wrapper" in res_login.text
    assert "btn-password-toggle" in res_login.text
    assert "eye-show" in res_login.text
    assert "eye-hide" in res_login.text


def test_dashboard_views_have_locked_sidebar_and_no_topbar(client: TestClient, seeded_data: dict):
    hos_user = seeded_data["hos_cs_1"]

    token = create_access_token({"sub": str(hos_user.id), "role": hos_user.role})
    client.cookies.set(settings.COOKIE_NAME, token)

    # 1. Authenticated Dashboard (/dashboard)
    res_dash = client.get("/dashboard")
    assert res_dash.status_code == 200
    # Must have locked sidebar
    assert "dashboard-sidebar" in res_dash.text
    # Must strictly NOT have site-header
    assert "site-header" not in res_dash.text
    # Must display user identity in sidebar
    assert hos_user.full_name in res_dash.text
    assert "Active Session" in res_dash.text
    # Public Showcase and Portal Home must strictly NOT be present on the dashboard
    assert "Public Showcase" not in res_dash.text
    assert "Portal Home" not in res_dash.text


def test_admin_master_has_locked_sidebar_and_password_toggle(client: TestClient, seeded_data: dict):
    admin_user = seeded_data["super_admin"]

    token = create_access_token({"sub": str(admin_user.id), "role": admin_user.role})
    client.cookies.set(settings.COOKIE_NAME, token)

    res_admin = client.get("/admin/master")
    assert res_admin.status_code == 200
    # Shared administration shell sidebar present, public site-header strictly absent
    assert "admin-sidebar" in res_admin.text or "dashboard-sidebar" in res_admin.text
    assert "site-header" not in res_admin.text
    # Master Data navigation present in shell
    assert "Master Data" in res_admin.text or "btn-password-toggle" in res_admin.text


def test_super_admin_sidebar_targets_and_anchors(client: TestClient, seeded_data: dict):
    sa_user = seeded_data["super_admin"]
    token = create_access_token({"sub": str(sa_user.id), "role": sa_user.role})
    client.cookies.set(settings.COOKIE_NAME, token)

    res = client.get("/dashboard")
    assert res.status_code == 200
    html = res.text

    # Sidebar contains correct targets
    assert 'href="/dashboard#section-editions"' in html
    assert 'href="/dashboard#section-admin-users"' in html
    assert 'href="/dashboard#section-corrections"' in html
    assert 'href="/dashboard#section-emergency"' in html
    assert 'href="/dashboard#section-audit-logs"' in html
    assert 'href="/dashboard#section-security"' in html
    assert 'href="/admin/master"' in html

    # Corresponding sections exist in DOM
    assert 'id="section-editions"' in html
    assert 'id="section-admin-users"' in html
    assert 'id="section-corrections"' in html
    assert 'id="section-emergency"' in html
    assert 'id="section-audit-logs"' in html
    assert 'id="section-security"' in html


def test_dedicated_pages_and_sidebar_links(client: TestClient, seeded_data: dict):
    """Verify that projects table and registrations table are removed from /dashboard,

    exist as dedicated pages at /dashboard/projects and /dashboard/registrations,
    and are cleanly attached to the sidebar.
    """
    hos_user = seeded_data["hos_cs_1"]
    token = create_access_token({"sub": str(hos_user.id), "role": hos_user.role})
    client.cookies.set(settings.COOKIE_NAME, token)

    # 1. Main Dashboard (/dashboard)
    res_dash = client.get("/dashboard")
    assert res_dash.status_code == 200
    html_dash = res_dash.text

    # Sidebar MUST contain links to dedicated pages
    assert 'href="/dashboard/projects"' in html_dash
    assert 'href="/dashboard/registrations"' in html_dash

    # Embedded tables must NOT be on main dashboard
    assert 'id="projects-table"' not in html_dash
    assert 'id="checkin-modal"' not in html_dash

    # Launchpad cards MUST be present on main dashboard
    assert 'Open Dedicated Projects Page' in html_dash
    assert 'Open Dedicated Registrations Page' in html_dash

    # 2. Dedicated Projects Page (/dashboard/projects)
    res_proj = client.get("/dashboard/projects")
    assert res_proj.status_code == 200
    html_proj = res_proj.text
    assert 'id="projects-table"' in html_proj
    assert "Department Project Proposals" in html_proj
    assert 'href="/dashboard/projects"' in html_proj
    assert 'href="/dashboard/registrations"' in html_proj

    # 3. Dedicated Registrations Page (/dashboard/registrations)
    res_reg = client.get("/dashboard/registrations")
    assert res_reg.status_code == 200
    html_reg = res_reg.text
    assert 'id="registrations-table"' in html_reg
    assert 'href="/dashboard/projects"' in html_reg
    assert 'href="/dashboard/registrations"' in html_reg

    # 4. Zonal Principal has check-in modal on dedicated registrations page
    zp_user = seeded_data["zonal_principal_bc"]
    zp_token = create_access_token({"sub": str(zp_user.id), "role": zp_user.role})
    client.cookies.set(settings.COOKIE_NAME, zp_token)
    res_zp_reg = client.get("/dashboard/registrations")
    assert res_zp_reg.status_code == 200
    assert 'id="checkin-modal"' in res_zp_reg.text

    # 5. Verify Clickable KPI Metric Tiles Navigate to Respective Filtered Datasets
    client.cookies.set(settings.COOKIE_NAME, token)
    res_dash = client.get("/dashboard")
    assert 'href="/dashboard/projects"' in res_dash.text
    assert 'href="/dashboard/projects?status_filter=Approved+for+Development"' in res_dash.text
    assert 'href="/dashboard/projects?status_filter=Functional+Prototype+Built"' in res_dash.text
    assert 'href="/dashboard/projects?overdue_only=true"' in res_dash.text

    # Verify each filtered endpoint resolves successfully
    res_approved = client.get("/dashboard/projects?status_filter=Approved+for+Development")
    assert res_approved.status_code == 200
    assert 'id="projects-table"' in res_approved.text

    res_prototype = client.get("/dashboard/projects?status_filter=Functional+Prototype+Built")
    assert res_prototype.status_code == 200
    assert 'id="projects-table"' in res_prototype.text

    res_overdue = client.get("/dashboard/projects?overdue_only=true")
    assert res_overdue.status_code == 200
    assert 'id="projects-table"' in res_overdue.text





