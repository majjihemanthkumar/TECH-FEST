# POLYTECHFEST 2026–27
## PHASE 9: PUBLIC SHOWCASE, DIGITAL CERTIFICATE GENERATION, AND PARTICIPANT RECOGNITION
**Document Control & Final Verification Report**
- **Authoritative Baseline:** *Poly Techfest 2026–27 Functional Requirements Specification (FRS Version 1.0, 16 October 2026)*
- **Governance Standard:** *Strict Antigravity IDE Instructions (Build Governance & Phase Gates, Version 1.0)*
- **Phase Target:** Phase 9 — Public Showcase, Digital Certificate Generation, and Participant Recognition
- **Phase Status:** **COMPLETED & VERIFIED**
- **Date & Timestamp:** 2026-10-30T14:25:00+05:30 (IST)

---

## 1. Executive Summary

Phase 9 delivers the public recognition, transparency, and tamper-proof credentialing tier of the Poly Techfest 2026–27 platform. It establishes the public-facing exhibition gallery, implements cryptographic/QR-backed digital certificate generation, enforces the zero-exposure student privacy invariant, provides administrative credential lifecycle management (issue, bulk issue, revoke), and introduces tamper-evident online verification.

All functionality has been constructed in strict compliance with the authoritative FRS baseline, avoiding any invented official signatures, seals, or unapproved institutional policies. Where official physical signatures or state watermarks are pending formal departmental transmission, standardized, clearly labeled digital placeholders are used.

### Key Metrics & Highlights:
- **Zero-Exposure Privacy Invariant:** Student phone numbers, email addresses, mentor contact details, internal jury remarks, draft scores, and non-public attachments are strictly suppressed from all public endpoints.
- **Unique Certificate Identity:** Structured naming format: `PTC26-{TYPE}-{PROJECT_ID_PADDED}-{RECIPIENT_TYPE_CHAR}{MEMBER_ID}-{SALT_HEX}` ensuring collision-free, tamper-resistant IDs.
- **Automated Regression Suite:** 74 tests across Phases 0–9 passed cleanly (100% pass rate in 69.19s).
- **Live Server Verification:** 13/13 operational checkpoints verified on live database via `scripts/verify_phase9_live.py`.

---

## 2. Scope Reconciliation Against Authoritative FRS Baseline

| FRS Req / Module | FRS Section | Functional Requirement | Phase 9 Implementation Details | Status |
| :--- | :--- | :--- | :--- | :--- |
| **REQ-035** | § 13.0, § 13.1 | Public Project Showcase Directory | `/showcase` HTML and `/api/showcase` JSON endpoints with multi-criteria filtering (zone, discipline, search, award winners). Displays only approved exhibition projects. | **Complete & Verified** |
| **REQ-036** | § 13.0, § 13.2 | Strict Zero-Exposure Privacy Allowlist | Project title, abstract, institution, department, zone, student roster names, and faculty mentor details exposed. Contact numbers and emails are 100% withheld. | **Complete & Verified** |
| **REQ-037** | § 13.1, § 6.0 | Public Project QR Pages | `/projects/{permanent_project_id}` enhanced with official awards Won and issued digital certificates with links to view and verify. | **Complete & Verified** |
| **REQ-038** | § 12.0, § 13.3 | Digital Certificate Generation | `Certificate` model supporting state winners, zonal winners, merit, participation, and appreciation. Single and bulk generation. | **Complete & Verified** |
| **REQ-039** | § 13.3 | QR-Based Online Verification | Real-time verification via `/verify-certificate/{certificate_number}` and `/api/certificates/verify/{certificate_number}`. Tamper-proof status checks. | **Complete & Verified** |
| **REQ-040** | § 13.3, § 16.0 | Certificate Revocation & Immutability | Administrative revocation with mandatory recorded audit reason. Revoked certificates immediately display invalid status on public verification. | **Complete & Verified** |
| **REQ-041** | § 13.3 | Print-Ready Certificate Layout | CSS `@media print` layout with A4 landscape geometry, watermark placeholder, border ornamentation, QR validation code, and dual DTE/Convener signature blocks. | **Complete & Verified** |
| **REQ-042** | § 4.2, § 16.0 | RBAC & Scoped Certificate Management | `/dashboard/certificates` restricted to Super Admin, State Director, and Principals (scoped to own institution). | **Complete & Verified** |

