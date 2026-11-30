"""Phase 2 Additive Database Migration Test Suite (MDM-PHASE-02)

Verifies:
1. Alembic revision ancestry: 953e266d13f7 descends from c9f1a2e3b4d5.
2. Clean upgrade from base to head on a fresh SQLite database.
3. Clean upgrade on an existing database with sample data (preserving existing records & timestamps).
4. Nullability of newly added columns (expand phase contract).
5. DistrictZoneMapping unique constraints and ON DELETE RESTRICT behavior.
6. Projects.district_id FK, nullability, and ON DELETE RESTRICT behavior.
7. Safe downgrade to c9f1a2e3b4d5 removing only Phase 2 additions.
8. Clean re-upgrade after downgrade.
9. Parity between SQLAlchemy model metadata and the expanded database schema.
"""

import os
import tempfile
import sqlite3
import pytest
from datetime import datetime, timezone
import sqlalchemy as sa
from sqlalchemy import create_engine, text, inspect
from sqlalchemy.orm import sessionmaker
from alembic.config import Config
from alembic import command
from alembic.script import ScriptDirectory

from app.core.database import Base
from app.models.edition import Edition
from app.models.geography import Zone, District, DistrictZoneMapping
from app.models.institution import Institution, Department
from app.models.user import User
from app.models.project import Project


@pytest.fixture
def temp_alembic_env(monkeypatch):
    """Provides an isolated SQLite database file and configured Alembic Config object."""
    temp_dir = tempfile.mkdtemp()
    db_path = os.path.join(temp_dir, "test_phase2.db")
    db_url = f"sqlite:///{db_path}"

    monkeypatch.setenv("DATABASE_URL", db_url)

    cfg = Config("alembic.ini")
    cfg.set_main_option("sqlalchemy.url", db_url)

    yield {"db_path": db_path, "db_url": db_url, "config": cfg}


def test_alembic_revision_ancestry():
    """Verify that migration 953e266d13f7 cleanly descends from c9f1a2e3b4d5 and current head is 525f8fef6892."""
    cfg = Config("alembic.ini")
    script = ScriptDirectory.from_config(cfg)
    head_rev = script.get_current_head()
    assert head_rev == "525f8fef6892", f"Expected head 525f8fef6892, found {head_rev}"

    rev_obj = script.get_revision("953e266d13f7")
    assert rev_obj is not None, "Revision 953e266d13f7 not found"
    assert rev_obj.down_revision == "c9f1a2e3b4d5", (
        f"Expected down_revision c9f1a2e3b4d5, found {rev_obj.down_revision}"
    )


def test_upgrade_on_fresh_database(temp_alembic_env):
    """Verify that a fresh database successfully migrates from base to head."""
    cfg = temp_alembic_env["config"]
    db_path = temp_alembic_env["db_path"]

    command.upgrade(cfg, "head")

    conn = sqlite3.connect(db_path)
    cursor = conn.cursor()

    cursor.execute("SELECT name FROM sqlite_master WHERE type='table' ORDER BY name;")
    tables = {r[0] for r in cursor.fetchall()}

    assert "district_zone_mappings" in tables
    assert "projects" in tables
    assert "alembic_version" in tables

    # Verify projects columns
    cursor.execute("PRAGMA table_info(projects);")
    proj_cols = {r[1] for r in cursor.fetchall()}
    assert "district_id" in proj_cols
    assert "created_at" in proj_cols
    assert "updated_at" in proj_cols

    # Verify district_zone_mappings columns
    cursor.execute("PRAGMA table_info(district_zone_mappings);")
    dzm_cols = {r[1] for r in cursor.fetchall()}
    assert {"id", "edition_id", "district_id", "zone_id", "created_at", "updated_at"}.issubset(dzm_cols)

    # Verify indexes on district_zone_mappings
    cursor.execute("SELECT name FROM sqlite_master WHERE type='index' AND tbl_name='district_zone_mappings';")
    dzm_indexes = {r[0] for r in cursor.fetchall()}
    assert "ix_district_zone_mappings_edition_zone" in dzm_indexes

    conn.close()


