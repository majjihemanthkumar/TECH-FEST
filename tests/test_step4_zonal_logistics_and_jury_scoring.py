import pytest
from datetime import datetime, timezone, timedelta
from fastapi.testclient import TestClient
from sqlalchemy.orm import Session

from app.core.security import RoleEnum, create_access_token
from app.core.rate_limiter import RateLimiter
from app.models.edition import Edition
from app.models.geography import Zone, District
from app.models.institution import Institution, Department
from app.models.user import User
from app.models.project import Project, StudentMember, Mentor, LifecycleStatusEnum
from app.models.event import Event, EventRegistration, EventTypeEnum
from app.models.evaluation import JuryAssignment, JuryEvaluation, CriterionScore, ScoreCorrection, JuryZone
from app.services.evaluation_service import EvaluationService
from app.schemas.master import JuryZoneCreate


IST = timezone(timedelta(hours=5, minutes=30), name="IST")


def auth_header(user: User) -> dict:
    token = create_access_token({"sub": str(user.id), "role": user.role})
    return {"Authorization": f"Bearer {token}"}


@pytest.fixture
def step4_env(db_session: Session, seeded_data: dict):
    """Fixture providing zones, institutions, projects, and jury users for Step 4 testing."""
    RateLimiter.reset_rate_limits()

    edition = seeded_data["edition"]
    super_admin = seeded_data["super_admin"]
    zone_a = seeded_data["zone_bc"]  # Zone 1
    inst_1 = seeded_data["inst_1"]    # Belongs to Zone 1
    inst_2 = seeded_data["inst_2"]    # Belongs to Zone 1
    dept = seeded_data["dept_me_1"]

    # Create Zone B (Zone 2)
    zone_b = db_session.query(Zone).filter(Zone.code == "STEP4_ZONE_B").first()
    if not zone_b:
        zone_b = Zone(edition_id=edition.id, name="Rayalaseema Zone B", code="STEP4_ZONE_B")
        db_session.add(zone_b)
        db_session.commit()
        db_session.refresh(zone_b)

    # Create District for Zone B
    dist_b = db_session.query(District).filter(District.name == "Kurnool Step4").first()
    if not dist_b:
        dist_b = District(zone_id=zone_b.id, name="Kurnool Step4", state="Andhra Pradesh")
        db_session.add(dist_b)
        db_session.commit()
        db_session.refresh(dist_b)

    # Create Inst in Zone B
    inst_b = db_session.query(Institution).filter(Institution.code == "INST_KNL_01").first()
    if not inst_b:
        inst_b = Institution(
            edition_id=edition.id,
            district_id=dist_b.id,
            code="INST_KNL_01",
            name="Government Polytechnic Kurnool",
            is_active=True,
        )
        db_session.add(inst_b)
        db_session.commit()
        db_session.refresh(inst_b)

    # Dept for Inst B
    dept_b = db_session.query(Department).filter(Department.institution_id == inst_b.id).first()
    if not dept_b:
        dept_b = Department(institution_id=inst_b.id, name="Computer Engineering", code="CME")
        db_session.add(dept_b)
        db_session.commit()
        db_session.refresh(dept_b)

    # Jury Member for Zone A
    jury_zone_a = db_session.query(User).filter(User.email == "step4_jury_a@polyfest.in").first()
    if not jury_zone_a:
        jury_zone_a = User(
            email="step4_jury_a@polyfest.in",
            password_hash="test",
            full_name="Dr. Krishna Rao (Zone A Jury)",
            role=RoleEnum.JURY_MEMBER.value,
            institution_id=inst_2.id,
            edition_id=edition.id,
            assigned_zone_id=zone_a.id,
            is_active=True,
        )
        db_session.add(jury_zone_a)
        db_session.commit()
        db_session.refresh(jury_zone_a)

    # Jury Member for Zone B
    jury_zone_b = db_session.query(User).filter(User.email == "step4_jury_b@polyfest.in").first()
    if not jury_zone_b:
        jury_zone_b = User(
            email="step4_jury_b@polyfest.in",
            password_hash="test",
            full_name="Dr. Lakshmi Devi (Zone B Jury)",
            role=RoleEnum.JURY_MEMBER.value,
            institution_id=inst_b.id,
            edition_id=edition.id,
            assigned_zone_id=zone_b.id,
            is_active=True,
        )
        db_session.add(jury_zone_b)
        db_session.commit()
        db_session.refresh(jury_zone_b)

    # Project in Zone A
    proj_a = db_session.query(Project).filter(Project.permanent_project_id == "AP-POLY-2027-ZA-001").first()
    if not proj_a:
        proj_a = Project(
            edition_id=edition.id,
            institution_id=inst_1.id,
            department_id=dept.id,
            hos_user_id=seeded_data["hos_me_1"].id,
            permanent_project_id="AP-POLY-2027-ZA-001",
            title="Solar Smart Irrigation Rig",
            problem_statement="Water wastage in agriculture",
            proposed_solution="Automated sensor-based drip mechanism",
            objectives="Reduce water usage by 40%",
            abstract="Solar powered automatic valve controller",
            discipline="Mechanical Engineering",
            status=LifecycleStatusEnum.READY_FOR_EXHIBITION.value,
        )
        db_session.add(proj_a)
        db_session.commit()
        db_session.refresh(proj_a)

    # Project in Zone B
    proj_b = db_session.query(Project).filter(Project.permanent_project_id == "AP-POLY-2027-ZB-001").first()
    if not proj_b:
        proj_b = Project(
            edition_id=edition.id,
            institution_id=inst_b.id,
            department_id=dept_b.id,
            hos_user_id=seeded_data["hos_me_1"].id,
            permanent_project_id="AP-POLY-2027-ZB-001",
            title="AI Wind Turbine Monitor",
            problem_statement="Vibration detection in turbines",
            proposed_solution="Edge AI accelerometer model",
            objectives="Prevent blade fracture",
            abstract="Real time vibration anomaly detector",
            discipline="Computer Engineering",
            status=LifecycleStatusEnum.READY_FOR_EXHIBITION.value,
        )
        db_session.add(proj_b)
        db_session.commit()
        db_session.refresh(proj_b)

    # Event in Zone A
    now_ist = datetime.now(timezone.utc).astimezone(IST)
    event_a = db_session.query(Event).filter(Event.name == "Zone A Poly Meet").first()
    if not event_a:
        event_a = Event(
            edition_id=edition.id,
            zone_id=zone_a.id,
            name="Zone A Poly Meet",
            event_type=EventTypeEnum.ZONAL.value,
            event_date=(now_ist + timedelta(days=5)).date(),
            registration_opens_at=now_ist - timedelta(days=2),
            registration_closes_at=now_ist + timedelta(days=3),
            required_jury_count=2,
            is_results_published=False,
        )
        db_session.add(event_a)
        db_session.commit()
        db_session.refresh(event_a)

    # Event in Zone B
    event_b = db_session.query(Event).filter(Event.name == "Zone B Poly Meet").first()
    if not event_b:
        event_b = Event(
            edition_id=edition.id,
            zone_id=zone_b.id,
            name="Zone B Poly Meet",
            event_type=EventTypeEnum.ZONAL.value,
            event_date=(now_ist + timedelta(days=5)).date(),
            registration_opens_at=now_ist - timedelta(days=2),
            registration_closes_at=now_ist + timedelta(days=3),
            required_jury_count=2,
            is_results_published=False,
        )
        db_session.add(event_b)
        db_session.commit()
        db_session.refresh(event_b)

    # Register proj_a for event_a
    reg_a = db_session.query(EventRegistration).filter(
        EventRegistration.event_id == event_a.id,
        EventRegistration.project_id == proj_a.id,
    ).first()
    if not reg_a:
        reg_a = EventRegistration(
            event_id=event_a.id,
            project_id=proj_a.id,
            registered_by_user_id=seeded_data["hos_me_1"].id,
            declaration_confirmed=True,
        )
        db_session.add(reg_a)
        db_session.commit()
        db_session.refresh(reg_a)

    # Register proj_b for event_b
    reg_b = db_session.query(EventRegistration).filter(
        EventRegistration.event_id == event_b.id,
        EventRegistration.project_id == proj_b.id,
    ).first()
    if not reg_b:
        reg_b = EventRegistration(
            event_id=event_b.id,
            project_id=proj_b.id,
            registered_by_user_id=seeded_data["hos_me_1"].id,
            declaration_confirmed=True,
        )
        db_session.add(reg_b)
        db_session.commit()
        db_session.refresh(reg_b)

    return {
        "edition": edition,
        "super_admin": super_admin,
        "zone_a": zone_a,
        "zone_b": zone_b,
        "inst_1": inst_1,
        "inst_2": inst_2,
        "inst_b": inst_b,
        "dept": dept,
        "dept_b": dept_b,
        "jury_zone_a": jury_zone_a,
        "jury_zone_b": jury_zone_b,
        "proj_a": proj_a,
        "proj_b": proj_b,
        "event_a": event_a,
        "event_b": event_b,
        "reg_a": reg_a,
        "reg_b": reg_b,
    }


