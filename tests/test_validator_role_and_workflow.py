import pytest
import re
from datetime import datetime, timezone
from fastapi.testclient import TestClient
from sqlalchemy.orm import Session

from app.core.security import RoleEnum, create_access_token
from app.models.project import Project, StudentMember, Mentor, LifecycleStatusEnum
from app.models.validator import ValidatorZone, ProjectValidatorAssignment
from app.models.geography import Zone
from app.models.user import User


def get_auth_headers(client: TestClient, email: str, password: str = "SecurePass123!") -> dict:
    """Helper to log in and get Authorization Bearer headers."""
    resp = client.post("/api/auth/login", json={"email": email, "password": password})
    assert resp.status_code == 200, f"Login failed for {email}: {resp.text}"
    token = resp.json()["access_token"]
    return {"Authorization": f"Bearer {token}"}


def make_valid_project_payload(title="Smart Agri IoT Node"):
    return {
        "title": title,
        "problem_statement": "Groundwater depletion and inefficient water usage in agricultural farmlands.",
        "proposed_solution": "Low-power microcontroller with LoRa communication and soil moisture sensors.",
        "objectives": "1. Reduce water consumption by 35%; 2. Enable remote sensor telemetry.",
        "abstract": "This project implements an IoT based irrigation automation system for precision agriculture.",
        "discipline": "Computer Science & Engineering",
        "is_declaration_accepted": True,
        "mentor": {
            "full_name": "Prof. S. R. Kulkarni",
            "designation": "Selection Grade Lecturer",
            "department": "Computer Science",
            "email": "kulkarni@poly.edu",
            "phone": "+91 98450 11223"
        },
        "students": [
            {
                "full_name": f"Student {i}",
                "enrollment_no": f"26CS0{i}",
                "semester": "6th Sem",
                "email": f"student{i}@poly.edu",
                "phone": f"+91 900000000{i}",
                "sequence_order": i
            }
            for i in range(1, 4)
        ]
    }


def test_validator_authentication_and_rbac(client: TestClient, seeded_data: dict):
    """Verify Validator authentication, RBAC checks, and cross-role access restrictions."""
    val_headers = get_auth_headers(client, "validator1@polytechfest.in")
    hos_headers = get_auth_headers(client, "hos.cs@gpt01.ac.in")

    # 1. Validator can access own queue
    resp = client.get("/api/validators/my-projects", headers=val_headers)
    assert resp.status_code == 200
    assert isinstance(resp.json(), list)

    # 2. HoS cannot access validator queue (403)
    resp = client.get("/api/validators/my-projects", headers=hos_headers)
    assert resp.status_code == 403

    # 3. Unauthenticated access blocked (401)
    client.cookies.clear()
    resp = client.get("/api/validators/my-projects")
    assert resp.status_code == 401

    # 4. Validator cannot access admin validator endpoints
    resp = client.get("/api/validators/admin/workload", headers=val_headers)
    assert resp.status_code == 403


def test_validator_multizone_mapping(client: TestClient, seeded_data: dict, db_session: Session):
    """Verify many-to-many zone mapping and Admin API for updating zones."""
    admin_headers = get_auth_headers(client, "admin@polytechfest.in")
    val1 = seeded_data["validator_1"]
    zone_bc = seeded_data["zone_bc"]
    zone_nz = seeded_data["zone_nz"]

    # Initially val1 is only in zone_bc
    mappings = db_session.query(ValidatorZone).filter(ValidatorZone.user_id == val1.id).all()
    assert len(mappings) == 1
    assert mappings[0].zone_id == zone_bc.id

    # Admin updates val1 to cover both zone_bc and zone_nz
    resp = client.put(
        f"/api/validators/admin/{val1.id}/zones",
        headers=admin_headers,
        json={"zone_ids": [zone_bc.id, zone_nz.id]}
    )
    assert resp.status_code == 200
    zones_resp = resp.json()
    assert len(zones_resp) == 2
    assigned_ids = [z["id"] for z in zones_resp]
    assert zone_bc.id in assigned_ids
    assert zone_nz.id in assigned_ids

    # Verify in DB
    updated_mappings = db_session.query(ValidatorZone).filter(ValidatorZone.user_id == val1.id).all()
    assert len(updated_mappings) == 2