def test_upgrade_on_existing_database_with_sample_data(temp_alembic_env):
    """Verify migration on an existing database with sample data preserves records and timestamps."""
    cfg = temp_alembic_env["config"]
    db_path = temp_alembic_env["db_path"]

    # 1. Upgrade to pre-Phase 2 head
    command.upgrade(cfg, "c9f1a2e3b4d5")

    conn = sqlite3.connect(db_path)
    cursor = conn.cursor()

    # Verify district_zone_mappings does NOT exist yet
    cursor.execute("SELECT name FROM sqlite_master WHERE type='table' AND name='district_zone_mappings';")
    assert cursor.fetchone() is None

    # Insert sample baseline records respecting legacy constraints
    cursor.execute(
        "INSERT INTO editions (id, code, name, is_active, created_at) VALUES (1, '2026-27', 'PolyFest 2026-27', 1, '2026-10-01 10:00:00');"
    )
    cursor.execute(
        "INSERT INTO zones (id, edition_id, code, name) VALUES (1, 1, 'ZONE-01', 'North Zone');"
    )
    cursor.execute(
        "INSERT INTO districts (id, zone_id, name, state, is_active) VALUES (1, 1, 'Visakhapatnam', 'Andhra Pradesh', 1);"
    )
    cursor.execute(
        "INSERT INTO institutions (id, edition_id, code, name, district_id, is_active, created_at) VALUES (1, 1, 'GP-VIZ', 'Govt Poly Vizag', 1, 1, '2026-10-01 11:00:00');"
    )
    cursor.execute(
        "INSERT INTO departments (id, institution_id, name, code, is_active) VALUES (1, 1, 'Computer Engineering', 'CME', 1);"
    )
    cursor.execute(
        "INSERT INTO users (id, edition_id, email, full_name, password_hash, role, is_active, created_at) "
        "VALUES (1, 1, 'user@test.gov', 'Test User', 'hashedpass', 'STUDENT', 1, '2026-10-01 12:00:00');"
    )
    cursor.execute(
        "INSERT INTO projects (id, edition_id, institution_id, department_id, hos_user_id, title, problem_statement, proposed_solution, objectives, abstract, discipline, status, prototype_built_milestone, created_at, updated_at) "
        "VALUES (1, 1, 1, 1, 1, 'Solar Monitor', 'Problem stmt', 'Solution text', 'Objectives text', 'Abstract text', 'ECE', 'DRAFT', 0, '2026-10-02 12:00:00', '2026-10-02 12:00:00');"
    )
    conn.commit()
    conn.close()

    # 2. Upgrade to head (Phase 2 migration)
    command.upgrade(cfg, "head")

    conn = sqlite3.connect(db_path)
    cursor = conn.cursor()

    # Verify existing data preservation
    cursor.execute("SELECT id, code, name, created_at, updated_at FROM editions WHERE id = 1;")
    ed = cursor.fetchone()
    assert ed[0] == 1
    assert ed[1] == "2026-27"
    assert ed[3] == "2026-10-01 10:00:00", "Pre-existing created_at on edition must remain untouched"

    cursor.execute("SELECT id, title, created_at, updated_at, district_id FROM projects WHERE id = 1;")
    proj = cursor.fetchone()
    assert proj[0] == 1
    assert proj[1] == "Solar Monitor"
    assert proj[2] == "2026-10-02 12:00:00", "Pre-existing created_at on project must remain untouched"
    assert proj[3] == "2026-10-02 12:00:00", "Pre-existing updated_at on project must remain untouched"
    assert proj[4] is None, "projects.district_id must initially be NULL (expand phase)"

    conn.close()


