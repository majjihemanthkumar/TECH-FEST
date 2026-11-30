import pytest
from datetime import datetime, timezone
from sqlalchemy.orm import Session
from fastapi import HTTPException

from app.models.edition import Edition
from app.models.geography import Zone, District, DistrictZoneMapping
from app.models.institution import Institution, Department
from app.models.project import Project, LifecycleStatusEnum
from app.models.user import User
from app.core.security import RoleEnum, hash_password
from app.schemas.project import ProjectCreate, StudentMemberCreate, MentorCreate
from app.services.master_service import MasterService
from app.services.project_service import ProjectService
from app.services.validator_service import ValidatorService
from app.services.reporting_service import ReportingService
from app.services.identity_service import IdentityService
from app.services.event_service import EventService
from app.services.notification_service import NotificationService


# =============================================================================
# 1. Master Data Refactoring Tests (Step 4.1 & 4.2)
# =============================================================================

def test_global_zone_creation(db_session: Session):
    """create_zone creates a global master zone enforcing global code uniqueness."""
    data = {"code": "GZ1", "name": "Global Zone 1"}
    zone = MasterService.create_zone(db_session, data)
    assert zone.id is not None
    assert zone.code == "GZ1"
    assert zone.name == "Global Zone 1"

    # Duplicate code rejection
    with pytest.raises(HTTPException) as exc:
        MasterService.create_zone(db_session, {"code": "gz1", "name": "Duplicate Code Zone"})
    assert exc.value.status_code == 400
    assert "already exists" in exc.value.detail


def test_global_district_creation(db_session: Session):
    """create_district creates a global district with statewide uniqueness."""
    edition = Edition(code="ANCHOR-DIST", name="Anchor Edition Dist", is_active=True)
    db_session.add(edition)
    db_session.flush()
    zone = Zone(edition_id=edition.id, code="Z-ANCHOR", name="Anchor Zone")
    db_session.add(zone)
    db_session.flush()

    data = {"name": "Test District Alpha", "state": "Andhra Pradesh"}
    district = MasterService.create_district(db_session, data)
    assert district.id is not None
    assert district.name == "Test District Alpha"

    # Duplicate statewide district rejection
    with pytest.raises(HTTPException) as exc:
        MasterService.create_district(db_session, {"name": "Test District Alpha", "state": "Andhra Pradesh"})
    assert exc.value.status_code == 400
    assert "already exists" in exc.value.detail


def test_global_institution_creation(db_session: Session):
    """create_institution links permanently to district and enforces global code uniqueness."""
    edition = Edition(code="ANCHOR-INST", name="Anchor Edition Inst", is_active=True)
    db_session.add(edition)
    db_session.flush()
    zone = Zone(edition_id=edition.id, code="Z-ANCHOR-INST", name="Anchor Zone Inst")
    db_session.add(zone)
    db_session.flush()

    district = MasterService.create_district(db_session, {"name": "District Permanent", "state": "Andhra Pradesh"})
    inst_data = {
        "code": "INST_PERM_1",
        "name": "Polytechnic Institute of Permanent",
        "district_id": district.id,
    }
    inst = MasterService.create_institution(db_session, inst_data)
    assert inst.id is not None
    assert inst.district_id == district.id
    assert inst.code == "INST_PERM_1"

    # Duplicate code rejection
    with pytest.raises(HTTPException) as exc:
        MasterService.create_institution(db_session, inst_data)
    assert exc.value.status_code == 400
    assert "already exists" in exc.value.detail


def test_district_allocation_to_zone(db_session: Session):
    """allocate_district_to_zone creates DistrictZoneMapping and prevents duplicates."""
    edition = Edition(code="ED-2027", name="Edition 2027", is_active=True)
    db_session.add(edition)
    db_session.flush()

    zone = MasterService.create_zone(db_session, {"code": "Z-ALLOC", "name": "Alloc Zone"})
    district = MasterService.create_district(db_session, {"name": "District Alloc", "state": "Andhra Pradesh"})

    mapping = MasterService.allocate_district_to_zone(
        db=db_session,
        edition_id=edition.id,
        district_id=district.id,
        zone_id=zone.id,
    )
    assert mapping.id is not None
    assert mapping.edition_id == edition.id
    assert mapping.district_id == district.id
    assert mapping.zone_id == zone.id

    # Duplicate allocation rejection
    with pytest.raises(HTTPException) as exc:
        MasterService.allocate_district_to_zone(
            db=db_session,
            edition_id=edition.id,
            district_id=district.id,
            zone_id=zone.id,
        )
    assert exc.value.status_code == 400
    assert "already allocated" in exc.value.detail


