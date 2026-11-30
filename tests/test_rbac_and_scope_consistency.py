import pytest
from datetime import datetime, timezone, date
from fastapi.testclient import TestClient
from sqlalchemy.orm import Session

from app.core.security import RoleEnum, create_access_token
from app.models.user import User
from app.models.project import Project, LifecycleStatusEnum, StudentMember, Mentor
from app.models.event import Event, EventTypeEnum, EventRegistration
from app.models.evaluation import JuryAssignment
from app.models.validator import ProjectValidatorAssignment, ValidatorZone


def make_auth_headers(user: User) -> dict:
    token = create_access_token(data={"sub": str(user.id), "role": user.role})
    return {"Authorization": f"Bearer {token}"}


def make_valid_project_payload(inst_id: int, dept_id: int) -> dict:
    return {
        "title": "Smart Solar Monitoring System",
        "problem_statement": "Solar panels lose efficiency due to accumulated dust.",
        "proposed_solution": "Automated self-cleaning robotic sensor wiper unit.",
        "objectives": "Maintain optimal efficiency and report telemetry.",
        "abstract": "IoT-connected smart cleaning module for polytechnic roofs.",
        "discipline": "Electrical & Electronics",
        "institution_id": inst_id,
        "department_id": dept_id,
        "students": [
            {
                "full_name": "Arun Kumar",
                "enrollment_no": "26EE01",
                "semester": "5th Sem",
                "email": "arun.solar@test.ac.in",
                "phone": "9876543210",
                "sequence_order": 1,
            },
            {
                "full_name": "Deepa Shenoy",
                "enrollment_no": "26EE02",
                "semester": "5th Sem",
                "email": "deepa.solar@test.ac.in",
                "phone": "9876543211",
                "sequence_order": 2,
            },
            {
                "full_name": "Chetan Prabhu",
                "enrollment_no": "26EE03",
                "semester": "5th Sem",
                "email": "chetan.solar@test.ac.in",
                "phone": "9876543212",
                "sequence_order": 3,
            },
        ],
        "mentor": {
            "full_name": "Prof. Shridhar Bhat",
            "designation": "Selection Grade Lecturer",
            "department": "EEE",
            "email": "shridhar.bhat@test.ac.in",
            "phone": "9876543219",
        },
    }


# =============================================================================
# 1. Primary Roles Authentication & Authorized Endpoint Access
# =============================================================================

def test_all_eight_roles_authorized_access(client: TestClient, db_session: Session, seeded_data: dict):
    """Verify that every one of the 8 primary roles can access its designated endpoints."""
    # 1. SUPER_ADMIN
    sa_res = client.get("/api/admin/editions", headers=make_auth_headers(seeded_data["super_admin"]))
    assert sa_res.status_code == 200

    # 2. ADMIN
    adm_res = client.get("/api/admin/users", headers=make_auth_headers(seeded_data["admin"]))
    assert adm_res.status_code == 200

    # 3. STATE_DIRECTOR
    sd_res = client.get("/api/reports/statewide", headers=make_auth_headers(seeded_data["state_director"]))
    assert sd_res.status_code == 200

    # 4. HOS
    hos_res = client.get("/api/projects", headers=make_auth_headers(seeded_data["hos_cs_1"]))
    assert hos_res.status_code == 200

    # 5. PRINCIPAL
    prin_res = client.get("/api/projects", headers=make_auth_headers(seeded_data["principal_1"]))
    assert prin_res.status_code == 200

    # 6. ZONAL_PRINCIPAL
    zp_res = client.get("/api/events/registrations", headers=make_auth_headers(seeded_data["zonal_principal_bc"]))
    assert zp_res.status_code == 200

    # 7. VALIDATOR
    val_res = client.get("/api/validators/my-projects", headers=make_auth_headers(seeded_data["validator_1"]))
    assert val_res.status_code == 200

    # 8. JURY
    jury_res = client.get("/api/evaluations/assignments", headers=make_auth_headers(seeded_data["jury_user"]))
    assert jury_res.status_code == 200


def test_role_alias_jury_member_access(client: TestClient, db_session: Session, seeded_data: dict):
    """Verify that token containing legacy role alias 'JURY_MEMBER' is recognized as JURY."""
    token = create_access_token(data={"sub": str(seeded_data["jury_user"].id), "role": "JURY_MEMBER"})
    headers = {"Authorization": f"Bearer {token}"}

    res = client.get("/api/evaluations/assignments", headers=headers)
    assert res.status_code == 200


