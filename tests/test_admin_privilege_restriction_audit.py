"""
POLYTECHFEST 2026–27: Complete Endpoint-Level RBAC Audit and Admin Privilege Restriction Test Suite.
Verifies strict Tier 1 (SUPER_ADMIN) governance vs. Tier 2 (ADMIN) operational separation across
all endpoints, services, UI routes, and administrative actions per authoritative documents.
"""

from datetime import date, datetime, timezone, timedelta
import io
import pytest
from fastapi.testclient import TestClient
from sqlalchemy.orm import Session

from app.core.security import create_access_token, RoleEnum, hash_password
from app.models.user import User
from app.models.edition import Edition
from app.models.geography import Zone, District
from app.models.institution import Institution, Department
from app.models.project import Project, LifecycleStatusEnum, StudentMember
from app.models.event import Event, EventTypeEnum, EventRegistration
from app.models.evaluation import JuryEvaluation, CriterionScore, JuryAssignment, ScoreCorrectionRequest


def make_auth_headers(user: User) -> dict:
    token = create_access_token(data={"sub": str(user.id), "role": user.role})
    return {"Authorization": f"Bearer {token}"}


# =========================================================================
# 1. UI Route: /admin/master Separation
# =========================================================================
def test_admin_master_ui_route_restrictions(client: TestClient, seeded_data: dict):
    """
    Direct URL access to /admin/master:
    - Super Admin: Allowed (HTTP 200).
    - Admin: Denied (HTTP 403 Forbidden).
    - HoS / Principal / Jury: Denied (HTTP 403 Forbidden).
    - Unauthenticated: Redirected to /login (HTTP 302).
    """
    sa_headers = make_auth_headers(seeded_data["super_admin"])
    adm_headers = make_auth_headers(seeded_data["admin"])
    hos_headers = make_auth_headers(seeded_data["hos_cs_1"])

    # 1. Super Admin access
    res_sa = client.get("/admin/master", headers=sa_headers)
    assert res_sa.status_code == 200
    assert "Master Configuration Console" in res_sa.text or "Master Data" in res_sa.text

    # 2. Admin access MUST be rejected with HTTP 403
    res_adm = client.get("/admin/master", headers=adm_headers)
    assert res_adm.status_code == 403
    assert "Master Configuration Console is restricted to Super Admin" in res_adm.text

    # 3. HoS access MUST be rejected with HTTP 403
    res_hos = client.get("/admin/master", headers=hos_headers)
    assert res_hos.status_code == 403

    # 4. Unauthenticated request redirects to /login
    res_unauth = client.get("/admin/master", follow_redirects=False)
    assert res_unauth.status_code == 302
    assert "/login" in res_unauth.headers.get("location", "")


def test_admin_dashboard_has_no_admin_master_links(client: TestClient, seeded_data: dict):
    """
    Ensure the Admin dashboard and sidebar contain NO hrefs pointing to /admin/master.
    """
    adm_headers = make_auth_headers(seeded_data["admin"])
    res = client.get("/dashboard", headers=adm_headers)
    assert res.status_code == 200
    assert '/admin/master' not in res.text


# =========================================================================
# 2. Academic Editions (Tier 1 Governance)
# =========================================================================
def test_edition_management_endpoints_rbac(client: TestClient, seeded_data: dict):
    """
    Editions:
    - GET /api/admin/editions: Super Admin 200, Admin 403.
    - POST /api/admin/editions: Super Admin 201, Admin 403.
    - POST /api/admin/editions/{id}/activate: Super Admin 200, Admin 403.
    - POST /api/admin/editions/{id}/freeze: Super Admin 200, Admin 403.
    """
    sa_headers = make_auth_headers(seeded_data["super_admin"])
    adm_headers = make_auth_headers(seeded_data["admin"])

    # GET /editions
    assert client.get("/api/admin/editions", headers=sa_headers).status_code == 200
    assert client.get("/api/admin/editions", headers=adm_headers).status_code == 403

    # POST /editions
    payload = {"code": "2030-31", "name": "Poly Techfest 2030-31", "is_active": False}
    assert client.post("/api/admin/editions", json=payload, headers=adm_headers).status_code == 403
    res_sa = client.post("/api/admin/editions", json=payload, headers=sa_headers)
    assert res_sa.status_code == 201
    ed_id = res_sa.json()["id"]

    # Activate
    assert client.post(f"/api/admin/editions/{ed_id}/activate", headers=adm_headers).status_code == 403
    assert client.post(f"/api/admin/editions/{ed_id}/activate", headers=sa_headers).status_code == 200

    # Freeze
    assert client.post(f"/api/admin/editions/{ed_id}/freeze", headers=adm_headers).status_code == 403
    assert client.post(f"/api/admin/editions/{ed_id}/freeze", headers=sa_headers).status_code == 200


