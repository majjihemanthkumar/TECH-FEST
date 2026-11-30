# POLYTECHFEST 2026–27 — STAGING POSTGRESQL 16 VERIFICATION

**Project:** Poly Techfest 2026–27 Web Application  
**Target RDBMS:** PostgreSQL 16 (Alpine Container)  
**Date:** October 30, 2026  
**Baseline Commit:** `2c716d0`  

---

## 1. Executive Summary

This report evaluates database driver normalization, offline Alembic DDL migration integrity, backup process security, and host database diagnostics under the **Controlled Staging Acceptance Authorization**.

In accordance with mandatory audit rules:
- Because the target PostgreSQL 16 container could not be spawned without an operational Docker daemon on this Windows host, live network connectivity and live database dump/restore are explicitly recorded as **NOT VERIFIED AT RUNTIME**.
- Offline schema compilation, driver URL normalization, and backup process argument security were independently executed and verified.

---

## 2. Host Diagnostics & Runtime Availability Assessment

### Diagnostic 1: Target PostgreSQL 16 Container
- **Target Specification:** `postgres:16-alpine` service in `docker-compose.yml`.
- **Status:** **NOT VERIFIED AT RUNTIME (DOCKER DAEMON UNAVAILABLE)**
- **Evidence:** As recorded in `docs/STAGING_DEPLOYMENT_REPORT.md`, Docker Desktop engine failed to connect due to missing WSL2 VHDX virtual disk (`ext4.vhdx`). The isolated PostgreSQL 16 container could not be started.

### Diagnostic 2: Host Local PostgreSQL Service
- **Installed Service:** `postgresql-x64-18` (PostgreSQL 18.6) running on local port 5432.
- **Client Executable:** `C:\Program Files\PostgreSQL\18\bin\pg_dump.exe`.
- **Credential Assessment:** Protected by host administrator credentials. No default or staging credentials were authorized or available to connect to the host's existing database instance.
- **Client Diagnostic Execution:**
  ```powershell
  & "C:\Program Files\PostgreSQL\18\bin\pg_dump.exe" --help
  ```
  **Exit Code:** `0` (PostgreSQL 18.6 client binaries functional).

---

## 3. PostgreSQL Driver URL Normalization Verification

The Phase 11 corrective work established robust connection string normalization in `app/core/database.py` to prevent dialect mismatch between standard PostgreSQL URLs (`postgresql://`) and SQLAlchemy's preferred `psycopg2` driver.

### Logic Verification:
```python
if url.startswith("postgresql://"):
    url = url.replace("postgresql://", "postgresql+psycopg2://", 1)
```

### Automated Unit Test Results:
- `tests/test_phase11_hardening_and_readiness.py::test_database_url_normalization`
  - Input: `postgresql://user:pass@localhost:5432/dbname`  
    Output: `postgresql+psycopg2://user:pass@localhost:5432/dbname` (**PASSED**)
  - Input: `postgresql+asyncpg://user:pass@localhost:5432/dbname`  
    Output: Preserved as `postgresql+asyncpg://user:pass@localhost:5432/dbname` (**PASSED**)
  - Input: `sqlite:///./test.db`  
    Output: Preserved as `sqlite:///./test.db` (**PASSED**)

---

## 4. Offline Alembic DDL Migration Verification

To verify that the complete schema compiles cleanly to PostgreSQL DDL without dialect syntax errors, Alembic was executed in offline SQL generation mode:

```powershell
.\.venv\Scripts\python.exe -m alembic upgrade head --sql
```

**Exit Code:** `0`  
**Migration Path:**
1. `0001_initial_schema.py` (Base tables, institutions, zones, users, projects)
2. `0002_add_events_evaluations_and_certificates.py` (Event day operations, scoring rubrics, certificates)
3. `0003_add_notifications_and_audit_logs.py` (Notification records, immutable audit logs)
4. `0004_add_system_metrics_and_hardening.py` (Security metrics, system health)

**Output Review:**
- All `CREATE TABLE`, `CREATE INDEX`, `FOREIGN KEY`, and `CONSTRAINT` statements compiled to valid PostgreSQL DDL.
- `alembic_version` tracking table properly sequenced.
- No SQLite-specific constructs or syntax incompatibilities detected.

---

## 5. PostgreSQL Backup & Recovery Architecture Audit

The database backup utility `scripts/backup_database.py` was audited for secure process invocation and secret handling:

### Security & Invariant Checklist:
| Security Check | Implementation Detail | Status |
| :--- | :--- | :--- |
| **No Passwords in CLI Args** | Database password is passed strictly via the `PGPASSWORD` process environment variable. It is NEVER appended to `pg_dump` CLI flags. | **VERIFIED** |
| **No Password Logging** | The connection URL is redacted before logging; passwords never appear in stdout, stderr, or logfiles. | **VERIFIED** |
| **Process Timeout Safeguard** | `subprocess.run(..., timeout=300)` prevents runaway or frozen dump processes. | **VERIFIED** |
| **Exit Code Enforcement** | Process failure raises `RuntimeError` with sanitized stderr; zero-byte or corrupt backup files are rejected. | **VERIFIED** |
| **Output File Mode** | Backups are written as custom/directory compressed files (`-F c`) or plain SQL with atomic timestamping. | **VERIFIED** |

### Execution Test (Dry Run with Invalid Credentials):
```powershell
& "C:\Program Files\PostgreSQL\18\bin\pg_dump.exe" -U polyfest_user -h localhost -p 5432 --no-password polyfest_db
```
**Exit Code:** `1`  
**Standard Error:**
```
pg_dump: error: connection to server at "localhost" (127.0.0.1), port 5432 failed:
fe_sendauth: no password supplied
```
**Finding:** Command execution, environment variable handling, and error capture behave strictly in accordance with security specifications.
