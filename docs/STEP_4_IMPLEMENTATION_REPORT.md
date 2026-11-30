# POLYTECHFEST 2026-27: Step 4 Implementation Report
**Zonal Logistics, Jury Scoring, and Security Hardening**

**Date:** October 31, 2026  
**State Context:** Andhra Pradesh State Polytechnics  
**Status:** Complete — 100% Tests Passing (138/138)  
**Governance Scope:** Implemented within documented Step 4 scope while strictly preserving completed Step 2 and Step 3 functionality, database migrations, RBAC boundaries, and pending governance decisions (`DEC-023`, `DEC-026`, `DEC-027`).

---

## 1. Executive Summary & Phase Plan Alignment

In accordance with the official **POLYTECHFEST Phase Plan** and architectural roadmaps (`docs/POLY_TECHFEST_2026_27_Roles_Responsibilities_Authentication_Access_Control_Report_v1.2.md` §12, §2.2, §7.4, §7.5, §9.3, §9.4; `docs/FRS_ANALYSIS_REPORT_POLY_TECHFEST_2026.md` FIND-008, FIND-009, FIND-011, DEC-016, DEC-017, DEC-018), **Step 4** establishes complete zonal logistics, tamper-proof jury scoring with conflict-of-interest gating, two-person score correction audit trails, and public endpoint anti-scraping rate limiting.

### Official Scope Delivered:
1. **Admin-Managed Jury Account Provisioning & Zone Scoping (FIND-008, DEC-016):**
   - Implemented `JuryZone` model and `jury_zones` database table mapping Jury Members strictly to competition zones.
   - Prevented cross-zone jury assignment (`CROSS_ZONE_ASSIGNMENT_PROHIBITED`) and cross-zone evaluation pad access (`CROSS_ZONE_EVALUATION_PROHIBITED`).
   - Supported temporary floating jury allocations with expiration timestamps and administrative audit trails.
2. **Pre-Evaluation Conflict of Interest Gating & Score Locking (DEC-016):**
   - Automatically flagged and blocked evaluation pad access (`HTTP 403 Forbidden`) whenever a conflict of interest is declared or exists between the jury member's institution and the project's institution.
   - Enforced the standard 8-criterion 110-point scoring rubric with hard bounds.
   - Enforced immediate, immutable post-submission score locking (`is_locked = True`, `is_draft = False`), completely rejecting further edits through standard submission endpoints.
3. **Audited Two-Person Score Correction Workflow (FIND-009, DEC-017):**
   - Established dual-control score correction (`requested_by_user_id` and `approved_by_user_id`) restricted to Super Admin, Admin, and State Director.
   - Maintained immutable audit logs (`audit_logs` and `score_corrections`) recording pre-correction scores, post-correction scores, authorization rationale, and IP address.
   - Automatically recalculated raw totals, event rankings, and state qualification standings upon score correction.
4. **Public QR Endpoint Anti-Scraping & IP-Based Rate Limiting (FIND-011, DEC-018):**
   - Implemented IP-based sliding window rate limiter (60 requests/minute per client IP) on `/api/public/projects/{permanent_project_id}`, `/api/certificates/verify/{certificate_number}`, and public showcase endpoints.
   - Enforced HTTP 429 Too Many Requests with compliant `Retry-After: 60` response header.
   - Verified zero PII leakage: student phone numbers, email addresses, login passwords, mentor contacts, and validator internal notes are completely excluded from public projection schemas.

---

## 2. Database Architecture & Alembic Migrations

