import os
import pytest
from datetime import datetime, timezone, date
from fastapi.testclient import TestClient
from sqlalchemy.orm import Session

from app.core.security import RoleEnum, create_access_token
from app.models.edition import Edition
from app.models.geography import Zone, District
from app.models.institution import Institution, Department
from app.models.user import User
from app.models.project import Project, StudentMember, Mentor, LifecycleStatusEnum
from app.models.event import Event, EventTypeEnum
from app.models.evaluation import EventAward
from app.models.certificate import Certificate, CertificateTypeEnum
from app.models.audit import AuditLog
from app.services.certificate_service import CertificateService


@pytest.fixture
def phase9_fixture(db_session: Session, seeded_data: dict):
    """Seed projects, awards, and events tailored for Phase 9 testing."""
    edition = db_session.query(Edition).filter_by(code="2026-27").first()
    inst_1 = db_session.query(Institution).filter_by(code="GPT01").first()
    inst_2 = db_session.query(Institution).filter_by(code="GPT02").first()
    dept_cs_1 = db_session.query(Department).filter_by(institution_id=inst_1.id, code="CS").first()
    dept_cs_2 = db_session.query(Department).filter_by(institution_id=inst_2.id, code="CS").first()
    hos_cs_1 = db_session.query(User).filter_by(email="hos.cs@gpt01.ac.in").first()
    hos_cs_2 = db_session.query(User).filter_by(email="hos.cs@gpt02.ac.in").first()
    zone_bc = db_session.query(Zone).filter_by(code="BC").first()

    # 1. Project A - Functional Prototype Built (Showcase eligible)
    proj_a = Project(
        edition_id=edition.id,
        institution_id=inst_1.id,
        department_id=dept_cs_1.id,
        hos_user_id=hos_cs_1.id,
        permanent_project_id="PTC26-BC-GPT01-CS-001",
        title="Smart IoT Solar Inverter",
        problem_statement="Inefficient grid distribution in rural setups",
        proposed_solution="Automated micro-grid IoT switching system",
        objectives="Build scalable solar converter prototype",
        abstract="A functional prototype showcasing smart power switching.",
        discipline="Computer Science & Engineering",
        status=LifecycleStatusEnum.FUNCTIONAL_PROTOTYPE_BUILT.value,
        prototype_built_milestone=True,
        prototype_built_at=datetime.now(timezone.utc),
    )
    db_session.add(proj_a)
    db_session.flush()

    s1 = StudentMember(
        project_id=proj_a.id,
        full_name="Alice Kumar",
        enrollment_no="REG-CS-101",
        semester="5",
        email="alice.private@student.in",
        phone="9876543210",
        sequence_order=1,
    )
    s2 = StudentMember(
        project_id=proj_a.id,
        full_name="Bob Gowda",
        enrollment_no="REG-CS-102",
        semester="5",
        email="bob.private@student.in",
        phone="9876543211",
        sequence_order=2,
    )
    m1 = Mentor(
        project_id=proj_a.id,
        full_name="Dr. Chandrashekar",
        designation="Senior Lecturer",
        department="Computer Science & Eng",
        email="mentor.private@college.in",
        phone="9876543212",
    )
    db_session.add_all([s1, s2, m1])

    # 2. Project B - Draft (NOT showcase eligible)
    proj_b = Project(
        edition_id=edition.id,
        institution_id=inst_2.id,
        department_id=dept_cs_2.id,
        hos_user_id=hos_cs_2.id,
        permanent_project_id="PTC26-NZ-GPT02-CS-002",
        title="AI Crop Disease Detector",
        problem_statement="Pest detection issues",
        proposed_solution="Mobile app with neural network",
        objectives="Detect leaf rot early",
        abstract="Draft proposal for farm image diagnostics.",
        discipline="Computer Science & Engineering",
        status=LifecycleStatusEnum.DRAFT.value,
        prototype_built_milestone=False,
    )
    db_session.add(proj_b)
    db_session.flush()

    # 3. Create State Event & Award for Project A
    now = datetime.now(timezone.utc)
    state_event = Event(
        edition_id=edition.id,
        event_type=EventTypeEnum.STATE.value,
        name="Andhra Pradesh State Grand Finale 2026",
        event_date=date(2026, 12, 1),
        registration_opens_at=now,
        registration_closes_at=now,
        is_results_published=True,
        results_published_at=now,
    )
    db_session.add(state_event)
    db_session.flush()

    award_a = EventAward(
        event_id=state_event.id,
        project_id=proj_a.id,
        rank=1,
        award_category="State Winner",
        award_name="1st Place - State Grand Finale Gold Trophy",
        citation="Excellence in rural sustainable IoT architecture",
        assigned_by_user_id=hos_cs_1.id,
    )
    db_session.add(award_a)
    db_session.commit()

    return {
        "edition": edition,
        "inst_1": inst_1,
        "inst_2": inst_2,
        "proj_a": proj_a,
        "proj_b": proj_b,
        "state_event": state_event,
        "award_a": award_a,
        "s1": s1,
        "s2": s2,
        "m1": m1,
        "zone_bc": zone_bc,
    }


