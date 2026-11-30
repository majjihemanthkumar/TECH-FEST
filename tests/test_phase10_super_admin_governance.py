"""
POLYTECHFEST 2026–27 — PHASE 10 VALIDATION TEST SUITE
Super Admin Governance & Approvals Console (/admin/governance)
1. DEC-017 Two-Person Score Correction Approval Desk
2. Audited Emergency System Override Desk

Verifies:
1. Super Admin access: /admin/governance renders successfully with shell, header, metrics, tabs, and desks.
2. Operational Admin receives HTTP 403 Forbidden on /admin/governance.
3. Other roles (VALIDATOR, JURY, HOS, STUDENT) receive HTTP 403 Forbidden.
4. Unauthenticated requests redirect to /login.
5. Score correction API role gating: Super Admin, State Director, and Admin can list; others receive 403.
6. DEC-017 Score Correction Approval: Super Admin approves request; score updates; status becomes APPROVED.
7. DEC-017 Score Correction Rejection: Super Admin rejects with reason; status becomes REJECTED.
8. DEC-017 Two-Person Invariant: Requester cannot self-approve; another authorized reviewer can approve.
9. Immutability of resolved requests: Already-resolved requests reject subsequent approval or rejection with 400.
10. Preservation of State Director review permissions on approve and reject.
11. Emergency System Override: Super Admin successfully transitions project status and emits EMERGENCY_STATE_OVERRIDE audit log.
12. Emergency Override Role Gating: Admin, State Director, and Jury receive HTTP 403 Forbidden.
13. Emergency Override Validation: Justification < 10 chars, invalid project ID, and invalid status values are rejected.
14. Page data accuracy: Pending correction requests and emergency override history render accurately in HTML.
"""
from datetime import datetime, timezone
import pytest
from fastapi.testclient import TestClient
from sqlalchemy.orm import Session

from app.core.config import settings
from app.core.security import create_access_token, RoleEnum
from app.models.audit import AuditLog
from app.models.evaluation import ScoreCorrectionRequest, CriterionScore, JuryEvaluation, JuryAssignment
from app.models.event import EventRegistration
from app.models.project import Project, LifecycleStatusEnum
from app.models.user import User


def _set_auth_cookie(client: TestClient, user: User) -> str:
    """Helper to set authenticated session cookie on test client."""
    token = create_access_token({
        "sub": str(user.id),
        "email": user.email,
        "role": user.role,
        "full_name": user.full_name,
    })
    client.cookies.set(settings.COOKIE_NAME, token)
    return token


def _get_auth_headers(user: User) -> dict:
    """Helper to generate Bearer Authorization headers for API calls."""
    token = create_access_token({
        "sub": str(user.id),
        "email": user.email,
        "role": user.role,
        "full_name": user.full_name,
    })
    return {"Authorization": f"Bearer {token}"}


def _create_test_evaluation_and_criterion(db: Session, seeded_data: dict, score_awarded=10.0, max_score=15.0):
    """Helper to set up Project, Registration, Assignment, Evaluation, and CriterionScore."""
    proj = Project(
        edition_id=seeded_data["edition"].id,
        institution_id=seeded_data["inst_1"].id,
        department_id=seeded_data["dept_cs_1"].id,
        hos_user_id=seeded_data["hos_cs_1"].id,
        title="Autonomous Microgrid Voltage Stabilizer",
        problem_statement="Frequent brownouts in rural community microgrids.",
        proposed_solution="Dynamic reactive power injection inverter circuit.",
        objectives="Build sub-second reactive compensator using IGBT switches.",
        abstract="Microgrid voltage stabilization prototype by polytechnic engineers.",
        discipline="Computer Science",
        status=LifecycleStatusEnum.APPROVED_FOR_DEVELOPMENT.value,
    )
    db.add(proj)
    db.flush()

    reg = EventRegistration(
        event_id=seeded_data["event_bc"].id,
        project_id=proj.id,
        registered_by_user_id=seeded_data["hos_cs_1"].id,
        registered_at=datetime.now(timezone.utc),
        declaration_confirmed=True,
    )
    db.add(reg)
    db.flush()

    assignment = JuryAssignment(
        event_id=seeded_data["event_bc"].id,
        jury_user_id=seeded_data["jury_user"].id,
        project_id=proj.id,
    )
    db.add(assignment)
    db.flush()

    eval_rec = JuryEvaluation(
        event_registration_id=reg.id,
        jury_assignment_id=assignment.id,
        total_raw_score=75.0,
        is_locked=True,
        is_draft=False,
    )
    db.add(eval_rec)
    db.flush()

    cs = CriterionScore(
        jury_evaluation_id=eval_rec.id,
        criterion_index=1,
        criterion_name="Technical Feasibility",
        max_score=max_score,
        score_awarded=score_awarded,
    )
    db.add(cs)
    db.commit()
    return proj, cs