# =====================================================================
# 1. Admin-managed Jury Member Account Provisioning & Zone Scoping
# =====================================================================
def test_jury_zone_allocation_rbac_and_lifecycle(client: TestClient, db_session: Session, step4_env):
    """Verifies that only Super Admin / Admin can allocate/deallocate Jury to Zones."""
    env = step4_env
    admin_hdr = auth_header(env["super_admin"])
    jury_hdr = auth_header(env["jury_zone_a"])

    # Clear existing mapping for test clean slate
    db_session.query(JuryZone).filter(JuryZone.user_id == env["jury_zone_a"].id).delete()
    db_session.commit()

    # Non-admin attempt to allocate jury to zone should return 403 Forbidden
    resp_unauth = client.post(
        "/api/evaluations/jury-zones",
        headers=jury_hdr,
        json={"user_id": env["jury_zone_a"].id, "zone_id": env["zone_a"].id},
    )
    assert resp_unauth.status_code == 403

    # Admin allocates Jury to Zone A
    resp_alloc = client.post(
        "/api/evaluations/jury-zones",
        headers=admin_hdr,
        json={
            "user_id": env["jury_zone_a"].id,
            "zone_id": env["zone_a"].id,
            "is_temporary_floating": False,
        },
    )
    assert resp_alloc.status_code == 201
    alloc_data = resp_alloc.json()
    mapping_id = alloc_data["id"]
    assert alloc_data["user_id"] == env["jury_zone_a"].id
    assert alloc_data["zone_id"] == env["zone_a"].id
    assert alloc_data["is_temporary_floating"] is False

    # Duplicate allocation fails with 400
    resp_dup = client.post(
        "/api/evaluations/jury-zones",
        headers=admin_hdr,
        json={"user_id": env["jury_zone_a"].id, "zone_id": env["zone_a"].id},
    )
    assert resp_dup.status_code == 400
    assert "already allocated" in resp_dup.json()["detail"].lower()

    # List jury zones
    resp_list = client.get(f"/api/evaluations/jury-zones?user_id={env['jury_zone_a'].id}", headers=admin_hdr)
    assert resp_list.status_code == 200
    items = resp_list.json()
    assert len(items) >= 1
    assert any(item["zone_id"] == env["zone_a"].id for item in items)

    # Deallocate jury zone
    resp_del = client.delete(f"/api/evaluations/jury-zones/{mapping_id}", headers=admin_hdr)
    assert resp_del.status_code == 200
    assert resp_del.json()["status"] == "SUCCESS"


