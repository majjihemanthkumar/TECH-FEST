import pytest
from sqlalchemy.exc import IntegrityError
from sqlalchemy.orm import Session

from app.models.project import Project, StudentMember, Mentor, LifecycleStatusEnum
from app.models.event import EventRegistration
from app.models.evaluation import JuryAssignment, JuryEvaluation, CriterionScore


def test_foreign_key_enforcement(db_session: Session, seeded_data: dict):
    """Verify SQLite/DB foreign key constraints prevent orphaned records."""
    orphan_project = Project(
        edition_id=99999,  # Non-existent edition
        institution_id=seeded_data["inst_1"].id,
        department_id=seeded_data["dept_cs_1"].id,
        hos_user_id=seeded_data["hos_cs_1"].id,
        title="Orphan Project",
        problem_statement="Problem",
        proposed_solution="Solution",
        objectives="Objectives",
        abstract="Abstract",
        discipline="Computer Science"
    )
    db_session.add(orphan_project)
    with pytest.raises(IntegrityError):
        db_session.commit()
    db_session.rollback()


def test_duplicate_event_registration_blocked(db_session: Session, seeded_data: dict):
    """Verify compound unique constraint UNIQUE(event_id, project_id) blocks duplicate registrations."""
    # 1. Create a valid project
    project = Project(
        edition_id=seeded_data["edition"].id,
        institution_id=seeded_data["inst_1"].id,
        department_id=seeded_data["dept_cs_1"].id,
        hos_user_id=seeded_data["hos_cs_1"].id,
        permanent_project_id="26-PTC-BC-001",
        title="Smart Solar Tracker",
        problem_statement="Solar efficiency loss",
        proposed_solution="Dual-axis tracking",
        objectives="Improve output by 30%",
        abstract="IoT dual axis tracker",
        discipline="Computer Science",
        status=LifecycleStatusEnum.READY_FOR_EXHIBITION.value
    )
    db_session.add(project)
    db_session.commit()

    # 2. Register for event
    reg1 = EventRegistration(
        event_id=seeded_data["event_bc"].id,
        project_id=project.id,
        registered_by_user_id=seeded_data["hos_cs_1"].id
    )
    db_session.add(reg1)
    db_session.commit()

    # 3. Attempt duplicate registration for the same event
    reg2 = EventRegistration(
        event_id=seeded_data["event_bc"].id,
        project_id=project.id,
        registered_by_user_id=seeded_data["hos_cs_1"].id
    )
    db_session.add(reg2)
    with pytest.raises(IntegrityError):
        db_session.commit()
    db_session.rollback()


def test_permanent_project_id_uniqueness(db_session: Session, seeded_data: dict):
    """Verify permanent project ID cannot be duplicated across projects."""
    p1 = Project(
        edition_id=seeded_data["edition"].id,
        institution_id=seeded_data["inst_1"].id,
        department_id=seeded_data["dept_cs_1"].id,
        hos_user_id=seeded_data["hos_cs_1"].id,
        permanent_project_id="26-PTC-BC-099",
        title="Project One",
        problem_statement="Problem",
        proposed_solution="Solution",
        objectives="Objectives",
        abstract="Abstract",
        discipline="Computer Science"
    )
    db_session.add(p1)
    db_session.commit()

    p2 = Project(
        edition_id=seeded_data["edition"].id,
        institution_id=seeded_data["inst_1"].id,
        department_id=seeded_data["dept_cs_1"].id,
        hos_user_id=seeded_data["hos_cs_1"].id,
        permanent_project_id="26-PTC-BC-099",  # Duplicate ID
        title="Project Two",
        problem_statement="Problem",
        proposed_solution="Solution",
        objectives="Objectives",
        abstract="Abstract",
        discipline="Computer Science"
    )
    db_session.add(p2)
    with pytest.raises(IntegrityError):
        db_session.commit()
    db_session.rollback()


def test_mentor_one_to_one_constraint(db_session: Session, seeded_data: dict):
    """Verify a project can have exactly one assigned mentor."""
    project = Project(
        edition_id=seeded_data["edition"].id,
        institution_id=seeded_data["inst_1"].id,
        department_id=seeded_data["dept_cs_1"].id,
        hos_user_id=seeded_data["hos_cs_1"].id,
        title="Project with Mentor",
        problem_statement="Problem",
        proposed_solution="Solution",
        objectives="Objectives",
        abstract="Abstract",
        discipline="Computer Science"
    )
    db_session.add(project)
    db_session.commit()

    m1 = Mentor(project_id=project.id, full_name="Prof. Sharma", email="sharma@poly.edu")
    db_session.add(m1)
    db_session.commit()

    # Attempt second mentor on same project
    m2 = Mentor(project_id=project.id, full_name="Prof. Rao", email="rao@poly.edu")
    db_session.add(m2)
    with pytest.raises(IntegrityError):
        db_session.commit()
    db_session.rollback()