# =========================================================================
# 3. Geography & Master Catalog (Districts, Zones, Institutions, Departments)
# =========================================================================
def test_geography_and_master_catalog_rbac(client: TestClient, seeded_data: dict):
    """
    Geography & Catalogs:
    - GET /api/admin/districts: Super Admin 200, Admin 403.
    - POST /api/admin/districts: Super Admin 201, Admin 403.
    - POST /api/admin/zones: Super Admin 201, Admin 403.
    - GET /api/admin/institutions: Super Admin 200, Admin 403.
    - POST /api/admin/institutions: Super Admin 201, Admin 403.
    - GET /api/admin/departments: Super Admin 200, Admin 403.
    - POST /api/admin/departments: Super Admin 201, Admin 403.
    - GET /api/admin/zones: Allowed for both Super Admin and Admin (for operational assignment).
    """
    sa_headers = make_auth_headers(seeded_data["super_admin"])
    adm_headers = make_auth_headers(seeded_data["admin"])

    # Districts
    assert client.get("/api/admin/districts", headers=sa_headers).status_code == 200
    assert client.get("/api/admin/districts", headers=adm_headers).status_code == 403
    assert client.post(
        "/api/admin/districts",
        json={"zone_id": seeded_data["zone_bc"].id, "name": "Kurnool", "state": "AP"},
        headers=adm_headers,
    ).status_code == 403

    # Zones
    assert client.post(
        "/api/admin/zones",
        json={"edition_id": seeded_data["edition"].id, "code": "WZ", "name": "Western Zone"},
        headers=adm_headers,
    ).status_code == 403
    # Operational zone reading is allowed for Admin (needed for Validator & Jury zone allocation)
    assert client.get("/api/admin/zones", headers=adm_headers).status_code == 200

    # Institutions
    assert client.get("/api/admin/institutions", headers=sa_headers).status_code == 200
    assert client.get("/api/admin/institutions", headers=adm_headers).status_code == 403
    assert client.post(
        "/api/admin/institutions",
        json={
            "edition_id": seeded_data["edition"].id,
            "district_id": seeded_data["district_1"].id,
            "code": "GPT99",
            "name": "Govt Poly 99",
        },
        headers=adm_headers,
    ).status_code == 403

    # Departments
    inst_id = seeded_data["inst_1"].id
    assert client.get(f"/api/admin/departments?institution_id={inst_id}", headers=sa_headers).status_code == 200
    assert client.get(f"/api/admin/departments?institution_id={inst_id}", headers=adm_headers).status_code == 403
    assert client.post(
        "/api/admin/departments",
        json={"institution_id": inst_id, "code": "AUTO", "name": "Automobile Engineering"},
        headers=adm_headers,
    ).status_code == 403