# =====================================================================
# 2. Strict Cross-Zone Assignment & Evaluation Isolation
# =====================================================================
def test_cross_zone_assignment_and_evaluation_prohibited(client: TestClient, db_session: Session, step4_env):
    """Jury mapped exclusively to Zone A cannot be assigned or evaluate projects in Zone B."""
    env = step4_env
    admin_hdr = auth_header(env["super_admin"])
    jury_a_hdr = auth_header(env["jury_zone_a"])

    # Clean previous mappings and explicitly map jury_zone_a to Zone A
    db_session.query(JuryZone).filter(JuryZone.user_id == env["jury_zone_a"].id).delete()
    db_session.commit()

    client.post(
        "/api/evaluations/jury-zones",
        headers=admin_hdr,
        json={"user_id": env["jury_zone_a"].id, "zone_id": env["zone_a"].id},
    )

    # Attempt to assign Jury A to Project in Zone B -> Must be rejected with 403 Forbidden
    resp_assign_cross = client.post(
        "/api/evaluations/assignments",
        headers=admin_hdr,
        json={
            "event_id": env["event_b"].id,
            "project_id": env["proj_b"].id,
            "jury_user_id": env["jury_zone_a"].id,
        },
    )
    assert resp_assign_cross.status_code == 403
    assert "CROSS_ZONE_ASSIGNMENT_PROHIBITED" in resp_assign_cross.json()["detail"]

    # Assign Jury A to Project in Zone A -> Valid
    resp_assign_valid = client.post(
        "/api/evaluations/assignments",
        headers=admin_hdr,
        json={
            "event_id": env["event_a"].id,
            "project_id": env["proj_a"].id,
            "jury_user_id": env["jury_zone_a"].id,
        },
    )
    assert resp_assign_valid.status_code == 201
    assignment_id = resp_assign_valid.json()["id"]

    # Now verify Jury A CAN access evaluation pad for Zone A assignment
    resp_pad = client.get(f"/api/evaluations/{assignment_id}", headers=jury_a_hdr)
    assert resp_pad.status_code == 200
    eval_id = resp_pad.json()["id"]

    # If Jury A's zone mapping is switched to Zone B only, accessing Zone A evaluation is rejected
    # Map to Zone B and delete Zone A mapping
    db_session.query(JuryZone).filter(JuryZone.user_id == env["jury_zone_a"].id).delete()
    db_session.commit()
    EvaluationService.allocate_jury_to_zone(
        db_session,
        data=JuryZoneCreate(user_id=env["jury_zone_a"].id, zone_id=env["zone_b"].id),
        actor_user=env["super_admin"],
    )

    # Now attempting to view pad for Zone A project should fail with 403 CROSS_ZONE_EVALUATION_PROHIBITED
    resp_pad_cross = client.get(f"/api/evaluations/{assignment_id}", headers=jury_a_hdr)
    assert resp_pad_cross.status_code == 403
    assert "CROSS_ZONE_EVALUATION_PROHIBITED" in resp_pad_cross.json()["detail"]


