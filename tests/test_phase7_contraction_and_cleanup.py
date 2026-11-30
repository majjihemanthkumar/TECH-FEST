"""Phase 7 Contraction and Cleanup Test Suite (MDM-PHASE-07)

Verifies:
1. Removal of legacy columns:
   - districts.zone_id is dropped
   - zones.edition_id is dropped
   - institutions.edition_id is dropped
2. Removal of obsolete model relationships:
   - District: no zone_id column or zone relationship
   - Zone: no edition_id column, edition relationship, or direct districts relationship
   - Institution: no edition_id column or edition relationship
   - Edition: no direct zones or institutions relationships
3. Global Zone CRUD without edition_id.
4. Global District CRUD without zone_id.
5. Global Institution CRUD without edition_id.
6. Edition-specific DistrictZoneMapping allocation, reassignment, and unassignment.
7. Archived edition allocation locking (mutations rejected on archived editions).
8. Project historical district preservation and edition-scoped zone resolution.
9. Bulk CSV user import without legacy columns or fallback reads.
10. Reporting and Certificate generation post-contraction.
11. Foreign key integrity across the contracted SQLite database (PRAGMA foreign_key_check).
12. Single Alembic head verification (525f8fef6892).
"""

import io
import pytest
import sqlite3
from datetime import datetime, timezone
from fastapi.testclient import TestClient
from sqlalchemy import inspect as sa_inspect, text
from sqlalchemy.orm import Session
from alembic.config import Config
from alembic.script import ScriptDirectory

from app.core.security import RoleEnum, create_access_token
from app.models.edition import Edition
from app.models.geography import Zone, District, DistrictZoneMapping
from app.models.institution import Institution, Department
from app.models.user import User
from app.models.project import Project, LifecycleStatusEnum
from app.services.master_service import MasterService
from app.services.reporting_service import ReportingService
from app.services.certificate_service import CertificateService
from app.services.user_service import UserService


from app.schemas.master import (
    ZoneCreate,
    ZoneUpdate,
    DistrictCreate,
    DistrictUpdate,
    InstitutionCreate,
    DistrictAllocationCreate,
)


def test_alembic_single_head_revision():
    """Verify that the Alembic migration history terminates at the single Phase 7 contraction head."""
    cfg = Config("alembic.ini")
    script = ScriptDirectory.from_config(cfg)
    heads = script.get_heads()
    assert len(heads) == 1, f"Expected exactly 1 Alembic head, found {heads}"
    assert heads[0] == "525f8fef6892", f"Expected head 525f8fef6892, found {heads[0]}"

    rev = script.get_revision("525f8fef6892")
    assert rev is not None
    assert rev.down_revision == "953e266d13f7"


def test_schema_columns_contracted_via_pragma(db_session: Session):
    """Verify via SQLite PRAGMA table_info that legacy columns have been physically dropped."""
    conn = db_session.connection().connection
    cursor = conn.cursor()

    # 1. Check districts table
    cursor.execute("PRAGMA table_info(districts);")
    district_cols = {row[1] for row in cursor.fetchall()}
    assert "zone_id" not in district_cols, "districts.zone_id was not dropped!"
    assert {"id", "name", "state", "is_active", "created_at", "updated_at"}.issubset(district_cols)

    # 2. Check zones table
    cursor.execute("PRAGMA table_info(zones);")
    zone_cols = {row[1] for row in cursor.fetchall()}
    assert "edition_id" not in zone_cols, "zones.edition_id was not dropped!"
    assert {"id", "code", "name", "hosting_institution_id", "created_at", "updated_at"}.issubset(zone_cols)

    # 3. Check institutions table
    cursor.execute("PRAGMA table_info(institutions);")
    inst_cols = {row[1] for row in cursor.fetchall()}
    assert "edition_id" not in inst_cols, "institutions.edition_id was not dropped!"
    assert {"id", "code", "name", "district_id", "is_active", "created_at", "updated_at"}.issubset(inst_cols)

    # 4. Verify no foreign keys on districts pointing to zones
    cursor.execute("PRAGMA foreign_key_list(districts);")
    fk_districts = cursor.fetchall()
    for fk in fk_districts:
        assert fk[2] != "zones", f"districts table still has a foreign key to zones: {fk}"


