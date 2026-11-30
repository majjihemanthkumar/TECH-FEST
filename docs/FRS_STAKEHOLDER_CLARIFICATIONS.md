# POLY TECHFEST 2026–27: OFFICIAL STAKEHOLDER CLARIFICATIONS & DECISION GOVERNANCE (FINAL RECONCILED BASELINE)
## DOCUMENTATION OF POST-FRS v1.0 OFFICIAL DIRECTIVES & WORKING PROPOSALS

**Document Reference:** `new_architecure/FRS_STAKEHOLDER_CLARIFICATIONS.md`  
**Associated Specification Baseline:** `Poly_Techfest_2026-27_Web_Application_Functional_Requirements.docx` (v1.0, 16 October 2026)  
**Analysis Baseline:** `new_architecure/FRS_ANALYSIS_REPORT_POLY_TECHFEST_2026.md` (v1.2.2)  
**Date of Document:** 31 October 2026  
**Engineering Role:** Senior Business Analyst, Requirements Engineer & Solution Architect

---

## 1. Executive Summary & Purpose

Following the release of the vendor baseline **Functional Requirements Specification (FRS) Version 1.0 (16 October 2026)**, official department stakeholders communicated critical procedural and business clarifications. Subsequently, the engineering team and project stakeholders established working directions for technical project validation, capacity sizing, and governance.

This document serves as the formal **Stakeholder Decision & Clarification Register**, establishing:
1. The **Five Official Stakeholder Clarification Directives** (Directives A1 to A5).
2. Contradictions between the original FRS v1.0 and newly clarified workflows.
3. The formal status of directives (Verbal Communication vs. Formal Written FRS Amendment).
4. Reconciled classification of all **30 Master Decisions**:
   - **Fully Confirmed Decisions:** **2 Items** (`DEC-008`, `DEC-020`).
   - **Partially Confirmed Decisions:** **2 Items** (`DEC-014`, `DEC-028`).
   - **Fully Pending Decisions:** **26 Items** (`DEC-001`–`DEC-007`, `DEC-009`–`DEC-013`, `DEC-015`–`DEC-019`, `DEC-021`–`DEC-027`, `DEC-029`, `DEC-030`).
5. The **Selected Proposed Validator Role Model** (reflecting working directions in `DEC-024`, `DEC-025`, `DEC-028`, and `DEC-029`, explicitly labeled as proposed and pending formal departmental sign-off).
6. Technical recommendations proposed by engineering that remain unapproved.

---

## 2. The Five Official Stakeholder Clarification Directives

The following five operational directives were explicitly communicated by department leadership post-FRS v1.0:

### Directive A1 — Mandatory Administrative Project Validation
- *Workflow:* Head of Section (HoS) creates the project $\rightarrow$ adds 3 to 5 students $\rightarrow$ assigns one faculty mentor $\rightarrow$ submits the project idea $\rightarrow$ **every submitted project enters the validation queue**.
- *Rule:* Project validation is **mandatory for 100% of submitted projects**. No project may proceed to subsequent stages (weekly progress monitoring or zonal registration) without reaching `APPROVED` status.

### Directive A2 — Three-Way Decision Authority
- The reviewing technical authority must select exactly one of three decisions:
  1. `APPROVE`: Advances project to subsequent competition stages.
  2. `RETURN FOR CORRECTION`: Returns project to HoS with a mandatory correction reason.
  3. `REJECT`: Permanently terminates project progression.
- The decision, Validator ID, submission snapshot reference (`submission_version_id`), timestamp (IST), and audit trail are recorded.

### Directive A3 — Absolute Finality of Rejection (Terminal State)
- **Rejection is final, terminal, and non-resubmittable through the standard competition workflow.**
- When marked `REJECTED`:
  - HoS cannot edit the project.
  - HoS cannot resubmit the project.
  - The project cannot be reopened through the normal workflow.
  - The standard competition workflow provides no appeal or reopening path. Any separate extraordinary appeal, grievance redressal, or exceptional administrative review policy outside the standard workflow is currently unspecified and requires departmental clarification.
  - The project cannot qualify for any subsequent competition stages.
  - Mandatory rejection reason, Validator ID, `submission_version_id`, timestamp, and project state at rejection must be immutably preserved.

### Directive A4 — Return for Correction & Resubmission Traceability
- When returned:
  - A mandatory correction reason must be recorded.
  - Project returns to the responsible HoS dashboard in `RETURNED_FOR_CORRECTION` status.
  - HoS can edit requested information and resubmit.
  - On resubmission, status advances to `RESUBMITTED / PENDING_REVALIDATION` and re-enters the validation queue.
  - **Prior submission history, return remarks, timestamps, and Validator IDs must remain fully available in audit history, linked via `submission_version_id`.** A new submission must never overwrite or purge prior review attempts.

