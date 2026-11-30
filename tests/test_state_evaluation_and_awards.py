import os
from datetime import datetime, date, timezone, timedelta
import pytest
from fastapi.testclient import TestClient
from sqlalchemy.orm import Session

from app.core.security import RoleEnum, create_access_token
from app.models.edition import Edition
from app.models.geography import Zone, District
from app.models.institution import Institution, Department
from app.models.user import User
from app.models.project import Project, StudentMember, Mentor, ProgressUpdate, LifecycleStatusEnum
from app.models.event import Event, EventRegistration, EventTypeEnum
from app.models.evaluation import JuryAssignment, JuryEvaluation, CriterionScore, ScoreCorrection, EventAward
from app.services.evaluation_service import EvaluationService

IST = timezone(timedelta(hours=5, minutes=30), name="IST")


@pytest.fixture
def phase8_test_env(db_session: Session, seeded_data: dict):
    edition = seeded_data["edition"]
    inst_1 = seeded_data["inst_1"]
    inst_2 = seeded_data["inst_2"]
    dept = seeded_data["dept_me_1"]
    super_admin = seeded_data["super_admin"]
    hos_user = seeded_data["hos_me_1"]
    jury1 = seeded_data["jury_user"]
    jury1.institution_id = inst_2.id
    db_session.commit()

    # Second jury member (belongs to inst_2)
    jury2 = db_session.query(User).filter(User.email == "p8_jury2@polyfest.in").first()
    if not jury2:
        jury2 = User(
            email="p8_jury2@polyfest.in",
            password_hash="test",
            full_name="External Jury Prof. Anita",
            role=RoleEnum.JURY_MEMBER.value,
            institution_id=inst_2.id,
            edition_id=edition.id,
            is_active=True,
        )
        db_session.add(jury2)
        db_session.commit()
        db_session.refresh(jury2)

    # Jury member with conflict (belongs to inst_1)
    jury_conflict = db_session.query(User).filter(User.email == "p8_jury_conflict@polyfest.in").first()
    if not jury_conflict:
        jury_conflict = User(
            email="p8_jury_conflict@polyfest.in",
            password_hash="test",
            full_name="Internal Jury Prof. Kumar",
            role=RoleEnum.JURY_MEMBER.value,
            institution_id=inst_1.id,
            edition_id=edition.id,
            is_active=True,
        )
        db_session.add(jury_conflict)
        db_session.commit()
        db_session.refresh(jury_conflict)

    return {
        "edition": edition,
        "zone": seeded_data["zone_bc"],
        "inst1": inst_1,
        "inst2": inst_2,
        "dept": dept,
        "super_admin": super_admin,
        "jury1": jury1,
        "jury2": jury2,
        "jury_conflict": jury_conflict,
        "hos_user": hos_user,
    }


def auth_header(user: User) -> dict:
    token = create_access_token({"sub": str(user.id), "role": user.role})
    return {"Authorization": f"Bearer {token}"}


def test_state_event_scheduling_and_configuration(client: TestClient, db_session: Session, phase8_test_env):
    env = phase8_test_env
    admin_headers = auth_header(env["super_admin"])

    now_ist = datetime.now(timezone.utc).astimezone(IST)
    event_date = (now_ist + timedelta(days=20)).date()
    reg_opens = (now_ist - timedelta(days=1)).replace(microsecond=0)
    reg_closes = (now_ist + timedelta(days=10)).replace(microsecond=0)

    payload = {
        "edition_id": env["edition"].id,
        "name": "Poly Techfest State Grand Finale 2027",
        "event_type": "STATE",
        "event_date": event_date.isoformat(),
        "registration_opens_at": reg_opens.isoformat(),
        "registration_closes_at": reg_closes.isoformat(),
        "required_jury_count": 2,
    }

    res = client.post("/api/admin/events", json=payload, headers=admin_headers)
    assert res.status_code == 201, res.text
    data = res.json()
    assert data["event_type"] == "STATE"
    assert data["required_jury_count"] == 2
    assert data["zone_id"] is None  # State event is statewide