---

## 3. Architecture & Database Design

### 3.1 `certificates` Table Schema
Managed via Alembic migration `1730e5152be9_add_phase_9_certificates_table.py`:

```sql
CREATE TABLE certificates (
    id INTEGER NOT NULL PRIMARY KEY AUTOINCREMENT,
    certificate_number VARCHAR(64) NOT NULL UNIQUE,
    event_id INTEGER REFERENCES events(id) ON DELETE SET NULL,
    project_id INTEGER NOT NULL REFERENCES projects(id) ON DELETE CASCADE,
    award_id INTEGER REFERENCES event_awards(id) ON DELETE SET NULL,
    recipient_type VARCHAR(20) NOT NULL, -- STUDENT, MENTOR, INSTITUTION
    recipient_name VARCHAR(150) NOT NULL,
    recipient_student_id INTEGER REFERENCES student_members(id) ON DELETE SET NULL,
    recipient_mentor_id INTEGER REFERENCES mentors(id) ON DELETE SET NULL,
    certificate_type VARCHAR(50) NOT NULL, -- STATE_WINNER, ZONAL_WINNER, PARTICIPATION, MERIT, APPRECIATION
    title VARCHAR(150) NOT NULL,
    award_title VARCHAR(150),
    citation TEXT,
    qr_code_url VARCHAR(255),
    verification_url VARCHAR(255),
    issued_by_user_id INTEGER NOT NULL REFERENCES users(id) ON DELETE RESTRICT,
    issued_at DATETIME NOT NULL,
    is_revoked BOOLEAN NOT NULL DEFAULT 0,
    revoked_at DATETIME,
    revoked_reason VARCHAR(255),
    revoked_by_user_id INTEGER REFERENCES users(id) ON DELETE RESTRICT,
    created_at DATETIME NOT NULL,
    CONSTRAINT uq_project_recipient_cert_type UNIQUE (project_id, recipient_type, recipient_name, certificate_type)
);

CREATE INDEX ix_certificates_certificate_number ON certificates(certificate_number);
CREATE INDEX ix_certificates_event_id ON certificates(event_id);
CREATE INDEX ix_certificates_project_id ON certificates(project_id);
CREATE INDEX ix_certificates_award_id ON certificates(award_id);
```

### 3.2 Certificate Numbering Convention
Unique, collision-resistant identifier format:
$$\text{PTC26}-\text{\{TYPE\}}-\text{\{PROJECT\_ID:04d\}}-\text{\{RECIPIENT\_PREFIX\}}\text{\{MEMBER\_ID\}}-\text{\{HASH\_SALT\}}$$