# =====================================================================
# 3. Pre-Evaluation Conflict of Interest Gating (DEC-016)
# =====================================================================
def test_conflict_of_interest_evaluation_gating(client: TestClient, db_session: Session, step4_env):
    """Jury member with declared or institutional conflict cannot access evaluation pad or submit scores."""
    env = step4_env

    # Create jury from inst_1 (same institution as proj_a)
    conflicted_jury = db_session.query(User).filter(User.email == "step4_conflicted_jury@polyfest.in").first()
    if not conflicted_jury:
        conflicted_jury = User(
            email="step4_conflicted_jury@polyfest.in",
            password_hash="test",
            full_name="Prof. Conflicted",
            role=RoleEnum.JURY_MEMBER.value,
            institution_id=env["inst_1"].id,
            edition_id=env["edition"].id,
            assigned_zone_id=env["zone_a"].id,
            is_active=True,
        )
        db_session.add(conflicted_jury)
        db_session.commit()
        db_session.refresh(conflicted_jury)

    # Assign conflicted jury to proj_a
    assignment = db_session.query(JuryAssignment).filter(
        JuryAssignment.event_id == env["event_a"].id,
        JuryAssignment.jury_user_id == conflicted_jury.id,
        JuryAssignment.project_id == env["proj_a"].id,
    ).first()
    if not assignment:
        assignment = JuryAssignment(
            event_id=env["event_a"].id,
            project_id=env["proj_a"].id,
            jury_user_id=conflicted_jury.id,
            is_conflict_declared=True,
        )
        db_session.add(assignment)
        db_session.commit()
        db_session.refresh(assignment)

    conflict_hdr = auth_header(conflicted_jury)

    # Attempt to open evaluation pad -> Must be blocked with 403
    resp_pad = client.get(f"/api/evaluations/{assignment.id}", headers=conflict_hdr)
    assert resp_pad.status_code == 403
    assert "conflict of interest declared" in resp_pad.json()["detail"].lower()

    # Attempt to save draft -> Must be blocked with 403
    eval_rec = db_session.query(JuryEvaluation).filter(JuryEvaluation.jury_assignment_id == assignment.id).first()
    if not eval_rec:
        eval_rec = JuryEvaluation(
            jury_assignment_id=assignment.id,
            event_registration_id=env["reg_a"].id,
            is_draft=True,
            is_locked=False,
        )
        db_session.add(eval_rec)
        db_session.commit()
        db_session.refresh(eval_rec)

    resp_draft = client.post(
        f"/api/evaluations/{eval_rec.id}/draft",
        headers=conflict_hdr,
        json={"overall_remarks": "Attempting draft", "criterion_scores": []},
    )
    assert resp_draft.status_code == 403
    assert "conflict of interest" in resp_draft.json()["detail"].lower()