def test_district_reassignment(db_session: Session):
    """reassign_district_zone reallocates a district in an edition with audited reason."""
    edition = Edition(code="ED-REASSIGN", name="Edition Reassign", is_active=True)
    db_session.add(edition)
    db_session.flush()

    zone1 = MasterService.create_zone(db_session, {"code": "Z-ORIG", "name": "Original Zone"})
    zone2 = MasterService.create_zone(db_session, {"code": "Z-NEW", "name": "New Target Zone"})
    district = MasterService.create_district(db_session, {"name": "District Reassign", "state": "Andhra Pradesh"})

    MasterService.allocate_district_to_zone(db_session, edition.id, district.id, zone1.id)

    # Reassign to zone2 with new signature
    updated_mapping = MasterService.reassign_district_zone(
        db=db_session,
        edition_id=edition.id,
        district_id=district.id,
        new_zone_id=zone2.id,
        reason="Administrative boundary re-alignment approved by Directorate",
    )
    assert updated_mapping.zone_id == zone2.id

    # Verify database state
    mapping = db_session.query(DistrictZoneMapping).filter(
        DistrictZoneMapping.edition_id == edition.id,
        DistrictZoneMapping.district_id == district.id,
    ).first()
    assert mapping.zone_id == zone2.id


def test_district_unassignment(db_session: Session):
    """unassign_district_from_zone removes allocation when no projects exist."""
    edition = Edition(code="ED-UNASSIGN", name="Edition Unassign", is_active=True)
    db_session.add(edition)
    db_session.flush()

    zone = MasterService.create_zone(db_session, {"code": "Z-UNASSIGN", "name": "Unassign Zone"})
    district = MasterService.create_district(db_session, {"name": "District Unassign", "state": "Andhra Pradesh"})

    MasterService.allocate_district_to_zone(db_session, edition.id, district.id, zone.id)
    assert len(MasterService.get_district_allocations_for_edition(db_session, edition.id)) == 1

    success = MasterService.unassign_district_from_zone(db_session, edition.id, district.id)
    assert success is True
    assert len(MasterService.get_district_allocations_for_edition(db_session, edition.id)) == 0


def test_copy_district_allocations_between_editions(db_session: Session):
    """copy_district_allocations replicates allocations to a target edition."""
    source_ed = Edition(code="ED-SRC", name="Source Edition", is_active=True)
    target_ed = Edition(code="ED-TGT", name="Target Edition", is_active=False)
    db_session.add_all([source_ed, target_ed])
    db_session.flush()

    zone1 = MasterService.create_zone(db_session, {"code": "Z-C1", "name": "Copy Zone 1"})
    zone2 = MasterService.create_zone(db_session, {"code": "Z-C2", "name": "Copy Zone 2"})
    d1 = MasterService.create_district(db_session, {"name": "Copy Dist 1", "state": "Andhra Pradesh"})
    d2 = MasterService.create_district(db_session, {"name": "Copy Dist 2", "state": "Andhra Pradesh"})

    MasterService.allocate_district_to_zone(db_session, source_ed.id, d1.id, zone1.id)
    MasterService.allocate_district_to_zone(db_session, source_ed.id, d2.id, zone2.id)

    # Copy to target edition
    copied = MasterService.copy_district_allocations(
        db=db_session,
        source_edition_id=source_ed.id,
        target_edition_id=target_ed.id,
        overwrite=False,
    )
    assert len(copied) == 2

    target_allocs = MasterService.get_district_allocations_for_edition(db_session, target_ed.id)
    assert len(target_allocs) == 2

    # Attempting to copy without overwrite should fail with conflict
    with pytest.raises(HTTPException) as exc:
        MasterService.copy_district_allocations(
            db=db_session,
            source_edition_id=source_ed.id,
            target_edition_id=target_ed.id,
            overwrite=False,
        )
    assert exc.value.status_code == 400
    assert "already has" in exc.value.detail

    # Copying with overwrite=True succeeds
    overwritten = MasterService.copy_district_allocations(
        db=db_session,
        source_edition_id=source_ed.id,
        target_edition_id=target_ed.id,
        overwrite=True,
    )
    assert len(overwritten) == 2


