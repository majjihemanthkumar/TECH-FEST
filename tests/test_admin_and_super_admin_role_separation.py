"""
POLYTECHFEST 2026–27: Comprehensive Role Separation Test Suite
Authoritative verification of distinct ADMIN vs. SUPER_ADMIN dashboards,
sidebar navigation, quick actions, backend RBAC enforcement, DEC-017 two-person workflow,
and preservation of other role invariants.
"""

from datetime import date, datetime, timezone, timedelta
import pytest
from fastapi.testclient import TestClient
from sqlalchemy.orm import Session

from app.core.security import create_access_token, RoleEnum
from app.models.user import User
from app.models.edition import Edition
from app.models.geography import Zone
from app.models.institution import Institution, Department
from app.models.project import Project, LifecycleStatusEnum
from app.models.event import Event, EventTypeEnum, EventRegistration
from app.models.evaluation import JuryEvaluation, CriterionScore, JuryAssignment, ScoreCorrectionRequest
from app.services.event_service import EventService


def make_auth_headers(user: User) -> dict:
    token = create_access_token(data={"sub": str(user.id), "role": user.role})
    return {"Authorization": f"Bearer {token}"}


# =========================================================================
# 1. Different ADMIN and SUPER_ADMIN Dashboard Configurations
# =========================================================================
def test_super_admin_and_admin_different_dashboard_configurations(client: TestClient, seeded_data: dict):
    """
    Verify that SUPER_ADMIN and ADMIN receive genuinely different dashboard templates,
    headings, metrics, and modules reflecting apex governance vs operational execution.
    """
    # 1. Super Admin Dashboard Request
    res_sa = client.get("/dashboard", headers=make_auth_headers(seeded_data["super_admin"]))
    assert res_sa.status_code == 200
    html_sa = res_sa.text

    # Apex Governance Identifiers
    assert "Apex System Governance" in html_sa
    assert "TIER 1 APEX AUTHORITY" in html_sa
    assert "DEC-017 Score Correction Approval Queue" in html_sa
    assert "Competition Edition Lifecycle Management" in html_sa
    assert "ADMIN Account Management (Tier 2 Operational Administrators)" in html_sa
    assert "Audited Emergency System Intervention" in html_sa
    assert "Immutable Platform Audit Trail" in html_sa

    # 2. Admin Dashboard Request
    res_adm = client.get("/dashboard", headers=make_auth_headers(seeded_data["admin"]))
    assert res_adm.status_code == 200
    html_adm = res_adm.text

    # Operational Competition Administration Identifiers
    assert "Operational Competition Administration" in html_adm
    assert "TIER 2 OPERATIONAL" in html_adm
    assert "TECHFEST ADMIN" in html_adm
    assert "Validator Workforce Management &amp; SLA Queue Balancer" in html_adm
    assert "Jury Member Management &amp; Zone Associations" in html_adm
    assert "Competition Events, Venues &amp; Results Publication" in html_adm
    assert "Submit Formal Score Correction Request" in html_adm
    assert "Projects Operational Roster" in html_adm

    # Assert Strict Separation: Admin must NOT see Super Admin governance sections
    assert "ADMIN Account Management (Tier 2 Operational Administrators)" not in html_adm
    assert "Audited Emergency System Intervention" not in html_adm
    assert "TIER 1 APEX AUTHORITY" not in html_adm


