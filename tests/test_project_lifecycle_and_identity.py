import pytest
import os
import re
from fastapi.testclient import TestClient
from sqlalchemy.orm import Session

from app.core.security import RoleEnum, create_access_token
from app.models.project import Project, StudentMember, Mentor, LifecycleStatusEnum
from app.models.audit import AuditLog


def make_valid_project_payload(title="Smart Agri IoT Node", student_count=3):
    students = [
        {
            "full_name": f"Student {i}",
            "enrollment_no": f"26CS0{i}",
            "semester": "6th Sem",
            "email": f"student{i}@poly.edu",
            "phone": f"+91 900000000{i}",
            "sequence_order": i
        }
        for i in range(1, student_count + 1)
    ]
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
        "students": students
    }


def test_hos_create_draft_project_valid(client: TestClient, db_session: Session, seeded_data: dict):
    """Verify HoS can create a valid draft project with 3 students and 1 mentor."""
    hos = seeded_data["hos_cs_1"]
    token = create_access_token(data={"sub": str(hos.id), "role": RoleEnum.HOS.value})
    headers = {"Authorization": f"Bearer {token}"}

    payload = make_valid_project_payload(title="Automated Drone Crop Sprayer", student_count=3)
    res = client.post("/api/projects", json=payload, headers=headers)
    assert res.status_code == 201
    data = res.json()

    assert data["title"] == "Automated Drone Crop Sprayer"
    assert data["status"] == "Draft"
    assert data["permanent_project_id"] is None
    assert len(data["students"]) == 3
    assert data["mentor"]["full_name"] == "Prof. S. R. Kulkarni"

    # Verify database persistence
    proj = db_session.query(Project).filter(Project.id == data["id"]).first()
    assert proj is not None
    assert proj.institution_id == hos.institution_id
    assert proj.department_id == hos.department_id
    assert proj.hos_user_id == hos.id

    # Verify audit log
    audit = db_session.query(AuditLog).filter(
        AuditLog.action == "PROJECT_CREATED",
        AuditLog.target_record_id == proj.id
    ).first()
    assert audit is not None


def test_team_composition_bounds(client: TestClient, seeded_data: dict):
    """Verify strict team bounds: minimum 3 and maximum 5 students."""
    hos = seeded_data["hos_cs_1"]
    token = create_access_token(data={"sub": str(hos.id), "role": RoleEnum.HOS.value})
    headers = {"Authorization": f"Bearer {token}"}

    # 1. Under-minimum (2 students) -> MUST FAIL (422 or 400)
    under_payload = make_valid_project_payload(title="Under Minimum Team", student_count=2)
    res_under = client.post("/api/projects", json=under_payload, headers=headers)
    assert res_under.status_code in [400, 422]

    # 2. Over-maximum (6 students) -> MUST FAIL (422 or 400)
    over_payload = make_valid_project_payload(title="Over Maximum Team", student_count=6)
    res_over = client.post("/api/projects", json=over_payload, headers=headers)
    assert res_over.status_code in [400, 422]

    # 3. Exactly 4 students -> MUST SUCCEED (201)
    valid_4 = make_valid_project_payload(title="Four Students Team", student_count=4)
    res_4 = client.post("/api/projects", json=valid_4, headers=headers)
    assert res_4.status_code == 201

    # 4. Exactly 5 students -> MUST SUCCEED (201)
    valid_5 = make_valid_project_payload(title="Five Students Team", student_count=5)
    res_5 = client.post("/api/projects", json=valid_5, headers=headers)
    assert res_5.status_code == 201


def test_zero_student_accounts_invariant(client: TestClient, db_session: Session, seeded_data: dict):
    """Verify student team members do not possess user login accounts."""
    hos = seeded_data["hos_cs_1"]
    token = create_access_token(data={"sub": str(hos.id), "role": RoleEnum.HOS.value})
    headers = {"Authorization": f"Bearer {token}"}

    payload = make_valid_project_payload(title="Zero Account Check Project", student_count=3)
    res = client.post("/api/projects", json=payload, headers=headers)
    assert res.status_code == 201
    data = res.json()

    # Query student records
    students = db_session.query(StudentMember).filter(StudentMember.project_id == data["id"]).all()
    assert len(students) == 3

    # Attempting to authenticate as a student must fail with 401
    login_attempt = client.post(
        "/api/auth/login",
        json={"email": "student1@poly.edu", "password": "Password123!"}
    )
    assert login_attempt.status_code == 401


