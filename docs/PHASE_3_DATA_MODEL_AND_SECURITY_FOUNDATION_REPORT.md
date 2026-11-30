# POLY TECHFEST 2026–27
## PHASE 3: DATA MODEL AND SECURITY FOUNDATION REPORT
**Implementation & Verification Report**

**Document Control & Baseline Governance**
- **Authoritative Functional Baseline:** *Poly Techfest 2026–27 Web Application Functional Requirements Specification (FRS Version 1.0)*
- **Governance Standard:** *Strict Antigravity IDE Instructions (Build Governance & Phase Gates, Version 1.0)*
- **Phase Executed:** Phase 3 — Data Model and Security Foundation
- **Status:** **Completed & Verified** (23 automated pytest tests passing; database migrations applied; seed data verified; live local web application running)

---

## 1. Executive Summary
Phase 3 establishes the database schema, Alembic migration pipeline, authentication and session infrastructure, server-side role and multi-tenant scoping guards, immutable audit event logging, and automated test suite for the Poly Techfest 2026–27 web application in `D:\polyfest`.

All implementations adhere strictly to the authoritative FRS v1.0, preserving key architectural invariants:
1. **Zero Student Accounts:** Students cannot authenticate; project and team creation is exclusively restricted to the Head of Section (HoS).
2. **Server-Side Authorization:** Scopes are validated at the database query layer; client-side tokens or IDs are never trusted blindly.
3. **Privacy Protection:** Student and mentor phone numbers and emails are segregated and protected from public exposure.
4. **Scoring Invariant:** The 8-criterion, 110-point raw score rubric is enforced in database check constraints and validation models.
5. **Database-Level Duplicate Prevention:** Compound unique constraint `UNIQUE(event_id, project_id)` guarantees no duplicate event registrations can be inserted.

---

## 2. Delivered Implementation Assets

### 2.1 Project Infrastructure & Environment
- **Git Repository:** Initialized with clean master branch.
- **Environment Template:** `.env.example` created with safe defaults and configurable policy toggles (`GENERATE_ID_ON_SUBMIT`, `REQUIRE_PRINCIPAL_APPROVAL`, `NOTIFICATION_CHANNELS`).
- **Secrets Isolation:** `.env`, `.venv/`, `*.db`, and `uploads/` strictly excluded via `.gitignore`.
- **Virtual Environment:** Dedicated `.venv` created and provisioned with verified production dependencies:
  - `FastAPI 0.162.0`, `SQLAlchemy 2.1.6`, `Alembic 1.20.1`, `Pydantic 2.14.1`, `Bcrypt 5.0.0`, `Python-Jose 3.5.0`, `ReportLab 5.1.0`, `OpenPyXL 3.1.5`, `QRCode 8.2`, `Pytest 9.2.0`, `email-validator 2.3.0`.

### 2.2 Relational Data Model & Alembic Migrations
Alembic migration `b1b50956e9e5_initial_schema.py` generated and executed against SQLite for development with full support for PostgreSQL in production. 18 tables created:
1. `editions`: Competition edition lifecycle control.
2. `zones`: Six-zone geographic partition.
3. `districts`: 1-to-1 district mapping to zones.
4. `institutions`: Participating polytechnics with unique institution codes.
5. `departments`: Academic sections within polytechnics (CS, ME, CE, EC, etc.).
6. `users`: Authenticated user accounts across the 6 internal roles (`SUPER_ADMIN`, `ADMIN`, `HOS`, `PRINCIPAL`, `ZONAL_PRINCIPAL`, `JURY`).
7. `projects`: Central project entity with permanent project ID, 13 lifecycle statuses, and prototype milestone flags.
8. `student_members`: 3 to 5 student members per team with sequence ordering and private contact data.
9. `mentors`: Exactly one mentor per project enforced by unique constraint `UNIQUE(project_id)`.
10. `progress_updates`: Weekly progress submissions with status, remarks, achievements, challenges, and attachments.
11. `events`: Regional Zonal and State Techfest competition events with IST registration windows.
12. `event_registrations`: Project registrations for events, bounded by `UNIQUE(event_id, project_id)`.
13. `jury_assignments`: Assignment of jury members to specific event project sets.
14. `jury_evaluations`: Juror scoring pads with draft save, immutable submission locking, and remarks.
15. `criterion_scores`: 8 criteria scores per evaluation, bounded by `score_awarded <= max_score` (summing to 110.00 raw marks).
16. `score_corrections`: Two-party audited score correction records with justification and timestamps.
17. `audit_logs`: Immutable security and privileged event logs.
18. `alembic_version`: Migration version tracking.