def test_newly_added_timestamps_are_nullable(temp_alembic_env):
    """Verify that newly added timestamp columns and projects.district_id allow NULL."""
    cfg = temp_alembic_env["config"]
    db_path = temp_alembic_env["db_path"]
    command.upgrade(cfg, "953e266d13f7")

    conn = sqlite3.connect(db_path)
    cursor = conn.cursor()

    cursor.execute("INSERT INTO editions (id, code, name, is_active, created_at, updated_at) VALUES (10, '2027-28', 'Future Edition', 0, '2027-01-01', NULL);")
    cursor.execute("INSERT INTO zones (id, edition_id, code, name, created_at, updated_at) VALUES (10, 10, 'ZONE-10', 'Test Zone', NULL, NULL);")
    cursor.execute("INSERT INTO districts (id, zone_id, name, state, is_active, created_at, updated_at) VALUES (10, 10, 'Test District', 'Andhra Pradesh', 1, NULL, NULL);")
    conn.commit()

    cursor.execute("SELECT created_at, updated_at FROM zones WHERE id = 10;")
    z_row = cursor.fetchone()
    assert z_row[0] is None
    assert z_row[1] is None

    cursor.execute("SELECT updated_at FROM editions WHERE id = 10;")
    assert cursor.fetchone()[0] is None

    conn.close()


def test_district_zone_mappings_constraints(temp_alembic_env):
    """Verify DistrictZoneMapping unique constraint and foreign key restrictions."""
    cfg = temp_alembic_env["config"]
    db_url = temp_alembic_env["db_url"]
    command.upgrade(cfg, "head")

    engine = create_engine(db_url)
    @sa.event.listens_for(engine, "connect")
    def set_sqlite_pragma(dbapi_connection, connection_record):
        cursor = dbapi_connection.cursor()
        cursor.execute("PRAGMA foreign_keys=ON")
        cursor.close()

    Session = sessionmaker(bind=engine)
    session = Session()

    # Setup parent records
    ed = Edition(code="2026-27", name="PolyFest 2026-27", is_active=True)
    z1 = Zone(edition=ed, code="ZONE-A", name="Zone A")
    z2 = Zone(edition=ed, code="ZONE-B", name="Zone B")
    d1 = District(zone=z1, name="District A", state="AP", is_active=True)
    session.add_all([ed, z1, z2, d1])
    session.commit()

    # 1. Successful mapping creation
    m1 = DistrictZoneMapping(edition_id=ed.id, district_id=d1.id, zone_id=z1.id)
    session.add(m1)
    session.commit()

    # 2. Duplicate mapping for same edition and district must fail unique constraint
    m_dup = DistrictZoneMapping(edition_id=ed.id, district_id=d1.id, zone_id=z2.id)
    session.add(m_dup)
    with pytest.raises(sa.exc.IntegrityError):
        session.commit()
    session.rollback()

    # 3. Deleting referenced Edition must be blocked by ON DELETE RESTRICT
    session.delete(ed)
    with pytest.raises(sa.exc.IntegrityError):
        session.commit()
    session.rollback()

    # 4. Deleting referenced District must be blocked by ON DELETE RESTRICT
    session.delete(d1)
    with pytest.raises(sa.exc.IntegrityError):
        session.commit()
    session.rollback()

    # 5. Deleting referenced Zone must be blocked by ON DELETE RESTRICT
    session.delete(z1)
    with pytest.raises(sa.exc.IntegrityError):
        session.commit()
    session.rollback()

    session.close()


def test_projects_district_id_relationship_and_restriction(temp_alembic_env):
    """Verify projects.district_id accepts NULL, accepts valid FK, and enforces RESTRICT."""
    cfg = temp_alembic_env["config"]
    db_url = temp_alembic_env["db_url"]
    command.upgrade(cfg, "head")

    engine = create_engine(db_url)
    @sa.event.listens_for(engine, "connect")
    def set_sqlite_pragma(dbapi_connection, connection_record):
        cursor = dbapi_connection.cursor()
        cursor.execute("PRAGMA foreign_keys=ON")
        cursor.close()

    Session = sessionmaker(bind=engine)
    session = Session()

    ed = Edition(code="2026-27", name="PolyFest 2026-27", is_active=True)
    z = Zone(edition=ed, code="ZONE-KRN", name="Kurnool Zone")
    d = District(zone=z, name="Kurnool", state="AP", is_active=True)
    inst = Institution(edition=ed, code="GP-KRN", name="Govt Poly Kurnool", district=d, is_active=True)
    dept = Department(institution=inst, name="ECE", code="ECE", is_active=True)
    u = User(edition=ed, full_name="HOD ECE", email="hos1@test.gov", password_hash="pw", role="HOS", is_active=True)
    session.add_all([ed, z, d, inst, dept, u])
    session.commit()

    # Project with NULL district_id
    p1 = Project(
        edition=ed, institution=inst, department=dept, hos_user=u,
        title="Project 1", problem_statement="P", proposed_solution="S",
        objectives="O", abstract="A", discipline="ECE", status="DRAFT",
        district_id=None
    )
    session.add(p1)
    session.commit()
    assert p1.district_id is None
    assert p1.district is None

    # Project with explicit district_id
    p2 = Project(
        edition=ed, institution=inst, department=dept, hos_user=u,
        title="Project 2", problem_statement="P", proposed_solution="S",
        objectives="O", abstract="A", discipline="ECE", status="DRAFT",
        district=d
    )
    session.add(p2)
    session.commit()
    assert p2.district_id == d.id
    assert p2.district.name == "Kurnool"

    # Attempting to delete district when referenced by Project must be blocked
    session.delete(d)
    with pytest.raises(sa.exc.IntegrityError):
        session.commit()
    session.rollback()

    session.close()