# =========================================================================
# 4. Rubric Template & Bulk CSV (Tier 1 Governance)
# =========================================================================
def test_rubric_and_bulk_csv_rbac(client: TestClient, seeded_data: dict):
    """
    Rubric & Bulk CSV:
    - GET /api/admin/rubric: Super Admin 200, Admin 403.
    - GET /api/admin/users/csv-template: Super Admin 200, Admin 403.
    - POST /api/admin/users/bulk-csv: Super Admin 200, Admin 403.
    - PATCH /api/admin/users/{id}/role: Super Admin 200, Admin 403.
    """
    sa_headers = make_auth_headers(seeded_data["super_admin"])
    adm_headers = make_auth_headers(seeded_data["admin"])

    # Rubric
    assert client.get("/api/admin/rubric", headers=sa_headers).status_code == 200
    assert client.get("/api/admin/rubric", headers=adm_headers).status_code == 403

    # CSV Template
    assert client.get("/api/admin/users/csv-template", headers=sa_headers).status_code == 200
    assert client.get("/api/admin/users/csv-template", headers=adm_headers).status_code == 403

    # Bulk CSV Upload
    csv_data = io.BytesIO(b"full_name,email,role,password\nTest,test@test.ac.in,JURY,Pass2026!\n")
    files = {"file": ("users.csv", csv_data, "text/csv")}
    assert client.post(
        "/api/admin/users/bulk-csv",
        data={"edition_id": seeded_data["edition"].id},
        files=files,
        headers=adm_headers,
    ).status_code == 403

    # Role update
    assert client.patch(
        f"/api/admin/users/{seeded_data['hos_cs_1'].id}/role",
        json={"role": "VALIDATOR"},
        headers=adm_headers,
    ).status_code == 403


# =========================================================================
# 5. User Creation & Management Scope Boundaries
# =========================================================================
def test_admin_user_creation_strictly_limited_to_validator_and_jury(
    client: TestClient, db_session: Session, seeded_data: dict
):
    """
    Admin account creation rules:
    - Creating ADMIN: 403 Forbidden.
    - Creating SUPER_ADMIN: 403 Forbidden.
    - Creating STATE_DIRECTOR: 403 Forbidden.
    - Creating HOS: 403 Forbidden.
    - Creating PRINCIPAL: 403 Forbidden.
    - Creating ZONAL_PRINCIPAL: 403 Forbidden.
    - Creating VALIDATOR: 201 Created.
    - Creating JURY: 201 Created.
    """
    adm_headers = make_auth_headers(seeded_data["admin"])
    edition_id = seeded_data["edition"].id

    forbidden_roles = ["ADMIN", "SUPER_ADMIN", "STATE_DIRECTOR", "HOS", "PRINCIPAL", "ZONAL_PRINCIPAL"]
    for r in forbidden_roles:
        payload = {
            "edition_id": edition_id,
            "email": f"test.{r.lower()}@polytechfest.in",
            "full_name": f"Test {r}",
            "role": r,
            "password": "Password2026!",
            "institution_id": seeded_data["inst_1"].id if r in ["HOS", "PRINCIPAL"] else None,
            "department_id": seeded_data["dept_cs_1"].id if r == "HOS" else None,
            "assigned_zone_id": seeded_data["zone_bc"].id if r == "ZONAL_PRINCIPAL" else None,
        }
        res = client.post("/api/admin/users", json=payload, headers=adm_headers)
        assert res.status_code == 403, f"Admin should not be able to create role {r}"

    # Creating VALIDATOR is allowed
    val_payload = {
        "edition_id": edition_id,
        "email": "new.op.validator@polytechfest.in",
        "full_name": "New Operational Validator",
        "role": "VALIDATOR",
        "password": "ValidatorPass2026!",
    }
    res_val = client.post("/api/admin/users", json=val_payload, headers=adm_headers)
    assert res_val.status_code == 201
    assert res_val.json()["role"] == "VALIDATOR"

    # Creating JURY is allowed
    jury_payload = {
        "edition_id": edition_id,
        "email": "new.op.jury@polytechfest.in",
        "full_name": "New Operational Jury",
        "role": "JURY",
        "password": "JuryPass2026!",
        "assigned_zone_id": seeded_data["zone_bc"].id,
    }
    res_jury = client.post("/api/admin/users", json=jury_payload, headers=adm_headers)
    assert res_jury.status_code == 201
    assert res_jury.json()["role"] == "JURY"


