import pytest
from datetime import datetime, timezone, timedelta, date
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
from app.models.evaluation import JuryAssignment, JuryEvaluation, CriterionScore, ScoreCorrection, JuryZone, EventAward
from app.services.evaluation_service import EvaluationService
from app.services.project_service import ProjectService
from app.schemas.master import (
    JuryZoneCreate,
    StateQualificationConfig,
    StateAutoPipelineRequest,
    ScoreCorrectionCreate,
    EventAwardCreate,
    CriterionScoreInput,
    JuryEvaluationSave,
)


IST = timezone(timedelta(hours=5, minutes=30), name="IST")


def auth_header(user: User) -> dict:
    token = create_access_token({"sub": str(user.id), "role": user.role})
    return {"Authorization": f"Bearer {token}"}


@pytest.fixture
def step5_env(db_session: Session, seeded_data: dict):
    """Fixture providing setup for Step 5 state finale and automated operations testing."""
    RateLimiter.reset_rate_limits()

    edition = seeded_data["edition"]
    super_admin = seeded_data["super_admin"]
    admin = seeded_data["admin"]
    state_director = seeded_data["state_director"]
    zone_a = seeded_data["zone_bc"]
    inst_1 = seeded_data["inst_1"]
    inst_2 = seeded_data["inst_2"]
    dept_cs = seeded_data["dept_cs_1"]
    dept_me = seeded_data["dept_me_1"]
    hos_cs = seeded_data["hos_cs_1"]
    hos_me = seeded_data["hos_me_1"]
    jury = seeded_data["jury_user"]

    # Allocate jury to Zone A
    db_session.query(JuryZone).filter(JuryZone.user_id == jury.id).delete()
    db_session.commit()
    EvaluationService.allocate_jury_to_zone(
        db_session,
        data=JuryZoneCreate(user_id=jury.id, zone_id=zone_a.id),
        actor_user=super_admin,
    )

    # 1. Zonal Event
    zonal_ev = Event(
        edition_id=edition.id,
        zone_id=zone_a.id,
        event_type=EventTypeEnum.ZONAL.value,
        name="Step 5 Zonal Championship 2026",
        event_date=date(2026, 11, 20),
        registration_opens_at=datetime.now(timezone.utc) - timedelta(days=5),
        registration_closes_at=datetime.now(timezone.utc) + timedelta(days=5),
        required_jury_count=1,
    )
    db_session.add(zonal_ev)

    # 2. State Event
    state_ev = Event(
        edition_id=edition.id,
        zone_id=None,
        event_type=EventTypeEnum.STATE.value,
        name="Step 5 State Grand Finale 2026",
        event_date=date(2026, 12, 10),
        registration_opens_at=datetime.now(timezone.utc) - timedelta(days=2),
        registration_closes_at=datetime.now(timezone.utc) + timedelta(days=10),
        required_jury_count=1,
    )
    db_session.add(state_ev)
    db_session.commit()
    db_session.refresh(zonal_ev)
    db_session.refresh(state_ev)

    # 3. Create 3 test projects
    # Project 1: CS Discipline, high score
    proj_1 = Project(
        edition_id=edition.id,
        institution_id=inst_1.id,
        department_id=dept_cs.id,
        hos_user_id=hos_cs.id,
        title="AI Autonomous Grid Controller",
        problem_statement="Power grid frequency instability under renewable penetration.",
        proposed_solution="Decentralized reinforcement learning for battery storage synchronization.",
        objectives="Maintain frequency within +/- 0.05 Hz bounds.",
        abstract="Novel autonomous control system for microgrids using multi-agent RL.",
        discipline="Computer Science & Engineering",
        status=LifecycleStatusEnum.APPROVED_FOR_DEVELOPMENT.value,
        permanent_project_id="26-PTC-BC-0901",
        qr_code_url="/static/qr/26-PTC-BC-0901.png",
        prototype_built_milestone=True,
    )
    db_session.add(proj_1)
    db_session.flush()

    s1 = StudentMember(project_id=proj_1.id, full_name="Kavya M", enrollment_no="26CS01", sequence_order=1)
    s2 = StudentMember(project_id=proj_1.id, full_name="Rohit S", enrollment_no="26CS02", sequence_order=2)
    s3 = StudentMember(project_id=proj_1.id, full_name="Deepa V", enrollment_no="26CS03", sequence_order=3)
    m1 = Mentor(project_id=proj_1.id, full_name="Dr. Ramanathan", email="ram@gpt01.ac.in", phone="9876543210", designation="Associate Professor")
    db_session.add_all([s1, s2, s3, m1])

    # Project 2: CS Discipline, medium score
    proj_2 = Project(
        edition_id=edition.id,
        institution_id=inst_1.id,
        department_id=dept_cs.id,
        hos_user_id=hos_cs.id,
        title="AI Autonomous Grid Monitor",
        problem_statement="Manual telemetry delays in anomaly detection.",
        proposed_solution="Real-time optical sensor array streaming to edge inference.",
        objectives="Real-time alert delivery within 200 milliseconds.",
        abstract="Edge monitoring unit for substations using computer vision.",
        discipline="Computer Science & Engineering",
        status=LifecycleStatusEnum.APPROVED_FOR_DEVELOPMENT.value,
        permanent_project_id="26-PTC-BC-0902",
        qr_code_url="/static/qr/26-PTC-BC-0902.png",
        prototype_built_milestone=True,
    )
    db_session.add(proj_2)
    db_session.flush()

    s4 = StudentMember(project_id=proj_2.id, full_name="Suresh K", enrollment_no="26CS04", sequence_order=1)
    s5 = StudentMember(project_id=proj_2.id, full_name="Anil P", enrollment_no="26CS05", sequence_order=2)
    s6 = StudentMember(project_id=proj_2.id, full_name="Bhavana R", enrollment_no="26CS06", sequence_order=3)
    m2 = Mentor(project_id=proj_2.id, full_name="Prof. Lalitha", email="lalitha@gpt01.ac.in", phone="9876543211", designation="Assistant Professor")
    db_session.add_all([s4, s5, s6, m2])

    # Project 3: Mechanical Discipline
    proj_3 = Project(
        edition_id=edition.id,
        institution_id=inst_1.id,
        department_id=dept_me.id,
        hos_user_id=hos_me.id,
        title="Solar Desalination Thermo Concentrator",
        problem_statement="High energy consumption in conventional thermal desalination.",
        proposed_solution="Multi-effect parabolic trough concentrating solar still.",
        objectives="Produce 50L potable water per day per module.",
        abstract="Renewable thermal desalination device with integrated heat recovery.",
        discipline="Mechanical Engineering",
        status=LifecycleStatusEnum.APPROVED_FOR_DEVELOPMENT.value,
        permanent_project_id="26-PTC-BC-0903",
        qr_code_url="/static/qr/26-PTC-BC-0903.png",
        prototype_built_milestone=True,
    )
    db_session.add(proj_3)
    db_session.flush()

    s7 = StudentMember(project_id=proj_3.id, full_name="Gautam N", enrollment_no="26ME01", sequence_order=1)
    s8 = StudentMember(project_id=proj_3.id, full_name="Divya P", enrollment_no="26ME02", sequence_order=2)
    s9 = StudentMember(project_id=proj_3.id, full_name="Harish B", enrollment_no="26ME03", sequence_order=3)
    m3 = Mentor(project_id=proj_3.id, full_name="Dr. Venkat", email="venkat@gpt01.ac.in", phone="9876543212", designation="Professor")
    db_session.add_all([s7, s8, s9, m3])

    # Register all 3 to Zonal Event
    reg_1 = EventRegistration(
        event_id=zonal_ev.id,
        project_id=proj_1.id,
        registered_by_user_id=hos_cs.id,
        registration_status="CONFIRMED",
        declaration_confirmed=True,
    )
    reg_2 = EventRegistration(
        event_id=zonal_ev.id,
        project_id=proj_2.id,
        registered_by_user_id=hos_cs.id,
        registration_status="CONFIRMED",
        declaration_confirmed=True,
    )
    reg_3 = EventRegistration(
        event_id=zonal_ev.id,
        project_id=proj_3.id,
        registered_by_user_id=hos_me.id,
        registration_status="CONFIRMED",
        declaration_confirmed=True,
    )
    db_session.add_all([reg_1, reg_2, reg_3])
    db_session.commit()

    # Assign Jury and score projects
    # Project 1: total score 100.0
    ja_1 = JuryAssignment(event_id=zonal_ev.id, project_id=proj_1.id, jury_user_id=jury.id)
    # Project 2: total score 85.0
    ja_2 = JuryAssignment(event_id=zonal_ev.id, project_id=proj_2.id, jury_user_id=jury.id)
    # Project 3: total score 92.0
    ja_3 = JuryAssignment(event_id=zonal_ev.id, project_id=proj_3.id, jury_user_id=jury.id)
    db_session.add_all([ja_1, ja_2, ja_3])
    db_session.commit()

    def submit_eval(ja, total_score):
        eval_rec = EvaluationService.get_evaluation_by_assignment(db_session, ja.id, jury)
        # 8 criteria: C1=30, C2=20, C3=15, C4=15, C5=10, C6=10, C7=5, C8=5 (total 110)
        # Distribute proportional to total_score / 110.0
        ratio = total_score / 110.0
        max_scores = [30.0, 20.0, 15.0, 15.0, 10.0, 10.0, 5.0, 5.0]
        scores = []
        for i, cs in enumerate(eval_rec.criterion_scores):
            scores.append(CriterionScoreInput(criterion_index=cs.criterion_index, score_awarded=round(max_scores[i] * ratio, 2)))
        EvaluationService.submit_evaluation(
            db_session,
            eval_rec.id,
            data=JuryEvaluationSave(criterion_scores=scores, overall_remarks="Solid execution"),
            user=jury,
        )

    submit_eval(ja_1, 100.0)
    submit_eval(ja_2, 85.0)
    submit_eval(ja_3, 92.0)

    # Compute rankings
    EvaluationService.calculate_event_rankings(db_session, zonal_ev.id)

    return {
        "edition": edition,
        "super_admin": super_admin,
        "admin": admin,
        "state_director": state_director,
        "hos_cs": hos_cs,
        "hos_me": hos_me,
        "jury": jury,
        "zonal_event": zonal_ev,
        "state_event": state_ev,
        "proj_1": proj_1,
        "proj_2": proj_2,
        "proj_3": proj_3,
        "s1": s1,
    }


