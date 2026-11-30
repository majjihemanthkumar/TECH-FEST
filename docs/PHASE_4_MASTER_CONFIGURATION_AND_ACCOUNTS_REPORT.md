# POLY TECHFEST 2026–27
## PHASE 4: MASTER CONFIGURATION AND ACCOUNTS REPORT
**Implementation & Verification Report**

**Document Control & Baseline Governance**
- **Authoritative Functional Baseline:** *Poly Techfest 2026–27 Web Application Functional Requirements Specification (FRS Version 1.0, 16 October 2026)*
- **Governance Standard:** *Strict Antigravity IDE Instructions (Build Governance & Phase Gates, Version 1.0)*
- **Governance Checklist:** *docs/polyfest_to_do.docx (Security & Governance Verification)*
- **Phase Executed:** Phase 4 — Master Configuration and Accounts
- **Status:** **Completed & Verified** (39 automated pytest tests passing; Admin Console web UI active; bulk CSV onboarding engine verified; live server tested)

---

## 1. Executive Summary
Phase 4 implements the administrative core of the Poly Techfest 2026–27 application in `D:\polyfest`. It establishes the academic edition controls, 6-zone and 1-to-1 district mapping engines, polytechnic institutions directory, academic departments/sections, user account administration with single and CSV bulk provisioning, competition event scheduling, and the official 8-criterion 110-point evaluation rubric breakdown.

All implementations strictly adhere to the authoritative FRS v1.0, preserving non-negotiable architectural invariants:
1. **Zero Student Login Accounts:** Students are strictly prohibited from having authentication credentials or accounts. Internal user provisioning exclusively accepts approved staff and evaluator roles (`SUPER_ADMIN`, `ADMIN`, `HOS`, `PRINCIPAL`, `ZONAL_PRINCIPAL`, `JURY`).
2. **Server-Side Scope Enforcement:** All single-user and bulk CSV account creations enforce strict institutional, departmental, and zonal scope bindings at the server layer.
3. **Audit Log True Immutability:** Enforced via SQLAlchemy ORM event listeners (`before_update` and `before_delete`) that raise `RuntimeError` if any application code attempts to modify or delete audit entries.
4. **Scoring Scale Invariant:** Preserved the 8-criterion, 110-point raw score rubric across API schemas, database constraints, and UI presentation.
5. **Secrets & Privacy Protection:** Personal credentials, `.env`, SQLite database binaries, and private uploads remain strictly excluded from version control.

---

## 2. Delivered Implementation Assets

