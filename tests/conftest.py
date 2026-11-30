import pytest
from datetime import datetime, timezone, date
from fastapi.testclient import TestClient
from sqlalchemy import create_engine, event
from sqlalchemy.pool import StaticPool
from sqlalchemy.orm import sessionmaker, Session

from app.core.database import Base, get_db
from app.core.security import hash_password, RoleEnum
from app.main import app
from app.models.edition import Edition
from app.models.geography import Zone, District, DistrictZoneMapping
from app.models.institution import Institution, Department
from app.models.user import User
from app.models.event import Event, EventTypeEnum
from app.models.validator import ValidatorZone


# In-memory SQLite database with StaticPool so all connections share the same memory DB
test_engine = create_engine(
    "sqlite://",
    connect_args={"check_same_thread": False},
    poolclass=StaticPool
)

# Enforce foreign key constraints in SQLite test engine
@event.listens_for(test_engine, "connect")
def set_sqlite_pragma(dbapi_connection, connection_record):
    cursor = dbapi_connection.cursor()
    cursor.execute("PRAGMA foreign_keys=ON")
    cursor.close()

TestingSessionLocal = sessionmaker(autocommit=False, autoflush=False, bind=test_engine)


@pytest.fixture(scope="function")
def db_session() -> Session:
    """Create a fresh in-memory database with all tables for each test function."""
    Base.metadata.create_all(bind=test_engine)
    session = TestingSessionLocal()
    try:
        yield session
    finally:
        session.close()
        Base.metadata.drop_all(bind=test_engine)


@pytest.fixture(scope="function")
def client(db_session: Session) -> TestClient:
    """FastAPI TestClient with overridden database session."""
    def override_get_db():
        try:
            yield db_session
        finally:
            pass

    app.dependency_overrides[get_db] = override_get_db
    with TestClient(app) as test_client:
        yield test_client
    app.dependency_overrides.clear()