# =====================================================================
# 1. DEC-017 Genuine Two-Person Separation Verification
# =====================================================================
def test_dec017_genuine_two_person_separation_enforced(client: TestClient, db_session: Session, step5_env):
    """Enforces that requester and approver are strictly distinct users (DEC-017)."""
    env = step5_env
    super_admin = env["super_admin"]
    admin = env["admin"]
    jury = env["jury"]
    admin_hdr = auth_header(super_admin)

    # Fetch a criterion score record
    eval_rec = db_session.query(JuryEvaluation).first()
    crit = eval_rec.criterion_scores[0]
    old_score = float(crit.score_awarded)
    new_score = old_score - 1.0 if old_score > 5.0 else old_score + 1.0

    # 1. Requester attempting to self-approve must be rejected with 400
    resp_self = client.post(
        "/api/evaluations/corrections",
        headers=admin_hdr,
        json={
            "criterion_score_id": crit.id,
            "new_score": new_score,
            "reason": "Self-approval attempt",
            "requested_by_user_id": super_admin.id,
        },
    )
    assert resp_self.status_code == 400
    assert "requester must never approve their own score correction" in resp_self.json()["detail"].lower()

    # 2. Missing requester must be rejected with 400
    resp_missing = client.post(
        "/api/evaluations/corrections",
        headers=admin_hdr,
        json={
            "criterion_score_id": crit.id,
            "new_score": new_score,
            "reason": "Missing requester attempt",
        },
    )
    assert resp_missing.status_code == 400
    assert "requested_by_user_id is mandatory" in resp_missing.json()["detail"].lower()

    # 3. Legitimate two-person separation (Admin requests, Super Admin approves) succeeds
    resp_valid = client.post(
        "/api/evaluations/corrections",
        headers=admin_hdr,
        json={
            "criterion_score_id": crit.id,
            "new_score": new_score,
            "reason": "Audited clerical recalculation requested by operational admin",
            "requested_by_user_id": admin.id,
        },
    )
    assert resp_valid.status_code == 201
    data = resp_valid.json()
    assert data["old_score"] == old_score
    assert data["new_score"] == new_score
    assert data["requested_by_user_id"] == admin.id
    assert data["approved_by_user_id"] == super_admin.id


