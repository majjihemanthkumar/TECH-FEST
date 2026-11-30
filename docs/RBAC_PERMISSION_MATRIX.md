# POLY TECHFEST 2026–27: AUTHORITATIVE RBAC PERMISSION MATRIX, AUTHENTICATION SPECIFICATION & RESOURCE SCOPING GUIDE

**Document Reference:** PTF-RBAC-2026-v2.3  
**Implementation Step:** Step 2.3: Final RBAC Acceptance Verification & Full Route Inventory Reconciliation  
**Status:** Authoritative Reconciled Baseline (Step 2.3 Fully Verified — 125/125 Tests Passing)  
**Date:** 2026-10-31  

---

## 1. Executive Summary & Authoritative Role / Profile Inventory

The POLY TECHFEST 2026–27 platform enforces a centralized, multi-tenant Role-Based Access Control (RBAC) and Scope-Based Access Control (SBAC) architecture. This document synthesizes and reconciles requirements across all three authoritative governance sources:
1. `docs/FRS_STAKEHOLDER_CLARIFICATIONS.md` (Stakeholder Directives A1–A5)
2. `docs/FRS_ANALYSIS_REPORT_POLY_TECHFEST_2026.md` (Version 1.2.2 Baseline Analysis & Master Decision Register)
3. `docs/POLY_TECHFEST_2026_27_Roles_Responsibilities_Authentication_Access_Control_Report_v1.2.md` (10-Profile Model & Security Architecture v1.2)

### Complete 10-Profile Functional Inventory

| # | Role / Functional Profile | Authentication Type | Primary Responsibilities | Scope Boundary | Source Document & Section | Implementation vs Governance Status |
|---|---------------------------|---------------------|--------------------------|----------------|---------------------------|-------------------------------------|
| **1** | **Super Admin** | Authenticated Login (`SUPER_ADMIN`) | Statewide system governance, edition/academic year setup, master district-to-zone mappings, polytechnic & department catalogs, emergency override, admin account lifecycle, master CSV upload, rubric management, audit logs, and DEC-017 score correction approvals. | Statewide / Global | FRS §4.2; Report v1.2 §3.1 | **Implemented & Tested** / Confirmed by FRS |
| **2** | **Admin / Techfest Admin** | Authenticated Login (`ADMIN`) | Operational competition administration strictly scoped to active edition, Validator & Jury account provisioning & zone mapping, event scheduling, results publication, operational rosters, and score correction submission (`DEC-017`). Master catalog & edition management prohibited. | Statewide / Operational (Active Edition) | FRS §4.2, §5.5; Report v1.2 §3.2 | **Implemented & Tested** / Confirmed by FRS |
| **3** | **Validator** | Authenticated Login (`VALIDATOR`) | Technical feasibility and regulatory compliance review of project proposals (Approve, Return for Correction, or Terminal Reject with mandatory remarks). | Assigned Projects within mapped zones | Directives A1, A2; Report v1.2 §3.3 | **Implemented & Tested** / Confirmed Directive A1, A2; Account Mgmt is Proposed (`DEC-029`) |
| **4** | **Head of Section (HoS)** | Authenticated Login (`HOS`) | Departmental project proposal drafting, team assembly (3–5 students), mentor assignment, submission, and weekly progress reporting. | Institution + Department | FRS §5.1; Report v1.2 §3.4 | **Implemented & Tested** / Confirmed by FRS |
| **5** | **Institutional Principal** | Authenticated Login (`PRINCIPAL`) | College-level institutional review, executive view-only dashboard, college-level progress monitoring and report downloads. State-changing actions prohibited under Directive A5. | Institution Scope | FRS §5.3; Directive A5; Report v1.2 §3.5 | **Implemented & Tested** / Confirmed Directive A5 (View-Only Decoupled) |
| **6** | **Zonal Hosting Principal (ZHP)** | Authenticated Login (`ZONAL_PRINCIPAL`) | Host institution venue logistics, physical team check-in, exhibition stall number allocation, host zone event reports. | Assigned Zone | FRS §4.2, §5.5; Report v1.2 §3.6 | **Implemented & Tested** / Partially Confirmed by FRS |
| **7** | **Jury Member / Juror** | Authenticated Login (`JURY`) | Objective scoring of physical prototypes and oral presentations using official 110-point rubric across 8 criteria; score locking. | Assigned Projects in Assigned Zone | FRS §5.5; User Clarification; Report v1.2 §3.7 | **Implemented & Tested** / Confirmed User Clarification (Admin Created & Zone-Scoped) |
| **8** | **Student Team Member** | Unauthenticated Profile (`STUDENT`) | Project design, prototype fabrication, presentation defense, and recipient of passive system notifications (SMS/Email). | Project Level (Passive) | FRS §5.1, §5.2; Report v1.2 §3.8; DEC-009 | **Implemented & Tested** / Confirmed Baseline (Strictly No Login Accounts) |
| **9** | **Faculty Mentor** | Unauthenticated Profile (`FACULTY_MENTOR`)| Technical mentoring, design review, and passive notification recipient. | Project Level (Passive) | FRS §5.1 (REQ-PRJ-003); Report v1.2 §3.9; DEC-009 | **Implemented & Tested** / Confirmed Baseline (Strictly No Login Accounts) |
| **10**| **Public Viewer** | Unauthenticated Consumer (`PUBLIC_VIEWER`)| External visitor scanning QR codes on physical exhibition posters to view public project showcase summaries. | Statewide Public Showcase | FRS §5.6; Report v1.2 §3.10; DEC-006, DEC-018 | **Implemented & Tested** / Confirmed by FRS (Unauthenticated Anonymous) |

---

## 2. Institutional Principal View-Only Enforcement (Directive A5)