def test_jury_assignment_and_conflict_handling(client: TestClient, db_session: Session, phase8_test_env):
    env = phase8_test_env
    admin_headers = auth_header(env["super_admin"])
    jury1_headers = auth_header(env["jury1"])

    now_ist = datetime.now(timezone.utc).astimezone(IST)
    event_date = (now_ist + timedelta(days=7)).date()
    reg_opens = (now_ist).replace(hour=0, minute=0, second=0, microsecond=0)
    reg_closes = (now_ist + timedelta(days=5)).replace(microsecond=0)

    zonal_ev = Event(
        edition_id=env["edition"].id,
        zone_id=env["zone"].id,
        event_type=EventTypeEnum.ZONAL.value,
        name="Western Zone Techfest Evaluation",
        event_date=event_date,
        registration_opens_at=reg_opens,
        registration_closes_at=reg_closes,
        required_jury_count=2,
    )
    db_session.add(zonal_ev)
    db_session.commit()
    db_session.refresh(zonal_ev)

    project = Project(
        edition_id=env["edition"].id,
        institution_id=env["inst1"].id,
        department_id=env["dept"].id,
        hos_user_id=env["hos_user"].id,
        permanent_project_id="26-PTC-WZ-8001",
        title="Automated Solar Seed Sowing Robot",
        problem_statement="Problem",
        proposed_solution="Solution",
        objectives="Objectives",
        abstract="Abstract",
        discipline="Mechanical",
        status=LifecycleStatusEnum.FUNCTIONAL_PROTOTYPE_BUILT.value,
        prototype_built_milestone=True,
    )
    db_session.add(project)
    db_session.commit()
    db_session.refresh(project)

    reg = EventRegistration(
        event_id=zonal_ev.id,
        project_id=project.id,
        registered_by_user_id=env["hos_user"].id,
        declaration_confirmed=True,
    )
    db_session.add(reg)
    db_session.commit()
    db_session.refresh(reg)

    # 1. Assign non-conflicting jury (inst2 evaluating inst1 project)
    assign_payload = {
        "event_id": zonal_ev.id,
        "jury_user_id": env["jury1"].id,
        "project_id": project.id,
    }
    res1 = client.post("/api/evaluations/assignments", json=assign_payload, headers=admin_headers)
    assert res1.status_code == 201, res1.text
    data1 = res1.json()
    assert data1["is_conflict_declared"] is False

    # 2. Assign conflicting jury (inst1 jury evaluating inst1 project)
    conflict_payload = {
        "event_id": zonal_ev.id,
        "jury_user_id": env["jury_conflict"].id,
        "project_id": project.id,
    }
    res2 = client.post("/api/evaluations/assignments", json=conflict_payload, headers=admin_headers)
    assert res2.status_code == 201, res2.text
    data2 = res2.json()
    assert data2["is_conflict_declared"] is True  # Conflict correctly flagged!

    # 3. Jury Member Multi-Tenant Scoping
    res_list = client.get("/api/evaluations/assignments", headers=jury1_headers)
    assert res_list.status_code == 200
    assignments = res_list.json()
    assert len(assignments) >= 1
    for a in assignments:
        assert a["jury_user_id"] == env["jury1"].id


