import io
import os
from datetime import datetime, timezone, timedelta
import pytest
from fastapi.testclient import TestClient
from sqlalchemy.orm import Session

from app.core.security import RoleEnum, create_access_token
from app.models.project import Project, StudentMember, Mentor, LifecycleStatusEnum, ProgressUpdate
from app.models.audit import AuditLog
from tests.test_project_lifecycle_and_identity import make_valid_project_payload


def create_approved_project(client: TestClient, db_session: Session, seeded_data: dict, title="Solar Drone"):
    """Helper to create and approve a project for development."""
    hos = seeded_data["hos_cs_1"]
    principal = seeded_data["principal_1"]

    hos_token = create_access_token(data={"sub": str(hos.id), "role": RoleEnum.HOS.value})
    hos_headers = {"Authorization": f"Bearer {hos_token}"}

    # 1. Create draft
    payload = make_valid_project_payload(title=title, student_count=3)
    create_res = client.post("/api/projects", json=payload, headers=hos_headers)
    assert create_res.status_code == 201
    proj_id = create_res.json()["id"]

    # 2. Submit draft
    submit_res = client.post(f"/api/projects/{proj_id}/submit", headers=hos_headers)
    assert submit_res.status_code == 200

    # 3. Principal approve (generates permanent ID & routes to Validator)
    princ_token = create_access_token(data={"sub": str(principal.id), "role": RoleEnum.PRINCIPAL.value})
    princ_headers = {"Authorization": f"Bearer {princ_token}"}
    approve_res = client.post(
        f"/api/projects/{proj_id}/principal-review",
        json={"action": "APPROVE", "remarks": "Approved by Principal."},
        headers=princ_headers
    )
    assert approve_res.status_code == 200

    # 4. Validator approve (authorizes development)
    val = seeded_data["validator_1"]
    val_token = create_access_token(data={"sub": str(val.id), "role": RoleEnum.VALIDATOR.value})
    val_headers = {"Authorization": f"Bearer {val_token}"}
    val_res = client.post(
        f"/api/validators/projects/{proj_id}/review",
        json={"action": "APPROVE", "remarks": "Technical evaluation passed."},
        headers=val_headers
    )
    assert val_res.status_code == 200

    return proj_id, hos_headers, princ_headers


def test_hos_submit_weekly_progress_json(client: TestClient, db_session: Session, seeded_data: dict):
    """Test HoS submitting a weekly progress update with JSON payload."""
    proj_id, hos_headers, _ = create_approved_project(client, db_session, seeded_data, "Hydroponics Monitor")

    update_payload = {
        "status_reported": LifecycleStatusEnum.UNDER_PROCESS.value,
        "achievements": "Procured ESP32 microcontrollers and calibrated pH sensors.",
        "challenges": "Delay in delivery of peristaltic dosing pumps.",
        "remarks": "Firmware programming scheduled for next week.",
        "is_prototype_built": False
    }

    res = client.post(f"/api/projects/{proj_id}/progress", json=update_payload, headers=hos_headers)
    assert res.status_code == 201
    data = res.json()

    assert data["project_id"] == proj_id
    assert data["status_reported"] == LifecycleStatusEnum.UNDER_PROCESS.value
    assert data["achievements"] == update_payload["achievements"]
    assert data["challenges"] == update_payload["challenges"]
    assert data["remarks"] == update_payload["remarks"]
    assert data["is_prototype_built"] is False

    # Check project status updated
    detail_res = client.get(f"/api/projects/{proj_id}", headers=hos_headers)
    assert detail_res.status_code == 200
    p_data = detail_res.json()
    assert p_data["status"] == LifecycleStatusEnum.UNDER_PROCESS.value
    assert len(p_data["progress_updates"]) == 1

    # Check immutable audit log
    audit = db_session.query(AuditLog).filter(
        AuditLog.target_table == "projects",
        AuditLog.target_record_id == proj_id,
        AuditLog.action == "PROGRESS_UPDATE_SUBMITTED"
    ).first()
    assert audit is not None


def test_prototype_built_milestone_and_audit(client: TestClient, db_session: Session, seeded_data: dict):
    """Test Functional Prototype Built milestone setting, timestamping, and audit logging."""
    proj_id, hos_headers, _ = create_approved_project(client, db_session, seeded_data, "Smart EV Charger")

    # HoS reports Functional Prototype Built milestone
    update_payload = {
        "status_reported": LifecycleStatusEnum.FUNCTIONAL_PROTOTYPE_BUILT.value,
        "achievements": "Assembled working prototype, conducted 230V 16A safety tests.",
        "challenges": "Thermal dissipation required an additional copper heatsink.",
        "remarks": "Ready for pre-exhibition trials.",
        "is_prototype_built": True
    }

    res = client.post(f"/api/projects/{proj_id}/progress", json=update_payload, headers=hos_headers)
    assert res.status_code == 201

    # Verify project milestone fields
    detail = client.get(f"/api/projects/{proj_id}", headers=hos_headers).json()
    assert detail["status"] == LifecycleStatusEnum.FUNCTIONAL_PROTOTYPE_BUILT.value
    assert detail["prototype_built_milestone"] is True
    assert detail["prototype_built_at"] is not None

    # Verify milestone audit record
    milestone_audit = db_session.query(AuditLog).filter(
        AuditLog.target_table == "projects",
        AuditLog.target_record_id == proj_id,
        AuditLog.action == "MILESTONE_PROTOTYPE_BUILT"
    ).first()
    assert milestone_audit is not None
    assert milestone_audit.after_state.get("prototype_built_milestone") is True