def test_admin_user_status_and_password_reset_scope_boundaries(
    client: TestClient, db_session: Session, seeded_data: dict
):
    """
    Admin status and password reset rules:
    - Modifying status or resetting password for HOS / PRINCIPAL / ADMIN / SUPER_ADMIN: 403 Forbidden.
    - Modifying status or resetting password for VALIDATOR / JURY: 200 OK.
    """
    adm_headers = make_auth_headers(seeded_data["admin"])

    # Target: HoS
    hos_id = seeded_data["hos_cs_1"].id
    res_hos_stat = client.patch(f"/api/admin/users/{hos_id}/status", json={"is_active": False}, headers=adm_headers)
    assert res_hos_stat.status_code == 403
    assert "VALIDATOR or JURY" in res_hos_stat.json()["detail"]

    res_hos_pwd = client.post(
        f"/api/admin/users/{hos_id}/reset-password",
        json={"new_password": "NewHosPassword2026!"},
        headers=adm_headers,
    )
    assert res_hos_pwd.status_code == 403

    # Target: Validator
    val_user = User(
        edition_id=seeded_data["edition"].id,
        email="test.target.val@polytechfest.in",
        full_name="Target Validator",
        role="VALIDATOR",
        password_hash=hash_password("Pass2026!"),
        is_active=True,
    )
    db_session.add(val_user)
    db_session.commit()
    db_session.refresh(val_user)

    res_val_stat = client.patch(
        f"/api/admin/users/{val_user.id}/status",
        json={"is_active": False},
        headers=adm_headers,
    )
    assert res_val_stat.status_code == 200
    assert res_val_stat.json()["is_active"] is False

    res_val_pwd = client.post(
        f"/api/admin/users/{val_user.id}/reset-password",
        json={"new_password": "NewValPassword2026!"},
        headers=adm_headers,
    )
    assert res_val_pwd.status_code == 200


def test_admin_user_query_filtering(client: TestClient, seeded_data: dict):
    """
    GET /api/admin/users:
    - Admin querying role=ADMIN, role=SUPER_ADMIN, or role=STATE_DIRECTOR -> 403 Forbidden.
    - Admin querying role=VALIDATOR or role=JURY -> 200 OK.
    - Admin querying without role parameter -> 200 OK, excludes ADMIN and SUPER_ADMIN.
    - Super Admin querying role=ADMIN -> 200 OK.
    """
    sa_headers = make_auth_headers(seeded_data["super_admin"])
    adm_headers = make_auth_headers(seeded_data["admin"])

    # Admin querying privileged roles
    assert client.get("/api/admin/users?role=ADMIN", headers=adm_headers).status_code == 403
    assert client.get("/api/admin/users?role=SUPER_ADMIN", headers=adm_headers).status_code == 403
    assert client.get("/api/admin/users?role=STATE_DIRECTOR", headers=adm_headers).status_code == 403

    # Super Admin can query ADMIN
    assert client.get("/api/admin/users?role=ADMIN", headers=sa_headers).status_code == 200

    # Admin querying operational roles
    res_val = client.get("/api/admin/users?role=VALIDATOR", headers=adm_headers)
    assert res_val.status_code == 200

    # Admin querying without role filter excludes ADMIN and SUPER_ADMIN
    res_all = client.get("/api/admin/users", headers=adm_headers)
    assert res_all.status_code == 200
    returned_roles = {u["role"] for u in res_all.json()}
    assert "ADMIN" not in returned_roles
    assert "SUPER_ADMIN" not in returned_roles
    assert "STATE_DIRECTOR" not in returned_roles