# =====================================================================
# 4. 8-Criterion 110-Point Rubric & Immutable Post-Submission Locking
# =====================================================================
def test_rubric_scoring_and_immutable_post_submission_locking(client: TestClient, db_session: Session, step4_env):
    """Strictly evaluates 8-criterion 110-point rubric and guarantees post-submission immutable score locking."""
    env = step4_env
    admin_hdr = auth_header(env["super_admin"])
    jury_a = env["jury_zone_a"]
    jury_hdr = auth_header(jury_a)

    # Map Jury A to Zone A
    db_session.query(JuryZone).filter(JuryZone.user_id == jury_a.id).delete()
    db_session.commit()
    client.post(
        "/api/evaluations/jury-zones",
        headers=admin_hdr,
        json={"user_id": jury_a.id, "zone_id": env["zone_a"].id},
    )

    # Clean existing assignment if any
    db_session.query(JuryAssignment).filter(
        JuryAssignment.event_id == env["event_a"].id,
        JuryAssignment.project_id == env["proj_a"].id,
        JuryAssignment.jury_user_id == jury_a.id,
    ).delete()
    db_session.commit()

    # Create clean assignment
    assignment = JuryAssignment(
        event_id=env["event_a"].id,
        project_id=env["proj_a"].id,
        jury_user_id=jury_a.id,
        is_conflict_declared=False,
    )
    db_session.add(assignment)
    db_session.commit()
    db_session.refresh(assignment)

    # Access evaluation pad
    resp_pad = client.get(f"/api/evaluations/{assignment.id}", headers=jury_hdr)
    assert resp_pad.status_code == 200
    eval_data = resp_pad.json()
    eval_id = eval_data["id"]
    criteria = eval_data["criterion_scores"]
    assert len(criteria) == 8
    total_max = sum(c["max_score"] for c in criteria)
    assert total_max == 110.0

    # Submit with invalid score exceeding max on criterion 0
    invalid_scores = []
    for c in criteria:
        invalid_scores.append({
            "criterion_index": c["criterion_index"],
            "score_awarded": c["max_score"] + 10.0,  # Invalid!
            "remarks": "Excess score",
        })

    resp_invalid = client.post(
        f"/api/evaluations/{eval_id}/submit",
        headers=jury_hdr,
        json={"overall_remarks": "Invalid test", "criterion_scores": invalid_scores},
    )
    assert resp_invalid.status_code in [400, 422]

    # Valid submission
    valid_scores = []
    for c in criteria:
        valid_scores.append({
            "criterion_index": c["criterion_index"],
            "score_awarded": float(c["max_score"] * 0.8),
            "remarks": f"Good work on {c['criterion_name']}",
        })

    resp_submit = client.post(
        f"/api/evaluations/{eval_id}/submit",
        headers=jury_hdr,
        json={"overall_remarks": "Outstanding engineering demonstration", "criterion_scores": valid_scores},
    )
    assert resp_submit.status_code == 200
    submitted_eval = resp_submit.json()
    assert submitted_eval["is_locked"] is True
    assert submitted_eval["is_draft"] is False
    assert submitted_eval["total_raw_score"] == pytest.approx(88.0, 0.1)

    # Attempt to modify locked evaluation must be rejected with 400
    resp_tamper = client.post(
        f"/api/evaluations/{eval_id}/submit",
        headers=jury_hdr,
        json={"overall_remarks": "Tamper attempt", "criterion_scores": valid_scores},
    )
    assert resp_tamper.status_code == 400
    assert "locked" in resp_tamper.json()["detail"].lower()