@pytest.fixture(scope="function")
def seeded_data(db_session: Session) -> dict:
    """Seed baseline master data and test user accounts across the 6 authenticated roles."""
    # 1. Edition
    edition = Edition(code="2026-27", name="Poly Techfest 2026-27", is_active=True)
    db_session.add(edition)
    db_session.flush()

    # 2. Zone & District (Global Master Entities - ADR-01)
    zone_bc = Zone(code="BC", name="Vijayawada Central Zone")
    zone_nz = Zone(code="NZ", name="Northern Zone")
    db_session.add_all([zone_bc, zone_nz])
    db_session.flush()

    district_1 = District(name="NTR / Krishna", state="Andhra Pradesh")
    district_2 = District(name="Visakhapatnam", state="Andhra Pradesh")
    db_session.add_all([district_1, district_2])
    db_session.flush()

    # Edition-specific DistrictZoneMappings (ADR-02)
    mapping_1 = DistrictZoneMapping(edition_id=edition.id, district_id=district_1.id, zone_id=zone_bc.id)
    mapping_2 = DistrictZoneMapping(edition_id=edition.id, district_id=district_2.id, zone_id=zone_nz.id)
    db_session.add_all([mapping_1, mapping_2])
    db_session.flush()

    # 3. Institutions & Departments (Global Master Entities - ADR-01)
    inst_1 = Institution(
        district_id=district_1.id, code="GPT01", name="Govt Polytechnic Vijayawada"
    )
    inst_2 = Institution(
        district_id=district_2.id, code="GPT02", name="Govt Polytechnic Visakhapatnam"
    )
    db_session.add_all([inst_1, inst_2])
    db_session.flush()

    dept_cs_1 = Department(institution_id=inst_1.id, code="CS", name="Computer Science & Eng")
    dept_me_1 = Department(institution_id=inst_1.id, code="ME", name="Mechanical Eng")
    dept_cs_2 = Department(institution_id=inst_2.id, code="CS", name="Computer Science & Eng")
    db_session.add_all([dept_cs_1, dept_me_1, dept_cs_2])
    db_session.flush()

    # 4. Authenticated Users (Pass: "SecurePass123!")
    hashed_pwd = hash_password("SecurePass123!")

    super_admin = User(
        edition_id=edition.id,
        email="superadmin@polytechfest.in",
        full_name="State Super Administrator",
        role=RoleEnum.SUPER_ADMIN.value,
        password_hash=hashed_pwd,
        is_active=True
    )

    admin = User(
        edition_id=edition.id,
        email="admin@polytechfest.in",
        full_name="State Techfest Admin",
        role=RoleEnum.ADMIN.value,
        password_hash=hashed_pwd,
        is_active=True
    )

    hos_cs_1 = User(
        edition_id=edition.id,
        email="hos.cs@gpt01.ac.in",
        full_name="HoS Computer GPT01",
        role=RoleEnum.HOS.value,
        password_hash=hashed_pwd,
        institution_id=inst_1.id,
        department_id=dept_cs_1.id,
        is_active=True
    )

    hos_me_1 = User(
        edition_id=edition.id,
        email="hos.me@gpt01.ac.in",
        full_name="HoS Mechanical GPT01",
        role=RoleEnum.HOS.value,
        password_hash=hashed_pwd,
        institution_id=inst_1.id,
        department_id=dept_me_1.id,
        is_active=True
    )

    hos_cs_2 = User(
        edition_id=edition.id,
        email="hos.cs@gpt02.ac.in",
        full_name="HoS Computer GPT02",
        role=RoleEnum.HOS.value,
        password_hash=hashed_pwd,
        institution_id=inst_2.id,
        department_id=dept_cs_2.id,
        is_active=True
    )

    principal_1 = User(
        edition_id=edition.id,
        email="principal@gpt01.ac.in",
        full_name="Principal GPT01",
        role=RoleEnum.PRINCIPAL.value,
        password_hash=hashed_pwd,
        institution_id=inst_1.id,
        is_active=True
    )

    zonal_principal_bc = User(
        edition_id=edition.id,
        email="zonal.bc@polytechfest.in",
        full_name="Zonal Hosting Principal BC",
        role=RoleEnum.ZONAL_PRINCIPAL.value,
        password_hash=hashed_pwd,
        institution_id=inst_1.id,
        assigned_zone_id=zone_bc.id,
        is_active=True
    )

    jury_user = User(
        edition_id=edition.id,
        email="jury.verma@polytechfest.in",
        full_name="Dr. K. Verma (Jury)",
        role=RoleEnum.JURY.value,
        password_hash=hashed_pwd,
        is_active=True
    )

    validator_1 = User(
        edition_id=edition.id,
        email="validator1@polytechfest.in",
        full_name="Validator BC (Eng. Expert)",
        role=RoleEnum.VALIDATOR.value,
        password_hash=hashed_pwd,
        is_active=True
    )

    validator_2 = User(
        edition_id=edition.id,
        email="validator2@polytechfest.in",
        full_name="Validator NZ (Domain Expert)",
        role=RoleEnum.VALIDATOR.value,
        password_hash=hashed_pwd,
        is_active=True
    )

    inactive_user = User(
        edition_id=edition.id,
        email="inactive@polytechfest.in",
        full_name="Inactive Officer",
        role=RoleEnum.HOS.value,
        password_hash=hashed_pwd,
        institution_id=inst_1.id,
        department_id=dept_cs_1.id,
        is_active=False
    )

    state_director = User(
        edition_id=edition.id,
        email="director@polytechfest.in",
        full_name="State Technical Education Director",
        role=RoleEnum.STATE_DIRECTOR.value,
        password_hash=hashed_pwd,
        is_active=True
    )

    db_session.add_all([
        super_admin, admin, state_director, hos_cs_1, hos_me_1, hos_cs_2,
        principal_1, zonal_principal_bc, jury_user,
        validator_1, validator_2, inactive_user
    ])
    db_session.flush()

    # Map validator_1 to zone_bc, validator_2 to zone_nz
    val_zone_1 = ValidatorZone(user_id=validator_1.id, zone_id=zone_bc.id)
    val_zone_2 = ValidatorZone(user_id=validator_2.id, zone_id=zone_nz.id)
    db_session.add_all([val_zone_1, val_zone_2])
    db_session.flush()

    # 5. Zonal Event
    event_bc = Event(
        edition_id=edition.id,
        zone_id=zone_bc.id,
        event_type=EventTypeEnum.ZONAL.value,
        name="Vijayawada Central Zonal Techfest",
        event_date=date(2026, 11, 20),
        registration_opens_at=datetime(2026, 11, 13, 0, 0, 0, tzinfo=timezone.utc),
        registration_closes_at=datetime(2026, 11, 18, 23, 59, 59, tzinfo=timezone.utc),
        required_jury_count=2
    )
    db_session.add(event_bc)
    db_session.commit()

    return {
        "edition": edition,
        "zone_bc": zone_bc,
        "zone_nz": zone_nz,
        "district_1": district_1,
        "district_2": district_2,
        "inst_1": inst_1,
        "inst_2": inst_2,
        "dept_cs_1": dept_cs_1,
        "dept_me_1": dept_me_1,
        "dept_cs_2": dept_cs_2,
        "super_admin": super_admin,
        "admin": admin,
        "state_director": state_director,
        "hos_cs_1": hos_cs_1,
        "hos_me_1": hos_me_1,
        "hos_cs_2": hos_cs_2,
        "principal_1": principal_1,
        "zonal_principal_bc": zonal_principal_bc,
        "jury_user": jury_user,
        "validator_1": validator_1,
        "validator_2": validator_2,
        "inactive_user": inactive_user,
        "event_bc": event_bc,
        "mapping_1": mapping_1,
        "mapping_2": mapping_2,
    }