def test_principal_approval_generates_id_and_allocates_validator(client: TestClient, seeded_data: dict, db_session: Session):
    """
    Verify complete flow:
    HoS creates & submits draft -> Principal approves ->
    1. Permanent ID & QR generated (DEC-01)
    2. Status becomes PENDING_VALIDATOR_REVIEW (not APPROVED_FOR_DEVELOPMENT!)
    3. Validator is automatically allocated with lowest workload
    4. Development/zonal registration remains unauthorized
    """
    hos_headers = get_auth_headers(client, "hos.cs@gpt01.ac.in")
    prin_headers = get_auth_headers(client, "principal@gpt01.ac.in")

    # Step A: HoS creates draft
    create_resp = client.post(
        "/api/projects",
        headers=hos_headers,
        json=make_valid_project_payload(title="Smart Irrigation Robot")
    )
    assert create_resp.status_code == 201
    project_id = create_resp.json()["id"]

    # Step B: HoS submits to Principal
    sub_resp = client.post(f"/api/projects/{project_id}/submit", headers=hos_headers)
    assert sub_resp.status_code == 200
    assert sub_resp.json()["status"] == LifecycleStatusEnum.UNDER_REVIEW.value

    # Step C: Principal reviews and APPROVES
    review_resp = client.post(
        f"/api/projects/{project_id}/principal-review",
        headers=prin_headers,
        json={"action": "APPROVE", "remarks": "Approved by Principal for validation"}
    )
    assert review_resp.status_code == 200
    proj_data = review_resp.json()

    # Permanent ID and QR generated
    assert proj_data["permanent_project_id"] is not None
    assert re.match(r"^26-PTC-BC-\d{3}$", proj_data["permanent_project_id"])
    assert proj_data["qr_code_url"] is not None

    # Status must NOT be APPROVED_FOR_DEVELOPMENT yet! It must be PENDING_VALIDATOR_REVIEW
    assert proj_data["status"] == LifecycleStatusEnum.PENDING_VALIDATOR_REVIEW.value

    # Auto-allocation should have assigned validator_1 (mapped to Zone BC)
    assert proj_data["assigned_validator_id"] == seeded_data["validator_1"].id

    # Verify active assignment record created in DB
    assignment = db_session.query(ProjectValidatorAssignment).filter(
        ProjectValidatorAssignment.project_id == project_id,
        ProjectValidatorAssignment.is_active.is_(True)
    ).first()
    assert assignment is not None
    assert assignment.validator_user_id == seeded_data["validator_1"].id


def test_allocation_failure_moves_to_pending_assignment(client: TestClient, seeded_data: dict, db_session: Session):
    """When no validator covers the project's zone, status becomes PENDING_VALIDATOR_ASSIGNMENT."""
    hos_headers = get_auth_headers(client, "hos.cs@gpt02.ac.in") # inst_2 is in Zone NZ

    # Remove all validator mappings for zone_nz
    db_session.query(ValidatorZone).filter(ValidatorZone.zone_id == seeded_data["zone_nz"].id).delete()
    db_session.commit()

    # Create Principal for inst_2
    inst_2 = seeded_data["inst_2"]
    hashed_pwd = seeded_data["principal_1"].password_hash
    prin_2 = User(
        edition_id=seeded_data["edition"].id,
        email="principal@gpt02.ac.in",
        full_name="Principal GPT02",
        role=RoleEnum.PRINCIPAL.value,
        password_hash=hashed_pwd,
        institution_id=inst_2.id,
        is_active=True
    )
    db_session.add(prin_2)
    db_session.commit()

    prin_2_headers = get_auth_headers(client, "principal@gpt02.ac.in")

    create_resp = client.post(
        "/api/projects",
        headers=hos_headers,
        json=make_valid_project_payload(title="Solar Powered Drone")
    )
    assert create_resp.status_code == 201
    proj_id = create_resp.json()["id"]

    client.post(f"/api/projects/{proj_id}/submit", headers=hos_headers)

    # Principal approves
    review_resp = client.post(
        f"/api/projects/{proj_id}/principal-review",
        headers=prin_2_headers,
        json={"action": "APPROVE", "remarks": "Approved by Principal"}
    )
    assert review_resp.status_code == 200
    assert review_resp.json()["status"] == LifecycleStatusEnum.PENDING_VALIDATOR_ASSIGNMENT.value
    assert review_resp.json()["assigned_validator_id"] is None