def test_unauthorized_routes_denied_for_roles(client: TestClient, seeded_data: dict):
    """Verify that roles are strictly rejected from endpoints outside their authorization."""
    # HoS cannot access admin user management
    assert client.get("/api/admin/users", headers=make_auth_headers(seeded_data["hos_cs_1"])).status_code == 403

    # Principal cannot access master academic editions
    assert client.get("/api/admin/editions", headers=make_auth_headers(seeded_data["principal_1"])).status_code == 403

    # Validator cannot create project drafts
    val_payload = make_valid_project_payload(seeded_data["inst_1"].id, seeded_data["dept_cs_1"].id)
    assert client.post("/api/projects", json=val_payload, headers=make_auth_headers(seeded_data["validator_1"])).status_code == 403

    # Jury cannot create master events
    evt_payload = {
        "edition_id": seeded_data["edition"].id,
        "zone_id": seeded_data["zone_bc"].id,
        "event_type": "ZONAL",
        "name": "Unauthorized Event",
        "event_date": "2026-11-20",
        "registration_opens_at": "2026-11-13T00:00:00Z",
        "registration_closes_at": "2026-11-18T23:59:59Z",
    }
    assert client.post("/api/admin/events", json=evt_payload, headers=make_auth_headers(seeded_data["jury_user"])).status_code == 403


# =============================================================================
# 2. Scope Isolation (Multi-Tenant Resource Scoping)
# =============================================================================

def test_hos_cross_institution_and_cross_department_isolation(client: TestClient, seeded_data: dict):
    """Verify that an HoS cannot access or edit projects from another department or institution."""
    # Create project by HoS CS 1
    create_res = client.post(
        "/api/projects",
        json=make_valid_project_payload(seeded_data["inst_1"].id, seeded_data["dept_cs_1"].id),
        headers=make_auth_headers(seeded_data["hos_cs_1"]),
    )
    assert create_res.status_code == 201
    proj_id = create_res.json()["id"]

    # HoS ME 1 (different department in same college) cannot view
    assert client.get(f"/api/projects/{proj_id}", headers=make_auth_headers(seeded_data["hos_me_1"])).status_code == 403

    # HoS CS 2 (different college) cannot view or update
    assert client.get(f"/api/projects/{proj_id}", headers=make_auth_headers(seeded_data["hos_cs_2"])).status_code == 403
    assert client.put(f"/api/projects/{proj_id}", json={"title": "Hacked Title"}, headers=make_auth_headers(seeded_data["hos_cs_2"])).status_code == 403


def test_principal_cross_institution_review_denied(client: TestClient, db_session: Session, seeded_data: dict):
    """Verify that a Principal cannot review or approve projects belonging to another Polytechnic."""
    # Project in Institution 2 (Visakhapatnam)
    proj2 = Project(
        edition_id=seeded_data["edition"].id,
        institution_id=seeded_data["inst_2"].id,
        department_id=seeded_data["dept_cs_2"].id,
        hos_user_id=seeded_data["hos_cs_2"].id,
        title="Visakhapatnam AI Project",
        problem_statement="Traffic congestion in Visakhapatnam city.",
        proposed_solution="Smart signals with vision sensors.",
        objectives="Optimize vehicle wait times.",
        abstract="Visakhapatnam smart city project.",
        discipline="Computer Science",
        status=LifecycleStatusEnum.UNDER_REVIEW.value,
    )
    db_session.add(proj2)
    db_session.commit()
    db_session.refresh(proj2)

    # Principal 1 (Vijayawada GPT01) attempts to approve Visakhapatnam project
    res = client.post(
        f"/api/projects/{proj2.id}/principal-review",
        json={"action": "APPROVE", "remarks": "Unauthorized cross-college approval"},
        headers=make_auth_headers(seeded_data["principal_1"]),
    )
    assert res.status_code == 403
    assert "Access denied: project belongs to another polytechnic" in res.json()["detail"]


def test_zonal_principal_cross_zone_isolation(client: TestClient, db_session: Session, seeded_data: dict):
    """Verify that Zonal Hosting Principal cannot access events or registrations outside their zone."""
    # Create Northern Zone Event
    event_nz = Event(
        edition_id=seeded_data["edition"].id,
        zone_id=seeded_data["zone_nz"].id,
        event_type=EventTypeEnum.ZONAL.value,
        name="Northern Zonal Techfest",
        event_date=date(2026, 11, 25),
        registration_opens_at=datetime(2026, 11, 18, 0, 0, 0, tzinfo=timezone.utc),
        registration_closes_at=datetime(2026, 11, 23, 23, 59, 59, tzinfo=timezone.utc),
        required_jury_count=2,
    )
    db_session.add(event_nz)
    db_session.commit()
    db_session.refresh(event_nz)

    # Zonal Principal BC attempts to assign jury to NZ event
    jury_assign_payload = {
        "event_id": event_nz.id,
        "jury_user_id": seeded_data["jury_user"].id,
        "project_id": 999,
    }
    res = client.post(
        "/api/evaluations/assignments",
        json=jury_assign_payload,
        headers=make_auth_headers(seeded_data["zonal_principal_bc"]),
    )
    assert res.status_code == 403
    assert "outside your assigned competition zone" in res.json()["detail"]


