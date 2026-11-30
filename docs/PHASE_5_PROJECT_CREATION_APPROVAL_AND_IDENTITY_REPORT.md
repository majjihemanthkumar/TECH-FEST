# Phase 5 — Project Creation, Approval and Identity Completion Report
**Poly Techfest 2026–27 Web Application**  
**Department of Technical Education, Government of Karnataka**  
**Document Reference:** `docs/PHASE_5_PROJECT_CREATION_APPROVAL_AND_IDENTITY_REPORT.md`  
**Execution Timestamp:** 2026-10-29T20:55:00+05:30 (IST)  
**Status:** Completed, Verified, and Ready for Review

---

## 1. Executive Summary

Phase 5 implements the foundational project lifecycle, governance approval gate, and official identity generation subsystem for the **Poly Techfest 2026–27** web application in `D:\polyfest`. 

Building directly upon the data model and security foundation (Phase 3) and the master administrative configuration (Phase 4), Phase 5 delivers:
1. **Head of Section (HoS) Project Creation & Editing:** Full compliance with mandatory FRS fields (`title`, `problem_statement`, `proposed_solution`, `objectives`, `abstract`, `discipline`, declaration).
2. **Strict Team Composition Bounds:** Enforced at schema and service layers to permit strictly **3 to 5 student members** and **exactly one faculty mentor**.
3. **Inviolable Zero Student Accounts Invariant:** Students are registered strictly as team roster records without login credentials, user accounts, or authentication privileges.
4. **Mandatory Principal Approval Gate (Decision DEC-01):** Projects submitted by the HoS transition to `Under Review` awaiting institutional review by the Polytechnic Principal. The Principal can either approve the project or return it for correction with mandatory recorded remarks.
5. **Permanent Project ID Generation (`26-PTC-[ZONECODE]-[SEQUENCE]`):** Automatic derivation of the hosting zone code with sequential numbering and concurrency protection.
6. **QR Code Generation:** Dynamic generation of high-contrast PNG QR codes at `uploads/public/qr_codes/{permanent_project_id}.png` linking directly to public verification pages.
7. **Public Verification & Strict Privacy Allowlist:** Unauthenticated public verification endpoint and web page exposing only public metadata and participant names; strictly withholding student/mentor phone numbers, email IDs, internal remarks, and draft state.
8. **Server-Side Scope & Authorization Checks:** Multi-tenant boundaries preventing cross-polytechnic or cross-departmental access across all project endpoints.
9. **Immutable Audit Event Logging:** Every lifecycle action (`PROJECT_CREATED`, `PROJECT_UPDATED`, `PROJECT_SUBMITTED`, `PROJECT_APPROVED_BY_PRINCIPAL`, `PROJECT_RETURNED_FOR_CORRECTION`) is logged with user attribution and tamper protection.
10. **Comprehensive Automated Verification:** 100% test pass rate across **46 automated test cases** (7 new Phase 5 lifecycle tests + 39 existing regression tests) executing in 38.94 seconds.

---

## 2. Requirements Traceability Matrix (Phase 5 Scope)

| Req ID | FRS Section | Functional Module | Requirement Description | Implementation Status | Verification Evidence |
| :--- | :--- | :--- | :--- | :--- | :--- |
| **REQ-010** | § 5.1, § 5.2 | Project Lifecycle | HoS draft creation, editing, and submission restricted to assigned institution and department. | **Fully Implemented** | `app/api/projects.py`, `test_hos_create_draft_project_valid` |
| **REQ-011** | § 5.2 | Project Lifecycle | Strict team composition: min 3, max 5 students; exactly 1 faculty mentor. | **Fully Implemented** | `app/schemas/project.py`, `test_team_composition_bounds` |
| **REQ-012** | § 5.2 | Project Lifecycle | Mandatory core fields: Title, Problem, Solution, Objectives, Abstract, Discipline, Declaration. | **Fully Implemented** | `ProjectCreate` schema & service validation |
| **REQ-013** | § 5.1, § 6.0 | Identity & QR | Permanent, unique Project ID in `26-PTC-[ZONECODE]-[SEQUENCE]` format and QR code generation. | **Fully Implemented** | `app/services/identity_service.py`, `test_hos_submission_and_principal_approval_workflow` |
| **REQ-014** | § 5.1, Brief § 4.D | Approval Gate | Mandatory Principal approval gate before development (Decision Register DEC-01). | **Fully Implemented** | `ProjectService.principal_review`, `test_hos_submission_and_principal_approval_workflow` |
| **REQ-015** | § 5.3 | Correction Loop | Principal return for correction with mandatory recorded remarks; HoS edit and resubmission loop. | **Fully Implemented** | `test_principal_return_for_correction_and_resubmission` |
| **REQ-035** | § 13.0 | Public & Privacy | Unauthenticated public project page and API accessible via QR code URL. | **Fully Implemented** | `GET /api/public/projects/{id}`, `GET /projects/{id}` |
| **REQ-036** | § 13.0 | Public & Privacy | Strict zero-exposure policy: never expose student/mentor phone numbers, email IDs, or internal remarks. | **Fully Implemented** | `PublicProjectResponse` allowlist, `test_public_project_privacy_allowlist` |
| **REQ-039** | § 16.0 | Audit Trail | Immutable audit trail for all project creation, editing, submission, approval, and return actions. | **Fully Implemented** | `AuditLog` records and database listeners |