def test_8_criterion_110_mark_rubric_and_draft_saving(client: TestClient, db_session: Session, phase8_test_env):
    env = phase8_test_env
    jury1_headers = auth_header(env["jury1"])

    now_ist = datetime.now(timezone.utc).astimezone(IST)
    event_date = (now_ist + timedelta(days=7)).date()
    zonal_ev = Event(
        edition_id=env["edition"].id,
        zone_id=env["zone"].id,
        event_type=EventTypeEnum.ZONAL.value,
        name="Western Zone Rubric Testing",
        event_date=event_date,
        registration_opens_at=now_ist,
        registration_closes_at=now_ist + timedelta(days=5),
        required_jury_count=2,
    )
    db_session.add(zonal_ev)
    db_session.commit()

    project = Project(
        edition_id=env["edition"].id,
        institution_id=env["inst1"].id,
        department_id=env["dept"].id,
        hos_user_id=env["hos_user"].id,
        permanent_project_id="26-PTC-WZ-8002",
        title="IoT Smart Irrigation System",
        problem_statement="Problem",
        proposed_solution="Solution",
        objectives="Objectives",
        abstract="Abstract",
        discipline="Mechanical",
        status=LifecycleStatusEnum.FUNCTIONAL_PROTOTYPE_BUILT.value,
        prototype_built_milestone=True,
    )
    db_session.add(project)
    db_session.commit()

    reg = EventRegistration(
        event_id=zonal_ev.id,
        project_id=project.id,
        registered_by_user_id=env["hos_user"].id,
        declaration_confirmed=True,
    )
    db_session.add(reg)
    db_session.commit()

    assignment = JuryAssignment(event_id=zonal_ev.id, jury_user_id=env["jury1"].id, project_id=project.id)
    db_session.add(assignment)
    db_session.commit()
    db_session.refresh(assignment)

    # 1. Fetch Evaluation scoring pad (auto-seeds 8 criteria)
    res_pad = client.get(f"/api/evaluations/{assignment.id}", headers=jury1_headers)
    assert res_pad.status_code == 200, res_pad.text
    eval_data = res_pad.json()
    assert len(eval_data["criterion_scores"]) == 8
    max_scores = sum(cs["max_score"] for cs in eval_data["criterion_scores"])
    assert max_scores == 110.00  # DEC-02 110-point raw score invariant

    eval_id = eval_data["id"]

    # 2. Test bounds rejection: criterion 1 has max 30.00, attempting to give 35.00
    invalid_draft = {
        "criterion_scores": [{"criterion_index": 1, "score_awarded": 35.00, "remarks": "Out of bounds"}],
        "overall_remarks": "Test bounds",
    }
    res_inv = client.post(f"/api/evaluations/{eval_id}/draft", json=invalid_draft, headers=jury1_headers)
    assert res_inv.status_code == 400
    assert "out of bounds" in res_inv.text.lower()

    # 3. Test valid draft save
    valid_draft = {
        "criterion_scores": [
            {"criterion_index": 1, "score_awarded": 25.50, "remarks": "Good relevance"},
            {"criterion_index": 2, "score_awarded": 18.00, "remarks": "Innovative"},
        ],
        "overall_remarks": "Promising project in draft state.",
    }
    res_draft = client.post(f"/api/evaluations/{eval_id}/draft", json=valid_draft, headers=jury1_headers)
    assert res_draft.status_code == 200
    d_data = res_draft.json()
    assert d_data["is_draft"] is True
    assert d_data["is_locked"] is False
    assert d_data["total_raw_score"] == 43.50


def test_evaluation_submission_and_immutable_locking(client: TestClient, db_session: Session, phase8_test_env):
    env = phase8_test_env
    jury1_headers = auth_header(env["jury1"])

    now_ist = datetime.now(timezone.utc).astimezone(IST)
    event_date = (now_ist + timedelta(days=7)).date()
    zonal_ev = Event(
        edition_id=env["edition"].id,
        zone_id=env["zone"].id,
        event_type=EventTypeEnum.ZONAL.value,
        name="Western Zone Locking Test",
        event_date=event_date,
        registration_opens_at=now_ist,
        registration_closes_at=now_ist + timedelta(days=5),
        required_jury_count=1,
    )
    db_session.add(zonal_ev)
    db_session.commit()

    project = Project(
        edition_id=env["edition"].id,
        institution_id=env["inst1"].id,
        department_id=env["dept"].id,
        hos_user_id=env["hos_user"].id,
        permanent_project_id="26-PTC-WZ-8003",
        title="EV Battery Swapping Station",
        problem_statement="Problem",
        proposed_solution="Solution",
        objectives="Objectives",
        abstract="Abstract",
        discipline="Mechanical",
        status=LifecycleStatusEnum.FUNCTIONAL_PROTOTYPE_BUILT.value,
        prototype_built_milestone=True,
    )
    db_session.add(project)
    db_session.commit()

    reg = EventRegistration(
        event_id=zonal_ev.id,
        project_id=project.id,
        registered_by_user_id=env["hos_user"].id,
        declaration_confirmed=True,
    )
    db_session.add(reg)
    db_session.commit()

    assignment = JuryAssignment(event_id=zonal_ev.id, jury_user_id=env["jury1"].id, project_id=project.id)
    db_session.add(assignment)
    db_session.commit()
    db_session.refresh(assignment)

    res_pad = client.get(f"/api/evaluations/{assignment.id}", headers=jury1_headers)
    eval_id = res_pad.json()["id"]

    # 1. Complete submit with all 8 criteria
    complete_submit = {
        "criterion_scores": [
            {"criterion_index": 1, "score_awarded": 28.00},
            {"criterion_index": 2, "score_awarded": 18.00},
            {"criterion_index": 3, "score_awarded": 14.00},
            {"criterion_index": 4, "score_awarded": 13.50},
            {"criterion_index": 5, "score_awarded": 9.00},
            {"criterion_index": 6, "score_awarded": 8.50},
            {"criterion_index": 7, "score_awarded": 4.50},
            {"criterion_index": 8, "score_awarded": 4.50},
        ],
        "overall_remarks": "Outstanding functional prototype demonstration.",
    }
    res_sub = client.post(f"/api/evaluations/{eval_id}/submit", json=complete_submit, headers=jury1_headers)
    assert res_sub.status_code == 200, res_sub.text
    sub_data = res_sub.json()
    assert sub_data["is_locked"] is True
    assert sub_data["is_draft"] is False
    assert sub_data["total_raw_score"] == 100.00

    # 2. Subsequent edit attempt must be REJECTED (REQ-028 immutable locking)
    res_locked = client.post(f"/api/evaluations/{eval_id}/submit", json=complete_submit, headers=jury1_headers)
    assert res_locked.status_code == 400
    assert "already submitted and locked" in res_locked.text.lower()