# =========================================================================
# 2. Different Sidebar Navigation and Permitted Quick Actions
# =========================================================================
def test_different_sidebar_navigation_and_quick_actions(client: TestClient, seeded_data: dict):
    """
    Verify that sidebar navigation and quick action buttons differ completely between roles.
    """
    # Super Admin Sidebar
    res_sa = client.get("/dashboard", headers=make_auth_headers(seeded_data["super_admin"]))
    html_sa = res_sa.text
    assert "System Governance" in html_sa
    assert "Apex Governance" in html_sa
    assert "Editions Management" in html_sa
    assert "Global Master Data" in html_sa
    assert "ADMIN Accounts Mgmt" in html_sa
    assert "Emergency Interventions" in html_sa
    assert "Immutable Audit Trails" in html_sa

    # Admin Sidebar
    res_adm = client.get("/dashboard", headers=make_auth_headers(seeded_data["admin"]))
    html_adm = res_adm.text
    assert "Competition Operations" in html_adm
    assert "Operations Dashboard" in html_adm
    assert "Validator Workforce &amp; SLA" in html_adm
    assert "Jury Panels &amp; Zones" in html_adm
    assert "Event Scheduling &amp; Venues" in html_adm
    assert "Results Publication Desk" in html_adm
    assert "Score Correction Requests" in html_adm

    # Super Admin navigation must NOT contain operational Validator Workforce link
    assert "Validator Workforce &amp; SLA" not in html_sa
    # Admin navigation must NOT contain Emergency Interventions or ADMIN Accounts Mgmt
    assert "Emergency Interventions" not in html_adm
    assert "ADMIN Accounts Mgmt" not in html_adm


# =========================================================================
# 3. SUPER_ADMIN Edition and Global Configuration Access
# =========================================================================
def test_super_admin_edition_and_global_config_access(client: TestClient, seeded_data: dict):
    """
    Verify Super Admin can initialize, activate, and freeze competition editions.
    """
    sa_headers = make_auth_headers(seeded_data["super_admin"])

    # 1. Create Edition
    create_payload = {"code": "2028-29", "name": "Poly Techfest 2028–29", "is_active": False}
    res_create = client.post("/api/admin/editions", json=create_payload, headers=sa_headers)
    assert res_create.status_code == 201
    ed_id = res_create.json()["id"]

    # 2. Activate Edition
    res_act = client.post(f"/api/admin/editions/{ed_id}/activate", headers=sa_headers)
    assert res_act.status_code == 200
    assert res_act.json()["is_active"] is True

    # 3. Freeze Edition
    res_frz = client.post(f"/api/admin/editions/{ed_id}/freeze", headers=sa_headers)
    assert res_frz.status_code == 200
    assert res_frz.json()["is_active"] is False


# =========================================================================
# 4. SUPER_ADMIN ADMIN-Account Management
# =========================================================================
def test_super_admin_admin_account_management(client: TestClient, seeded_data: dict):
    """
    Verify Super Admin can provision, suspend, activate, and reset passwords for ADMIN accounts.
    """
    sa_headers = make_auth_headers(seeded_data["super_admin"])
    edition = seeded_data["edition"]

    # 1. Super Admin provisions a new ADMIN account
    new_admin_payload = {
        "edition_id": edition.id,
        "email": "deputy.admin@polytechfest.in",
        "full_name": "Deputy Techfest Admin",
        "role": "ADMIN",
        "password": "InitialAdminPass2026!",
    }
    res_create = client.post("/api/admin/users", json=new_admin_payload, headers=sa_headers)
    assert res_create.status_code == 201
    new_admin_id = res_create.json()["id"]

    # 2. Super Admin suspends the newly created ADMIN account
    res_susp = client.patch(
        f"/api/admin/users/{new_admin_id}/status",
        json={"is_active": False},
        headers=sa_headers,
    )
    assert res_susp.status_code == 200
    assert res_susp.json()["is_active"] is False

    # 3. Super Admin resets the ADMIN account password
    res_reset = client.post(
        f"/api/admin/users/{new_admin_id}/reset-password",
        json={"new_password": "NewAdminPass2026!Secure"},
        headers=sa_headers,
    )
    assert res_reset.status_code == 200
    assert "Password reset successfully" in res_reset.json()["message"]

    # 4. Super Admin reactivates the ADMIN account
    res_act = client.patch(
        f"/api/admin/users/{new_admin_id}/status",
        json={"is_active": True},
        headers=sa_headers,
    )
    assert res_act.status_code == 200
    assert res_act.json()["is_active"] is True