---

## 3. Architecture & Implementation Details

### 3.1 Data Flow & State Machine

```mermaid
stateDiagram-v2
    [*] --> Draft: HoS Creates Draft (3-5 Students, 1 Mentor)
    Draft --> Draft: HoS Edits Draft Fields
    Draft --> Under_Review: HoS Submits Proposal
    
    Under_Review --> Returned_for_Correction: Principal Returns (Mandatory Remarks)
    Returned_for_Correction --> Under_Review: HoS Edits & Resubmits Proposal
    
    Under_Review --> Approved_for_Development: Principal Approves (DEC-01 Gate)
    note right of Approved_for_Development
        Identity Service Generates:
        1. Permanent ID: 26-PTC-[ZONE]-[SEQ]
        2. Dynamic QR Code PNG
    end note
    
    Approved_for_Development --> [*]: Ready for Phase 6 Progress Tracking
```

### 3.2 Permanent Project ID Generation (`IdentityService`)
- **Format Specification:** `26-PTC-[ZONECODE]-[SEQUENCE]`
  - `26`: Academic year identifier (2026–27).
  - `PTC`: Poly Techfest competition code.
  - `[ZONECODE]`: Two-letter zonal code derived from the institution's mapped district (`BC`, `BN`, `BS`, `MY`, `NZ`, `CZ`).
  - `[SEQUENCE]`: Three-digit zero-padded sequential integer per edition and zone (`001`, `002`, `003`...).
- **Concurrency & Collision Protection:**
  - Sequential numbers are computed across existing IDs in the active edition matching the zone prefix `26-PTC-[ZONECODE]-%`.
  - Backed by the database-level unique constraint on `projects.permanent_project_id`.

### 3.3 Dynamic QR Code Generation
- **Target URL:** Links to the public verification route `/projects/{permanent_project_id}`.
- **Physical Storage:** Saved at `uploads/public/qr_codes/{permanent_project_id}.png`.
- **Image Specifications:** High-contrast monochrome PNG, box size 8, border 2, Error Correction Level M.
- **Web Delivery:** Served statically through FastAPI mounted route `/uploads/public/qr_codes/...`.

### 3.4 Strict Privacy Allowlist Implementation

To protect polytechnic students and faculty from unsolicited contact or data scraping, public verification endpoints apply a strict allowlist:

| Field Name | Public Verification API / Web Page | Authenticated Institutional / HoS View |
| :--- | :--- | :--- |
| **Permanent Project ID** | Exposed (`26-PTC-BC-001`) | Exposed |
| **Project Title & Abstract** | Exposed | Exposed |
| **Engineering Discipline** | Exposed | Exposed |
| **Lifecycle Status** | Exposed (`Approved for Development`) | Exposed |
| **Institution & Department** | Exposed (Name & Code) | Exposed |
| **Zone Code & Name** | Exposed | Exposed |
| **Student Member Names** | **Exposed (Full Name Only)** | Exposed |
| **Student Enrollment Numbers**| **STRICTLY WITHHELD (None)** | Exposed |
| **Student Email Addresses** | **STRICTLY WITHHELD (None)** | Exposed |
| **Student Phone Numbers** | **STRICTLY WITHHELD (None)** | Exposed |
| **Mentor Full Name** | **Exposed (Full Name Only)** | Exposed |
| **Mentor Email Address** | **STRICTLY WITHHELD (None)** | Exposed |
| **Mentor Phone Number** | **STRICTLY WITHHELD (None)** | Exposed |
| **Principal Internal Remarks**| **STRICTLY WITHHELD (None)** | Exposed |
| **Draft / Under Review Data**| **STRICTLY BLOCKED (404 Not Found)**| Exposed (within tenant) |

---

## 4. Automated Test Results

The test suite was executed via `pytest -v` within the isolated virtual environment (`.venv\Scripts\pytest -v`).

### Test Execution Summary
- **Total Test Cases:** 46
- **Passing Test Cases:** 46 (100%)
- **Failing Test Cases:** 0
- **Execution Duration:** 38.94 seconds

### Phase 5 Lifecycle Test Suite Breakdown (`tests/test_project_lifecycle_and_identity.py`)

