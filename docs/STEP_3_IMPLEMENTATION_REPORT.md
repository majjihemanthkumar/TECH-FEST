# Step 3 Implementation Report: Project Validation, Queue Routing & Versioning

**Project:** POLYTECHFEST (Poly Techfest 2026–27)  
**Phase:** Step 3 (Technical Validation Engine, Queue Routing, Multi-Version Snapshots, Review History Ledger & Atomic Claim Locking)  
**Baseline Reference:** Accepted Step 2.3 Baseline (`b704077aa3e07c330a6204229cc3de5f80af849b`)  
**Database Head Migration:** `2eb09d98cb9e_add_step3_project_validation_versioning_.py`  
**Test Suite Status:** **132 / 132 Tests Passed (100%)**

---

## 1. Executive Summary & Documented Scope

In accordance with official project documentation ([POLY_TECHFEST_2026_27_Roles_Responsibilities_Authentication_Access_Control_Report_v1.2.md](file:///d:/polyfest/docs/POLY_TECHFEST_2026_27_Roles_Responsibilities_Authentication_Access_Control_Report_v1.2.md) §12 and [FRS_ANALYSIS_REPORT_POLY_TECHFEST_2026.md](file:///d:/polyfest/docs/FRS_ANALYSIS_REPORT_POLY_TECHFEST_2026.md) §5, §6, §10), **Step 3** has been implemented directly from start to finish within its documented scope.

Step 3 operationalizes the Technical Validation Phase following Principal approval, introducing multi-version submission snapshots, an immutable review history ledger, atomic exclusive review claim locks, and validation SLA queue turnaround tracking.

### Core Capabilities Implemented

| Capability | Official Reference | Architecture & Implementation |
|---|---|---|
| **1. Multi-Version Project Snapshots** | FRS Analysis §6, §10; Report v1.2 §9.4.2 | `ProjectSubmissionVersion` table capturing complete proposal state (title, problem statement, solution, objectives, abstract, discipline, serialized JSON student roster, and serialized mentor data) on initial submission and every resubmission. |
| **2. Specialized Immutable Validation Ledger** | Report v1.2 §9.4.2, §12.3; FRS §5 | `ProjectValidationHistory` table recording sequential historical review trajectories (`review_cycle_number`, `validator_id`, `decision`, `remarks_text`, `decided_at`, `client_ip`, linked to `submission_version_id`). Zero overwriting of prior audit records. |
| **3. Atomic Exclusive Review Claim Locks** | FRS §6 (`FIND-024`, `DEC-026`); Report v1.2 §12.2 | 30-minute auto-releasing exclusive review lease on `ProjectValidatorAssignment` (`claimed_by_validator_id`, `claimed_at`, `lock_expires_at`). Blocks concurrent reviews with `HTTP 409 Conflict`. Renewable and manually releasable. Auto-released on decision. |
| **4. Validation SLA & Queue Turnaround Monitor** | FRS §6.5 (`FIND-025`, `DEC-023`); Report v1.2 §12.2 | Real-time queue health categorizing pending projects: **Fresh** (`<24h`), **Attention** (`24–48h`), and **Overdue** (`>48h` SLA breach). Exposed via `/api/validators/sla-metrics` and dashboard KPI badges. |
| **5. Resubmission Versioning & Route Preservation** | FRS §6.4; Stakeholder Directive A4 | On HoS resubmission after `RETURN_FOR_CORRECTION`, system creates Version $N+1$ snapshot, bypasses principal re-approval, resets review locks, and keeps proposal assigned to original Validator for cycle increment. |

---

## 2. Database Schema & Migration Details

### Alembic Migration: `2eb09d98cb9e`
- **File:** [2eb09d98cb9e_add_step3_project_validation_versioning_.py](file:///d:/polyfest/alembic/versions/2eb09d98cb9e_add_step3_project_validation_versioning_.py)
- **Down Revision:** `a3aaeb943dde`
- **Status:** Applied cleanly to SQLite database (`polyfest.db`) via `alembic upgrade head`.

### New & Modified Models

#### 1. `ProjectSubmissionVersion` ([app/models/project.py](file:///d:/polyfest/app/models/project.py#L154-L197))
```python
class ProjectSubmissionVersion(Base):
    __tablename__ = "project_submission_versions"
    id: Mapped[int] = mapped_column(primary_key=True, autoincrement=True)
    project_id: Mapped[int] = mapped_column(ForeignKey("projects.id", ondelete="CASCADE"), nullable=False, index=True)
    version_number: Mapped[int] = mapped_column(Integer, default=1, nullable=False)
    submitted_by_user_id: Mapped[int] = mapped_column(ForeignKey("users.id", ondelete="RESTRICT"), nullable=False)
    submitted_at: Mapped[datetime] = mapped_column(DateTime, default=lambda: datetime.now(timezone.utc), nullable=False)
    title: Mapped[str] = mapped_column(String(255), nullable=False)
    problem_statement: Mapped[str] = mapped_column(Text, nullable=False)
    proposed_solution: Mapped[str] = mapped_column(Text, nullable=False)
    objectives: Mapped[str] = mapped_column(Text, nullable=False)
    abstract: Mapped[str] = mapped_column(Text, nullable=False)
    discipline: Mapped[str] = mapped_column(String(100), nullable=False)
    students_snapshot: Mapped[str] = mapped_column(Text, nullable=False)  # Serialized JSON
    mentor_snapshot: Mapped[str | None] = mapped_column(Text, nullable=True)  # Serialized JSON
    submission_notes: Mapped[str | None] = mapped_column(Text, nullable=True)
    is_current: Mapped[bool] = mapped_column(Boolean, default=True, nullable=False)
    created_at: Mapped[datetime] = mapped_column(DateTime, default=lambda: datetime.now(timezone.utc), nullable=False)
    __table_args__ = (UniqueConstraint("project_id", "version_number", name="uq_project_submission_version"),)
```

#### 2. `ProjectValidationHistory` ([app/models/validator.py](file:///d:/polyfest/app/models/validator.py#L98-L130))
```python
class ProjectValidationHistory(Base):
    __tablename__ = "project_validation_history"
    id: Mapped[int] = mapped_column(primary_key=True, autoincrement=True)
    project_id: Mapped[int] = mapped_column(ForeignKey("projects.id", ondelete="CASCADE"), nullable=False, index=True)
    submission_version_id: Mapped[int | None] = mapped_column(ForeignKey("project_submission_versions.id", ondelete="SET NULL"), nullable=True, index=True)
    review_cycle_number: Mapped[int] = mapped_column(Integer, default=1, nullable=False)
    validator_id: Mapped[int] = mapped_column(ForeignKey("users.id", ondelete="RESTRICT"), nullable=False, index=True)
    decision: Mapped[str] = mapped_column(String(30), nullable=False)  # APPROVE, RETURN_FOR_CORRECTION, REJECT
    remarks_text: Mapped[str] = mapped_column(Text, nullable=False)
    decided_at: Mapped[datetime] = mapped_column(DateTime, default=lambda: datetime.now(timezone.utc), nullable=False)
    client_ip: Mapped[str | None] = mapped_column(String(50), nullable=True)
    created_at: Mapped[datetime] = mapped_column(DateTime, default=lambda: datetime.now(timezone.utc), nullable=False)
```

#### 3. Atomic Claim Locking Columns on `ProjectValidatorAssignment` ([app/models/validator.py](file:///d:/polyfest/app/models/validator.py#L58-L96))
- `claimed_by_validator_id`: FK to `users.id` (`fk_pva_claimed_by_validator`).
- `claimed_at`: UTC timestamp of lease acquisition.
- `lock_expires_at`: UTC timestamp when review claim expires.
- Helper methods: `is_locked(now)`, `is_locked_by_other(user_id, now)`.

---

## 3. Service Layer & API Endpoints

### Services Updated

1. **[app/services/project_service.py](file:///d:/polyfest/app/services/project_service.py)**:
   - `submit_project`: Generates immutable `ProjectSubmissionVersion` snapshot on initial submission ($v1$) and subsequent resubmissions ($v2, v3, \dots$).
   - On resubmission after Validator return, marks previous versions `is_current = False` and resets any held claim locks on active assignment to permit a clean lease.

2. **[app/services/validator_service.py](file:///d:/polyfest/app/services/validator_service.py)**:
   - `validator_review`:
     - Checks active assignment and atomic claim lock (`HTTP 409 Conflict` if locked by another validator).
     - Records immutable entry in `ProjectValidationHistory` linked to current `submission_version_id`.
     - Automatically releases review claim lock upon decision.
   - `claim_project_review`: Acquires exclusive 30-minute review lock; checks zonal authorization.
   - `release_project_review_lock`: Explicit lock release by holder or Admin.
   - `renew_project_review_lock`: Extends lease by 30 minutes.
   - `get_queue_aging_and_sla_metrics`: Aggregates Fresh, Attention, Overdue, and historical turnaround time.
   - `get_project_submission_versions`, `get_submission_version_detail`, `get_project_validation_history`: Data access queries.

### API Endpoints Implemented ([app/api/validators.py](file:///d:/polyfest/app/api/validators.py))

| Method | Endpoint | Authorized Roles | Description |
|---|---|---|---|
| `POST` | `/api/validators/projects/{id}/claim` | `VALIDATOR` | Acquires 30-min exclusive review claim lock (`409` on conflict) |
| `POST` | `/api/validators/projects/{id}/release-lock` | `VALIDATOR`, `ADMIN`, `SUPER_ADMIN` | Releases held review claim lock |
| `POST` | `/api/validators/projects/{id}/renew-lock` | `VALIDATOR` | Extends active review lease (+30m) |
| `GET` | `/api/validators/projects/{id}/versions` | `VALIDATOR`, `ADMIN`, `SUPER_ADMIN`, `HOS`, `PRINCIPAL` | Lists all snapshot versions |
| `GET` | `/api/validators/projects/{id}/versions/{v}` | `VALIDATOR`, `ADMIN`, `SUPER_ADMIN`, `HOS`, `PRINCIPAL` | Returns full version snapshot with rosters |
| `GET` | `/api/validators/projects/{id}/history` | `VALIDATOR`, `ADMIN`, `SUPER_ADMIN`, `HOS`, `PRINCIPAL` | Returns immutable validation history ledger |
| `GET` | `/api/validators/sla-metrics` | `VALIDATOR`, `ADMIN`, `SUPER_ADMIN` | Queue health KPI metrics (Fresh / Attention / Overdue) |
| `GET` | `/api/validators/my-projects` | `VALIDATOR` | Enriched with `hours_in_queue`, `sla_status`, `is_locked`, `version_number`, `review_cycle` |

---

## 4. UI Template Enhancements

1. **Validator Dashboard ([app/templates/validators/dashboard.html](file:///d:/polyfest/app/templates/validators/dashboard.html))**:
   - Added SLA Queue Aging KPI card displaying live counts of Fresh (`<24h`), Attention (`24-48h`), and Overdue (`>48h`).
   - Table columns enriched with:
     - `Snapshot / Version` badge ($v1, v2, \dots$)
     - `Status & SLA` indicator badge (`FRESH`, `ATTENTION`, `OVERDUE`)
     - `Review Lock` status badge (indicating if project is currently claimed).

2. **Validator Review Page ([app/templates/validators/review.html](file:///d:/polyfest/app/templates/validators/review.html))**:
   - Added `Snapshot vN` and `Review Cycle N` badges in project header.
   - Interactive **Review Claim Lock Banner**:
     - Warns with blocked submission form if locked by another validator.
     - Displays "Active Review Lease" with "Renew Lease (+30m)" and "Release Lock" buttons when held.
     - Displays "Unclaimed Review Lease" with "Claim Review Lease" button.
   - **Proposal Snapshot History Card**: Lists all prior submission versions with timestamps, submitter, and change notes.
   - **Validation History Ledger Card**: Renders chronological review history with prior decisions, validator names, timestamps, and full feedback remarks.

---

## 5. Architectural & Governance Decisions

| Decision ID | Status | Technical Resolution |
|---|---|---|
| **`DEC-023`** (Validation SLA Policy) | **PROPOSED – PENDING DEPARTMENTAL SIGN-OFF** | Implemented 48-hour SLA threshold with tiered categorization: Fresh (`<24h`), Attention (`24–48h`), and Overdue (`>48h`). Calculated from queue entry timestamp (`assigned_at`). |
| **`DEC-026`** (Atomic Review Claim Locking) | **PROPOSED – PENDING DEPARTMENTAL SIGN-OFF** | Implemented 30-minute auto-releasing exclusive lease on `project_validator_assignments`. Raises `HTTP 409 Conflict` on concurrent review attempts. Auto-released upon official decision. |
| **`DEC-027`** (Validator Resubmission Routing) | **PROPOSED – PENDING DEPARTMENTAL SIGN-OFF** | Implemented per Stakeholder Directive A4: Resubmissions bypass Principal re-approval, retain original Validator routing, increment version number, and preserve complete validation ledger history. |

---

## 6. Test Suite & Verification Results

### Automated Step 3 Test Suite ([tests/test_step3_validation_queue_and_versioning.py](file:///d:/polyfest/tests/test_step3_validation_queue_and_versioning.py))
- `test_initial_submission_creates_version_1_snapshot` — **PASSED**
- `test_version_retrieval_api_endpoints` — **PASSED**
- `test_atomic_review_claim_locking_and_conflict_resolution` — **PASSED**
- `test_validator_decision_records_immutable_history_ledger` — **PASSED**
- `test_hos_resubmission_increments_version_and_preserves_ledger` — **PASSED**
- `test_queue_aging_and_sla_metrics_calculation` — **PASSED**
- `test_unauthorized_access_to_step3_actions` — **PASSED**

### Full Regression Test Suite Execution
```
pytest -q
........................................................................ [ 54%]
............................................................             [100%]
132 passed, 1 warning in 133.49s (0:02:13)
```
- **Total Tests Executed:** 132
- **Passed:** 132 (100%)
- **Failed:** 0
- **Regression Breaches:** 0

---

## 7. Changed-File Summary

| File Path | Description of Changes |
|---|---|
| [app/models/project.py](file:///d:/polyfest/app/models/project.py) | Added `ProjectSubmissionVersion` model and project relationships. |
| [app/models/validator.py](file:///d:/polyfest/app/models/validator.py) | Added claim lock columns and helper methods to `ProjectValidatorAssignment`; added `ProjectValidationHistory` ledger model. |
| [app/models/__init__.py](file:///d:/polyfest/app/models/__init__.py) | Exported `ProjectSubmissionVersion` and `ProjectValidationHistory`. |
| [alembic/versions/2eb09d98cb9e_add_step3_project_validation_versioning_.py](file:///d:/polyfest/alembic/versions/2eb09d98cb9e_add_step3_project_validation_versioning_.py) | Database migration creating `project_submission_versions`, `project_validation_history`, and altering `project_validator_assignments`. |
| [app/schemas/validator.py](file:///d:/polyfest/app/schemas/validator.py) | Added Step 3 schemas: `SubmissionVersionBrief`, `SubmissionVersionDetail`, `ValidationHistoryItem`, `ClaimLockResponse`, `QueueAgingMetricsResponse`, and enriched `ValidatorProjectListItem`. |
| [app/services/project_service.py](file:///d:/polyfest/app/services/project_service.py) | Added snapshot versioning on project submission and lock reset on validator resubmission. |
| [app/services/validator_service.py](file:///d:/polyfest/app/services/validator_service.py) | Implemented atomic claim locks, review history recording, queue aging calculation, and version retrieval. |
| [app/api/validators.py](file:///d:/polyfest/app/api/validators.py) | Added claim, release-lock, renew-lock, versions, history, and sla-metrics endpoints; enriched list endpoint. |
| [app/main.py](file:///d:/polyfest/app/main.py) | Enriched validator dashboard and review page contexts with versions, history, and claim lock states. |
| [app/templates/validators/dashboard.html](file:///d:/polyfest/app/templates/validators/dashboard.html) | Added SLA Queue Aging KPI card and table columns for version, SLA status, and claim lock. |
| [app/templates/validators/review.html](file:///d:/polyfest/app/templates/validators/review.html) | Added version badges, claim lock lease banner, proposal snapshot history card, and validation history ledger timeline. |
| [tests/test_step3_validation_queue_and_versioning.py](file:///d:/polyfest/tests/test_step3_validation_queue_and_versioning.py) | Comprehensive automated test suite for Step 3 features. |
| [docs/STEP_3_IMPLEMENTATION_REPORT.md](file:///d:/polyfest/docs/STEP_3_IMPLEMENTATION_REPORT.md) | Technical implementation and verification report for Step 3. |