def test_hos_submission_and_principal_approval_workflow(client: TestClient, db_session: Session, seeded_data: dict):
    """
    Verify complete lifecycle:
    Draft -> Submit -> Under Review -> Principal Approve -> Permanent ID & QR generated -> Approved for Development
    """
    hos = seeded_data["hos_cs_1"]
    principal = seeded_data["principal_1"]

    hos_token = create_access_token(data={"sub": str(hos.id), "role": RoleEnum.HOS.value})
    prin_token = create_access_token(data={"sub": str(principal.id), "role": RoleEnum.PRINCIPAL.value})

    # 1. HoS creates Draft
    payload = make_valid_project_payload(title="Smart Healthcare Wearable", student_count=3)
    res = client.post("/api/projects", json=payload, headers={"Authorization": f"Bearer {hos_token}"})
    assert res.status_code == 201
    project_id = res.json()["id"]

    # 2. HoS submits project for review
    sub_res = client.post(f"/api/projects/{project_id}/submit", headers={"Authorization": f"Bearer {hos_token}"})
    assert sub_res.status_code == 200
    assert sub_res.json()["status"] == "Under Review"
    assert sub_res.json()["submitted_at"] is not None

    # HoS cannot edit while Under Review
    edit_res = client.put(
        f"/api/projects/{project_id}",
        json={"title": "Unauthorized Title Edit"},
        headers={"Authorization": f"Bearer {hos_token}"}
    )
    assert edit_res.status_code == 400

    # 3. Principal approves project (DEC-01 Gate: Generates Permanent ID & QR, transitions to Validator review)
    appr_res = client.post(
        f"/api/projects/{project_id}/principal-review",
        json={"action": "APPROVE", "remarks": "Excellent initiative for healthcare automation. Approved."},
        headers={"Authorization": f"Bearer {prin_token}"}
    )
    assert appr_res.status_code == 200
    approved_data = appr_res.json()

    assert approved_data["status"] == LifecycleStatusEnum.PENDING_VALIDATOR_REVIEW.value
    assert approved_data["principal_approved_at"] is not None
    assert approved_data["principal_remarks"] == "Excellent initiative for healthcare automation. Approved."

    # Step 1 Addition: Validator Technical Review (Required before Approved for Development)
    val_token = create_access_token(data={"sub": str(seeded_data["validator_1"].id), "role": RoleEnum.VALIDATOR.value})
    val_res = client.post(
        f"/api/validators/projects/{project_id}/review",
        json={"action": "APPROVE", "remarks": "Technical specifications and scope verified."},
        headers={"Authorization": f"Bearer {val_token}"}
    )
    assert val_res.status_code == 200
    assert val_res.json()["status"] == LifecycleStatusEnum.APPROVED_FOR_DEVELOPMENT.value

    # 4. Verify Permanent Project ID format: 26-PTC-[ZONE]-[SEQ]
    perm_id = approved_data["permanent_project_id"]
    assert perm_id is not None
    assert re.match(r"^26-PTC-BC-\d{3}$", perm_id)

    # 5. Verify QR Code generation
    qr_url = approved_data["qr_code_url"]
    assert qr_url is not None
    assert qr_url.endswith(f"{perm_id}.png")

    # Confirm QR file exists on disk
    qr_disk_path = os.path.join(os.getcwd(), qr_url.lstrip("/"))
    assert os.path.exists(qr_disk_path)