# =====================================================================
# 2. State Qualification Engine & Discipline-Wise Quotas (DEC-005, DEC-006)
# =====================================================================
def test_state_qualification_overall_and_by_discipline(client: TestClient, db_session: Session, step5_env):
    """Verifies configurable state qualification engine by overall zone rank and discipline."""
    env = step5_env
    admin_hdr = auth_header(env["admin"])
    zonal_ev = env["zonal_event"]

    # 1. Overall Top-2 per zone (Projects 1 and 3 should qualify based on scores 100 and 92)
    resp_overall = client.post(
        "/api/evaluations/state-qualification",
        headers=admin_hdr,
        json={
            "zonal_event_id": zonal_ev.id,
            "top_k_per_zone": 2,
            "min_score_threshold": 75.0,
            "by_discipline": False,
        },
    )
    assert resp_overall.status_code == 200
    results = resp_overall.json()
    assert len(results) == 3
    qualified_ids = [r["project_id"] for r in results if r["qualified"]]
    assert len(qualified_ids) == 2
    assert env["proj_1"].id in qualified_ids
    assert env["proj_3"].id in qualified_ids
    assert env["proj_2"].id not in qualified_ids

    # 2. By Discipline Top-1 (Project 1 for CS, Project 3 for ME)
    resp_disc = client.post(
        "/api/evaluations/state-qualification",
        headers=admin_hdr,
        json={
            "zonal_event_id": zonal_ev.id,
            "top_k_per_zone": 1,
            "by_discipline": True,
        },
    )
    assert resp_disc.status_code == 200
    results_disc = resp_disc.json()
    qual_disc_ids = [r["project_id"] for r in results_disc if r["qualified"]]
    assert len(qual_disc_ids) == 2
    assert env["proj_1"].id in qual_disc_ids  # Top CS
    assert env["proj_3"].id in qual_disc_ids  # Top ME