def test_score_aggregation_and_tie_breaker_cascade(client: TestClient, db_session: Session, phase8_test_env):
    env = phase8_test_env
    admin_headers = auth_header(env["super_admin"])
    jury1_headers = auth_header(env["jury1"])

    now_ist = datetime.now(timezone.utc).astimezone(IST)
    event_date = (now_ist + timedelta(days=7)).date()
    zonal_ev = Event(
        edition_id=env["edition"].id,
        zone_id=env["zone"].id,
        event_type=EventTypeEnum.ZONAL.value,
        name="Western Zone Tie Breaker Event",
        event_date=event_date,
        registration_opens_at=now_ist,
        registration_closes_at=now_ist + timedelta(days=5),
        required_jury_count=1,
    )
    db_session.add(zonal_ev)
    db_session.commit()

    def make_proj(code, title, p_scores):
        p = Project(
            edition_id=env["edition"].id,
            institution_id=env["inst1"].id,
            department_id=env["dept"].id,
            hos_user_id=env["hos_user"].id,
            permanent_project_id=f"26-PTC-WZ-{code}",
            title=title,
            problem_statement="Problem",
            proposed_solution="Solution",
            objectives="Objectives",
            abstract="Abstract",
            discipline="Mechanical",
            status=LifecycleStatusEnum.FUNCTIONAL_PROTOTYPE_BUILT.value,
            prototype_built_milestone=True,
        )
        db_session.add(p)
        db_session.commit()

        r = EventRegistration(
            event_id=zonal_ev.id,
            project_id=p.id,
            registered_by_user_id=env["hos_user"].id,
            declaration_confirmed=True,
        )
        db_session.add(r)
        db_session.commit()

        ja = JuryAssignment(event_id=zonal_ev.id, jury_user_id=env["jury1"].id, project_id=p.id)
        db_session.add(ja)
        db_session.commit()
        db_session.refresh(ja)

        pad = client.get(f"/api/evaluations/{ja.id}", headers=jury1_headers)
        eid = pad.json()["id"]

        c_scores = [
            {"criterion_index": 1, "score_awarded": p_scores["c1"]},
            {"criterion_index": 2, "score_awarded": p_scores["c2"]},
            {"criterion_index": 3, "score_awarded": p_scores["c3"]},
            {"criterion_index": 4, "score_awarded": p_scores["c4"]},
            {"criterion_index": 5, "score_awarded": p_scores["c5"]},
            {"criterion_index": 6, "score_awarded": p_scores["c6"]},
            {"criterion_index": 7, "score_awarded": p_scores["c7"]},
            {"criterion_index": 8, "score_awarded": p_scores["c8"]},
        ]
        client.post(f"/api/evaluations/{eid}/submit", json={"criterion_scores": c_scores}, headers=jury1_headers)
        return p

    # All total exactly 90.00
    pA = make_proj("901", "Project A", {"c1": 28.0, "c2": 18.0, "c3": 14.0, "c4": 12.0, "c5": 8.0, "c6": 5.0, "c7": 2.5, "c8": 2.5})
    pB = make_proj("902", "Project B", {"c1": 25.0, "c2": 20.0, "c3": 13.0, "c4": 14.0, "c5": 8.0, "c6": 5.0, "c7": 2.5, "c8": 2.5})
    pC = make_proj("903", "Project C", {"c1": 25.0, "c2": 19.0, "c3": 14.0, "c4": 14.0, "c5": 8.0, "c6": 5.0, "c7": 2.5, "c8": 2.5})
    pD = make_proj("904", "Project D", {"c1": 25.0, "c2": 19.0, "c3": 14.0, "c4": 14.0, "c5": 8.0, "c6": 5.0, "c7": 2.5, "c8": 2.5})

    # Recalculate rankings
    res_calc = client.post(f"/api/evaluations/events/{zonal_ev.id}/calculate-rankings", headers=admin_headers)
    assert res_calc.status_code == 200

    # Get results
    res_results = client.get(f"/api/evaluations/events/{zonal_ev.id}/results", headers=admin_headers)
    assert res_results.status_code == 200
    rankings = res_results.json()["rankings"]

    rank_map = {r["project_id"]: r["rank"] for r in rankings}

    # Project A should be Rank 1 (highest C1 = 28.0)
    assert rank_map[pA.id] == 1

    # Project B should be Rank 2 (C1 = 25.0, C2 = 20.0)
    assert rank_map[pB.id] == 2

    # Project C and Project D have identical scores across all tie-break metrics: both share Rank 3
    assert rank_map[pC.id] == 3
    assert rank_map[pD.id] == 3