### Directive A5 — Decoupled Institutional Principal Review
- Project validation is an operational regulatory gate executed by authorized Validators.
- The institutional Principal review dashboard remains **strictly view-only by default**, completely independent of project validation.

---

## 3. Original FRS Contradictions & Baseline Reconciliation

A direct contradiction exists between the original text of FRS v1.0 and the newly received official stakeholder clarifications:

| Item / Feature | Original FRS v1.0 Specification (§5.3, §90, REQ-PRJ-008) | Newly Received Official Directive (October 2026) | Operational Baseline Resolution |
| :--- | :--- | :--- | :--- |
| **Project Validation Requirement** | *"Admin approval shall not be a mandatory stage unless the department explicitly enables it in configuration."* (REQ-PRJ-008: Configurable toggle). | All submitted projects **must** undergo mandatory validation before progressing. (100% mandatory validation). | **The newly communicated directive takes precedence.** Mandatory project validation is adopted as the revised operational baseline. |
| **Rejection Semantics** | FRS v1.0 did not explicitly define rejection finality or terminal state transitions. | Rejection is **final, terminal, and non-resubmittable through normal workflows**. | `REJECTED` is modeled as a terminal state in the finite state machine. |
| **Resubmission Flow** | FRS v1.0 §90 stated HoS shall edit and resubmit, but omitted queue re-entry mechanics. | Resubmitted projects explicitly re-enter the validation queue for mandatory re-review. | Added `RESUBMITTED / PENDING_REVALIDATION` state. |

### Formal FRS Amendment Status:
> [!IMPORTANT]
> - **Current Status:** These clarifications are currently **communicated policy directives** from department leadership.
> - **Action Required:** The Department must issue a formal written revision (**FRS Version 1.1**) formally replacing §5.3 Paragraph 90 and updating requirement `REQ-PRJ-008` from an optional configuration flag to a mandatory system workflow.

---

## 4. Reconciled Decision Register Classification (30 Total Decisions)

### 4.1 Fully Confirmed Decisions (2 Items)
The following decisions are formally closed based on explicit stakeholder directives:
1. **Decision DEC-008 (Mandatory Project Validation):** Confirmed as **MANDATORY for 100% of submitted projects**.
2. **Decision DEC-020 (Validation vs. Principal Review Decoupling):** Confirmed that project validation is mandatory, while Principal review remains view-only by default.

---

### 4.2 Partially Confirmed Decisions (2 Items)
The following decisions contain confirmed business principles but retain open procedural questions:
1. **Decision DEC-014 (Project Status Lifecycle Transitions):**
   - *Confirmed Element:* `REJECTED` is confirmed as a terminal state; `RETURNED_FOR_CORRECTION` permits editing and resubmission; prior history is retained.
   - *Pending Element:* Permitted state transitions and backward movement across remaining intermediate competition statuses (e.g. `Under Review`, `Approved for Development`, `Under Process`) remain pending departmental approval.
2. **Decision DEC-028 (Final Rejection Authority & Concurrence):**
   - *Confirmed Element:* Rejection is confirmed as final, terminal, and non-resubmittable through the standard competition workflow.
   - *Pending Element:* The proposed operational model gives Validators all three decisions, including `REJECT`. However, whether an individual Validator possesses final unilateral rejection authority, or whether a rejection decision requires secondary Admin concurrence (dual sign-off) before becoming terminal, is explicitly labeled as a **proposed operational rule pending formal departmental sign-off**.

---

### 4.3 Fully Pending Decisions (26 Items)

The following **26 policy decisions** remain in status **`PENDING`** awaiting formal departmental confirmation:

| Decision ID | Policy Title | Scope & Required Decision | Status |
| :---: | :--- | :--- | :---: |
| **`DEC-001`** | **Six-Zone District Mapping** | Provide official list of 6 zones, zone codes, and district allocations. | **PENDING** |
| **`DEC-002`** | **110-Point Scoring Scale** | Confirm that the 110-point raw score total across 8 criteria is intentional. | **PENDING** |
| **`DEC-003`** | **Jury Quorum & Completion** | Specify required number of submitted jury evaluations per project. | **PENDING** |
| **`DEC-004`** | **Tie-Breaking Sequence** | Approve tie-break order: 1st Problem Relevance, 2nd Innovation, 3rd Prototype. | **PENDING** |
| **`DEC-005`** | **State Qualification Quota** | Specify state qualification quota: Top $N$ per zone, category winners, or threshold. | **PENDING** |
| **`DEC-006`** | **Public Display of Names** | Confirm whether student/mentor names may be displayed on public QR pages. | **PENDING** |
| **`DEC-007`** | **Registration Window Hours** | Define exact opening/closing boundary hours in IST for the 7-day zonal window. | **PENDING** |
| **`DEC-009`** | **Student & Mentor Portal Login** | Confirm whether students/mentors receive login accounts or remain passive. | **PENDING** |
| **`DEC-010`** | **Certificate Generation** | Confirm whether automated QR-verifiable PDF certificate generation is required. | **PENDING** |
| **`DEC-011`** | **Project ID Sequence Scope** | Confirm sequence scope (zone-wise vs state-wise) and sequence gap tolerance. | **PENDING** |
| **`DEC-012`** | **Team Member Substitution** | Define student substitution policy post-submission (dropouts, illness). | **PENDING** |
| **`DEC-013`** | **Weekly Monitoring Cadence** | Confirm reporting week boundaries, late update rules, and editing policies. | **PENDING** |
| **`DEC-015`** | **Jury Scoring Precision** | Confirm exact rational cross-multiplication ranking and integer/decimal marks. | **PENDING** |
| **`DEC-016`** | **Jury Conflict & Reassignment**| Define mandatory pre-evaluation disclosure and post-scoring conflict policies. | **PENDING** |
| **`DEC-017`** | **Score Correction Segregation**| Confirm two-person rule: Admin requester vs distinct Super Admin approver. | **PENDING** |
| **`DEC-018`** | **Public QR Anti-Scraping** | Approve rate-limiting thresholds and media presigned URL lifecycles. | **PENDING** |
| **`DEC-019`** | **Edition-Specific Zone Mapping**| Confirm `EditionZone` and `EditionDistrictZoneMapping` with completeness check. | **PENDING** |
| **`DEC-021`** | **Duplicate Detection Policy** | Approve duplicate detection rules, scope, and mandatory override reasons. | **PENDING** |
| **`DEC-022`** | **Validation Allocation Model**| Confirm proposed hybrid zone-aligned allocation with floating backups. | **PENDING** |
| **`DEC-023`** | **Validation SLA Policy** | Define initial validation SLA (working hours), revalidation SLA, and escalation rules. | **PENDING** |
| **`DEC-024`** | **Validator Role Authority** | *Selected Proposed Direction:* Dedicated Validator role makes independent decisions; Admin does not validate. Formal sign-off pending. | **PENDING** |
| **`DEC-025`** | **Validator Zone Allocation** | *Selected Proposed Direction:* Scoped to competition zones; floating cross-zone access requires explicit temporary grant. Formal sign-off pending. | **PENDING** |
| **`DEC-026`** | **Assignment Mechanics** | *Selected Proposed Direction:* Automated FIFO queue routing is a proposed recommendation; final assignment mechanics remain subject to departmental confirmation. | **PENDING** |
| **`DEC-027`** | **Revalidation Assignment** | Confirm whether resubmissions route to original validator or any zone validator. | **PENDING** |
| **`DEC-029`** | **Validator Account Lifecycle**| *Selected Proposed Direction:* Admin provisions, activates, and deactivates Validator accounts. Formal sign-off pending. | **PENDING** |
| **`DEC-030`** | **Validator Staffing Capacity** | *Selected Proposed Direction:* Workload-based FTE sizing (~10 FTEs for 1k peak). Budget/staff allocation pending. | **PENDING** |

---

## 5. The Enforced Validator Role Model (Selected Proposed Direction)

To prevent severe operational bottlenecks and establish clean segregation of duties, project stakeholders have selected the **Validator Role Model** as the proposed operational direction:

### 5.1 Enforced Separation of Responsibilities
1. **Super Admin:** System-wide governance, master catalog management, zone configurations, and audited emergency corrections.
2. **Admin:** Creates, activates, deactivates, and provisions Validator accounts; assigns Validators to competition zones; assigns/reassigns projects; monitors workload queues and SLAs; manages events and juries; publishes validated results. **Admins do NOT make ordinary project validation decisions.**
3. **Validators:** Assigned to competition zones; claim projects from their zone queue; independently evaluate submissions; issue `APPROVE`, `RETURN FOR CORRECTION`, or `REJECT` decisions; enter mandatory remarks; recorded via `validator_id` and `submission_version_id`.
4. **No Joint Decision Rights:** The proposed permission matrix strictly marks ordinary validation decisions as `No` for Super Admin and Admin, reserving them exclusively for authorized Validators.
5. **Role Hierarchy Realignment:** Super Admin $\rightarrow$ Admin $\rightarrow$ Validator management represents the administrative management hierarchy. Head of Section (HoS), Principal, Zonal Hosting Principal, Jury Members, Students/Mentors, and Public Viewers operate as independent functional profiles and are **never placed underneath Validators or Juries**.

---