def test_validator_cross_project_isolation(client: TestClient, db_session: Session, seeded_data: dict):
    """Verify that a Validator can only access projects actively assigned to them."""
    # Create project assigned strictly to Validator 1
    proj = Project(
        edition_id=seeded_data["edition"].id,
        institution_id=seeded_data["inst_1"].id,
        department_id=seeded_data["dept_cs_1"].id,
        hos_user_id=seeded_data["hos_cs_1"].id,
        title="Validator Isolation Test Project",
        problem_statement="Test statement",
        proposed_solution="Test solution",
        objectives="Test objectives",
        abstract="Test abstract",
        discipline="Computer Science",
        status=LifecycleStatusEnum.PENDING_VALIDATOR_REVIEW.value,
        assigned_validator_id=seeded_data["validator_1"].id,
    )
    db_session.add(proj)
    db_session.flush()

    assign = ProjectValidatorAssignment(
        project_id=proj.id,
        validator_user_id=seeded_data["validator_1"].id,
        is_active=True,
    )
    db_session.add(assign)
    db_session.commit()
    db_session.refresh(proj)

    # Validator 1 can view
    assert client.get(f"/api/validators/projects/{proj.id}", headers=make_auth_headers(seeded_data["validator_1"])).status_code == 200

    # Validator 2 CANNOT view -> 403 Forbidden
    val2_res = client.get(f"/api/validators/projects/{proj.id}", headers=make_auth_headers(seeded_data["validator_2"]))
    assert val2_res.status_code == 403
    assert "not assigned to you" in val2_res.json()["detail"]

    # Validator 2 cannot query assignment history of this unassigned project
    val2_hist = client.get(f"/api/validators/projects/{proj.id}/assignment-history", headers=make_auth_headers(seeded_data["validator_2"]))
    assert val2_hist.status_code == 403


def test_jury_cross_evaluation_isolation(client: TestClient, db_session: Session, seeded_data: dict):
    """Verify that a Juror cannot view or score evaluations not assigned to them."""
    # Create second jury user
    jury2 = User(
        edition_id=seeded_data["edition"].id,
        email="jury2.second@polytechfest.in",
        full_name="Second Juror",
        role=RoleEnum.JURY.value,
        password_hash="fakehash",
        is_active=True,
    )
    db_session.add(jury2)

    # Create project and registration
    proj = Project(
        edition_id=seeded_data["edition"].id,
        institution_id=seeded_data["inst_1"].id,
        department_id=seeded_data["dept_cs_1"].id,
        hos_user_id=seeded_data["hos_cs_1"].id,
        title="Jury Test Project",
        problem_statement="Prob",
        proposed_solution="Sol",
        objectives="Obj",
        abstract="Abs",
        discipline="Computer Science",
        status=LifecycleStatusEnum.REGISTERED_FOR_ZONAL_EVENT.value,
    )
    db_session.add(proj)
    db_session.flush()

    reg = EventRegistration(
        event_id=seeded_data["event_bc"].id,
        project_id=proj.id,
        registered_by_user_id=seeded_data["hos_cs_1"].id,
        declaration_confirmed=True,
    )
    db_session.add(reg)
    db_session.flush()

    # Assignment for Jury 1
    assign1 = JuryAssignment(
        event_id=seeded_data["event_bc"].id,
        jury_user_id=seeded_data["jury_user"].id,
        project_id=proj.id,
    )
    db_session.add(assign1)
    db_session.commit()
    db_session.refresh(assign1)

    # Jury 1 can access assignment scoring pad
    j1_res = client.get(f"/api/evaluations/{assign1.id}", headers=make_auth_headers(seeded_data["jury_user"]))
    assert j1_res.status_code == 200

    # Jury 2 cannot access Jury 1's assignment
    j2_res = client.get(f"/api/evaluations/{assign1.id}", headers=make_auth_headers(jury2))
    assert j2_res.status_code == 403


# =============================================================================
# 3. Privilege Escalation Barriers
# =============================================================================

def test_user_cannot_change_own_role(client: TestClient, seeded_data: dict):
    """Verify that a user cannot self-escalate or modify their own role."""
    self_res = client.patch(
        f"/api/admin/users/{seeded_data['admin'].id}/role",
        json={"role": "SUPER_ADMIN"},
        headers=make_auth_headers(seeded_data["admin"]),
    )
    assert self_res.status_code == 403
    assert "Users cannot change their own role" in self_res.json()["detail"]


def test_user_cannot_deactivate_own_account(client: TestClient, seeded_data: dict):
    """Verify that an administrator cannot deactivate their own account."""
    self_res = client.patch(
        f"/api/admin/users/{seeded_data['admin'].id}/status",
        json={"is_active": False},
        headers=make_auth_headers(seeded_data["admin"]),
    )
    assert self_res.status_code == 403
    assert "Users cannot deactivate their own account" in self_res.json()["detail"]


