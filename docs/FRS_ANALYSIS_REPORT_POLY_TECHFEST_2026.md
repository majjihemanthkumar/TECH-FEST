# OFFICIAL FRS ANALYSIS AND REQUIREMENTS ENGINEERING REPORT (FINAL RECONCILED BASELINE)
## POLY TECHFEST 2026–27 WEB APPLICATION (VENDOR DEVELOPMENT BASELINE V1.2.2)

**Document Reference:** `Poly_Techfest_2026-27_Web_Application_Functional_Requirements.docx`  
**Document Baseline:** Version 1.0 (Dated 16 October 2026)  
**Stakeholder Addendum:** Official Departmental Clarifications (Communicated October 2026)  
**Author / Engineering Role:** Senior Business Analyst, Requirements Engineer & Solution Architect  
**Review Status:** Final Reconciled Analysis Baseline v1.2.2 — Enforcing Role Isolation, Sizing Rigor & Decision Governance  
**Notice on Terminology & Engineering Discipline:** This report strictly differentiates:
- **FRS Requirement:** An explicit, binding statement from the original official specification document (FRS v1.0).
- **Official Clarification Directive:** Newly communicated binding business policy received directly from department leadership post-FRS v1.0 (Directives A1 through A5).
- **Identified Gap:** Missing, incomplete, or omitted operational functionality required for a production-grade enterprise system.
- **Technical Finding:** An architectural, algorithmic, concurrency, or data integrity issue uncovered during engineering analysis.
- **Proposed Operational Model / Recommendation:** A proposed technical or organizational design (e.g. Validator role model, hybrid capacity allocation) selected as the working direction, NOT yet officially approved, subject to departmental sign-off.
- **Decision Required:** A policy parameter or architectural configuration requiring formal confirmation from the Department.

---

## 1. Executive Summary

The **POLY TECHFEST 2026–27 Functional Requirements Specification (FRS) Version 1.0**, augmented by the latest official stakeholder clarifications, establishes the operational and digital governance framework for polytechnic engineering competitions across the state. The platform orchestrates the complete project lifecycle: project team composition, mandatory project validation, continuous weekly progress monitoring, six-zone regional organization, desk and on-site jury scrutiny, state-level qualification, unrounded arithmetic mean scoring, and public dissemination via QR-code-enabled web profiles.

### 1.1 Structural Inventory & Metric Reconciliation
An independent, multi-stage audit of the requirements baseline, technical findings, and policy decisions confirms the following metrics:
- **Total Validated Requirement IDs:** **Exactly 50 unique requirements** (`REQ-ADM-001` through `REQ-NFR-003`). Every requirement from FRS v1.0 is retained and accounted for.
- **Mandatory Validation Baseline:** Requirements `REQ-PRJ-007` and `REQ-PRJ-008` reflect the newly communicated official clarification that **project validation is mandatory for all submitted projects**, superseding the earlier optional rule in FRS v1.0 §5.3.
- **Total Major Findings Documented:** **27 Major Findings** (`FIND-001` through `FIND-027`), itemized in the Finding Traceability Matrix with source citations, operational impacts, recommendations, and linked decisions.
- **Total Master Decision Register Items:** **Exactly 30 discrete policy decisions** (`DEC-001` through `DEC-030`):
  - *Fully Confirmed Decisions:* **2 Items** (`DEC-008` on mandatory validation and `DEC-020` on decoupling validation from Principal review).
  - *Partially Confirmed Decisions:* **2 Items** (`DEC-014` on terminal rejection / resubmission lifecycle rules and `DEC-028` on finality of rejection).
  - *Fully Pending Decisions:* **26 Items** (`DEC-001` to `DEC-007`, `DEC-009` to `DEC-013`, `DEC-015` to `DEC-019`, `DEC-021` to `DEC-027`, `DEC-029`, `DEC-030`).
- **Official Clarification Directives Counted Separately:** **5 Official Directives** (A1: Mandatory validation, A2: Three-way decision model, A3: Terminal rejection, A4: Return/resubmission auditability, A5: Decoupled Principal review).
- **Enforced Validator Operational Model:** In the proposed operating model, Super Admin provides system-wide oversight; Admin manages Validator accounts, zone allocations, project assignments, and workload monitoring; while **Validators independently make project validation decisions (`APPROVE`, `RETURN FOR CORRECTION`, `REJECT`)**. Admins and Super Admins do *not* possess ordinary validation decision permissions in the proposed permission matrix.
- **Rigorous Capacity Engineering Model:** For the anticipated volume of **500 to 1,000 project submissions**, an exact mathematical capacity model demonstrates that for 1,000 projects at 25 minutes review time over a 7-working-day window (6 productive hours/day), approximately **10 full-time equivalent (FTE) Validators** are required. The earlier staffing assumption of 6 primary validators + 1–2 backups is mathematically insufficient for that peak scenario.

---

### 1.2 Core Paradigm Shifts & Official Directives
1. **Mandatory Project Validation (Directive A1):**
   Every project submitted by a Head of Section (HoS) must undergo formal validation before it can proceed to subsequent competition stages. Project validation is **mandatory for 100% of submitted projects**.
2. **Three-Way Validation Decisions & Terminal Rejection (Directives A2, A3, A4):**
   An authorized Validator evaluates submitted projects against three discrete outcomes:
   - **APPROVE:** Advances project to subsequent competition stages.
   - **RETURN FOR CORRECTION:** Returns project to HoS with a mandatory correction reason. HoS may edit and resubmit; the resubmitted project re-enters the validation queue with full audit history preserved.
   - **REJECT (TERMINAL):** **Rejection is final, terminal, and non-resubmittable through the standard competition workflow.** When marked `REJECTED`, the project cannot be edited, cannot be resubmitted, and cannot be reopened through the normal workflow. The standard competition workflow provides no appeal or reopening path; any separate extraordinary appeal, grievance redressal, or exceptional review policy outside the standard workflow is currently unspecified and requires departmental clarification.
3. **Decoupled Validation vs. Principal Oversight (Directive A5):**
   Project validation is an operational regulatory gate executed by Validators. Institutional Principal review remains a **strictly view-only dashboard** by default, completely independent from project validation.
4. **The Six-Zone Administrative Topology:**
   The competition shifts from a purely district-centric model to a **Six-Zone hierarchy** ($\text{Polytechnic} \rightarrow \text{District} \rightarrow \text{Zone} \rightarrow \text{State}$). Each district is mapped to exactly one of six zones for this edition.
5. **Head of Section (HoS) Centric Project Ownership:**
   The Head of Section (HoS) creates project records, enters 3 to 5 student members, assigns a faculty mentor, validates ideas, and submits weekly progress updates. Students and mentors remain passive notification recipients.
6. **Continuous 14-Status Weekly Monitoring Lifecycle:**
   Introduces an ongoing reporting cadence where the HoS must submit weekly progress updates against discrete reporting periods. The milestone `Functional Prototype Built` is a strict, persistent prerequisite for event registration.
7. **110-Point Raw Evaluation Rubric & Exact Rational Ranking:**
   The official rubric specifies **8 criteria totaling 110 raw marks** (not 100). Ranking relies on exact rational arithmetic comparison via cross-multiplication to eliminate binary float precision artifacts.

---

## 2. Project Objectives

1. **End-to-End Competition Lifecycle Management:** Digitize polytechnic project ideation, team composition, ongoing faculty-guided development, multi-tier exhibition, and state-wide recognition.
2. **Standardized Six-Zone Organization:** Unify institutions and districts under six designated competition zones with dedicated Zonal Hosting Principals.
3. **Guaranteed Regulatory Compliance via Mandatory Validation:** Enforce validation on 100% of project submissions to guarantee academic legitimacy, safety compliance, and category alignment before physical prototyping.
4. **Continuous Accountability:** Enforce structured weekly progress reporting against discrete reporting periods to eliminate unverified, last-minute project submissions.
5. **Tamper-Resistant Scoring & Mathematical Rigor:** Deliver transparent, multi-jury evaluations with exact arithmetic mean calculation, rational comparison ranking, and an audited correction trail preventing arbitrary mark manipulation.
6. **Public Engagement & Privacy:** Generate permanent, unique Project IDs and QR codes linking to redacted public project showcases that highlight innovation while safeguarding student and faculty personal data.
7. **Scalable Workload Management:** Distribute 500–1,000 validation reviews across authorized zone Validators with atomic concurrency controls to prevent bottlenecks and duplicate reviews.

---

## 3. Complete Requirement Inventory (50 Validated Requirements)

The table below catalogs all **50 discrete requirements** extracted directly from FRS v1.0, updated to reflect the latest official clarifications regarding mandatory validation:

| Req ID | FRS Section | Requirement Description | Category | Responsible Role | Inputs | Outputs | Preconditions | Postconditions | Status | Priority |
| :--- | :--- | :--- | :--- | :--- | :--- | :--- | :--- | :--- | :--- | :--- |
| **REQ-ADM-001** | §4.1, L55 | Configure academic year / edition (Poly Techfest 2026-27). | Administration | Super Admin | Academic year name, start/end dates | New edition record | Super Admin authenticated | Edition active | CLEAR | Critical |
| **REQ-ADM-002** | §4.1, L56 | Maintain master list of participating Polytechnics, districts, departments, and sections. | Master Data | Super Admin | Institution codes, names, districts, depts, sections | Master catalog records | Super Admin authenticated | Master entities queryable | CLEAR | Critical |
| **REQ-ADM-003** | §4.1, L57 | Configure 6 zones and map every participating district to exactly 1 zone for the edition. | Master Data | Super Admin | 6 zone entities, district-to-zone mappings | Zonal topology | 6 zones created, districts loaded | Mapping immutable during event | CLEAR | Critical |
| **REQ-ADM-004** | §4.1, L58 | Configure zonal event dates, state event date, registration windows, progress cadence. | Configuration | Super Admin | Dates, times (IST), weekly reporting day | Event schedule records | Edition configured | System enforces schedule | CLEAR | Critical |
| **REQ-ADM-005** | §4.1, L59 | Configure jury rubric, jury assignment rules, score aggregation, tie-break, state qualification policy. | Configuration | Super Admin | 8 criteria, max marks, jury counts, tie-break order | Scoring engine configuration | Edition configured | Evaluation logic bound | CLEAR | Critical |
| **REQ-ADM-006** | §4.1, L60 | Create, activate, deactivate, reset user accounts with bulk upload support. | User Mgmt | Super Admin | User profiles, roles, institution/section scopes, CSV/Excel | User credentials, account states | Super Admin authenticated | Accounts provisioned | CLEAR | High |
| **REQ-SEC-001** | §4.2, L62 | Enforce RBAC with institution, section, zone, or event scope. Block generic shared accounts for juries. | Security | System / All | Login credentials, session token | Scoped user session | User account active | Operation scoped to role | CLEAR | Critical |
| **REQ-PRJ-001** | §5.1, L65 | HoS logs in and sees only their assigned institution and section. | Project Mgmt | Head of Section | User authentication | Filtered HoS dashboard | HoS active, institution/section linked | Data isolation enforced | CLEAR | Critical |
| **REQ-PRJ-002** | §5.1, L66-68| HoS creates project, enters mandatory fields, 3-5 students, 1 mentor, validates idea. | Project Mgmt | Head of Section | Title, problem, solution, objectives, abstract, discipline, 3-5 students, 1 mentor | Project draft or submitted record | HoS authenticated | Project record created | CLEAR | Critical |
| **REQ-PRJ-003** | §5.2, L81 | Derive institution, district, zone, and section from master data; zone derived from district. | Data Integrity | System | Polytechnic ID, Department ID | Populated project metadata | Institution mapped to district & zone | Zero manual zone overrides | CLEAR | Critical |
| **REQ-PRJ-004** | §5.2, L84 | Allow attachments (presentation deck, images, documents, demo media) within size limits. | Media Mgmt | Head of Section | Binary files (PDF, PPTX, JPG, MP4) | Stored media records, URLs | Project draft/submitted | Media attached | INCOMPLETE | High |
| **REQ-PRJ-005** | §5.3, L89 | Block submission if mandatory fields missing, student count <3 or >5, or unauthorized section. | Validation | System | Project submission payload | Validation success or field error list | HoS attempting submission | State advances only if valid | CLEAR | Critical |
| **REQ-PRJ-006** | §5.3, L89 | Duplicate detection flags likely duplicates for review; must NOT automatically delete. | Integrity | System | Project title, abstract, student IDs | Similarity warning flag | Project submitted | Flag logged for admin review | AMBIGUOUS | Medium |
| **REQ-PRJ-007** | §5.3, L90 | Validator may return submitted project for correction with mandatory reason; HoS edits & resubmits. | Workflow | Validator (Managed by Admin), HoS | Return reason text, updated project fields | Status: `RETURNED_FOR_CORRECTION` -> `RESUBMITTED / PENDING_REVALIDATION` | Project submitted | Resubmission re-enters validation | AMENDED BY CLARIFICATION | Critical |
| **REQ-PRJ-008** | §5.3, L90 | Mandatory project validation for all submitted projects (Decisions: Approve, Reject [Terminal], Return). | Workflow / Validation | Validator (Managed by Admin) | Validation decision payload, mandatory remarks | Status: `APPROVED`, `REJECTED`, or `RETURNED_FOR_CORRECTION` | Project in `SUBMITTED / PENDING_VALIDATION` or `RESUBMITTED` | Decision persisted; Rejection terminal | AMENDED BY CLARIFICATION | Critical |
| **REQ-ID-001** | §6, L92 | Generate permanent, unique Project ID on first submission (Format: `26-PTC-[ZONECODE]-[SEQ]`). | Identification | System | Zone code, atomic sequence generator | Unique Project ID string | First successful submission | ID permanently assigned | CLEAR | Critical |
| **REQ-ID-002** | §6, L93-94 | Project ID never changes upon edit, return, zonal registration, or state selection; never reused. | Identification | System | Project ID | Immutable reference | Project ID generated | Lifetime immutability | CLEAR | Critical |
| **REQ-QR-001** | §6, L95-96 | Generate QR code pointing to permanent public project URL; display & allow download in HoS dash. | Identification | System | Public project URL | PNG/SVG QR code image | Project ID generated | QR downloadable | CLEAR | High |
| **REQ-NOT-001** | §6, L97 | Send Project ID and QR link to students and mentor via configured channels (SMS/Email). | Notification | System | Student & mentor contact data | Outbound SMS/Email messages | Project submitted | Notification dispatched | CLEAR | High |
| **REQ-QR-002** | §6, L98 | If project withdrawn or archived, QR URL displays status page without exposing confidential data. | Privacy | System | Withdrawn project URL request | Sanitized status landing page | Project status = Withdrawn | Zero private data leaked | CLEAR | Medium |
| **REQ-MON-001** | §7.1, L100-105| HoS submits weekly updates: status, progress remarks, achievements, challenges, optional photos. | Monitoring | Head of Section | Status, text remarks, photos | Weekly progress record | Project in active development | Update logged with timestamp | CLEAR | Critical |
| **REQ-MON-002** | §7.2, L108-124| Support 14 project statuses; milestone `Functional Prototype Built` recorded as prerequisite. | State Machine | System / HoS | Status transition triggers | Updated project status & history | Prerequisites for status met | Full status history retained | CLEAR | Critical |
| **REQ-MON-003** | §7.2, L126 | Enforce weekly updates until `Completed` or `Withdrawn`. Admin configures day/deadline; flag overdue. | Monitoring | System / Admin | Reporting day (e.g., Friday), deadline | Overdue flags on dashboards | Project active, deadline passed | Overdue notification triggered | CLEAR | High |
| **REQ-PRI-001** | §8, L127-129| Principal dashboard: Read-only access to own Polytechnic's projects, metrics, and progress. | Reporting | Principal | User authentication | Filtered institution dashboard | Principal authenticated | View-only; zero mutation | CLEAR | Critical |
| **REQ-ZON-001** | §9.1, L131-132| Project zone derived from Polytechnic's district mapping; HoS cannot choose or override zone. | Integrity | System | Polytechnic district | Assigned Zone ID | Polytechnic master configured | Zone immutably bound | CLEAR | Critical |
| **REQ-REG-001** | §9.2, L134 | Zonal registration window opens exactly 7 calendar days before event start date (IST) to deadline. | Scheduling | System | Event start date, closing deadline | Registration window open/closed | Current time in IST | Button enabled/disabled | TECHNICALLY RISKY | High |
| **REQ-REG-002** | §9.2, L135-142| Zonal registration enabled only if 7 conditions met (`Functional Prototype Built`, complete, open window). | Validation | System | Project record, event schedule | Action enabled/disabled + error text | All 7 conditions checked | Project registered for zone | CLEAR | Critical |
| **REQ-REG-003** | §9.2, L143 | Block duplicate zonal registration; record timestamp, event ID, project ID, registering user. | Integrity | System | Registration request | Registration confirmation record | Eligible project | Registered, duplicate blocked | CLEAR | Critical |
| **REQ-ZHP-001** | §10.1, L145-146| Zonal Hosting Principal views only assigned zone's registrations, schedules, and published results. | Access Control | Zonal Host Prin. | User authentication | Zonal operational dashboard | Assigned to specific zone | Zero edit/score rights | CLEAR | High |
| **REQ-JUR-001** | §10.2, L148 | Admin creates event and assigns jury members to specific project sets. | Event Mgmt | Admin | Event ID, Jury User IDs, Project IDs | Jury assignment records | Event & juries exist | Assignments active | CLEAR | Critical |
| **REQ-JUR-002** | §10.2, L149-152| Jury views assigned projects, enters marks for all 8 criteria, saves draft or submits evaluation. | Evaluation | Jury Member | 8 criteria marks, remarks | Draft or submitted score card | Project assigned to jury | Score locked upon submission | CLEAR | Critical |
| **REQ-JUR-003** | §10.2, L153 | After submission, evaluation locked for jury; corrections require audited admin workflow. | Security | System | Submitted evaluation | Locked evaluation record | Jury submitted score | Mutation blocked for jury | CLEAR | Critical |
| **REQ-JUR-004** | §10.2, L154 | Project evaluation marked complete only after configured number of jury evaluations submitted. | Scoring Engine | System | Submitted jury count, required count | Status: `Evaluation Complete` | Count == Required Count | Project eligible for ranking | CLEAR | Critical |
| **REQ-JUR-005** | §10.2, L155 | Jury UI redacts student/mentor phone & email; supports conflict-of-interest declaration. | Privacy / Sec | System / Jury | Conflict declaration trigger | Reassignment queue item | Jury assigned to project | Conflict logged, reassigned | CLEAR | High |
| **REQ-RUB-001** | §11, L159-170| Enforce 8 criteria totaling 110 raw marks. System must NOT silently change rubric to 100. | Scoring Engine | System | Jury marks (8 fields) | Total score out of 110 | Criteria bounds validated | Raw score calculated | CLEAR | Critical |
| **REQ-RUB-002** | §11.1, L172-174| Validate each criterion: numeric between 0 and criterion max (inclusive); reject negative/excess. | Validation | System | Criterion score input | Validation pass/fail | Mark entered | Valid score accepted | CLEAR | Critical |
| **REQ-AGG-001** | §11.2, L178-179| Project score = arithmetic mean of submitted jury totals; display to 2 decimals; rank on unrounded. | Scoring Engine | System | All valid jury totals for project | Unrounded mean, display score | All required juries submitted | Ranked accurately | CLEAR | Critical |
| **REQ-RNK-001** | §11.2, L180 | Tie-break: 1st Problem Relevance avg, 2nd Innovation avg, 3rd Prototype avg; if tied, shared rank. | Ranking Engine | System | Multi-criteria average scores | Distinct or shared ranks | Projects have equal mean | Ties broken deterministically | CLEAR | Critical |
| **REQ-RES-001** | §11.2, L181 | Results remain Draft until authorized Admin publishes them; published results show approved fields. | Publication | Admin | Publish command, event ID | Published result table | All projects evaluated | Results visible to audience | CLEAR | Critical |
| **REQ-COR-001** | §11.3, L183 | Admins cannot edit marks directly; audited score correction captures before/after, reason, approver. | Audit / Sec | Admin, Approver | Original value, new value, reason | Recalculated results, audit entry | Discrepancy reported | Audit history updated | CLEAR | Critical |
| **REQ-STA-001** | §12, L185 | Admin creates state event, dates, registration deadline, rubric, and state jury assignments. | State Mgmt | Admin | State event metadata | State event instance | Zonal events completed | State event configured | CLEAR | Critical |
| **REQ-STA-002** | §12, L186-187| System identifies eligible projects via approved qualification rule; authorized user registers. | State Mgmt | System / User | Zonal rankings, qualification rule | State event registrations | Zonal results published | Projects registered for state | AMBIGUOUS | Critical |
| **REQ-STA-003** | §12, L188-192| State evaluation preserves Project ID/QR; state juries evaluate, scores aggregated, results published. | State Mgmt | State Jury, Admin | State jury marks | State ranks, final awards | State registration complete | Final state winners declared | CLEAR | Critical |
| **REQ-PUB-001** | §13, L194-208| Public QR page loads without login; displays only approved fields; strictly redacts phone/email. | Privacy | Public Viewer | Project ID or QR scan | Public HTML profile | Project submitted | Zero PII leaked | CLEAR | Critical |
| **REQ-NOT-002** | §14, L213-227| Dispatches 10 system notifications across lifecycle via SMS/Email; logs attempts & delivery status. | Notifications | System | Notification events, templates | Dispatched SMS/Email records | Trigger condition met | Delivery status logged | CLEAR | High |
| **REQ-DSH-001** | §15, L228-239| Comprehensive dashboards with multi-level filters; exportable to Excel and PDF respecting RBAC. | Reporting | Admin, All | Filter criteria (zone, dist, status) | Rendered views, Excel, PDF | User authenticated | Exports generated | CLEAR | High |
| **REQ-AUD-001** | §16, L241-244| Audit trail for creation, edits, status, returns, registrations, role changes, scores, publication. | Audit / Sec | System | Actor, action, target, before/after | Immutable audit log record | State change executed | Audit log persisted | CLEAR | Critical |
| **REQ-NFR-001** | §16, L245 | Validate file types/sizes, scan uploads if supported, prevent unauthorized access to private files. | Security | System | Uploaded file stream | Stored file or rejection | File upload attempted | File secured | CLEAR | High |
| **REQ-NFR-002** | §16, L248 | Responsive layout for desktop, tablet, and mobile browsers. | Usability | System | Viewport dimensions | Optimized UI presentation | User accessing web app | Fluid UI rendered | CLEAR | High |
| **REQ-NFR-003** | §16, L251 | Enforce India Standard Time (IST / UTC+05:30) for all dates, schedules, deadlines, and logs. | System | System | System clock, event timestamps | Localized timestamps | Time comparison | Consistent temporal logic | CLEAR | Critical |

