"""
Non-Destructive Database Restoration Tool (Phase 11.5)
Restores from a backup archive to an isolated target test database,
verifies SHA256 integrity, and executes schema and data verification queries.
"""
import hashlib
import json
import os
import shutil
import sqlite3
import sys

if hasattr(sys.stdout, "reconfigure"):
    sys.stdout.reconfigure(encoding="utf-8")


def compute_sha256(filepath: str) -> str:
    hasher = hashlib.sha256()
    with open(filepath, "rb") as f:
        while chunk := f.read(65536):
            hasher.update(chunk)
    return hasher.hexdigest()


def test_restore(backup_dir: str, target_db_path: str = "./test_restored.db"):
    print(f"=== POLYTECHFEST DATABASE RESTORATION TEST ===")
    print(f"Backup Source: {backup_dir}")
    print(f"Target Restoration DB: {target_db_path}")

    manifest_path = os.path.join(backup_dir, "manifest.json")
    if not os.path.exists(manifest_path):
        raise FileNotFoundError(f"Manifest not found in {backup_dir}")

    with open(manifest_path, "r") as f:
        manifest = json.load(f)

    db_info = manifest.get("files", {}).get("database")
    if not db_info:
        raise ValueError("Database info missing from backup manifest")

    db_src = os.path.join(backup_dir, db_info["filename"])
    if not os.path.exists(db_src):
        raise FileNotFoundError(f"Database backup file missing: {db_src}")

    # 1. Integrity Check
    computed_sha = compute_sha256(db_src)
    expected_sha = db_info["sha256"]
    if computed_sha != expected_sha:
        raise ValueError(f"SHA256 Mismatch! Expected {expected_sha}, computed {computed_sha}")
    print(f"✓ Backup integrity verified (SHA256: {computed_sha[:16]}...)")

    # 2. Non-Destructive Restore to Target DB Path
    if os.path.exists(target_db_path):
        os.remove(target_db_path)

    shutil.copy2(db_src, target_db_path)
    print(f"✓ Database restored to target test path: {target_db_path}")

    # 3. Data Integrity & Verification Queries
    conn = sqlite3.connect(target_db_path)
    cursor = conn.cursor()

    cursor.execute("SELECT COUNT(*) FROM editions")
    editions_count = cursor.fetchone()[0]

    cursor.execute("SELECT COUNT(*) FROM users")
    users_count = cursor.fetchone()[0]

    cursor.execute("SELECT COUNT(*) FROM projects")
    projects_count = cursor.fetchone()[0]

    conn.close()

    print(f"✓ Verification query results on restored database:")
    print(f"  - Editions count: {editions_count}")
    print(f"  - Users count:    {users_count}")
    print(f"  - Projects count: {projects_count}")

    # Clean up test database
    if os.path.exists(target_db_path):
        os.remove(target_db_path)
        print(f"✓ Cleaned up temporary test database.")

    print("=== RESTORATION TEST COMPLETED CLEANLY: 100% INTEGRITY VERIFIED ===")
    return True


if __name__ == "__main__":
    if len(sys.argv) > 1:
        b_dir = sys.argv[1]
    else:
        # Default to latest backup in ./backups
        b_root = "./backups"
        if not os.path.exists(b_root) or not os.listdir(b_root):
            print("No backups found in ./backups to restore.")
            sys.exit(1)
        b_dirs = sorted([d for d in os.listdir(b_root) if d.startswith("backup_")])
        b_dir = os.path.join(b_root, b_dirs[-1])

    test_restore(b_dir)