def test_admin_cannot_create_or_promote_super_admin(client: TestClient, seeded_data: dict):
    """Verify that an Admin cannot create or promote any user to SUPER_ADMIN or STATE_DIRECTOR."""
    # Attempt 1: Create Super Admin
    create_sa = {
        "edition_id": seeded_data["edition"].id,
        "email": "rogue.superadmin@test.ac.in",
        "full_name": "Rogue SA",
        "role": "SUPER_ADMIN",
        "password": "Password2026!",
    }
    res1 = client.post("/api/admin/users", json=create_sa, headers=make_auth_headers(seeded_data["admin"]))
    assert res1.status_code == 403
    assert "Admins cannot create Super Admin or State Director accounts" in res1.json()["detail"]

    # Attempt 2: Create State Director
    create_sd = {
        "edition_id": seeded_data["edition"].id,
        "email": "rogue.director@test.ac.in",
        "full_name": "Rogue Director",
        "role": "STATE_DIRECTOR",
        "password": "Password2026!",
    }
    res2 = client.post("/api/admin/users", json=create_sd, headers=make_auth_headers(seeded_data["admin"]))
    assert res2.status_code == 403
    assert "Admins cannot create Super Admin or State Director accounts" in res2.json()["detail"]

    # Attempt 3: Promote HoS to Super Admin
    promote_res = client.patch(
        f"/api/admin/users/{seeded_data['hos_cs_1'].id}/role",
        json={"role": "SUPER_ADMIN"},
        headers=make_auth_headers(seeded_data["admin"]),
    )
    assert promote_res.status_code == 403
    assert "Admins cannot promote accounts to Super Admin or State Director" in promote_res.json()["detail"]


def test_admin_cannot_modify_super_admin_account(client: TestClient, seeded_data: dict):
    """Verify that an Admin cannot deactivate or reset passwords for a Super Admin."""
    sa_id = seeded_data["super_admin"].id

    # Status modification
    res_stat = client.patch(
        f"/api/admin/users/{sa_id}/status",
        json={"is_active": False},
        headers=make_auth_headers(seeded_data["admin"]),
    )
    assert res_stat.status_code == 403
    assert "Admins cannot modify Super Admin or State Director accounts" in res_stat.json()["detail"]

    # Password reset
    res_pwd = client.post(
        f"/api/admin/users/{sa_id}/reset-password",
        json={"new_password": "NewSecretPassword2026!"},
        headers=make_auth_headers(seeded_data["admin"]),
    )
    assert res_pwd.status_code == 403
    assert "Admins cannot reset passwords for Super Admin or State Director accounts" in res_pwd.json()["detail"]


def test_inactive_user_strictly_forbidden(client: TestClient, seeded_data: dict):
    """Verify that inactive accounts cannot perform operational queries or modifications."""
    inactive_headers = make_auth_headers(seeded_data["inactive_user"])

    # Project listing
    assert client.get("/api/projects", headers=inactive_headers).status_code == 403

    # Report viewing
    assert client.get("/api/reports/statewide", headers=inactive_headers).status_code == 403

    # Event registration listing
    assert client.get("/api/events/registrations", headers=inactive_headers).status_code == 403


# =============================================================================
# 4. Public Viewer Privacy Leak Prevention & Showcase Gating
# =============================================================================