### 2.1 Domain Services (`app/services/`)
- [app/services/master_service.py](file:///D:/polyfest/app/services/master_service.py):
  - **Editions:** Academic year/edition listing, creation, and atomic single-active edition activation.
  - **Geography:** Six-zone management with edition binding; 1-to-1 district mapping enforcing compound uniqueness `UNIQUE(zone_id, name)`.
  - **Directory:** Polytechnic directory with unique institution codes and district resolution; academic departments per institution enforcing `UNIQUE(institution_id, code)`.
  - **Rubric Template:** Official baseline 8 criteria with maximum marks summing to 110.00.
- [app/services/user_service.py](file:///D:/polyfest/app/services/user_service.py):
  - **Single User Creation:** Validates role, checks email uniqueness, verifies scope requirements per role (HoS requires institution and department; Principal requires institution; Zonal Principal requires zone; students strictly rejected).
  - **Account Status & Password:** Admin activation/suspension toggles and password resets with immutable audit logging.
  - **CSV Bulk User Onboarding Engine:** Parses CSV input, normalizes headers, resolves foreign keys by institution code, department code, and zone code, reports row-level errors for invalid roles or missing scopes, skips duplicates safely, and records audit summaries.
- [app/services/event_service.py](file:///D:/polyfest/app/services/event_service.py):
  - **Competition Scheduling:** Zonal and State event management with IST registration window validation (`registration_opens_at < registration_closes_at`), required jury count configuration (default 2 or 3), and audit logging.

### 2.2 Validation Schemas (`app/schemas/master.py`)
- Pydantic models for request/response serialization across editions, zones, districts, institutions, departments, users, CSV bulk onboarding results, competition events, and evaluation rubrics.

### 2.3 API Router (`app/api/admin_master.py`)
- Mounted under `/api/admin` with server-side role gating:
  - `GET /api/admin/editions`, `POST /api/admin/editions`, `POST /api/admin/editions/{id}/activate` (`SUPER_ADMIN`)
  - `GET /api/admin/zones`, `POST /api/admin/zones` (`SUPER_ADMIN`)
  - `GET /api/admin/districts`, `POST /api/admin/districts` (`SUPER_ADMIN`)
  - `GET /api/admin/institutions`, `POST /api/admin/institutions` (`SUPER_ADMIN`)
  - `GET /api/admin/departments`, `POST /api/admin/departments` (`SUPER_ADMIN`)
  - `GET /api/admin/users`, `POST /api/admin/users`, `PATCH /api/admin/users/{id}/status`, `POST /api/admin/users/{id}/reset-password` (`SUPER_ADMIN`)
  - `GET /api/admin/users/csv-template` (downloadable CSV template)
  - `POST /api/admin/users/bulk-csv` (multipart file upload processing)
  - `GET /api/admin/events`, `POST /api/admin/events` (`SUPER_ADMIN`, `ADMIN`)
  - `GET /api/admin/rubric` (`SUPER_ADMIN`, `ADMIN`)

### 2.4 Interactive Master Admin Console (`app/templates/admin/master.html`)
- Modern, responsive Vanilla CSS multi-tab administrative interface:
  1. **Academic Editions Tab:** Active edition status, edition list, creation form, and active edition switcher.
  2. **Zones & Districts Tab:** Six-zone card overview, 1-to-1 district mapping table, and zone mapping form.
  3. **Polytechnics & Sections Tab:** Institution directory with district/zone chips, department lists, and registration forms.
  4. **User Management & CSV Tab:** User directory with role filters, single-account provisioning form, CSV template download, file upload with live progress, and row-wise error reporting.
  5. **Events & 110-Point Rubric Tab:** Scheduled zonal/state competitions with IST registration deadlines, and complete 8-criterion 110-point scoring rubric breakdown.

---

## 3. Resolution of Governance Checklist (`docs/polyfest_to_do.docx`)

| Governance Item | Policy & Verification Status |
| :--- | :--- |
| **1. Default Passwords** | Seed accounts with `DevPassword2026!` are strictly restricted to local development database seeding via `scripts/seed_dev.py`. Real user accounts created via admin single API or bulk CSV require unique passwords (min 8 chars) or have high-entropy random credentials generated. |
| **2. Session Security** | JWT tokens stored in `HttpOnly`, `SameSite=Lax` cookies with server-side expiration. In production, `COOKIE_SECURE=True` is enforced via environment config. Logout invalidates cookie via immediate expiration. |
| **3. Audit-Log Immutability** | Implemented at the ORM layer in [app/models/audit.py](file:///D:/polyfest/app/models/audit.py) using SQLAlchemy event listeners (`before_update` and `before_delete`) that raise `RuntimeError`. Verified by automated test `test_audit_log_immutability_enforcement`. |
| **4. Lifecycle Consistency** | Reconciled all 13 FRS lifecycle states plus `Withdrawn` in `LifecycleStatusEnum` in [app/models/project.py](file:///D:/polyfest/app/models/project.py). |
| **5. Secrets & Repository Isolation** | Verified: `.env`, `*.db`, and `uploads/` are strictly ignored by `.gitignore` and zero credentials or real personal data exist in the Git commit tree. |

---

## 4. Automated Test Verification (39/39 Passing)

All 39 automated tests across 6 test suites passed:

```
tests/test_audit_logs.py::test_login_and_logout_creates_immutable_audit_log PASSED       [  2%]
tests/test_audit_logs.py::test_failed_login_records_audit_event PASSED                   [  5%]
tests/test_audit_logs.py::test_audit_event_helper PASSED                                 [  7%]
tests/test_audit_logs.py::test_audit_log_immutability_enforcement PASSED                 [ 10%]
tests/test_auth.py::test_password_hashing PASSED                                         [ 12%]
tests/test_auth.py::test_login_success_sets_token_and_cookie PASSED                      [ 15%]
tests/test_auth.py::test_login_failed_wrong_password PASSED                              [ 17%]
tests/test_auth.py::test_login_failed_nonexistent_user PASSED                            [ 20%]
tests/test_auth.py::test_login_inactive_user_forbidden PASSED                            [ 23%]
tests/test_auth.py::test_auth_me_with_bearer_token PASSED                                [ 25%]
tests/test_auth.py::test_auth_me_with_session_cookie PASSED                              [ 28%]
tests/test_auth.py::test_logout_clears_cookie PASSED                                     [ 30%]
tests/test_authorization_scopes.py::test_role_guard_allows_authorized_role PASSED         [ 33%]
tests/test_authorization_scopes.py::test_role_guard_rejects_unauthorized_role PASSED      [ 35%]
tests/test_authorization_scopes.py::test_institution_scoping PASSED                      [ 38%]
tests/test_authorization_scopes.py::test_department_section_scoping PASSED                 [ 41%]
tests/test_authorization_scopes.py::test_zonal_scoping PASSED                            [ 43%]
tests/test_authorization_scopes.py::test_zero_student_accounts_invariant PASSED            [ 46%]
tests/test_master_config.py::test_list_and_create_edition PASSED                         [ 48%]
tests/test_master_config.py::test_zones_and_compound_uniqueness PASSED                   [ 51%]
tests/test_master_config.py::test_districts_1_to_1_mapping PASSED                        [ 53%]
tests/test_master_config.py::test_institutions_and_departments PASSED                    [ 56%]
tests/test_master_config.py::test_events_scheduling_and_ist_window PASSED                 [ 58%]
tests/test_master_config.py::test_rubric_template_criteria_and_max_sum PASSED            [ 61%]
tests/test_master_config.py::test_admin_master_api_role_gating PASSED                    [ 64%]
tests/test_models_and_constraints.py::test_foreign_key_enforcement PASSED               [ 66%]
tests/test_models_and_constraints.py::test_duplicate_event_registration_blocked PASSED   [ 69%]
tests/test_models_and_constraints.py::test_permanent_project_id_uniqueness PASSED         [ 71%]
tests/test_models_and_constraints.py::test_mentor_one_to_one_constraint PASSED          [ 74%]
tests/test_models_and_constraints.py::test_student_team_sequence_uniqueness PASSED       [ 76%]
tests/test_models_and_constraints.py::test_rubric_criterion_score_bounds_and_sum PASSED   [ 79%]
tests/test_user_management_and_csv.py::test_single_user_creation_with_valid_scope PASSED [ 82%]
tests/test_user_management_and_csv.py::test_single_user_creation_invalid_scope_rejected PASSED [ 84%]
tests/test_user_management_and_csv.py::test_zero_student_accounts_invariant PASSED     [ 87%]
tests/test_user_management_and_csv.py::test_user_status_update_and_audit PASSED         [ 89%]
tests/test_user_management_and_csv.py::test_user_password_reset_and_audit PASSED        [ 92%]
tests/test_user_management_and_csv.py::test_csv_bulk_import_valid PASSED                [ 94%]
tests/test_user_management_and_csv.py::test_csv_bulk_import_invalid_role_and_missing_scopes PASSED [ 97%]
tests/test_user_management_and_csv.py::test_csv_template_download PASSED                [100%]

======================= 39 passed, 1 warning in 32.35s ========================
```

---

## 5. Live Verification

- Local development server running on `http://127.0.0.1:8000`.
- Verified via authenticated HTTP request as `superadmin@polytechfest.in`:
  - `GET /health` &rarr; 200 OK (database connected, IST timestamp accurate)
  - `GET /admin/master` &rarr; 200 OK (renders multi-tab admin console)
  - `GET /api/admin/users/csv-template` &rarr; 200 OK (returns valid CSV template with example rows)
  - `GET /api/admin/rubric` &rarr; 200 OK (returns 8 criteria summing to 110.00 raw marks)

---

## 6. Phase Gate Stop & Authorization Request

Phase 4 is complete and verified. In strict accordance with the mandatory phase gate protocol:

> **I am stopped at the gate and awaiting your explicit authorization to proceed.**  
>  
> The next phase in the agreed 12-phase lifecycle is:  
> **Phase 5 — Project Creation, Approval and Identity**  
> *Objective: Implement HoS project draft creation, mandatory team roster validation (3–5 students, exactly 1 faculty mentor), mandatory core project fields, Principal institutional approval gate (per DEC-01), permanent Project ID generation (`26-PTC-[ZONECODE]-[SEQUENCE]`), and public QR code generator.*

Please confirm if you explicitly authorize proceeding to **Phase 5 — Project Creation, Approval and Identity**.