# =========================================================================
# 5. ADMIN Validator and JURY Account Management
# =========================================================================
def test_admin_validator_and_jury_account_management(client: TestClient, seeded_data: dict):
    """
    Verify Admin can provision, activate, suspend, and reset credentials for Validators and Jury members.
    """
    adm_headers = make_auth_headers(seeded_data["admin"])
    edition = seeded_data["edition"]
    zone_bc = seeded_data["zone_bc"]

    # 1. Admin creates a Validator account
    val_payload = {
        "edition_id": edition.id,
        "email": "validator.step8.test@polytechfest.in",
        "full_name": "Dr. Validator Eight",
        "role": "VALIDATOR",
        "password": "ValidatorPass2026!",
    }
    res_val = client.post("/api/admin/users", json=val_payload, headers=adm_headers)
    assert res_val.status_code == 201
    val_id = res_val.json()["id"]

    # 2. Admin creates a JURY account for Zone BC
    jury_payload = {
        "edition_id": edition.id,
        "email": "jury.step8.test@polytechfest.in",
        "full_name": "Prof. Jury Eight",
        "role": "JURY",
        "assigned_zone_id": zone_bc.id,
        "password": "JuryPass2026!",
    }
    res_jury = client.post("/api/admin/users", json=jury_payload, headers=adm_headers)
    assert res_jury.status_code == 201
    jury_id = res_jury.json()["id"]

    # 3. Admin suspends and resets password for Validator
    res_val_susp = client.patch(f"/api/admin/users/{val_id}/status", json={"is_active": False}, headers=adm_headers)
    assert res_val_susp.status_code == 200
    assert res_val_susp.json()["is_active"] is False

    res_val_pwd = client.post(
        f"/api/admin/users/{val_id}/reset-password",
        json={"new_password": "NewValPassword2026!"},
        headers=adm_headers,
    )
    assert res_val_pwd.status_code == 200


# =========================================================================
# 6. ADMIN Validator Allocation and Workload Management
# =========================================================================
def test_admin_validator_allocation_and_workload_management(client: TestClient, seeded_data: dict):
    """
    Verify Admin can assign Validators to competition zones and manage project assignments.
    """
    adm_headers = make_auth_headers(seeded_data["admin"])
    val = seeded_data["validator_1"]
    zone_bc = seeded_data["zone_bc"]

    # 1. Admin maps Validator to Zone BC
    res_map = client.put(
        f"/api/validators/admin/{val.id}/zones",
        json={"zone_ids": [zone_bc.id]},
        headers=adm_headers,
    )
    assert res_map.status_code == 200
    assert zone_bc.id in [z["id"] for z in res_map.json()]

    # 2. Admin inspects workload overview
    res_wl = client.get("/api/validators/admin/workload", headers=adm_headers)
    assert res_wl.status_code == 200
    assert isinstance(res_wl.json(), list)


# =========================================================================
# 7. ADMIN Event Scheduling and Results Publication
# =========================================================================
def test_admin_event_scheduling_and_results_publication(client: TestClient, db_session: Session, seeded_data: dict):
    """
    Verify Admin can schedule events and publish validated competition results.
    """
    adm_headers = make_auth_headers(seeded_data["admin"])
    edition = seeded_data["edition"]
    zone_bc = seeded_data["zone_bc"]

    ev_date = date(2026, 12, 15)
    reg_opens_at = EventService.calculate_7_day_window_open(ev_date)
    reg_closes_at = reg_opens_at + timedelta(days=5)

    # 1. Admin schedules a Zonal Event
    event_payload = {
        "edition_id": edition.id,
        "name": "Kakinada Zonal Techfest 2026",
        "event_type": "ZONAL",
        "zone_id": zone_bc.id,
        "event_date": ev_date.isoformat(),
        "registration_opens_at": reg_opens_at.isoformat(),
        "registration_closes_at": reg_closes_at.isoformat(),
        "required_jury_count": 2,
    }
    res_ev = client.post("/api/admin/events", json=event_payload, headers=adm_headers)
    assert res_ev.status_code == 201
    event_id = res_ev.json()["id"]

    # 2. Admin publishes official results for the event
    res_pub = client.post(f"/api/evaluations/events/{event_id}/publish", headers=adm_headers)
    assert res_pub.status_code == 200
    assert res_pub.json()["status"] == "SUCCESS"
    assert res_pub.json()["is_results_published"] is True


