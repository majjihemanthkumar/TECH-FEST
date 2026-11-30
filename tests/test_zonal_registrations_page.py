"""
Tests for dedicated 'Zonal Techfest Event Registrations & Rosters' page (/dashboard/registrations)
and sidebar navigation integration.
"""
from fastapi.testclient import TestClient
from app.core.config import settings
from app.core.security import create_access_token


def test_registrations_page_unauthenticated(client: TestClient):
    client.cookies.clear()
    res = client.get("/dashboard/registrations", follow_redirects=False)
    assert res.status_code == 302
    assert res.headers["location"] == "/login"


def test_registrations_page_super_admin(client: TestClient, seeded_data: dict):
    user = seeded_data["super_admin"]
    token = create_access_token({"sub": str(user.id), "role": user.role})
    client.cookies.set(settings.COOKIE_NAME, token)

    res = client.get("/dashboard/registrations")
    assert res.status_code == 200
    assert "Zonal Techfest Event Registrations &amp; Rosters" in res.text or "Zonal Techfest Event Registrations" in res.text
    assert "Official Project Roster" in res.text
    assert "dashboard-sidebar" in res.text
    assert 'href="/dashboard/registrations"' in res.text
    assert "registrations-table" in res.text
    assert "Total Registered Projects" in res.text


def test_registrations_page_admin(client: TestClient, seeded_data: dict):
    user = seeded_data["admin"]
    token = create_access_token({"sub": str(user.id), "role": user.role})
    client.cookies.set(settings.COOKIE_NAME, token)

    res = client.get("/dashboard/registrations")
    assert res.status_code == 200
    assert "Zonal Techfest Event Registrations" in res.text
    assert 'href="/dashboard/registrations"' in res.text


def test_registrations_page_zonal_principal(client: TestClient, seeded_data: dict):
    user = seeded_data["zonal_principal_bc"]
    token = create_access_token({"sub": str(user.id), "role": user.role})
    client.cookies.set(settings.COOKIE_NAME, token)

    res = client.get("/dashboard/registrations")
    assert res.status_code == 200
    assert "Zonal Event Operations &amp; Participant Check-In" in res.text
    assert 'href="/dashboard/registrations"' in res.text
    assert "checkin-modal" in res.text


def test_registrations_page_principal(client: TestClient, seeded_data: dict):
    user = seeded_data["principal_1"]
    token = create_access_token({"sub": str(user.id), "role": user.role})
    client.cookies.set(settings.COOKIE_NAME, token)

    res = client.get("/dashboard/registrations")
    assert res.status_code == 200
    assert "Institutional Zonal Event Registrations &amp; Rosters" in res.text
    assert 'href="/dashboard/registrations"' in res.text


def test_registrations_page_hos(client: TestClient, seeded_data: dict):
    user = seeded_data["hos_cs_1"]
    token = create_access_token({"sub": str(user.id), "role": user.role})
    client.cookies.set(settings.COOKIE_NAME, token)

    res = client.get("/dashboard/registrations")
    assert res.status_code == 200
    assert "Departmental Zonal Event Registrations" in res.text
    assert 'href="/dashboard/registrations"' in res.text


def test_registrations_page_filters_and_queries(client: TestClient, seeded_data: dict):
    user = seeded_data["super_admin"]
    token = create_access_token({"sub": str(user.id), "role": user.role})
    client.cookies.set(settings.COOKIE_NAME, token)

    # 1. Query with search param
    res_search = client.get("/dashboard/registrations?search=AI")
    assert res_search.status_code == 200

    # 2. Query with checkin_filter
    res_checked_in = client.get("/dashboard/registrations?checkin_filter=checked_in")
    assert res_checked_in.status_code == 200

    res_pending = client.get("/dashboard/registrations?checkin_filter=pending")
    assert res_pending.status_code == 200


def test_dashboard_links_to_registrations_page(client: TestClient, seeded_data: dict):
    user = seeded_data["super_admin"]
    token = create_access_token({"sub": str(user.id), "role": user.role})
    client.cookies.set(settings.COOKIE_NAME, token)

    res_dash = client.get("/dashboard")
    assert res_dash.status_code == 200
    assert 'href="/dashboard/registrations"' in res_dash.text