def test_unapproved_projects_hidden_from_public_endpoints(client: TestClient, db_session: Session, seeded_data: dict):
    """
    Directive A1 / FRS §11:
    Public QR profiles and showcase directory must NEVER expose DRAFT, SUBMITTED,
    RETURNED_FOR_CORRECTION, or REJECTED projects. Only APPROVED projects are public.
    """
    # 1. Draft project with permanent ID assigned
    draft_p = Project(
        edition_id=seeded_data["edition"].id,
        institution_id=seeded_data["inst_1"].id,
        department_id=seeded_data["dept_cs_1"].id,
        hos_user_id=seeded_data["hos_cs_1"].id,
        title="Secret Draft Project",
        problem_statement="Problem Statement",
        proposed_solution="Proposed Solution",
        objectives="Objectives",
        abstract="Abstract",
        discipline="Computer Science",
        status=LifecycleStatusEnum.DRAFT.value,
        permanent_project_id="26-PTC-BC-DRAFT01",
    )
    db_session.add(draft_p)

    # 2. Submitted project
    submitted_p = Project(
        edition_id=seeded_data["edition"].id,
        institution_id=seeded_data["inst_1"].id,
        department_id=seeded_data["dept_cs_1"].id,
        hos_user_id=seeded_data["hos_cs_1"].id,
        title="Pending Submitted Project",
        problem_statement="Problem Statement",
        proposed_solution="Proposed Solution",
        objectives="Objectives",
        abstract="Abstract",
        discipline="Computer Science",
        status=LifecycleStatusEnum.SUBMITTED.value,
        permanent_project_id="26-PTC-BC-SUB01",
    )
    db_session.add(submitted_p)

    # 3. Returned for correction project
    returned_p = Project(
        edition_id=seeded_data["edition"].id,
        institution_id=seeded_data["inst_1"].id,
        department_id=seeded_data["dept_cs_1"].id,
        hos_user_id=seeded_data["hos_cs_1"].id,
        title="Returned Project",
        problem_statement="Problem Statement",
        proposed_solution="Proposed Solution",
        objectives="Objectives",
        abstract="Abstract",
        discipline="Computer Science",
        status=LifecycleStatusEnum.RETURNED_FOR_CORRECTION.value,
        permanent_project_id="26-PTC-BC-RET01",
    )
    db_session.add(returned_p)

    # 4. Rejected project
    rejected_p = Project(
        edition_id=seeded_data["edition"].id,
        institution_id=seeded_data["inst_1"].id,
        department_id=seeded_data["dept_cs_1"].id,
        hos_user_id=seeded_data["hos_cs_1"].id,
        title="Rejected Project",
        problem_statement="Problem Statement",
        proposed_solution="Proposed Solution",
        objectives="Objectives",
        abstract="Abstract",
        discipline="Computer Science",
        status=LifecycleStatusEnum.REJECTED_BY_VALIDATOR.value,
        permanent_project_id="26-PTC-BC-REJ01",
    )
    db_session.add(rejected_p)
    db_session.commit()

    # Public API route tests (unauthenticated)
    for perm_id in ["26-PTC-BC-DRAFT01", "26-PTC-BC-SUB01", "26-PTC-BC-RET01", "26-PTC-BC-REJ01"]:
        res_api = client.get(f"/api/public/projects/{perm_id}")
        assert res_api.status_code == 404, f"Unapproved project {perm_id} leaked via API!"

        # Public HTML page test (unauthenticated)
        res_html = client.get(f"/projects/{perm_id}")
        assert res_html.status_code == 404, f"Unapproved project {perm_id} leaked via HTML view!"

    # Showcase directory test: none of these unapproved projects must appear
    sc_res = client.get("/api/showcase")
    assert sc_res.status_code == 200
    sc_perm_ids = [item["permanent_project_id"] for item in sc_res.json()["projects"]]
    assert "26-PTC-BC-DRAFT01" not in sc_perm_ids
    assert "26-PTC-BC-SUB01" not in sc_perm_ids
    assert "26-PTC-BC-RET01" not in sc_perm_ids
    assert "26-PTC-BC-REJ01" not in sc_perm_ids


def test_public_project_view_strictly_omits_sensitive_pii(client: TestClient, db_session: Session, seeded_data: dict):
    """
    Verify that approved public project views omit phone numbers, email addresses,
    roll numbers, internal validator remarks, and raw jury marks.
    """
    # Create an approved project with sensitive student and mentor data
    proj = Project(
        edition_id=seeded_data["edition"].id,
        institution_id=seeded_data["inst_1"].id,
        department_id=seeded_data["dept_cs_1"].id,
        hos_user_id=seeded_data["hos_cs_1"].id,
        title="Smart Hydroponics Showcase",
        problem_statement="Water conservation in urban agriculture.",
        proposed_solution="Closed loop hydroponic sensing system.",
        objectives="Save 80% water.",
        abstract="Urban hydroponic module using ESP32 sensors.",
        discipline="Computer Science",
        status=LifecycleStatusEnum.APPROVED_FOR_DEVELOPMENT.value,
        permanent_project_id="26-PTC-BC-APPROVED99",
        validator_remarks="CONFIDENTIAL INTERNAL TECHNICAL REMARKS 12345",
    )
    db_session.add(proj)
    db_session.flush()

    s1 = StudentMember(
        project_id=proj.id,
        full_name="Pooja Hegde",
        enrollment_no="ROLL-SECRET-9988",
        email="pooja.secret@student.ac.in",
        phone="+91-9999988888",
        sequence_order=1,
    )
    s2 = StudentMember(
        project_id=proj.id,
        full_name="Rahul Dravid",
        enrollment_no="ROLL-SECRET-9989",
        email="rahul.secret@student.ac.in",
        phone="+91-9999988889",
        sequence_order=2,
    )
    s3 = StudentMember(
        project_id=proj.id,
        full_name="Anil Kumble",
        enrollment_no="ROLL-SECRET-9990",
        email="anil.secret@student.ac.in",
        phone="+91-9999988890",
        sequence_order=3,
    )
    m = Mentor(
        project_id=proj.id,
        full_name="Dr. Harish Salve",
        designation="Head of Research",
        department="Computer Science",
        email="harish.mentor@faculty.ac.in",
        phone="+91-9888877777",
    )
    db_session.add_all([s1, s2, s3, m])
    db_session.commit()

    # 1. API route response
    res = client.get("/api/public/projects/26-PTC-BC-APPROVED99")
    assert res.status_code == 200
    raw_json_text = res.text

    # Student and mentor full names are allowed (DEC-006)
    data = res.json()
    assert "Pooja Hegde" in data["student_names"]
    assert "Rahul Dravid" in data["student_names"]
    assert "Anil Kumble" in data["student_names"]
    assert data["mentor_name"] == "Dr. Harish Salve"

    # Strict Zero-Exposure Assertions on API payload:
    assert "ROLL-SECRET-9988" not in raw_json_text
    assert "pooja.secret@student.ac.in" not in raw_json_text
    assert "+91-9999988888" not in raw_json_text
    assert "harish.mentor@faculty.ac.in" not in raw_json_text
    assert "+91-9888877777" not in raw_json_text
    assert "CONFIDENTIAL INTERNAL TECHNICAL REMARKS 12345" not in raw_json_text