def test_downgrade_and_reupgrade_cycle(temp_alembic_env):
    """Verify clean downgrade to c9f1a2e3b4d5 and clean re-upgrade back to head."""
    cfg = temp_alembic_env["config"]
    db_path = temp_alembic_env["db_path"]

    # 1. Upgrade to head
    command.upgrade(cfg, "head")

    # 2. Downgrade back to c9f1a2e3b4d5
    command.downgrade(cfg, "c9f1a2e3b4d5")

    conn = sqlite3.connect(db_path)
    cursor = conn.cursor()

    cursor.execute("SELECT name FROM sqlite_master WHERE type='table';")
    tables_downgraded = {r[0] for r in cursor.fetchall()}
    assert "district_zone_mappings" not in tables_downgraded, "district_zone_mappings must be dropped in downgrade"

    cursor.execute("PRAGMA table_info(projects);")
    p_cols = {r[1] for r in cursor.fetchall()}
    assert "district_id" not in p_cols, "projects.district_id must be dropped in downgrade"
    assert "created_at" in p_cols, "projects.created_at was pre-existing and must remain"
    assert "updated_at" in p_cols, "projects.updated_at was pre-existing and must remain"

    cursor.execute("PRAGMA table_info(zones);")
    z_cols = {r[1] for r in cursor.fetchall()}
    assert "created_at" not in z_cols, "zones.created_at was added in Phase 2 and must be dropped"
    assert "updated_at" not in z_cols, "zones.updated_at was added in Phase 2 and must be dropped"

    cursor.execute("PRAGMA table_info(editions);")
    ed_cols = {r[1] for r in cursor.fetchall()}
    assert "created_at" in ed_cols, "editions.created_at was pre-existing and must remain"
    assert "updated_at" not in ed_cols, "editions.updated_at was added in Phase 2 and must be dropped"

    conn.close()

    # 3. Re-upgrade back to head
    command.upgrade(cfg, "head")

    conn = sqlite3.connect(db_path)
    cursor = conn.cursor()
    cursor.execute("SELECT name FROM sqlite_master WHERE type='table';")
    tables_reupgraded = {r[0] for r in cursor.fetchall()}
    assert "district_zone_mappings" in tables_reupgraded, "district_zone_mappings must re-exist after re-upgrade"
    conn.close()


def test_model_metadata_matches_expanded_schema(temp_alembic_env):
    """Verify that SQLAlchemy Base.metadata tables align with the expanded database schema."""
    cfg = temp_alembic_env["config"]
    db_url = temp_alembic_env["db_url"]
    command.upgrade(cfg, "head")

    engine = create_engine(db_url)
    insp = inspect(engine)
    db_tables = set(insp.get_table_names())

    for table_name, table_obj in Base.metadata.tables.items():
        assert table_name in db_tables, f"Model table {table_name} missing from migrated database"
        db_cols = {c["name"] for c in insp.get_columns(table_name)}
        for col in table_obj.columns:
            assert col.name in db_cols, (
                f"Column {table_name}.{col.name} in model metadata but missing from database"
            )
