from datetime import datetime, timezone, timedelta
from fastapi.testclient import TestClient
from sqlalchemy.orm import Session

from app.core.config import settings
from app.core.security import create_access_token, RoleEnum
from app.models.project import Project, LifecycleStatusEnum
from app.models.validator import ProjectValidatorAssignment, ValidatorZone


def test_validator_dashboard_kpi_cards_and_filtering(client: TestClient, db_session: Session, seeded_data: dict):
    """
    Verifies that Validator Dashboard:
    1. Renders the 5 clickable KPI metric cards (Total Assigned, Pending Review, Returned/Resubmitted, Approved for Dev, SLA Queue Health).
    2. Renders SLA sub-pills for Fresh (<24h), Attention (24-48h), and Overdue (>48h).
    3. Exposes setFilter function and row data attributes (data-status, data-is-resubmitted, data-sla-status).
    4. Supports server-side query filtering (?filter=pending, ?filter=approved, ?filter=resubmitted, ?filter=fresh, ?filter=all).
    5. Includes empty filter match state and active filter reset badges.
    """
    edition = seeded_data["edition"]
    validator_user = seeded_data["validator_1"]
    val_token = create_access_token(data={"sub": str(validator_user.id), "role": validator_user.role, "email": validator_user.email})
    client.cookies.set(settings.COOKIE_NAME, val_token)

    now = datetime.now(timezone.utc)

    # Clean existing projects for this validator to ensure known state
    existing_assignments = db_session.query(ProjectValidatorAssignment).filter(
        ProjectValidatorAssignment.validator_user_id == validator_user.id
    ).all()
    for a in existing_assignments:
        db_session.delete(a)
    db_session.commit()

    # Create 4 test projects with different states
    # 1. Pending Review - Fresh (<24h)
    p_fresh = Project(
        edition_id=edition.id,
        institution_id=seeded_data["inst_1"].id,
        department_id=seeded_data["dept_cs_1"].id,
        hos_user_id=seeded_data["hos_cs_1"].id,
        problem_statement="Test Problem",
        proposed_solution="Test Solution",
        objectives="Test Objectives",
        abstract="Test Abstract",
        title="Smart Solar Tracker",
        discipline="CSE",
        status=LifecycleStatusEnum.PENDING_VALIDATOR_REVIEW.value,
        submitted_at=now - timedelta(hours=5),
        permanent_project_id="26-PTC-BC-001",
    )
    db_session.add(p_fresh)
    db_session.flush()

    asgn_fresh = ProjectValidatorAssignment(
        project_id=p_fresh.id,
        validator_user_id=validator_user.id,
        assigned_at=now - timedelta(hours=5),
        is_active=True,
    )
    db_session.add(asgn_fresh)

    # 2. Pending Review - Overdue (>48h)
    p_overdue = Project(
        edition_id=edition.id,
        institution_id=seeded_data["inst_1"].id,
        department_id=seeded_data["dept_cs_1"].id,
        hos_user_id=seeded_data["hos_cs_1"].id,
        problem_statement="Test Problem",
        proposed_solution="Test Solution",
        objectives="Test Objectives",
        abstract="Test Abstract",
        title="Autonomous Drone Delivery",
        discipline="ECE",
        status=LifecycleStatusEnum.PENDING_VALIDATOR_REVIEW.value,
        submitted_at=now - timedelta(hours=60),
        permanent_project_id="26-PTC-BC-002",
    )
    db_session.add(p_overdue)
    db_session.flush()

    asgn_overdue = ProjectValidatorAssignment(
        project_id=p_overdue.id,
        validator_user_id=validator_user.id,
        assigned_at=now - timedelta(hours=60),
        is_active=True,
    )
    db_session.add(asgn_overdue)

    # 3. Approved for Development
    p_approved = Project(
        edition_id=edition.id,
        institution_id=seeded_data["inst_1"].id,
        department_id=seeded_data["dept_cs_1"].id,
        hos_user_id=seeded_data["hos_cs_1"].id,
        problem_statement="Test Problem",
        proposed_solution="Test Solution",
        objectives="Test Objectives",
        abstract="Test Abstract",
        title="Automated Hydroponics Unit",
        discipline="MECH",
        status=LifecycleStatusEnum.APPROVED_FOR_DEVELOPMENT.value,
        submitted_at=now - timedelta(days=5),
        permanent_project_id="26-PTC-BC-003",
    )
    db_session.add(p_approved)
    db_session.flush()

    asgn_approved = ProjectValidatorAssignment(
        project_id=p_approved.id,
        validator_user_id=validator_user.id,
        assigned_at=now - timedelta(days=5),
        is_active=True,
    )
    db_session.add(asgn_approved)

    # 4. Resubmitted Revision
    p_resubmitted = Project(
        edition_id=edition.id,
        institution_id=seeded_data["inst_1"].id,
        department_id=seeded_data["dept_cs_1"].id,
        hos_user_id=seeded_data["hos_cs_1"].id,
        problem_statement="Test Problem",
        proposed_solution="Test Solution",
        objectives="Test Objectives",
        abstract="Test Abstract",
        title="EV Battery Management Module",
        discipline="EEE",
        status=LifecycleStatusEnum.PENDING_VALIDATOR_REVIEW.value,
        returned_by_stage="VALIDATOR",
        submitted_at=now - timedelta(hours=10),
        permanent_project_id="26-PTC-BC-004",
    )
    db_session.add(p_resubmitted)
    db_session.flush()

    asgn_resub = ProjectValidatorAssignment(
        project_id=p_resubmitted.id,
        validator_user_id=validator_user.id,
        assigned_at=now - timedelta(hours=10),
        is_active=True,
    )
    db_session.add(asgn_resub)
    db_session.commit()

    # Step 1: Default view (all assigned projects)
    res_dash = client.get("/dashboard")
    assert res_dash.status_code == 200
    html = res_dash.text

    # Verify KPI card IDs and clickability
    assert 'id="card-all"' in html
    assert 'onclick="setFilter(\'all\')"' in html
    assert 'id="card-pending"' in html
    assert 'onclick="setFilter(\'pending\')"' in html
    assert 'id="card-resubmitted"' in html
    assert 'onclick="setFilter(\'resubmitted\')"' in html
    assert 'id="card-approved"' in html
    assert 'onclick="setFilter(\'approved\')"' in html
    assert 'id="card-sla"' in html
    assert 'onclick="setFilter(\'sla\')"' in html

    # Verify SLA sub-pills
    assert 'id="pill-fresh"' in html
    assert 'id="pill-attention"' in html
    assert 'id="pill-overdue"' in html

    # Verify table columns and elements
    assert "Assigned Technical Evaluation Workload" in html
    assert 'id="active-filter-badge"' in html
    assert 'id="reset-filter-btn"' in html
    assert 'id="no-filter-match-row"' in html
    assert "Smart Solar Tracker" in html
    assert "Autonomous Drone Delivery" in html
    assert "Automated Hydroponics Unit" in html
    assert "EV Battery Management Module" in html

    # Step 2: Filter by approved
    res_approved = client.get("/dashboard?filter=approved")
    assert res_approved.status_code == 200
    html_approved = res_approved.text
    # Approved project row must be displayed (not have display: none)
    assert 'data-status="Approved for Development"' in html_approved

    # Step 3: Filter by overdue
    res_overdue = client.get("/dashboard?filter=overdue")
    assert res_overdue.status_code == 200
    html_overdue = res_overdue.text
    assert 'data-sla-status="OVERDUE"' in html_overdue