# =============================================================================
# 5. Terminal Rejection & Lifecycle Invariants (Directives A2, A3, A4)
# =============================================================================

def test_rejected_project_is_strictly_terminal(client: TestClient, db_session: Session, seeded_data: dict):
    """
    Directive A3:
    Rejection is terminal in the normal competition workflow.
    A rejected project cannot be edited, cannot be resubmitted, and cannot register for events.
    """
    hos = seeded_data["hos_cs_1"]
    hos_headers = make_auth_headers(hos)

    rej_p = Project(
        edition_id=seeded_data["edition"].id,
        institution_id=seeded_data["inst_1"].id,
        department_id=seeded_data["dept_cs_1"].id,
        hos_user_id=hos.id,
        title="Terminally Rejected Project",
        problem_statement="Problem Statement",
        proposed_solution="Proposed Solution",
        objectives="Objectives",
        abstract="Abstract",
        discipline="Computer Science",
        status=LifecycleStatusEnum.REJECTED_BY_VALIDATOR.value,
        permanent_project_id="26-PTC-BC-TERM01",
    )
    db_session.add(rej_p)
    db_session.commit()
    db_session.refresh(rej_p)

    # 1. Edit attempt must be rejected (400)
    edit_res = client.put(
        f"/api/projects/{rej_p.id}",
        json={"title": "Attempting to Modify Rejected Title"},
        headers=hos_headers,
    )
    assert edit_res.status_code == 400
    assert "cannot be edited" in edit_res.json()["detail"]

    # 2. Resubmission attempt must be rejected (400)
    sub_res = client.post(
        f"/api/projects/{rej_p.id}/submit",
        headers=hos_headers,
    )
    assert sub_res.status_code == 400
    assert "Cannot submit project in status 'Rejected by Validator'" in sub_res.json()["detail"]

    # 3. Weekly progress update attempt must be rejected (400)
    prog_res = client.post(
        f"/api/projects/{rej_p.id}/progress",
        json={"status_reported": "Prototype in Progress", "progress_remarks": "Trying to update rejected"},
        headers=hos_headers,
    )
    assert prog_res.status_code == 400
    assert "Cannot submit progress update for project in 'Rejected by Validator' status" in prog_res.json()["detail"]


# =============================================================================
# 6. Principal Decoupling & View-Only Restrictions (Directive A5)
# =============================================================================

def test_principal_cannot_perform_validator_actions(client: TestClient, db_session: Session, seeded_data: dict):
    """
    Directive A5:
    Principal review dashboard is view-only by default.
    Principals cannot make validation decisions (APPROVE/RETURN/REJECT) on Validator review endpoints.
    """
    prin = seeded_data["principal_1"]
    prin_headers = make_auth_headers(prin)

    # Attempt to submit review on validator review endpoint
    res = client.post(
        "/api/validators/projects/1/review",
        json={"action": "APPROVE", "remarks": "Principal attempting validator review"},
        headers=prin_headers,
    )
    assert res.status_code == 403


def test_principal_cannot_create_or_submit_projects(client: TestClient, seeded_data: dict):
    """
    Verify Principal cannot create project drafts or submit projects (reserved for HoS).
    """
    prin_headers = make_auth_headers(seeded_data["principal_1"])

    # 1. Attempt project creation
    create_res = client.post(
        "/api/projects",
        json=make_valid_project_payload(seeded_data["inst_1"].id, seeded_data["dept_cs_1"].id),
        headers=prin_headers,
    )
    assert create_res.status_code == 403

    # 2. Attempt project submission
    sub_res = client.post(
        "/api/projects/1/submit",
        headers=prin_headers,
    )
    assert sub_res.status_code == 403


# =============================================================================
# 7. Unauthenticated Access Protection
# =============================================================================