Under Stakeholder Directive A5:
- **Core Principle:** "The institutional Principal review dashboard remains strictly view-only by default, completely independent of project validation."
- **Unconditional Enforcement in Code:**
  1. **All State-Changing Review Prohibited:** Under Directive A5 policy (`ENFORCE_DIRECTIVE_A5 = True`), calling `POST /api/projects/{id}/principal-review` is denied with `HTTP 403 Forbidden` for **all three** possible review actions:
     - `APPROVE` -> **DENIED (403 Forbidden)**
     - `RETURN_FOR_CORRECTION` -> **DENIED (403 Forbidden)**
     - `REJECT` -> **DENIED (403 Forbidden)**
  2. **Independence from `REQUIRE_PRINCIPAL_APPROVAL`:** The denial of state-changing review actions holds **regardless** of whether `REQUIRE_PRINCIPAL_APPROVAL` is `True` or `False`. Verified by regression test `test_directive_a5_unconditionally_denies_principal_state_changes_with_both_require_approval_settings`.
  3. **Rejection Bar Under All Modes:** Principals cannot reject proposals under any configuration (`HTTP 403: Principals cannot reject project proposals. Rejection is an exclusive Validator authority under Directives A2 and A3`).
  4. **Preserved View-Only Capabilities:** Institutional dashboard metrics (`/dashboard`), project detail view (`GET /api/projects/{id}`), institutional summary reports (`GET /api/reports/institutional/{id}`), and certificate issuance for own institution remain 100% active.
  5. **UI Consistency:** When Directive A5 is active, the Principal review modal buttons in `app/templates/projects/detail.html` are suppressed and replaced with an informational view-only badge (`ℹ Directive A5: Principal Review is View-Only`), and "Awaiting Review" warning badges are suppressed from the Principal dashboard.

---

## 3. State Director Permission Classification Table

The `STATE_DIRECTOR` role was audited across all routes, services, and models. The table below classifies technical access versus approved operational authority:

| Permission | Route | Current Implementation | Source Authority | Governance Status | Recommended Compatibility Treatment |
|---|---|---|---|:---:|---|
| **View Statewide Reports** | `GET /api/reports/statewide` | Authorized in `ReportingService.get_statewide_summary` | FRS v1.0 §11.3, §16.0 | **PENDING** | Preserve technical read access for executive oversight; pending formal departmental confirmation. |
| **View Zonal Reports** | `GET /api/reports/zonal/{id}` | Authorized in `ReportingService.get_zonal_summary` | FRS v1.0 §16.0 | **PENDING** | Preserve technical read access; pending departmental sign-off. |
| **View Institutional Reports** | `GET /api/reports/institutional/{id}` | Authorized in `ReportingService.get_institutional_summary` | FRS v1.0 §16.0 | **PENDING** | Preserve technical read access. |
| **Export Excel Reports** | `GET /api/reports/export/excel/*` | Authorized in `ReportingService.export_projects_excel` | FRS v1.0 §16.0 | **PENDING** | Preserve technical export capability. |
| **Authorize Score Correction** | `POST /api/evaluations/corrections` | Authorized in `EvaluationService.create_score_correction` | FRS v1.0 §11.3 | **PROPOSED** | Preserve technical capability with audit log; require Steering Committee sign-off before operational use. |
| **Trigger Ranking Calculation** | `POST /api/evaluations/events/{id}/calculate-rankings` | Authorized in `EvaluationService.calculate_event_rankings` | FRS v1.0 §11.3 | **PROPOSED** | Preserve technical capability. |
| **Publish Official Results** | `POST /api/evaluations/events/{id}/publish` | Authorized in `EvaluationService.publish_event_results` | FRS v1.0 §11.3 | **PENDING** | Preserve technical capability; require DTE Steering Committee operational sign-off. |
| **Process State Qualification** | `POST /api/evaluations/state-qualification` | Authorized in `EvaluationService.process_state_qualification` | FRS v1.0 §11.3; DEC-06 | **PROPOSED** | Preserve technical capability. |
| **Assign Event Awards** | `POST /api/evaluations/awards` | Authorized in `EvaluationService.assign_award` | FRS v1.0 §11.3 | **PROPOSED** | Preserve technical capability. |
| **Single / Bulk Certificate Issuance** | `POST /api/certificates/issue`, `bulk-issue` | Authorized in `CertificateService` | FRS v1.0 §16.0 | **PROPOSED** | Preserve technical co-signing capability. |
| **Revoke Certificates** | `POST /api/certificates/{id}/revoke` | Authorized in `CertificateService.revoke_certificate` | FRS v1.0 §16.0; REQ-042 | **PROPOSED** | Preserve technical capability with audit trail. |
| **View Executive Dashboards** | `/dashboard`, `/dashboard/events/{id}/results` | Shows statewide analytical summaries | FRS v1.0 §16.0 | **PENDING** | Preserve view-only dashboard display. |
| **Create Project Proposals** | `POST /api/projects` | **DENIED (HTTP 403 Forbidden)** | Directive A1; Report v1.2 §3.4 | **CONFIRMED** | Maintain strict block: HoS-exclusive authoring. |
| **Submit Proposals** | `POST /api/projects/{id}/submit` | **DENIED (HTTP 403 Forbidden)** | Directive A1; Report v1.2 §3.4 | **CONFIRMED** | Maintain strict block: HoS-exclusive submission. |
| **Principal Review** | `POST /api/projects/{id}/principal-review` | **DENIED (HTTP 403 Forbidden)** | Directive A5; Report v1.2 §3.5 | **CONFIRMED** | Maintain strict block: Principal-exclusive review pad. |
| **Validator Technical Review** | `POST /api/validators/projects/{id}/review` | **DENIED (HTTP 403 Forbidden)** | Directives A1, A2; Report v1.2 §3.3 | **CONFIRMED** | Maintain strict block: Validator-exclusive technical review. |
| **Jury Score Entry** | `POST /api/evaluations/{id}/submit` | **DENIED (HTTP 403 Forbidden)** | Report v1.2 §3.7 | **CONFIRMED** | Maintain strict block: Juror-exclusive independent scoring. |

---

## 4. Reconciled Decision Register (Explicit Governance Classification)