def test_public_showcase_filtering_and_privacy(client: TestClient, phase9_fixture: dict):
    """Verify public showcase lists only approved projects and strictly withholds private contacts."""
    resp = client.get("/api/showcase")
    assert resp.status_code == 200
    data = resp.json()

    assert data["total_projects"] == 1
    item = data["projects"][0]
    assert item["permanent_project_id"] == "PTC26-BC-GPT01-CS-001"
    assert item["title"] == "Smart IoT Solar Inverter"
    assert item["award_title"] == "1st Place - State Grand Finale Gold Trophy"

    # Privacy verification: private fields must NOT be returned in JSON schema
    item_str = str(item)
    assert "alice.private@student.in" not in item_str
    assert "9876543210" not in item_str
    assert "mentor.private@college.in" not in item_str
    assert "9876543212" not in item_str

    # Project B (draft) must NOT be returned
    ids = [p["permanent_project_id"] for p in data["projects"]]
    assert "PTC26-NZ-GPT02-CS-002" not in ids

    # Test search query
    search_resp = client.get("/api/showcase?search=Solar")
    assert search_resp.status_code == 200
    assert search_resp.json()["total_projects"] == 1

    search_empty = client.get("/api/showcase?search=NonExistentKeyword")
    assert search_empty.status_code == 200
    assert search_empty.json()["total_projects"] == 0

    # Test awards_only filter
    awards_resp = client.get("/api/showcase?awards_only=true")
    assert awards_resp.status_code == 200
    assert awards_resp.json()["total_projects"] == 1


def test_public_showcase_html_page(client: TestClient, phase9_fixture: dict):
    """Verify HTML showcase directory page loads properly without error."""
    resp = client.get("/showcase")
    assert resp.status_code == 200
    assert "Poly Techfest" in resp.text
    assert "Smart IoT Solar Inverter" in resp.text
    assert "PTC26-BC-GPT01-CS-001" in resp.text


