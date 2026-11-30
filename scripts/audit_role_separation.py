"""
POLY TECHFEST 2026-27: EVIDENCE-BASED AUDIT OF ROLE SEPARATION
"""
import sys
import os

# Ensure root dir is in sys.path
sys.path.insert(0, os.path.abspath(os.path.join(os.path.dirname(__file__), "..")))

if hasattr(sys.stdout, "reconfigure"):
    sys.stdout.reconfigure(encoding="utf-8")

import httpx

BASE_URL = os.environ.get("POLYFEST_BASE_URL", "http://127.0.0.1:8000")

def main():
    print("=" * 80)
    print("AUDIT: ROLE SEPARATION & PERMISSION BOUNDARIES")
    print("=" * 80)

    client = httpx.Client(base_url=BASE_URL, timeout=10.0)

    # =========================================================================
    # PART 1: ADMIN ROLE VERIFICATION
    # =========================================================================
    res_adm_login = client.post("/api/auth/login", json={"email": "admin@polytechfest.in", "password": "Admin@Dev2026!"})
    assert res_adm_login.status_code == 200
    adm_token = res_adm_login.json()["access_token"]
    client.cookies.set("access_token", adm_token)

    # 1. /dashboard renders shared Admin shell
    res_adm_dash = client.get("/dashboard")
    assert res_adm_dash.status_code == 200
    assert "admin-shell-container" in res_adm_dash.text
    assert "Competition Operations" in res_adm_dash.text
    assert "Validator Workforce &amp; SLA" in res_adm_dash.text or "Validator Workforce & SLA" in res_adm_dash.text
    print("  [PASS] Admin /dashboard renders shared administration shell.")

    # 2. Permitted operational routes
    for route in ["/dashboard", "/dashboard/projects", "/dashboard/registrations", "/dashboard/certificates", "/dashboard/reports"]:
        res_op = client.get(route)
        assert res_op.status_code == 200, f"Admin could not access permitted route {route}: {res_op.status_code}"
    print("  [PASS] Admin can access all permitted operational routes (5/5).")

    # 3. 403 on Super Admin UI routes
    super_admin_ui_routes = [
        "/admin/governance",
        "/admin/system-settings",
        "/admin/audit-logs",
        "/admin/master-data",
        "/admin/admins",
        "/admin/editions"
    ]
    for sa_route in super_admin_ui_routes:
        res_sa = client.get(sa_route)
        assert res_sa.status_code == 403, f"Admin was not denied (expected 403, got {res_sa.status_code}) on {sa_route}"
    print(f"  [PASS] Admin strictly denied (403 Forbidden) on all {len(super_admin_ui_routes)} Super Admin UI routes.")

    # 4. Admin cannot approve or reject score corrections
    res_approve = client.post("/api/evaluations/corrections/requests/1/approve", json={"notes": "Illegal attempt"})
    assert res_approve.status_code in [401, 403], f"Admin approval not rejected: {res_approve.status_code}"
    res_reject = client.post("/api/evaluations/corrections/requests/1/reject", json={"reason": "Illegal attempt"})
    assert res_reject.status_code in [401, 403], f"Admin rejection not rejected: {res_reject.status_code}"
    print("  [PASS] Admin cannot approve or reject DEC-017 score correction requests (403 Forbidden).")

    # 5. Admin cannot access emergency system override
    res_override = client.post("/api/admin/emergency/project-state-override", json={"project_id": 1, "target_status": "APPROVED", "reason": "Illegal admin attempt"})
    assert res_override.status_code in [401, 403], f"Admin override not blocked: {res_override.status_code}"
    print("  [PASS] Admin cannot access emergency system override (403 Forbidden).")

    # =========================================================================
    # PART 2: SUPER ADMIN ROLE VERIFICATION
    # =========================================================================
    res_sa_login = client.post("/api/auth/login", json={"email": "superadmin@polytechfest.in", "password": "SuperAdmin@Dev2026!"})
    assert res_sa_login.status_code == 200
    sa_token = res_sa_login.json()["access_token"]
    client.cookies.set("access_token", sa_token)

    # 1. /dashboard renders Super Admin Apex dashboard
    res_sa_dash = client.get("/dashboard")
    assert res_sa_dash.status_code == 200
    assert "Apex System Governance" in res_sa_dash.text
    assert "TIER 1 APEX AUTHORITY" in res_sa_dash.text
    print("  [PASS] Super Admin /dashboard renders Apex System Governance dashboard.")

    # 2. All 8 Super Admin navigation sections accessible
    sa_sections = [
        ("/dashboard", "Dashboard / Apex Governance"),
        ("/admin/editions", "Section 2: Editions Management"),
        ("/admin/master-data", "Section 3: Global Master Data"),
        ("/admin/admins", "Section 4: Admin Accounts Management"),
        ("/admin/event-config", "Section 5: Event & Evaluation Config"),
        ("/admin/system-settings", "Section 6: System & Security Settings"),
        ("/admin/audit-logs", "Section 7: Audit Logs Inspector"),
        ("/admin/governance", "Section 8: Governance & Approvals Console")
    ]
    for sa_url, label in sa_sections:
        res = client.get(sa_url)
        assert res.status_code == 200, f"Super Admin could not access {label} at {sa_url}: {res.status_code}"
    print(f"  [PASS] Super Admin can access all 8 governance sections (8/8).")

    # =========================================================================
    # PART 3: NON-ADMIN PORTALS UNCHANGED
    # =========================================================================
    # Confirm base.html usage on non-admin templates
    non_admin_templates = [
        "app/templates/dashboard.html",
        "app/templates/validators/dashboard.html",
        "app/templates/evaluations/scoring_pad.html",
        "app/templates/projects/roster.html",
        "app/templates/events/registrations.html"
    ]
    for tmpl_path in non_admin_templates:
        with open(tmpl_path, "r", encoding="utf-8") as f:
            content = f.read()
        assert '{% extends "base.html" %}' in content, f"{tmpl_path} does not extend base.html"
        assert 'administration/shared/layout.html' not in content, f"{tmpl_path} wrongly extends administration shell"
    print(f"  [PASS] Non-admin templates ({len(non_admin_templates)}) remain on base.html without shell leakage.")

    print("\n" + "=" * 80)
    print("ROLE SEPARATION & BOUNDARY AUDIT FULLY VERIFIED!")
    print("=" * 80)

if __name__ == "__main__":
    main()