To ensure the RBAC matrix does not imply that pending policies are officially approved, every key decision is classified into one of four explicit categories:
- **Implemented and Tested:** Code exists, functions, and is validated by automated tests.
- **Confirmed by Stakeholder Directive:** Backed by written stakeholder directives (Directives A1–A5).
- **Proposed Technical Design:** Sound engineering implementation present in codebase awaiting formal sign-off.
- **Pending Departmental Approval:** Unresolved policy awaiting formal DTE Techfest Steering Committee written decision.

| Decision ID | Domain | Reconciled Requirement | Implementation & Test Status | Governance Classification |
|---|---|---|:---:|:---:|
| **DEC-001** | Architecture | Mandatory Validator review (100%); Principal review decoupled from development authorization | Implemented & Tested (`test_validator_review_approve_unlocks_development`) | **Confirmed by Stakeholder Directive (A1, A5)** |
| **DEC-002** | Scoring | 110-point raw score total across 8 criteria (no normalization) | Implemented & Tested (`test_8_criterion_110_mark_rubric_and_draft_saving`) | **Proposed Technical Design / Pending Departmental Approval** |
| **DEC-003** | Evaluation | Jury evaluation quorum per project (default minimum 2; configurable) | Implemented & Tested (`test_score_aggregation_and_tie_breaker_cascade`) | **Pending Departmental Decision** |
| **DEC-004** | Tie-Breaker | Tie-breaker cascade (Criteria 1 > 2 > 3 > consensus) | Implemented & Tested (`test_score_aggregation_and_tie_breaker_cascade`) | **Pending Departmental Decision** |
| **DEC-005** | State Qual | State advancement quota (Top N per category per zone; parameter-driven) | Implemented & Tested (`test_state_qualification_engine`) | **Pending Departmental Decision** |
| **DEC-006** | Privacy | Public QR showcase: project title/abstract visible; student/mentor phone, email, roll numbers redacted | Implemented & Tested (`test_public_project_view_strictly_omits_sensitive_pii`) | **Pending Departmental Decision** |
| **DEC-007** | Registration | 7-day zonal registration window pre-event cutoff | Implemented & Tested (`test_zonal_event_scheduling_7_day_window_enforcement`)| **Pending Departmental Decision** |
| **DEC-008** | Validation | 100% Mandatory Validator Review before development authorization | Implemented & Tested (`test_validator_authentication_and_rbac`) | **Confirmed by Stakeholder Directive (A1)** |
| **DEC-009** | Identity | Passive notification baseline; strictly zero login accounts for Students & Mentors | Implemented & Tested (`test_zero_student_accounts_invariant`) | **Confirmed Baseline** |
| **DEC-010** | Registration | HoS-triggered zonal registration with prototype milestone gating | Implemented & Tested (`test_zonal_eligibility_gating_prototype_milestone`) | **Pending Departmental Decision** |
| **DEC-011** | Deadlines | Hard cutoff timestamp without automatic grace period | Implemented & Tested (`test_zonal_event_scheduling_7_day_window_enforcement`)| **Pending Departmental Decision** |
| **DEC-012** | Substitution | Post-submission student team member substitution locked | Implemented & Tested (`test_authorization_boundaries_cross_scope`) | **Pending Departmental Decision** |
| **DEC-013** | Progress | Weekly progress update logging and overdue flags | Implemented & Tested (`test_overdue_progress_reporting_logic`) | **Pending Departmental Decision** |
| **DEC-014** | State Machine| Three-way Validator review decision (Approve, Return, Terminal Reject) | Implemented & Tested (`test_validator_reject_is_terminal`) | **Confirmed by Stakeholder Directive (A2)** |
| **DEC-015** | Precision | Jury scoring exact rational calculation without arbitrary roundoff bias | Implemented & Tested (`test_score_aggregation_and_tie_breaker_cascade`) | **Pending Departmental Decision** |
| **DEC-016** | Jury CoI | Institutional Conflict of Interest enforcement (cannot evaluate own polytechnic) | Implemented & Tested (`test_jury_assignment_and_conflict_handling`) | **Pending Departmental Decision** |
| **DEC-017** | Score Audit | Clerical score correction authorized with full before/after audit trail | Implemented & Tested (`test_audited_score_correction_workflow`) | **Proposed Technical Design / Pending Departmental Approval** |
| **DEC-018** | Rate Limits | Public QR endpoint anti-scraping rate limiting and status gating | Implemented & Tested (`test_unapproved_projects_hidden_from_public_endpoints`)| **Pending Departmental Decision** |
| **DEC-019** | Zone Mapping | Dynamic district-to-zone database mapping (one-to-one, compound uniqueness) | Implemented & Tested (`test_zones_and_compound_uniqueness`) | **Proposed Technical Design / Pending Departmental Approval** |
| **DEC-020** | Oversight | Principal view-only monitoring decoupled from validation | Implemented & Tested (`test_directive_a5_unconditionally_denies_principal_state_changes_with_both_require_approval_settings`) | **Confirmed by Stakeholder Directive (A5)** |
| **DEC-021** | Duplicates | Duplicate project title detection across departments | Implemented & Tested (`test_duplicate_event_registration_blocked`) | **Pending Departmental Decision** |
| **DEC-022** | Allocation | Floating cross-zone validator assignment fallback | Implemented & Tested (`test_validator_multizone_mapping`) | **Pending Departmental Decision** |
| **DEC-023** | SLA Policy | Validation turnaround tracking in assignment history | Implemented & Tested (`test_validator_authentication_and_rbac`) | **Pending Departmental Decision** |
| **DEC-024** | Role Model | Dedicated Validator role identity & credentials (`RoleEnum.VALIDATOR`) | Implemented & Tested (`test_validator_authentication_and_rbac`) | **Confirmed by Stakeholder Directive (A1)** |
| **DEC-025** | Scoping | Validator scoped to competition zones with multi-zone mapping support | Implemented & Tested (`test_validator_multizone_mapping`) | **Proposed Technical Design / Pending Departmental Approval** |
| **DEC-026** | Queue Logic | Automated FIFO queue assignment with Admin manual override fallback | Implemented & Tested (`test_admin_manual_assignment_and_reassignment`) | **Pending Departmental Decision** |
| **DEC-027** | Resubmission | Resubmissions route back to original reviewing Validator vs any zone reviewer | Implemented & Tested: working baseline retains assigned validator | **Pending Departmental Decision** (Directive A4 confirmed; routing unresolved) |
| **DEC-028** | Rejection | Unilateral Validator rejection is strictly terminal and immutable | Implemented & Tested (`test_rejected_project_is_strictly_terminal`) | **Confirmed by Stakeholder Directive (A3)** |
| **DEC-029** | Provisioning | Admin creates and manages Validator accounts and zone mappings | Implemented & Tested (`test_admin_manual_assignment_and_reassignment`) | **Proposed Technical Design / Pending Departmental Approval** |
| **DEC-030** | Capacity | Validator capacity sizing model (~10 FTEs for peak proposal volume) | Calculated in documentation (416.7 review hours / 42 hours peak) | **Proposed Technical Design / Pending Departmental Approval** |