def test_single_certificate_issuance_and_qr_generation(
    client: TestClient, db_session: Session, seeded_data: dict, phase9_fixture: dict
):
    """Test issuing a single certificate generates unique number, record, and QR code."""
    proj = phase9_fixture["proj_a"]
    s1 = phase9_fixture["s1"]
    token = create_access_token(data={"sub": str(seeded_data["super_admin"].id), "role": RoleEnum.SUPER_ADMIN.value})

    payload = {
        "project_id": proj.id,
        "recipient_type": "STUDENT",
        "recipient_name": "Alice Kumar",
        "recipient_student_id": s1.id,
        "certificate_type": CertificateTypeEnum.STATE_WINNER.value,
        "event_id": phase9_fixture["state_event"].id,
        "title": "State Grand Finale First Place Winner",
        "award_title": "1st Place - State Grand Finale Gold Trophy",
        "citation": "Outstanding achievement in hardware engineering",
    }

    resp = client.post(
        "/api/certificates/issue",
        json=payload,
        headers={"Authorization": f"Bearer {token}"},
    )
    assert resp.status_code == 201
    data = resp.json()
    cert_num = data["certificate_number"]

    assert cert_num.startswith("PTC26-STWIN-")
    assert data["recipient_name"] == "Alice Kumar"
    assert data["qr_code_url"] is not None

    # Attempting duplicate issuance must fail with 400
    dup_resp = client.post(
        "/api/certificates/issue",
        json=payload,
        headers={"Authorization": f"Bearer {token}"},
    )
    assert dup_resp.status_code == 400
    assert "already issued" in dup_resp.json()["detail"].lower()


def test_bulk_certificate_issuance(
    client: TestClient, db_session: Session, seeded_data: dict, phase9_fixture: dict
):
    """Test bulk generation of certificates for all team members."""
    proj = phase9_fixture["proj_a"]
    token = create_access_token(data={"sub": str(seeded_data["super_admin"].id), "role": RoleEnum.SUPER_ADMIN.value})

    bulk_payload = {
        "event_id": phase9_fixture["state_event"].id,
        "project_id": proj.id,
        "certificate_type": CertificateTypeEnum.PARTICIPATION.value,
        "include_students": True,
        "include_mentors": True,
    }

    resp = client.post(
        "/api/certificates/bulk-issue",
        json=bulk_payload,
        headers={"Authorization": f"Bearer {token}"},
    )
    assert resp.status_code == 201
    res = resp.json()
    # Alice, Bob (students) + Dr. Chandrashekar (mentor) = 3 certificates
    assert len(res) == 3


def test_public_certificate_verification(
    client: TestClient, db_session: Session, seeded_data: dict, phase9_fixture: dict
):
    """Test public QR verification endpoint for active, revoked, and missing certificates."""
    proj = phase9_fixture["proj_a"]
    s2 = phase9_fixture["s2"]
    token = create_access_token(data={"sub": str(seeded_data["super_admin"].id), "role": RoleEnum.SUPER_ADMIN.value})

    # Issue certificate
    issue_resp = client.post(
        "/api/certificates/issue",
        json={
            "project_id": proj.id,
            "recipient_type": "STUDENT",
            "recipient_name": "Bob Gowda",
            "recipient_student_id": s2.id,
            "certificate_type": CertificateTypeEnum.MERIT.value,
            "title": "Certificate of Merit",
            "event_id": phase9_fixture["state_event"].id,
            "citation": "Demonstrated technical merit",
        },
        headers={"Authorization": f"Bearer {token}"},
    )
    assert issue_resp.status_code == 201
    cert_num = issue_resp.json()["certificate_number"]

    # 1. Verify via JSON API
    verify_api = client.get(f"/api/certificates/verify/{cert_num}")
    assert verify_api.status_code == 200
    vdata = verify_api.json()
    assert vdata["is_valid"] is True
    assert vdata["status"] == "VERIFIED"
    assert vdata["recipient_name"] == "Bob Gowda"
    assert vdata["project_title"] == "Smart IoT Solar Inverter"
    assert vdata["institution_name"] == "Govt Polytechnic Vijayawada"
    assert "alice.private" not in str(vdata)

    # 2. Verify via HTML page
    verify_html = client.get(f"/verify-certificate/{cert_num}")
    assert verify_html.status_code == 200
    assert "OFFICIAL VERIFIED DIGITAL CERTIFICATE" in verify_html.text
    assert cert_num in verify_html.text

    # 3. View Certificate Document HTML
    view_html = client.get(f"/certificates/{cert_num}/view")
    assert view_html.status_code == 200
    assert "Certificate of Merit" in view_html.text
    assert "Bob Gowda" in view_html.text

    # 4. Unknown certificate verification
    bad_resp = client.get("/api/certificates/verify/PTC26-FAKE-0000-XX-0000")
    assert bad_resp.status_code == 200
    bdata = bad_resp.json()
    assert bdata["is_valid"] is False
    assert bdata["status"] == "NOT_FOUND"

    # Authenticated details endpoint returns 404
    admin_bad = client.get(
        "/api/certificates/PTC26-FAKE-0000-XX-0000",
        headers={"Authorization": f"Bearer {token}"},
    )
    assert admin_bad.status_code == 404