def test_invalid_lifecycle_transitions(client: TestClient, db_session: Session, seeded_data: dict):
    """Test rejection of invalid lifecycle transitions."""
    proj_id, hos_headers, _ = create_approved_project(client, db_session, seeded_data, "Autonomous Rover")

    # 1. Invalid jump from Approved for Development straight to Registered for Zonal Event
    invalid_payload = {
        "status_reported": LifecycleStatusEnum.REGISTERED_FOR_ZONAL_EVENT.value,
        "remarks": "Skipping development stages directly to registration."
    }
    res = client.post(f"/api/projects/{proj_id}/progress", json=invalid_payload, headers=hos_headers)
    assert res.status_code == 400
    assert "Invalid lifecycle transition" in res.json()["detail"]

    # 2. Attempting progress update on a Draft project
    hos = seeded_data["hos_cs_1"]
    draft_res = client.post(
        "/api/projects",
        json=make_valid_project_payload(title="Draft Rover", student_count=3),
        headers=hos_headers
    )
    draft_id = draft_res.json()["id"]

    res_draft = client.post(
        f"/api/projects/{draft_id}/progress",
        json={"status_reported": LifecycleStatusEnum.UNDER_PROCESS.value, "remarks": "Trying to update draft."},
        headers=hos_headers
    )
    assert res_draft.status_code == 400
    assert "must be Approved for Development" in res_draft.json()["detail"]


def test_overdue_progress_reporting_logic(client: TestClient, db_session: Session, seeded_data: dict):
    """Test overdue calculation when > 7 calendar days elapse without an update."""
    proj_id, hos_headers, _ = create_approved_project(client, db_session, seeded_data, "Wind Turbine Pitch")

    # Right after approval, last update / approval is right now -> NOT overdue
    detail_res1 = client.get(f"/api/projects/{proj_id}", headers=hos_headers)
    assert detail_res1.status_code == 200
    p1 = detail_res1.json()
    assert p1["is_overdue"] is False
    assert p1["days_since_last_update"] == 0

    # Backdate project principal_approved_at by 10 days in the database
    proj = db_session.query(Project).filter(Project.id == proj_id).first()
    ten_days_ago = datetime.now(timezone.utc) - timedelta(days=10)
    proj.principal_approved_at = ten_days_ago
    db_session.commit()

    # Now verify it evaluates to OVERDUE
    detail_res2 = client.get(f"/api/projects/{proj_id}", headers=hos_headers)
    p2 = detail_res2.json()
    assert p2["is_overdue"] is True
    assert p2["days_since_last_update"] >= 10

    # Submit an update now -> should clear overdue flag
    client.post(
        f"/api/projects/{proj_id}/progress",
        json={"status_reported": LifecycleStatusEnum.UNDER_PROCESS.value, "remarks": "Resolved backlog."},
        headers=hos_headers
    )

    detail_res3 = client.get(f"/api/projects/{proj_id}", headers=hos_headers)
    p3 = detail_res3.json()
    assert p3["is_overdue"] is False
    assert p3["days_since_last_update"] == 0