---

## 4. User Roles, Operational Profiles & Role Hierarchy Model

### 4.1 Role Hierarchy Architecture

```
┌─────────────────────────────────────────────────────────────────────────────┐
│                    ADMINISTRATIVE & GOVERNANCE HIERARCHY                    │
│                                                                             │
│                        ┌─────────────────────────┐                          │
│                        │       Super Admin       │                          │
│                        │ (System Apex & Master)  │                          │
│                        └────────────┬────────────┘                          │
│                                     │ Overlooks & Delegates                 │
│                                     ▼                                       │
│                        ┌─────────────────────────┐                          │
│                        │          Admin          │                          │
│                        │  - Validator Operations │                          │
│                        │  - Project Allocations  │                          │
│                        │  - Event & Jury Setup   │                          │
│                        │  - Result Publication   │                          │
│                        └────────────┬────────────┘                          │
│                                     │ Manages Accounts & Assigns Zones      │
│                                     ▼                                       │
│                        ┌─────────────────────────┐                          │
│                        │     Validator Role      │                          │
│                        │ (Zone Technical Review) │                          │
│                        │ (Approve/Return/Reject) │                          │
│                        └─────────────────────────┘                          │
└─────────────────────────────────────────────────────────────────────────────┘

┌─────────────────────────────────────────────────────────────────────────────┐
│                   INDEPENDENT OPERATIONAL & STAKEHOLDER PROFILES            │
│                 (Not hierarchically subordinate to Validators)              │
│                                                                             │
│  ┌───────────────────────┐  ┌───────────────────────┐  ┌──────────────────┐ │
│  │       Principal       │  │ Zonal Hosting Princip.│  │  Head of Section │ │
│  │ (Polytechnic-Scoped   │  │ (Zone Operational &   │  │  (HoS: Project & │ │
│  │  Read-Only Oversight) │  │  Venue Schedule View) │  │   Team Creator)  │ │
│  └───────────────────────┘  └───────────────────────┘  └─────────┬────────┘ │
│                                                                  │          │
│  ┌───────────────────────┐  ┌───────────────────────┐            │ Notified │
│  │      Jury Member      │  │     Public Viewer     │            ▼          │
│  │ (Assigned Rubric Eval;│  │ (Unauthenticated QR   │  ┌──────────────────┐ │
│  │  Independent Scoring) │  │  Sanitized Showcase)  │  │ Students & Mentor│ │
│  └───────────────────────┘  └───────────────────────┘  │ (Passive Alerts) │ │
│                                                        └──────────────────┘ │
└─────────────────────────────────────────────────────────────────────────────┘
```

#### Hierarchy Invariants:
1. **Administrative Line of Management:** Super Admin exercises global governance and master data authority; Admin manages Validator accounts, zone allocations, project assignments, event setups, and result publications; Validators perform zone-scoped technical reviews.
2. **Independent Functional Profiles:** Institutional leaders (Principal, Zonal Hosting Principal), departmental creators (HoS), event evaluators (Jury Members), students/mentors, and public viewers operate in distinct functional capacities and are **never placed underneath Validators**.

---

### 4.2 Detailed Role Profiles
- **Super Admin:** Global authority; edition creation, master catalog maintenance, zone configurations, 110-point rubric configuration, tie-breaking policy, user account provisioning/resets, audited emergency corrections.
- **Admin:** Operational authority; event schedule management, jury assignment to project sets, publishing results, compliance reporting, initiating score corrections, provisioning and assigning Validator accounts, and managing validation workload distribution. Admin does *not* make ordinary project validation decisions.
- **Validator (Proposed Operational Role — FIND-027):** Dedicated technical reviewer assigned to specific competition zones. Reviews submitted projects, makes validation decisions (`APPROVE`, `RETURN FOR CORRECTION`, `REJECT`), enters mandatory reasons, and views assigned review history.
- **Head of Section (HoS):** Academic department lead; project ideation, student team assembly (3–5 students), mentor assignment, idea validation, weekly progress submissions, prototype milestone declaration, zonal event registration, correction resubmission.
- **Principal:** College head; strictly read-only institutional dashboard; tracks project volume, overdue weekly reports, milestone achievements, registration statuses, and published ranks.
- **Zonal Hosting Principal:** Zonal venue host; read-only access to assigned zone's registrations, stall requirements, schedule, evaluation progress, and published results.
- **Jury Member:** Evaluator; views assigned projects, completes 8-criterion score cards (0 to max, raw total 110), enters remarks, saves drafts, declares conflicts of interest, and permanently locks submitted evaluations.
- **Public Viewer:** External audience; scans QR code or visits URL; views sanitized public project profile without login; zero PII access.
- **Student Members (Passive):** Receives SMS/Email with Project ID and QR link; no system login.
- **Faculty Mentor (Passive):** Receives project alerts; no system login.

---

### 4.3 Proposed Permission Matrix — Pending Department Approval

The matrix below reflects the unified operational permissions enforcing the Validator role separation where **Admins and Super Admins do not make ordinary validation decisions**. This represents a **proposed model pending formal departmental approval**:

| Functional Domain / Action | Super Admin | Admin | Validator | Head of Section | Principal | Zonal Host Principal | Jury Member | Public Viewer |
| :--- | :---: | :---: | :---: | :---: | :---: | :---: | :---: | :---: |
| **Configure Editions & Zones** | **C / R / U** | R | No | No | No | No | No | No |
| **Manage Institution Master Data** | **C / R / U / D** | R | No | No | No | No | No | No |
| **Provision User Accounts** | **C / R / U / D** | R / Reset | No | No | No | No | No | No |
| **Manage Validator Accounts & Zones**| **C / R / U / D** | **C / R / U** | No | No | No | No | No | No |
| **Assign Project to Validator** | No | **Execute** | No | No | No | No | No | No |
| **Monitor Validation Workloads** | Full R | Full R | R (Own Queue) | No | No | No | No | No |
| **Create / Draft Project** | No | No | No | **C / R / U** (Own) | No | No | No | No |
| **Submit Project Idea** | No | No | No | **Execute** (Own) | No | No | No | No |
| **Validate Project (Approve)** | **No** | **No** | **Execute** (Zone) | No | No | No | No | No |
| **Validate Project (Return)** | **No** | **No** | **Execute** (Zone) | No | No | No | No | No |
| **Validate Project (Reject Terminal)**| **No** | **No** | **Execute** (Zone)* | No | No | No | No | No |
| **Exceptional Validation Override** | *Pending* | *Pending* | No | No | No | No | No | No |
| **Submit Weekly Progress Updates** | No | No | No | **C / R / U** (Own) | No | No | No | No |
| **View Institutional Dashboard** | Full R | Full R | No | R (Own Section) | **R (Own Inst)** | No | No | No |
| **View Zonal Operational Lists** | Full R | Full R | R (Own Zone) | No | No | **R (Own Zone)** | No | No |
| **Register for Zonal Event** | No | No | No | **Execute** (Own) | No | No | No | No |
| **Assign Juries to Projects** | **C / R / U / D** | **C / R / U / D** | No | No | No | No | No | No |
| **Declare Conflict of Interest** | No | No | No | No | No | No | **Execute** | No |
| **Evaluate & Submit Marks (110)** | No | No | No | No | No | No | **C / Lock** (Assigned) | No |
| **Directly Overwrite Jury Marks** | **BLOCKED** | **BLOCKED** | **BLOCKED** | **BLOCKED** | **BLOCKED** | **BLOCKED** | **BLOCKED** | **BLOCKED** |
| **Request Score Correction** | **Execute** | **Execute** | No | No | No | No | No | No |
| **Approve Score Correction** | **Approve** | No | No | No | No | No | No | No |
| **Publish Event Results** | **Publish** | **Publish** | No | No | No | No | No | No |
| **View Public QR Profile** | Full R | Full R | Full R | Full R | Full R | Full R | Full R | **R (Redacted)** |
| **Export Official Reports** | Full Export | Full Export | Scoped Export | Scoped Export | Scoped Export | Scoped Export | No | Redacted Export |

*\*Note on Rejection Authority:* In the proposed model, Validators execute the terminal `REJECT` action; however, whether an individual Validator possesses final unilateral rejection authority or whether rejection requires secondary Admin concurrence remains pending departmental confirmation under **DEC-028**.

---

## 5. Project Validation State Machine & Workflows

### 5.1 Validation State Machine Architecture
To incorporate mandatory validation while preserving competition progression, the conceptual workflow defines discrete validation states:

```
  ┌───────────────┐
  │     DRAFT     │
  └───────┬───────┘
          │ HoS Submits Project
          ▼
  ┌────────────────────────────────────────────────────────┐
  │              SUBMITTED / PENDING_VALIDATION            │
  └───────┬───────────────────────┬────────────────┬───────┘
          │                       │                │
          │ Validator             │ Validator      │ Validator
          │ APPROVE               │ RETURN         │ REJECT* [Proposed]
          ▼                       ▼                ▼
  ┌───────────────┐       ┌───────────────┐┌───────────────┐
  │   APPROVED    │       │ RETURNED_FOR_ ││   REJECTED    │
  └───────┬───────┘       │  CORRECTION   ││  (TERMINAL)   │
          │               └───────┬───────┘└───────────────┘
          │                       │ HoS Edits & Resubmits
          │                       ▼
          │               ┌────────────────────────────────┐
          │               │ RESUBMITTED / PENDING_REVAL    │
          │               └───────┬───────────────┬────────┘
          │                       │ Re-validation │ Re-validation
          │                       │ APPROVE       │ REJECT*
          │                       ├───────────────┼────────┐
          │                       ▼                        ▼
          │               ┌───────────────┐        ┌───────────────┐
          └──────────────►│   APPROVED    │        │   REJECTED    │
                          └───────┬───────┘        └───────────────┘
                                  │
                                  ▼
                   [Weekly Progress Monitoring &
                    Zonal Event Eligibility Gates]
```

### 5.2 Permitted Transition Rules & Invariants
1. **DRAFT $\rightarrow$ SUBMITTED / PENDING_VALIDATION:** HoS completes all mandatory fields, enters 3–5 students, assigns 1 mentor, and confirms idea validation. Generates permanent Project ID and public QR code.
2. **SUBMITTED $\rightarrow$ APPROVED:** Validator confirms project meets academic guidelines. Records `validator_id`, `submission_version_id`, timestamp, and approval remarks. Project advances to weekly progress monitoring and becomes eligible for zonal registration upon prototype completion.
3. **SUBMITTED $\rightarrow$ RETURNED_FOR_CORRECTION:** Validator provides mandatory return remarks. Project returns to HoS dashboard for correction. Records `validator_id`, `submission_version_id`, and timestamp.
4. **SUBMITTED $\rightarrow$ REJECTED (TERMINAL):** Validator determines project is disqualified, fraudulent, or fundamentally unviable. Rejection is **terminal and permanent within the standard competition workflow**. The project cannot be edited, cannot be resubmitted, and cannot be reopened through the normal workflow. The standard competition workflow provides no appeal or reopening path; any separate extraordinary appeal, grievance redressal, or exceptional review policy outside the standard workflow is currently unspecified and requires departmental clarification.
5. **RETURNED_FOR_CORRECTION $\rightarrow$ RESUBMITTED / PENDING_REVALIDATION:** HoS updates information and resubmits. Re-enters validation queue as `RESUBMITTED / PENDING_REVALIDATION`.
6. **RESUBMITTED $\rightarrow$ APPROVED / REJECTED / RETURNED_FOR_CORRECTION:** Validator evaluates resubmission with full access to prior review history linked by `submission_version_id`.

### 5.3 Core Validation Invariants
- **Non-Bypassable Gate:** No project can proceed to zonal registration without reaching `APPROVED` status.
- **Rejection Immutability:** A `REJECTED` project cannot transition to any other state under any normal operational workflow.
- **Atomic Concurrency Protection:** Only one Validator can open and review a project at any given moment. Concurrent conflicting decisions are transactionally blocked.
- **Full History Retention:** Every submission snapshot (`submission_version_id`), return reason, resubmission timestamp, and validation decision must be preserved in immutable history tables recording `validator_id`.

---

## 6. Admin Validation Capacity, Distribution and Workload Management

The Department anticipates **500 to 1,000 total project submissions** across the state. A single administrator cannot manually validate this volume without causing catastrophic bottlenecks.

### 6.1 Recommended Starting Staffing Model & Mathematical Capacity
- **Working Days vs. Calendar Days:** The capacity model is calibrated on **working days** (Monday through Saturday, excluding Sundays and state holidays). A 7-working-day review window spans 8 to 9 calendar days.
- **Productive Review Hours:** Each Validator is assumed to perform 6 hours of productive technical evaluation per working day (accounting for breaks and administrative logging).
- **Mathematical Sizing Formula:**

$$\text{Total Review Effort (Hours)} = \frac{N \times t_{\text{avg}}}{60}$$

$$\text{Required FTE Validators} = \frac{\text{Total Review Effort (Hours)}}{\text{Working Days} \times \text{Productive Hours/Day}}$$

#### Capacity Matrix Across Submissions & Review Durations:

| Total Submissions ($N$) | Avg Review Time ($t_{\text{avg}}$) | Total Review Effort | Available Working Days | Productive Hours/Day | Total Hours/Validator | Required FTE Validators |
| :---: | :---: | :---: | :---: | :---: | :---: | :---: |
| **500 Projects** | 15 minutes | 125.0 hours | 5 working days | 5.0 hours/day | 25.0 hours | **5.0 FTEs** |
| **500 Projects** | 25 minutes | 208.3 hours | 5 working days | 5.0 hours/day | 25.0 hours | **8.3 FTEs** |
| **750 Projects** | 20 minutes | 250.0 hours | 5 working days | 5.0 hours/day | 25.0 hours | **10.0 FTEs** |
| **1,000 Projects** | 15 minutes | 250.0 hours | 7 working days | 6.0 hours/day | 42.0 hours | **6.0 FTEs** |
| **1,000 Projects** | **25 minutes** | **416.7 hours** | **7 working days** | **6.0 hours/day** | **42.0 hours** | **9.92 $\approx$ 10.0 FTEs** |
| **1,000 Projects** | 30 minutes | 500.0 hours | 5 working days | 6.0 hours/day | 30.0 hours | **16.7 FTEs** |

> [!IMPORTANT]
> **Staffing Capacity Finding:** For the target scenario of **1,000 project submissions** with an average review duration of **25 minutes** over **7 working days** (6 productive hours/day), approximately **10 full-time equivalent (FTE) Validators** are mathematically required ($416.67 \text{ hours} \div 42 \text{ hours} \approx 9.92$). The earlier assumption of 6 primary validators + 1–2 backups (total 7–8) is **insufficient** for this peak workload, as it leaves an operational shortfall of 80 to 120 review hours. Staffing must be established dynamically based on actual submission volume, zone distribution, and agreed validation SLAs.

---

### 6.2 Comparison of Validation Allocation Strategies

