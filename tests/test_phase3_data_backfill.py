"""Phase 3 Master Data & Timestamp Backfill Test Suite (MDM-PHASE-03)

Comprehensive test suite verifying:
1. Valid manifest execution and database update.
2. Missing project IDs rejection.
3. Duplicate project IDs rejection.
4. Invalid (nonexistent) district IDs rejection.
5. NULL district IDs rejection.
6. Pending approvals rejection by default.
7. Invalid and UNRESOLVED classifications rejection.
8. District-zone mapping creation from legacy links.
9. Duplicate mapping prevention.
10. Invalid zone reference handling.
11. Pre-existing timestamp preservation.
12. Parent-derived timestamp handling (Tier 3).
13. Tier 4 fallback handling.
14. Dry-run does not modify data.
15. Transaction rollback on failure.
16. Idempotent repeated execution.
17. Execution report generation and checksum verification.
"""

import os
import json
import sqlite3
import tempfile
import pytest
from datetime import datetime, timezone
from alembic.config import Config
from alembic import command

from scripts.backfill_master_data import MasterDataBackfiller, BackfillValidationError


@pytest.fixture
def test_db_env(monkeypatch):
    """
    Sets up an isolated SQLite database file migrated to Alembic head,
    seeded with initial master data for backfill testing.
    """
    temp_dir = tempfile.mkdtemp()
    db_path = os.path.join(temp_dir, "test_backfill.db")
    db_url = f"sqlite:///{db_path}"

    monkeypatch.setenv("DATABASE_URL", db_url)

    cfg = Config("alembic.ini")
    cfg.set_main_option("sqlalchemy.url", db_url)

    # Migrate fresh DB to Phase 2 expand schema for backfill testing
    command.upgrade(cfg, "953e266d13f7")

    conn = sqlite3.connect(db_path)
    cursor = conn.cursor()

    # Seed baseline editions, zones, districts, institutions, departments, users, projects
    cursor.execute("INSERT INTO editions (id, code, name, is_active, created_at) VALUES (1, '2026-27', 'PolyFest 2026-27', 1, '2026-10-01 10:00:00');")
    cursor.execute("INSERT INTO editions (id, code, name, is_active, created_at) VALUES (2, 'STAGE-2026', 'Staging Edition', 0, '2026-10-02 10:00:00');")

    cursor.execute("INSERT INTO zones (id, edition_id, code, name, created_at) VALUES (1, 1, 'BC', 'Vijayawada Central', '2026-10-01 10:00:00');")
    cursor.execute("INSERT INTO zones (id, edition_id, code, name, created_at) VALUES (2, 1, 'NZ', 'Visakhapatnam Zone', '2026-10-01 10:00:00');")
    cursor.execute("INSERT INTO zones (id, edition_id, code, name, created_at) VALUES (11, 2, 'STAGE-Z1', 'Staging Zone 1', '2026-10-02 10:00:00');")

    cursor.execute("INSERT INTO districts (id, zone_id, name, state, is_active, created_at) VALUES (1, 1, 'NTR', 'AP', 1, '2026-10-01 10:00:00');")
    cursor.execute("INSERT INTO districts (id, zone_id, name, state, is_active, created_at) VALUES (2, 1, 'Krishna', 'AP', 1, '2026-10-01 10:00:00');")
    cursor.execute("INSERT INTO districts (id, zone_id, name, state, is_active, created_at) VALUES (17, 2, 'Visakhapatnam', 'AP', 1, '2026-10-01 10:00:00');")
    cursor.execute("INSERT INTO districts (id, zone_id, name, state, is_active, created_at) VALUES (36, 11, 'Staging District 1', 'AP', 1, '2026-10-02 10:00:00');")

    cursor.execute("INSERT INTO institutions (id, edition_id, code, name, district_id, is_active, created_at) VALUES (1, 1, 'GPT01', 'Govt Poly Vijayawada', 1, 1, '2026-10-01 10:00:00');")
    cursor.execute("INSERT INTO institutions (id, edition_id, code, name, district_id, is_active, created_at) VALUES (3, 2, 'STAGE-P1', 'Polytechnic 1', 36, 1, '2026-10-02 10:00:00');")

    cursor.execute("INSERT INTO departments (id, institution_id, name, code, is_active, created_at) VALUES (1, 1, 'Computer Engineering', 'CME', 1, '2026-10-01 10:00:00');")
    cursor.execute("INSERT INTO departments (id, institution_id, name, code, is_active, created_at) VALUES (2, 3, 'Mechanical Engineering', 'ME', 1, '2026-10-02 10:00:00');")

    cursor.execute("INSERT INTO users (id, edition_id, email, full_name, password_hash, role, is_active, created_at) VALUES (1, 1, 'user1@test.gov', 'User 1', 'pw', 'HOS', 1, '2026-10-01 10:00:00');")

    # Project 1 (Edition 1, NTR) with verified historical created_at
    cursor.execute("""
        INSERT INTO projects (id, edition_id, institution_id, department_id, hos_user_id, permanent_project_id, title,
                              problem_statement, proposed_solution, objectives, abstract, discipline, status,
                              prototype_built_milestone, district_id, created_at, updated_at)
        VALUES (1, 1, 1, 1, 1, '26-PTC-BC-001', 'Solar Tracker', 'P', 'S', 'O', 'A', 'ECE', 'APPROVED', 0, NULL,
                '2026-10-15 12:00:00', '2026-10-15 12:00:00');
    """)

    # Project 2 (Edition 2, Staging District)
    cursor.execute("""
        INSERT INTO projects (id, edition_id, institution_id, department_id, hos_user_id, permanent_project_id, title,
                              problem_statement, proposed_solution, objectives, abstract, discipline, status,
                              prototype_built_milestone, district_id, created_at, updated_at)
        VALUES (2, 2, 3, 2, 1, '26-PTC-STAGE-Z1-001', 'Staging Sensor', 'P', 'S', 'O', 'A', 'ME', 'DRAFT', 0, NULL,
                '2026-10-20 09:00:00', '2026-10-20 09:00:00');
    """)

    # Student member linked to Project 1 with uninitialized created_at
    cursor.execute("""
        INSERT INTO student_members (id, project_id, full_name, enrollment_no, email, phone, sequence_order, created_at, updated_at)
        VALUES (1, 1, 'Student A', '2001', 's1@test.gov', '9999999999', 1, NULL, NULL);
    """)

    conn.commit()
    conn.close()

    yield {"temp_dir": temp_dir, "db_path": db_path}