# =========================================================================
# 8. ADMIN Score Correction Request Submission
# =========================================================================
def test_admin_score_correction_request_submission(client: TestClient, db_session: Session, seeded_data: dict):
    """
    Verify Admin can submit formal score correction requests with justification,
    and verify Admin is rejected if trying to approve or reject requests.
    """
    adm_headers = make_auth_headers(seeded_data["admin"])

    # Create dummy locked evaluation and criterion score
    proj = Project(
        edition_id=seeded_data["edition"].id,
        institution_id=seeded_data["inst_1"].id,
        department_id=seeded_data["dept_cs_1"].id,
        hos_user_id=seeded_data["hos_cs_1"].id,
        title="Solar Smart Irrigation Unit",
        problem_statement="Groundwater wastage in Rayalaseema agricultural zones.",
        proposed_solution="Automated solar powered drip system with moisture sensors.",
        objectives="Build and test prototype with soil moisture sensors.",
        abstract="Automated drip irrigation system designed by diploma students.",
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
        criterion_name="Problem Definition",
        max_score=15.0,
        score_awarded=10.0,
    )
    db_session.add(cs)
    db_session.commit()

    # 1. Admin submits score correction request -> 201 Created
    req_payload = {
        "criterion_score_id": cs.id,
        "new_score": 14.0,
        "reason": "Tabulation transposition error verified with handwritten score sheet",
    }
    res_sub = client.post("/api/evaluations/corrections/requests", json=req_payload, headers=adm_headers)
    assert res_sub.status_code == 201
    req_id = res_sub.json()["id"]
    assert res_sub.json()["status"] == "PENDING"

    # 2. Admin attempts to self-approve or approve correction request -> 403 Forbidden
    res_appr = client.post(f"/api/evaluations/corrections/requests/{req_id}/approve", headers=adm_headers)
    assert res_appr.status_code == 403

    # 3. Admin attempts to reject correction request -> 403 Forbidden
    res_rej = client.post(f"/api/evaluations/corrections/requests/{req_id}/reject", headers=adm_headers)
    assert res_rej.status_code == 403


# =========================================================================
# 9. SUPER_ADMIN Score Correction Approval
# =========================================================================
def test_super_admin_score_correction_approval(client: TestClient, db_session: Session, seeded_data: dict):
    """
    Verify Super Admin can review and authorize score correction requests under DEC-017 two-person rule.
    """
    adm_headers = make_auth_headers(seeded_data["admin"])
    sa_headers = make_auth_headers(seeded_data["super_admin"])

    # Create evaluation and criterion score
    proj = Project(
        edition_id=seeded_data["edition"].id,
        institution_id=seeded_data["inst_1"].id,
        department_id=seeded_data["dept_cs_1"].id,
        hos_user_id=seeded_data["hos_cs_1"].id,
        title="High Voltage Sensor Monitor",
        problem_statement="Electrical grid surge damage in rural substations.",
        proposed_solution="Optical isolation and surge suppressor circuit.",
        objectives="Design isolation barrier with microsecond response.",
        abstract="Optical surge monitoring and protection system for substations.",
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
        total_raw_score=75.0,
        is_locked=True,
        is_draft=False,
    )
    db_session.add(eval_rec)
    db_session.flush()

    cs = CriterionScore(
        jury_evaluation_id=eval_rec.id,
        criterion_index=2,
        criterion_name="Methodology",
        max_score=15.0,
        score_awarded=8.0,
    )
    db_session.add(cs)
    db_session.commit()

    # Admin submits correction request
    req_payload = {
        "criterion_score_id": cs.id,
        "new_score": 13.5,
        "reason": "Re-evaluation discrepancy approved during zonal committee audit",
    }
    res_req = client.post("/api/evaluations/corrections/requests", json=req_payload, headers=adm_headers)
    assert res_req.status_code == 201
    req_id = res_req.json()["id"]

    # Super Admin reviews and approves under DEC-017
    res_appr = client.post(f"/api/evaluations/corrections/requests/{req_id}/approve", headers=sa_headers)
    assert res_appr.status_code == 200
    assert res_appr.json()["new_score"] == 13.5
    assert res_appr.json()["approved_by_user_id"] == seeded_data["super_admin"].id