def test_audited_score_correction_workflow(client: TestClient, db_session: Session, phase8_test_env):
    env = phase8_test_env
    admin_headers = auth_header(env["super_admin"])
    jury1_headers = auth_header(env["jury1"])

    now_ist = datetime.now(timezone.utc).astimezone(IST)
    event_date = (now_ist + timedelta(days=7)).date()
    zonal_ev = Event(
        edition_id=env["edition"].id,
        zone_id=env["zone"].id,
        event_type=EventTypeEnum.ZONAL.value,
        name="Western Zone Score Correction",
        event_date=event_date,
        registration_opens_at=now_ist,
        registration_closes_at=now_ist + timedelta(days=5),
        required_jury_count=1,
    )
    db_session.add(zonal_ev)
    db_session.commit()

    project = Project(
        edition_id=env["edition"].id,
        institution_id=env["inst1"].id,
        department_id=env["dept"].id,
        hos_user_id=env["hos_user"].id,
        permanent_project_id="26-PTC-WZ-8005",
        title="AI Crop Disease Detector",
        problem_statement="Problem",
        proposed_solution="Solution",
        objectives="Objectives",
        abstract="Abstract",
        discipline="Mechanical",
        status=LifecycleStatusEnum.FUNCTIONAL_PROTOTYPE_BUILT.value,
        prototype_built_milestone=True,
    )
    db_session.add(project)
    db_session.commit()

    reg = EventRegistration(
        event_id=zonal_ev.id,
        project_id=project.id,
        registered_by_user_id=env["hos_user"].id,
        declaration_confirmed=True,
    )
    db_session.add(reg)
    db_session.commit()

    ja = JuryAssignment(event_id=zonal_ev.id, jury_user_id=env["jury1"].id, project_id=project.id)
    db_session.add(ja)
    db_session.commit()
    db_session.refresh(ja)

    pad = client.get(f"/api/evaluations/{ja.id}", headers=jury1_headers)
    eval_id = pad.json()["id"]

    scores = [
        {"criterion_index": 1, "score_awarded": 20.0},
        {"criterion_index": 2, "score_awarded": 15.0},
        {"criterion_index": 3, "score_awarded": 10.0},
        {"criterion_index": 4, "score_awarded": 12.0},
        {"criterion_index": 5, "score_awarded": 8.0},
        {"criterion_index": 6, "score_awarded": 8.0},
        {"criterion_index": 7, "score_awarded": 4.0},
        {"criterion_index": 8, "score_awarded": 5.0},
    ]
    res_sub = client.post(f"/api/evaluations/{eval_id}/submit", json={"criterion_scores": scores}, headers=jury1_headers)
    assert res_sub.status_code == 200, res_sub.text

    eval_record = db_session.query(JuryEvaluation).filter(JuryEvaluation.id == eval_id).first()
    crit1 = [cs for cs in eval_record.criterion_scores if cs.criterion_index == 1][0]
    assert float(crit1.score_awarded) == 20.0

    # Super Admin authorizes correction from 20.00 to 28.00 requested by Jury 1
    corr_payload = {
        "criterion_score_id": crit1.id,
        "new_score": 28.00,
        "reason": "Authorized clerical rectification: corrected score slip transcription.",
        "requested_by_user_id": env["jury1"].id,
    }
    res_corr = client.post("/api/evaluations/corrections", json=corr_payload, headers=admin_headers)
    assert res_corr.status_code == 201, res_corr.text
    data_corr = res_corr.json()
    assert data_corr["old_score"] == 20.00
    assert data_corr["new_score"] == 28.00

    db_session.refresh(crit1)
    db_session.refresh(eval_record)
    assert float(crit1.score_awarded) == 28.00
    assert float(eval_record.total_raw_score) == (28.0 + 62.0)