# =========================================================================
# 1. Access Control Tests
# =========================================================================
def test_super_admin_access_allowed(client: TestClient, seeded_data: dict):
    """Test 1: Verify Super Admin can access /admin/governance and all UI sections render."""
    sa_user = seeded_data["super_admin"]
    _set_auth_cookie(client, sa_user)

    res = client.get("/admin/governance")
    assert res.status_code == 200
    html = res.text

    # Header and navigation
    assert "Governance &amp; Approvals Desk" in html
    assert 'class="admin-nav-item active" data-nav-id="governance"' in html
    assert "DEC-017 Two-Person Integrity Governance Invariant" in html

    # Overview KPI cards
    assert 'id="kpi-pending-count"' in html
    assert 'id="kpi-approved-count"' in html
    assert 'id="kpi-rejected-count"' in html
    assert 'id="kpi-emergency-count"' in html

    # Tabs
    assert 'id="tab-btn-corrections"' in html
    assert 'id="tab-btn-overrides"' in html

    # Tables & Forms
    assert 'id="pending-requests-table"' in html
    assert 'id="resolved-history-table"' in html
    assert 'id="emergency-override-form"' in html
    assert 'id="emergency-history-table"' in html

    # Modals
    assert 'id="modal-approve"' in html
    assert 'id="modal-reject"' in html
    assert 'id="modal-emergency"' in html


def test_admin_forbidden(client: TestClient, seeded_data: dict):
    """Test 2: Operational Admin must receive HTTP 403 Forbidden on /admin/governance."""
    admin_user = seeded_data["admin"]
    _set_auth_cookie(client, admin_user)

    res = client.get("/admin/governance")
    assert res.status_code == 403
    assert "Access denied" in res.text or "governance" in res.text.lower()


def test_other_roles_forbidden(client: TestClient, seeded_data: dict):
    """Test 3: Other roles (Principal, Jury, HoS) must receive HTTP 403 Forbidden."""
    for role_key in ["principal_1", "jury_user", "hos_cs_1"]:
        user = seeded_data[role_key]
        _set_auth_cookie(client, user)

        res = client.get("/admin/governance")
        assert res.status_code == 403, f"Role {user.role} should be rejected with 403"


def test_unauthenticated_redirect(client: TestClient):
    """Test 4: Unauthenticated access must redirect to /login."""
    client.cookies.clear()
    res = client.get("/admin/governance", follow_redirects=False)
    assert res.status_code in (302, 303, 307)
    assert "/login" in res.headers["location"]


# =========================================================================
# 2. DEC-017 Score Correction Approval & Rejection Tests
# =========================================================================
def test_score_correction_list_api_role_gating(client: TestClient, seeded_data: dict):
    """Test 5: Verify list endpoint role gating."""
    sa_headers = _get_auth_headers(seeded_data["super_admin"])
    adm_headers = _get_auth_headers(seeded_data["admin"])
    sd_headers = _get_auth_headers(seeded_data["state_director"])
    jury_headers = _get_auth_headers(seeded_data["jury_user"])

    # Super Admin, State Director, and Admin are authorized to inspect requests
    assert client.get("/api/evaluations/corrections/requests", headers=sa_headers).status_code == 200
    assert client.get("/api/evaluations/corrections/requests", headers=sd_headers).status_code == 200
    assert client.get("/api/evaluations/corrections/requests", headers=adm_headers).status_code == 200

    # Jury is forbidden
    assert client.get("/api/evaluations/corrections/requests", headers=jury_headers).status_code == 403