# =====================================================================
# 3. Automated State Registration Pipeline (FIND-014, Category C.1)
# =====================================================================
def test_automated_state_registration_pipeline(client: TestClient, db_session: Session, step5_env):
    """Verifies batch automated state registration of qualified finalists into Grand Finale."""
    env = step5_env
    admin_hdr = auth_header(env["admin"])
    director_hdr = auth_header(env["state_director"])
    zonal_ev = env["zonal_event"]
    state_ev = env["state_event"]

    # Run qualification first to ensure projects are qualified
    client.post(
        "/api/evaluations/state-qualification",
        headers=admin_hdr,
        json={"zonal_event_id": zonal_ev.id, "top_k_per_zone": 2},
    )

    # Non-authorized role attempt -> 403
    hos_hdr = auth_header(env["hos_cs"])
    resp_unauth = client.post(
        "/api/evaluations/state-registration/auto-pipeline",
        headers=hos_hdr,
        json={"zonal_event_id": zonal_ev.id, "state_event_id": state_ev.id},
    )
    assert resp_unauth.status_code == 403

    # State Director triggers automated state registration pipeline -> 201 Created
    resp_pipeline = client.post(
        "/api/evaluations/state-registration/auto-pipeline",
        headers=director_hdr,
        json={"zonal_event_id": zonal_ev.id, "state_event_id": state_ev.id},
    )
    assert resp_pipeline.status_code == 201
    regs = resp_pipeline.json()
    assert len(regs) == 2
    # Verify permanent project IDs and QR codes are preserved
    registered_pids = [r["permanent_project_id"] for r in regs]
    assert env["proj_1"].permanent_project_id in registered_pids
    assert env["proj_3"].permanent_project_id in registered_pids

    # Duplicate run is idempotent (does not create duplicate registrations)
    resp_repeat = client.post(
        "/api/evaluations/state-registration/auto-pipeline",
        headers=admin_hdr,
        json={"zonal_event_id": zonal_ev.id, "state_event_id": state_ev.id},
    )
    assert resp_repeat.status_code == 201
    assert len(resp_repeat.json()) == 0  # 0 new registrations created