---

## 5. Role-by-Role Authentication Reconciliation (11 Standardized Dimensions)

```
+-------------------------------------------------------------------------------------------------------------------+
| [D-01] Login Req | [D-02] Login ID | [D-03] Auth Method | [D-04] Provisioned By | [D-05] Verified By             |
| [D-06] Initial Password | [D-07] Password Reset | [D-08] Lifecycle Mgmt | [D-09] Session Timeout                  |
| [D-10] Lockout Policy | [D-11] Audit & Telemetry                                                                   |
+-------------------------------------------------------------------------------------------------------------------+
```

| Security Dimension | Super Admin | Admin | Validator | Head of Section (HoS) | Principal | Zonal Hosting Principal | Jury Member | Student / Mentor | Public Viewer | State Director |
|---|---|---|---|---|---|---|---|---|---|---|
| **[D-01] Login Required** | **YES** | **YES** | **YES** | **YES** | **YES** | **YES** | **YES** | **NO** | **NO** | **YES (In Code)** |
| **[D-02] Login Identifier** | Email / Admin UID (*Pending*) | Departmental Email (*Pending*) | Academic Email (*Pending*) | Dept Email / Mobile (*Pending*) | Official College Email (*Pending*) | Host Institutional Email (*Pending*) | Professional Email / Mobile (*Pending*) | N/A (DEC-009) | N/A (Stateless) | Email (*Pending*) |
| **[D-03] Auth Method** | Password + TOTP MFA (*Proposed*) | Password + Time MFA (*Proposed*) | Bcrypt Password (*Proposed*) | Bcrypt Password (*Proposed*) | Bcrypt Password (*Proposed*) | Bcrypt Password (*Proposed*) | Password / Event OTP (*Pending*) | N/A | N/A | Bcrypt Password (*Pending*) |
| **[D-04] Account Creation** | DB Migration / Seed | Super Admin | Admin (`DEC-029`) | Super Admin / Bulk CSV (`Q-01`) | Super Admin / Bulk CSV (`Q-03`) | Super Admin / Bulk CSV (`Q-06`) | **Admin specifically for Zone** (*Confirmed*) | N/A (HoS Enrolls) | N/A | DB Seed / Super Admin |
| **[D-05] Identity Verification**| Dept Executive Order | Official Appointment Order | Faculty Credential Order | Principal / Dept Check | Sponsoring Authority Record | Zonal Host Order | Govt Photo ID at Venue | Polytechnic Enrollment | N/A | Executive Appointment |
| **[D-06] Initial Password** | Secure CLI Migration | Signed Email Token | Single-Use Activation URL | Email Activation Token | Email Activation Token | Email Activation Token | Pre-event Link / Venue Envelope | N/A | N/A | Secure CLI Migration |
| **[D-07] Password Reset** | Offline Host Script | Super Admin Assisted | Self-Service Email / Admin | Super Admin Assisted | Super Admin Assisted | Super Admin Assisted | On-Site Admin Reset | N/A | N/A | Super Admin Assisted |
| **[D-08] Activation / Deact**| Super Admin Dual Sign | Super Admin Toggle | Admin Campaign Toggle | Super Admin Toggle | Super Admin Toggle | Super Admin Toggle | Admin Event Toggle (Post-score) | N/A | N/A | Super Admin Toggle |
| **[D-09] Session & Token** | 15m Token / 15m Idle | 30m Token / 30m Idle | 30m Token / 20m Idle | 60m Token / 30m Idle | 60m Token / 30m Idle | 60m Token / 30m Idle | Event Session (4–8h) | N/A | Stateless GET | 60m Token / 30m Idle |
| **[D-10] Lockout & Rate Limit**| 3 attempts / 30m lock | 5 attempts / 15m lock | 5 attempts / 15m lock | 5 attempts / 15m lock | 5 attempts / 15m lock | 5 attempts / 15m lock | 5 attempts / 10m lock | N/A | 60 req/min IP cap | 5 attempts / 15m lock |
| **[D-11] Audit & Telemetry** | Full Auth & Override Log| Full User Mgmt Audit | Decision History + Audit| Submission & Edit Audit | Review & Report Audit | Stall & Check-in Audit | Score Audit + Locked Log | Dispatch Telemetry | Access Log | Report & Audit Log |

---

## 6. Route Authorization Inventory & Reconciliation

### Route Inventory Comparison: 55 Functional Capabilities vs. 111 Programmatic Endpoints

A programmatic inspection of the running FastAPI `app.routes` reveals **111 total registered route objects** (including OpenAPI schemas, documentation endpoints, static mounts, and sub-router endpoints). 