def test_unauthenticated_requests_return_401(client: TestClient):
    """Verify that requests without authorization tokens return HTTP 401."""
    assert client.get("/api/projects").status_code == 401
    assert client.get("/api/admin/users").status_code == 401
    assert client.get("/api/validators/my-projects").status_code == 401
    assert client.get("/api/evaluations/assignments").status_code == 401
    assert client.get("/api/reports/statewide").status_code == 401
    assert client.get("/api/events/registrations").status_code == 401


# =============================================================================
# 8. Step 2.2 Final Acceptance Gap Tests
# =============================================================================

def test_principal_cannot_reject_proposals(client: TestClient, db_session: Session, seeded_data: dict):
    """
    Directive A2 & A3:
    Rejection is an exclusive Validator authority.
    Principals cannot reject project proposals under any circumstances (HTTP 403 Forbidden).
    """
    hos = seeded_data["hos_cs_1"]
    prin = seeded_data["principal_1"]

    # 1. HoS creates & submits project
    create_res = client.post(
        "/api/projects",
        json=make_valid_project_payload(seeded_data["inst_1"].id, seeded_data["dept_cs_1"].id),
        headers=make_auth_headers(hos),
    )
    assert create_res.status_code == 201
    proj_id = create_res.json()["id"]

    sub_res = client.post(f"/api/projects/{proj_id}/submit", headers=make_auth_headers(hos))
    assert sub_res.status_code == 200

    # 2. Principal attempts to REJECT proposal
    reject_res = client.post(
        f"/api/projects/{proj_id}/principal-review",
        json={"action": "REJECT", "remarks": "Principal attempting unauthorized rejection"},
        headers=make_auth_headers(prin),
    )
    assert reject_res.status_code == 403
    assert "Principals cannot reject project proposals" in reject_res.json()["detail"]


def test_principal_review_disabled_when_view_only_policy_active(client: TestClient, db_session: Session, seeded_data: dict):
    """
    Directive A5:
    When REQUIRE_PRINCIPAL_APPROVAL is False (view-only mode),
    POST /api/projects/{id}/principal-review is disabled and returns HTTP 403 Forbidden.
    """
    from app.core.config import settings

    hos = seeded_data["hos_cs_1"]
    prin = seeded_data["principal_1"]

    # Create & submit project
    create_res = client.post(
        "/api/projects",
        json=make_valid_project_payload(seeded_data["inst_1"].id, seeded_data["dept_cs_1"].id),
        headers=make_auth_headers(hos),
    )
    proj_id = create_res.json()["id"]
    client.post(f"/api/projects/{proj_id}/submit", headers=make_auth_headers(hos))

    # Temporarily set REQUIRE_PRINCIPAL_APPROVAL to False to test Directive A5 view-only mode
    original_val = settings.REQUIRE_PRINCIPAL_APPROVAL
    try:
        settings.REQUIRE_PRINCIPAL_APPROVAL = False
        res = client.post(
            f"/api/projects/{proj_id}/principal-review",
            json={"action": "APPROVE", "remarks": "Attempting approval in view-only mode"},
            headers=make_auth_headers(prin),
        )
        assert res.status_code == 403
        assert "view-only under Directive A5" in res.json()["detail"]
    finally:
        settings.REQUIRE_PRINCIPAL_APPROVAL = original_val


def test_state_director_read_only_and_co_signing_isolation(client: TestClient, db_session: Session, seeded_data: dict):
    """
    Reconciled State Director Isolation:
    - State Director has statewide analytical report access (GET /api/reports/statewide).
    - State Director CANNOT create projects (POST /api/projects -> 403).
    - State Director CANNOT submit projects (POST /api/projects/{id}/submit -> 403).
    - State Director CANNOT perform Principal reviews (POST /api/projects/{id}/principal-review -> 403).
    - State Director CANNOT perform Validator reviews (POST /api/validators/projects/{id}/review -> 403).
    """
    sd_headers = make_auth_headers(seeded_data["state_director"])

    # 1. Statewide reports permitted
    report_res = client.get("/api/reports/statewide", headers=sd_headers)
    assert report_res.status_code == 200

    # 2. Project creation forbidden
    create_res = client.post(
        "/api/projects",
        json=make_valid_project_payload(seeded_data["inst_1"].id, seeded_data["dept_cs_1"].id),
        headers=sd_headers,
    )
    assert create_res.status_code == 403

    # 3. Project submission forbidden
    sub_res = client.post("/api/projects/1/submit", headers=sd_headers)
    assert sub_res.status_code == 403

    # 4. Principal review forbidden
    prin_res = client.post(
        "/api/projects/1/principal-review",
        json={"action": "APPROVE", "remarks": "Director review"},
        headers=sd_headers,
    )
    assert prin_res.status_code == 403

    # 5. Validator review forbidden
    val_res = client.post(
        "/api/validators/projects/1/review",
        json={"action": "APPROVE", "remarks": "Director validator review"},
        headers=sd_headers,
    )
    assert val_res.status_code == 403