### 2.1 Model Definition: `JuryZone`
Added to [app/models/evaluation.py](file:///d:/polyfest/app/models/evaluation.py):
- `id` (Integer, Primary Key)
- `user_id` (ForeignKey to `users.id`, ondelete="CASCADE", Indexed)
- `zone_id` (ForeignKey to `zones.id`, ondelete="CASCADE", Indexed)
- `is_temporary_floating` (Boolean, default=False)
- `authorized_by_admin_id` (ForeignKey to `users.id`, ondelete="SET NULL", nullable=True)
- `expires_at` (DateTime, nullable=True)
- `created_at` (DateTime, default=UTC)
- `UniqueConstraint("user_id", "zone_id", name="uq_jury_zone")`

### 2.2 Relationship Links
- [app/models/user.py](file:///d:/polyfest/app/models/user.py): Added `jury_zone_mappings` relationship to `User`.
- [app/models/geography.py](file:///d:/polyfest/app/models/geography.py): Added `jury_zone_mappings` relationship to `Zone`.
- [app/models/__init__.py](file:///d:/polyfest/app/models/__init__.py): Registered and exported `JuryZone`.

### 2.3 Idempotent Alembic Migration
- **Migration ID:** `e4b891a27d11` ([alembic/versions/e4b891a27d11_add_step4_jury_zones_table.py](file:///d:/polyfest/alembic/versions/e4b891a27d11_add_step4_jury_zones_table.py))
- **Revises:** `2eb09d98cb9e` (Step 3 head)
- **Status:** Applied and stamped at current database head (`e4b891a27d11 (head)`).

---

## 3. API Surface & Authorization Boundaries

### 3.1 Zonal Logistics & Jury Mapping Endpoints
| HTTP Method | Route | RBAC Guard | Description |
|---|---|---|---|
| `POST` | `/api/evaluations/jury-zones` | `SUPER_ADMIN`, `ADMIN` | Allocates a Jury Member to a Competition Zone (`JuryZoneCreate` -> `JuryZoneResponse`). Rejects duplicates with 400. |
| `GET` | `/api/evaluations/jury-zones` | `SUPER_ADMIN`, `ADMIN`, `STATE_DIRECTOR`, `ZONAL_PRINCIPAL` | Lists jury-to-zone allocations with optional filtering by `user_id` or `zone_id`. |
| `DELETE` | `/api/evaluations/jury-zones/{mapping_id}` | `SUPER_ADMIN`, `ADMIN` | Revokes jury zone allocation and records audit trail. |

### 3.2 Score Correction & Audit Retrieval Endpoints
| HTTP Method | Route | RBAC Guard | Description |
|---|---|---|---|
| `POST` | `/api/evaluations/corrections` | `SUPER_ADMIN`, `ADMIN`, `STATE_DIRECTOR` | Submits audited two-person score correction, updates score invariant, and recalculates rankings. |
| `GET` | `/api/evaluations/corrections` | `SUPER_ADMIN`, `ADMIN`, `STATE_DIRECTOR` | Retrieves score corrections with optional filtering by `evaluation_id` or `project_id`. |

### 3.3 Public Anti-Scraping Endpoints (DEC-018)
| HTTP Method | Route | Rate Limit | Protection Mechanism |
|---|---|---|---|
| `GET` | `/api/public/projects/{permanent_project_id}` | 60 req / min / IP | In-memory sliding-window IP rate limiter; returns HTTP 429 with `Retry-After: 60`. Public projection excludes all student/mentor PII. |
| `GET` | `/api/certificates/verify/{certificate_number}` | 60 req / min / IP | Sliding-window IP rate limiter; returns public verification record. |

---

## 4. Test Verification & Results

A dedicated Step 4 test suite was created in [tests/test_step4_zonal_logistics_and_jury_scoring.py](file:///d:/polyfest/tests/test_step4_zonal_logistics_and_jury_scoring.py), covering:
1. `test_jury_zone_allocation_rbac_and_lifecycle`: Verifies Super Admin / Admin allocation, non-admin 403 rejection, duplicate 400 rejection, and clean deallocation.
2. `test_cross_zone_assignment_and_evaluation_prohibited`: Verifies cross-zone assignment raises `CROSS_ZONE_ASSIGNMENT_PROHIBITED` (403), cross-zone pad access raises `CROSS_ZONE_EVALUATION_PROHIBITED` (403), and intra-zone operations succeed (201, 200).
3. `test_conflict_of_interest_evaluation_gating`: Verifies institutional and declared conflicts block evaluation pad access and draft saves with HTTP 403.
4. `test_rubric_scoring_and_immutable_post_submission_locking`: Verifies 8-criterion 110-point bounds, post-submission lock (`is_locked=True`), and rejection of post-submission modifications (400).
5. `test_audited_two_person_score_correction_workflow`: Verifies two-person dual control (`requested_by_user_id != approved_by_user_id`), score correction audit log creation, ranking recalculation, and GET endpoint retrieval.
6. `test_public_qr_rate_limiting_and_zero_pii_leak`: Verifies sliding-window rate limit (60 requests return 200, 61st returns 429 with `Retry-After`), and guarantees zero student/mentor PII in public payloads.

---

## 5. Changed Files Index

| File Path | Description of Changes |
|---|---|
| [app/models/evaluation.py](file:///d:/polyfest/app/models/evaluation.py) | Added `JuryZone` model with table `jury_zones` and relational foreign keys. |
| [app/models/user.py](file:///d:/polyfest/app/models/user.py) | Added `jury_zone_mappings` relationship to `User`. |
| [app/models/geography.py](file:///d:/polyfest/app/models/geography.py) | Added `jury_zone_mappings` relationship to `Zone`. |
| [app/models/__init__.py](file:///d:/polyfest/app/models/__init__.py) | Exported `JuryZone` in `__all__`. |
| [app/schemas/master.py](file:///d:/polyfest/app/schemas/master.py) | Added `JuryZoneCreate` and `JuryZoneResponse` schemas; added `requested_by_user_id` to `ScoreCorrectionCreate`. |
| [app/core/rate_limiter.py](file:///d:/polyfest/app/core/rate_limiter.py) | Added IP-based public sliding-window rate limiter (60 req/min) with `reset_rate_limits()` helper. |
| [app/services/evaluation_service.py](file:///d:/polyfest/app/services/evaluation_service.py) | Implemented `allocate_jury_to_zone`, `list_jury_zones`, `remove_jury_from_zone`, `is_jury_authorized_for_zone`, `list_score_corrections`, zonal isolation guards, and conflict-of-interest gating. |
| [app/api/evaluations.py](file:///d:/polyfest/app/api/evaluations.py) | Added `/jury-zones` (POST/GET/DELETE) and `/corrections` (POST/GET) endpoints with proper route precedence. |
| [app/api/projects.py](file:///d:/polyfest/app/api/projects.py) | Enforced anti-scraping IP rate limiter on public project verification endpoint. |
| [app/api/certificates.py](file:///d:/polyfest/app/api/certificates.py) | Enforced anti-scraping IP rate limiter on public certificate verification and showcase endpoints. |
| [alembic/versions/e4b891a27d11_add_step4_jury_zones_table.py](file:///d:/polyfest/alembic/versions/e4b891a27d11_add_step4_jury_zones_table.py) | Idempotent Alembic migration creating `jury_zones` table with indexes and unique constraints. |
| [tests/test_step4_zonal_logistics_and_jury_scoring.py](file:///d:/polyfest/tests/test_step4_zonal_logistics_and_jury_scoring.py) | Dedicated comprehensive test suite verifying Step 4 requirements. |

---

## 6. Pending Governance Decisions Maintained
Per prompt instructions, technical progression has maintained all pending governance decision labels:
- **`DEC-023`**: Offline Emergency Scoring Protocol (Pending State Director sign-off).
- **`DEC-026`**: State Grand Finale Physical Hardware Safety Compliance Threshold (Pending State Director sign-off).
- **`DEC-027`**: AI/ML Project Code Plagiarism Scanning & Threshold Policy (Pending State Director sign-off).
- **`DEC-016`**: Conflict of interest policy (implemented with strict technical controls; pending final governance ratification).
- **`DEC-017`**: Two-person score correction Dual Control (implemented with strict technical controls; pending final governance ratification).
- **`DEC-018`**: Public QR rate limiting and anti-scraping policy (implemented at 60 req/min; pending final governance ratification).
