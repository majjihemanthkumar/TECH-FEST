"""
POLY TECHFEST 2026-27: EVIDENCE-BASED AUDIT OF 7 OPERATIONAL AREAS
"""
import sys
import os
import uuid

# Ensure root dir is in sys.path
sys.path.insert(0, os.path.abspath(os.path.join(os.path.dirname(__file__), "..")))

if hasattr(sys.stdout, "reconfigure"):
    sys.stdout.reconfigure(encoding="utf-8")

import httpx
from app.core.database import SessionLocal
from app.models.edition import Edition
from app.models.user import User

BASE_URL = os.environ.get("POLYFEST_BASE_URL", "http://127.0.0.1:8000")

def main():
    print("=" * 80)
    print("AUDIT: 7 OPERATIONAL AREAS VERIFICATION")
    print("=" * 80)

    client = httpx.Client(base_url=BASE_URL, timeout=10.0)

    # Login as Admin
    res_login = client.post("/api/auth/login", json={"email": "admin@polytechfest.in", "password": "Admin@Dev2026!"})
    assert res_login.status_code == 200, f"Admin login failed: {res_login.text}"
    token = res_login.json()["access_token"]
    client.cookies.set("access_token", token)

    # Discover active edition ID
    db = SessionLocal()
    active_ed = db.query(Edition).filter(Edition.is_active == True).first()
    edition_id = active_ed.id if active_ed else 5
    db.close()
    print(f"  [INFO] Active Edition ID: {edition_id}")

    created_user_ids = []

    try:
        # 1. Validator Workforce & SLA Balancer
        res_dash = client.get("/dashboard")
        assert res_dash.status_code == 200
        html = res_dash.text
        assert 'id="section-validators"' in html, "Missing #section-validators in /dashboard"
        assert 'id="modal-add-validator"' in html, "Missing #modal-add-validator"
        assert "Validator Workforce Management &amp; SLA Queue Balancer" in html
        
        # Test workflow: create a validator exactly as modal submits
        val_email = f"audit_val_{uuid.uuid4().hex[:6]}@polytechfest.in"
        val_payload = {
            "edition_id": edition_id,
            "email": val_email,
            "full_name": "Audit Test Validator",
            "role": "VALIDATOR",
            "password": "SecurePassword123!"
        }
        res_val_create = client.post("/api/admin/users", json=val_payload)
        assert res_val_create.status_code in [200, 201], f"Validator creation failed: {res_val_create.status_code} {res_val_create.text}"
        val_id = res_val_create.json()["id"]
        created_user_ids.append(val_id)
        print(f"  [PASS] Area 1: Validator Workforce & SLA Balancer (#section-validators rendered, created Validator ID {val_id})")

        # 2. Jury Panel Appointments & Zone Association
        assert 'id="section-jury"' in html, "Missing #section-jury in /dashboard"
        assert 'id="modal-add-jury"' in html, "Missing #modal-add-jury"
        assert "Jury Member Management &amp; Zone Associations" in html
        
        # Test workflow: create a jury member with zone and toggle status
        jury_email = f"audit_jury_{uuid.uuid4().hex[:6]}@polytechfest.in"
        jury_payload = {
            "edition_id": edition_id,
            "email": jury_email,
            "full_name": "Audit Test Jury",
            "role": "JURY",
            "assigned_zone_id": 1,
            "password": "SecurePassword123!"
        }
        res_jury_create = client.post("/api/admin/users", json=jury_payload)
        assert res_jury_create.status_code in [200, 201], f"Jury creation failed: {res_jury_create.status_code} {res_jury_create.text}"
        jury_id = res_jury_create.json()["id"]
        created_user_ids.append(jury_id)
        
        # Test status toggle
        res_status = client.patch(f"/api/admin/users/{jury_id}/status", json={"is_active": False})
        assert res_status.status_code == 200, f"Jury status toggle failed: {res_status.text}"
        assert res_status.json()["is_active"] is False
        print(f"  [PASS] Area 2: Jury Panels & Zones (#section-jury rendered, created Jury ID {jury_id}, toggled status to inactive)")

        # 3. Event Scheduling & Venues
        assert 'id="section-events"' in html, "Missing #section-events in /dashboard"
        assert 'id="modal-add-event"' in html, "Missing #modal-add-event"
        assert "Competition Events, Venues &amp; Results Publication" in html
        
        # Test workflow: fetch events
        res_events = client.get("/api/admin/events")
        assert res_events.status_code == 200, f"Events fetch failed: {res_events.status_code}"
        events_count = len(res_events.json())
        print(f"  [PASS] Area 3: Event Scheduling & Venues (#section-events rendered, fetched {events_count} events)")

        # 4. DEC-017 Score Correction Request Submission
        assert 'id="section-score-requests"' in html, "Missing #section-score-requests"
        assert "Submit Formal Score Correction Request" in html
        assert "corrections/requests" in html or "submitScoreCorrection" in html
        print("  [PASS] Area 4: DEC-017 Score Correction Submission Desk (#section-score-requests rendered with submission form)")

        # 5. Projects Operational Roster & Milestone Tracking
        assert 'id="projects"' in html, "Missing #projects in /dashboard"
        assert "Projects Operational Roster" in html
        res_proj_page = client.get("/dashboard/projects")
        assert res_proj_page.status_code == 200, f"Dedicated projects page returned {res_proj_page.status_code}"
        res_reg_page = client.get("/dashboard/registrations")
        assert res_reg_page.status_code == 200, f"Dedicated registrations page returned {res_reg_page.status_code}"
        print("  [PASS] Area 5: Projects Operational Roster (#section-projects rendered, /dashboard/projects and /dashboard/registrations return 200)")

        # 6. Certificates Hub
        res_cert = client.get("/dashboard/certificates")
        assert res_cert.status_code == 200, f"Certificates hub returned {res_cert.status_code}"
        assert "Certificate" in res_cert.text, "Certificates Hub missing expected content"
        print(f"  [PASS] Area 6: Certificates Hub (/dashboard/certificates returns 200, length {len(res_cert.text)})")

        # 7. Operational Reports Hub
        res_rep = client.get("/dashboard/reports")
        assert res_rep.status_code == 200, f"Reports hub returned {res_rep.status_code}"
        assert "Report" in res_rep.text, "Reports Hub missing expected content"
        print(f"  [PASS] Area 7: Operational Reports Hub (/dashboard/reports returns 200, length {len(res_rep.text)})")

        print("\n" + "=" * 80)
        print("ALL 7 OPERATIONAL AREAS SUCCESSFULLY VERIFIED!")
        print("=" * 80)

    finally:
        # Cleanup created test users
        db = SessionLocal()
        for uid in created_user_ids:
            u = db.query(User).filter(User.id == uid).first()
            if u:
                db.delete(u)
        # Also clean up test_val_audit if present
        u_audit = db.query(User).filter(User.email == 'test_val_audit@polytechfest.in').first()
        if u_audit:
            db.delete(u_audit)
        db.commit()
        db.close()
        print(f"  [CLEANUP] Deleted temporary test users {created_user_ids}.")

if __name__ == "__main__":
    main()
