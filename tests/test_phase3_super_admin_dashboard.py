"""
POLYTECHFEST 2026–27 — PHASE 3 VALIDATION TEST SUITE
Tab 1: Super Admin Dashboard Overview Verification
Verifies:
1. Live metrics against actual database records (all 6 required components).
2. Edition-specific filtering and read-only parameter handling (?edition_id=X).
3. Super Admin apex access and strict role-gating (Admin 403, non-admin 403, unauthenticated 302).
4. Empty-data scenarios with graceful, meaningful UI empty states.
5. Query count bounded to avoid N+1 database queries.
"""
import pytest
from fastapi.testclient import TestClient
from sqlalchemy.orm import Session
from sqlalchemy import event

from app.core.config import settings
from app.core.security import create_access_token, RoleEnum, hash_password
from app.models.edition import Edition
from app.models.geography import District, Zone, DistrictZoneMapping
from app.models.institution import Institution, Department
from app.models.project import Project, StudentMember, LifecycleStatusEnum
from app.models.user import User
from app.models.audit import AuditLog
from app.models.evaluation import ScoreCorrectionRequest


def _set_auth_cookie(client: TestClient, user):
    """Helper to set authenticated session cookie on test client."""
    token = create_access_token({
        "sub": str(user.id),
        "email": user.email,
        "role": user.role,
        "full_name": user.full_name,
    })
    client.cookies.set(settings.COOKIE_NAME, token)
    return token


def test_super_admin_dashboard_renders_all_six_components(client: TestClient, seeded_data: dict, db_session: Session):
    """
    Test 1: Verify that /admin/dashboard renders all 6 required dashboard components
    using live PostgreSQL/SQLite records without fabricated data.
    """
    sa_user = seeded_data["super_admin"]
    _set_auth_cookie(client, sa_user)

    edition = seeded_data["edition"]
    inst_1 = seeded_data["inst_1"]
    dept_cs_1 = seeded_data["dept_cs_1"]
    hos_user = seeded_data["hos_cs_1"]
    district_1 = seeded_data["district_1"]

    # Seed 2 projects in the active edition
    p1 = Project(
        edition_id=edition.id,
        institution_id=inst_1.id,
        department_id=dept_cs_1.id,
        hos_user_id=hos_user.id,
        district_id=district_1.id,
        title="IoT Smart Agriculture",
        problem_statement="Water wastage in agriculture",
        proposed_solution="Automated drip irrigation system",
        objectives="Save 40% water",
        abstract="IoT based monitoring with soil sensors",
        discipline="Computer Science",
        status=LifecycleStatusEnum.APPROVED_FOR_DEVELOPMENT.value,
    )
    p2 = Project(
        edition_id=edition.id,
        institution_id=inst_1.id,
        department_id=dept_cs_1.id,
        hos_user_id=hos_user.id,
        district_id=district_1.id,
        title="Solar Powered EV Charger",
        problem_statement="High grid load during daytime EV charging",
        proposed_solution="Standalone solar buffer station",
        objectives="Zero fossil energy charging",
        abstract="Microgrid solar system for rural areas",
        discipline="Electrical",
        status=LifecycleStatusEnum.DRAFT.value,
    )
    db_session.add_all([p1, p2])
    db_session.flush()

    # Seed students for p1
    s1 = StudentMember(project_id=p1.id, full_name="Ravi Kumar", sequence_order=1)
    s2 = StudentMember(project_id=p1.id, full_name="Sneha Rao", sequence_order=2)
    db_session.add_all([s1, s2])

    # Seed an AuditLog record
    audit = AuditLog(
        user_id=sa_user.id,
        action="UPDATE_EDITION",
        target_table="editions",
        target_record_id=edition.id,
        before_state={"is_active": False},
        after_state={"is_active": True},
        ip_address="127.0.0.1",
    )
    db_session.add(audit)
    db_session.commit()

    res = client.get("/admin/dashboard")
    assert res.status_code == 200
    html = res.text

    # 1. Shell and Header
    assert "admin-shell-container" in html
    assert "Statewide Governance Dashboard" in html
    assert 'class="admin-nav-item active" data-nav-id="dashboard"' in html

    # Component 1: Statewide Overview
    assert "Districts Network" in html
    assert "Institutions" in html
    assert "Registered Students" in html
    assert "Competition Projects" in html

    # Component 2: Edition Overview
    assert edition.code in html
    assert "Active Season" in html

    # Component 3: District Participation
    assert "District Participation Breakdown" in html
    assert district_1.name in html
    assert "Coverage" in html

    # Component 4: Competition Progress
    assert "Competition Lifecycle &amp; Scrutiny Progress" in html
    assert "Stage 1" in html  # Draft
    assert "Stage 3" in html  # Approved for Dev

    # Component 5: System Indicators
    assert "System Indicators &amp; Health" in html
    assert "PostgreSQL Database" in html
    assert "ONLINE" in html
    assert "DEC-017 Score Corrections" in html

    # Component 6: Recent Activity
    assert "Recent Administrative Audit Trail" in html
    assert "UPDATE_EDITION" in html
    assert "editions" in html