# =====================================================================
# 4. State Director Role & Executive Oversight (STATE_DIRECTOR, Category C.3)
# =====================================================================
def test_state_director_executive_oversight_and_score_corrections(client: TestClient, db_session: Session, step5_env):
    """Verifies State Director statewide oversight and score correction dual authorization."""
    env = step5_env
    director_hdr = auth_header(env["state_director"])
    admin = env["admin"]

    # 1. State Director can authorize score corrections requested by Admin
    eval_rec = db_session.query(JuryEvaluation).first()
    crit = eval_rec.criterion_scores[1]
    old_score = float(crit.score_awarded)
    new_score = old_score + 1.0 if old_score + 1.0 <= crit.max_score else old_score - 1.0

    resp_corr = client.post(
        "/api/evaluations/corrections",
        headers=director_hdr,
        json={
            "criterion_score_id": crit.id,
            "new_score": new_score,
            "reason": "State Director approved recalculation following audit committee review",
            "requested_by_user_id": admin.id,
        },
    )
    assert resp_corr.status_code == 201
    assert resp_corr.json()["approved_by_user_id"] == env["state_director"].id

    # 2. State Director cannot perform operational project creation
    resp_create = client.post(
        "/api/projects",
        headers=director_hdr,
        json={
            "title": "Director Project Attempt",
            "problem_statement": "Invalid operation",
            "proposed_solution": "Invalid operation",
            "objectives": "Invalid operation",
            "abstract": "Invalid operation",
            "discipline": "Computer Science",
            "institution_id": 1,
            "department_id": 1,
            "students": [],
            "mentor": {"name": "Test", "email": "test@test.com", "phone": "1234567890", "designation": "Prof"},
        },
    )
    assert resp_create.status_code == 403


# =====================================================================
# 5. Automated Weekly Progress Overdue Reminder Runner (Category D.3, DEC-013)
# =====================================================================
def test_automated_weekly_progress_overdue_reminder_runner(client: TestClient, db_session: Session, step5_env):
    """Verifies batch runner detecting overdue development projects and dispatching reminders."""
    env = step5_env
    admin_hdr = auth_header(env["admin"])
    director_hdr = auth_header(env["state_director"])
    proj = env["proj_1"]

    # Set project created_at to 10 days ago with zero progress updates -> overdue!
    proj.created_at = datetime.now(timezone.utc) - timedelta(days=10)
    db_session.commit()

    # Trigger overdue reminder batch runner
    resp_runner = client.post(
        "/api/projects/dispatch-overdue-reminders",
        headers=director_hdr,
    )
    assert resp_runner.status_code == 200
    data = resp_runner.json()
    assert "total_active_scanned" in data
    assert data["overdue_reminded_count"] >= 1
    reminded_pids = [r["project_id"] for r in data["reminded_projects"]]
    assert proj.id in reminded_pids