def test_certificate_revocation_with_audit(
    client: TestClient, db_session: Session, seeded_data: dict, phase9_fixture: dict
):
    """Test revoking certificate sets revoked flag, records reason, creates audit log, and invalidates verification."""
    proj = phase9_fixture["proj_a"]
    s1 = phase9_fixture["s1"]
    token = create_access_token(data={"sub": str(seeded_data["super_admin"].id), "role": RoleEnum.SUPER_ADMIN.value})

    # Issue certificate
    issue_resp = client.post(
        "/api/certificates/issue",
        json={
            "project_id": proj.id,
            "recipient_type": "STUDENT",
            "recipient_name": "Alice Kumar",
            "recipient_student_id": s1.id,
            "certificate_type": CertificateTypeEnum.ZONAL_WINNER.value,
        },
        headers={"Authorization": f"Bearer {token}"},
    )
    assert issue_resp.status_code == 201
    cert_id = issue_resp.json()["id"]
    cert_num = issue_resp.json()["certificate_number"]

    # Revoke with valid reason
    revoke_resp = client.post(
        f"/api/certificates/{cert_id}/revoke",
        json={"reason": "Administrative correction: duplicate name entry replaced."},
        headers={"Authorization": f"Bearer {token}"},
    )
    assert revoke_resp.status_code == 200
    rdata = revoke_resp.json()
    assert rdata["is_revoked"] is True
    assert "duplicate name entry" in rdata["revoked_reason"]

    # Verify public verification now reflects revoked status
    verify_api = client.get(f"/api/certificates/verify/{cert_num}")
    assert verify_api.status_code == 200
    vdata = verify_api.json()
    assert vdata["is_valid"] is False
    assert vdata["status"] == "REVOKED"
    assert "duplicate name entry" in vdata["revocation_details"]

    # Verify audit log was recorded
    audit_entry = (
        db_session.query(AuditLog)
        .filter(AuditLog.action == "CERTIFICATE_REVOKED", AuditLog.target_record_id == cert_id)
        .first()
    )
    assert audit_entry is not None
    assert audit_entry.target_table == "certificates"

    # Verify certificate view now renders void/revoked notice
    view_html = client.get(f"/certificates/{cert_num}/view")
    assert view_html.status_code == 400
    assert "Certificate Revoked" in view_html.text


def test_role_based_certificate_authorization(
    client: TestClient, seeded_data: dict, phase9_fixture: dict
):
    """Verify unauthorized users (HOS, anonymous) cannot issue or revoke certificates."""
    proj = phase9_fixture["proj_a"]
    hos_token = create_access_token(data={"sub": str(seeded_data["hos_cs_1"].id), "role": RoleEnum.HOS.value})

    payload = {
        "project_id": proj.id,
        "recipient_type": "STUDENT",
        "recipient_name": "Alice Kumar",
        "certificate_type": CertificateTypeEnum.PARTICIPATION.value,
    }

    # Anonymous user cannot issue
    anon_resp = client.post("/api/certificates/issue", json=payload)
    assert anon_resp.status_code == 401

    # HOS cannot issue certificates
    hos_resp = client.post(
        "/api/certificates/issue",
        json=payload,
        headers={"Authorization": f"Bearer {hos_token}"},
    )
    assert hos_resp.status_code == 403