def test_state_qualification_engine(client: TestClient, db_session: Session, phase8_test_env):
    env = phase8_test_env
    admin_headers = auth_header(env["super_admin"])

    now_ist = datetime.now(timezone.utc).astimezone(IST)
    event_date = (now_ist + timedelta(days=7)).date()
    zonal_ev = Event(
        edition_id=env["edition"].id,
        zone_id=env["zone"].id,
        event_type=EventTypeEnum.ZONAL.value,
        name="Western Zone Qualification Source",
        event_date=event_date,
        registration_opens_at=now_ist,
        registration_closes_at=now_ist + timedelta(days=5),
        required_jury_count=1,
    )
    db_session.add(zonal_ev)
    db_session.commit()

    projects = []
    for rank, score in [(1, 95.0), (2, 92.0), (3, 85.0)]:
        p = Project(
            edition_id=env["edition"].id,
            institution_id=env["inst1"].id,
            department_id=env["dept"].id,
            hos_user_id=env["hos_user"].id,
            permanent_project_id=f"26-PTC-WZ-QUAL-{rank}",
            title=f"Qualifying Project {rank}",
            problem_statement="Problem",
            proposed_solution="Solution",
            objectives="Objectives",
            abstract="Abstract",
            discipline="Mechanical",
            status=LifecycleStatusEnum.FUNCTIONAL_PROTOTYPE_BUILT.value,
            prototype_built_milestone=True,
        )
        db_session.add(p)
        db_session.commit()

        r = EventRegistration(
            event_id=zonal_ev.id,
            project_id=p.id,
            registered_by_user_id=env["hos_user"].id,
            declaration_confirmed=True,
        )
        db_session.add(r)
        db_session.commit()

        ja = JuryAssignment(event_id=zonal_ev.id, jury_user_id=env["jury1"].id, project_id=p.id)
        db_session.add(ja)
        db_session.commit()

        je = JuryEvaluation(
            jury_assignment_id=ja.id,
            event_registration_id=r.id,
            total_raw_score=score,
            is_draft=False,
            is_locked=True,
            submitted_at=datetime.now(timezone.utc),
        )
        db_session.add(je)
        db_session.commit()

        projects.append(p)

    qual_payload = {
        "zonal_event_id": zonal_ev.id,
        "top_k_per_zone": 2,
        "min_score_threshold": 80.0,
    }
    res_qual = client.post("/api/evaluations/state-qualification", json=qual_payload, headers=admin_headers)
    assert res_qual.status_code == 200, res_qual.text
    results = res_qual.json()

    assert len(results) == 3
    qual_map = {item["project_id"]: item["qualified"] for item in results}

    assert qual_map[projects[0].id] is True
    assert qual_map[projects[1].id] is True
    assert qual_map[projects[2].id] is False

    db_session.refresh(projects[0])
    db_session.refresh(projects[1])
    db_session.refresh(projects[2])
    assert projects[0].status == LifecycleStatusEnum.SELECTED_FOR_STATE_EVENT.value
    assert projects[1].status == LifecycleStatusEnum.SELECTED_FOR_STATE_EVENT.value
    assert projects[2].status != LifecycleStatusEnum.SELECTED_FOR_STATE_EVENT.value


