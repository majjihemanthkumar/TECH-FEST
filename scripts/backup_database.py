"""
Automated Database & Uploads Backup Tool (Phase 11.5)
Performs consistent database backups, upload archive backups, SHA256 integrity verification,
retention pruning, and manifest generation.
"""
import hashlib
import json
import os
import shutil
import sqlite3
import subprocess
import sys
import tarfile
from datetime import datetime, timezone
from urllib.parse import urlparse

if hasattr(sys.stdout, "reconfigure"):
    sys.stdout.reconfigure(encoding="utf-8")

# Ensure app path is available
sys.path.insert(0, os.path.dirname(os.path.dirname(__file__)))

from app.core.config import settings


def compute_sha256(filepath: str) -> str:
    hasher = hashlib.sha256()
    with open(filepath, "rb") as f:
        while chunk := f.read(65536):
            hasher.update(chunk)
    return hasher.hexdigest()


def perform_backup(backup_root: str = "./backups", retention_count: int = 7) -> dict:
    os.makedirs(backup_root, exist_ok=True)
    timestamp = datetime.now(timezone.utc).strftime("%Y%m%d_%H%M%S")
    backup_dir = os.path.join(backup_root, f"backup_{timestamp}")
    os.makedirs(backup_dir, exist_ok=True)

    print(f"=== POLYTECHFEST BACKUP INITIATED [{timestamp}] ===")
    manifest = {
        "timestamp": timestamp,
        "database_type": "sqlite" if settings.is_sqlite else "postgresql",
        "files": {},
    }

    # 1. Database Backup
    if settings.is_sqlite:
        db_file = settings.DATABASE_URL.replace("sqlite:///", "").replace("sqlite://", "")
        if not os.path.isabs(db_file):
            db_file = os.path.abspath(db_file)

        db_backup_filename = f"database_{timestamp}.db"
        dest_db_path = os.path.join(backup_dir, db_backup_filename)

        if os.path.exists(db_file):
            # Use SQLite Online Backup API to ensure transactional consistency
            src_conn = sqlite3.connect(db_file)
            dest_conn = sqlite3.connect(dest_db_path)
            with dest_conn:
                src_conn.backup(dest_conn)
            dest_conn.close()
            src_conn.close()

            sha256 = compute_sha256(dest_db_path)
            manifest["files"]["database"] = {
                "filename": db_backup_filename,
                "size_bytes": os.path.getsize(dest_db_path),
                "sha256": sha256,
            }
            print(f"✓ SQLite database backed up: {db_backup_filename} (SHA256: {sha256[:16]}...)")
        else:
            print(f"Warning: Database file not found at {db_file}")

    else:
        # PostgreSQL Backup execution via pg_dump
        dest_dump_path = os.path.join(backup_dir, f"database_{timestamp}.sql")
        parsed = urlparse(settings.normalized_database_url)
        db_name = parsed.path.lstrip("/")
        db_user = parsed.username or "postgres"
        db_host = parsed.hostname or "localhost"
        db_port = str(parsed.port or 5432)
        db_pass = parsed.password

        # Securely pass password via environment variable, NEVER in CLI arguments
        env = os.environ.copy()
        if db_pass:
            env["PGPASSWORD"] = db_pass

        cmd = [
            "pg_dump",
            "--host", db_host,
            "--port", db_port,
            "--username", db_user,
            "--no-password",
            "--clean",
            "--if-exists",
            "--file", dest_dump_path,
            db_name,
        ]

        try:
            result = subprocess.run(cmd, env=env, capture_output=True, text=True, timeout=120)
            if result.returncode != 0:
                sanitized_err = result.stderr.replace(db_pass, "******") if db_pass else result.stderr
                raise RuntimeError(f"pg_dump failed with exit code {result.returncode}: {sanitized_err.strip()}")
            sha256 = compute_sha256(dest_dump_path)
            manifest["files"]["database"] = {
                "filename": os.path.basename(dest_dump_path),
                "size_bytes": os.path.getsize(dest_dump_path),
                "sha256": sha256,
            }
            print(f"✓ PostgreSQL database backed up: {os.path.basename(dest_dump_path)} (SHA256: {sha256[:16]}...)")
        except FileNotFoundError:
            error_msg = "pg_dump command not found on host system PATH. Ensure postgresql-client is installed."
            print(f"Error: {error_msg}")
            raise RuntimeError(error_msg)
        except subprocess.TimeoutExpired:
            error_msg = "pg_dump command timed out after 120 seconds."
            print(f"Error: {error_msg}")
            raise TimeoutError(error_msg)


    # 2. Uploads Directory Backup
    uploads_dir = os.path.abspath(settings.UPLOAD_DIR)
    if os.path.exists(uploads_dir):
        tar_filename = f"uploads_{timestamp}.tar.gz"
        tar_path = os.path.join(backup_dir, tar_filename)
        with tarfile.open(tar_path, "w:gz") as tar:
            tar.add(uploads_dir, arcname="uploads")

        sha256_tar = compute_sha256(tar_path)
        manifest["files"]["uploads"] = {
            "filename": tar_filename,
            "size_bytes": os.path.getsize(tar_path),
            "sha256": sha256_tar,
        }
        print(f"✓ Uploads directory archived: {tar_filename} (SHA256: {sha256_tar[:16]}...)")

    # 3. Write Manifest
    manifest_path = os.path.join(backup_dir, "manifest.json")
    with open(manifest_path, "w") as f:
        json.dump(manifest, f, indent=2)
    print(f"✓ Backup manifest written to {manifest_path}")

    # 4. Retention Pruning
    existing_backups = sorted([
        d for d in os.listdir(backup_root)
        if os.path.isdir(os.path.join(backup_root, d)) and d.startswith("backup_")
    ])
    if len(existing_backups) > retention_count:
        to_delete = existing_backups[:-retention_count]
        for old in to_delete:
            shutil.rmtree(os.path.join(backup_root, old))
            print(f"  Pruned old backup: {old}")

    print("=== BACKUP COMPLETED SUCCESSFULLY ===")
    return manifest


if __name__ == "__main__":
    perform_backup()