def create_manifest_file(temp_dir: str, entries: list) -> str:
    """Helper to write test manifest JSON."""
    manifest_path = os.path.join(temp_dir, "test_manifest.json")
    with open(manifest_path, "w", encoding="utf-8") as f:
        json.dump(entries, f, indent=2)
    return manifest_path


def test_valid_manifest_full_backfill(test_db_env):
    """Test 1: Full backfill with valid approved manifest updates project district and mappings."""
    db_path = test_db_env["db_path"]
    temp_dir = test_db_env["temp_dir"]

    manifest_entries = [
        {
            "project_id": 1,
            "approved_district_id": 1,
            "classification": "INFERRED",
            "evidence_or_justification": "Perm ID encodes Zone BC. Campus address at Benz Circle.",
            "reviewer_approval_status": "APPROVED",
            "notes": "Approved by State Directorate."
        },
        {
            "project_id": 2,
            "approved_district_id": 36,
            "classification": "INFERRED",
            "evidence_or_justification": "Perm ID encodes Zone STAGE-Z1.",
            "reviewer_approval_status": "APPROVED",
            "notes": "Approved by State Directorate."
        }
    ]
    manifest_path = create_manifest_file(temp_dir, manifest_entries)

    backfiller = MasterDataBackfiller(db_path=db_path, manifest_path=manifest_path, dry_run=False)
    report = backfiller.execute()

    assert report["status"] == "SUCCESS"
    assert report["project_districts_summary"]["updated"] == 2
    assert report["district_zone_mappings_summary"]["inserted"] == 4

    conn = sqlite3.connect(db_path)
    cursor = conn.cursor()

    cursor.execute("SELECT id, district_id FROM projects ORDER BY id;")
    p_rows = cursor.fetchall()
    assert p_rows == [(1, 1), (2, 36)]

    cursor.execute("SELECT COUNT(*) FROM district_zone_mappings;")
    assert cursor.fetchone()[0] == 4

    conn.close()