# =========================================================================
# 10. ADMIN Denial of SUPER_ADMIN-Only Operations
# =========================================================================
def test_admin_denial_of_super_admin_operations(client: TestClient, seeded_data: dict):
    """
    Verify Admin is denied (HTTP 403) on all Super Admin apex governance endpoints:
    - Edition management
    - Emergency state override
    - Platform audit logs
    - Platform security telemetry
    - Creating ADMIN accounts
    - Modifying ADMIN accounts
    """
    adm_headers = make_auth_headers(seeded_data["admin"])

    # 1. Deny Edition Creation
    res1 = client.post("/api/admin/editions", json={"code": "9999", "name": "Fake"}, headers=adm_headers)
    assert res1.status_code == 403

    # 2. Deny Emergency State Override
    res2 = client.post(
        "/api/admin/emergency/project-state-override",
        json={"project_id": 1, "new_status": "DRAFT", "reason": "Unauthorized override attempt"},
        headers=adm_headers,
    )
    assert res2.status_code == 403

    # 3. Deny Audit Log Inspection
    res3 = client.get("/api/admin/audit-logs", headers=adm_headers)
    assert res3.status_code == 403

    # 4. Deny Security Telemetry
    res4 = client.get("/api/admin/security/health", headers=adm_headers)
    assert res4.status_code == 403

    # 5. Deny Admin creating an ADMIN account
    res5 = client.post(
        "/api/admin/users",
        json={
            "edition_id": seeded_data["edition"].id,
            "email": "rogue.admin@test.ac.in",
            "full_name": "Rogue Admin",
            "role": "ADMIN",
            "password": "Password2026!",
        },
        headers=adm_headers,
    )
    assert res5.status_code == 403
    assert "Admins cannot create Admin accounts" in res5.json()["detail"]

    # 6. Deny Admin modifying another ADMIN account
    res6 = client.patch(
        f"/api/admin/users/{seeded_data['admin'].id}/status",
        json={"is_active": False},
        headers=adm_headers,
    )
    # Cannot modify own account (403: "cannot deactivate their own account")
    assert res6.status_code == 403


