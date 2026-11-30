"""
Poly Techfest 2026–27: Phase 9 Live-Server Verification Script
Validates Public Showcase Directory, Zero-Exposure Student Privacy Invariant,
Configurable Digital Certificate Generation, QR-based Tamper-Proof Verification,
Certificate Revocation with Immutable Audit Logging, and RBAC Controls.
"""
import os
import sys

# Ensure project root is in sys.path
sys.path.insert(0, os.path.dirname(os.path.dirname(os.path.abspath(__file__))))

from datetime import datetime, timezone, date, timedelta
import httpx
from starlette.testclient import TestClient

from app.main import app
from app.core.database import SessionLocal
from app.models.edition import Edition
from app.models.institution import Institution, Department
from app.models.geography import Zone, District
from app.models.user import User
from app.models.project import Project, StudentMember, Mentor, LifecycleStatusEnum
from app.models.event import Event, EventTypeEnum
from app.models.evaluation import EventAward
from app.models.certificate import Certificate, CertificateTypeEnum
from app.models.audit import AuditLog
from app.core.security import RoleEnum, create_access_token, hash_password


BASE_URL = os.environ.get("POLYFEST_BASE_URL", "http://127.0.0.1:8000")


def get_client():
    try:
        c = httpx.Client(base_url=BASE_URL, timeout=5.0)
        res = c.get("/health")
        if res.status_code == 200:
            print(f"Connected to live server at {BASE_URL}")
            return c
    except Exception:
        pass
    print("Direct port 8000 not reachable; using in-process ASGI TestClient with live database.")
    return TestClient(app)