def test_missing_project_ids(test_db_env):
    """Test 2: Rejects manifest when any database project is omitted."""
    db_path = test_db_env["db_path"]
    temp_dir = test_db_env["temp_dir"]

    # Manifest only declares project 1, omitting project 2
    manifest_entries = [
        {
            "project_id": 1,
            "approved_district_id": 1,
            "classification": "INFERRED",
            "evidence_or_justification": "Perm ID encodes Zone BC.",
            "reviewer_approval_status": "APPROVED",
            "notes": "Approved"
        }
    ]
    manifest_path = create_manifest_file(temp_dir, manifest_entries)

    backfiller = MasterDataBackfiller(db_path=db_path, manifest_path=manifest_path)
    with pytest.raises(BackfillValidationError, match="Database contains projects not declared in manifest"):
        backfiller.execute()


def test_duplicate_project_ids(test_db_env):
    """Test 3: Rejects manifest with duplicate project entries."""
    db_path = test_db_env["db_path"]
    temp_dir = test_db_env["temp_dir"]

    manifest_entries = [
        {
            "project_id": 1,
            "approved_district_id": 1,
            "classification": "INFERRED",
            "evidence_or_justification": "E1",
            "reviewer_approval_status": "APPROVED",
            "notes": "N1"
        },
        {
            "project_id": 1,
            "approved_district_id": 2,
            "classification": "INFERRED",
            "evidence_or_justification": "E2",
            "reviewer_approval_status": "APPROVED",
            "notes": "N2"
        }
    ]
    manifest_path = create_manifest_file(temp_dir, manifest_entries)

    backfiller = MasterDataBackfiller(db_path=db_path, manifest_path=manifest_path)
    with pytest.raises(BackfillValidationError, match="Duplicate project_id 1 found in manifest"):
        backfiller.execute()


def test_invalid_district_id(test_db_env):
    """Test 4: Rejects manifest with nonexistent district ID."""
    db_path = test_db_env["db_path"]
    temp_dir = test_db_env["temp_dir"]

    manifest_entries = [
        {
            "project_id": 1,
            "approved_district_id": 9999,
            "classification": "INFERRED",
            "evidence_or_justification": "E",
            "reviewer_approval_status": "APPROVED",
            "notes": "N"
        },
        {
            "project_id": 2,
            "approved_district_id": 36,
            "classification": "INFERRED",
            "evidence_or_justification": "E",
            "reviewer_approval_status": "APPROVED",
            "notes": "N"
        }
    ]
    manifest_path = create_manifest_file(temp_dir, manifest_entries)

    backfiller = MasterDataBackfiller(db_path=db_path, manifest_path=manifest_path)
    with pytest.raises(BackfillValidationError, match="specifies nonexistent approved_district_id 9999"):
        backfiller.execute()


def test_null_district_id(test_db_env):
    """Test 5: Rejects manifest with NULL district ID."""
    db_path = test_db_env["db_path"]
    temp_dir = test_db_env["temp_dir"]

    manifest_entries = [
        {
            "project_id": 1,
            "approved_district_id": None,
            "classification": "INFERRED",
            "evidence_or_justification": "E",
            "reviewer_approval_status": "APPROVED",
            "notes": "N"
        },
        {
            "project_id": 2,
            "approved_district_id": 36,
            "classification": "INFERRED",
            "evidence_or_justification": "E",
            "reviewer_approval_status": "APPROVED",
            "notes": "N"
        }
    ]
    manifest_path = create_manifest_file(temp_dir, manifest_entries)

    backfiller = MasterDataBackfiller(db_path=db_path, manifest_path=manifest_path)
    with pytest.raises(BackfillValidationError, match="has NULL approved_district_id"):
        backfiller.execute()