def test_archived_edition_locking_policy(db_session: Session):
    """Modifications to an archived edition are strictly rejected."""
    archived_ed = Edition(
        code="ED-ARCHIVED",
        name="Archived Edition 2025",
        is_active=False,
        archived_at=datetime.now(timezone.utc),
    )
    db_session.add(archived_ed)
    db_session.flush()

    zone = MasterService.create_zone(db_session, {"code": "Z-ARCH", "name": "Archived Zone"})
    district = MasterService.create_district(db_session, {"name": "District Arch", "state": "Andhra Pradesh"})

    # Allocation to archived edition rejected
    with pytest.raises(HTTPException) as exc:
        MasterService.allocate_district_to_zone(db_session, archived_ed.id, district.id, zone.id)
    assert exc.value.status_code == 400
    assert "archived edition" in exc.value.detail.lower()

    # Copying into archived target edition rejected
    active_ed = Edition(code="ED-ACT-1", name="Active Edition", is_active=True)
    db_session.add(active_ed)
    db_session.flush()
    MasterService.allocate_district_to_zone(db_session, active_ed.id, district.id, zone.id)

    with pytest.raises(HTTPException) as exc:
        MasterService.copy_district_allocations(
            db=db_session,
            source_edition_id=active_ed.id,
            target_edition_id=archived_ed.id,
            overwrite=True,
        )
    assert exc.value.status_code == 400
    assert "archived edition" in exc.value.detail.lower()


# =============================================================================
# 2. Project Creation & District Snapshot Tests (Step 4.3)
# =============================================================================

def test_project_snapshots_institution_district(db_session: Session):
    """When a project is created, project.district_id snapshots institution.district_id."""
    edition = Edition(code="ED-PROJ-1", name="Project Test Edition", is_active=True)
    db_session.add(edition)
    db_session.flush()

    zone = MasterService.create_zone(db_session, {"code": "Z-P1", "name": "Project Zone 1"})
    district1 = MasterService.create_district(db_session, {"name": "Snapshot District 1", "state": "Andhra Pradesh"})
    MasterService.allocate_district_to_zone(db_session, edition.id, district1.id, zone.id)

    institution = MasterService.create_institution(
        db_session,
        {"code": "INST-P1", "name": "Polytechnic P1", "district_id": district1.id, "edition_id": edition.id},
    )
    dept = Department(institution_id=institution.id, code="CS", name="Computer Science")
    db_session.add(dept)
    db_session.flush()

    hos_user = User(
        edition_id=edition.id,
        institution_id=institution.id,
        department_id=dept.id,
        email="hos.p1@test.in",
        full_name="HoS P1",
        role=RoleEnum.HOS.value,
        password_hash=hash_password("Pass123!"),
        is_active=True,
    )
    db_session.add(hos_user)
    db_session.flush()

    project_data = ProjectCreate(
        title="Smart Irrigation Automated Controller",
        discipline="Computer Science",
        problem_statement="Water wastage in agriculture",
        proposed_solution="Automated sensor-based irrigation",
        abstract="Comprehensive IoT solution",
        objectives="Save 40% water",
        students=[
            StudentMemberCreate(full_name="Student 1", enrollment_no="EN001", semester="5"),
            StudentMemberCreate(full_name="Student 2", enrollment_no="EN002", semester="5"),
            StudentMemberCreate(full_name="Student 3", enrollment_no="EN003", semester="5"),
        ],
        mentor=MentorCreate(full_name="Prof. Rao", designation="Lecturer"),
    )

    project = ProjectService.create_draft_project(db_session, hos_user, project_data)
    assert project.id is not None
    assert project.district_id == district1.id

    # Verify project zone resolution uses edition mapping
    resolved_zone = ProjectService.get_project_zone(db_session, project)
    assert resolved_zone is not None
    assert resolved_zone.id == zone.id

    # Test institution district change later: project district snapshot MUST NOT change
    district2 = MasterService.create_district(db_session, {"name": "Snapshot District 2", "state": "Andhra Pradesh"})
    institution.district_id = district2.id
    db_session.commit()
    db_session.refresh(project)

    # Project district remains district1 and resolves to original zone
    assert project.district_id == district1.id
    resolved_zone_after = ProjectService.get_project_zone(db_session, project)
    assert resolved_zone_after.id == zone.id

    # 6. Map District 2 to another zone (Zone 2) in this edition
    zone2 = MasterService.create_zone(db_session, {"code": "Z-P2", "name": "Project Zone 2"})
    MasterService.allocate_district_to_zone(db_session, edition.id, district2.id, zone2.id)

    # 7. Existing project STILL resolves to District 1 and Zone 1
    db_session.refresh(project)
    assert project.district_id == district1.id
    assert ProjectService.get_project_zone(db_session, project).id == zone.id

    # 8. Verify that a NEW project created for the institution uses District 2 and resolves to Zone 2
    project2_data = ProjectCreate(
        title="AI Crop Quality Inspector Node",
        discipline="Computer Science",
        problem_statement="Grain defects reduce crop market value significantly",
        proposed_solution="Edge computer vision camera system for sorting grains",
        abstract="Low-cost automated grain sorting system for local farmers",
        objectives="Classify grain defects with 95% accuracy in real-time",
        students=[
            StudentMemberCreate(full_name="Student A", enrollment_no="EN011"),
            StudentMemberCreate(full_name="Student B", enrollment_no="EN012"),
            StudentMemberCreate(full_name="Student C", enrollment_no="EN013"),
        ],
        mentor=MentorCreate(full_name="Prof. Reddy"),
    )
    new_project = ProjectService.create_draft_project(db_session, hos_user, project2_data)
    assert new_project.id is not None
    assert new_project.district_id == district2.id
    resolved_new_zone = ProjectService.get_project_zone(db_session, new_project)
    assert resolved_new_zone is not None
    assert resolved_new_zone.id == zone2.id