### 5.2 Cross-Zone Authorization Authority & Governance
Because project volumes may vary significantly across zones, floating backup Validators may be deployed to absorb regional bottlenecks. To maintain data isolation, cross-zone access distinguishes between ordinary and exceptional administrative authorities:
1. **No Permanent Blanket Clearance:** Floating Validators do *not* possess global cross-zone visibility by default.
2. **Ordinary Admin Cross-Zone Authorization:** An Admin manages day-to-day workload leveling and can grant temporary, time-bounded cross-zone authorizations to designated floating backup Validators within established operational parameters (with audit log, specific target zone, and expiry timestamp).
3. **Exceptional Super Admin Authority:** Super Admin maintains system-wide, global override authority to intervene across any zone, reassign validators or projects unconditionally, and revoke temporary grants during operational crises.
4. **Immutable Audit History:** The system logs `authorized_by_admin_id`, `validator_id`, `target_zone_id`, `reassignment_reason`, and `granted_at` in `ValidatorZoneAssignment`.
5. **Time-Bounded Expiry & Revocation:** Every floating grant must feature an explicit expiration timestamp (`expires_at`) or be immediately revocable by Admin once the queue backlog is resolved.

---

## 6. Sizing Rigor & Capacity Calculations

The Department expects **500 to 1,000 total project submissions**.

### Capacity Sizing Finding:
- **Baseline Formula:** Total Effort $= \frac{N \times t_{\text{avg}}}{60}$.
- **Target Peak Scenario:** $N = 1,000$ projects, $t_{\text{avg}} = 25$ minutes review duration.
  $$\text{Total Validation Effort} = \frac{1,000 \times 25}{60} = 416.67 \text{ hours}$$
- **Available Review Window:** 7 **working days** (Monday–Saturday, equivalent to 8–9 calendar days).
- **Productive Review Hours:** 6 hours/day per Validator.
- **Productive Capacity per Validator:** $7 \text{ working days} \times 6 \text{ hours/day} = 42.0 \text{ hours}$.
- **Required FTE Staffing:**
  $$\text{Required Validators} = \frac{416.67 \text{ hours}}{42 \text{ hours/validator}} = 9.92 \approx \mathbf{10 \text{ FTE Validators}}$$

> [!WARNING]
> **Staffing Insufficiency Notice:** The earlier assumption that 6 primary zone validators plus 1–2 backups (total 7–8) would suffice is **mathematically inadequate** for 1,000 projects at 25 minutes review duration. An 8-validator team provides only 336 review hours against an effort requirement of 416.7 hours, resulting in an operational deficit of 80.7 hours and substantial project review delays. Approximately **10 full-time equivalent Validators** are required for this workload.

---

## 7. Unapproved Technical Recommendations Register

The following solutions have been engineered by the technical team and selected as working proposals. They are **NOT officially approved requirements** and remain proposed technical models:

1. **The Proposed Validator Role Model (DEC-024, DEC-025, DEC-029):** Dedicated `Validator` role managed by Admins, scoped to competition zones.
2. **Proposed Rejection Authority Model (DEC-028):** Giving Validators unilateral rejection power is a proposed model; whether rejection requires secondary Admin concurrence is pending departmental confirmation.
3. **Proposed Automated Routing Model (DEC-026):** Automated FIFO queue routing is a proposed recommendation; final assignment mechanics remain pending confirmation.
4. **Hybrid Validation Allocation & Workload Model (DEC-022, DEC-030):** Zone-aligned primary validators with workload-balanced floating claims and atomic review locks (`claimed_by`).
5. **The `ReportingPeriod` Entity (DEC-013):** Discrete weekly windows ($T_{\text{start}}$ to $T_{\text{end}}$) to track missed reporting periods independently.
6. **Exact Rational Comparison via Cross-Multiplication (DEC-015):** Compare mean scores via $(S_1 \times N_2)$ vs $(S_2 \times N_1)$ to guarantee absolute mathematical precision in ranking without float truncation.
7. **Rate-Limiting & Security Parameters (DEC-018):** Capacity-tested rate-limiting on public QR endpoints and protected media presigned URLs.
8. **Duplicate Project Detection Policy (DEC-021):** Composite student ID collision check alongside trigram title similarity analysis.

---

## 8. Conclusion & Action Items

This document reconciles all directives, working directions, and open questions. 

**Immediate Action Items Awaiting Departmental Sign-Off:**
1. Formal written issuance of FRS v1.1 amending REQ-PRJ-008 to mandatory validation.
2. Sign-off on the 26 pending decisions in the Master Decision Register.
3. Formal confirmation of the proposed Validator role model, unilateral vs concurred rejection authority (`DEC-028`), and staffing allocation (~10 FTE Validators for peak workload).