def test_file_upload_validation_and_private_security(client: TestClient, db_session: Session, seeded_data: dict):
    """Test file attachment validation and authenticated access control."""
    proj_id, hos_headers, princ_headers = create_approved_project(client, db_session, seeded_data, "BioGas Plant")

    # 1. Invalid file extension (.exe) rejected
    bad_file = ("exploit.exe", io.BytesIO(b"MALICIOUS_BYTES"), "application/octet-stream")
    res_bad = client.post(
        f"/api/projects/{proj_id}/progress",
        data={"status_reported": LifecycleStatusEnum.UNDER_PROCESS.value, "remarks": "Trying to upload exe."},
        files={"attachment": bad_file},
        headers=hos_headers
    )
    assert res_bad.status_code == 400
    assert "Disallowed attachment file type" in res_bad.json()["detail"]

    # 2. File exceeding 10MB rejected
    oversized = ("huge.pdf", io.BytesIO(b"0" * (11 * 1024 * 1024)), "application/pdf")
    res_huge = client.post(
        f"/api/projects/{proj_id}/progress",
        data={"status_reported": LifecycleStatusEnum.UNDER_PROCESS.value, "remarks": "Trying to upload oversized file."},
        files={"attachment": oversized},
        headers=hos_headers
    )
    assert res_huge.status_code == 400
    assert "exceeds maximum limit" in res_huge.json()["detail"]

    # 3. Valid PDF attachment accepted
    valid_pdf_content = b"%PDF-1.4 sample project schematic documentation"
    valid_file = ("schematic.pdf", io.BytesIO(valid_pdf_content), "application/pdf")
    res_valid = client.post(
        f"/api/projects/{proj_id}/progress",
        data={"status_reported": LifecycleStatusEnum.UNDER_PROCESS.value, "remarks": "Uploaded CAD schematic."},
        files={"attachment": valid_file},
        headers=hos_headers
    )
    assert res_valid.status_code == 201
    update_data = res_valid.json()
    update_id = update_data["id"]
    assert update_data["attachment_filename"] == "schematic.pdf"
    assert update_data["attachment_path"] is not None

    # 4. Authorized download: HoS who owns project
    dl_hos = client.get(f"/api/projects/{proj_id}/progress/{update_id}/attachment", headers=hos_headers)
    assert dl_hos.status_code == 200
    assert dl_hos.content == valid_pdf_content

    # 5. Authorized download: Principal of the same institution
    dl_princ = client.get(f"/api/projects/{proj_id}/progress/{update_id}/attachment", headers=princ_headers)
    assert dl_princ.status_code == 200
    assert dl_princ.content == valid_pdf_content

    # 6. Unauthorized download: HoS from another institution (inst_2)
    other_hos = seeded_data["hos_cs_2"]
    other_token = create_access_token(data={"sub": str(other_hos.id), "role": RoleEnum.HOS.value})
    other_headers = {"Authorization": f"Bearer {other_token}"}
    dl_unauth = client.get(f"/api/projects/{proj_id}/progress/{update_id}/attachment", headers=other_headers)
    assert dl_unauth.status_code == 403

    # 7. Unauthenticated download rejected
    dl_anon = client.get(f"/api/projects/{proj_id}/progress/{update_id}/attachment")
    assert dl_anon.status_code == 401

    # 8. Verify private files are NOT accessible via static public mount
    raw_path = update_data["attachment_path"].replace("\\", "/")
    static_attempt = client.get(f"/{raw_path}")
    assert static_attempt.status_code == 404


def test_role_scoped_dashboard_metrics(client: TestClient, db_session: Session, seeded_data: dict):
    """Test dashboard metrics API scoping for HoS, Principal, and Super Admin."""
    # Create projects across two departments in Inst 1: CS (hos_cs_1) and ME (hos_me_1)
    proj_cs_id, hos_cs_headers, _ = create_approved_project(client, db_session, seeded_data, "CS AI Project")

    # HoS ME creates a draft project
    hos_me = seeded_data["hos_me_1"]
    hos_me_token = create_access_token(data={"sub": str(hos_me.id), "role": RoleEnum.HOS.value})
    hos_me_headers = {"Authorization": f"Bearer {hos_me_token}"}

    client.post(
        "/api/projects",
        json=make_valid_project_payload(title="ME Robotics Project", student_count=3),
        headers=hos_me_headers
    )

    # 1. HoS CS metrics should only see CS department
    res_cs = client.get("/api/projects/dashboard/metrics", headers=hos_cs_headers)
    assert res_cs.status_code == 200
    m_cs = res_cs.json()
    assert m_cs["scope_type"] == "DEPARTMENT"
    assert m_cs["total_projects"] == 1
    assert m_cs["approved_count"] == 1

    # 2. HoS ME metrics should only see ME department (1 Draft)
    res_me = client.get("/api/projects/dashboard/metrics", headers=hos_me_headers)
    assert res_me.status_code == 200
    m_me = res_me.json()
    assert m_me["scope_type"] == "DEPARTMENT"
    assert m_me["total_projects"] == 1
    assert m_me["draft_count"] == 1
    assert m_me["approved_count"] == 0

    # 3. Principal metrics should see both CS and ME projects in Inst 1 (total = 2)
    principal = seeded_data["principal_1"]
    princ_token = create_access_token(data={"sub": str(principal.id), "role": RoleEnum.PRINCIPAL.value})
    princ_headers = {"Authorization": f"Bearer {princ_token}"}

    res_princ = client.get("/api/projects/dashboard/metrics", headers=princ_headers)
    assert res_princ.status_code == 200
    m_princ = res_princ.json()
    assert m_princ["scope_type"] == "INSTITUTION"
    assert m_princ["total_projects"] == 2
    assert m_princ["draft_count"] == 1
    assert m_princ["approved_count"] == 1

    # 4. Super Admin metrics should have scope STATE
    super_admin = seeded_data["super_admin"]
    sa_token = create_access_token(data={"sub": str(super_admin.id), "role": RoleEnum.SUPER_ADMIN.value})
    sa_headers = {"Authorization": f"Bearer {sa_token}"}

    res_sa = client.get("/api/projects/dashboard/metrics", headers=sa_headers)
    assert res_sa.status_code == 200
    m_sa = res_sa.json()
    assert m_sa["scope_type"] == "STATE"
    assert m_sa["total_projects"] >= 2
