import pytest
from datetime import datetime, timezone, timedelta
from sqlalchemy.orm import configure_mappers, Session
from sqlalchemy import DateTime, exc

from app.core.database import Base, TimestampMixin
from app.models.edition import Edition
from app.models.geography import Zone, District, DistrictZoneMapping
from app.models.institution import Institution, Department
from app.models.user import User
from app.models.project import (
    Project,
    StudentMember,
    Mentor,
    ProgressUpdate,
    ProjectSubmissionVersion,
    ProjectIdSequence,
)
from app.models.event import Event, EventRegistration
from app.models.evaluation import (
    JuryAssignment,
    JuryEvaluation,
    CriterionScore,
    ScoreCorrection,
    ScoreCorrectionRequest,
    EventAward,
    JuryZone,
)
from app.models.certificate import Certificate
from app.models.notification import Notification
from app.models.validator import (
    ValidatorZone,
    ProjectValidatorAssignment,
    ProjectValidationHistory,
)
from app.models.audit import AuditLog

EXPECTED_APPLICATION_MODELS = [
    Edition,
    Zone,
    District,
    DistrictZoneMapping,
    Institution,
    Department,
    User,
    Project,
    StudentMember,
    Mentor,
    ProgressUpdate,
    ProjectSubmissionVersion,
    ProjectIdSequence,
    Event,
    EventRegistration,
    JuryAssignment,
    JuryEvaluation,
    CriterionScore,
    ScoreCorrection,
    ScoreCorrectionRequest,
    EventAward,
    JuryZone,
    Certificate,
    Notification,
    ValidatorZone,
    ProjectValidatorAssignment,
    ProjectValidationHistory,
    AuditLog,
]


def normalize_utc(dt: datetime | None) -> datetime | None:
    """Helper to normalize naive datetimes returned by SQLite drivers to UTC."""
    if dt is None:
        return None
    return dt if dt.tzinfo else dt.replace(tzinfo=timezone.utc)


# =====================================================================
# 1. Mapper Configuration and Model Inventory Inspection
# =====================================================================
def test_mapper_configuration_sanity():
    """Verify configure_mappers succeeds with zero relationship/backref conflicts."""
    configure_mappers()


def test_model_inventory_and_timestamp_mixin_inheritance():
    """
    Verifies that:
    1. Exactly 28 application models are registered in Base.registry.mappers.
    2. Internal Alembic tables (alembic_version) are excluded.
    3. Every application model inherits TimestampMixin.
    4. Both created_at and updated_at exist and are DateTime(timezone=True) columns.
    """
    registered_classes = {mapper.class_ for mapper in Base.registry.mappers}

    # Exactly 28 application models (27 existing + 1 DistrictZoneMapping)
    assert len(registered_classes) == 28, (
        f"Expected 28 registered models, found {len(registered_classes)}: "
        f"{[cls.__name__ for cls in registered_classes]}"
    )
    assert registered_classes == set(EXPECTED_APPLICATION_MODELS)

    # Exclude alembic_version or internal metadata
    table_names = [cls.__tablename__ for cls in registered_classes]
    assert "alembic_version" not in table_names

    for model_cls in registered_classes:
        assert issubclass(model_cls, TimestampMixin), (
            f"Model {model_cls.__name__} does not inherit TimestampMixin"
        )

        table = model_cls.__table__
        assert "created_at" in table.columns, f"Model {model_cls.__name__} missing created_at"
        assert "updated_at" in table.columns, f"Model {model_cls.__name__} missing updated_at"

        created_col = table.columns["created_at"]
        updated_col = table.columns["updated_at"]

        assert isinstance(created_col.type, DateTime), (
            f"{model_cls.__name__}.created_at is not DateTime"
        )
        assert created_col.type.timezone is True, (
            f"{model_cls.__name__}.created_at timezone flag is not True"
        )
        assert isinstance(updated_col.type, DateTime), (
            f"{model_cls.__name__}.updated_at is not DateTime"
        )
        assert updated_col.type.timezone is True, (
            f"{model_cls.__name__}.updated_at timezone flag is not True"
        )


# =====================================================================
# 2. Insert Initialization and Deterministic Update Refresh
# =====================================================================
def test_timestamp_insert_initialization(db_session: Session):
    """Verify that inserting a record sets created_at and updated_at."""
    edition = Edition(code="PH1-ED1", name="Phase 1 Edition", is_active=True)
    db_session.add(edition)
    db_session.flush()

    assert edition.created_at is not None
    assert edition.updated_at is not None

    created_norm = normalize_utc(edition.created_at)
    updated_norm = normalize_utc(edition.updated_at)
    assert abs((created_norm - updated_norm).total_seconds()) <= 2.0