The table below reconciles the earlier 55-row operational capability classification against the actual 111 programmatic endpoints:
1. **API Endpoints (94 routes):** Registered across 12 sub-routers (`/api/auth`, `/api/admin`, `/api/projects`, `/api/events`, `/api/evaluations`, `/api/certificates`, `/api/showcase`, `/api/notifications`, `/api/reports`, `/api/validators`, `/api/public`, `/api/health`).
2. **HTML UI Pages (11 routes):** Rendered via Jinja2 templates (`/`, `/login`, `/dashboard`, `/projects/create`, `/dashboard/projects/{id}`, `/dashboard/evaluations/{id}`, `/dashboard/events/{id}/results`, `/dashboard/certificates`, `/admin/master`, `/dashboard/reports`, `/auth/logout`).
3. **Public Verification & Showcase (4 routes):** Public certificate verification (`/verify-certificate/{num}`), certificate view (`/certificates/{num}/view`), public showcase (`/showcase`), and permanent QR lookup (`/projects/{permanent_project_id}`).
4. **Static & Documentation Mounts (6 routes):** `/openapi.json`, `/docs`, `/docs/oauth2-redirect`, `/redoc`, `/static`, `/uploads/public`.

### Authoritative 55-Category Functional Capability Matrix

| # | HTTP Method | Path | Login Req | Authorized Roles | Resource Scope | Relevant Authorization Dependency | Negative Test Evidence |
|---|:---:|---|:---:|---|---|---|---|
| 1 | `POST` | `/api/auth/token` | ❌ No | Public | Statewide | Checks `is_active == True`; generates JWT | `test_inactive_user_strictly_forbidden` |
| 2 | `GET` | `/api/auth/me` | ✅ Yes | All Authenticated | Own Account | `get_current_active_user` | `test_unauthenticated_requests_return_401` |
| 3 | `POST` / `GET` | `/api/admin/editions` | ✅ Yes | `SUPER_ADMIN` | Statewide | Edition governance restricted to Super Admin; Admin receives 403 | `test_edition_management_endpoints_rbac` |
| 4 | `POST` / `GET` | `/api/admin/zones` | ✅ Yes | `POST: SUPER_ADMIN`<br>`GET: SUPER_ADMIN, ADMIN` | Statewide | Zone master creation restricted to Super Admin; operational GET allowed for Admin | `test_geography_and_master_catalog_rbac` |
| 5 | `POST` / `GET` | `/api/admin/districts` | ✅ Yes | `SUPER_ADMIN` | Statewide | District catalog restricted to Super Admin; Admin receives 403 | `test_geography_and_master_catalog_rbac` |
| 6 | `POST` / `GET` | `/api/admin/institutions` | ✅ Yes | `SUPER_ADMIN` | Statewide | Polytechnic catalog restricted to Super Admin; Admin receives 403 | `test_geography_and_master_catalog_rbac` |
| 7 | `POST` / `GET` | `/api/admin/departments` | ✅ Yes | `SUPER_ADMIN` | Statewide | Department catalog restricted to Super Admin; Admin receives 403 | `test_geography_and_master_catalog_rbac` |
| 8 | `GET` | `/api/admin/users` | ✅ Yes | `SUPER_ADMIN, ADMIN` | Statewide (Role-Filtered) | Super Admin views all; Admin query excludes governance roles (Admin/SA/Director); explicit governance filter raises 403 | `test_admin_user_query_filtering` |
| 9 | `POST` | `/api/admin/users` | ✅ Yes | `SUPER_ADMIN, ADMIN` | Statewide (Role-Scoped) | Super Admin provisions all roles; Admin strictly restricted to VALIDATOR and JURY (other roles return 403) | `test_admin_user_creation_strictly_limited_to_validator_and_jury` |
| 10 | `POST` / `GET` | `/api/admin/users/bulk-csv`<br>`/api/admin/users/csv-template` | ✅ Yes | `SUPER_ADMIN` | Statewide | Institutional bulk CSV provisioning restricted to Super Admin; Admin receives 403 | `test_rubric_and_bulk_csv_rbac` |
| 11 | `PATCH` | `/api/admin/users/{id}/role` | ✅ Yes | `SUPER_ADMIN, ADMIN` | Statewide (Scoped) | Self-role modification blocked; Admin strictly restricted to VALIDATOR/JURY; cannot touch/promote to Admin/SA/Director | `test_user_cannot_change_own_role`, `test_admin_cannot_create_or_promote_super_admin` |
| 12 | `PATCH` | `/api/admin/users/{id}/status` | ✅ Yes | `SUPER_ADMIN, ADMIN` | Statewide (Scoped) | Self-deactivation blocked; Admin restricted to managing VALIDATOR and JURY accounts (Admin/SA/Director return 403) | `test_admin_user_status_and_password_reset_scope_boundaries` |
| 13 | `POST` | `/api/admin/users/{id}/reset-password` | ✅ Yes | `SUPER_ADMIN, ADMIN` | Statewide (Scoped) | Admin restricted to resetting VALIDATOR and JURY passwords; Admin/SA/Director reset returns 403 | `test_admin_user_status_and_password_reset_scope_boundaries` |
| 13a| `POST` | `/api/projects/{id}/substitute-member` | ✅ Yes | `HOS, SUPER_ADMIN` | Own Dept / Global | Emergency member substitution restricted to HoS / Super Admin; Admin receives 403 | `test_project_member_substitution_rbac` |
| 14 | `GET` | `/api/projects` | ✅ Yes | All Authenticated | Role-Scoped | Scoped by institution/dept/assigned | `test_hos_cross_institution_and_cross_department_isolation` |
| 15 | `POST` | `/api/projects` | ✅ Yes | `HOS` | HoS Dept | `require_roles(HOS)` (3–5 students, 1 mentor) | `test_principal_cannot_create_or_submit_projects` |
| 16 | `GET` | `/api/projects/{id}` | ✅ Yes | All Authenticated | Role-Scoped | Tenant boundary enforced | `test_authorization_boundaries_cross_scope` |
| 17 | `PUT` | `/api/projects/{id}` | ✅ Yes | `HOS`, `SUPER_ADMIN` | Own Project | Blocked if submitted or terminal rejected | `test_rejected_project_is_strictly_terminal` |
| 18 | `POST` | `/api/projects/{id}/submit` | ✅ Yes | `HOS` | Own Project | `require_roles(HOS)` | `test_principal_cannot_create_or_submit_projects` |
| 19 | `POST` | `/api/projects/{id}/principal-review` | ✅ Yes | `PRINCIPAL` | Own Inst | `require_roles(PRINCIPAL)`; REJECT blocked (403); Directive A5 view-only (403) | `test_directive_a5_unconditionally_denies_principal_state_changes_with_both_require_approval_settings` |
| 20 | `POST` | `/api/projects/{id}/progress` | ✅ Yes | `HOS`, `SUPER_ADMIN` | Own Project | `require_roles(HOS, SUPER_ADMIN)` | `test_invalid_lifecycle_transitions` |
| 21 | `GET` | `/api/projects/{id}/progress/{update_id}/attachment` | ✅ Yes | All Authenticated | Role-Scoped | Scoped private attachment serving | `test_private_attachment_protection_and_scope_guards` |
| 22 | `GET` | `/api/projects/{id}/public` | ❌ No | Public | Approved Projects | Status-gated: 404 for unapproved; PII redacted | `test_unapproved_projects_hidden_from_public_endpoints`, `test_public_project_view_strictly_omits_sensitive_pii` |
| 23 | `GET` | `/api/validators/my-projects` | ✅ Yes | `VALIDATOR` | Assigned Only | `require_roles([VALIDATOR])` | `test_validator_authentication_and_rbac` |
| 24 | `POST` | `/api/validators/projects/{id}/review` | ✅ Yes | `VALIDATOR` | Assigned Only | Three-way decision; remarks mandatory | `test_validator_reject_is_terminal` |
| 25 | `POST` | `/api/validators/admin/assign` | ✅ Yes | `SUPER_ADMIN`, `ADMIN` | Statewide | Manual validator allocation | `test_admin_manual_assignment_and_reassignment` |
| 26 | `PUT` | `/api/validators/admin/{id}/zones` | ✅ Yes | `SUPER_ADMIN`, `ADMIN` | Statewide | Maps validator to competition zones | `test_validator_multizone_mapping` |
| 27 | `GET` | `/api/validators/projects/{id}/assignment-history` | ✅ Yes | Role-Scoped | Assigned/Own | Review audit history; view-only | `test_validator_authentication_and_rbac` |
| 28 | `POST` | `/api/evaluations/assignments` | ✅ Yes | `SUPER_ADMIN`, `ADMIN`, `STATE_DIRECTOR`, `ZONAL_PRINCIPAL` | Zone-Scoped | Zonal Principal restricted to assigned zone | `test_jury_cross_evaluation_isolation` |
| 29 | `GET` | `/api/evaluations/{id}` | ✅ Yes | `JURY` | Assigned Only | Scoring pad for assigned juror; blind scoring | `test_jury_cross_evaluation_isolation` |
| 30 | `POST` | `/api/evaluations/{id}/draft` | ✅ Yes | `JURY` | Assigned Only | Saves draft marks on 110-point rubric | `test_8_criterion_110_mark_rubric_and_draft_saving` |
| 31 | `POST` | `/api/evaluations/{id}/submit` | ✅ Yes | `JURY` | Assigned Only | Locks scorecard immutably | `test_evaluation_submission_and_immutable_locking` |
| 32 | `POST` | `/api/evaluations/corrections` | ✅ Yes | `SUPER_ADMIN`, `STATE_DIRECTOR` | Statewide | Two-person rule score correction (FRS §11.3) | `test_audited_score_correction_workflow` |
| 33 | `POST` | `/api/evaluations/state-qualification` | ✅ Yes | `SUPER_ADMIN`, `ADMIN`, `STATE_DIRECTOR` | Statewide | State advancement qualification engine | `test_state_qualification_engine` |
| 34 | `POST` | `/api/events/register` | ✅ Yes | `HOS`, `SUPER_ADMIN` | Own Project | Zonal event registration; milestone checked | `test_zonal_eligibility_gating_prototype_milestone` |
| 35 | `POST` | `/api/events/registrations/{id}/check-in` | ✅ Yes | `SUPER_ADMIN`, `ADMIN`, `ZONAL_PRINCIPAL` | Zone-Scoped | Check-in & stall allocation in host zone | `test_zonal_hosting_principal_participant_management_and_checkin` |
| 36 | `POST` | `/api/certificates/issue` | ✅ Yes | `SUPER_ADMIN`, `ADMIN`, `STATE_DIRECTOR`, `PRINCIPAL` | Institution-Scoped | Principal scoped to own college | `test_role_based_certificate_authorization` |
| 37 | `POST` | `/api/certificates/{id}/revoke` | ✅ Yes | `SUPER_ADMIN`, `STATE_DIRECTOR` | Statewide | Audited certificate revocation | `test_certificate_revocation_with_audit` |
| 38 | `GET` | `/api/certificates/verify/{number}` | ❌ No | Public | Statewide | Public certificate verification | `test_public_certificate_verification` |
| 39 | `GET` | `/api/reports/statewide` | ✅ Yes | `SUPER_ADMIN`, `ADMIN`, `STATE_DIRECTOR` | Statewide | Statewide performance analytics | `test_state_director_read_only_and_co_signing_isolation` |
| 40 | `GET` | `/api/reports/zonal/{zone_id}` | ✅ Yes | `SUPER_ADMIN`, `ADMIN`, `STATE_DIRECTOR`, `ZONAL_PRINCIPAL` | Zone-Scoped | Zonal Principal scoped to assigned zone | `test_zonal_principal_cross_zone_isolation` |
| 41 | `GET` | `/api/reports/institutional/{inst_id}` | ✅ Yes | `SUPER_ADMIN`, `ADMIN`, `STATE_DIRECTOR`, `PRINCIPAL` | Inst-Scoped | Principal scoped to own college | `test_principal_cross_institution_review_denied` |
| 42 | `GET` | `/` | ❌ No | Public | N/A | Landing page | `test_nginx_tls_forwarded_proto_mapping` |
| 43 | `GET` | `/login` | ❌ No | Public | N/A | Interactive login portal | `test_unauthenticated_requests_return_401` |
| 44 | `POST` | `/login` | ❌ No | Public | N/A | Authenticates session; sets HTTP-only cookie | `test_inactive_user_strictly_forbidden` |
| 45 | `GET` | `/logout` | ❌ No | Public | N/A | Clears session cookie; redirects to `/login` | Manual / integration audit |
| 46 | `POST` | `/auth/logout` | ❌ No | Public | N/A | Clears session cookie; returns JSON success | Manual / integration audit |
| 47 | `GET` | `/dashboard` | ✅ Yes | All Authenticated | Role-Scoped | Interactive user dashboard | `test_role_scoped_dashboard_metrics` |
| 48 | `GET` | `/projects/create` | ✅ Yes | `HOS` | HoS Dept | Project draft authoring UI | `test_principal_cannot_create_or_submit_projects` |
| 49 | `GET` | `/dashboard/projects/{id}` | ✅ Yes | All Authenticated | Role-Scoped | Full project detail page | `test_authorization_boundaries_cross_scope` |
| 50 | `GET` | `/projects/{permanent_project_id}` | ❌ No | Public | Approved Projects | QR exhibition showcase page | `test_unapproved_projects_hidden_from_public_endpoints` |
| 51 | `GET` | `/showcase` | ❌ No | Public | Approved Projects | Exhibition catalog; unapproved hidden | `test_public_showcase_filtering_and_privacy` |
| 52 | `GET` | `/dashboard/validator/projects/{id}` | ✅ Yes | `VALIDATOR` | Assigned Only | Dedicated Validator review workpad | `test_validator_authentication_and_rbac` |
| 53 | `GET` | `/dashboard/evaluations/{id}` | ✅ Yes | `JURY` | Assigned Only | Dedicated Jury scoring workpad | `test_jury_cross_evaluation_isolation` |
| 54 | `GET` | `/admin/master` | ✅ Yes | `SUPER_ADMIN` | Statewide | Master administrative configuration UI (restricted strictly to Super Admin; Admin receives 403) | `test_admin_master_ui_route_restrictions` |
| 55 | `GET` | `/health` | ❌ No | Public | N/A | Health check endpoint | `test_nginx_tls_forwarded_proto_mapping` |