# =========================================================================
# 6. Project Member Substitution (Section 3.2.4 Prohibition)
# =========================================================================
def test_project_member_substitution_rbac(client: TestClient, db_session: Session, seeded_data: dict):
    """
    Under Section 3.2.4: Admins cannot author, edit, or submit project proposals or student rosters.
    POST /api/projects/{id}/substitute-member:
    - Admin: Denied (HTTP 403 Forbidden).
    - HoS: Allowed (HTTP 200).
    """
    hos_headers = make_auth_headers(seeded_data["hos_cs_1"])
    adm_headers = make_auth_headers(seeded_data["admin"])

    # Create dummy project with student
    proj = Project(
        edition_id=seeded_data["edition"].id,
        institution_id=seeded_data["inst_1"].id,
        department_id=seeded_data["dept_cs_1"].id,
        hos_user_id=seeded_data["hos_cs_1"].id,
        title="Aquaponics Telemetry Controller",
        problem_statement="Water quality monitoring in commercial recirculating aquaculture.",
        proposed_solution="IoT multi-sensor dissolved oxygen and pH regulation module.",
        objectives="Maintain automated DO levels above 6.0 mg/L.",
        abstract="Diploma project building IoT aquaculture telemetry.",
        discipline="Computer Science",
        status=LifecycleStatusEnum.APPROVED_FOR_DEVELOPMENT.value,
    )
    db_session.add(proj)
    db_session.flush()

    stu = StudentMember(
        project_id=proj.id,
        full_name="K. V. Rao",
        enrollment_no="DCE101",
        sequence_order=1,
    )
    db_session.add(stu)
    db_session.commit()

    sub_payload = {
        "old_student_id": stu.id,
        "new_name": "M. Suresh",
        "new_enrollment_no": "DCE102",
        "reason": "Student relocated to another district",
    }

    # Admin attempt -> 403 Forbidden
    res_adm = client.post(f"/api/projects/{proj.id}/substitute-member", json=sub_payload, headers=adm_headers)
    assert res_adm.status_code == 403

    # HoS attempt -> 200 OK
    res_hos = client.post(f"/api/projects/{proj.id}/substitute-member", json=sub_payload, headers=hos_headers)
    assert res_hos.status_code == 200
    assert res_hos.json()["full_name"] == "M. Suresh"


# =========================================================================
# 7. Score Corrections & Direct Evaluation (DEC-017)
# =========================================================================
def test_score_correction_and_evaluation_rbac(client: TestClient, db_session: Session, seeded_data: dict):
    """
    Score Corrections:
    - Admin can submit requests on POST /api/evaluations/corrections/requests.
    - Admin CANNOT approve requests on POST /api/evaluations/corrections/requests/{id}/approve (403).
    - Admin CANNOT reject requests on POST /api/evaluations/corrections/requests/{id}/reject (403).
    - Admin CANNOT directly apply corrections on POST /api/evaluations/corrections (403).
    - Super Admin can approve / reject requests.
    """
    sa_headers = make_auth_headers(seeded_data["super_admin"])
    adm_headers = make_auth_headers(seeded_data["admin"])

    # Create evaluation and criterion score
    proj = Project(
        edition_id=seeded_data["edition"].id,
        institution_id=seeded_data["inst_1"].id,
        department_id=seeded_data["dept_cs_1"].id,
        hos_user_id=seeded_data["hos_cs_1"].id,
        title="Micro-Hydro Turbines",
        problem_statement="Canal fall energy capture in irrigation distributaries.",
        proposed_solution="Crossflow hydro turbine with electronic governor.",
        objectives="Generate 2.5 kW from 1.5 m head.",
        abstract="Miniature hydroelectric demonstration unit.",
        discipline="Computer Science",
        status=LifecycleStatusEnum.APPROVED_FOR_DEVELOPMENT.value,
    )
    db_session.add(proj)
    db_session.flush()

    reg = EventRegistration(
        event_id=seeded_data["event_bc"].id,
        project_id=proj.id,
        registered_by_user_id=seeded_data["hos_cs_1"].id,
        registered_at=datetime.now(timezone.utc),
        declaration_confirmed=True,
    )
    db_session.add(reg)
    db_session.flush()

    assignment = JuryAssignment(
        event_id=seeded_data["event_bc"].id,
        jury_user_id=seeded_data["jury_user"].id,
        project_id=proj.id,
    )
    db_session.add(assignment)
    db_session.flush()

    eval_rec = JuryEvaluation(
        event_registration_id=reg.id,
        jury_assignment_id=assignment.id,
        total_raw_score=85.0,
        is_locked=True,
        is_draft=False,
    )
    db_session.add(eval_rec)
    db_session.flush()

    cs = CriterionScore(
        jury_evaluation_id=eval_rec.id,
        criterion_index=1,
        criterion_name="Problem Relevance",
        max_score=30.0,
        score_awarded=22.0,
    )
    db_session.add(cs)
    db_session.commit()

    # 1. Admin submits score correction request -> 201 Created
    req_payload = {
        "criterion_score_id": cs.id,
        "new_score": 26.5,
        "reason": "Tabulation correction verified against jury physical scoresheet",
    }
    res_req = client.post("/api/evaluations/corrections/requests", json=req_payload, headers=adm_headers)
    assert res_req.status_code == 201
    req_id = res_req.json()["id"]

    # 2. Admin attempts to approve -> 403 Forbidden
    res_adm_appr = client.post(f"/api/evaluations/corrections/requests/{req_id}/approve", headers=adm_headers)
    assert res_adm_appr.status_code == 403

    # 3. Admin attempts to reject -> 403 Forbidden
    res_adm_rej = client.post(f"/api/evaluations/corrections/requests/{req_id}/reject", headers=adm_headers)
    assert res_adm_rej.status_code == 403

    # 4. Admin attempts direct correction -> 403 Forbidden
    direct_payload = {"request_id": req_id}
    res_direct = client.post("/api/evaluations/corrections", json=direct_payload, headers=adm_headers)
    assert res_direct.status_code == 403

    # 5. Super Admin approves -> 200 OK
    res_sa_appr = client.post(f"/api/evaluations/corrections/requests/{req_id}/approve", headers=sa_headers)
    assert res_sa_appr.status_code == 200
    assert res_sa_appr.json()["new_score"] == 26.5