def test_state_event_registration_and_duplicate_prevention(client: TestClient, db_session: Session, phase8_test_env):
    env = phase8_test_env
    hos_headers = auth_header(env["hos_user"])

    now_ist = datetime.now(timezone.utc).astimezone(IST)
    event_date = (now_ist + timedelta(days=20)).date()
    state_ev = Event(
        edition_id=env["edition"].id,
        name="Poly Techfest 2027 State Grand Finale",
        event_type=EventTypeEnum.STATE.value,
        event_date=event_date,
        registration_opens_at=now_ist - timedelta(days=2),
        registration_closes_at=now_ist + timedelta(days=10),
        required_jury_count=2,
    )
    db_session.add(state_ev)
    db_session.commit()

    # 1. Project NOT qualified for State Event
    unqual_proj = Project(
        edition_id=env["edition"].id,
        institution_id=env["inst1"].id,
        department_id=env["dept"].id,
        hos_user_id=env["hos_user"].id,
        permanent_project_id="26-PTC-WZ-NOTQUAL",
        title="Unqualified Project",
        problem_statement="Problem",
        proposed_solution="Solution",
        objectives="Objectives",
        abstract="Abstract",
        discipline="Mechanical",
        status=LifecycleStatusEnum.FUNCTIONAL_PROTOTYPE_BUILT.value,
        prototype_built_milestone=True,
    )
    db_session.add(unqual_proj)
    db_session.commit()

    reg_payload_unqual = {
        "event_id": state_ev.id,
        "project_id": unqual_proj.id,
        "declaration_confirmed": True,
    }
    res_unqual = client.post("/api/evaluations/state-registration", json=reg_payload_unqual, headers=hos_headers)
    assert res_unqual.status_code == 400
    assert "not been officially qualified" in res_unqual.text.lower()

    # 2. Qualified Project Registration
    qual_proj = Project(
        edition_id=env["edition"].id,
        institution_id=env["inst1"].id,
        department_id=env["dept"].id,
        hos_user_id=env["hos_user"].id,
        permanent_project_id="26-PTC-WZ-QUAL-WINNER",
        title="State Qualified Winner Project",
        problem_statement="Problem",
        proposed_solution="Solution",
        objectives="Objectives",
        abstract="Abstract",
        discipline="Mechanical",
        status=LifecycleStatusEnum.SELECTED_FOR_STATE_EVENT.value,
        prototype_built_milestone=True,
    )
    db_session.add(qual_proj)
    db_session.commit()

    reg_payload_qual = {
        "event_id": state_ev.id,
        "project_id": qual_proj.id,
        "declaration_confirmed": True,
        "special_equipment_requirements": "3-Phase Power",
        "space_setup_requirements": "3m Booth",
    }
    res_qual = client.post("/api/evaluations/state-registration", json=reg_payload_qual, headers=hos_headers)
    assert res_qual.status_code == 201, res_qual.text
    reg_data = res_qual.json()
    assert reg_data["registration_status"] == "REGISTERED_FOR_STATE"
    assert reg_data["permanent_project_id"] == "26-PTC-WZ-QUAL-WINNER"

    db_session.refresh(qual_proj)
    assert qual_proj.status == LifecycleStatusEnum.REGISTERED_FOR_STATE_EVENT.value

    # 3. Duplicate Registration Prevention
    res_dup = client.post("/api/evaluations/state-registration", json=reg_payload_qual, headers=hos_headers)
    assert res_dup.status_code == 400
    assert "already registered" in res_dup.text.lower()