def test_admin_manual_assignment_and_reassignment(client: TestClient, seeded_data: dict, db_session: Session):
    """Verify Admin can manually assign a pending project, and reassign with mandatory reason."""
    admin_headers = get_auth_headers(client, "admin@polytechfest.in")
    val1 = seeded_data["validator_1"]
    val2 = seeded_data["validator_2"]
    zone_bc = seeded_data["zone_bc"]

    # Also map val2 to zone_bc so val2 is eligible to receive assignments in zone_bc
    val2_zone_bc = ValidatorZone(user_id=val2.id, zone_id=zone_bc.id)
    db_session.add(val2_zone_bc)
    db_session.commit()

    # Create a project in PENDING_VALIDATOR_ASSIGNMENT
    proj = Project(
        edition_id=seeded_data["edition"].id,
        institution_id=seeded_data["inst_1"].id,
        department_id=seeded_data["dept_cs_1"].id,
        hos_user_id=seeded_data["hos_cs_1"].id,
        title="AI Wind Turbine",
        problem_statement="Problem statement describing wind turbine telemetry.",
        proposed_solution="Proposed solution using edge ML.",
        objectives="Optimize power generation by 20%.",
        abstract="AI wind turbine summary.",
        discipline="Computer Science",
        permanent_project_id="26-PTC-BC-999",
        status=LifecycleStatusEnum.PENDING_VALIDATOR_ASSIGNMENT.value
    )
    db_session.add(proj)
    db_session.commit()

    # 1. Admin assigns val1
    assign_resp = client.post(
        "/api/validators/admin/assign",
        headers=admin_headers,
        json={"project_id": proj.id, "validator_user_id": val1.id}
    )
    assert assign_resp.status_code == 200
    assert assign_resp.json()["validator_user_id"] == val1.id

    db_session.refresh(proj)
    assert proj.status == LifecycleStatusEnum.PENDING_VALIDATOR_REVIEW.value
    assert proj.assigned_validator_id == val1.id

    # 2. Admin reassigns from val1 to val2 WITHOUT reason -> should fail 400
    fail_reassign = client.post(
        "/api/validators/admin/assign",
        headers=admin_headers,
        json={"project_id": proj.id, "validator_user_id": val2.id, "reason": ""}
    )
    assert fail_reassign.status_code == 400

    # 3. Admin reassigns with valid reason
    ok_reassign = client.post(
        "/api/validators/admin/assign",
        headers=admin_headers,
        json={
            "project_id": proj.id,
            "validator_user_id": val2.id,
            "reason": "Validator 1 on medical leave; shifting load to Validator 2"
        }
    )
    assert ok_reassign.status_code == 200
    assert ok_reassign.json()["validator_user_id"] == val2.id

    db_session.refresh(proj)
    assert proj.assigned_validator_id == val2.id

    # 4. Check assignment history
    hist_resp = client.get(f"/api/validators/projects/{proj.id}/assignment-history", headers=admin_headers)
    assert hist_resp.status_code == 200
    history = hist_resp.json()
    assert len(history) == 2
    # Newest assignment is active
    assert history[0]["is_active"] is True
    assert history[0]["validator_user_id"] == val2.id
    assert history[0]["reassignment_reason"] == "Validator 1 on medical leave; shifting load to Validator 2"
    # Old assignment is deactivated
    assert history[1]["is_active"] is False
    assert history[1]["validator_user_id"] == val1.id


def test_validator_review_approve_unlocks_development(client: TestClient, seeded_data: dict, db_session: Session):
    """Validator APPROVE transitions project to APPROVED_FOR_DEVELOPMENT and authorizes progress updates."""
    val1_headers = get_auth_headers(client, "validator1@polytechfest.in")
    hos_headers = get_auth_headers(client, "hos.cs@gpt01.ac.in")
    val1 = seeded_data["validator_1"]

    # Create project in PENDING_VALIDATOR_REVIEW assigned to val1
    proj = Project(
        edition_id=seeded_data["edition"].id,
        institution_id=seeded_data["inst_1"].id,
        department_id=seeded_data["dept_cs_1"].id,
        hos_user_id=seeded_data["hos_cs_1"].id,
        title="Biometric Attendance IoT",
        problem_statement="Problem statement describing edge sensor system.",
        proposed_solution="Proposed solution using edge biometrics.",
        objectives="Track attendance reliably.",
        abstract="Biometric summary.",
        discipline="Computer Science",
        permanent_project_id="26-PTC-BC-888",
        status=LifecycleStatusEnum.PENDING_VALIDATOR_REVIEW.value,
        assigned_validator_id=val1.id
    )
    db_session.add(proj)
    db_session.flush()

    assign = ProjectValidatorAssignment(
        project_id=proj.id,
        validator_user_id=val1.id,
        is_active=True
    )
    db_session.add(assign)
    db_session.commit()

    # Progress update before validator approval should fail (HTTP 400)
    pre_prog_resp = client.post(
        f"/api/projects/{proj.id}/progress",
        headers=hos_headers,
        json={
            "status_reported": LifecycleStatusEnum.UNDER_PROCESS.value,
            "progress_remarks": "Circuit board design completed."
        }
    )
    assert pre_prog_resp.status_code == 400

    # Validator approves
    review_resp = client.post(
        f"/api/validators/projects/{proj.id}/review",
        headers=val1_headers,
        json={"action": "APPROVE", "remarks": "Excellent technical scope and architecture."}
    )
    assert review_resp.status_code == 200
    assert review_resp.json()["status"] == LifecycleStatusEnum.APPROVED_FOR_DEVELOPMENT.value

    # Now HoS can submit weekly progress!
    post_prog_resp = client.post(
        f"/api/projects/{proj.id}/progress",
        headers=hos_headers,
        json={
            "status_reported": LifecycleStatusEnum.UNDER_PROCESS.value,
            "progress_remarks": "Circuit board design completed."
        }
    )
    assert post_prog_resp.status_code == 201


