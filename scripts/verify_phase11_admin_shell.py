"""
POLY TECHFEST 2026–27: PHASE 11 LIVE VERIFICATION SCRIPT
Admin Portal Shell Integration & Operational Preservation
"""
import sys
import os

if hasattr(sys.stdout, "reconfigure"):
    sys.stdout.reconfigure(encoding="utf-8")

import httpx

BASE_URL = os.environ.get("POLYFEST_BASE_URL", "http://127.0.0.1:8000")

def main():
    print("=" * 80)
    print("PHASE 11: ADMIN PORTAL SHELL INTEGRATION VERIFICATION")
    print("=" * 80)

    client = httpx.Client(base_url=BASE_URL, timeout=10.0)

    # 1. Health check
    res_health = client.get("/health")
    assert res_health.status_code == 200, f"Health check failed: {res_health.status_code}"
    print("  [PASS] 1. Live server is running and healthy.")

    # 2. Login as Admin
    res_adm_login = client.post("/api/auth/login", json={
        "email": "admin@polytechfest.in",
        "password": "Admin@Dev2026!"
    })
    assert res_adm_login.status_code == 200, f"Admin login failed: {res_adm_login.text}"
    adm_token = res_adm_login.json()["access_token"]
    print("  [PASS] 2. Successfully authenticated as ADMIN (admin@polytechfest.in).")

    # 3. GET /dashboard as Admin
    client.cookies.set("access_token", adm_token)
    res_adm_dash = client.get("/dashboard")
    assert res_adm_dash.status_code == 200, f"Admin dashboard returned {res_adm_dash.status_code}"
    html_adm = res_adm_dash.text

    # Verify Shell Integration
    assert "admin-shell-container" in html_adm, "Missing admin-shell-container"
    assert "admin-main-wrapper" in html_adm, "Missing admin-main-wrapper"
    assert "admin-topbar" in html_adm, "Missing admin-topbar"
    print("  [PASS] 3. Operational Admin dashboard seamlessly loaded in Shared Administration Shell.")

    # Verify Admin Navigation (nav_admin.html)
    assert "Competition Operations" in html_adm, "Missing Competition Operations section header"
    assert "Operations Dashboard" in html_adm, "Missing Operations Dashboard nav link"
    assert "Validator Workforce &amp; SLA" in html_adm or "Validator Workforce & SLA" in html_adm, "Missing Validator Workforce nav link"
    assert "Jury Panels &amp; Zones" in html_adm or "Jury Panels & Zones" in html_adm, "Missing Jury Panels nav link"
    assert "Event Scheduling &amp; Venues" in html_adm or "Event Scheduling & Venues" in html_adm, "Missing Event Scheduling nav link"
    assert "Results Publication Desk" in html_adm, "Missing Results Publication Desk nav link"
    assert "Score Correction Requests" in html_adm, "Missing Score Correction Requests nav link"
    print("  [PASS] 4. Admin navigation (nav_admin.html) properly rendered with all 5 operational sections.")

    # Verify Strict Isolation from Super Admin Navigation
    assert "Emergency Interventions" not in html_adm, "Admin navigation leaked Emergency Interventions!"
    assert "ADMIN Accounts Mgmt" not in html_adm, "Admin navigation leaked ADMIN Accounts Mgmt!"
    assert "Global Master Data" not in html_adm, "Admin navigation leaked Global Master Data!"
    assert "Editions Management" not in html_adm, "Admin navigation leaked Editions Management!"
    print("  [PASS] 5. Admin navigation strictly isolated from Super Admin governance links.")

    # Verify Season Selector Context
    assert "viewing_season" in html_adm or "Viewing Season" in html_adm, "Missing Viewing Season in topbar"
    print("  [PASS] 6. Topbar viewing season selector correctly rendered with active/viewing edition.")

    # Verify Preserved Operational Sections
    assert "Validator Workforce Management &amp; SLA Queue Balancer" in html_adm, "Missing Validator Workforce card"
    assert "Jury Member Management &amp; Zone Associations" in html_adm, "Missing Jury card"
    assert "Competition Events, Venues &amp; Results Publication" in html_adm, "Missing Events card"
    assert "Submit Formal Score Correction Request" in html_adm, "Missing Score Correction form"
    assert "Projects Operational Roster" in html_adm, "Missing Projects Operational Roster"
    assert "modal-add-validator" in html_adm, "Missing Add Validator modal"
    assert "modal-add-jury" in html_adm, "Missing Add Jury modal"
    assert "modal-add-event" in html_adm, "Missing Add Event modal"
    print("  [PASS] 7. All 5 operational sections and 3 management modals preserved intact.")

    # 4. Strict RBAC: Admin accessing Super Admin governance
    res_adm_gov = client.get("/admin/governance")
    assert res_adm_gov.status_code == 403, f"Admin was not forbidden from /admin/governance: {res_adm_gov.status_code}"
    print("  [PASS] 8. Admin access to Super Admin governance endpoints returns 403 Forbidden.")

    # 5. Super Admin /dashboard untouched
    res_sa_login = client.post("/api/auth/login", json={
        "email": "superadmin@polytechfest.in",
        "password": "SuperAdmin@Dev2026!"
    })
    assert res_sa_login.status_code == 200, f"Super Admin login failed: {res_sa_login.text}"
    sa_token = res_sa_login.json()["access_token"]
    client.cookies.set("access_token", sa_token)
    res_sa_dash = client.get("/dashboard")
    assert res_sa_dash.status_code == 200
    html_sa = res_sa_dash.text
    assert "Apex System Governance" in html_sa
    assert "TIER 1 APEX AUTHORITY" in html_sa
    print("  [PASS] 9. Super Admin dashboard preserves Apex System Governance presentation.")

    print("\n" + "=" * 80)
    print("ALL PHASE 11 INTEGRATION VERIFICATIONS PASSED SUCCESSFULLY!")
    print("=" * 80)

if __name__ == "__main__":
    main()