def test_project_creation_rejects_unmapped_district(db_session: Session):
    """Project creation is rejected if the institution's district has no mapping in the edition."""
    edition = Edition(code="ED-NO-MAP", name="No Map Edition", is_active=True)
    db_session.add(edition)
    db_session.flush()

    dummy_zone = MasterService.create_zone(db_session, {"code": "Z-DUMMY", "name": "Dummy Zone"})
    unmapped_district = MasterService.create_district(db_session, {"name": "Unmapped Dist", "state": "Andhra Pradesh"})
    institution = MasterService.create_institution(
        db_session,
        {"code": "INST-NOMAP", "name": "Polytechnic No Map", "district_id": unmapped_district.id, "edition_id": edition.id},
    )
    dept = Department(institution_id=institution.id, code="EE", name="Electrical")
    db_session.add(dept)
    db_session.flush()

    hos_user = User(
        edition_id=edition.id,
        institution_id=institution.id,
        department_id=dept.id,
        email="hos.nomap@test.in",
        full_name="HoS NoMap",
        role=RoleEnum.HOS.value,
        password_hash=hash_password("Pass123!"),
        is_active=True,
    )
    db_session.add(hos_user)
    db_session.flush()

    project_data = ProjectCreate(
        title="Solar Inverter Controller",
        discipline="Electrical",
        problem_statement="Power fluctuation in agricultural distribution grid",
        proposed_solution="Smart micro-inverter grid tie-in system with solar power",
        abstract="Comprehensive solar control system for high efficiency output",
        objectives="Clean energy distribution and safety across farming sector",
        students=[
            StudentMemberCreate(full_name="S1", enrollment_no="EE001"),
            StudentMemberCreate(full_name="S2", enrollment_no="EE002"),
            StudentMemberCreate(full_name="S3", enrollment_no="EE003"),
        ],
        mentor=MentorCreate(full_name="Prof. Sharma"),
    )

    with pytest.raises(HTTPException) as exc:
        ProjectService.create_draft_project(db_session, hos_user, project_data)
    assert exc.value.status_code == 400
    assert "not allocated to any zone" in exc.value.detail


# =============================================================================
# 3. Cross-Edition District Re-allocation & Validator / Reporting Isolation
# =============================================================================