def test_validator_return_for_correction_routes_back_to_same_validator(client: TestClient, seeded_data: dict, db_session: Session):
    """
    Validator RETURN_FOR_CORRECTION sets returned_by_stage = 'VALIDATOR'.
    HoS resubmission MUST return to the SAME assigned validator without re-allocation.
    """
    val1_headers = get_auth_headers(client, "validator1@polytechfest.in")
    hos_headers = get_auth_headers(client, "hos.cs@gpt01.ac.in")
    val1 = seeded_data["validator_1"]

    # 1. HoS creates project via API so students & mentor are populated
    create_resp = client.post(
        "/api/projects",
        headers=hos_headers,
        json=make_valid_project_payload(title="Waste Segregation Machine")
    )
    assert create_resp.status_code == 201
    proj_id = create_resp.json()["id"]

    # HoS submits and Principal approves to allocate val1
    prin_headers = get_auth_headers(client, "principal@gpt01.ac.in")
    client.post(f"/api/projects/{proj_id}/submit", headers=hos_headers)
    client.post(
        f"/api/projects/{proj_id}/principal-review",
        headers=prin_headers,
        json={"action": "APPROVE", "remarks": "Principal approval"}
    )

    proj = db_session.query(Project).filter(Project.id == proj_id).first()
    assert proj.status == LifecycleStatusEnum.PENDING_VALIDATOR_REVIEW.value
    assert proj.assigned_validator_id == val1.id

    # 2. Validator returns for correction
    return_resp = client.post(
        f"/api/validators/projects/{proj.id}/review",
        headers=val1_headers,
        json={"action": "RETURN_FOR_CORRECTION", "remarks": "Please provide clearer circuit diagram."}
    )
    assert return_resp.status_code == 200
    assert return_resp.json()["status"] == LifecycleStatusEnum.RETURNED_FOR_CORRECTION.value

    # Verify DB tracking
    db_session.refresh(proj)
    assert proj.returned_by_stage == "VALIDATOR"
    assert proj.assigned_validator_id == val1.id

    # 3. HoS updates project and resubmits
    edit_resp = client.put(
        f"/api/projects/{proj.id}",
        headers=hos_headers,
        json={"title": "Waste Segregation Machine (Updated Circuit)"}
    )
    assert edit_resp.status_code == 200

    resubmit_resp = client.post(f"/api/projects/{proj.id}/submit", headers=hos_headers)
    assert resubmit_resp.status_code == 200

    # Resubmission must have gone directly to PENDING_VALIDATOR_REVIEW with the SAME validator
    assert resubmit_resp.json()["status"] == LifecycleStatusEnum.PENDING_VALIDATOR_REVIEW.value
    assert resubmit_resp.json()["assigned_validator_id"] == val1.id


def test_validator_reject_is_terminal(client: TestClient, seeded_data: dict, db_session: Session):
    """Validator REJECT sets REJECTED_BY_VALIDATOR terminal state."""
    val1_headers = get_auth_headers(client, "validator1@polytechfest.in")
    hos_headers = get_auth_headers(client, "hos.cs@gpt01.ac.in")
    val1 = seeded_data["validator_1"]

    proj = Project(
        edition_id=seeded_data["edition"].id,
        institution_id=seeded_data["inst_1"].id,
        department_id=seeded_data["dept_cs_1"].id,
        hos_user_id=seeded_data["hos_cs_1"].id,
        title="Plagiarized Project",
        problem_statement="Problem statement describing plagiarized project.",
        proposed_solution="Direct copy of existing commercial product.",
        objectives="None.",
        abstract="Plagiarism summary.",
        discipline="Computer Science",
        permanent_project_id="26-PTC-BC-666",
        status=LifecycleStatusEnum.PENDING_VALIDATOR_REVIEW.value,
        assigned_validator_id=val1.id
    )
    db_session.add(proj)
    db_session.flush()

    assign = ProjectValidatorAssignment(
        project_id=proj.id,
        validator_user_id=val1.id,
        is_active=True
    )
    db_session.add(assign)
    db_session.commit()

    # Reject
    reject_resp = client.post(
        f"/api/validators/projects/{proj.id}/review",
        headers=val1_headers,
        json={"action": "REJECT", "remarks": "Plagiarized from commercial kit; violation of guidelines."}
    )
    assert reject_resp.status_code == 200
    assert reject_resp.json()["status"] == LifecycleStatusEnum.REJECTED_BY_VALIDATOR.value

    # HoS cannot resubmit or modify
    sub_resp = client.post(f"/api/projects/{proj.id}/submit", headers=hos_headers)
    assert sub_resp.status_code == 400