def test_principal_return_for_correction_and_resubmission(client: TestClient, db_session: Session, seeded_data: dict):
    """
    Verify return loop:
    Submit -> Principal Return (requires remarks) -> HoS edits -> HoS resubmits -> Principal Approves
    """
    hos = seeded_data["hos_cs_1"]
    principal = seeded_data["principal_1"]

    hos_token = create_access_token(data={"sub": str(hos.id), "role": RoleEnum.HOS.value})
    prin_token = create_access_token(data={"sub": str(principal.id), "role": RoleEnum.PRINCIPAL.value})

    # Create & submit
    payload = make_valid_project_payload(title="Solar Tracking Array", student_count=3)
    p_res = client.post("/api/projects", json=payload, headers={"Authorization": f"Bearer {hos_token}"})
    project_id = p_res.json()["id"]

    client.post(f"/api/projects/{project_id}/submit", headers={"Authorization": f"Bearer {hos_token}"})

    # Return without remarks must fail (400 or 422)
    bad_ret = client.post(
        f"/api/projects/{project_id}/principal-review",
        json={"action": "RETURN_FOR_CORRECTION", "remarks": ""},
        headers={"Authorization": f"Bearer {prin_token}"}
    )
    assert bad_ret.status_code in [400, 422]

    # Return with mandatory remarks
    ret_res = client.post(
        f"/api/projects/{project_id}/principal-review",
        json={"action": "RETURN_FOR_CORRECTION", "remarks": "Please provide clearer objectives and component list."},
        headers={"Authorization": f"Bearer {prin_token}"}
    )
    assert ret_res.status_code == 200
    assert ret_res.json()["status"] == "Returned for Correction"

    # HoS edits returned project
    edit_res = client.put(
        f"/api/projects/{project_id}",
        json={"title": "Solar Tracking Array with Dual Axis Servos"},
        headers={"Authorization": f"Bearer {hos_token}"}
    )
    assert edit_res.status_code == 200
    assert edit_res.json()["title"] == "Solar Tracking Array with Dual Axis Servos"

    # HoS resubmits
    resub_res = client.post(f"/api/projects/{project_id}/submit", headers={"Authorization": f"Bearer {hos_token}"})
    assert resub_res.status_code == 200
    assert resub_res.json()["status"] == "Under Review"

    # Principal approves after correction -> generates ID and routes to Validator review
    final_appr = client.post(
        f"/api/projects/{project_id}/principal-review",
        json={"action": "APPROVE", "remarks": "Corrections verified."},
        headers={"Authorization": f"Bearer {prin_token}"}
    )
    assert final_appr.status_code == 200
    assert final_appr.json()["status"] == LifecycleStatusEnum.PENDING_VALIDATOR_REVIEW.value

    # Validator approves after Principal approval
    val_token = create_access_token(data={"sub": str(seeded_data["validator_1"].id), "role": RoleEnum.VALIDATOR.value})
    val_res = client.post(
        f"/api/validators/projects/{project_id}/review",
        json={"action": "APPROVE", "remarks": "Technical corrections verified."},
        headers={"Authorization": f"Bearer {val_token}"}
    )
    assert val_res.status_code == 200
    assert val_res.json()["status"] == LifecycleStatusEnum.APPROVED_FOR_DEVELOPMENT.value


def test_authorization_boundaries_cross_scope(client: TestClient, seeded_data: dict):
    """Verify cross-institution and cross-department unauthorized access is rejected."""
    hos_cs_1 = seeded_data["hos_cs_1"]  # GPT01 Computer
    hos_me_1 = seeded_data["hos_me_1"]  # GPT01 Mechanical
    principal_1 = seeded_data["principal_1"]  # GPT01 Principal
    hos_cs_2 = seeded_data["hos_cs_2"]  # GPT02 Computer

    token_hos1 = create_access_token(data={"sub": str(hos_cs_1.id), "role": RoleEnum.HOS.value})
    token_hos_me = create_access_token(data={"sub": str(hos_me_1.id), "role": RoleEnum.HOS.value})
    token_hos2 = create_access_token(data={"sub": str(hos_cs_2.id), "role": RoleEnum.HOS.value})

    # Create project by HoS CS GPT01
    payload = make_valid_project_payload(title="CS Dept Boundary Project", student_count=3)
    p_res = client.post("/api/projects", json=payload, headers={"Authorization": f"Bearer {token_hos1}"})
    project_id = p_res.json()["id"]

    # HoS ME from same polytechnic cannot view or edit
    view_me = client.get(f"/api/projects/{project_id}", headers={"Authorization": f"Bearer {token_hos_me}"})
    assert view_me.status_code == 403

    edit_me = client.put(f"/api/projects/{project_id}", json={"title": "Hacked"}, headers={"Authorization": f"Bearer {token_hos_me}"})
    assert edit_me.status_code == 403

    # HoS from another polytechnic cannot view or edit
    view_h2 = client.get(f"/api/projects/{project_id}", headers={"Authorization": f"Bearer {token_hos2}"})
    assert view_h2.status_code == 403

    # Submit project
    client.post(f"/api/projects/{project_id}/submit", headers={"Authorization": f"Bearer {token_hos1}"})

    # Create a Principal from another polytechnic (GPT02)
    token_prin2 = create_access_token(data={"sub": "999", "role": RoleEnum.PRINCIPAL.value})
    # If unmapped or different polytechnic, review fails with 403 or 404
    review_cross = client.post(
        f"/api/projects/{project_id}/principal-review",
        json={"action": "APPROVE"},
        headers={"Authorization": f"Bearer {token_hos2}"}  # HoS cannot perform principal review
    )
    assert review_cross.status_code == 403