# =====================================================================
# 6. Automated Duplicate Project Detection Screening (FIND-020, DEC-021)
# =====================================================================
def test_automated_duplicate_project_screening(client: TestClient, db_session: Session, step5_env):
    """Verifies duplicate screening engine for USN collisions and title similarities."""
    env = step5_env
    admin_hdr = auth_header(env["admin"])

    # Project 1 and Project 2 have title similarity:
    # 'AI Autonomous Grid Controller' vs 'AI Autonomous Grid Monitor'
    resp_check = client.get(
        f"/api/projects/{env['proj_1'].id}/duplicate-check?similarity_threshold=0.4",
        headers=admin_hdr,
    )
    assert resp_check.status_code == 200
    data = resp_check.json()
    assert data["has_potential_duplicate"] is True
    assert len(data["title_similarities"]) >= 1
    sim_match = data["title_similarities"][0]
    assert sim_match["conflicting_project_id"] == env["proj_2"].id
    assert sim_match["similarity_score"] >= 0.4


# =====================================================================
# 7. Student Member Substitution Amendment Workflow (FIND-017, DEC-012)
# =====================================================================
def test_student_member_substitution_workflow(client: TestClient, db_session: Session, step5_env):
    """Verifies audited student member substitution with formal justification."""
    env = step5_env
    hos_hdr = auth_header(env["hos_cs"])
    proj = env["proj_1"]
    old_student = env["s1"]

    # 1. Missing or short reason -> 400 Bad Request
    resp_invalid = client.post(
        f"/api/projects/{proj.id}/substitute-member",
        headers=hos_hdr,
        json={
            "old_student_id": old_student.id,
            "new_name": "Meera Rao",
            "new_roll_number": "26CS99",
            "reason": "Sick",  # Less than 5 chars
        },
    )
    assert resp_invalid.status_code == 400
    assert "at least 5 characters" in resp_invalid.json()["detail"].lower()

    # 2. Legitimate substitution with formal justification -> 200 OK
    resp_sub = client.post(
        f"/api/projects/{proj.id}/substitute-member",
        headers=hos_hdr,
        json={
            "old_student_id": old_student.id,
            "new_name": "Meera Rao",
            "new_roll_number": "26CS99",
            "new_email": "meera@gpt01.ac.in",
            "new_phone": "9123456789",
            "new_semester": 5,
            "reason": "Original student transferred to Vijayawada Central Polytechnic",
        },
    )
    assert resp_sub.status_code == 200
    data = resp_sub.json()
    assert data["full_name"] == "Meera Rao"
    assert data["enrollment_no"] == "26CS99"
    assert data["email"] == "meera@gpt01.ac.in"

    # Verify database state
    db_session.refresh(old_student)
    assert old_student.full_name == "Meera Rao"
    assert old_student.enrollment_no == "26CS99"


# =====================================================================
# 8. State Grand Finale Awards Management (REQ-034, Category A.24)
# =====================================================================
def test_state_grand_finale_awards_assignment(client: TestClient, db_session: Session, step5_env):
    """Verifies official award assignment and title reflection on event registration."""
    env = step5_env
    admin_hdr = auth_header(env["admin"])
    state_ev = env["state_event"]
    proj = env["proj_1"]

    # Ensure project is registered in state event
    state_reg = EventRegistration(
        event_id=state_ev.id,
        project_id=proj.id,
        registered_by_user_id=env["admin"].id,
        declaration_confirmed=True,
    )
    db_session.add(state_reg)
    db_session.commit()

    # Assign First Prize Award
    resp_award = client.post(
        "/api/evaluations/awards",
        headers=admin_hdr,
        json={
            "event_id": state_ev.id,
            "project_id": proj.id,
            "award_name": "State First Prize - Gold Medal",
            "award_category": "Overall State Winner",
            "rank": 1,
            "citation": "Outstanding autonomous grid control innovation with proven prototype.",
        },
    )
    assert resp_award.status_code == 201
    award_data = resp_award.json()
    assert award_data["award_name"] == "State First Prize - Gold Medal"
    assert award_data["rank"] == 1

    # Verify title reflection on registration
    db_session.refresh(state_reg)
    assert state_reg.award_title == "State First Prize - Gold Medal"