def test_pending_approvals_rejected_by_default(test_db_env):
    """Test 6: Rejects backfill when manifest has PENDING approvals by default."""
    db_path = test_db_env["db_path"]
    temp_dir = test_db_env["temp_dir"]

    manifest_entries = [
        {
            "project_id": 1,
            "approved_district_id": 1,
            "classification": "INFERRED",
            "evidence_or_justification": "E",
            "reviewer_approval_status": "PENDING",
            "notes": "N"
        },
        {
            "project_id": 2,
            "approved_district_id": 36,
            "classification": "INFERRED",
            "evidence_or_justification": "E",
            "reviewer_approval_status": "PENDING",
            "notes": "N"
        }
    ]
    manifest_path = create_manifest_file(temp_dir, manifest_entries)

    backfiller = MasterDataBackfiller(db_path=db_path, manifest_path=manifest_path, allow_pending_approvals=False)
    with pytest.raises(BackfillValidationError, match="has reviewer_approval_status='PENDING'"):
        backfiller.execute()


def test_invalid_and_unresolved_classifications(test_db_env):
    """Test 7: Rejects invalid classification and UNRESOLVED classification."""
    db_path = test_db_env["db_path"]
    temp_dir = test_db_env["temp_dir"]

    # Test unsupported classification
    manifest_invalid = [
        {
            "project_id": 1,
            "approved_district_id": 1,
            "classification": "GUESSWORK",
            "evidence_or_justification": "E",
            "reviewer_approval_status": "APPROVED",
            "notes": "N"
        },
        {
            "project_id": 2,
            "approved_district_id": 36,
            "classification": "INFERRED",
            "evidence_or_justification": "E",
            "reviewer_approval_status": "APPROVED",
            "notes": "N"
        }
    ]
    path_inv = create_manifest_file(temp_dir, manifest_invalid)
    backfiller = MasterDataBackfiller(db_path=db_path, manifest_path=path_inv)
    with pytest.raises(BackfillValidationError, match="unsupported classification 'GUESSWORK'"):
        backfiller.execute()

    # Test UNRESOLVED classification
    manifest_unresolved = [
        {
            "project_id": 1,
            "approved_district_id": 1,
            "classification": "UNRESOLVED",
            "evidence_or_justification": "Contradictory evidence",
            "reviewer_approval_status": "APPROVED",
            "notes": "N"
        },
        {
            "project_id": 2,
            "approved_district_id": 36,
            "classification": "INFERRED",
            "evidence_or_justification": "E",
            "reviewer_approval_status": "APPROVED",
            "notes": "N"
        }
    ]
    path_unres = create_manifest_file(temp_dir, manifest_unresolved)
    backfiller = MasterDataBackfiller(db_path=db_path, manifest_path=path_unres)
    with pytest.raises(BackfillValidationError, match="classified as UNRESOLVED"):
        backfiller.execute()