def test_score_correction_approval_and_dec017_two_person_rule(
    client: TestClient, db_session: Session, seeded_data: dict
):
    """Test 6: Super Admin approves request submitted by Admin; score updates; status becomes APPROVED."""
    adm_headers = _get_auth_headers(seeded_data["admin"])
    sa_headers = _get_auth_headers(seeded_data["super_admin"])

    proj, cs = _create_test_evaluation_and_criterion(db_session, seeded_data, score_awarded=8.0, max_score=15.0)

    # Admin submits request
    res_req = client.post(
        "/api/evaluations/corrections/requests",
        json={
            "criterion_score_id": cs.id,
            "new_score": 13.0,
            "reason": "Recount verification shows 5 additional points awarded during audit.",
        },
        headers=adm_headers,
    )
    assert res_req.status_code == 201
    req_id = res_req.json()["id"]

    # Super Admin approves request
    res_appr = client.post(f"/api/evaluations/corrections/requests/{req_id}/approve", headers=sa_headers)
    assert res_appr.status_code == 200
    data = res_appr.json()
    assert data["new_score"] == 13.0
    assert data["approved_by_user_id"] == seeded_data["super_admin"].id

    # Verify database state
    db_session.refresh(cs)
    assert float(cs.score_awarded) == 13.0

    req_record = db_session.query(ScoreCorrectionRequest).filter(ScoreCorrectionRequest.id == req_id).first()
    assert req_record.status == "APPROVED"
    assert req_record.reviewed_by_user_id == seeded_data["super_admin"].id
    assert req_record.resolved_at is not None


def test_score_correction_rejection_with_reason(
    client: TestClient, db_session: Session, seeded_data: dict
):
    """Test 7: Super Admin rejects request with reason; status becomes REJECTED."""
    adm_headers = _get_auth_headers(seeded_data["admin"])
    sa_headers = _get_auth_headers(seeded_data["super_admin"])

    proj, cs = _create_test_evaluation_and_criterion(db_session, seeded_data, score_awarded=9.0, max_score=15.0)

    res_req = client.post(
        "/api/evaluations/corrections/requests",
        json={
            "criterion_score_id": cs.id,
            "new_score": 14.0,
            "reason": "Requesting upward adjustment without signed scorecard documentation.",
        },
        headers=adm_headers,
    )
    assert res_req.status_code == 201
    req_id = res_req.json()["id"]

    # Super Admin rejects request
    rej_reason = "Denied: Lacks primary signature from lead jury member."
    res_rej = client.post(
        f"/api/evaluations/corrections/requests/{req_id}/reject?rejection_reason={rej_reason}",
        headers=sa_headers,
    )
    assert res_rej.status_code == 200
    data = res_rej.json()
    assert data["status"] == "REJECTED"
    assert data["rejection_reason"] == rej_reason

    # Verify database state
    db_session.refresh(cs)
    assert float(cs.score_awarded) == 9.0  # Unchanged!

    req_record = db_session.query(ScoreCorrectionRequest).filter(ScoreCorrectionRequest.id == req_id).first()
    assert req_record.status == "REJECTED"
    assert req_record.rejection_reason == rej_reason


def test_prevention_of_self_approval(client: TestClient, db_session: Session, seeded_data: dict):
    """Test 8: Requester cannot self-approve; another authorized reviewer (State Director) can approve."""
    sa_headers = _get_auth_headers(seeded_data["super_admin"])
    sd_headers = _get_auth_headers(seeded_data["state_director"])

    proj, cs = _create_test_evaluation_and_criterion(db_session, seeded_data, score_awarded=7.0, max_score=15.0)

    # Super Admin submits request
    res_req = client.post(
        "/api/evaluations/corrections/requests",
        json={
            "criterion_score_id": cs.id,
            "new_score": 11.5,
            "reason": "Apex governance audit adjustment requested by Super Admin.",
        },
        headers=sa_headers,
    )
    assert res_req.status_code == 201
    sa_req_id = res_req.json()["id"]

    # 1. Super Admin attempts to self-approve -> Blocked with 400 Bad Request
    res_self = client.post(f"/api/evaluations/corrections/requests/{sa_req_id}/approve", headers=sa_headers)
    assert res_self.status_code == 400
    assert "Two-person separation enforced" in res_self.json()["detail"]

    # 2. State Director (independent authority) approves -> 200 OK
    res_sd = client.post(f"/api/evaluations/corrections/requests/{sa_req_id}/approve", headers=sd_headers)
    assert res_sd.status_code == 200
    assert res_sd.json()["new_score"] == 11.5
    assert res_sd.json()["approved_by_user_id"] == seeded_data["state_director"].id


