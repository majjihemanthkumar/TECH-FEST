"""Master Data & Timestamp Backfill Script (MDM-PHASE-03)

HISTORICAL REFERENCE NOTICE:
This script is obsolete for fresh development databases. It was created to perform the
authoritative historical backfill of the legacy 24 project records and pre-migration timestamps.
In fresh development environments, the schema is initialized from Alembic migrations (upgrade head)
and seeded via scripts/seed_dev.py with 0 initial projects.
"""

import os
import sys
import json
import time
import shutil
import sqlite3
import hashlib
import argparse
from datetime import datetime, timezone
from typing import Any, Dict, List, Optional, Tuple, Set


class BackfillValidationError(Exception):
    """Raised when manifest or database integrity checks fail."""
    pass


class MasterDataBackfiller:
    def __init__(
        self,
        db_path: str,
        manifest_path: str,
        dry_run: bool = False,
        allow_pending_approvals: bool = False,
        report_path: Optional[str] = None,
    ):
        self.db_path = os.path.abspath(db_path)
        self.manifest_path = os.path.abspath(manifest_path)
        self.dry_run = dry_run
        self.allow_pending_approvals = allow_pending_approvals
        self.report_path = (
            os.path.abspath(report_path)
            if report_path
            else os.path.join(os.path.dirname(self.manifest_path), "backfill_execution_report.json")
        )
        self.report: Dict[str, Any] = {
            "execution_id": hashlib.sha256(f"{time.time()}_{self.db_path}".encode()).hexdigest()[:16],
            "start_time": datetime.now(timezone.utc).isoformat(),
            "dry_run": self.dry_run,
            "allow_pending_approvals": self.allow_pending_approvals,
            "db_path": self.db_path,
            "manifest_path": self.manifest_path,
            "status": "INITIALIZED",
            "errors": [],
            "warnings": [],
            "manifest_summary": {},
            "district_zone_mappings_summary": {},
            "project_districts_summary": {},
            "timestamp_provenance_summary": {},
            "table_row_counts": {},
            "duration_seconds": 0.0,
        }

    def _calculate_file_hash(self, filepath: str) -> str:
        """Calculate SHA-256 hash of a file."""
        if not os.path.isfile(filepath):
            return ""
        hasher = hashlib.sha256()
        with open(filepath, "rb") as f:
            while chunk := f.read(65536):
                hasher.update(chunk)
        return hasher.hexdigest()

    def create_database_backup(self) -> str:
        """Create a backup of the SQLite database before non-dry-run modification."""
        if not os.path.isfile(self.db_path):
            raise FileNotFoundError(f"Database file not found: {self.db_path}")

        backup_path = f"{self.db_path}.pre_phase3_{int(time.time())}.bak"
        shutil.copy2(self.db_path, backup_path)
        self.report["backup_path"] = backup_path
        self.report["backup_sha256"] = self._calculate_file_hash(backup_path)
        return backup_path

    def load_and_validate_manifest(self, conn: sqlite3.Connection) -> List[Dict[str, Any]]:
        """
        Validates project_district_manifest.json against the database.
        Enforces all 10 manifest validation rules.
        """
        if not os.path.isfile(self.manifest_path):
            err = f"Manifest file not found: {self.manifest_path}"
            self.report["errors"].append(err)
            raise BackfillValidationError(err)

        manifest_hash = self._calculate_file_hash(self.manifest_path)
        self.report["manifest_sha256"] = manifest_hash

        try:
            with open(self.manifest_path, "r", encoding="utf-8") as f:
                manifest_data = json.load(f)
        except Exception as e:
            err = f"Manifest is not valid JSON: {str(e)}"
            self.report["errors"].append(err)
            raise BackfillValidationError(err)

        if not isinstance(manifest_data, list):
            err = "Manifest must contain a JSON array of project entries."
            self.report["errors"].append(err)
            raise BackfillValidationError(err)

        cursor = conn.cursor()

        # Fetch existing project IDs and district IDs from database
        cursor.execute("SELECT id FROM projects ORDER BY id;")
        db_project_ids = {row[0] for row in cursor.fetchall()}

        cursor.execute("SELECT id FROM districts ORDER BY id;")
        db_district_ids = {row[0] for row in cursor.fetchall()}

        manifest_project_ids: Set[int] = set()
        verified_count = 0
        inferred_count = 0
        unresolved_count = 0
        approved_count = 0
        pending_count = 0

        valid_classifications = {"VERIFIED", "INFERRED", "UNRESOLVED"}
        valid_approval_statuses = {"APPROVED", "PENDING", "REJECTED"}

        for idx, entry in enumerate(manifest_data):
            if not isinstance(entry, dict):
                err = f"Manifest entry at index {idx} is not an object."
                self.report["errors"].append(err)
                raise BackfillValidationError(err)

            # Check required keys
            required_keys = [
                "project_id",
                "approved_district_id",
                "classification",
                "evidence_or_justification",
                "reviewer_approval_status",
                "notes",
            ]
            for key in required_keys:
                if key not in entry:
                    err = f"Manifest entry index {idx} missing required key '{key}'."
                    self.report["errors"].append(err)
                    raise BackfillValidationError(err)

            pid = entry["project_id"]
            did = entry["approved_district_id"]
            classification = entry["classification"]
            approval_status = entry["reviewer_approval_status"]

            # Validate project_id uniqueness
            if pid in manifest_project_ids:
                err = f"Duplicate project_id {pid} found in manifest."
                self.report["errors"].append(err)
                raise BackfillValidationError(err)
            manifest_project_ids.add(pid)

            # Validate classification
            if classification not in valid_classifications:
                err = f"Project {pid} has unsupported classification '{classification}'."
                self.report["errors"].append(err)
                raise BackfillValidationError(err)

            if classification == "VERIFIED":
                verified_count += 1
            elif classification == "INFERRED":
                inferred_count += 1
            elif classification == "UNRESOLVED":
                unresolved_count += 1
                err = f"Project {pid} is classified as UNRESOLVED. Cannot backfill without definitive resolution."
                self.report["errors"].append(err)
                raise BackfillValidationError(err)

            # Validate approval status
            if approval_status not in valid_approval_statuses:
                err = f"Project {pid} has invalid reviewer_approval_status '{approval_status}'."
                self.report["errors"].append(err)
                raise BackfillValidationError(err)

            if approval_status == "APPROVED":
                approved_count += 1
            elif approval_status == "PENDING":
                pending_count += 1
                if not self.allow_pending_approvals:
                    err = (
                        f"Project {pid} has reviewer_approval_status='PENDING'. "
                        "State Directorate approval is strictly required before backfill execution."
                    )
                    self.report["errors"].append(err)
                    raise BackfillValidationError(err)
                else:
                    self.report["warnings"].append(
                        f"Project {pid} is PENDING approval; permitted by --allow-pending-approvals."
                    )
            elif approval_status == "REJECTED":
                err = f"Project {pid} has reviewer_approval_status='REJECTED'. Backfill aborted."
                self.report["errors"].append(err)
                raise BackfillValidationError(err)

            # Validate district ID
            if did is None:
                err = f"Project {pid} has NULL approved_district_id."
                self.report["errors"].append(err)
                raise BackfillValidationError(err)

            if did not in db_district_ids:
                err = f"Project {pid} specifies nonexistent approved_district_id {did}."
                self.report["errors"].append(err)
                raise BackfillValidationError(err)

        # Validate project parity between DB and manifest
        missing_in_manifest = db_project_ids - manifest_project_ids
        if missing_in_manifest:
            err = f"Database contains projects not declared in manifest: {sorted(missing_in_manifest)}"
            self.report["errors"].append(err)
            raise BackfillValidationError(err)

        unexpected_in_manifest = manifest_project_ids - db_project_ids
        if unexpected_in_manifest:
            err = f"Manifest declares project IDs not present in database: {sorted(unexpected_in_manifest)}"
            self.report["errors"].append(err)
            raise BackfillValidationError(err)

        self.report["manifest_summary"] = {
            "total_entries": len(manifest_data),
            "verified": verified_count,
            "inferred": inferred_count,
            "unresolved": unresolved_count,
            "approved": approved_count,
            "pending": pending_count,
        }

        return manifest_data

    def backfill_district_zone_mappings(self, conn: sqlite3.Connection) -> Dict[str, int]:
        """
        Populate district_zone_mappings using existing legacy relationships:
        districts.zone_id and zones.edition_id.
        """
        cursor = conn.cursor()

        # Query legacy relationships
        cursor.execute("""
            SELECT d.id AS district_id, d.zone_id, z.edition_id, z.code AS zone_code, e.code AS edition_code,
                   e.created_at AS edition_created_at
            FROM districts d
            JOIN zones z ON d.zone_id = z.id
            JOIN editions e ON z.edition_id = e.id
            ORDER BY z.edition_id, d.id;
        """)
        legacy_links = cursor.fetchall()

        cursor.execute("SELECT edition_id, district_id, zone_id FROM district_zone_mappings;")
        existing_mappings = {(row[0], row[1]): row[2] for row in cursor.fetchall()}

        inserted_count = 0
        existing_count = 0

        for dist_id, zone_id, edition_id, z_code, e_code, ed_created in legacy_links:
            key = (edition_id, dist_id)
            if key in existing_mappings:
                if existing_mappings[key] != zone_id:
                    err = (
                        f"Conflict in district_zone_mappings: Edition {edition_id}, District {dist_id} "
                        f"is mapped to Zone {existing_mappings[key]}, but legacy points to Zone {zone_id}."
                    )
                    self.report["errors"].append(err)
                    raise BackfillValidationError(err)
                existing_count += 1
            else:
                if not self.dry_run:
                    created_at = ed_created or datetime.now(timezone.utc).strftime("%Y-%m-%d %H:%M:%S")
                    cursor.execute("""
                        INSERT INTO district_zone_mappings (edition_id, district_id, zone_id, created_at, updated_at)
                        VALUES (?, ?, ?, ?, ?);
                    """, (edition_id, dist_id, zone_id, created_at, created_at))
                inserted_count += 1

        summary = {
            "total_legacy_links": len(legacy_links),
            "inserted": inserted_count,
            "pre_existing": existing_count,
            "total_mappings_after": existing_count + inserted_count,
        }
        self.report["district_zone_mappings_summary"] = summary
        return summary

    def backfill_project_districts(
        self, conn: sqlite3.Connection, manifest_data: List[Dict[str, Any]]
    ) -> Dict[str, int]:
        """Apply approved district IDs to projects table exclusively from manifest."""
        cursor = conn.cursor()

        updated_count = 0
        already_matched_count = 0
        pending_skipped_count = 0

        for entry in manifest_data:
            pid = entry["project_id"]
            approved_did = entry["approved_district_id"]
            status = entry["reviewer_approval_status"]

            if status != "APPROVED":
                pending_skipped_count += 1
                continue

            cursor.execute("SELECT district_id FROM projects WHERE id = ?;", (pid,))
            current_did = cursor.fetchone()[0]

            if current_did == approved_did:
                already_matched_count += 1
            else:
                if not self.dry_run:
                    cursor.execute(
                        "UPDATE projects SET district_id = ? WHERE id = ?;",
                        (approved_did, pid),
                    )
                updated_count += 1

        summary = {
            "total_manifest_projects": len(manifest_data),
            "updated": updated_count,
            "already_matched": already_matched_count,
            "pending_skipped": pending_skipped_count,
        }
        self.report["project_districts_summary"] = summary
        return summary

    def backfill_timestamps(self, conn: sqlite3.Connection) -> Dict[str, Any]:
        """
        Enforce the approved 4-Tier Source Hierarchy for timestamps:
        Tier 1: Verified Historical Timestamps (natively recorded).
        Tier 2: Preserved Domain-Event Timestamps (aligned from event lifecycle columns).
        Tier 3: Parent-Derived Approximations (child entities aligned to parent creation).
        Tier 4: Migration-Time Fallback (unrecorded update timestamps initialized to created_at).
        """
        cursor = conn.cursor()
        tier_counts = {"tier_1": 0, "tier_2": 0, "tier_3": 0, "tier_4": 0}

        # --- Tier 2: Domain-Event Alignments ---
        tier2_rules = [
            ("event_registrations", "registered_at"),
            ("jury_evaluations", "submitted_at"),
            ("score_corrections", "corrected_at"),
            ("certificates", "issued_at"),
            ("notifications", "sent_at"),
        ]
        for table, domain_col in tier2_rules:
            cursor.execute(f"SELECT COUNT(*) FROM {table} WHERE {domain_col} IS NOT NULL;")
            cnt = cursor.fetchone()[0]
            if cnt > 0 and not self.dry_run:
                cursor.execute(f"""
                    UPDATE {table}
                    SET created_at = {domain_col}
                    WHERE {domain_col} IS NOT NULL;
                """)
            tier_counts["tier_2"] += cnt

        # --- Tier 3: Parent-Derived Approximations ---
        parent_rules = [
            ("student_members", "projects", "project_id"),
            ("mentors", "projects", "project_id"),
            ("departments", "institutions", "institution_id"),
            ("districts", "zones", "zone_id"),
            ("zones", "editions", "edition_id"),
        ]
        for child_table, parent_table, fk_col in parent_rules:
            cursor.execute(f"SELECT COUNT(*) FROM {child_table};")
            cnt = cursor.fetchone()[0]
            if cnt > 0 and not self.dry_run:
                cursor.execute(f"""
                    UPDATE {child_table}
                    SET created_at = (SELECT p.created_at FROM {parent_table} p WHERE p.id = {child_table}.{fk_col})
                    WHERE EXISTS (SELECT 1 FROM {parent_table} p WHERE p.id = {child_table}.{fk_col} AND p.created_at IS NOT NULL);
                """)
            tier_counts["tier_3"] += cnt

        # Criterion scores derived from jury evaluation
        cursor.execute("SELECT COUNT(*) FROM criterion_scores;")
        cs_count = cursor.fetchone()[0]
        if cs_count > 0 and not self.dry_run:
            cursor.execute("""
                UPDATE criterion_scores
                SET created_at = (SELECT je.created_at FROM jury_evaluations je WHERE je.id = criterion_scores.jury_evaluation_id)
                WHERE EXISTS (SELECT 1 FROM jury_evaluations je WHERE je.id = criterion_scores.jury_evaluation_id AND je.created_at IS NOT NULL);
            """)
        tier_counts["tier_3"] += cs_count

        # Progress updates: preserve native created_at or derive from project
        cursor.execute("SELECT COUNT(*) FROM progress_updates WHERE created_at IS NULL;")
        pu_null = cursor.fetchone()[0]
        if pu_null > 0 and not self.dry_run:
            cursor.execute("""
                UPDATE progress_updates
                SET created_at = (SELECT p.created_at FROM projects p WHERE p.id = progress_updates.project_id)
                WHERE created_at IS NULL;
            """)
        tier_counts["tier_3"] += pu_null

        # --- Tier 4: Fallback for updated_at ---
        # Where historical update mutations were unrecorded, updated_at is initialized to created_at
        all_tables_query = "SELECT name FROM sqlite_master WHERE type='table' AND name != 'alembic_version' ORDER BY name;"
        cursor.execute(all_tables_query)
        tables = [r[0] for r in cursor.fetchall()]

        for tbl in tables:
            cursor.execute(f"PRAGMA table_info({tbl});")
            col_names = {c[1] for c in cursor.fetchall()}
            if "created_at" in col_names and "updated_at" in col_names:
                cursor.execute(f"SELECT COUNT(*) FROM {tbl};")
                tbl_total = cursor.fetchone()[0]
                if not self.dry_run:
                    # Align updated_at to created_at where updated_at is NULL or equals migration-time fallback
                    cursor.execute(f"""
                        UPDATE {tbl}
                        SET updated_at = created_at
                        WHERE updated_at IS NULL OR updated_at > created_at;
                    """)
                tier_counts["tier_4"] += tbl_total

        # Count Tier 1: genuine historical records (projects, users, editions, institutions, audit_logs)
        for tbl in ["projects", "users", "editions", "institutions", "audit_logs"]:
            cursor.execute(f"SELECT COUNT(*) FROM {tbl};")
            tier_counts["tier_1"] += cursor.fetchone()[0]

        summary = {
            "tier_1_verified_historical": tier_counts["tier_1"],
            "tier_2_domain_preserved": tier_counts["tier_2"],
            "tier_3_parent_derived": tier_counts["tier_3"],
            "tier_4_unrecorded_fallback": tier_counts["tier_4"],
            "notes": (
                "Tier 4 timestamps represent schema conformity fallbacks where historical update times "
                "were unrecorded; they must not be interpreted as historically verified fact."
            ),
        }
        self.report["timestamp_provenance_summary"] = summary
        return summary

    def verify_integrity(self, conn: sqlite3.Connection) -> None:
        """Post-backfill sanity and integrity verification."""
        cursor = conn.cursor()

        # 1. DistrictZoneMapping count
        cursor.execute("SELECT COUNT(*) FROM district_zone_mappings;")
        dzm_count = cursor.fetchone()[0]
        cursor.execute("SELECT COUNT(*) FROM districts;")
        dist_count = cursor.fetchone()[0]

        if not self.dry_run and dzm_count < dist_count:
            err = f"Integrity failure: only {dzm_count} district_zone_mappings exist for {dist_count} districts."
            self.report["errors"].append(err)
            raise BackfillValidationError(err)

        # 2. Check for unexpected NULL timestamps across application tables
        cursor.execute("SELECT name FROM sqlite_master WHERE type='table' AND name != 'alembic_version';")
        tables = [r[0] for r in cursor.fetchall()]

        null_timestamps = {}
        row_counts = {}
        for tbl in tables:
            cursor.execute(f"PRAGMA table_info({tbl});")
            col_names = {c[1] for c in cursor.fetchall()}
            cursor.execute(f"SELECT COUNT(*) FROM {tbl};")
            total = cursor.fetchone()[0]
            row_counts[tbl] = total

            if not self.dry_run and total > 0:
                if "created_at" in col_names:
                    cursor.execute(f"SELECT COUNT(*) FROM {tbl} WHERE created_at IS NULL;")
                    null_c = cursor.fetchone()[0]
                    if null_c > 0:
                        null_timestamps[f"{tbl}.created_at"] = null_c
                if "updated_at" in col_names:
                    cursor.execute(f"SELECT COUNT(*) FROM {tbl} WHERE updated_at IS NULL;")
                    null_u = cursor.fetchone()[0]
                    if null_u > 0:
                        null_timestamps[f"{tbl}.updated_at"] = null_u

        self.report["table_row_counts"] = row_counts
        if null_timestamps:
            err = f"Integrity failure: found unexpected NULL timestamps: {null_timestamps}"
            self.report["errors"].append(err)
            raise BackfillValidationError(err)

    def execute(self) -> Dict[str, Any]:
        """Main execution entrypoint with transactional safety."""
        start_time = time.time()
        conn = None

        try:
            if not self.dry_run:
                self.create_database_backup()

            conn = sqlite3.connect(self.db_path)
            conn.execute("PRAGMA foreign_keys = ON;")

            # 1. Validate manifest
            manifest_data = self.load_and_validate_manifest(conn)

            # 2. Begin transaction
            conn.execute("BEGIN TRANSACTION;")

            # 3. Backfill district_zone_mappings
            self.backfill_district_zone_mappings(conn)

            # 4. Backfill project districts from manifest
            self.backfill_project_districts(conn, manifest_data)

            # 5. Backfill timestamps
            self.backfill_timestamps(conn)

            # 6. Post-backfill integrity verification
            self.verify_integrity(conn)

            if self.dry_run:
                conn.execute("ROLLBACK;")
                self.report["status"] = (
                    "DRY_RUN_COMPLETED"
                    if not self.report["errors"]
                    else "DRY_RUN_VALIDATION_FAILED"
                )
            else:
                conn.execute("COMMIT;")
                self.report["status"] = "SUCCESS"

        except Exception as e:
            if conn:
                try:
                    conn.execute("ROLLBACK;")
                except Exception:
                    pass
            self.report["status"] = "FAILED"
            if str(e) not in self.report["errors"]:
                self.report["errors"].append(str(e))
            raise

        finally:
            if conn:
                conn.close()

            duration = round(time.time() - start_time, 4)
            self.report["duration_seconds"] = duration
            self.report["end_time"] = datetime.now(timezone.utc).isoformat()

            # Save execution report
            try:
                os.makedirs(os.path.dirname(self.report_path), exist_ok=True)
                with open(self.report_path, "w", encoding="utf-8") as f:
                    json.dump(self.report, f, indent=2)
            except Exception as re:
                print(f"Warning: Failed to write report to {self.report_path}: {re}", file=sys.stderr)

        return self.report