def test_district_zone_mapping_creation_and_parity(test_db_env):
    """Test 8: Verifies 100% of legacy district-zone relationships are mapped."""
    db_path = test_db_env["db_path"]
    temp_dir = test_db_env["temp_dir"]

    manifest_entries = [
        {"project_id": 1, "approved_district_id": 1, "classification": "INFERRED", "evidence_or_justification": "E", "reviewer_approval_status": "APPROVED", "notes": "N"},
        {"project_id": 2, "approved_district_id": 36, "classification": "INFERRED", "evidence_or_justification": "E", "reviewer_approval_status": "APPROVED", "notes": "N"}
    ]
    manifest_path = create_manifest_file(temp_dir, manifest_entries)

    backfiller = MasterDataBackfiller(db_path=db_path, manifest_path=manifest_path)
    report = backfiller.execute()

    conn = sqlite3.connect(db_path)
    cursor = conn.cursor()
    cursor.execute("SELECT edition_id, district_id, zone_id FROM district_zone_mappings ORDER BY district_id;")
    rows = cursor.fetchall()
    # 4 seeded districts: (1, 1, 1), (1, 2, 1), (1, 17, 2), (2, 36, 11)
    assert len(rows) == 4
    assert (1, 1, 1) in rows
    assert (1, 2, 1) in rows
    assert (1, 17, 2) in rows
    assert (2, 36, 11) in rows
    conn.close()


def test_duplicate_mapping_prevention_and_idempotence(test_db_env):
    """Test 9: Running backfill repeatedly does not create duplicate mappings or errors."""
    db_path = test_db_env["db_path"]
    temp_dir = test_db_env["temp_dir"]

    manifest_entries = [
        {"project_id": 1, "approved_district_id": 1, "classification": "INFERRED", "evidence_or_justification": "E", "reviewer_approval_status": "APPROVED", "notes": "N"},
        {"project_id": 2, "approved_district_id": 36, "classification": "INFERRED", "evidence_or_justification": "E", "reviewer_approval_status": "APPROVED", "notes": "N"}
    ]
    manifest_path = create_manifest_file(temp_dir, manifest_entries)

    backfiller1 = MasterDataBackfiller(db_path=db_path, manifest_path=manifest_path)
    rep1 = backfiller1.execute()
    assert rep1["district_zone_mappings_summary"]["inserted"] == 4

    # Run second time
    backfiller2 = MasterDataBackfiller(db_path=db_path, manifest_path=manifest_path)
    rep2 = backfiller2.execute()
    assert rep2["district_zone_mappings_summary"]["inserted"] == 0
    assert rep2["district_zone_mappings_summary"]["pre_existing"] == 4


def test_invalid_zone_reference_handling(test_db_env):
    """Test 10: Rejects mapping when district references nonexistent zone (orphaned district)."""
    db_path = test_db_env["db_path"]
    temp_dir = test_db_env["temp_dir"]

    conn = sqlite3.connect(db_path)
    cursor = conn.cursor()
    cursor.execute("PRAGMA foreign_keys = OFF;")
    cursor.execute("INSERT INTO districts (id, zone_id, name, state, is_active, created_at) VALUES (99, 9999, 'Ghost District', 'AP', 1, '2026-10-01');")
    conn.commit()
    conn.close()

    manifest_entries = [
        {"project_id": 1, "approved_district_id": 1, "classification": "INFERRED", "evidence_or_justification": "E", "reviewer_approval_status": "APPROVED", "notes": "N"},
        {"project_id": 2, "approved_district_id": 36, "classification": "INFERRED", "evidence_or_justification": "E", "reviewer_approval_status": "APPROVED", "notes": "N"}
    ]
    manifest_path = create_manifest_file(temp_dir, manifest_entries)

    backfiller = MasterDataBackfiller(db_path=db_path, manifest_path=manifest_path)
    with pytest.raises(BackfillValidationError, match="Integrity failure: only 4 district_zone_mappings exist for 5 districts"):
        backfiller.execute()


def test_timestamp_preservation(test_db_env):
    """Test 11: Verified historical timestamps are strictly preserved and not overwritten."""
    db_path = test_db_env["db_path"]
    temp_dir = test_db_env["temp_dir"]

    manifest_entries = [
        {"project_id": 1, "approved_district_id": 1, "classification": "INFERRED", "evidence_or_justification": "E", "reviewer_approval_status": "APPROVED", "notes": "N"},
        {"project_id": 2, "approved_district_id": 36, "classification": "INFERRED", "evidence_or_justification": "E", "reviewer_approval_status": "APPROVED", "notes": "N"}
    ]
    manifest_path = create_manifest_file(temp_dir, manifest_entries)

    backfiller = MasterDataBackfiller(db_path=db_path, manifest_path=manifest_path)
    backfiller.execute()

    conn = sqlite3.connect(db_path)
    cursor = conn.cursor()
    cursor.execute("SELECT created_at, updated_at FROM projects WHERE id = 1;")
    c, u = cursor.fetchone()
    assert c == "2026-10-15 12:00:00", "Native project created_at must remain untouched"
    conn.close()