| Strategy | Operational Workflow | Advantages | Disadvantages | Suitability for 500–1,000 Projects |
| :--- | :--- | :--- | :--- | :--- |
| **1. Pure Zone-Based Allocation** | Projects auto-routed strictly to the validator assigned to the project's zone. | High institutional familiarity; clear administrative accountability. | Severe workload imbalance if Zone 1 receives 300 projects while Zone 6 receives 50. | Medium (Vulnerable to regional bottlenecks). |
| **2. District-Based Allocation** | Validators assigned specific districts within zones. | Fine-grained regional distribution. | Highly complex management overhead across 14+ districts. | Low (Excessive administrative fragmentation). |
| **3. Round-Robin Allocation** | Projects distributed sequentially across all available validators statewide. | Perfect numerical distribution across validators. | Destroys regional familiarity; validators must navigate institutions across all 6 zones. | Medium (Lacks regional context). |
| **4. Least-Pending Workload** | Incoming projects auto-assigned to the validator with the fewest pending reviews. | Dynamically balances validator queues in real time. | Fast reviewers penalized with more work; potential cross-zone confusion. | Medium-High. |
| **5. Shared Queue with Claim** | Projects sit in an unassigned pool; validators claim projects on demand. | High validator autonomy; zero queue starvation. | "Cherry-picking" of easy projects; difficult or technical projects languish unreviewed. | Low (High risk of delayed reviews). |
| **6. Proposed Hybrid Model** | **Zone-aligned primary queues with workload balancing and floating backup claims (Pending DEC-026).** | **Balances regional accountability with dynamic load leveling. Floating validators absorb spikes.** | **Requires clear claim-locking and reassignment governance.** | **HIGH (Optimal for 500–1,000 project volume).** |

---

### 6.3 Concurrency, Assignment Safety & Cross-Zone Authorization Authority
To prevent race conditions and maintain strict multi-tenant zone isolation:
- **Atomic Claim / Open Lock:** When a Validator opens a project for review, the system acquires an exclusive temporary review lock (`claimed_by_validator_id`, `claimed_at`, `lock_expires_at`).
- **Duplicate Decision Prevention:** Database-level conditional updates (`UPDATE projects SET status = 'APPROVED' WHERE id = :id AND status = 'SUBMITTED'`) ensure that if two reviews overlap, exactly one succeeds and the second receives an explicit concurrency error.
- **Ordinary Admin Cross-Zone Authorization:** Floating backup Validators do *not* possess global cross-zone visibility by default. An Admin can grant temporary cross-zone review authorization to designated floating backup Validators within established operational parameters (with audit log, specific target zone, and expiry timestamp).
- **Exceptional Super Admin Authority:** Super Admin maintains system-wide, global override authority to intervene across any zone, reassign validators or projects unconditionally, and revoke temporary grants during operational crises. Both authorization types require complete immutable audit logging (`authorized_by_admin_id`, `validator_id`, `target_zone_id`, `reason`, `granted_at`, `expires_at`).

---

### 6.4 Validation Workload Dashboard Specifications
The operational dashboard must provide real-time metrics filterable by Zone, Institution, and Validator:
- **Statewide Queue Metrics:** Total Submitted, Total Pending Validation, Total Under Review, Total Approved, Total Returned, Total Rejected, Total Resubmitted.
- **Queue Health & Aging:** Projects Pending $>24$ Hours, Projects Pending $>48$ Hours (Overdue SLA).
- **Validator Productivity:** Average Validation Turnaround Time (hours), Approval/Return/Rejection ratio per validator.
- **Zone Workload Distribution:** Visual load-balance chart comparing pending projects across all six zones.

---

### 6.5 Validation Service-Level Policy (Decision DEC-023)
The Department must formally define operational SLAs for the validation gate:
- **Initial Validation Window:** Maximum hours permitted from submission to validation decision (e.g., 48 hours or 72 hours).
- **Revalidation Window:** Maximum hours permitted to validate a resubmission (e.g., 24 hours).
- **Calendar Basis:** Does the SLA clock pause on Sundays and public holidays, or run continuously in IST?
- **Automated Escalation:** If a project remains unassigned or pending past the SLA threshold, does it automatically alert the Super Admin for emergency reassignment?

---

## 7. Architectural Deep Dives & Technical Review Corrections

### 7.1 Edition-Scoped Zone Topology & Completeness Validation (FIND-002, DEC-019)
- **Composite Unique Constraint:** Schema includes `EditionZone` and `EditionDistrictZoneMapping` with `UNIQUE (edition_id, district_id)`.
- **Pre-Activation Completeness Verification:** A unique constraint alone prevents a district from belonging to multiple zones, but does *not* guarantee that all participating districts are mapped. The system must enforce a pre-activation validation check ensuring **every active participating district has exactly one valid mapping record** before the Super Admin can activate the academic edition.

### 7.2 Project ID Concurrency & Sequence Gap Semantics (FIND-003, DEC-011)
- **Atomic Generation:** Project IDs (`26-PTC-[ZONECODE]-[SEQ]`) are allocated using database sequence objects or row-level locked counters.
- **Sequence Gaps $\ne$ ID Reuse:** If a transaction rolls back, or if a project is subsequently marked `REJECTED` or `WITHDRAWN`, a gap in the numeric sequence may occur. **A sequence gap does not constitute ID reuse.** The FRS invariant ("Project IDs shall never be reused") is strictly preserved because the allocated ID is never reassigned to another project.

### 7.3 Status, Milestone, and Progress Separation (FIND-004, DEC-014)
The conceptual model strictly separates:
1. `lifecycle_status`: Macro competition state (`DRAFT`, `SUBMITTED`, `APPROVED`, `RETURNED_FOR_CORRECTION`, `REJECTED`, `ZONAL_REGISTERED`, `STATE_QUALIFIED`, `COMPLETED`).
2. `weekly_operational_status`: Ongoing technical state (`UNDER_PROCESS`, `PROTOTYPE_IN_PROGRESS`, `READY_FOR_EXHIBITION`).
3. `project_milestones`: Persistent milestone records (`Functional Prototype Built`).
4. `project_status_history`: Complete append-only transition audit log.

### 7.4 Weekly Reporting Periods & Overdue Tracking (FIND-005, DEC-013)
- **The `ReportingPeriod` Entity:** Rather than relying solely on `last_progress_update_at`, the system introduces explicit `ReportingPeriod` records defining discrete weekly windows ($T_{\text{start}}$ to $T_{\text{end}}$).
- **Independent Period Compliance:** Each active project must have a matching `WeeklyProgressUpdate` record linked to each closed `ReportingPeriod`. A late submission in Week 4 **does not silently clear or hide a missed submission in Week 3**. Overdue metrics reflect cumulative reporting compliance.

### 7.5 Scoring Precision & Exact Rational Arithmetic (FIND-006, DEC-015)
- **Exact Numeric Storage:** Raw criterion marks are stored as exact integers or bounded decimals.
- **Exact Rational Ranking:** Arithmetic mean of jury scores $\bar{S} = \frac{\sum S_i}{N_{\text{juries}}}$. Storing averages in fixed-precision decimals (e.g. `NUMERIC(12, 6)`) can truncate repeating fractions (e.g. $\frac{310}{3} = 103.333333...$).
- **Cross-Multiplication Comparison:** For deterministic tie-breaking and rank sorting between two projects with mean scores $\frac{S_1}{N_1}$ and $\frac{S_2}{N_2}$, the ranking engine performs exact integer/rational cross-multiplication:

$$\text{Compare } (S_1 \times N_2) \quad \text{with} \quad (S_2 \times N_1)$$

- **Presentation Layer Rounding:** Display values are rounded to exactly two decimal places (`NUMERIC(5, 2)`) strictly at the user interface boundary.
- **No Score Normalization:** In compliance with FRS §11.2, raw arithmetic mean scoring is strictly preserved; score normalization is prohibited without written departmental approval.

### 7.6 Score Correction Segregation of Duties (FIND-009, DEC-017)
- **Dual-Control Principle:** An Admin can *request* a score correction, but the requester and approver must be **distinct individuals**. Approval authority must be explicitly assigned.
- **Immutable Score History:** The original evaluation record is retained in `ScoreCorrectionHistory`; recalculated ranks are tagged with the correction audit ID.

### 7.7 Public QR Security & Protection Against Enumeration (FIND-010, FIND-011, DEC-018)
- **Permanent Public Slug:** Public QR URLs decouple from internal database UUIDs.
- **Rate-Limiting & Capacity Testing:** Public endpoints enforce rate-limiting parameters validated through capacity and security penetration testing, rather than unverified arbitrary thresholds.
- **Protected Storage for Media:** Project attachments are stored in private, access-controlled storage buckets. Approved public media is served via short-lived, signed URLs to prevent unauthorized hotlinking and scraping.

### 7.8 Account Security Specifications (FIND-016)
- Operational parameters (session idle timeouts, token refresh lifecycles, concurrent session limits, and password complexity rules) are formally cataloged as security requirements requiring departmental policy sign-off, avoiding unverified arbitrary values.

### 7.9 Asynchronous Notification Architecture (FIND-019)
- Notification processing is defined by functional capabilities (asynchronous queuing, delivery attempt logging, exponential backoff retries, failure alerting, and idempotency) without locking in premature implementation technologies.

### 7.10 Duplicate Project Detection Policy (FIND-020, DEC-021)
- Duplicate detection requirements are formalized under **DEC-021**, addressing student ID collisions, title similarity, abstract similarity, institution-wide vs. statewide scope, and mandatory administrative override justifications.

---

## 8. Non-Functional Requirement Analysis

### 8.1 Security & Data Integrity
- **Mandatory Server-Side Scoping:** All database queries must enforce `role`, `institution_id`, `section_id`, and `zone_id` filters in the ORM/service layer. Client-side UI hiding is strictly decorative.
- **Immutable Score Locking:** Submitted jury score sheets must be transactionally locked. Direct `UPDATE` statements on submitted scores are prohibited; all adjustments must generate audit records via the score-correction workflow.
- **Audit Log Fidelity:** Audit logs must capture `actor_id`, `client_ip`, `timestamp_ist`, `action`, `resource_type`, `resource_id`, `before_state_json`, and `after_state_json`.

