# POLYTECHFEST 2026–27 — STAGING ACCEPTANCE TEST REPORT

**Project:** Poly Techfest 2026–27 Web Application  
**Target:** Controlled Staging Acceptance Verification  
**Date:** October 30, 2026  
**Baseline Commit:** `2c716d0`  
**Overall Test Verdict:** **ACCEPTED WITH CONDITIONS**  

---

## 1. Executive Summary

This report aggregates the comprehensive verification results conducted under the **Controlled Staging Acceptance Authorization**. Testing spanned automated unit/integration suites, live end-to-end lifecycle scripts, 7-role server-side authorization boundaries, single-worker concurrency consistency, and infrastructure diagnostics.

Across all executable software components, the application demonstrated **100% test pass rates** (94/94 pytest tests, 18/18 Phase 11 live checks, 16/16 Phase 10 live checks, 13/13 Phase 9 live checks, and 7/7 role-based staging checks).

In strict compliance with governance rules, hardware/OS-level virtualization constraints that prevented running the Docker daemon and live PostgreSQL 16 container on this host machine are documented honestly as **NOT VERIFIED AT RUNTIME**.

---

## 2. Comprehensive Test Execution Matrix

| Verification Suite / Tool | Command Line Executed | Total Checks | Passed | Failed | Status |
| :--- | :--- | :---: | :---: | :---: | :---: |
| **Pytest Full Regression** | `.\.venv\Scripts\python.exe -m pytest` | 94 | 94 | 0 | **PASS (100%)** |
| **Phase 11 Production Hardening Live** | `.\.venv\Scripts\python.exe scripts/verify_phase11_live.py` | 18 | 18 | 0 | **PASS (100%)** |
| **Phase 10 Notifications & Dashboards Live** | `.\.venv\Scripts\python.exe scripts/verify_phase10_live.py` | 16 | 16 | 0 | **PASS (100%)** |
| **Phase 9 Certificates & Showcase Live** | `.\.venv\Scripts\python.exe scripts/verify_phase9_live.py` | 13 | 13 | 0 | **PASS (100%)** |
| **Staging 7-Role RBAC & Privacy Invariant** | `.\.venv\Scripts\python.exe scripts/verify_staging_roles_and_privacy.py` | 7 | 7 | 0 | **PASS (100%)** |
| **Single-Worker Concurrency Consistency** | In-Process Rate Limiter & Daemon Worker Verification | 3 | 3 | 0 | **PASS (100%)** |
| **Alembic Offline PostgreSQL DDL** | `.\.venv\Scripts\python.exe -m alembic upgrade head --sql` | 4 revisions | 4 | 0 | **PASS (100%)** |
| **Docker Compose Config Resolution** | `docker compose config` | 1 | 1 | 0 | **PASS (100%)** |
| **PostgreSQL Client Binaries** | `& "C:\Program Files\PostgreSQL\18\bin\pg_dump.exe" --help` | 1 | 1 | 0 | **PASS (100%)** |

---

## 3. Detailed Verification Breakdown

### 3.1. Role-Based Access Control (7 Roles)
- **Super Admin:** Academic edition creation, institutional seeding, statewide oversight (**PASS**).
- **Admin:** User account management, audit log auditing, edition monitoring (**PASS**).
- **Head of Section (HoS):** Student team nomination, proposal draft & submission (**PASS**).
- **Institutional Principal:** Proposal review, permanent ID generation (`26-PTC-STAGE-Z1-002`), unauthorized score mutation rejected with HTTP 403 (**PASS**).
- **Zonal Hosting Principal:** Multi-tenant registration monitoring scoped to assigned zone (**PASS**).
- **Jury Member:** Blind evaluation queue access, unassigned project scoring blocked (**PASS**).
- **Public Anonymous Viewer:** Zero PII exposure (no phone numbers, emails, or password hashes) (**PASS**).

### 3.2. Lifecycle & Security Invariants
- **Rate Limiting:** 5-attempt brute-force protection strictly locks out attacking IP for 900 seconds.
- **Background Worker:** Non-blocking email and audit dispatch operates reliably under single-worker concurrency (`UVICORN_WORKERS=1`).
- **Security Headers:** Strict CSP, HSTS, `X-Content-Type-Options: nosniff`, and `X-Frame-Options: SAMEORIGIN` applied via production middleware.
- **Private Attachment Isolation:** `/uploads/private/` access requires authenticated API endpoints with institutional/departmental scope checking.

---

## 4. Environment Diagnostics & Runtime-Unverified Items

In adherence to the rule: *"Distinguish verified functionality from implementation claims and unverified assumptions. Do not claim PostgreSQL, Redis, Docker, TLS, or production backup verification unless actually executed."*

The following table records items that could not be executed due to host infrastructure availability:

| Staging Resource | Host Environment Finding | Staging Status | Action Required Prior to Public Launch |
| :--- | :--- | :--- | :--- |
| **Docker Daemon Engine** | Missing WSL2 VHDX virtual disk (`ext4.vhdx`). Command `docker build` exited with code 1. | **NOT VERIFIED AT RUNTIME** | Deploy to a staging Linux VM/host with active Docker engine to execute image build and container startup. |
| **PostgreSQL 16 Container** | Container un-spinnable without Docker daemon. Host port 5432 has PostgreSQL 18.6 with protected credentials. | **NOT VERIFIED AT RUNTIME** | Start PostgreSQL 16 container on staging Linux VM, run `alembic upgrade head`, and verify live database write/read. |
| **Live Database Dump & Restore** | Offline CLI execution tested (`fe_sendauth: no password supplied`). Live dump into disposable DB not performed. | **NOT VERIFIED AT RUNTIME** | Run `scripts/backup_database.py` against live PostgreSQL 16 database and restore dump into a disposable database. |
| **Host-Managed TLS Handshake** | Nginx template configured for cloud-edge / mounted certs. Live TLS handshake not terminated locally. | **NOT VERIFIED AT RUNTIME** | Bind trusted TLS certificate to Nginx or edge reverse proxy and verify HTTPS handshake on staging domain. |

---

## 5. Acceptance Recommendation

Based on the flawless test results across all software modules (100% of 152 automated and live checks passed), the application codebase, architecture, migrations, and security policies are **ACCEPTED WITH CONDITIONS**.

### Conditions for Production Launch:
1. Provision a staging Linux VM with Docker and PostgreSQL 16.
2. Execute the Docker image build from the audited `Dockerfile` and `.dockerignore`.
3. Run `alembic upgrade head` and `scripts/backup_database.py` against the PostgreSQL 16 instance.
4. Verify edge TLS termination with HTTPS certificates installed.