def test_public_project_privacy_allowlist(client: TestClient, seeded_data: dict):
    """
    Verify strict zero-exposure of student/mentor contact information and internal remarks on public pages.
    """
    hos = seeded_data["hos_cs_1"]
    principal = seeded_data["principal_1"]

    hos_token = create_access_token(data={"sub": str(hos.id), "role": RoleEnum.HOS.value})
    prin_token = create_access_token(data={"sub": str(principal.id), "role": RoleEnum.PRINCIPAL.value})

    # Create, submit, approve
    payload = make_valid_project_payload(title="Privacy Filtered Public Project", student_count=3)
    p_res = client.post("/api/projects", json=payload, headers={"Authorization": f"Bearer {hos_token}"})
    project_id = p_res.json()["id"]

    client.post(f"/api/projects/{project_id}/submit", headers={"Authorization": f"Bearer {hos_token}"})
    appr_res = client.post(
        f"/api/projects/{project_id}/principal-review",
        json={"action": "APPROVE", "remarks": "CONFIDENTIAL INTERNAL PRINCIPAL REMARKS"},
        headers={"Authorization": f"Bearer {prin_token}"}
    )
    perm_id = appr_res.json()["permanent_project_id"]

    # Validator approval completes mandatory technical validation (Directive A1)
    val_token = create_access_token(data={"sub": str(seeded_data["validator_1"].id), "role": RoleEnum.VALIDATOR.value})
    val_res = client.post(
        f"/api/validators/projects/{project_id}/review",
        json={"action": "APPROVE", "remarks": "Technical specifications verified."},
        headers={"Authorization": f"Bearer {val_token}"}
    )
    assert val_res.status_code == 200

    # 1. Public JSON API check: NO AUTHENTICATION REQUIRED
    pub_res = client.get(f"/api/public/projects/{perm_id}")
    assert pub_res.status_code == 200
    pub_data = pub_res.json()

    # Allowed public fields
    assert pub_data["title"] == "Privacy Filtered Public Project"
    assert pub_data["permanent_project_id"] == perm_id
    assert pub_data["institution_name"] == "Govt Polytechnic Vijayawada"
    assert pub_data["department_name"] == "Computer Science & Eng"
    assert len(pub_data["student_names"]) == 3
    assert pub_data["mentor_name"] == "Prof. S. R. Kulkarni"

    # STRICT ZERO-EXPOSURE INVARIANTS:
    # Convert whole response to string and assert private keywords do not exist anywhere in payload
    pub_text = pub_res.text
    assert "student1@poly.edu" not in pub_text
    assert "kulkarni@poly.edu" not in pub_text
    assert "+91 9000000001" not in pub_text
    assert "+91 98450 11223" not in pub_text
    assert "CONFIDENTIAL INTERNAL PRINCIPAL REMARKS" not in pub_text

    # 2. Public HTML Web Page check: NO AUTHENTICATION REQUIRED
    html_res = client.get(f"/projects/{perm_id}")
    assert html_res.status_code == 200
    html_content = html_res.text
    assert perm_id in html_content
    assert "Privacy Filtered Public Project" in html_content
    assert "Student 1" in html_content
    assert "student1@poly.edu" not in html_content
    assert "+91 9000000001" not in html_content
    assert "CONFIDENTIAL INTERNAL PRINCIPAL REMARKS" not in html_content