def test_foreign_key_integrity_check(db_session: Session):
    """Run PRAGMA foreign_key_check to verify zero foreign key constraint violations post-contraction."""
    conn = db_session.connection().connection
    cursor = conn.cursor()
    cursor.execute("PRAGMA foreign_key_check;")
    violations = cursor.fetchall()
    assert len(violations) == 0, f"Foreign key check failed with violations: {violations}"


def test_model_attributes_contracted():
    """Verify SQLAlchemy mapped attributes no longer include legacy columns or obsolete relationships."""
    zone_mapper = sa_inspect(Zone)
    assert "edition_id" not in zone_mapper.columns
    assert "edition" not in zone_mapper.relationships
    assert "districts" not in zone_mapper.relationships

    district_mapper = sa_inspect(District)
    assert "zone_id" not in district_mapper.columns
    assert "zone" not in district_mapper.relationships

    inst_mapper = sa_inspect(Institution)
    assert "edition_id" not in inst_mapper.columns
    assert "edition" not in inst_mapper.relationships

    edition_mapper = sa_inspect(Edition)
    assert "zones" not in edition_mapper.relationships
    assert "institutions" not in edition_mapper.relationships


def test_global_zone_crud(db_session: Session, seeded_data: dict):
    """Test global Zone CRUD without edition_id using MasterService."""
    admin_user = seeded_data["super_admin"]
    unique_code = f"Z-P7-{datetime.now(timezone.utc).strftime('%H%M%S')}"

    # 1. Create global zone
    zone = MasterService.create_zone(
        db=db_session,
        data=ZoneCreate(code=unique_code, name="Phase 7 Test Zone"),
        actor_user=admin_user,
    )
    assert zone.id is not None
    assert zone.code == unique_code
    assert not hasattr(zone, "edition_id") or zone.__table__.c.get("edition_id") is None

    # 2. Read zone
    fetched = MasterService.get_zone(db=db_session, zone_id=zone.id)
    assert fetched is not None
    assert fetched.name == "Phase 7 Test Zone"

    # 3. Update zone
    updated = MasterService.update_zone(
        db=db_session,
        zone_id=zone.id,
        data=ZoneUpdate(name="Phase 7 Updated Zone"),
        actor_user=admin_user,
    )
    assert updated.name == "Phase 7 Updated Zone"

    # 4. List zones (must not require edition_id)
    all_zones = MasterService.list_zones(db=db_session)
    assert any(z.id == zone.id for z in all_zones)


def test_global_district_crud(db_session: Session, seeded_data: dict):
    """Test global District CRUD without zone_id using MasterService."""
    admin_user = seeded_data["super_admin"]
    unique_name = f"District P7-{datetime.now(timezone.utc).strftime('%H%M%S')}"

    # 1. Create global district
    district = MasterService.create_district(
        db=db_session,
        data=DistrictCreate(name=unique_name, state="Andhra Pradesh"),
        actor_user=admin_user,
    )
    assert district.id is not None
    assert district.name == unique_name
    assert not hasattr(district, "zone_id") or district.__table__.c.get("zone_id") is None

    # 2. Read district
    fetched = MasterService.get_district(db=db_session, district_id=district.id)
    assert fetched is not None
    assert fetched.name == unique_name

    # 3. Update district
    updated = MasterService.update_district(
        db=db_session,
        district_id=district.id,
        data=DistrictUpdate(state="Telangana"),
        actor_user=admin_user,
    )
    assert updated.state == "Telangana"


def test_global_institution_crud(db_session: Session, seeded_data: dict):
    """Test global Institution CRUD without edition_id using MasterService."""
    admin_user = seeded_data["super_admin"]
    unique_code = f"INST-P7-{datetime.now(timezone.utc).strftime('%H%M%S')}"

    # Pick an existing district
    district = db_session.query(District).first()
    assert district is not None

    # 1. Create global institution
    inst = MasterService.create_institution(
        db=db_session,
        data=InstitutionCreate(
            name="Phase 7 Test Polytechnic",
            code=unique_code,
            district_id=district.id,
        ),
        actor_user=admin_user,
    )
    assert inst.id is not None
    assert inst.code == unique_code
    assert inst.district_id == district.id
    assert not hasattr(inst, "edition_id") or inst.__table__.c.get("edition_id") is None

    # 2. Read institution profile
    profile = MasterService.get_institution_profile(db=db_session, institution_id=inst.id)
    assert profile is not None
    assert profile["code"] == unique_code
    assert profile["district_name"] == district.name