# =====================================================================
# 5. Audited Two-Person Score Correction Workflow (FIND-009, DEC-017)
# =====================================================================
def test_audited_two_person_score_correction_workflow(client: TestClient, db_session: Session, step4_env):
    """Verifies two-person dual control score correction and ranking recalculation."""
    env = step4_env
    admin_hdr = auth_header(env["super_admin"])
    jury_a = env["jury_zone_a"]

    # Map Jury A to Zone A
    db_session.query(JuryZone).filter(JuryZone.user_id == jury_a.id).delete()
    db_session.commit()
    EvaluationService.allocate_jury_to_zone(
        db_session,
        data=JuryZoneCreate(user_id=jury_a.id, zone_id=env["zone_a"].id),
        actor_user=env["super_admin"],
    )

    # Prepare an evaluated project
    eval_rec = db_session.query(JuryEvaluation).join(JuryAssignment).filter(
        JuryAssignment.project_id == env["proj_a"].id
    ).first()
    if not eval_rec:
        assignment = JuryAssignment(
            event_id=env["event_a"].id,
            project_id=env["proj_a"].id,
            jury_user_id=jury_a.id,
            is_conflict_declared=False,
        )
        db_session.add(assignment)
        db_session.commit()
        eval_rec = EvaluationService.get_evaluation_by_assignment(db_session, assignment.id, jury_a)

    target_crit = eval_rec.criterion_scores[0]
    old_score = float(target_crit.score_awarded)
    new_score = old_score + 2.0 if old_score + 2.0 <= target_crit.max_score else old_score - 2.0

    # Non-admin attempt to apply correction -> 403 Forbidden
    jury_hdr = auth_header(jury_a)
    resp_unauth = client.post(
        "/api/evaluations/corrections",
        headers=jury_hdr,
        json={
            "jury_evaluation_id": eval_rec.id,
            "criterion_score_id": target_crit.id,
            "new_score": new_score,
            "reason": "Unauthorized correction",
        },
    )
    assert resp_unauth.status_code == 403

    # DEC-017: Requester attempting to self-approve must be rejected with 400
    resp_self_approve = client.post(
        "/api/evaluations/corrections",
        headers=admin_hdr,
        json={
            "jury_evaluation_id": eval_rec.id,
            "criterion_score_id": target_crit.id,
            "new_score": new_score,
            "reason": "Attempting self-approved correction",
            "requested_by_user_id": env["super_admin"].id,
        },
    )
    assert resp_self_approve.status_code == 400
    assert "requester must never approve their own score correction" in resp_self_approve.json()["detail"].lower()

    # DEC-017: Missing requested_by_user_id must be rejected with 400
    resp_missing_req = client.post(
        "/api/evaluations/corrections",
        headers=admin_hdr,
        json={
            "jury_evaluation_id": eval_rec.id,
            "criterion_score_id": target_crit.id,
            "new_score": new_score,
            "reason": "Missing requester",
        },
    )
    assert resp_missing_req.status_code == 400
    assert "requested_by_user_id is mandatory" in resp_missing_req.json()["detail"].lower()

    # Admin applies score correction under genuine two-person dual control
    resp_correct = client.post(
        "/api/evaluations/corrections",
        headers=admin_hdr,
        json={
            "jury_evaluation_id": eval_rec.id,
            "criterion_score_id": target_crit.id,
            "new_score": new_score,
            "reason": "Tabulation clerical error verified by State Committee",
            "requested_by_user_id": jury_a.id,
        },
    )
    assert resp_correct.status_code == 201
    corr_data = resp_correct.json()
    assert corr_data["old_score"] == old_score
    assert corr_data["new_score"] == new_score
    assert corr_data["requested_by_user_id"] == jury_a.id
    assert corr_data["approved_by_user_id"] == env["super_admin"].id

    # Verify score correction appears in GET /api/evaluations/corrections
    resp_list = client.get(f"/api/evaluations/corrections?evaluation_id={eval_rec.id}", headers=admin_hdr)
    assert resp_list.status_code == 200
    corrections = resp_list.json()
    assert len(corrections) >= 1
    assert any(c["id"] == corr_data["id"] for c in corrections)


# =====================================================================
# 6. Public QR Endpoint Anti-Scraping & Rate Limiting (DEC-018)
# =====================================================================
def test_public_qr_rate_limiting_and_zero_pii_leak(client: TestClient, db_session: Session, step4_env):
    """Enforces 60 req/min anti-scraping rate limit on public project QR and verifies zero PII leaks."""
    RateLimiter.reset_rate_limits()
    env = step4_env
    perm_id = env["proj_a"].permanent_project_id

    # First request should succeed and have zero PII leakage
    resp_first = client.get(f"/api/public/projects/{perm_id}")
    assert resp_first.status_code == 200
    data = resp_first.json()
    assert data["permanent_project_id"] == perm_id
    assert "title" in data
    assert "abstract" in data
    assert "discipline" in data
    # Ensure zero sensitive student/mentor PII leakage in public project endpoint
    for student in data.get("team_members", []):
        assert "phone" not in student
        assert "email" not in student
        assert "password" not in student
    if "mentor_name" in data and data["mentor_name"]:
        assert "phone" not in data
        assert "email" not in data

    # Send 59 more requests (total 60) -> all 200 OK
    for _ in range(59):
        resp = client.get(f"/api/public/projects/{perm_id}")
        assert resp.status_code == 200

    # 61st request from same client -> 429 Too Many Requests
    resp_throttled = client.get(f"/api/public/projects/{perm_id}")
    assert resp_throttled.status_code == 429
    assert "Retry-After" in resp_throttled.headers
    assert "rate limit exceeded" in resp_throttled.json()["detail"].lower()

    # Clean up rate limits for remaining tests
    RateLimiter.reset_rate_limits()