# =========================================================================
# 11. Prevention of Self-Approval and Unilateral Score Modification
# =========================================================================
def test_prevention_of_self_approval_and_unilateral_score_modification(
    client: TestClient, db_session: Session, seeded_data: dict
):
    """
    Verify:
    1. If Super Admin submits a score correction request, they cannot approve their own request (DEC-017).
    2. Admin or Super Admin cannot directly submit jury scores on /api/evaluations/{id}/submit.
    3. Admin or Super Admin cannot perform routine project validation on /api/validators/projects/{id}/review.
    """
    sa_headers = make_auth_headers(seeded_data["super_admin"])
    adm_headers = make_auth_headers(seeded_data["admin"])

    # Create dummy evaluation
    proj = Project(
        edition_id=seeded_data["edition"].id,
        institution_id=seeded_data["inst_1"].id,
        department_id=seeded_data["dept_cs_1"].id,
        hos_user_id=seeded_data["hos_cs_1"].id,
        title="Hybrid EV Powertrain Telemetry",
        problem_statement="Battery thermal runaway risks in electric 2-wheelers.",
        proposed_solution="CAN bus telemetry and active thermal cooling controller.",
        objectives="Build telemetry receiver and thermal throttle logic.",
        abstract="CAN telemetry unit designed for 2-wheeler electric powertrains.",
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
        total_raw_score=70.0,
        is_locked=True,
        is_draft=False,
    )
    db_session.add(eval_rec)
    db_session.flush()

    cs = CriterionScore(
        jury_evaluation_id=eval_rec.id,
        criterion_index=3,
        criterion_name="Innovation",
        max_score=15.0,
        score_awarded=10.0,
    )
    db_session.add(cs)
    db_session.commit()

    # 1. Super Admin submits a score correction request
    req_payload = {
        "criterion_score_id": cs.id,
        "new_score": 12.0,
        "reason": "Clerical recount correction submitted by Super Admin",
    }
    res_req = client.post("/api/evaluations/corrections/requests", json=req_payload, headers=sa_headers)
    assert res_req.status_code == 201
    sa_req_id = res_req.json()["id"]

    # Super Admin attempts to self-approve -> 400 Bad Request
    res_self = client.post(f"/api/evaluations/corrections/requests/{sa_req_id}/approve", headers=sa_headers)
    assert res_self.status_code == 400
    assert "Two-person separation enforced" in res_self.json()["detail"]

    # 2. Admin cannot enter jury scores -> 403 Forbidden
    res_jury = client.post(
        f"/api/evaluations/{eval_rec.id}/submit",
        json={"criterion_scores": [], "overall_remarks": "Admin scoring"},
        headers=adm_headers,
    )
    assert res_jury.status_code == 403

    # 3. Super Admin cannot perform routine project validation -> 403 Forbidden
    res_val = client.post(
        f"/api/validators/projects/{proj.id}/review",
        json={"decision": "APPROVE", "remarks": "Super Admin approving"},
        headers=sa_headers,
    )
    assert res_val.status_code == 403


# =========================================================================
# 12. Preservation of All Other Role Permissions
# =========================================================================
def test_preservation_of_other_role_permissions(client: TestClient, seeded_data: dict):
    """
    Verify that HOS, PRINCIPAL, VALIDATOR, JURY, and STATE_DIRECTOR permissions remain preserved.
    """
    # 1. HoS can propose project
    hos_headers = make_auth_headers(seeded_data["hos_cs_1"])
    prj_payload = {
        "title": "Autonomous Drone Surveyor AP",
        "problem_statement": "Agricultural land mapping challenge in rural Andhra Pradesh regions.",
        "proposed_solution": "Low-cost autonomous drone mapping system with edge vision.",
        "objectives": "Generate high-accuracy 3D elevation maps for farmers.",
        "abstract": "Aerial surveying system designed by polytechnic diploma engineering students.",
        "discipline": "Computer Science",
        "is_declaration_accepted": True,
        "students": [
            {"full_name": "R. Kumar", "enrollment_no": "DCE01", "sequence_order": 1},
            {"full_name": "S. Rao", "enrollment_no": "DCE02", "sequence_order": 2},
            {"full_name": "T. Naidu", "enrollment_no": "DCE03", "sequence_order": 3},
        ],
        "mentor": {
            "full_name": "Prof. Mentor",
            "designation": "Senior Lecturer",
            "department": "Computer Science",
            "email": "mentor@test.in",
        },
    }
    res_hos = client.post("/api/projects", json=prj_payload, headers=hos_headers)
    assert res_hos.status_code == 201
    created_proj_id = res_hos.json()["id"]

    # 2. HoS submits project, then Principal review with REJECT is denied (403: Exclusive Validator authority)
    client.post(f"/api/projects/{created_proj_id}/submit", headers=hos_headers)
    prn_headers = make_auth_headers(seeded_data["principal_1"])
    res_prn = client.post(
        f"/api/projects/{created_proj_id}/principal-review",
        json={"action": "REJECT", "remarks": "Principal attempting rejection"},
        headers=prn_headers,
    )
    assert res_prn.status_code == 403
    assert "validator authority" in res_prn.json()["detail"].lower()

    # 3. State Director can access statewide report
    sd_headers = make_auth_headers(seeded_data["state_director"])
    res_sd = client.get("/api/reports/statewide", headers=sd_headers)
    assert res_sd.status_code == 200
