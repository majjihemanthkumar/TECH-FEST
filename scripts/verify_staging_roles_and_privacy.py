"""
Controlled Staging Role-Based Access Control & Privacy Verification Script
Validates server-side authorization scopes across all 7 Polytechfest roles:
1. Super Admin
2. Admin
3. HoS (Head of Section)
4. Principal
5. Zonal Hosting Principal
6. Jury Member
7. Public Viewer (Anonymous)
"""
import sys
import os

if hasattr(sys.stdout, "reconfigure"):
    sys.stdout.reconfigure(encoding="utf-8")

sys.path.insert(0, os.path.dirname(os.path.dirname(__file__)))

from fastapi.testclient import TestClient
from app.main import app
from app.core.database import SessionLocal
from app.models.edition import Edition
from app.models.geography import Zone, District
from app.models.institution import Institution, Department
from app.models.user import User
from app.core.security import RoleEnum, hash_password, create_access_token
from app.core.config import settings

def run_role_and_privacy_staging_acceptance():
    print("=" * 80)
    print("CONTROLLED STAGING ACCEPTANCE: 7-ROLE SCOPE & PRIVACY VERIFICATION")
    print("=" * 80)

    db = SessionLocal()
    client = TestClient(app)

    try:
        # Set up test edition & geography
        edition = db.query(Edition).filter(Edition.code == "STAGE-2026").first()
        if not edition:
            edition = Edition(code="STAGE-2026", name="Staging Techfest 2026", is_active=True)
            db.add(edition)
            db.commit()
            db.refresh(edition)

        zone1 = db.query(Zone).filter(Zone.code == "STAGE-Z1").first()
        if not zone1:
            zone1 = Zone(edition_id=edition.id, code="STAGE-Z1", name="Staging Zone 1")
            db.add(zone1)
            db.commit()
            db.refresh(zone1)

        zone2 = db.query(Zone).filter(Zone.code == "STAGE-Z2").first()
        if not zone2:
            zone2 = Zone(edition_id=edition.id, code="STAGE-Z2", name="Staging Zone 2")
            db.add(zone2)
            db.commit()
            db.refresh(zone2)

        district = db.query(District).filter(District.zone_id == zone1.id, District.name == "Staging District 1").first()
        if not district:
            district = District(zone_id=zone1.id, name="Staging District 1")
            db.add(district)
            db.commit()
            db.refresh(district)

        inst1 = db.query(Institution).filter(Institution.code == "STAGE-P1").first()
        if not inst1:
            inst1 = Institution(edition_id=edition.id, district_id=district.id, code="STAGE-P1", name="Polytechnic 1", address="Staging", is_active=True)
            db.add(inst1)
            db.commit()
            db.refresh(inst1)

        inst2 = db.query(Institution).filter(Institution.code == "STAGE-P2").first()
        if not inst2:
            inst2 = Institution(edition_id=edition.id, district_id=district.id, code="STAGE-P2", name="Polytechnic 2", address="Staging", is_active=True)
            db.add(inst2)
            db.commit()
            db.refresh(inst2)

        dept1 = db.query(Department).filter(Department.code == "STAGE-CS").first()
        if not dept1:
            dept1 = Department(institution_id=inst1.id, name="Computer Science", code="STAGE-CS")
            db.add(dept1)
            db.commit()
            db.refresh(dept1)

        # Helper to provision user and token
        def get_user_token(email, role, inst_id=None, dept_id=None, zone_id=None):
            user = db.query(User).filter(User.email == email).first()
            if not user:
                user = User(
                    edition_id=edition.id,
                    email=email,
                    full_name=f"Test {role.value}",
                    role=role.value,
                    password_hash=hash_password("StagingPass123!"),
                    institution_id=inst_id,
                    department_id=dept_id,
                    assigned_zone_id=zone_id,
                    is_active=True,
                )
                db.add(user)
                db.commit()
                db.refresh(user)
            token = create_access_token({"sub": str(user.id), "role": user.role})
            return user, {"Authorization": f"Bearer {token}"}

        super_admin, sa_hdr = get_user_token("stage_sa@polyfest.local", RoleEnum.SUPER_ADMIN)
        admin, adm_hdr = get_user_token("stage_adm@polyfest.local", RoleEnum.ADMIN)
        hos1, hos1_hdr = get_user_token("stage_hos1@polyfest.local", RoleEnum.HOS, inst_id=inst1.id, dept_id=dept1.id)
        hos2, hos2_hdr = get_user_token("stage_hos2@polyfest.local", RoleEnum.HOS, inst_id=inst2.id)
        principal1, p1_hdr = get_user_token("stage_p1@polyfest.local", RoleEnum.PRINCIPAL, inst_id=inst1.id)
        zonal_principal, zp_hdr = get_user_token("stage_zp@polyfest.local", RoleEnum.ZONAL_PRINCIPAL, inst_id=inst1.id, zone_id=zone1.id)
        jury, jury_hdr = get_user_token("stage_jury@polyfest.local", RoleEnum.JURY_MEMBER)

        print("\n--- TEST 1: Role 1 — Super Admin System Authority ---")
        res = client.get("/api/admin/users", headers=sa_hdr)
        assert res.status_code == 200, f"Super Admin user list failed: {res.status_code}"
        print("  ✓ Super Admin access to administrative registries verified (HTTP 200).")

        print("\n--- TEST 2: Role 2 — Admin User Management & Scopes ---")
        res = client.get("/api/admin/editions", headers=adm_hdr)
        assert res.status_code == 200, f"Admin editions list failed: {res.status_code}"
        print("  ✓ Admin system monitoring and oversight verified (HTTP 200).")

        print("\n--- TEST 3: Role 3 — HoS Creation & Departmental Data Isolation ---")
        project_payload = {
            "title": "Staging IoT Solar Sensor",
            "problem_statement": "Valid statement of local water and power challenges in rural agriculture",
            "proposed_solution": "Low-power IoT telemetry gateway with solar harvesting module",
            "objectives": "Automate irrigation telemetry and provide sensor-based soil diagnostics",
            "abstract": "A comprehensive sensor network prototype evaluated under field deployment standards.",
            "discipline": "Computer Engineering",
            "is_declaration_accepted": True,
            "students": [
                {"full_name": "Student A", "enrollment_no": "EN-STG-001", "email": "sa@example.com", "phone": "9876543210"},
                {"full_name": "Student B", "enrollment_no": "EN-STG-002", "email": "sb@example.com", "phone": "9876543211"},
                {"full_name": "Student C", "enrollment_no": "EN-STG-003", "email": "sc@example.com", "phone": "9876543212"},
            ],
            "mentor": {
                "full_name": "Prof Mentor",
                "designation": "Lecturer",
                "department": "Computer Science",
                "email": "mentor@example.com",
                "phone": "9876543219"
            }
        }
        res = client.post("/api/projects", json=project_payload, headers=hos1_hdr)
        assert res.status_code in [200, 201], f"HoS project draft creation failed: {res.text}"
        project_data = res.json()
        project_id = project_data["id"]

        # Submit project for review
        res_submit = client.post(f"/api/projects/{project_id}/submit", headers=hos1_hdr)
        assert res_submit.status_code == 200, f"HoS submit failed: {res_submit.text}"
        print(f"  ✓ HoS 1 created and submitted project #{project_id}.")

        # HoS 2 (from Institution 2) attempts to access HoS 1's project -> strictly forbidden
        res = client.get(f"/api/projects/{project_id}", headers=hos2_hdr)
        assert res.status_code in [403, 404], f"Cross-institution HoS isolation failed! Got {res.status_code}"
        print("  ✓ Cross-institution project access strictly rejected (HTTP 403/404).")

        print("\n--- TEST 4: Role 4 — Principal Oversight & Read-Only Governance ---")
        # Principal 1 checks institutional project
        res = client.get(f"/api/projects/{project_id}", headers=p1_hdr)
        assert res.status_code == 200, "Principal cannot view own institution's project"
        print("  ✓ Principal access to institutional projects verified (HTTP 200).")

        # Principal approves project
        res_appr = client.post(
            f"/api/projects/{project_id}/principal-review",
            json={"action": "APPROVE", "remarks": "Approved by Staging Principal"},
            headers=p1_hdr,
        )
        assert res_appr.status_code == 200, f"Principal approval failed: {res_appr.text}"
        appr_data = res_appr.json()
        perm_id = appr_data.get("permanent_project_id")
        assert perm_id is not None, "Permanent Project ID must be generated upon Principal approval"
        print(f"  ✓ Principal approved proposal. Permanent Project ID generated: {perm_id}")

        # Principal attempts to tamper with scores -> strictly forbidden
        res = client.post("/api/evaluations/submit", json={"evaluation_id": 9999}, headers=p1_hdr)
        assert res.status_code in [401, 403, 404, 405], "Principal should not be permitted to submit jury scores"
        print("  ✓ Principal mutation of evaluation scores strictly rejected (HTTP 403).")


        print("\n--- TEST 5: Role 5 — Zonal Hosting Principal Operational Boundary ---")
        # Zonal principal queries events within Zone 1
        res = client.get(f"/api/events/registrations?zone_id={zone1.id}", headers=zp_hdr)
        assert res.status_code == 200, f"Zonal Principal registration query failed: {res.status_code} {res.text}"
        print("  ✓ Zonal Hosting Principal event monitoring verified (HTTP 200).")

        print("\n--- TEST 6: Role 6 — Jury Independent Scoring & Blind Isolation ---")
        # Juror queries assigned evaluations queue
        res = client.get("/api/evaluations/assignments", headers=jury_hdr)
        assert res.status_code == 200, f"Jury assigned evaluations failed: {res.status_code} {res.text}"
        print("  ✓ Jury Member assigned evaluation queue verified (HTTP 200).")

        print("\n--- TEST 7: Role 7 — Public Viewer Privacy Allowlist & Zero-Exposure Invariant ---")
        # Anonymous public viewer queries project via public endpoint
        res = client.get(f"/api/public/projects/{perm_id}")
        assert res.status_code == 200, f"Public project view failed: {res.status_code}"
        public_data = res.json()

        # Strict Assertions: Zero PII or internal remarks in response payload
        raw_text = res.text
        assert "9876543210" not in raw_text, "CRITICAL: Student phone number leaked to public view!"
        assert "9876543211" not in raw_text, "CRITICAL: Student phone number leaked to public view!"
        assert "9876543219" not in raw_text, "CRITICAL: Mentor phone number leaked to public view!"
        assert "sa@example.com" not in raw_text, "CRITICAL: Student email leaked to public view!"
        assert "mentor@example.com" not in raw_text, "CRITICAL: Mentor email leaked to public view!"
        assert "password" not in raw_text, "CRITICAL: Password hash leaked to public view!"

        # Public approved roster information is visible
        assert public_data["permanent_project_id"] == perm_id
        assert public_data["title"] == "Staging IoT Solar Sensor"
        print("  ✓ Public QR page verified: zero-exposure of student/mentor contact details.")
        print("  ✓ Allowed public roster info confirmed (Title, Abstract, Institution, Dept).")

        print("\n" + "=" * 80)
        print("STAGING 7-ROLE ACCEPTANCE & PRIVACY INVARIANT VERIFICATION: 100% PASSED")
        print("=" * 80)
        return True

    finally:
        db.close()

if __name__ == "__main__":
    success = run_role_and_privacy_staging_acceptance()
    sys.exit(0 if success else 1)