def test_parent_derived_timestamp_handling(test_db_env):
    """Test 12: Child student_members derive created_at from parent projects."""
    db_path = test_db_env["db_path"]
    temp_dir = test_db_env["temp_dir"]

    manifest_entries = [
        {"project_id": 1, "approved_district_id": 1, "classification": "INFERRED", "evidence_or_justification": "E", "reviewer_approval_status": "APPROVED", "notes": "N"},
        {"project_id": 2, "approved_district_id": 36, "classification": "INFERRED", "evidence_or_justification": "E", "reviewer_approval_status": "APPROVED", "notes": "N"}
    ]
    manifest_path = create_manifest_file(temp_dir, manifest_entries)

    backfiller = MasterDataBackfiller(db_path=db_path, manifest_path=manifest_path)
    backfiller.execute()

    conn = sqlite3.connect(db_path)
    cursor = conn.cursor()
    cursor.execute("SELECT created_at FROM student_members WHERE id = 1;")
    sm_created = cursor.fetchone()[0]
    # Should equal Project 1's created_at '2026-10-15 12:00:00'
    assert sm_created == "2026-10-15 12:00:00"
    conn.close()


def test_tier4_fallback_handling(test_db_env):
    """Test 13: Tier 4 updated_at conforms to created_at and is noted in report."""
    db_path = test_db_env["db_path"]
    temp_dir = test_db_env["temp_dir"]

    manifest_entries = [
        {"project_id": 1, "approved_district_id": 1, "classification": "INFERRED", "evidence_or_justification": "E", "reviewer_approval_status": "APPROVED", "notes": "N"},
        {"project_id": 2, "approved_district_id": 36, "classification": "INFERRED", "evidence_or_justification": "E", "reviewer_approval_status": "APPROVED", "notes": "N"}
    ]
    manifest_path = create_manifest_file(temp_dir, manifest_entries)

    backfiller = MasterDataBackfiller(db_path=db_path, manifest_path=manifest_path)
    report = backfiller.execute()

    assert report["timestamp_provenance_summary"]["tier_4_unrecorded_fallback"] > 0
    assert "schema conformity fallbacks" in report["timestamp_provenance_summary"]["notes"]


def test_dry_run_does_not_modify_data(test_db_env):
    """Test 14: Dry run executes validation and planning without altering database records."""
    db_path = test_db_env["db_path"]
    temp_dir = test_db_env["temp_dir"]

    manifest_entries = [
        {"project_id": 1, "approved_district_id": 1, "classification": "INFERRED", "evidence_or_justification": "E", "reviewer_approval_status": "APPROVED", "notes": "N"},
        {"project_id": 2, "approved_district_id": 36, "classification": "INFERRED", "evidence_or_justification": "E", "reviewer_approval_status": "APPROVED", "notes": "N"}
    ]
    manifest_path = create_manifest_file(temp_dir, manifest_entries)

    backfiller = MasterDataBackfiller(db_path=db_path, manifest_path=manifest_path, dry_run=True)
    report = backfiller.execute()

    assert report["status"] == "DRY_RUN_COMPLETED"

    conn = sqlite3.connect(db_path)
    cursor = conn.cursor()
    cursor.execute("SELECT COUNT(*) FROM district_zone_mappings;")
    assert cursor.fetchone()[0] == 0, "Dry run must not insert district_zone_mappings"

    cursor.execute("SELECT COUNT(*) FROM projects WHERE district_id IS NOT NULL;")
    assert cursor.fetchone()[0] == 0, "Dry run must not update project district_ids"
    conn.close()