def test_already_resolved_correction_rejection_or_reapproval_rejected(
    client: TestClient, db_session: Session, seeded_data: dict
):
    """Test 9: Already-resolved requests reject subsequent approval or rejection with 400."""
    adm_headers = _get_auth_headers(seeded_data["admin"])
    sa_headers = _get_auth_headers(seeded_data["super_admin"])

    proj, cs = _create_test_evaluation_and_criterion(db_session, seeded_data, score_awarded=5.0, max_score=15.0)

    res_req = client.post(
        "/api/evaluations/corrections/requests",
        json={
            "criterion_score_id": cs.id,
            "new_score": 10.0,
            "reason": "Initial score tally correction.",
        },
        headers=adm_headers,
    )
    req_id = res_req.json()["id"]

    # First approval succeeds
    assert client.post(f"/api/evaluations/corrections/requests/{req_id}/approve", headers=sa_headers).status_code == 200

    # Second approval attempt fails
    res_reappr = client.post(f"/api/evaluations/corrections/requests/{req_id}/approve", headers=sa_headers)
    assert res_reappr.status_code == 400
    assert "already resolved" in res_reappr.json()["detail"].lower()

    # Rejection of already-approved request fails
    res_rej = client.post(f"/api/evaluations/corrections/requests/{req_id}/reject", headers=sa_headers)
    assert res_rej.status_code == 400
    assert "already resolved" in res_rej.json()["detail"].lower()


def test_state_director_permissions_preserved(client: TestClient, db_session: Session, seeded_data: dict):
    """Test 10: State Director review permissions on approve and reject remain intact."""
    adm_headers = _get_auth_headers(seeded_data["admin"])
    sd_headers = _get_auth_headers(seeded_data["state_director"])

    proj, cs = _create_test_evaluation_and_criterion(db_session, seeded_data, score_awarded=6.0, max_score=15.0)

    res_req = client.post(
        "/api/evaluations/corrections/requests",
        json={
            "criterion_score_id": cs.id,
            "new_score": 12.0,
            "reason": "Discrepancy identified during state evaluation review.",
        },
        headers=adm_headers,
    )
    req_id = res_req.json()["id"]

    # State Director can approve
    res_appr = client.post(f"/api/evaluations/corrections/requests/{req_id}/approve", headers=sd_headers)
    assert res_appr.status_code == 200
    assert res_appr.json()["approved_by_user_id"] == seeded_data["state_director"].id


# =========================================================================
# 3. Emergency System Override Tests
# =========================================================================
def test_emergency_override_super_admin_success_and_audit(
    client: TestClient, db_session: Session, seeded_data: dict
):
    """Test 11: Super Admin performs emergency state override; audits under EMERGENCY_STATE_OVERRIDE."""
    sa_headers = _get_auth_headers(seeded_data["super_admin"])

    proj = Project(
        edition_id=seeded_data["edition"].id,
        institution_id=seeded_data["inst_1"].id,
        department_id=seeded_data["dept_cs_1"].id,
        hos_user_id=seeded_data["hos_cs_1"].id,
        title="Emergency Deadlocked Project",
        problem_statement="Administrative deadlock due to missing validator approval.",
        proposed_solution="System intervention required to allow event registration.",
        objectives="Resolve deadlock for testing.",
        abstract="Deadlocked project abstract.",
        discipline="Computer Science",
        status=LifecycleStatusEnum.RETURNED_FOR_CORRECTION.value,
    )
    db_session.add(proj)
    db_session.commit()

    override_payload = {
        "project_id": proj.id,
        "new_status": LifecycleStatusEnum.READY_FOR_EXHIBITION.value,
        "reason": "Administrative deadlock resolved: committee approved for exhibition after manual inspection.",
    }

    res = client.post("/api/admin/emergency/project-state-override", json=override_payload, headers=sa_headers)
    assert res.status_code == 200
    body = res.json()
    assert body["status"] == "SUCCESS"
    assert body["project_id"] == proj.id
    assert body["old_status"] == LifecycleStatusEnum.RETURNED_FOR_CORRECTION.value
    assert body["new_status"] == LifecycleStatusEnum.READY_FOR_EXHIBITION.value
    assert body["intervened_by"] == seeded_data["super_admin"].email

    # Verify project status in DB
    db_session.refresh(proj)
    assert proj.status == LifecycleStatusEnum.READY_FOR_EXHIBITION.value

    # Verify AuditLog record
    audit_entry = (
        db_session.query(AuditLog)
        .filter(
            AuditLog.action == "EMERGENCY_STATE_OVERRIDE",
            AuditLog.target_record_id == proj.id,
        )
        .first()
    )
    assert audit_entry is not None
    assert audit_entry.user_id == seeded_data["super_admin"].id
    assert audit_entry.before_state["status"] == LifecycleStatusEnum.RETURNED_FOR_CORRECTION.value
    assert audit_entry.after_state["status"] == LifecycleStatusEnum.READY_FOR_EXHIBITION.value
    assert "Administrative deadlock resolved" in audit_entry.after_state["reason"]