def test_deterministic_timestamp_orm_update(db_session: Session):
    """
    Tests ORM update refresh deterministically without sleeps.
    Pre-dates created_at, then updates the entity, verifying updated_at refreshes.
    """
    edition = Edition(code="PH1-ED2", name="Initial Name", is_active=True)
    # Set an explicit historical timestamp for created_at
    historical_dt = datetime.now(timezone.utc) - timedelta(days=2)
    edition.created_at = historical_dt
    edition.updated_at = historical_dt
    db_session.add(edition)
    db_session.flush()

    assert normalize_utc(edition.created_at) == historical_dt

    # Update entity and flush
    edition.name = "Updated Name"
    db_session.flush()
    db_session.refresh(edition)

    assert normalize_utc(edition.updated_at) > normalize_utc(edition.created_at)


# =====================================================================
# 3. Immutability Preservation (AuditLog, SubmissionVersion, ValidationHistory)
# =====================================================================
def test_audit_log_immutability(db_session: Session):
    """
    Verify that AuditLog:
    1. Inherits TimestampMixin structure.
    2. Has updated_at with onupdate=None.
    3. Blocks update and delete via application-level event listeners.
    """
    # 1. Verify schema onupdate is disabled
    assert AuditLog.__table__.columns["updated_at"].onupdate is None

    audit_entry = AuditLog(
        action="LOGIN",
        target_table="users",
        target_record_id=1,
    )
    db_session.add(audit_entry)
    db_session.flush()

    assert audit_entry.created_at is not None
    assert audit_entry.updated_at is not None

    # 2. Verify RuntimeError on update
    audit_entry.action = "TAMPERED"
    with pytest.raises(RuntimeError, match="strictly immutable and cannot be updated"):
        db_session.flush()

    db_session.rollback()

    # 3. Verify RuntimeError on delete
    entry_to_delete = AuditLog(
        action="LOGOUT",
        target_table="users",
        target_record_id=1,
    )
    db_session.add(entry_to_delete)
    db_session.flush()

    with pytest.raises(RuntimeError, match="strictly immutable and cannot be deleted"):
        db_session.delete(entry_to_delete)
        db_session.flush()

    db_session.rollback()


def test_snapshot_ledgers_disable_onupdate_mutation():
    """Verify that ProjectSubmissionVersion and ProjectValidationHistory omit onupdate hooks."""
    assert ProjectSubmissionVersion.__table__.columns["updated_at"].onupdate is None
    assert ProjectValidationHistory.__table__.columns["updated_at"].onupdate is None


# =====================================================================
# 4. DistrictZoneMapping Relationships, Constraints & Deletion Protection
# =====================================================================
def test_district_zone_mapping_crud_and_relationships(db_session: Session):
    """Verify DistrictZoneMapping creates, links, and navigates relationships."""
    edition = Edition(code="ED-MAP1", name="Edition Map Test", is_active=True)
    db_session.add(edition)
    db_session.flush()

    zone = Zone(edition_id=edition.id, code="ZMAP", name="Zone Map")
    db_session.add(zone)
    db_session.flush()

    district = District(zone_id=zone.id, name="District Map", state="Andhra Pradesh")
    db_session.add(district)
    db_session.flush()

    mapping = DistrictZoneMapping(
        edition_id=edition.id,
        district_id=district.id,
        zone_id=zone.id,
    )
    db_session.add(mapping)
    db_session.flush()

    # Relationship navigation
    assert mapping.edition.id == edition.id
    assert mapping.district.id == district.id
    assert mapping.zone.id == zone.id

    assert mapping in edition.district_zone_mappings
    assert mapping in district.district_zone_mappings
    assert mapping in zone.district_zone_mappings

    assert mapping.created_at is not None
    assert mapping.updated_at is not None


def test_district_zone_mapping_unique_constraint(db_session: Session):
    """Verify that (edition_id, district_id) is unique."""
    edition = Edition(code="ED-UQ", name="Edition Unique Test", is_active=True)
    db_session.add(edition)
    db_session.flush()

    zone1 = Zone(edition_id=edition.id, code="ZUQ1", name="Zone UQ 1")
    zone2 = Zone(edition_id=edition.id, code="ZUQ2", name="Zone UQ 2")
    db_session.add_all([zone1, zone2])
    db_session.flush()

    district = District(zone_id=zone1.id, name="District UQ", state="Andhra Pradesh")
    db_session.add(district)
    db_session.flush()

    mapping1 = DistrictZoneMapping(
        edition_id=edition.id,
        district_id=district.id,
        zone_id=zone1.id,
    )
    db_session.add(mapping1)
    db_session.flush()

    # Attempt duplicate mapping of the same district in the same edition
    mapping2 = DistrictZoneMapping(
        edition_id=edition.id,
        district_id=district.id,
        zone_id=zone2.id,
    )
    db_session.add(mapping2)
    with pytest.raises(exc.IntegrityError):
        db_session.flush()

    db_session.rollback()