def test_transaction_rollback_on_failure(test_db_env):
    """Test 15: If any step fails during execution, all changes roll back atomically."""
    db_path = test_db_env["db_path"]
    temp_dir = test_db_env["temp_dir"]

    # Manifest contains an invalid district for project 2
    manifest_entries = [
        {"project_id": 1, "approved_district_id": 1, "classification": "INFERRED", "evidence_or_justification": "E", "reviewer_approval_status": "APPROVED", "notes": "N"},
        {"project_id": 2, "approved_district_id": 9999, "classification": "INFERRED", "evidence_or_justification": "E", "reviewer_approval_status": "APPROVED", "notes": "N"}
    ]
    manifest_path = create_manifest_file(temp_dir, manifest_entries)

    backfiller = MasterDataBackfiller(db_path=db_path, manifest_path=manifest_path, dry_run=False)
    with pytest.raises(BackfillValidationError):
        backfiller.execute()

    conn = sqlite3.connect(db_path)
    cursor = conn.cursor()
    cursor.execute("SELECT district_id FROM projects WHERE id = 1;")
    assert cursor.fetchone()[0] is None, "Project 1 must remain NULL after rollback"
    cursor.execute("SELECT COUNT(*) FROM district_zone_mappings;")
    assert cursor.fetchone()[0] == 0, "district_zone_mappings must remain empty after rollback"
    conn.close()


def test_idempotent_repeated_execution(test_db_env):
    """Test 16: Two consecutive backfill runs produce identical stable state."""
    db_path = test_db_env["db_path"]
    temp_dir = test_db_env["temp_dir"]

    manifest_entries = [
        {"project_id": 1, "approved_district_id": 1, "classification": "INFERRED", "evidence_or_justification": "E", "reviewer_approval_status": "APPROVED", "notes": "N"},
        {"project_id": 2, "approved_district_id": 36, "classification": "INFERRED", "evidence_or_justification": "E", "reviewer_approval_status": "APPROVED", "notes": "N"}
    ]
    manifest_path = create_manifest_file(temp_dir, manifest_entries)

    b1 = MasterDataBackfiller(db_path=db_path, manifest_path=manifest_path)
    r1 = b1.execute()
    assert r1["status"] == "SUCCESS"
    assert r1["project_districts_summary"]["updated"] == 2

    b2 = MasterDataBackfiller(db_path=db_path, manifest_path=manifest_path)
    r2 = b2.execute()
    assert r2["status"] == "SUCCESS"
    assert r2["project_districts_summary"]["already_matched"] == 2
    assert r2["project_districts_summary"]["updated"] == 0


def test_execution_report_generation(test_db_env):
    """Test 17: Validates report JSON generation, checksums, and execution duration."""
    db_path = test_db_env["db_path"]
    temp_dir = test_db_env["temp_dir"]

    manifest_entries = [
        {"project_id": 1, "approved_district_id": 1, "classification": "INFERRED", "evidence_or_justification": "E", "reviewer_approval_status": "APPROVED", "notes": "N"},
        {"project_id": 2, "approved_district_id": 36, "classification": "INFERRED", "evidence_or_justification": "E", "reviewer_approval_status": "APPROVED", "notes": "N"}
    ]
    manifest_path = create_manifest_file(temp_dir, manifest_entries)
    report_path = os.path.join(temp_dir, "custom_report.json")

    backfiller = MasterDataBackfiller(
        db_path=db_path, manifest_path=manifest_path, report_path=report_path
    )
    backfiller.execute()

    assert os.path.isfile(report_path)
    with open(report_path, "r", encoding="utf-8") as f:
        rep_data = json.load(f)

    assert rep_data["status"] == "SUCCESS"
    assert rep_data["duration_seconds"] >= 0.0
    assert len(rep_data["manifest_sha256"]) == 64
    assert len(rep_data["backup_sha256"]) == 64