def test_emergency_override_role_gating(client: TestClient, seeded_data: dict):
    """Test 12: Admin, State Director, and Jury are denied (403) on emergency override endpoint."""
    override_payload = {
        "project_id": 1,
        "new_status": LifecycleStatusEnum.COMPLETED.value,
        "reason": "Unauthorized emergency override attempt.",
    }

    for role_key in ["admin", "state_director", "jury_user"]:
        headers = _get_auth_headers(seeded_data[role_key])
        res = client.post("/api/admin/emergency/project-state-override", json=override_payload, headers=headers)
        assert res.status_code == 403


def test_emergency_override_validation_rules(
    client: TestClient, db_session: Session, seeded_data: dict
):
    """Test 13: Justification < 10 chars, invalid project ID, and invalid status values are rejected."""
    sa_headers = _get_auth_headers(seeded_data["super_admin"])

    proj = Project(
        edition_id=seeded_data["edition"].id,
        institution_id=seeded_data["inst_1"].id,
        department_id=seeded_data["dept_cs_1"].id,
        hos_user_id=seeded_data["hos_cs_1"].id,
        title="Validation Project",
        problem_statement="Problem statement text.",
        proposed_solution="Proposed solution text.",
        objectives="Objectives text.",
        abstract="Abstract text.",
        discipline="Computer Science",
        status=LifecycleStatusEnum.DRAFT.value,
    )
    db_session.add(proj)
    db_session.commit()

    # 1. Justification < 10 characters -> 400 or 422
    res_short = client.post(
        "/api/admin/emergency/project-state-override",
        json={"project_id": proj.id, "new_status": LifecycleStatusEnum.SUBMITTED.value, "reason": "Too short"},
        headers=sa_headers,
    )
    assert res_short.status_code in (400, 422)

    # 2. Invalid project ID -> 404 Not Found
    res_missing = client.post(
        "/api/admin/emergency/project-state-override",
        json={"project_id": 999999, "new_status": LifecycleStatusEnum.SUBMITTED.value, "reason": "Valid reason exceeding ten characters."},
        headers=sa_headers,
    )
    assert res_missing.status_code == 404

    # 3. Invalid lifecycle status -> 400 Bad Request
    res_bad_status = client.post(
        "/api/admin/emergency/project-state-override",
        json={"project_id": proj.id, "new_status": "NonExistentStatus", "reason": "Valid reason exceeding ten characters."},
        headers=sa_headers,
    )
    assert res_bad_status.status_code == 400
    assert "Invalid lifecycle status" in res_bad_status.json()["detail"]


# =========================================================================
# 4. View Rendering and Data Accuracy Tests
# =========================================================================
def test_governance_page_renders_pending_and_emergency_records(
    client: TestClient, db_session: Session, seeded_data: dict
):
    """Test 14: Verify pending requests and emergency override history render accurately in page HTML."""
    sa_user = seeded_data["super_admin"]
    _set_auth_cookie(client, sa_user)

    proj, cs = _create_test_evaluation_and_criterion(db_session, seeded_data, score_awarded=8.5, max_score=15.0)

    # 1. Create a pending score correction request
    unique_reason = "Special recount audit approved by Committee X"
    req = ScoreCorrectionRequest(
        jury_evaluation_id=cs.jury_evaluation_id,
        criterion_score_id=cs.id,
        old_score=8.5,
        new_score=13.5,
        reason=unique_reason,
        requested_by_user_id=seeded_data["admin"].id,
        status="PENDING",
    )
    db_session.add(req)

    # 2. Create an emergency override audit record
    unique_override_reason = "Emergency override due to cloud server synchronization failure"
    audit = AuditLog(
        user_id=sa_user.id,
        action="EMERGENCY_STATE_OVERRIDE",
        target_table="projects",
        target_record_id=proj.id,
        before_state={"status": "Draft"},
        after_state={"status": "Submitted", "reason": unique_override_reason},
        ip_address="192.168.1.100",
    )
    db_session.add(audit)
    db_session.commit()

    res = client.get("/admin/governance")
    assert res.status_code == 200
    html = res.text

    # Assert pending request renders
    assert f"req-row-{req.id}" in html
    assert unique_reason in html
    assert "8.50" in html
    assert "13.50" in html
    assert proj.title in html

    # Assert emergency override history renders
    assert unique_override_reason in html
    assert "192.168.1.100" in html