| Test Function | Verification Scope | Result |
| :--- | :--- | :--- |
| `test_hos_create_draft_project_valid` | HoS creates draft with 3 students, 1 mentor, mandatory fields, status `Draft`. | **PASSED** |
| `test_team_composition_bounds` | Rejection of 2 students (< 3), 6 students (> 5), and missing mentor. | **PASSED** |
| `test_zero_student_accounts_invariant` | Verifies students exist only as roster rows; zero user accounts created. | **PASSED** |
| `test_hos_submission_and_principal_approval_workflow` | Draft &rarr; Submit &rarr; `Under Review` &rarr; Principal Approve &rarr; `26-PTC-BC-001` & QR generated. | **PASSED** |
| `test_principal_return_for_correction_and_resubmission` | Principal return requires remarks; HoS edits and resubmits back to review. | **PASSED** |
| `test_authorization_boundaries_cross_scope` | Cross-polytechnic and cross-department edits rejected with 403 Forbidden. | **PASSED** |
| `test_public_project_privacy_allowlist` | Unauthenticated public API & web page assert 0 contact details or remarks. | **PASSED** |

### Complete Test Suite Summary (Regression Suite)

| Module / Test File | Tests | Status |
| :--- | :--- | :--- |
| `tests/test_project_lifecycle_and_identity.py` | 7 | **ALL PASSED** |
| `tests/test_user_management_and_csv.py` | 8 | **ALL PASSED** |
| `tests/test_master_config.py` | 7 | **ALL PASSED** |
| `tests/test_models_and_constraints.py` | 6 | **ALL PASSED** |
| `tests/test_authorization_scopes.py` | 6 | **ALL PASSED** |
| `tests/test_auth.py` | 8 | **ALL PASSED** |
| `tests/test_audit_logs.py` | 4 | **ALL PASSED** |
| **Total Automated Suite** | **46** | **100% PASSED** |

---

## 5. Live Verification Evidence

End-to-end integration was validated against the live local development server (`http://127.0.0.1:8000`):
1. **Health Check:** `GET /health` returned `status: healthy`, `time_ist: 2026-10-29 20:54:24 IST`.
2. **Draft Creation:** `POST /api/projects` returned HTTP `201 Created` with `status: Draft`.
3. **HoS Submission:** `POST /api/projects/2/submit` returned HTTP `200 OK` with `status: Under Review` (mandatory Principal approval gate active).
4. **Principal Approval:** `POST /api/projects/2/principal-review` with `APPROVE` returned HTTP `200 OK` with `status: Approved for Development`, `permanent_project_id: 26-PTC-BC-002`, and `qr_code_url: /uploads/public/qr_codes/26-PTC-BC-002.png`.
5. **Physical QR Code:** File verified on disk at `uploads/public/qr_codes/26-PTC-BC-002.png`.
6. **Public API Verification:** `GET /api/public/projects/26-PTC-BC-002` returned HTTP `200 OK` without authentication; payload confirmed zero exposure of phone numbers or email addresses (`phone in response text: False`).
7. **Public Web Page:** `GET /projects/26-PTC-BC-002` returned HTTP `200 OK` rendering official verification seal, team roster names, and zero contact details.
8. **Dashboard Project Detail:** `GET /dashboard/projects/2` rendered complete project detail with status pipeline, QR code, and Principal approval history.
9. **Audit Trail:** Verified immutable log records: `PROJECT_CREATED` (Log 18), `PROJECT_SUBMITTED` (Log 19), `PROJECT_APPROVED_BY_PRINCIPAL` (Log 20).

---

## 6. Open Decision Register Status (Phase 5 Checkpoint)

| Decision ID | Topic | Phase 5 Status | Operational Notes |
| :--- | :--- | :--- | :--- |
| **DEC-01** | Principal Institutional Approval Gate | **Implemented & Verified** | Configured via `REQUIRE_PRINCIPAL_APPROVAL=True`. Identity and QR generation triggered upon Principal approval. |
| **DEC-03** | Zone Codes & Sequential Format | **Implemented & Verified** | Implemented using preliminary 6-zone codes (`BC`, `BN`, `BS`, `MY`, `NZ`, `CZ`) with sequential numbering. Official notification remains pending. |
| **DEC-08** | Public Privacy of Participant Names | **Implemented & Verified** | Student and mentor names displayed on public QR pages; all contact info, internal remarks, and private files strictly withheld. |

---

## 7. Mandatory Phase Gate Stop

> [!IMPORTANT]
> **Strict Lifecycle Instruction Compliance:**
> Phase 5 is complete, fully tested, and verified.
> In accordance with the project instructions, **work is stopped here**. 
> **Phase 6 — Progress Tracking and Dashboards** will not begin until explicit authorization is granted by the user.