def test_student_team_sequence_uniqueness(db_session: Session, seeded_data: dict):
    """Verify student team order index is unique per project."""
    project = Project(
        edition_id=seeded_data["edition"].id,
        institution_id=seeded_data["inst_1"].id,
        department_id=seeded_data["dept_cs_1"].id,
        hos_user_id=seeded_data["hos_cs_1"].id,
        title="Team Project",
        problem_statement="Problem",
        proposed_solution="Solution",
        objectives="Objectives",
        abstract="Abstract",
        discipline="Computer Science"
    )
    db_session.add(project)
    db_session.commit()

    s1 = StudentMember(project_id=project.id, full_name="Student One", sequence_order=1)
    db_session.add(s1)
    db_session.commit()

    s2 = StudentMember(project_id=project.id, full_name="Duplicate Sequence Student", sequence_order=1)
    db_session.add(s2)
    with pytest.raises(IntegrityError):
        db_session.commit()
    db_session.rollback()


def test_rubric_criterion_score_bounds_and_sum(db_session: Session, seeded_data: dict):
    """Verify 8 criteria score check constraints and exact 110-point raw total."""
    project = Project(
        edition_id=seeded_data["edition"].id,
        institution_id=seeded_data["inst_1"].id,
        department_id=seeded_data["dept_cs_1"].id,
        hos_user_id=seeded_data["hos_cs_1"].id,
        title="Evaluated Project",
        problem_statement="Problem",
        proposed_solution="Solution",
        objectives="Objectives",
        abstract="Abstract",
        discipline="Computer Science"
    )
    db_session.add(project)
    db_session.commit()

    reg = EventRegistration(
        event_id=seeded_data["event_bc"].id,
        project_id=project.id,
        registered_by_user_id=seeded_data["hos_cs_1"].id
    )
    db_session.add(reg)
    db_session.commit()

    assignment = JuryAssignment(
        event_id=seeded_data["event_bc"].id,
        jury_user_id=seeded_data["jury_user"].id,
        project_id=project.id
    )
    db_session.add(assignment)
    db_session.commit()

    eval_record = JuryEvaluation(
        jury_assignment_id=assignment.id,
        event_registration_id=reg.id,
        is_draft=False,
        is_locked=True
    )
    db_session.add(eval_record)
    db_session.commit()

    # 1. Attempt invalid score exceeding criterion maximum (Problem Relevance max is 30)
    invalid_score = CriterionScore(
        jury_evaluation_id=eval_record.id,
        criterion_index=1,
        criterion_name="Problem / Need Relevance",
        score_awarded=35.0,  # EXCEEDS MAX (30.0)
        max_score=30.0
    )
    db_session.add(invalid_score)
    with pytest.raises(IntegrityError):
        db_session.commit()
    db_session.rollback()

    # 2. Add all 8 valid criteria and verify total sums to 110 raw marks
    rubric = [
        (1, "Problem / Need Relevance", 28.0, 30.0),
        (2, "Innovation / Novelty", 18.0, 20.0),
        (3, "Technical Merit", 14.0, 15.0),
        (4, "Prototype Functionality", 14.0, 15.0),
        (5, "Social / Industrial Impact", 9.0, 10.0),
        (6, "Scalability", 9.0, 10.0),
        (7, "Sustainability / Cost Effectiveness", 4.5, 5.0),
        (8, "Presentation & Demonstration", 4.5, 5.0),
    ]

    total_max = sum(item[3] for item in rubric)
    assert total_max == 110.0  # Exact 110 raw marks baseline invariant

    for idx, name, score, max_s in rubric:
        cs = CriterionScore(
            jury_evaluation_id=eval_record.id,
            criterion_index=idx,
            criterion_name=name,
            score_awarded=score,
            max_score=max_s
        )
        db_session.add(cs)
    db_session.commit()

    scores = db_session.query(CriterionScore).filter(CriterionScore.jury_evaluation_id == eval_record.id).all()
    assert len(scores) == 8
    total_awarded = sum(s.score_awarded for s in scores)
    assert total_awarded == 101.0