---

## 7. Multi-Tenant Scope & Resource Scoping Rules

```
+-----------------------------------------------------------------------------------+
| GLOBAL / STATEWIDE SCOPE: SUPER_ADMIN, ADMIN, STATE_DIRECTOR                       |
|   +-----------------------------------------------------------------------------+ |
|   | ZONE SCOPE: ZONAL_PRINCIPAL, JURY (strictly filtered by assigned zone_id)   | |
|   |   +-----------------------------------------------------------------------+ | |
|   |   | INSTITUTION SCOPE: PRINCIPAL (strictly filtered by institution_id)    | | |
|   |   |   +-----------------------------------------------------------------+ | | |
|   |   |   | DEPARTMENT SCOPE: HOS (institution_id + department_id)          | | | |
|   |   |   +-----------------------------------------------------------------+ | | |
|   |   +-----------------------------------------------------------------------+ | |
|   +-----------------------------------------------------------------------------+ |
+-----------------------------------------------------------------------------------+
| ASSIGNMENT SCOPE:                                                                 |
| - VALIDATOR: Strictly projects with active ProjectValidatorAssignment             |
| - JURY: Strictly projects with active JuryAssignment in authorized zone           |
+-----------------------------------------------------------------------------------+
```

---

## 8. Git Status, Alembic Invariant & Test Suite Verification