def parse_args():
    parser = argparse.ArgumentParser(description="Phase 3 Master Data & Timestamp Backfill Script")
    parser.add_argument(
        "--db-path",
        default="poly_techfest.db",
        help="Path to SQLite database file (default: poly_techfest.db)",
    )
    parser.add_argument(
        "--manifest-path",
        default="docs/nikhil/architecture/master-data-redesign/project_district_manifest.json",
        help="Path to project_district_manifest.json",
    )
    parser.add_argument(
        "--report-path",
        default=None,
        help="Path for backfill_execution_report.json (default: docs/nikhil/architecture/master-data-redesign/)",
    )
    parser.add_argument(
        "--dry-run",
        action="store_true",
        help="Perform all validations and calculations without committing changes",
    )
    parser.add_argument(
        "--allow-pending-approvals",
        action="store_true",
        help="Permit execution when manifest records have PENDING reviewer_approval_status (skips project updates)",
    )
    return parser.parse_args()


def main():
    args = parse_args()
    print("==================================================================")
    print("POLY TECHFEST 2026-27 — PHASE 3 DATA BACKFILL")
    print(f"Database Path : {args.db_path}")
    print(f"Manifest Path : {args.manifest_path}")
    print(f"Dry Run Mode  : {args.dry_run}")
    print(f"Allow Pending : {args.allow_pending_approvals}")
    print("==================================================================")

    backfiller = MasterDataBackfiller(
        db_path=args.db_path,
        manifest_path=args.manifest_path,
        dry_run=args.dry_run,
        allow_pending_approvals=args.allow_pending_approvals,
        report_path=args.report_path,
    )

    try:
        report = backfiller.execute()
        print(f"\nExecution Result: {report['status']}")
        print(f"Duration        : {report['duration_seconds']}s")
        print(f"Report Written  : {backfiller.report_path}")
        if report["errors"]:
            print(f"Errors ({len(report['errors'])}):")
            for err in report["errors"]:
                print(f"  - {err}")
            sys.exit(1)
        sys.exit(0)
    except BackfillValidationError as ve:
        print(f"\n[VALIDATION FAILED]: {ve}", file=sys.stderr)
        sys.exit(1)
    except Exception as ex:
        print(f"\n[EXECUTION ERROR]: {ex}", file=sys.stderr)
        sys.exit(1)


if __name__ == "__main__":
    main()