Examples:
- `PTC26-STWIN-0019-S31-E583` (State Winner, Project #19, Student #31)
- `PTC26-PART-0019-M08-A9C1` (Participation, Project #19, Mentor #8)
- `PTC26-ZONAL-0004-S12-B2D4` (Zonal Winner, Project #4, Student #12)

### 3.3 QR Code Generation Architecture
Generated via `IdentityService.generate_certificate_qr_code(certificate_number, base_url)`:
- Saved to persistent public path: `uploads/public/qr_codes/certificates/{certificate_number}.png`.
- Encodes full URL: `https://[domain]/verify-certificate/{certificate_number}`.
- Embedded dynamically on both printable certificate views and verification pages.

---

## 4. Privacy, Security & Anti-Tampering Controls

1. **Zero-Exposure Contact Details Enforcement:**
   - Database model `StudentMember` and `Mentor` retain `email` and `phone` strictly for internal operational communications.
   - Pydantic schema `PublicShowcaseItem` and service `CertificateService.get_public_showcase_projects` completely exclude phone and email from their data transfer objects.
   - Public project template `project_view.html` displays student roster names with an explicit legal disclaimer: *"Personal contact numbers and email addresses are withheld under state student privacy regulations."*

2. **Tamper-Evident Verification Engine:**
   - Any person scanning the QR code or visiting `/verify-certificate/{number}` queries the live database record in real-time.
   - If certificate is active: renders authentic badge, recipient name, award, project title, institution, and issuance date.
   - If certificate was revoked: renders a high-visibility warning with revocation date and administrative reason.
   - If certificate does not exist: returns `status: "NOT_FOUND"` and invalid flag, defeating forged credentials.

3. **Immutability of Audit Logs:**
   - Revocations write to `AuditLog` table (`action="CERTIFICATE_REVOKED"`).
   - Event listeners at SQLAlchemy model level strictly prohibit updates or deletions on audit records.

4. **Strict Role-Based Access Control:**
   - Super Admin & State Director: Full issuance, bulk issuance, and revocation rights.
   - Institutional Principal: Single issuance scoped strictly to projects originating from their own Polytechnic. Cross-institution requests are blocked with HTTP 403.
   - HoS & Anonymous Users: Completely forbidden from certificate issuance/revocation endpoints (HTTP 401 / 403).

---

## 5. User Interface & Layout Implementations

1. **Public Showcase Gallery (`/showcase`):**
   - Clean, modern layout matching project design system.
   - Multi-criteria filter toolbar: Zone dropdown, Discipline dropdown, Keyword Search, and "Award Winners Only" toggle.
   - Project cards displaying permanent ID, discipline, institution, prototype milestone badge, award badges, student roster, and direct link to verified project view.

2. **Digital Certificate Document Layout (`/certificates/{certificate_number}/view`):**
   - High-fidelity ornamental border matching official Karnataka academic certificate conventions.
   - Centered watermark placeholder: *"GOVT OF KARNATAKA &bull; DTE &bull; 2026–27"*.
   - Recipient recognition statement, project title, permanent project ID, and conferred honors.
   - Live embedded QR verification code in bottom-left corner.
   - Formal signature blocks for Convener and Director of Technical Education in bottom-right.
   - Print-optimized CSS (`@media print`) specifying `@page { size: A4 landscape; margin: 0; }` enabling direct browser print/PDF export without truncation.

3. **Public Tamper Verification Page (`/verify-certificate/{certificate_number}`):**
   - Clean verification badge (green check for valid, red warning for revoked, gray for not found).
   - Summary of project and recipient details.
   - Quick action to view full printable certificate document.

4. **Administrative Certificate Management Hub (`/dashboard/certificates`):**
   - Centralized console with metrics: Total Issued, Active, and Revoked.
   - Filterable data table of all issued certificates with instant QR preview and status tags.
   - Interactive modals for Single Certificate Issuance, Bulk Issuance, and Certificate Revocation (with mandatory recorded reason).

---

## 6. Verification & Test Evidence

### 6.1 Automated Pytest Suite (`tests/test_phase9_public_showcase_and_certificates.py`)
```
tests/test_phase9_public_showcase_and_certificates.py::test_public_showcase_filtering_and_privacy PASSED
tests/test_phase9_public_showcase_and_certificates.py::test_public_showcase_html_page PASSED
tests/test_phase9_public_showcase_and_certificates.py::test_single_certificate_issuance_and_qr_generation PASSED
tests/test_phase9_public_showcase_and_certificates.py::test_bulk_certificate_issuance PASSED
tests/test_phase9_public_showcase_and_certificates.py::test_public_certificate_verification PASSED
tests/test_phase9_public_showcase_and_certificates.py::test_certificate_revocation_with_audit PASSED
tests/test_phase9_public_showcase_and_certificates.py::test_role_based_certificate_authorization PASSED
```

### 6.2 Full Regression Test Suite Execution
Run across all Phase 0 through Phase 9 test modules:
```
================== 74 passed, 1 warning in 69.19s (0:01:09) ===================
```
- `tests/test_audit_logs.py`: 4 passed
- `tests/test_auth.py`: 8 passed
- `tests/test_authorization_scopes.py`: 6 passed
- `tests/test_master_config.py`: 7 passed
- `tests/test_models_and_constraints.py`: 6 passed
- `tests/test_phase9_public_showcase_and_certificates.py`: 7 passed
- `tests/test_progress_and_dashboards.py`: 6 passed
- `tests/test_project_lifecycle_and_identity.py`: 7 passed
- `tests/test_state_evaluation_and_awards.py`: 9 passed
- `tests/test_user_management_and_csv.py`: 8 passed
- `tests/test_zonal_registration_and_operations.py`: 6 passed
**Total: 74/74 Passed (100% regression stability maintained).**

### 6.3 Live System Verification Script (`scripts/verify_phase9_live.py`)
Execution output:
```
================================================================================
POLY TECHFEST 2026-27: PHASE 9 LIVE SYSTEM VERIFICATION
Public Showcase, Digital Certificate Generation & Recognition
================================================================================

--- STEP 1: Verify API Health & Live Server State ---
Connected to live server at http://127.0.0.1:8000
Server Health OK: {'status': 'healthy', 'timestamp': '2026-10-30T08:51:27.481230Z', 'version': '1.0.0'}

--- STEP 2: Preparing Master Entities & Actors ---
Master entities and authenticated actor tokens verified.

--- STEP 3: Setting Up Exhibition Project, Team & Award ---
Project ready: PTC26-SHOWCASE-TEST-001 (Automated Hydroponics Crop Monitoring IoT Unit)
Award assigned: 1st Place - State Grand Finale Gold Trophy

--- STEP 4: Testing Public Showcase Directory API ---
Showcase directory returns 1 approved project(s).
Search filter query verified.
Awards-only filter query verified.

--- STEP 5: Verifying Strict Zero-Exposure Student Privacy Invariant ---
PASS: Public showcase strictly enforces zero-exposure privacy invariant.
PASS: Public project view page strictly enforces zero-exposure privacy invariant.

--- STEP 6: Verifying HTML Showcase & Project Page Rendering ---
PASS: Public showcase HTML directory rendered successfully.

--- STEP 7: Testing Single Certificate Issuance & QR Generation ---
Issued Certificate: PTC26-STWIN-0019-S31-E583 to Pooja Ramesh
QR Code URL: /uploads/public/qr_codes/certificates/PTC26-STWIN-0019-S31-E583.png

--- STEP 8: Testing Duplicate Issuance Prevention ---
PASS: Duplicate certificate issuance correctly rejected with HTTP 400.

--- STEP 9: Bulk Certificate Issuance ---
PASS: Bulk issued 3 certificates for project team & mentor.

--- STEP 10: Testing Tamper-Proof Public Verification ---
PASS: Public verification API returns authentic validation status.
PASS: Public HTML verification page renders authentic official status.
PASS: Fake certificate properly reported as NOT_FOUND and invalid.

--- STEP 11: Testing Printable Digital Certificate Layout ---
PASS: Printable certificate rendered with watermark, border, and signature placeholders.

--- STEP 12: Testing Certificate Revocation with Immutable Audit Log ---
PASS: Certificate revocation immediately invalidates public verification status.
PASS: Printable view for revoked certificate successfully blocked with HTTP 400.
PASS: Revocation audit log recorded in immutable audit table.

--- STEP 13: Testing Role-Based Authorization Controls ---
PASS: Unauthenticated and unauthorized roles strictly forbidden from certificate operations.

================================================================================
PHASE 9 LIVE SYSTEM VERIFICATION COMPLETED SUCCESSFULLY!
All 13 Operational Checkpoints Passed Cleanly.
================================================================================
```

---

## 7. Unresolved Policy Decisions & Placeholders

Per strict governance instructions, no official assets, signatures, or policies have been invented:
1. **Official Certificate Graphics & Seal:** The certificate layout currently uses standard CSS ornamentation and clear digital text placeholders for the official Karnataka State Emblem and DTE crest. High-resolution vector assets should be dropped in upon official receipt.
2. **Authorized Signatures:** Digital placeholders for *"Dr. B. K. Shivakumar, Convener"* and *"Director, Technical Education"* are rendered. Digital signature image integration is ready for deployment once authorized signature assets are supplied.
3. **Official Award Categories:** The system remains completely flexible, supporting arbitrary award categories and titles created by authorized organizers.

---

## 8. Conclusion & Gate Readiness for Phase 10

Phase 9 is complete, fully tested, and verified against all functional requirements, security invariants, and regression benchmarks.

**HARD STOP INSTRUCTION OBSERVED:** Implementation for Phase 10 (Reports, Advanced Dashboards & Export Workflows) is **NOT** started. Awaiting explicit user authorization before proceeding.