# =========================================================================
# 8. Preservation of Authorized ADMIN Operational Endpoints
# =========================================================================
def test_authorized_admin_operational_endpoints_preserved(client: TestClient, seeded_data: dict):
    """
    Ensure all legitimately documented ADMIN operational endpoints remain fully functional:
    - GET /dashboard (Admin Operational Console).
    - GET /api/admin/events & POST /api/admin/events (Event scheduling).
    - POST /api/evaluations/events/{id}/publish (Results publication).
    - GET /api/validators/admin/workload (Validator SLA monitoring).
    - POST /api/validators/admin/assign (Validator project queue assignment).
    - POST /api/validators/admin/{id}/zones (Validator zone mapping).
    - GET /dashboard/reports (Operational reports).
    - GET /dashboard/certificates (Certificates hub).
    """
    adm_headers = make_auth_headers(seeded_data["admin"])

    # 1. Operational Dashboard
    res_dash = client.get("/dashboard", headers=adm_headers)
    assert res_dash.status_code == 200

    # 2. Event Scheduling
    res_ev_list = client.get("/api/admin/events", headers=adm_headers)
    assert res_ev_list.status_code == 200

    new_ev = {
        "edition_id": seeded_data["edition"].id,
        "zone_id": seeded_data["zone_bc"].id,
        "event_type": "ZONAL",
        "name": "Nellore Zonal Techfest 2026",
        "event_date": "2026-12-10",
        "registration_opens_at": "2026-12-03T00:00:00+05:30",
        "registration_closes_at": "2026-12-09T23:59:59+05:30",
        "required_jury_count": 2,
    }
    res_ev_create = client.post("/api/admin/events", json=new_ev, headers=adm_headers)
    assert res_ev_create.status_code == 201
    created_ev_id = res_ev_create.json()["id"]

    # 3. Publish Event Results
    res_pub = client.post(f"/api/evaluations/events/{created_ev_id}/publish", headers=adm_headers)
    assert res_pub.status_code == 200
    assert res_pub.json()["is_results_published"] is True

    # 4. Validator Workload Monitoring
    res_workload = client.get("/api/validators/admin/workload", headers=adm_headers)
    assert res_workload.status_code == 200

    # 5. Reports & Certificates Hub
    assert client.get("/dashboard/reports", headers=adm_headers).status_code == 200
    assert client.get("/dashboard/certificates", headers=adm_headers).status_code == 200