- **Actual Git Branch:** `master`
- **Actual HEAD Commit:** `b704077aa3e07c330a6204229cc3de5f80af849b`
- **Actual Alembic Current Revision:** `a3aaeb943dde (head)`
- **Actual Alembic Heads:** `a3aaeb943dde (head)`
- **Working Tree Reconciliation:** The working tree contains unstaged working copy modifications and untracked files; zero files are staged in the Git index; no commits or branch switches have been performed.
- **Git Diff Hygiene:** `git diff --check` passes with zero errors and zero whitespace warnings.
- **Test Suite Results:**
  - Total Tests: **191** (186 baseline + 5 dedicated master configuration enhancement tests)
  - Passed: **191**
  - Failures: **0**
  - Warnings: **1** (`StarletteDeprecationWarning` regarding httpx in testclient)
  - Pass Rate: **100.0%**

---

## 9. SUPER_ADMIN (Tier 1) vs. ADMIN (Tier 2) Authoritative Role Separation

Per `docs/POLY_TECHFEST_2026_27_Roles_Responsibilities_Authentication_Access_Control_Report_v1.2.md` Sections 2.5, 3.1, and 3.2, SUPER_ADMIN and ADMIN are strictly distinct architectural roles rather than generic administrators.

### 9.1 Comparative Responsibilities Matrix