def test_award_management_and_result_publication_confidentiality(client: TestClient, db_session: Session, phase8_test_env):
    env = phase8_test_env
    admin_headers = auth_header(env["super_admin"])
    jury1_headers = auth_header(env["jury1"])

    now_ist = datetime.now(timezone.utc).astimezone(IST)
    event_date = (now_ist + timedelta(days=20)).date()
    state_ev = Event(
        edition_id=env["edition"].id,
        name="Poly Techfest Awards Test Grand Finale",
        event_type=EventTypeEnum.STATE.value,
        event_date=event_date,
        registration_opens_at=now_ist - timedelta(days=2),
        registration_closes_at=now_ist + timedelta(days=10),
        required_jury_count=1,
        is_results_published=False,
    )
    db_session.add(state_ev)
    db_session.commit()

    project = Project(
        edition_id=env["edition"].id,
        institution_id=env["inst1"].id,
        department_id=env["dept"].id,
        hos_user_id=env["hos_user"].id,
        permanent_project_id="26-PTC-STATE-AWARD-1",
        title="High Efficiency Bionic Wind Turbine",
        problem_statement="Problem",
        proposed_solution="Solution",
        objectives="Objectives",
        abstract="Abstract",
        discipline="Mechanical",
        status=LifecycleStatusEnum.REGISTERED_FOR_STATE_EVENT.value,
        prototype_built_milestone=True,
    )
    db_session.add(project)
    db_session.commit()

    reg = EventRegistration(
        event_id=state_ev.id,
        project_id=project.id,
        registered_by_user_id=env["hos_user"].id,
        declaration_confirmed=True,
    )
    db_session.add(reg)
    db_session.commit()

    ja = JuryAssignment(event_id=state_ev.id, jury_user_id=env["jury1"].id, project_id=project.id)
    db_session.add(ja)
    db_session.commit()

    je = JuryEvaluation(
        jury_assignment_id=ja.id,
        event_registration_id=reg.id,
        total_raw_score=98.50,
        is_draft=False,
        is_locked=True,
        submitted_at=datetime.now(timezone.utc),
    )
    db_session.add(je)
    db_session.commit()

    # 1. Assign State Award
    award_payload = {
        "event_id": state_ev.id,
        "project_id": project.id,
        "award_name": "State Champion / First Prize",
        "award_category": "Overall Excellence",
        "rank": 1,
        "citation": "Exemplary mechanical design and maximum functional efficiency.",
    }
    res_award = client.post("/api/evaluations/awards", json=award_payload, headers=admin_headers)
    assert res_award.status_code == 201, res_award.text
    a_data = res_award.json()
    assert a_data["award_name"] == "State Champion / First Prize"

    db_session.refresh(reg)
    assert reg.award_title == "State Champion / First Prize"

    # 2. Results Confidentiality: Before publication, non-admin access is blocked
    res_unpub = client.get(f"/api/evaluations/events/{state_ev.id}/results", headers=jury1_headers)
    assert res_unpub.status_code == 403
    assert "not been published" in res_unpub.text.lower()

    # Admin CAN view draft rankings
    res_admin_view = client.get(f"/api/evaluations/events/{state_ev.id}/results", headers=admin_headers)
    assert res_admin_view.status_code == 200

    # 3. Authorized Publication
    res_pub = client.post(f"/api/evaluations/events/{state_ev.id}/publish", headers=admin_headers)
    assert res_pub.status_code == 200
    assert res_pub.json()["is_results_published"] is True

    # 4. Now regular/public users can view results
    res_pub_view = client.get(f"/api/evaluations/events/{state_ev.id}/results", headers=jury1_headers)
    assert res_pub_view.status_code == 200
    pub_data = res_pub_view.json()
    assert pub_data["is_published"] is True
    assert len(pub_data["rankings"]) == 1
    ranked_item = pub_data["rankings"][0]
    assert ranked_item["rank"] == 1
    assert ranked_item["aggregate_score"] == 98.50
    assert ranked_item["award_title"] == "State Champion / First Prize"
    assert "phone" not in ranked_item
    assert "email" not in ranked_item