### 8.2 Temporal Consistency
- **India Standard Time (IST / UTC+05:30):** All event schedules, registration window boundaries, weekly progress cutoffs, and audit records must be calculated and displayed in IST. The system must prevent server timezone drift from affecting deadline evaluations.

### 8.3 Performance & Scalability Targets
- **High Concurrency Jury Evaluation:** The system must support at least 100 concurrent jury members entering marks during live exhibition hours without database lock escalation or table contention.
- **Public Traffic Spikes:** The public QR endpoint must handle at least 5,000 requests per minute with sub-200ms latency, utilizing HTTP caching and sanitized read replicas.

---

## 9. Business Workflows & Mermaid Diagrams

### 9.1 Project Submission & Validator Review Workflow (H1)

```mermaid
flowchart TD
    Start([HoS Authenticated]) --> CreateProj[HoS Creates Project Record]
    CreateProj --> AddTeam[Add 3 to 5 Students & Assign 1 Mentor]
    AddTeam --> FillDetails[Enter Title, Problem, Solution, Objectives, Abstract, Discipline]
    FillDetails --> AttachMedia[Upload Optional Project Deck & Media]
    AttachMedia --> Submit[HoS Submits Project Idea]
    Submit --> GenID[Atomic Generation: Permanent Project ID & QR Code]
    GenID --> StatusSubmit[Status: 'SUBMITTED / PENDING_VALIDATION']
    StatusSubmit --> QueueVal[Project Enters Zone Validation Queue]
    QueueVal --> ValidatorReview[Authorized Validator Claims Project Review Lock]
    ValidatorReview --> Decision{Validator Decision}
    
    Decision -- APPROVE --> ApproveProj[Status: 'APPROVED']
    ApproveProj --> LogApprove[Record Decision, Validator ID, Version ID, Timestamp IST]
    LogApprove --> NextStage[Advance to Weekly Monitoring & Zonal Prereqs]
    
    Decision -- RETURN FOR CORRECTION --> ReturnProj[Status: 'RETURNED_FOR_CORRECTION']
    ReturnProj --> LogReturn[Record Mandatory Reason, Validator ID, Version ID]
    LogReturn --> NotifyHoS[Notify HoS with Correction Instructions]
    NotifyHoS --> HoSEdit[HoS Edits Requested Fields]
    HoSEdit --> Resubmit[HoS Resubmits Project]
    Resubmit --> StatusResubmit[Status: 'RESUBMITTED / PENDING_REVALIDATION']
    StatusResubmit --> QueueVal
    
    Decision -- REJECT --> RejectProj[Status: 'REJECTED (TERMINAL)* [Proposed DEC-028]']
    RejectProj --> LogReject[Record Mandatory Reason, Validator ID, Version ID]
    LogReject --> TerminalLock[Lock Project: No Edits, No Resubmission, No Reopening in Normal Workflow]
    TerminalLock --> EndReject([Terminal Rejection Logged])
```

---

### 9.2 Admin Workload Management & Dynamically Sized Allocation (H2)

```mermaid
flowchart TD
    Submissions([Incoming Project Submissions 500 - 1,000]) --> SuperAdmin[Super Admin System Oversight & Monitoring]
    Submissions --> AdminMgr[Admin Manages Allocation & Monitors Queues]
    AdminMgr --> ZoneRouter[Proposed Automated Queue Routing Pending DEC-026 Confirmation]
    
    ZoneRouter --> Q1[Zone 1 Queue]
    ZoneRouter --> Q2[Zone 2 Queue]
    ZoneRouter --> Q3[Zone 3 Queue]
    ZoneRouter --> Q4[Zone 4 Queue]
    ZoneRouter --> Q5[Zone 5 Queue]
    ZoneRouter --> Q6[Zone 6 Queue]
    
    Q1 --> PrimaryPool[Primary Zone Validators V1 to V6]
    Q2 --> PrimaryPool
    Q3 --> PrimaryPool
    Q4 --> PrimaryPool
    Q5 --> PrimaryPool
    Q6 --> PrimaryPool
    
    AdminMgr -.->|Ordinary Cross-Zone Grant: Target Zone, Audit Log & Expiry| CrossAuth[Temporary Floating Authorization]
    SuperAdmin -.->|Exceptional Global Override Authority| CrossAuth
    
    CrossAuth --> FloatPool[Dynamically Sized Floating Pool V7 to V10+ ~10 FTE Total for 1k Peak]
    
    FloatPool -.->|Absorbs Regional Spikes| Q1
    FloatPool -.->|Absorbs Regional Spikes| Q3
    
    PrimaryPool --> AtomicLock[Acquire Temporary Exclusive Review Claim Lock]
    FloatPool --> AtomicLock
    
    AtomicLock --> PreventDouble[Prevent Duplicate / Conflicting Decisions]
    PreventDouble --> FinalDecision[Commit Decision: Validator ID, Version ID & Timestamp]
```

---

### 9.3 Validation State Machine Transition Matrix (H3)

```mermaid
stateDiagram-v2
    [*] --> DRAFT : HoS Creates Draft
    DRAFT --> SUBMITTED : HoS Submits (Atomic ID & QR Generated)
    
    SUBMITTED --> APPROVED : Validator Approves
    SUBMITTED --> RETURNED_FOR_CORRECTION : Validator Returns (Mandatory Reason)
    SUBMITTED --> REJECTED : Validator Rejects (Mandatory Reason)
    
    RETURNED_FOR_CORRECTION --> RESUBMITTED : HoS Edits & Resubmits
    
    RESUBMITTED --> APPROVED : Validator Approves Resubmission
    RESUBMITTED --> RETURNED_FOR_CORRECTION : Validator Returns Again
    RESUBMITTED --> REJECTED : Validator Rejects Resubmission
    
    APPROVED --> REGISTERED_FOR_ZONAL : Prototype Built & Window Open
    
    REJECTED --> [*] : TERMINAL (No Edits, No Resubmission, No Normal Reopening)
    REGISTERED_FOR_ZONAL --> [*] : Advances to Competition Stages
```

---

## 10. Conceptual Data Model & Entity Enhancements

To fully support the enforced Validator operational model, multi-tenant zone scoping, and resubmission traceability, the conceptual entity architecture incorporates the following structures:

```mermaid
erDiagram
    EDITION ||--o{ EDITION_ZONE : defines
    EDITION_ZONE ||--o{ EDITION_DISTRICT_ZONE_MAPPING : allocates
    DISTRICT ||--o{ EDITION_DISTRICT_ZONE_MAPPING : maps_to
    DISTRICT ||--o{ INSTITUTION : contains
    INSTITUTION ||--o{ DEPARTMENT : offers
    DEPARTMENT ||--o{ SECTION : divides
    INSTITUTION ||--o{ USER : employs
    SECTION ||--o{ PROJECT : originates
    PROJECT ||--|{ STUDENT_MEMBER : includes
    PROJECT ||--|| MENTOR : guided_by
    PROJECT ||--o{ PROJECT_MEDIA : attaches
    PROJECT ||--o{ WEEKLY_PROGRESS_UPDATE : logs
    REPORTING_PERIOD ||--o{ WEEKLY_PROGRESS_UPDATE : tracks
    PROJECT ||--o{ PROJECT_MILESTONE : achieves
    PROJECT ||--o{ PROJECT_STATUS_HISTORY : transitions
    USER ||--|| VALIDATOR : acts_as
    VALIDATOR ||--o{ VALIDATOR_ZONE_ASSIGNMENT : receives_zone_auth
    EDITION_ZONE ||--o{ VALIDATOR_ZONE_ASSIGNMENT : scopes
    PROJECT ||--o{ PROJECT_VALIDATION_ASSIGNMENT : assigned_for_review
    VALIDATOR ||--o{ PROJECT_VALIDATION_ASSIGNMENT : reviews
    PROJECT ||--o{ PROJECT_VALIDATION_HISTORY : records_decision
    VALIDATOR ||--o{ PROJECT_VALIDATION_HISTORY : decides
    PROJECT_STATUS_HISTORY ||--o{ PROJECT_VALIDATION_HISTORY : reviews_version
    EVENT ||--o{ EVENT_REGISTRATION : registers
    PROJECT ||--o{ EVENT_REGISTRATION : enters
    EVENT ||--o{ JURY_ASSIGNMENT : allocates
    USER ||--o{ JURY_ASSIGNMENT : serves
    JURY_ASSIGNMENT ||--o{ EVALUATION : submits
    EVALUATION ||--|{ CRITERION_SCORE : details
    PROJECT ||--o{ SCORE_CORRECTION_REQUEST : audits
```