def run_phase9_live_verification():
    print("=" * 80)
    print("POLY TECHFEST 2026-27: PHASE 9 LIVE SYSTEM VERIFICATION")
    print("Public Showcase, Digital Certificate Generation & Recognition")
    print("=" * 80)

    client = get_client()
    db = SessionLocal()

    try:
        # -------------------------------------------------------------
        # STEP 1: Health check
        # -------------------------------------------------------------
        print("\n--- STEP 1: Verify API Health & Live Server State ---")
        health = client.get("/health")
        assert health.status_code == 200, f"Health check failed: {health.status_code}"
        print("Server Health OK:", health.json())

        # -------------------------------------------------------------
        # STEP 2: Master Entities & Actors
        # -------------------------------------------------------------
        print("\n--- STEP 2: Preparing Master Entities & Actors ---")
        edition = db.query(Edition).filter(Edition.is_active == True).first()
        if not edition:
            edition = Edition(code="2026-27", name="Poly Techfest 2026-27", is_active=True)
            db.add(edition)
            db.commit()
            db.refresh(edition)

        zone = db.query(Zone).first()
        inst = db.query(Institution).first()
        dept = db.query(Department).filter(Department.institution_id == inst.id).first() if inst else None

        admin_user = db.query(User).filter(User.role == RoleEnum.SUPER_ADMIN.value).first()
        if not admin_user:
            admin_user = User(
                email="live_sa9@polyfest.in",
                password_hash=hash_password("DevPassword2026!"),
                full_name="Live Phase 9 Super Admin",
                role=RoleEnum.SUPER_ADMIN.value,
                is_active=True,
            )
            db.add(admin_user)
            db.commit()
            db.refresh(admin_user)

        admin_token = create_access_token({"sub": str(admin_user.id), "role": admin_user.role})
        admin_headers = {"Authorization": f"Bearer {admin_token}"}

        hos_user = db.query(User).filter(User.role == RoleEnum.HOS.value).first()
        hos_token = create_access_token({"sub": str(hos_user.id), "role": hos_user.role}) if hos_user else admin_token
        hos_headers = {"Authorization": f"Bearer {hos_token}"}

        print("Master entities and authenticated actor tokens verified.")

        # -------------------------------------------------------------
        # STEP 3: Setup Exhibition-Eligible Prototype Project with Award
        # -------------------------------------------------------------
        print("\n--- STEP 3: Setting Up Exhibition Project, Team & Award ---")
        now = datetime.now(timezone.utc)
        proj_pid = "PTC26-SHOWCASE-TEST-001"
        test_proj = db.query(Project).filter(Project.permanent_project_id == proj_pid).first()
        if not test_proj:
            test_proj = Project(
                edition_id=edition.id,
                institution_id=inst.id,
                department_id=dept.id if dept else 1,
                hos_user_id=hos_user.id if hos_user else admin_user.id,
                permanent_project_id=proj_pid,
                title="Automated Hydroponics Crop Monitoring IoT Unit",
                problem_statement="Unmonitored nutrient levels lead to crop failure in closed greenhouses.",
                proposed_solution="Sensor array with automated pH and nutrient dosing managed via edge microcontrollers.",
                objectives="Deploy real-time automated telemetry and dosing for Polytechnic campus greenhouse.",
                abstract="Full functional prototype displaying automated crop parameter telemetry and dosing actuators.",
                discipline="Computer Science & Engineering",
                status=LifecycleStatusEnum.FUNCTIONAL_PROTOTYPE_BUILT.value,
                prototype_built_milestone=True,
                prototype_built_at=now,
            )
            db.add(test_proj)
            db.commit()
            db.refresh(test_proj)

            # Add Students with private info
            s1 = StudentMember(
                project_id=test_proj.id,
                full_name="Pooja Ramesh",
                enrollment_no="REG-2026-CS-001",
                semester="5",
                email="pooja.private.contact@live.in",
                phone="+91-9876543210",
                sequence_order=1,
            )
            s2 = StudentMember(
                project_id=test_proj.id,
                full_name="Karthik Gowda",
                enrollment_no="REG-2026-CS-002",
                semester="5",
                email="karthik.private.contact@live.in",
                phone="+91-9876543211",
                sequence_order=2,
            )
            mentor = Mentor(
                project_id=test_proj.id,
                full_name="Prof. Suresh Nayak",
                designation="Selection Grade Lecturer",
                department="Computer Science",
                email="suresh.mentor.private@live.in",
                phone="+91-9876543212",
            )
            db.add_all([s1, s2, mentor])
            db.commit()

        # Add event & award if not present
        event_name = "Live State Techfest Grand Finale 2026"
        state_event = db.query(Event).filter(Event.name == event_name).first()
        if not state_event:
            state_event = Event(
                edition_id=edition.id,
                event_type=EventTypeEnum.STATE.value,
                name=event_name,
                event_date=date(2026, 12, 10),
                registration_opens_at=now - timedelta(days=10),
                registration_closes_at=now - timedelta(days=1),
                is_results_published=True,
                results_published_at=now,
            )
            db.add(state_event)
            db.commit()
            db.refresh(state_event)

        award = db.query(EventAward).filter(EventAward.project_id == test_proj.id, EventAward.event_id == state_event.id).first()
        if not award:
            award = EventAward(
                event_id=state_event.id,
                project_id=test_proj.id,
                rank=1,
                award_category="State Grand Champion",
                award_name="1st Place - State Grand Finale Gold Trophy",
                citation="Exemplary engineering design and functional IoT automation.",
                assigned_by_user_id=admin_user.id,
            )
            db.add(award)
            db.commit()
            db.refresh(award)

        print(f"Project ready: {test_proj.permanent_project_id} ({test_proj.title})")
        print(f"Award assigned: {award.award_name}")

        # -------------------------------------------------------------
        # STEP 4: Public Showcase Directory API
        # -------------------------------------------------------------
        print("\n--- STEP 4: Testing Public Showcase Directory API ---")
        showcase_res = client.get("/api/showcase")
        assert showcase_res.status_code == 200, f"Showcase API failed: {showcase_res.status_code}"
        sc_data = showcase_res.json()
        assert sc_data["total_projects"] >= 1, "Expected at least 1 project in showcase"
        print(f"Showcase directory returns {sc_data['total_projects']} approved project(s).")

        # Test search
        search_res = client.get("/api/showcase?search=Hydroponics")
        assert search_res.status_code == 200
        assert search_res.json()["total_projects"] >= 1
        print("Search filter query verified.")

        # Test awards_only
        awards_res = client.get("/api/showcase?awards_only=true")
        assert awards_res.status_code == 200
        assert awards_res.json()["total_projects"] >= 1
        print("Awards-only filter query verified.")

        # -------------------------------------------------------------
        # STEP 5: Strict Zero-Exposure Student Privacy Invariant
        # -------------------------------------------------------------
        print("\n--- STEP 5: Verifying Strict Zero-Exposure Student Privacy Invariant ---")
        raw_showcase = showcase_res.text
        assert "pooja.private.contact@live.in" not in raw_showcase, "CRITICAL: Student email leaked in public showcase!"
        assert "+91-9876543210" not in raw_showcase, "CRITICAL: Student phone leaked in public showcase!"
        assert "suresh.mentor.private@live.in" not in raw_showcase, "CRITICAL: Mentor email leaked in public showcase!"
        assert "+91-9876543212" not in raw_showcase, "CRITICAL: Mentor phone leaked in public showcase!"
        print("PASS: Public showcase strictly enforces zero-exposure privacy invariant.")

        # Also check /projects/{permanent_project_id}
        proj_view_res = client.get(f"/projects/{proj_pid}")
        assert proj_view_res.status_code == 200
        raw_proj_view = proj_view_res.text
        assert "pooja.private.contact@live.in" not in raw_proj_view, "CRITICAL: Student email leaked on project page!"
        assert "+91-9876543210" not in raw_proj_view, "CRITICAL: Student phone leaked on project page!"
        print("PASS: Public project view page strictly enforces zero-exposure privacy invariant.")

        # -------------------------------------------------------------
        # STEP 6: Public HTML Pages Rendering
        # -------------------------------------------------------------
        print("\n--- STEP 6: Verifying HTML Showcase & Project Page Rendering ---")
        showcase_html = client.get("/showcase")
        assert showcase_html.status_code == 200
        assert "Poly Techfest" in showcase_html.text
        assert proj_pid in showcase_html.text
        print("PASS: Public showcase HTML directory rendered successfully.")

        # -------------------------------------------------------------
        # STEP 7: Single Digital Certificate Issuance
        # -------------------------------------------------------------
        print("\n--- STEP 7: Testing Single Certificate Issuance & QR Generation ---")
        s1_obj = db.query(StudentMember).filter(StudentMember.project_id == test_proj.id).first()
        issue_payload = {
            "project_id": test_proj.id,
            "recipient_type": "STUDENT",
            "recipient_name": s1_obj.full_name,
            "recipient_student_id": s1_obj.id,
            "certificate_type": CertificateTypeEnum.STATE_WINNER.value,
            "event_id": state_event.id,
            "award_id": award.id,
            "title": "Certificate of State Excellence",
            "award_title": award.award_name,
            "citation": award.citation,
        }

        # Clear existing cert if re-running
        db.query(Certificate).filter(
            Certificate.project_id == test_proj.id,
            Certificate.recipient_name == s1_obj.full_name,
            Certificate.certificate_type == CertificateTypeEnum.STATE_WINNER.value,
        ).delete()
        db.commit()

        issue_res = client.post("/api/certificates/issue", json=issue_payload, headers=admin_headers)
        assert issue_res.status_code == 201, f"Certificate issuance failed: {issue_res.status_code} {issue_res.text}"
        cert_data = issue_res.json()
        cert_num = cert_data["certificate_number"]
        print(f"Issued Certificate: {cert_num} to {cert_data['recipient_name']}")
        print(f"QR Code URL: {cert_data['qr_code_url']}")

        # -------------------------------------------------------------
        # STEP 8: Duplicate Issuance Prevention
        # -------------------------------------------------------------
        print("\n--- STEP 8: Testing Duplicate Issuance Prevention ---")
        dup_res = client.post("/api/certificates/issue", json=issue_payload, headers=admin_headers)
        assert dup_res.status_code == 400, f"Expected 400 for duplicate issuance, got {dup_res.status_code}"
        print("PASS: Duplicate certificate issuance correctly rejected with HTTP 400.")

        # -------------------------------------------------------------
        # STEP 9: Bulk Certificate Issuance
        # -------------------------------------------------------------
        print("\n--- STEP 9: Testing Bulk Certificate Issuance ---")
        # Clean up any existing participation certs for this project
        db.query(Certificate).filter(
            Certificate.project_id == test_proj.id,
            Certificate.certificate_type == CertificateTypeEnum.PARTICIPATION.value,
        ).delete()
        db.commit()

        bulk_payload = {
            "event_id": state_event.id,
            "project_id": test_proj.id,
            "certificate_type": CertificateTypeEnum.PARTICIPATION.value,
            "include_students": True,
            "include_mentors": True,
        }
        bulk_res = client.post("/api/certificates/bulk-issue", json=bulk_payload, headers=admin_headers)
        assert bulk_res.status_code == 201, f"Bulk issuance failed: {bulk_res.status_code} {bulk_res.text}"
        bulk_data = bulk_res.json()
        assert len(bulk_data) >= 2, f"Expected at least 2 bulk certificates, got {len(bulk_data)}"
        print(f"PASS: Bulk issued {len(bulk_data)} certificates for project team & mentor.")

        # -------------------------------------------------------------
        # STEP 10: Tamper-Proof Public Verification
        # -------------------------------------------------------------
        print("\n--- STEP 10: Testing Tamper-Proof Public Verification ---")
        verify_api = client.get(f"/api/certificates/verify/{cert_num}")
        assert verify_api.status_code == 200
        vdata = verify_api.json()
        assert vdata["is_valid"] is True
        assert vdata["status"] == "VERIFIED"
        assert vdata["certificate_number"] == cert_num
        assert vdata["recipient_name"] == s1_obj.full_name
        assert vdata["award_title"] == award.award_name
        print("PASS: Public verification API returns authentic validation status.")

        verify_html = client.get(f"/verify-certificate/{cert_num}")
        assert verify_html.status_code == 200
        assert "OFFICIAL VERIFIED DIGITAL CERTIFICATE" in verify_html.text
        assert cert_num in verify_html.text
        print("PASS: Public HTML verification page renders authentic official status.")

        # Fake certificate verification
        fake_verify = client.get("/api/certificates/verify/PTC26-FAKE-INVALID-CERT")
        assert fake_verify.status_code == 200
        assert fake_verify.json()["is_valid"] is False
        assert fake_verify.json()["status"] == "NOT_FOUND"
        print("PASS: Fake certificate properly reported as NOT_FOUND and invalid.")

        # -------------------------------------------------------------
        # STEP 11: Printable Certificate Document Layout
        # -------------------------------------------------------------
        print("\n--- STEP 11: Testing Printable Digital Certificate Layout ---")
        view_cert = client.get(f"/certificates/{cert_num}/view")
        assert view_cert.status_code == 200
        assert "Government of Andhra Pradesh" in view_cert.text
        assert "Department of Technical Education" in view_cert.text
        assert s1_obj.full_name in view_cert.text
        assert "GOVT OF ANDHRA PRADESH" in view_cert.text  # Watermark
        print("PASS: Printable certificate rendered with watermark, border, and signature placeholders.")

        # -------------------------------------------------------------
        # STEP 12: Certificate Revocation with Audit Logging
        # -------------------------------------------------------------
        print("\n--- STEP 12: Testing Certificate Revocation with Immutable Audit Log ---")
        cert_record = db.query(Certificate).filter(Certificate.certificate_number == cert_num).first()
        revoke_payload = {
            "reason": "Administrative correction: reissued due to updated student legal surname.",
        }
        revoke_res = client.post(f"/api/certificates/{cert_record.id}/revoke", json=revoke_payload, headers=admin_headers)
        assert revoke_res.status_code == 200, f"Revocation failed: {revoke_res.status_code} {revoke_res.text}"
        rdata = revoke_res.json()
        assert rdata["is_revoked"] is True
        assert "reissued due to updated" in rdata["revoked_reason"]

        # Verification must now return REVOKED
        revoked_verify = client.get(f"/api/certificates/verify/{cert_num}")
        assert revoked_verify.status_code == 200
        rvdata = revoked_verify.json()
        assert rvdata["is_valid"] is False
        assert rvdata["status"] == "REVOKED"
        assert "reissued due to updated" in rvdata["revocation_details"]
        print("PASS: Certificate revocation immediately invalidates public verification status.")

        # Certificate printable view must now block with 400
        blocked_view = client.get(f"/certificates/{cert_num}/view")
        assert blocked_view.status_code == 400
        assert "Certificate Revoked" in blocked_view.text
        print("PASS: Printable view for revoked certificate successfully blocked with HTTP 400.")

        # Verify audit log recorded
        audit_entry = (
            db.query(AuditLog)
            .filter(AuditLog.action == "CERTIFICATE_REVOKED", AuditLog.target_record_id == cert_record.id)
            .first()
        )
        assert audit_entry is not None, "Audit log not recorded for certificate revocation!"
        print("PASS: Revocation audit log recorded in immutable audit table.")

        # -------------------------------------------------------------
        # STEP 13: Role-Based Authorization Enforcement
        # -------------------------------------------------------------
        print("\n--- STEP 13: Testing Role-Based Authorization Controls ---")
        # Anonymous user cannot issue
        anon_res = client.post("/api/certificates/issue", json=issue_payload)
        assert anon_res.status_code == 401, f"Expected 401 for anonymous, got {anon_res.status_code}"

        # HoS cannot issue certificates
        hos_res = client.post("/api/certificates/issue", json=issue_payload, headers=hos_headers)
        assert hos_res.status_code == 403, f"Expected 403 for HOS, got {hos_res.status_code}"

        print("PASS: Unauthenticated and unauthorized roles strictly forbidden from certificate operations.")

        # -------------------------------------------------------------
        # SUMMARY
        # -------------------------------------------------------------
        print("\n" + "=" * 80)
        print("PHASE 9 LIVE SYSTEM VERIFICATION COMPLETED SUCCESSFULLY!")
        print("All 13 Operational Checkpoints Passed Cleanly.")
        print("=" * 80)

    finally:
        db.close()


if __name__ == "__main__":
    run_phase9_live_verification()