def test_cross_edition_zone_isolation(db_session: Session):
    """
    Same district can be allocated to Zone A in Edition 1,
    and Zone B in Edition 2, without cross-edition leakage.
    """
    ed1 = Edition(code="ED-SEASON-1", name="Season 1", is_active=False)
    ed2 = Edition(code="ED-SEASON-2", name="Season 2", is_active=True)
    db_session.add_all([ed1, ed2])
    db_session.flush()

    zone_a = MasterService.create_zone(db_session, {"code": "Z-A", "name": "Zone A"})
    zone_b = MasterService.create_zone(db_session, {"code": "Z-B", "name": "Zone B"})
    shared_district = MasterService.create_district(db_session, {"name": "Shared District", "state": "Andhra Pradesh"})

    # Edition 1: district -> Zone A
    MasterService.allocate_district_to_zone(db_session, ed1.id, shared_district.id, zone_a.id)
    # Edition 2: district -> Zone B
    MasterService.allocate_district_to_zone(db_session, ed2.id, shared_district.id, zone_b.id)

    # Compare edition zone mappings
    comparison = MasterService.compare_edition_zone_mappings(db_session, ed1.id, ed2.id)
    assert len(comparison) >= 1
    item = next(c for c in comparison if c["district_name"] == "Shared District")
    assert item["edition_1_zone_code"] == "Z-A"
    assert item["edition_2_zone_code"] == "Z-B"
    assert item["is_changed"] is True

    # Projects created in each edition resolve to their own edition's zone
    inst = MasterService.create_institution(
        db_session,
        {"code": "INST-SHARED", "name": "Shared Polytechnic", "district_id": shared_district.id},
    )
    dept = Department(institution_id=inst.id, code="CV", name="Civil")
    db_session.add(dept)
    db_session.flush()

    user_shared = User(
        edition_id=ed1.id,
        institution_id=inst.id,
        department_id=dept.id,
        email="user.shared@test.in",
        full_name="Shared User",
        role=RoleEnum.HOS.value,
        password_hash=hash_password("Pass123!"),
        is_active=True,
    )
    db_session.add(user_shared)
    db_session.flush()

    p_ed1 = Project(
        edition_id=ed1.id,
        institution_id=inst.id,
        department_id=dept.id,
        district_id=shared_district.id,
        hos_user_id=user_shared.id,
        title="P1 Season 1",
        discipline="Civil",
        problem_statement="Traffic congestion and bridge structural strain analysis",
        proposed_solution="Sensor-based structural strain monitoring dashboard",
        objectives="Real-time alert generation for infrastructure safety",
        abstract="IoT based bridge safety and structural health monitoring",
        status=LifecycleStatusEnum.APPROVED_FOR_DEVELOPMENT.value,
    )
    p_ed2 = Project(
        edition_id=ed2.id,
        institution_id=inst.id,
        department_id=dept.id,
        district_id=shared_district.id,
        hos_user_id=user_shared.id,
        title="P2 Season 2",
        discipline="Civil",
        problem_statement="Bridge strain monitoring for second generation IoT nodes",
        proposed_solution="Next-gen sensor deployment with edge AI processing nodes",
        objectives="Sub-second latency warning alerts for heavy vehicle traffic",
        abstract="Advanced edge IoT bridge safety and structural health monitoring",
        status=LifecycleStatusEnum.APPROVED_FOR_DEVELOPMENT.value,
    )
    db_session.add_all([p_ed1, p_ed2])
    db_session.commit()

    # Resolution via ValidatorService
    z_res_1 = ValidatorService.get_project_zone(p_ed1, db_session)
    z_res_2 = ValidatorService.get_project_zone(p_ed2, db_session)

    assert z_res_1 is not None and z_res_1.code == "Z-A"
    assert z_res_2 is not None and z_res_2.code == "Z-B"

    # Resolution via IdentityService
    code_res_1 = IdentityService.get_zone_code_for_institution(db_session, inst.id, edition_id=ed1.id)
    code_res_2 = IdentityService.get_zone_code_for_institution(db_session, inst.id, edition_id=ed2.id)
    assert code_res_1 == "Z-A"
    assert code_res_2 == "Z-B"

    # Cross-edition reporting isolation: Edition 1 report only includes Edition 1 projects
    admin_u = User(
        edition_id=ed1.id,
        email="admin.isolation@test.in",
        full_name="Admin Isolation",
        role=RoleEnum.SUPER_ADMIN.value,
        password_hash=hash_password("Pass123!"),
        is_active=True,
    )
    db_session.add(admin_u)
    db_session.flush()

    rep_ed1 = ReportingService.get_statewide_report(db_session, admin_u, edition_id=ed1.id)
    rep_ed2 = ReportingService.get_statewide_report(db_session, admin_u, edition_id=ed2.id)
    assert rep_ed1.total_proposed_projects == 1
    assert rep_ed2.total_proposed_projects == 1

    # Zonal report isolation: in ed1, Zone A has 1 project, Zone B has 0 projects
    zonal_a_ed1 = ReportingService.get_zonal_report(db_session, admin_u, zone_id=zone_a.id, edition_id=ed1.id)
    zonal_b_ed1 = ReportingService.get_zonal_report(db_session, admin_u, zone_id=zone_b.id, edition_id=ed1.id)
    assert zonal_a_ed1.total_projects == 1
    assert zonal_b_ed1.total_projects == 0

    # In ed2, Zone A has 0 projects, Zone B has 1 project
    zonal_a_ed2 = ReportingService.get_zonal_report(db_session, admin_u, zone_id=zone_a.id, edition_id=ed2.id)
    zonal_b_ed2 = ReportingService.get_zonal_report(db_session, admin_u, zone_id=zone_b.id, edition_id=ed2.id)
    assert zonal_a_ed2.total_projects == 0
    assert zonal_b_ed2.total_projects == 1