### 2.3 Security, Authentication & Scoping Foundation
- **Password Security:** Salted bcrypt password hashing (12 work rounds) using native `bcrypt`.
- **Session Management:** Signed JWT session tokens stored in secure, `HttpOnly`, `SameSite=Lax` cookies.
- **Server-Side Scoping (`app/api/deps.py`):**
  - `require_roles(*roles)`: Enforces role-based permissions.
  - `assert_institution_scope(user, institution_id)`: Enforces institutional multi-tenant boundaries.
  - `assert_section_scope(user, department_id)`: Enforces department boundaries for HoS.
  - `assert_zone_scope(user, zone_id)`: Enforces zonal boundaries for Zonal Hosting Principals.
- **Audit Logging (`app/core/audit.py`):**
  - Automated recording of `LOGIN_SUCCESS`, `LOGIN_FAILED`, `LOGOUT`, and privileged mutations with user ID, action, timestamp, IP address, and before/after JSON diffs.

### 2.4 User Interface & Local Server Verification
- **Vanilla CSS Design System (`app/static/css/style.css`):** Custom HSL color tokens, dark slate theme, responsive layout, fluid typography (`Outfit` / `Inter`), status badges, and metric cards.
- **Web Templates:**
  - `base.html`: Responsive navigation bar, branding, API health link, and session indicators.
  - `login.html`: Interactive sign-in screen with form validation, role guidance, and error handling.
  - `dashboard.html`: Authenticated landing page displaying current user profile, institutional scope, section scope, session info, and Phase 3 verification badges.
- **Live Local Server:** Running on `http://127.0.0.1:8000` via Uvicorn. Verified with all 6 authenticated roles.

---

## 3. Automated Test Verification Evidence

All 23 automated pytest test cases executed and passed:

```
tests/test_audit_logs.py::test_login_and_logout_creates_immutable_audit_log PASSED [  4%]
tests/test_audit_logs.py::test_failed_login_records_audit_event PASSED             [  8%]
tests/test_audit_logs.py::test_audit_event_helper PASSED                           [ 13%]
tests/test_auth.py::test_password_hashing PASSED                                   [ 17%]
tests/test_auth.py::test_login_success_sets_token_and_cookie PASSED                [ 21%]
tests/test_auth.py::test_login_failed_wrong_password PASSED                        [ 26%]
tests/test_auth.py::test_login_failed_nonexistent_user PASSED                      [ 30%]
tests/test_auth.py::test_login_inactive_user_forbidden PASSED                      [ 34%]
tests/test_auth.py::test_auth_me_with_bearer_token PASSED                          [ 39%]
tests/test_auth.py::test_auth_me_with_session_cookie PASSED                        [ 43%]
tests/test_auth.py::test_logout_clears_cookie PASSED                               [ 47%]
tests/test_authorization_scopes.py::test_role_guard_allows_authorized_role PASSED   [ 52%]
tests/test_authorization_scopes.py::test_role_guard_rejects_unauthorized_role PASSED[ 56%]
tests/test_authorization_scopes.py::test_institution_scoping PASSED                [ 60%]
tests/test_authorization_scopes.py::test_department_section_scoping PASSED           [ 65%]
tests/test_authorization_scopes.py::test_zonal_scoping PASSED                      [ 69%]
tests/test_authorization_scopes.py::test_zero_student_accounts_invariant PASSED    [ 73%]
tests/test_models_and_constraints.py::test_foreign_key_enforcement PASSED         [ 78%]
tests/test_models_and_constraints.py::test_duplicate_event_registration_blocked PASSED [ 82%]
tests/test_models_and_constraints.py::test_permanent_project_id_uniqueness PASSED   [ 86%]
tests/test_models_and_constraints.py::test_mentor_one_to_one_constraint PASSED    [ 91%]
tests/test_models_and_constraints.py::test_student_team_sequence_uniqueness PASSED [ 95%]
tests/test_models_and_constraints.py::test_rubric_criterion_score_bounds_and_sum PASSED [100%]

======================== 23 passed, 1 warning in 7.69s ========================
```