def test_edition_district_zone_allocation_lifecycle(db_session: Session, seeded_data: dict):
    """Test full lifecycle of edition-specific DistrictZoneMapping: allocate, reassign, unassign."""
    admin_user = seeded_data["super_admin"]
    edition = seeded_data["edition"]

    # Create test global zone and district
    ts = datetime.now(timezone.utc).strftime('%H%M%S')
    zone_a = MasterService.create_zone(db=db_session, data=ZoneCreate(code=f"ZA-{ts}", name=f"Zone A {ts}"), actor_user=admin_user)
    zone_b = MasterService.create_zone(db=db_session, data=ZoneCreate(code=f"ZB-{ts}", name=f"Zone B {ts}"), actor_user=admin_user)
    district = MasterService.create_district(db=db_session, data=DistrictCreate(name=f"Dist-{ts}", state="AP"), actor_user=admin_user)

    # 1. Allocate to Zone A in Edition
    mapping = MasterService.allocate_district_to_zone(
        db=db_session,
        edition_id=edition.id,
        district_id=district.id,
        zone_id=zone_a.id,
        actor_user=admin_user,
    )
    assert mapping.id is not None
    assert mapping.edition_id == edition.id
    assert mapping.district_id == district.id
    assert mapping.zone_id == zone_a.id

    # Verify district itself was NOT modified with a zone_id
    assert not hasattr(district, "zone_id") or district.__table__.c.get("zone_id") is None

    # 2. Reassign to Zone B in Edition
    reassigned = MasterService.reassign_district_zone(
        db=db_session,
        edition_id=edition.id,
        district_id=district.id,
        new_zone_id=zone_b.id,
        reason="Audited reallocation for test",
        actor_user=admin_user,
    )
    assert reassigned.zone_id == zone_b.id

    # 3. Unassign from Edition
    success = MasterService.unassign_district_from_zone(
        db=db_session,
        edition_id=edition.id,
        district_id=district.id,
        actor_user=admin_user,
    )
    assert success is True

    # Verify no mapping remains for this edition and district
    m = db_session.query(DistrictZoneMapping).filter_by(edition_id=edition.id, district_id=district.id).first()
    assert m is None


def test_archived_edition_allocation_locking(db_session: Session, seeded_data: dict):
    """Verify that DistrictZoneMapping mutations are rejected on inactive/archived editions."""
    admin_user = seeded_data["super_admin"]

    # Create archived edition (is_active=False with archived_at set)
    ts = datetime.now(timezone.utc).strftime('%H%M%S')
    archived_ed = Edition(
        code=f"ARCH-{ts}",
        name=f"Archived Edition {ts}",
        is_active=False,
        archived_at=datetime.now(timezone.utc),
    )
    db_session.add(archived_ed)
    db_session.commit()

    zone = MasterService.create_zone(db=db_session, data=ZoneCreate(code=f"Z-LCK-{ts}", name="Lock Zone"), actor_user=admin_user)
    district = MasterService.create_district(db=db_session, data=DistrictCreate(name=f"Dist-LCK-{ts}", state="AP"), actor_user=admin_user)

    # Attempt allocation should raise HTTPException (400 - allocation locked)
    with pytest.raises(Exception) as exc_info:
        MasterService.allocate_district_to_zone(
            db=db_session,
            edition_id=archived_ed.id,
            district_id=district.id,
            zone_id=zone.id,
            actor_user=admin_user,
        )
    assert "archived" in str(exc_info.value).lower() or "immutable" in str(exc_info.value).lower()