def test_reporting_aggregations_use_project_district_snapshot(db_session: Session):
    """Reports accurately aggregate projects by zone using edition mappings and district snapshots."""
    edition = Edition(code="ED-REP-1", name="Reporting Edition", is_active=True)
    db_session.add(edition)
    db_session.flush()

    zone_rep = MasterService.create_zone(db_session, {"code": "Z-REP", "name": "Reporting Zone"})
    dist_rep = MasterService.create_district(db_session, {"name": "Reporting Dist", "state": "Andhra Pradesh"})
    MasterService.allocate_district_to_zone(db_session, edition.id, dist_rep.id, zone_rep.id)

    inst_rep = MasterService.create_institution(
        db_session,
        {"code": "INST-REP", "name": "Reporting Institute", "district_id": dist_rep.id, "edition_id": edition.id},
    )
    dept_rep = Department(institution_id=inst_rep.id, code="IT", name="Information Tech")
    db_session.add(dept_rep)
    db_session.flush()

    admin_user = User(
        edition_id=edition.id,
        email="admin.rep@test.in",
        full_name="Admin Rep",
        role=RoleEnum.SUPER_ADMIN.value,
        password_hash=hash_password("Pass123!"),
        is_active=True,
    )
    db_session.add(admin_user)
    db_session.flush()

    p1 = Project(
        edition_id=edition.id,
        institution_id=inst_rep.id,
        department_id=dept_rep.id,
        district_id=dist_rep.id,
        hos_user_id=admin_user.id,
        title="Reporting Project 1",
        discipline="Information Tech",
        problem_statement="Automated campus energy management and power factor optimization",
        proposed_solution="Smart energy meter with cloud telemetric monitoring dashboard",
        objectives="Reduce campus energy consumption by 25 percent annually",
        abstract="Comprehensive campus smart energy metering and audit solution",
        status=LifecycleStatusEnum.APPROVED_FOR_DEVELOPMENT.value,
    )
    p2 = Project(
        edition_id=edition.id,
        institution_id=inst_rep.id,
        department_id=dept_rep.id,
        district_id=dist_rep.id,
        hos_user_id=admin_user.id,
        title="Reporting Project 2",
        discipline="Information Tech",
        problem_statement="Water reservoir level telemetry and overflow early warning alert",
        proposed_solution="Ultrasonic wireless water level sensing array with GSM alerts",
        objectives="Prevent flood damage and monitor water reserve levels 24x7",
        abstract="Autonomous reservoir monitoring using wireless sensor networks",
        status=LifecycleStatusEnum.FUNCTIONAL_PROTOTYPE_BUILT.value,
        prototype_built_milestone=True,
    )
    db_session.add_all([p1, p2])
    db_session.commit()

    # Statewide report
    rep = ReportingService.get_statewide_report(db_session, admin_user, edition_id=edition.id)
    assert rep.total_proposed_projects == 2
    assert rep.total_approved_projects == 2

    # Verify zone breakdown
    z_item = next((z for z in rep.zone_breakdown if z.zone_id == zone_rep.id), None)
    assert z_item is not None
    assert z_item.total_projects == 2
    assert z_item.approved_projects == 2

    # Zonal report
    z_rep = ReportingService.get_zonal_report(db_session, admin_user, zone_id=zone_rep.id, edition_id=edition.id)
    assert z_rep.total_projects == 2
    assert z_rep.approved_projects == 2