| Dimension | SUPER_ADMIN (Tier 1 — Apex Governance) | ADMIN (Tier 2 — Competition Operations) |
|---|---|---|
| **Scope** | Global across all editions, 6 zones, polytechnics, accounts | Statewide across active competition edition |
| **Dashboard** | `admin/super_admin_dashboard.html` (Apex Governance, Editions, System Security, DEC-017 Approval, Audit) | `admin/admin_dashboard.html` (Validator Workforce, Jury Panels, Event Scheduling, Results Publication, Score Requests) |
| **Sidebar Heading** | "System Governance", "Apex Governance", "Global Master Data" | "Competition Operations", "Evaluation & Results", "Analytics & Compliance" |
| **Edition Lifecycle** | Initialize, activate, freeze, archive editions | View active edition only |
| **Account Management** | Provision, activate, suspend, reset ADMIN accounts | Provision, activate, suspend, reset VALIDATOR & JURY accounts |
| **ADMIN Account Protection** | Full management authority | **Strictly Prohibited:** cannot create, edit, suspend, or reset ADMIN/SUPER_ADMIN accounts (HTTP 403) |
| **Score Corrections (DEC-017)** | Review, approve or reject requests; cannot self-approve | Inspect locked scores, submit formal justified requests; cannot self-approve |
| **Emergency Overrides** | Audited technical data overrides (`/api/admin/emergency/project-state-override`) | **Strictly Prohibited** (HTTP 403) |
| **Audit Trails & Telemetry** | Full immutable audit trail (`/api/admin/audit-logs`) and security health (`/api/admin/security/health`) | **Strictly Prohibited** (HTTP 403) |
| **Results Publication** | System oversight | Publish finalized competition rankings & results |
| **Prohibited Actions** | Cannot validate projects, score exhibits, or unilaterally modify scores | Cannot manage Super Admin, alter global security, validate projects, score exhibits, or approve own score requests |

### 9.2 DEC-017 Two-Person Score Correction Workflow

```
+----------------------------------------------------------------------------------------------------+
| 1. ADMIN INSPECTS LOCKED SCORES -> Identifies clerical or tabulation error                          |
| 2. ADMIN SUBMITS FORMAL REQUEST -> POST /api/evaluations/corrections/requests                      |
|    - Payload: criterion_score_id, new_score, mandatory justification reason                        |
|    - Status: PENDING (Admin cannot self-approve -> HTTP 403 Forbidden)                             |
| 3. SUPER_ADMIN REVIEWS REQUEST -> POST /api/evaluations/corrections/requests/{id}/approve          |
|    - Verified under two-person separation: Submitter != Approver                                   |
|    - Self-approval attempt rejected with HTTP 400 Bad Request                                      |
|    - Immutable before/after audit log generated in audit_logs table                                |
+----------------------------------------------------------------------------------------------------+
```

### 9.3 Test Verification Suite

All 12 separation points mandated by the Authoritative Role Report are verified in [tests/test_admin_and_super_admin_role_separation.py](file:///d:/polyfest/tests/test_admin_and_super_admin_role_separation.py):
1. `test_super_admin_and_admin_different_dashboard_configurations` (PASSED)
2. `test_different_sidebar_navigation_and_quick_actions` (PASSED)
3. `test_super_admin_edition_and_global_config_access` (PASSED)
4. `test_super_admin_admin_account_management` (PASSED)
5. `test_admin_validator_and_jury_account_management` (PASSED)
6. `test_admin_validator_allocation_and_workload_management` (PASSED)
7. `test_admin_event_scheduling_and_results_publication` (PASSED)
8. `test_admin_score_correction_request_submission` (PASSED)
9. `test_super_admin_score_correction_approval` (PASSED)
10. `test_admin_denial_of_super_admin_operations` (PASSED)
11. `test_prevention_of_self_approval_and_unilateral_score_modification` (PASSED)
12. `test_preservation_of_other_role_permissions` (PASSED)

---

## 10. Super Admin Master Configuration: Season, College, District & Zonal Governance

### 10.1 Exclusive Governance & Strict Invariants

| Functional Module | Operations Supported | Governance Role | Invariant & Security Constraint | Implementation & Test Evidence |
|---|---|:---:|---|---|
| **1. Competition Seasons** | View, Create, Detail, Edit, Activate, Deactivate, Archive, Freeze | `SUPER_ADMIN` Exclusive | **Strict Invariant:** Precisely ONE season active at a time. Enforced via DB partial unique index `uq_single_active_edition` where `is_active = 1` and transactional deactivation logic. Activating archived seasons blocked. `ADMIN` denied (HTTP 403). | `test_season_complete_lifecycle_and_single_active_invariant` (PASSED) |
| **2. College Directory** | View, Add, Edit, Full Profile, Status Toggle, Safe Archival, Safe Delete | `SUPER_ADMIN` Exclusive | Unsafe delete with existing projects blocked (HTTP 400). Code uniqueness enforced. `ADMIN` denied (HTTP 403). | `test_institution_management_and_contacts` (PASSED) |
| **3. College Branches** | View under college, Add, Edit, Status Toggle, Safe Archival, Safe Delete | `SUPER_ADMIN` Exclusive | Duplicate branch code within the same college prohibited (HTTP 400). Unsafe delete with projects blocked (HTTP 400). `ADMIN` denied (HTTP 403). | `test_college_branches_management` (PASSED) |
| **4. Institution Contacts** | Edit Principal, Designation, Official Email, Phone, Campus Address | `SUPER_ADMIN` Exclusive | Protected from public exposure (excluded from public showcase endpoints). Audited in `audit_logs`. `ADMIN` denied (HTTP 403). | `test_institution_management_and_contacts` (PASSED) |
| **5. District Master** | View, Add, Edit, Status Toggle, Safe Delete | `SUPER_ADMIN` Exclusive | Official Andhra Pradesh districts catalog. Deletion of districts referenced by colleges blocked (HTTP 400). `ADMIN` denied (HTTP 403). | `test_districts_and_season_wise_zonal_mapping` (PASSED) |
| **6. Season-wise Zone Mapping** | 6-Zone allocation, Reassign Zone with Mandatory Audited Reason, Cross-Season Comparison | `SUPER_ADMIN` Exclusive | Every district maps 1-to-1 per season. Reassignment strictly requires justification reason (min 5 chars) recorded in `AuditLog`. Cross-season comparison endpoint. `ADMIN` denied (HTTP 403). | `test_districts_and_season_wise_zonal_mapping` (PASSED) |
| **7. Change History** | Dedicated Master Audit Log (`/api/admin/history`) | `SUPER_ADMIN` Exclusive | Immutable audit trail with before/after state captures for master tables (`editions`, `zones`, `districts`, `institutions`, `departments`). `ADMIN` denied (HTTP 403). | `test_master_configuration_audit_history_endpoint` (PASSED) |

