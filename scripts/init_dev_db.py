"""Database Initialization and Migration Runner for Poly Techfest 2026-27.
NON-PRODUCTION DEVELOPMENT UTILITY.

This script executes Option B (Recreate or Upgrade Development Database):
1. Applies all pending Alembic schema migrations up to 'head'.
2. Idempotently seeds baseline master configuration and all 8 demo accounts.
3. Does NOT wipe existing tables or delete user data. Safe to execute repeatedly.
"""
import sys
import os

sys.path.insert(0, os.path.dirname(os.path.dirname(__file__)))

from alembic.config import Config
from alembic import command
from scripts.seed_dev import seed_dev_data


def init_and_migrate_db():
    print("=" * 70)
    print("POLYTECHFEST 2026–27: DATABASE MIGRATION & INITIALIZATION (OPTION B)")
    print("=" * 70)

    # 1. Apply Alembic Migrations
    alembic_ini_path = os.path.join(os.path.dirname(os.path.dirname(__file__)), "alembic.ini")
    print(f"[*] Loading Alembic configuration from: {alembic_ini_path}")
    alembic_cfg = Config(alembic_ini_path)

    print("[*] Running Alembic migrations: upgrade head...")
    try:
        command.upgrade(alembic_cfg, "head")
        print("[+] Schema is up-to-date with latest Alembic revision (head).")
    except Exception as e:
        print(f"[-] Migration error: {e}", file=sys.stderr)
        raise

    # 2. Seed Baseline Master Configuration and Demo Accounts
    print("\n[*] Seeding baseline master data and verified demo accounts...")
    seed_dev_data()

    print("\n[+] Database initialization completed successfully.")
    print("=" * 70)


if __name__ == "__main__":
    init_and_migrate_db()