### Conceptual Entity Justification & Domain Boundaries:
1. **`Validator`:** Represents an authorized technical evaluator account provisioned and managed by Admins.
2. **`ValidatorZoneAssignment` (Validator-to-Zone Authorization):** Scopes a Validator to an authorized zone (`edition_zone_id`). Supports temporary floating cross-zone authorizations granted by Admin via `is_temporary_floating`, `authorized_by_admin_id`, and `expires_at`, with full audit history.
3. **`ProjectValidationAssignment` (Project-to-Validator Assignment):** Tracks operational project routing and atomic exclusive review claim locks (`claimed_by_validator_id`, `claimed_at`, `lock_expires_at`).
4. **`ProjectValidationHistory` (Validation Decision History):** Immutably logs every validation attempt. **Must explicitly record `submission_version_id`** (referencing the exact snapshot/version in `ProjectStatusHistory`), alongside `validator_id`, `review_cycle_number`, decision (`APPROVE`, `RETURN_FOR_CORRECTION`, `REJECT`), mandatory remarks, and timestamp (IST).
5. **`ProjectStatusHistory` (Submission & Resubmission History):** Tracks the overall project lifecycle transitions from the HoS perspective, preserving all submission versions, snapshots, and timestamps.
6. **`EditionZone` & `EditionDistrictZoneMapping`:** Decouples zones from permanent district tables, supporting dynamic re-zoning per academic year while preserving historical competition records.
7. **`ReportingPeriod`:** Tracks discrete reporting weeks ($T_{\text{start}}$ to $T_{\text{end}}$), allowing independent overdue calculations without relying on `last_progress_update_at`.

---

## 11. Finding Traceability Matrix (FIND-001 to FIND-027)

| Finding ID | Finding Description | Source / FRS Section | Technical & Operational Impact | Recommended Solution | Decision Required |
| :--- | :--- | :--- | :--- | :--- | :---: |
| **`FIND-001`** | **Requirement Inventory Count Correction** | Complete FRS text | Preliminary count stated 48; actual count is exactly 50 unique REQ IDs. | Re-baseline inventory to exactly 50 validated requirements across 22 categories. | Completed / Verified |
| **`FIND-002`** | **Dynamic Edition-Scoped Zone Architecture** | §4.1 (L57), §9.1 | Static `District.zone_id` corrupts historical rankings when districts are re-zoned in future years. | Introduce `EditionZone` and `EditionDistrictZoneMapping` with `UNIQUE(edition_id, district_id)` + completeness check. | **DEC-019** |
| **`FIND-003`** | **Project ID Generation Concurrency Risks** | §6 (L92-94) | Application-level counting (`COUNT(*) + 1`) causes race conditions, duplicate IDs, and rollbacks. | Use database-enforced atomic sequences or table locks (`SELECT ... FOR UPDATE`) per zone. Gaps $\ne$ reuse. | **DEC-011** |
| **`FIND-004`** | **Decoupling Status, Weekly Progress, and Milestones**| §7.2 (L108-124) | Storing 14 statuses and prototype milestone in one column causes milestone loss on subsequent updates. | Decouple administrative lifecycle status, weekly progress status, and persistent milestone flags. | **DEC-014** |
| **`FIND-005`** | **Unspecified Weekly Progress Cadence Rules** | §7.1, §7.2 (L126) | Ambiguity around week boundaries, multiple submissions, editing, and overdue calculations. | Implement `ReportingPeriod` entity and append-only update history; track missed periods independently. | **DEC-013** |
| **`FIND-006`** | **Floating-Point Precision Risks in Ranking** | §11.2 (L179) | Binary float arithmetic causes rounding inaccuracies and arbitrary rank sorting in close competitions. | Store exact marks; rank via exact rational cross-multiplication; round display to 2 decimals. | **DEC-015** |
| **`FIND-007`** | **Raw Arithmetic Mean vs. Scoring Normalization** | §11.2 (L179) | FRS mandates raw arithmetic mean; subjective jury scoring variances may introduce panel bias. | Preserve raw arithmetic mean as mandated; do NOT introduce normalization without written approval. | **DEC-002** |
| **`FIND-008`** | **Jury Conflict of Interest Process Gaps** | §10.2 (L155) | FRS lacks procedure for mandatory pre-disclosure and handling conflicts discovered post-scoring. | Enforce mandatory pre-evaluation conflict disclosure screen; route conflicts to Admin reassignment. | **DEC-016** |
| **`FIND-009`** | **Segregation of Duties in Score Corrections** | §11.3 (L183) | An Admin could potentially self-approve unauthorized mark adjustments unless roles are segregated. | Enforce two-person rule: Admin requests correction; Super Admin (or distinct Senior Admin) approves. | **DEC-017** |
| **`FIND-010`** | **Public QR Page Privacy & Name Visibility** | §13 (L194-208), §19 | FRS leaves public display of student/mentor names unapproved; risks privacy breaches. | Default to minimum disclosure (redact names) until Department provides explicit written consent. | **DEC-006**, **DEC-018** |
| **`FIND-011`** | **Public Endpoint Scraping & Enumeration Risk** | §6, §13 | Sequential Project IDs allow automated scraping of all project profiles and media across the state. | Apply rate limiting tested for capacity; use permanent public slugs; store media in private buckets with short TTLs. | **DEC-018** |
| **`FIND-012`** | **Role & Permission Matrix Inconsistencies** | §3, §4.1, §10.2 | Conflicting statements regarding user provisioning, jury assignment, and result publication rights. | Propose a unified permission matrix clearly labeled as pending departmental approval. | Proposed Matrix |
| **`FIND-013`** | **Conflation of Admin and Principal Approvals** | §5.3 (L90), §8 (L129)| Treating Admin and Principal approvals as one mechanism causes workflow blocking and confusion. | Decouple mandatory validation from optional Principal oversight. | **DEC-020** |
| **`FIND-014`** | **Unresolved State Qualification Quotas & Ties** | §12 (L193), §19 | FRS explicitly omits whether Top N per zone, category winners, or score cutoffs advance to State. | Architect configurable qualification engine; require Department to approve exact quota and tie rules. | **DEC-005** |
| **`FIND-015`** | **Ambiguity in 7-Day Zonal Registration Window** | §9.2 (L134), §19 | "Exactly 7 calendar days before event" lacks hour/minute/second boundary definitions in IST. | Require Super Admin to configure explicit ISO opening and closing datetimes in IST. | **DEC-007** |
| **`FIND-016`** | **Missing User Account Lifecycle Specifications** | §4.2 (L62) | FRS omits password reset flows, session timeout durations, and concurrent login prevention. | Identify session parameters, token lifecycles, and recovery workflows as security requirements. | Gap / Architecture |
| **`FIND-017`** | **Missing Team Member Substitution Policy** | §5.1, §5.2 | No mechanism defined for student dropouts or illness occurring between submission and zonal event. | Define formal substitution amendment workflow requiring HoS justification and Admin approval. | **DEC-012** |
| **`FIND-018`** | **Omission of Automated Certificate Generation** | Entire FRS | FRS v1.0 completely omits participant/winner certificate generation and digital QR verification. | Propose retaining QR-verifiable vector PDF certificate engine as an optional platform capability. | **DEC-010** |
| **`FIND-019`** | **Notification Delivery Tracking & Retry Deficits** | §14 (L213-227) | FRS requires logging notification delivery but omits retry queues and failure alert mechanisms. | Document functional requirements: async processing, delivery logs, retries, and idempotency. | Gap / Architecture |
| **`FIND-020`** | **Undefined Duplicate Detection Criteria** | §5.3 (L89) | "Flag likely duplicates" lacks concrete technical criteria (student collision vs. title similarity). | Formalize duplicate triggers: student ID collision, title similarity, abstract similarity, scope, override. | **DEC-021** |
| **`FIND-021`** | **Mandatory Validation Supersedes Optional Rule** | Directive A1 | FRS §5.3 (REQ-PRJ-008) made approval optional; officials confirmed it is mandatory for 100% of projects. | Update REQ-PRJ-008 to reflect mandatory validation; record contradiction awaiting written FRS v1.1. | **CONFIRMED** |
| **`FIND-022`** | **Finality of Rejection (Terminal State)** | Directive A3 | FRS lacked clear terminal rejection rules; officials confirmed rejection is permanent (no normal reopening). | Implement `REJECTED` as a terminal state with no normal reopening or resubmission paths. | **CONFIRMED** |
| **`FIND-023`** | **Validation Workload Bottleneck Risk** | Capacity Analysis | 500–1,000 project submissions will overwhelm a single administrator, causing event delays. | Implement dynamically sized staffing (~10 FTEs for 1k peak @ 25 min review over 7 working days). | **DEC-022**, **DEC-030** |
| **`FIND-024`** | **Concurrent Validation & Duplicate Decisions** | Concurrency Analysis | Multiple validators reviewing the same project can issue conflicting decisions. | Implement atomic exclusive review locks (`claimed_by`) and conditional database state transitions. | **DEC-026** |
| **`FIND-025`** | **Validation Turnaround & Service Level Agreements**| Operational Analysis| FRS does not define maximum review turnaround time or escalation mechanisms. | Formalize Validation SLA policy covering initial review deadlines, revalidation times, and escalations. | **DEC-023** |
| **`FIND-026`** | **Validation History & Resubmission Traceability**| Workflow Analysis | Returning projects for correction must not overwrite prior review remarks or validation attempts. | Implement `ProjectValidationHistory` capturing `submission_version_id`, `validator_id`, remarks, timestamp. | Architecture |
| **`FIND-027`** | **Validator Role Separation & Authority** | Operational Model | Technical project scrutiny requires distinct clearance from administrative event setup. | Enforce proposed Validator role managed by Admin; Admins do not make ordinary validation decisions. | **DEC-024** to **DEC-030** |

---

## 12. Master Decision Register (DEC-001 to DEC-030)