def test_edition_deletion_blocked_by_district_zone_mapping(db_session: Session):
    """
    Verify that deleting an Edition with active DistrictZoneMapping
    is rejected by database-level RESTRICT and not bypassed by ORM cascades.
    """
    edition = Edition(code="ED-REST-E", name="Edition Restrict Test", is_active=True)
    db_session.add(edition)
    db_session.flush()

    zone = Zone(edition_id=edition.id, code="ZREST-E", name="Zone Restrict E")
    db_session.add(zone)
    db_session.flush()

    district = District(zone_id=zone.id, name="District Restrict E", state="Andhra Pradesh")
    db_session.add(district)
    db_session.flush()

    mapping = DistrictZoneMapping(
        edition_id=edition.id,
        district_id=district.id,
        zone_id=zone.id,
    )
    db_session.add(mapping)
    db_session.flush()

    # Attempt to delete the edition
    db_session.delete(edition)
    with pytest.raises(exc.IntegrityError):
        db_session.flush()

    db_session.rollback()


def test_district_deletion_blocked_by_district_zone_mapping(db_session: Session):
    """
    Verify that deleting a District with active DistrictZoneMapping
    is rejected by database-level RESTRICT and not bypassed by ORM cascades.
    """
    edition = Edition(code="ED-REST-D", name="Edition Restrict Test D", is_active=True)
    db_session.add(edition)
    db_session.flush()

    zone = Zone(edition_id=edition.id, code="ZREST-D", name="Zone Restrict D")
    db_session.add(zone)
    db_session.flush()

    district = District(zone_id=zone.id, name="District Restrict D", state="Andhra Pradesh")
    db_session.add(district)
    db_session.flush()

    mapping = DistrictZoneMapping(
        edition_id=edition.id,
        district_id=district.id,
        zone_id=zone.id,
    )
    db_session.add(mapping)
    db_session.flush()

    # Attempt to delete the district
    db_session.delete(district)
    with pytest.raises(exc.IntegrityError):
        db_session.flush()

    db_session.rollback()


def test_zone_deletion_blocked_by_district_zone_mapping(db_session: Session):
    """
    Verify that deleting a Zone with active DistrictZoneMapping
    is rejected by database-level RESTRICT and not bypassed by ORM cascades.
    """
    edition = Edition(code="ED-REST-Z", name="Edition Restrict Test Z", is_active=True)
    db_session.add(edition)
    db_session.flush()

    zone = Zone(edition_id=edition.id, code="ZREST-Z", name="Zone Restrict Z")
    db_session.add(zone)
    db_session.flush()

    district = District(zone_id=zone.id, name="District Restrict Z", state="Andhra Pradesh")
    db_session.add(district)
    db_session.flush()

    mapping = DistrictZoneMapping(
        edition_id=edition.id,
        district_id=district.id,
        zone_id=zone.id,
    )
    db_session.add(mapping)
    db_session.flush()

    # Attempt to delete the zone
    db_session.delete(zone)
    with pytest.raises(exc.IntegrityError):
        db_session.flush()

    db_session.rollback()


# =====================================================================
# 5. Project Historical District Snapshot Attribute
# =====================================================================
def test_project_district_id_attribute_and_nullability(db_session: Session):
    """
    Verify Project.district_id:
    1. Accepts NULL during the expand phase.
    2. Accepts a valid District ID and resolves relationship navigation.
    """
    edition = Edition(code="ED-PROJ", name="Edition Project Test", is_active=True)
    db_session.add(edition)
    db_session.flush()

    zone = Zone(edition_id=edition.id, code="ZPROJ", name="Zone Proj")
    db_session.add(zone)
    db_session.flush()

    district = District(zone_id=zone.id, name="District Proj", state="Andhra Pradesh")
    db_session.add(district)
    db_session.flush()

    inst = Institution(
        edition_id=edition.id,
        district_id=district.id,
        code="INST-PRJ",
        name="Project Inst",
    )
    db_session.add(inst)
    db_session.flush()

    dept = Department(institution_id=inst.id, code="CS", name="Computer Science")
    db_session.add(dept)
    db_session.flush()

    user = User(
        edition_id=edition.id,
        email="hos_prj@poly.ac.in",
        full_name="HOS Project",
        role="HOS",
        password_hash="fakehash",
        institution_id=inst.id,
        department_id=dept.id,
    )
    db_session.add(user)
    db_session.flush()

    # 1. Nullable project.district_id (Expand Phase compatibility)
    p_null = Project(
        edition_id=edition.id,
        institution_id=inst.id,
        department_id=dept.id,
        hos_user_id=user.id,
        title="Project Null District",
        problem_statement="PS",
        proposed_solution="PSOL",
        objectives="OBJ",
        abstract="ABS",
        discipline="Computer",
        district_id=None,
    )
    db_session.add(p_null)
    db_session.flush()
    assert p_null.district_id is None
    assert p_null.district is None

    # 2. Populated project.district_id
    p_dist = Project(
        edition_id=edition.id,
        institution_id=inst.id,
        department_id=dept.id,
        hos_user_id=user.id,
        title="Project With District",
        problem_statement="PS",
        proposed_solution="PSOL",
        objectives="OBJ",
        abstract="ABS",
        discipline="Computer",
        district_id=district.id,
    )
    db_session.add(p_dist)
    db_session.flush()

    assert p_dist.district_id == district.id
    assert p_dist.district is not None
    assert p_dist.district.name == "District Proj"
    assert p_dist in district.projects