def test_directive_a5_unconditionally_denies_principal_state_changes_with_both_require_approval_settings(
    client: TestClient, db_session: Session, seeded_data: dict
):
    """
    Step 2.3 Acceptance Regression Test:
    Enforces Directive A5 unconditionally:
    - Regardless of REQUIRE_PRINCIPAL_APPROVAL (True or False), under Directive A5 policy
      (ENFORCE_DIRECTIVE_A5 = True), all state-changing Principal review attempts are denied:
        * APPROVE -> 403 Forbidden
        * RETURN_FOR_CORRECTION -> 403 Forbidden
        * REJECT -> 403 Forbidden
    - Preserves Principal's institutional view-only dashboard (GET /api/projects/{id} -> 200).
    - Verifies that Validator review decisions continue to work correctly.
    """
    from app.core.config import settings

    hos = seeded_data["hos_cs_1"]
    prin = seeded_data["principal_1"]
    val = seeded_data["validator_1"]

    orig_a5 = settings.ENFORCE_DIRECTIVE_A5
    orig_req = settings.REQUIRE_PRINCIPAL_APPROVAL

    try:
        settings.ENFORCE_DIRECTIVE_A5 = True

        for req_setting in [True, False]:
            settings.REQUIRE_PRINCIPAL_APPROVAL = req_setting

            # 1. HoS creates proposal
            create_res = client.post(
                "/api/projects",
                json=make_valid_project_payload(seeded_data["inst_1"].id, seeded_data["dept_cs_1"].id),
                headers=make_auth_headers(hos),
            )
            assert create_res.status_code == 201
            proj_id = create_res.json()["id"]

            # 2. HoS submits proposal
            sub_res = client.post(f"/api/projects/{proj_id}/submit", headers=make_auth_headers(hos))
            assert sub_res.status_code == 200

            # 3. Principal APPROVAL attempt -> DENIED (403)
            appr_res = client.post(
                f"/api/projects/{proj_id}/principal-review",
                json={"action": "APPROVE", "remarks": "Attempting approval under Directive A5"},
                headers=make_auth_headers(prin),
            )
            assert appr_res.status_code == 403
            assert "view-only under Directive A5" in appr_res.json()["detail"]

            # 4. Principal RETURN FOR CORRECTION attempt -> DENIED (403)
            ret_res = client.post(
                f"/api/projects/{proj_id}/principal-review",
                json={"action": "RETURN_FOR_CORRECTION", "remarks": "Attempting return under Directive A5"},
                headers=make_auth_headers(prin),
            )
            assert ret_res.status_code == 403
            assert "view-only under Directive A5" in ret_res.json()["detail"]

            # 5. Principal REJECTION attempt -> DENIED (403)
            rej_res = client.post(
                f"/api/projects/{proj_id}/principal-review",
                json={"action": "REJECT", "remarks": "Attempting rejection under Directive A5"},
                headers=make_auth_headers(prin),
            )
            assert rej_res.status_code == 403

            # 6. Institutional View-Only Access Preserved for Principal
            view_res = client.get(f"/api/projects/{proj_id}", headers=make_auth_headers(prin))
            assert view_res.status_code == 200
            assert view_res.json()["id"] == proj_id

        # 7. Verify Validator decisions continue to work
        # Temporarily enable legacy path to allocate validator to a project for validation test
        settings.ENFORCE_DIRECTIVE_A5 = False
        settings.REQUIRE_PRINCIPAL_APPROVAL = True

        create_res2 = client.post(
            "/api/projects",
            json=make_valid_project_payload(seeded_data["inst_1"].id, seeded_data["dept_cs_1"].id),
            headers=make_auth_headers(hos),
        )
        p2_id = create_res2.json()["id"]
        client.post(f"/api/projects/{p2_id}/submit", headers=make_auth_headers(hos))
        client.post(
            f"/api/projects/{p2_id}/principal-review",
            json={"action": "APPROVE", "remarks": "Allocating to validator"},
            headers=make_auth_headers(prin),
        )

        # Re-enable Directive A5 to verify Validator can still decide under Directive A5
        settings.ENFORCE_DIRECTIVE_A5 = True
        val_res = client.post(
            f"/api/validators/projects/{p2_id}/review",
            json={"action": "APPROVE", "remarks": "Validator technical review approved"},
            headers=make_auth_headers(val),
        )
        assert val_res.status_code == 200
        assert val_res.json()["status"] == LifecycleStatusEnum.APPROVED_FOR_DEVELOPMENT.value

    finally:
        settings.ENFORCE_DIRECTIVE_A5 = orig_a5
        settings.REQUIRE_PRINCIPAL_APPROVAL = orig_req