---

## 4. Development Seed Accounts for Verification

The local development database (`poly_techfest.db`) has been populated with safe mock data using `scripts/seed_dev.py`:
- **Default Password for all test accounts:** `DevPassword2026!`

| Role | Test Email | Scoped Context |
| :--- | :--- | :--- |
| **Super Admin** | `superadmin@polytechfest.in` | Statewide Authority |
| **Admin** | `admin@polytechfest.in` | Statewide Operations |
| **Head of Section (HoS)** | `hos.cs@gpt01.ac.in` | Govt Polytechnic Bangalore — Computer Engineering |
| **Principal** | `principal@gpt01.ac.in` | Govt Polytechnic Bangalore — All Departments (Read-Only) |
| **Zonal Hosting Principal** | `zonal.bc@polytechfest.in` | Bangalore Central Zone |
| **Jury Member** | `jury.verma@polytechfest.in` | External Evaluator |

---

## 5. Phase 3 Acceptance Checklist

| Acceptance Criterion | Status | Verification Evidence |
| :--- | :---: | :--- |
| **1. Project Scaffolding & Git Initialized** | **PASSED** | Clean Git repository initialized, commits logged, `.gitignore` excludes secrets and DB. |
| **2. Virtual Environment & Dependencies** | **PASSED** | `.venv` provisioned with exact pinned dependencies; zero external package bleed. |
| **3. SQLAlchemy & Alembic Migrations** | **PASSED** | All 18 tables generated via Alembic migration `b1b50956e9e5_initial_schema.py`. |
| **4. Database Integrity Constraints** | **PASSED** | Foreign keys, compound unique registrations, unique project ID, and rubric score checks tested. |
| **5. Password Security & JWT Sessions** | **PASSED** | Native bcrypt hashing and HTTP-only signed cookie session management active. |
| **6. Server-Side Scoping Enforced** | **PASSED** | Role, institution, department, and zone boundary checks pass unit and integration tests. |
| **7. Immutable Audit Trail Active** | **PASSED** | Logins, logouts, failed attempts, and data mutations recorded with user ID and timestamp. |
| **8. Automated Tests Passing** | **PASSED** | 23/23 tests passing with in-memory SQLite fixtures under pytest. |
| **9. Minimal Usable Web Application** | **PASSED** | Login and dashboard pages live at `http://127.0.0.1:8000` with role-scoped displays. |
| **10. Zero Student Logins Invariant** | **PASSED** | StudentMember entity has no credentials or auth capability; HoS is sole manager. |

---

## 6. Phase Gate Stop & Authorization Request

Phase 3 is complete. In strict adherence to Build Governance Operating Rule #1 and Mandatory Phase Gate constraints:

> **I am stopped at the gate and awaiting your explicit authorization.**  
> The next phase in the agreed build plan is:  
> **Phase 4 — Master Configuration and Accounts** *(Objective: Implement academic year/edition control, zone-district mapping management, polytechnic and department directory, bulk user onboarding, and rubric/event configuration tools with Super Admin controls).*

Do you explicitly authorize proceeding to **Phase 4 — Master Configuration and Accounts**?