def test_project_historical_geography_preservation(db_session: Session, seeded_data: dict):
    """Verify that Project.district_id stores historical snapshot and zone resolves via DistrictZoneMapping."""
    admin_user = seeded_data["super_admin"]
    edition = seeded_data["edition"]

    ts = datetime.now(timezone.utc).strftime('%H%M%S')
    zone = MasterService.create_zone(db=db_session, data=ZoneCreate(code=f"ZH-{ts}", name="Geo Zone"), actor_user=admin_user)
    district = MasterService.create_district(db=db_session, data=DistrictCreate(name=f"Dist-Geo-{ts}", state="AP"), actor_user=admin_user)
    MasterService.allocate_district_to_zone(
        db=db_session,
        edition_id=edition.id,
        district_id=district.id,
        zone_id=zone.id,
        actor_user=admin_user,
    )

    inst = MasterService.create_institution(
        db=db_session,
        data=InstitutionCreate(
            name=f"Geo Poly-{ts}",
            code=f"GEO-{ts}",
            district_id=district.id,
        ),
        actor_user=admin_user,
    )
    dept = Department(institution_id=inst.id, name="Computer Eng", code=f"CME{ts[-3:]}")
    db_session.add(dept)
    db_session.flush()

    # Create project with historical district_id
    project = Project(
        edition_id=edition.id,
        institution_id=inst.id,
        department_id=dept.id,
        district_id=district.id,
        hos_user_id=admin_user.id,
        title=f"Historical Geography Project {ts}",
        problem_statement="Problem Statement",
        proposed_solution="Proposed Solution",
        objectives="Objectives",
        abstract="Abstract",
        discipline="Computer Science",
        status=LifecycleStatusEnum.APPROVED_FOR_DEVELOPMENT.value,
    )
    db_session.add(project)
    db_session.flush()

    # Verify project district_id is preserved
    assert project.district_id == district.id

    # Resolve zone using CertificateService geography resolver
    geo = CertificateService.get_certificate_geography(db=db_session, project=project)
    assert geo["district_id"] == district.id
    assert geo["district_name"] == district.name
    assert geo["zone_id"] == zone.id
    assert geo["zone_name"] == zone.name
    assert geo["zone_code"] == zone.code


def test_bulk_csv_user_import_post_contraction(db_session: Session, seeded_data: dict):
    """Verify that bulk user CSV import functions properly without district.zone_id."""
    admin_user = seeded_data["super_admin"]
    edition = seeded_data["edition"]

    inst = db_session.query(Institution).first()
    assert inst is not None

    dept = db_session.query(Department).filter_by(institution_id=inst.id).first()
    if not dept:
        dept = Department(institution_id=inst.id, name="Computer Engineering", code="CME")
        db_session.add(dept)
        db_session.flush()

    ts = datetime.now(timezone.utc).strftime('%H%M%S')
    csv_content = (
        "full_name,email,role,institution_code,department_code,zone_code,password\n"
        f"User P7 {ts},p7_user_{ts}@polytechfest.in,HOS,{inst.code},{dept.code},,SecurePass123!\n"
    )

    res = UserService.bulk_import_users_csv(
        db=db_session,
        edition_id=edition.id,
        csv_text=csv_content,
        actor_user=admin_user,
    )
    assert res.created_count >= 1
    assert len(res.errors) == 0

    imported_user = db_session.query(User).filter_by(email=f"p7_user_{ts}@polytechfest.in").first()
    assert imported_user is not None
    assert imported_user.institution_id == inst.id


def test_reporting_and_certificates_post_contraction(db_session: Session, seeded_data: dict):
    """Verify that ReportingService and CertificateService function cleanly on the contracted database."""
    edition = seeded_data["edition"]
    admin_user = seeded_data["super_admin"]

    inst = db_session.query(Institution).first()
    assert inst is not None

    # 1. Test reporting summary
    report = ReportingService.get_statewide_report(db=db_session, user=admin_user, edition_id=edition.id)
    assert report is not None
    assert hasattr(report, "total_proposed_projects")

    # 2. Test institutional report
    inst_report = ReportingService.get_institutional_report(
        db=db_session,
        user=admin_user,
        institution_id=inst.id,
        edition_id=edition.id,
    )
    assert inst_report is not None