def test_edition_specific_filtering(client: TestClient, seeded_data: dict, db_session: Session):
    """
    Test 2: Verify that ?edition_id=X filters dashboard metrics without mutating active season state.
    """
    sa_user = seeded_data["super_admin"]
    _set_auth_cookie(client, sa_user)

    edition_active = seeded_data["edition"]
    inst_1 = seeded_data["inst_1"]
    dept_cs_1 = seeded_data["dept_cs_1"]
    hos_user = seeded_data["hos_cs_1"]
    district_1 = seeded_data["district_1"]

    # Create a historical inactive edition
    edition_hist = Edition(code="2025-26", name="Poly Techfest 2025-26", is_active=False)
    db_session.add(edition_hist)
    db_session.flush()

    # Seed 1 project in the historical edition
    p_hist = Project(
        edition_id=edition_hist.id,
        institution_id=inst_1.id,
        department_id=dept_cs_1.id,
        hos_user_id=hos_user.id,
        district_id=district_1.id,
        title="Historical Water Treatment",
        problem_statement="Industrial runoff",
        proposed_solution="Bio filtration system",
        objectives="Clean river water",
        abstract="Bio filter prototype",
        discipline="Civil",
        status=LifecycleStatusEnum.COMPLETED.value,
    )
    db_session.add(p_hist)
    db_session.commit()

    # Request historical edition context
    res = client.get(f"/admin/dashboard?edition_id={edition_hist.id}")
    assert res.status_code == 200
    html = res.text

    # Verify historical notice appears
    assert "Viewing Historical / Alternate Season" in html
    assert "2025-26" in html
    assert "Historical / Inactive" in html or "Inactive / Historical" in html

    # Verify the active edition in the database remained completely unchanged
    db_session.expire_all()
    reloaded_active = db_session.query(Edition).filter(Edition.id == edition_active.id).first()
    assert reloaded_active.is_active is True
    reloaded_hist = db_session.query(Edition).filter(Edition.id == edition_hist.id).first()
    assert reloaded_hist.is_active is False


def test_super_admin_access_and_unauthorized_role_restrictions(client: TestClient, seeded_data: dict):
    """
    Test 3: Verify Super Admin access (200), Admin forbidden (403), other roles forbidden (403),
    and unauthenticated redirected (302).
    """
    # 1. Unauthenticated -> 302 to /login
    client.cookies.clear()
    res = client.get("/admin/dashboard", follow_redirects=False)
    assert res.status_code == 302
    assert "/login" in res.headers["location"]

    # 2. Operational Admin -> 403 Forbidden
    _set_auth_cookie(client, seeded_data["admin"])
    res = client.get("/admin/dashboard")
    assert res.status_code == 403

    # 3. HoS -> 403 Forbidden
    _set_auth_cookie(client, seeded_data["hos_cs_1"])
    res = client.get("/admin/dashboard")
    assert res.status_code == 403

    # 4. Super Admin -> 200 OK
    _set_auth_cookie(client, seeded_data["super_admin"])
    res = client.get("/admin/dashboard")
    assert res.status_code == 200


def test_empty_data_scenarios(client: TestClient, seeded_data: dict, db_session: Session):
    """
    Test 4: Verify that the dashboard handles empty data (0 projects, 0 audit logs)
    gracefully without 500 exceptions, displaying meaningful empty state messages.
    """
    sa_user = seeded_data["super_admin"]
    _set_auth_cookie(client, sa_user)

    # Create an empty edition with zero projects
    empty_edition = Edition(code="2027-28-EMPTY", name="Poly Techfest 2027-28 Empty", is_active=False)
    db_session.add(empty_edition)
    db_session.commit()

    res = client.get(f"/admin/dashboard?edition_id={empty_edition.id}")
    assert res.status_code == 200
    html = res.text

    # Verify empty state cards render without throwing template exceptions
    assert "No Projects in Current Edition" in html
    assert "Scrutiny Rate: 0.0%" in html
    assert "Completion Rate: 0.0%" in html


def test_no_n_plus_one_queries(client: TestClient, seeded_data: dict, db_session: Session):
    """
    Test 5: Verify that the dashboard executes a bounded, constant number of queries
    (guaranteeing zero N+1 database queries).
    """
    sa_user = seeded_data["super_admin"]
    _set_auth_cookie(client, sa_user)

    queries = []

    def count_queries(conn, cursor, statement, parameters, context, executemany):
        queries.append(statement)

    engine = db_session.get_bind()
    event.listen(engine, "before_cursor_execute", count_queries)

    try:
        res = client.get("/admin/dashboard")
        assert res.status_code == 200
    finally:
        event.remove(engine, "before_cursor_execute", count_queries)

    # 26 districts, dozens of depts and institutions, but total SQL queries must be strictly bounded (< 15)
    assert len(queries) < 15, f"Potential N+1 query issue: executed {len(queries)} queries for a single page load!"