| Decision ID | Policy Subject | Source | Stated Default / Context | Required Stakeholder Decision | Technical & Operational Impact | Status |
| :---: | :--- | :--- | :--- | :--- | :--- | :---: |
| **`DEC-001`** | **Six-Zone District Mapping** | FRS §19 (Item 288) | Super Admin configures; 1 district = 1 zone for edition. | Provide official list of 6 zones, zone codes, and district allocations. | Event scheduling, HoS zone derivation, and venue allocation blocked until mapped. | **PENDING** |
| **`DEC-002`** | **110-Point Scoring Scale** | FRS §19 (Item 289) | Raw maximum score is exactly 110 points across 8 criteria. | Formally confirm that the 110-point scale is intentional (and not 100). | Scoring engine and database validation bounds depend on this confirmation. | **PENDING** |
| **`DEC-003`** | **Jury Quorum & Aggregation** | FRS §19 (Item 290) | Arithmetic mean of required jury totals. | Specify required number of jury evaluations per project (e.g. 2, 3, or 4). | Evaluation completeness calculation and ranking triggers depend on quorum size. | **PENDING** |
| **`DEC-004`** | **Tie-Breaking Sequence** | FRS §19 (Item 291) | 1st: Problem Relevance, 2nd: Innovation, 3rd: Prototype Functionality. | Formally approve or adjust the 3-tier tie-breaking sequence. | Deterministic rank ordering during zonal and state competitions depends on this rule. | **PENDING** |
| **`DEC-005`** | **State Qualification Policy**| FRS §19 (Item 292) | Configurable qualification policy. | Specify exact quota: Top $N$ per zone, category winners, or score threshold. | State event registration and progression workflow completely blocked until decided. | **PENDING** |
| **`DEC-006`** | **Public Display of Names** | FRS §19 (Item 293) | Redact phone/email; display approved abstract. | Confirm whether student/mentor names and video links may be public. | Public QR page data schema and privacy filters depend on written consent policy. | **PENDING** |
| **`DEC-007`** | **Registration Window Hours** | FRS §19 (Item 294) | Opens 7 calendar days before event in IST. | Confirm exact opening/closing hours and whether late exceptions exist. | Automated scheduling engine requires exact ISO datetime boundary rules. | **PENDING** |
| **`DEC-008`** | **Mandatory Project Validation**| Directive A1 | FRS §5.3 stated approval is optional. | **CONFIRMED BY OFFICIALS:** Project validation is mandatory for all submitted projects. | All submitted projects enter validation queue; REQ-PRJ-008 amended. | **FULLY CONFIRMED** |
| **`DEC-009`** | **Student & Mentor Portal Login**| Analysis | Passive notifications only (no student/mentor accounts). | Confirm whether students/mentors should receive view-only login accounts. | Impacts user provisioning, authentication scoping, and dashboard architecture. | **PENDING** |
| **`DEC-010`** | **Certificate Generation** | Analysis | Omitted from FRS v1.0. | Confirm whether automated QR-verified PDF certificate generation is required. | Dictates whether ReportLab vector rendering and certificate tables are included. | **PENDING** |
| **`DEC-011`** | **Project ID Sequence Scope** | FRS §6, Analysis | `26-PTC-[ZONECODE]-[SEQ]`. | Specify whether sequence is zone-wise, state-wise, and if gaps are tolerated. | Influences database sequence partitioning and concurrency locking strategy. | **PENDING** |
| **`DEC-012`** | **Team Member Substitution** | FRS §5, Analysis | Not specified in FRS v1.0. | Define whether student substitutions are allowed post-submission and who approves. | Requires substitution audit model and team membership amendment workflow. | **PENDING** |
| **`DEC-013`** | **Weekly Monitoring Cadence** | FRS §7, Analysis | Weekly update required; deadline configured by Admin. | Define exact reporting week boundaries, late update rules, and editing policies. | Controls `ReportingPeriod` scheduler, reminder alerts, and timeline tracking. | **PENDING** |
| **`DEC-014`** | **Project Status Lifecycle** | Directives A3/A4, Analysis| 14 statuses listed; prototype milestone prerequisite. | Approve state transitions: Terminality of rejection and resubmissibility of return confirmed. | Establishes finite state machine validation rules in the domain service layer. | **PARTIALLY CONFIRMED** |
| **`DEC-015`** | **Jury Scoring Precision** | FRS §11.2, Analysis| Unrounded mean for ranking; display rounded to 2 decimals. | Confirm rational comparison cross-multiplication; integer vs decimal marks. | Prevents precision discrepancies and rounding disputes in competitive rankings. | **PENDING** |
| **`DEC-016`** | **Jury Conflict & Reassignment**| FRS §10.2, Analysis| System supports conflict-of-interest declaration. | Define mandatory pre-evaluation disclosure and post-scoring conflict policies. | Dictates jury UI gating and administrative reassignment workflows. | **PENDING** |
| **`DEC-017`** | **Score Correction Segregation**| FRS §11.3, Analysis| Audited process captures requester, approver, reason. | Confirm that requester and approver must be distinct administrative users. | Enforces two-person integrity control against internal mark manipulation. | **PENDING** |
| **`DEC-018`** | **Public QR Anti-Scraping** | FRS §13, Analysis | Public access without login; redacted private fields. | Confirm rate-limiting thresholds and whether public slugs should be obscured. | Protects public infrastructure against scraping and automated denial-of-service. | **PENDING** |
| **`DEC-019`** | **Edition-Specific Zone Mapping**| FRS §4.1, Analysis| Districts mapped to zones for this edition. | Confirm implementation of edition-scoped zone mapping join entities. | Preserves historical integrity across future multi-year competition archives. | **PENDING** |
| **`DEC-020`** | **Validation / Principal Gate Split**| Directive A5 | Validation mandatory; Principal review view-only. | **CONFIRMED BY OFFICIALS:** Validation and Principal review are completely decoupled. | Eliminates workflow blocking between institutional and regulatory gates. | **FULLY CONFIRMED** |
| **`DEC-021`** | **Duplicate Detection Policy** | FRS §5.3, Analysis | Flag likely duplicates for review; do not auto-delete. | Define duplicate matching rules, scope, and mandatory override reasons. | Governs duplicate detection engine without unverified arbitrary thresholds. | **PENDING** |
| **`DEC-022`** | **Validation Allocation Model**| Stakeholder Direction | 500–1,000 projects to be reviewed by technical staff. | Confirm proposed hybrid zone-aligned allocation with floating backup validators. | Shapes validation assignment queues and workload management architecture. | **PENDING** |
| **`DEC-023`** | **Validation SLA Policy** | Operational Analysis| Turnaround time not specified in FRS v1.0. | Define initial review SLA (working hours), revalidation SLA, and escalation rules. | Drives queue aging monitors and automated Super Admin escalation alerts. | **PENDING** |
| **`DEC-024`** | **Validator Role Authority** | Stakeholder Direction | Dedicated Validator role proposed under Admin management. | Confirm selected direction: Validator role makes independent validation decisions. | Dictates user role schema, authorization middleware, and session permissions. | **PENDING** |
| **`DEC-025`** | **Validator Zone Allocation** | Stakeholder Direction | Validators assigned to specific competition zones. | Confirm zone-scoped restrictions and temporary floating cross-zone authorization. | Enforces multi-tenant data isolation across the six administrative zones. | **PENDING** |
| **`DEC-026`** | **Project Assignment Mechanics**| Operational Proposal| Auto-routing to zone queue + claim lock mechanism. | Confirm proposed automated queue routing vs. manual claim from unassigned pool. | Dictates review queue interaction model and concurrency control design. | **PENDING** |
| **`DEC-027`** | **Revalidation Assignment** | Operational Proposal| Resubmitted projects return to validator queue. | Confirm whether resubmission routes to same validator or any zone validator. | Balances review continuity with queue velocity. | **PENDING** |
| **`DEC-028`** | **Final Rejection Authority** | Directive A3, Analysis | Rejection is final and terminal. | Confirm rejection finality; resolve whether Validator rejects directly or requires Admin sign-off. | Prevents unauthorized permanent disqualification of student projects. | **PARTIALLY CONFIRMED** |
| **`DEC-029`** | **Validator Account Lifecycle**| Stakeholder Direction | Admin provisions and manages Validator accounts. | Confirm selected direction: Admin creates, activates, and deactivates Validator accounts. | Dictates administrative user provisioning workflows. | **PENDING** |
| **`DEC-030`** | **Validator Staffing Capacity** | Capacity Analysis | Sizing requires ~10 FTE Validators for 1k peak. | Formally allocate staffing budget and personnel for validation teams based on capacity model. | Dictates concurrent seat licenses and operational capacity readiness. | **PENDING** |

---

## 13. Conclusion & Stop Condition Confirmation

This final reconciled analysis report enforces the proposed **Validator role model**, validates the **50-requirement baseline**, details the **exact mathematical capacity model (~10 FTE Validators for 1,000 projects at 25 min/7 working days)**, details the **role hierarchy and state machine**, and organizes the **30-item Master Decision Register** with confirmed decisions explicitly distinguished from pending items.

- **Requirement Inventory:** Exactly 50 unique requirements validated, with REQ-PRJ-007 and REQ-PRJ-008 amended for mandatory validation.
- **Decision Register:** Exactly 30 decisions cataloged: **2 Fully Confirmed**, **2 Partially Confirmed**, **26 Fully Pending**.
- **Five Official Directives:** Directives A1 through A5 accounted for and documented separately.
- **Operational Model:** Dedicated Validator role and hybrid zone allocation engineered with atomic claim locks, ordinary Admin cross-zone authorization, and exceptional Super Admin authority.
- **Architectural Corrections Applied:** Edition-scoped zone topology with pre-activation completeness check, atomic ID generation without reuse, status vs. milestone separation, independent `ReportingPeriod` overdue tracking, exact rational cross-multiplication for ranking, dual-control score corrections, and privacy-first anti-scraping controls.

**STOPPING AS MANDATED.**  
No application source code has been inspected or modified. No database models, migrations, environment variables, or deployment configurations have been touched. Standing by for human stakeholder review and decisions.
