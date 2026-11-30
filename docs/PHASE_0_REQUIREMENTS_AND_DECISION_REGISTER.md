# POLY TECHFEST 2026–27
## PHASE 0: REQUIREMENTS AND DECISION REGISTER
**Document Control & Baseline Governance**  
- **Authoritative Functional Baseline:** *Poly Techfest 2026–27 Web Application Functional Requirements Specification (FRS Version 1.0, 16 October 2026)*
- **Governance Standard:** *Strict Antigravity IDE Instructions (Build Governance & Phase Gates, Version 1.0)*
- **Context Reference:** *Poly Techfest Project Brief & Phase-Wise Build Plan (Version 1.0)*
- **Current Phase:** Phase 11 — Final System Hardening, Production Readiness & Deployment Preparation
- **Phase Status:** Completed (Final System Hardening, Production Readiness & Deployment Packaging Complete; Full Automated Regression 91/91 Passed; 18/18 Application Lifecycle Verification Passed; Ready for Staging/Acceptance; Public Deployment Pending Departmental Sign-off)

---

## 1. Executive Summary & Operating Classification
This document constitutes the formal deliverable for **Phase 0**. It reconciles the functional requirements, establishes an end-to-end traceability matrix, catalogs all unresolved policy decisions, identifies architectural and workflow ambiguities, models system risks, and standardizes domain terminology.

### Classification Taxonomy
To prevent unauthorized assumptions, all requirements and statements are classified into one of four mutually exclusive tiers:
1. **[FRS Requirement]:** Explicitly mandated in the authoritative FRS baseline (Version 1.0). Must be preserved as source of truth.
2. **[User Preference]:** Requested by project stakeholders; valid for design exploration but subject to formal departmental sign-off where policy or scope deviation is involved.
3. **[Implementation Proposal]:** Antigravity technical, architectural, or UX design recommendation; must be reviewed and approved prior to implementation.
4. **[Pending Official Approval]:** Explicit policy decision governed by Section 19 of the FRS; strictly prohibited from being hardcoded into production workflows until written departmental authorization is recorded.

---

## 2. Requirements Traceability Matrix (RTM)

The matrix maps every core functional area across the 7 user roles, categorizes its authority, and maps it to its designated build phase.

| Req ID | FRS Section | Functional Module | Requirement Summary | Primary Roles | Classification | Implementation Phase |
| :--- | :--- | :--- | :--- | :--- | :--- | :--- |
| **REQ-001** | § 1, § 4.1 | Master Config | Academic year / edition management (Poly Techfest 2026–27) with future edition support. | Super Admin | [FRS Requirement] | Phase 4 |
| **REQ-002** | § 4.1 | Master Config | Master registry of participating Polytechnics, districts, departments, and sections. | Super Admin | [FRS Requirement] | Phase 4 |
| **REQ-003** | § 4.1, § 9.1 | Master Config | Six-zone configuration and strict 1-to-1 district-to-zone mapping. | Super Admin | [FRS Requirement] / [Pending Official Approval] (Official list pending) | Phase 4 |
| **REQ-004** | § 4.1, § 11 | Master Config | Jury rubric configuration retaining 110 raw marks across 8 criteria. | Super Admin | [FRS Requirement] / [Pending Official Approval] (Rubric total confirmation pending) | Phase 4 |
| **REQ-005** | § 4.1, § 11.2 | Master Config | Aggregation rules, required jury count, and tie-break policy configuration. | Super Admin | [FRS Requirement] / [Pending Official Approval] (Count & tie-break sign-off pending) | Phase 4 |
| **REQ-006** | § 4.1, § 12 | Master Config | State-level qualification policy configuration (rules engine). | Super Admin | [FRS Requirement] / [Pending Official Approval] (Policy rules pending) | Phase 4 |
| **REQ-007** | § 4.1, § 4.2 | Auth & Security | User account provisioning, activation, deactivation, password reset, and approved bulk setup. | Super Admin | [FRS Requirement] | Phase 3, Phase 4 |
| **REQ-008** | § 4.2, § 16 | Auth & Security | Server-side role and scope enforcement (Institution, Section, Zone, Event). No generic juror logins. | All Roles | [FRS Requirement] | Phase 3 |
| **REQ-009** | § 3, § 15 | Dashboards | Independent, role-scoped dashboards for all seven system roles. | All 7 Roles | [User Preference] / [FRS Requirement] (Roles FRS, separate UI user preference) | Phase 6 |
| **REQ-010** | § 5.1, § 5.2 | Project Lifecycle | HoS draft creation, editing, and submission restricted to assigned institution/section. | HoS | [FRS Requirement] | Phase 5 |
| **REQ-011** | § 5.2 | Project Lifecycle | Strict team composition: minimum 3, maximum 5 student members, and exactly 1 faculty mentor. | HoS | [FRS Requirement] | Phase 5 |
| **REQ-012** | § 5.2 | Project Lifecycle | Mandatory core fields: Title, Problem/Need, Solution, Objectives, Abstract, Discipline, Declaration. | HoS | [FRS Requirement] | Phase 5 |
| **REQ-013** | § 5.1, § 6.0 | Identity & QR | Permanent, immutable Project ID and QR URL generated upon successful submission. Format: `26-PTC-[ZONECODE]-[SEQUENCE]`. | System, HoS | [FRS Requirement] / [Pending Official Approval] (Zone codes & sequence pending) | Phase 5 |
| **REQ-014** | § 5.1, Brief § 4.D | Approval Gate | Mandatory Principal approval after HoS submission before project is "Approved for Development". | Principal, HoS | [User Preference] / [Pending Official Approval] (FRS default has no mandatory Principal gate) | Phase 5 |
| **REQ-015** | § 5.3 | Correction Loop | Admin/Principal return for correction with mandatory recorded reason; resubmission preserving audit history. | Admin, Principal, HoS | [FRS Requirement] (Admin) / [User Preference] (Principal) | Phase 5 |
| **REQ-016** | § 7.1, § 7.2 | Progress Monitoring | Weekly progress reporting (Status, remarks, achievements, challenges, optional attachments). | HoS | [FRS Requirement] | Phase 6 |
| **REQ-017** | § 7.2 | Progress Monitoring | 13-stage distinct project lifecycle status machine. Retain status transition history. | System, All | [FRS Requirement] | Phase 6 |
| **REQ-018** | § 7.2 | Progress Monitoring | Weekly reporting deadline configuration; automated dashboard overdue flags. | Admin, HoS, Principal | [FRS Requirement] | Phase 6 |
| **REQ-019** | § 7.2, § 9.2 | Milestones | `Functional Prototype Built` milestone tracking as a mandatory prerequisite for zonal registration. | HoS, System | [FRS Requirement] | Phase 6, Phase 7 |
| **REQ-020** | § 8.0 | Institutional Oversight | Read-only Principal dashboard for own Polytechnic; totals, teams, progress, milestones, results. | Principal | [FRS Requirement] | Phase 6 |
| **REQ-021** | § 9.1 | Operations | Automatic zone derivation from Polytechnic's district master mapping; HoS cannot override zone. | System, HoS | [FRS Requirement] | Phase 7 |
| **REQ-022** | § 9.2 | Operations | Zonal registration window enforcement: opens 7 calendar days before event start, closes at IST deadline. | HoS, System | [FRS Requirement] / [Pending Official Approval] (Cutoff hours & late rules pending) | Phase 7 |
| **REQ-023** | § 9.2 | Operations | Strict zonal eligibility gating: Submitted, Prototype Built, all attachments, approvals complete, within zone. | HoS, System | [FRS Requirement] | Phase 7 |
| **REQ-024** | § 9.2, § 16 | Operations | Database-level duplicate prevention: no duplicate project registrations for the same event instance. | System | [FRS Requirement] | Phase 7 |
| **REQ-025** | § 10.1 | Operations | Zonal Hosting Principal view restricted strictly to assigned zone's registrations, schedules, and results. | Zonal Hosting Principal | [FRS Requirement] | Phase 7 |
| **REQ-026** | § 10.2 | Evaluation | Admin jury assignment to specific events and project sets; conflict-of-interest reassignment. | Admin | [FRS Requirement] | Phase 8 |
| **REQ-027** | § 10.2 | Evaluation | Jury evaluation interface: assigned projects only; criterion-wise scores (0 to max) and remarks; draft save. | Jury Member | [FRS Requirement] | Phase 8 |
| **REQ-028** | § 10.2 | Evaluation | Evaluation submission and immutable locking; evaluation-complete milestone upon meeting jury quorum. | Jury Member, System | [FRS Requirement] | Phase 8 |
| **REQ-029** | § 11.2 | Evaluation | Score aggregation: arithmetic mean of valid jury totals (out of 110); display 2 decimals; rank unrounded. | System | [FRS Requirement] / [Pending Official Approval] (Jury count & tie-break sign-off pending) | Phase 8 |
| **REQ-030** | § 11.2 | Evaluation | Tie-breaking sequence: Problem Relevance avg &rarr; Innovation avg &rarr; Prototype avg &rarr; shared rank. | System | [FRS Requirement] / [Pending Official Approval] (Confirmation pending) | Phase 8 |
| **REQ-031** | § 11.3 | Audit & Security | Audited score-correction workflow: captures original score, proposed score, reason, requester, approver, timestamp. | Super Admin, Admin | [FRS Requirement] | Phase 8 |
| **REQ-032** | § 11.2, § 12 | Publishing | Formal result publication state: rankings remain Draft until authorized release. Audited release action. | Admin, Super Admin | [FRS Requirement] | Phase 8, Phase 9 |
| **REQ-033** | § 12.0 | State Event | State event creation, qualification engine filtering, state registration record preserving original Project ID/QR. | Admin, HoS, System | [FRS Requirement] / [Pending Official Approval] (Qualification rule pending) | Phase 9 |
| **REQ-034** | § 12.0 | State Event | State-level jury assignment, criterion-wise scoring, locking, aggregation, and final state rankings. | State Jury, Admin | [FRS Requirement] | Phase 9 |
| **REQ-035** | § 13.0 | Public & Privacy | Public QR/URL page accessible without authentication; strictly filtered through explicit privacy allowlist. | Public Viewer | [FRS Requirement] | Phase 10 |
| **REQ-036** | § 13.0 | Public & Privacy | Strict zero-exposure policy: never expose student/mentor phone numbers, email IDs, internal remarks, draft scores, private files. | Public Viewer, System | [FRS Requirement] | Phase 10 |
| **REQ-037** | § 14.0 | Notifications | 10 event-driven triggers across HoS, Team, Mentor, and Jury. Initial release via Email-only. | System | [User Preference] (Email only) / [FRS Requirement] (Email+SMS baseline) | Phase 10 |
| **REQ-038** | § 15.0 | Reporting | Role-scoped summaries across statewide, zone, district, institution, section. Excel and PDF exports. | Admin, Super Admin, Principal | [FRS Requirement] | Phase 10 |
| **REQ-039** | § 16.0 | Audit Trail | Immutable audit trail for all project edits, status transitions, returns, registrations, role updates, and corrections. | System | [FRS Requirement] | Phase 3, Phase 11 |
| **REQ-040** | § 16.0 | Non-Functional | Responsive design (desktop, tablet, mobile); IST time zone enforcement; backup & recovery baseline. | System | [FRS Requirement] | Phase 2, Phase 11 |

---

## 3. Open Decision Register & Unresolved Approvals
The following register tracks all pending policy decisions explicitly governed by Section 19 of the FRS and project brief preferences. 

| Decision ID | Topic | FRS Baseline Default | User Preference / Proposal | Architectural & Operational Impact | Designated Approver | Evidence Required | Current Status |
| :--- | :--- | :--- | :--- | :--- | :--- | :--- | :--- |
| **DEC-01** | **Mandatory Principal Approval vs. ID/QR Timing** | No mandatory Principal gate; permanent Project ID/QR is generated immediately upon HoS initial submission. | Mandatory Principal approval after HoS submission before project is approved for development. | **Critical Workflow Dependency:** If ID/QR is generated on HoS submit, rejected ideas have active permanent IDs. If generated after Principal approval, student notifications are delayed and FRS submission definition is altered. | State Techfest Steering Committee / DTE | Written approval of workflow diagram & status trigger | **Pending Official Approval (Configurable Principal Gate Verified in Phases 5, 6, 11)** |
| **DEC-02** | **Scoring Scale Total (110 vs. 100)** | Retain 110 raw marks across 8 specific criteria. | Retain 110 raw marks (do not compress to 100). | Scoring engine, validation schema, jury forms, aggregation, and export layouts calculate out of strictly 110.00 raw marks. Implemented and verified in Phase 8 without scaling. | Department Academic / Evaluation Board | Formal confirmation minute | **Implemented per FRS Baseline (Strict 110 Raw Marks)** |
| **DEC-03** | **District-to-Zone Mapping & Zone Codes** | 6 zones; 1-to-1 district mapping; Zone code format: `26-PTC-[ZONECODE]-[SEQUENCE]`. | Configurable master mapping table; auto-generation of project ID; automatic zone derivation in Phase 7 without HoS override. | Seed data, validation constraints, and regex for Project ID generation cannot be frozen without approved codes (e.g. NZ, SZ, CZ, etc.). System implements configurable master mapping and automatic derivation without hardcoding pending official list. | DTE Directorate / Techfest Committee | Official notification of 6 zones & district allocations | **Pending Official Approval (Configurable Ingestion & Safe Derivation Implemented in Phase 11)** |
| **DEC-04** | **Jury Quorum & Aggregation Method** | Configurable required jury count; arithmetic mean of valid jury totals. | Arithmetic mean of completed jury submissions. | System blocks aggregate score calculation until exactly $N$ evaluations (event's `required_jury_count`) are submitted and locked. Arithmetic mean of submitted jury totals out of 110.00. Implemented and verified in Phase 8. | Techfest Convener / Jury Committee | Approved evaluation guidelines | **Implemented per FRS Baseline (Configurable Quorum & Unrounded Mean)** |
| **DEC-05** | **Tie-Breaking Hierarchy** | 1. Problem Relevance avg &rarr; 2. Innovation avg &rarr; 3. Prototype Functionality avg &rarr; 4. Shared rank. | FRS baseline sequence. | Ranking algorithm automatically applies this cascade: unrounded mean &rarr; C1 avg &rarr; C2 avg &rarr; C4 avg &rarr; shared integer rank. Implemented and verified in Phase 8. | Techfest Steering Committee | Approved competition rules | **Implemented per FRS Baseline (DEC-05 Cascade Verified)** |
| **DEC-06** | **State Qualification Policy** | Explicitly configured qualification rule; no hardcoding. | Configurable qualification engine. | Engine supports parameter-driven selection rules (`top_k_per_zone`, `min_score_threshold`). Projects transitioning to `SELECTED_FOR_STATE_EVENT` preserve original project ID and QR code. Implemented and verified in Phase 8 without hardcoded thresholds. | Techfest Steering Committee | Approved state eligibility criteria | **Implemented per FRS Baseline (Configurable State Qualification Engine)** |
| **DEC-07** | **Initial Notification Scope (Email vs. SMS)** | Dual-channel: Email and SMS baseline across 10 triggers. | Email-only for initial release; mock SMS dispatch logging only. | Eliminates SMS gateway vendor integration, DLT registration, and SMS costs in Phase 10. Documented dependency. Extensible provider architecture implemented in Phase 10 with mock SMS provider and configurable SMTP. | Project Owner / Department Sponsor | Written scope confirmation | **Implemented per User Preference with Mock SMS Provider (Pending Dept Acceptance for Live SMS)** |
| **DEC-08** | **Public Visibility of Names, Media & Certificates** | Student & mentor names "may display subject to department approval"; private files strictly blocked. | Public page allowlist includes Project Title, Abstract, Institution, Dept, Student Names, Mentor, and approved media. Zero-exposure for private contacts (phone/email). Printable certificate layout with placeholder signatures and watermarks. | Privacy enforcement filter: Exposes only approved roster info; completely suppresses phone numbers, email IDs, internal remarks, and draft scores. Digital certificates use unique IDs and QR verification. Implemented and verified in Phase 9. | Legal / Departmental Privacy Officer | Public display guidelines sign-off | **Implemented per FRS Baseline & Strict Privacy Invariant (Phase 9 Verified)** |
| **DEC-09** | **Registration Window & Late Policy** | Window opens exactly 7 calendar days before zonal event start; closes at configured IST deadline. | Enforce 7-day window strictly in IST; reject late submissions. | Implemented in Phase 7: Event creation enforces window opens exactly 7 calendar days before event date at 00:00:00 IST; closes at configured deadline in IST; late submissions strictly blocked. | Techfest Organizing Committee | Event timeline schedule | **Implemented per FRS Baseline (Pending Final Schedule Notification)** |
| **DEC-10** | **Hosting & Infrastructure Tier** | Documented capacity, security, backups, and SLA. | Free or low-cost hosting (e.g., Render/Supabase free tiers). | Free tiers impose strict memory, cold-start latency, database connection pooling limits, storage limits, and lack SLA/automated point-in-time recovery. Docker Compose, PostgreSQL 16, Redis 7, Nginx reverse proxy, SQLite backward compatibility, and backup/restore DR implemented in Phase 11. | Project Owner & Technical Architect | Infrastructure & Security Risk Sign-off | **Implemented in Phase 11 (Docker Compose + PostgreSQL + Redis + Nginx; Pending Production Infrastructure Sign-off)** |

---

## 4. In-Depth Analysis: Contradictions, Ambiguities & Workflow Dependencies

### 4.1 The Critical Timing Dependency: Principal Approval vs. Project ID / QR Generation
There is a fundamental workflow divergence between the authoritative FRS baseline and the User Preference:
```mermaid
graph TD
    A[HoS Submits Project Idea] --> B{Approved Policy Decision}
    
    subgraph "FRS Default Workflow"
        B -->|FRS Baseline §5.1 & §6.0| C1[Status: Submitted]
        C1 --> D1[System Generates Permanent Project ID & QR]
        D1 --> E1[Notifications Sent to Team & Mentor]
        E1 --> F1[Direct to Development / Progress Updates]
    end
    
    subgraph "User Preference Workflow"
        B -->|User Preference Brief §4.D| C2[Status: Under Review / Pending Principal Approval]
        C2 --> D2{Principal Action}
        D2 -->|Returned for Correction| E2[HoS Edit & Resubmit Loop]
        E2 --> C2
        D2 -->|Approved| F2[Status: Approved for Development]
        F2 --> G2[Generate Project ID & QR Code?]
    end
```

#### Detailed Impact Analysis:
1. **If Project ID & QR are generated immediately upon HoS Submission (FRS Rule):**
   - *Advantage:* Full compliance with FRS Section 5.1 & 6.0 ("generates the permanent project ID and QR code on successful submission"). Students receive their ID and QR immediately.
   - *Risk:* If the Principal subsequently returns or rejects the project, an active, permanent ID and public QR link exist in the system for an unapproved project idea. The public page would have to show a "Pending Institutional Approval" or "Returned" state.
2. **If Project ID & QR are generated only after Principal Approval (User Preference):**
   - *Advantage:* IDs and QR codes are reserved exclusively for vetted, institutionally approved projects.
   - *Risk:* Reinterprets the FRS definition of "first successful submission". Notifications to students with project IDs are delayed until the Principal logs in and acts. If a Principal is slow, team formation is stalled.

> [!IMPORTANT]
> **Resolution Protocol:** Antigravity will not hardcode this timing until **DEC-01** is signed off. In the data architecture (Phase 3), the identity generation service will be decoupled so it can trigger either on `PROJECT_SUBMITTED` or `PROJECT_APPROVED_BY_PRINCIPAL` via configuration.

---

### 4.2 Scoring Scale: 110-Point Rubric vs. Standard 100-Point Expectation
- **FRS Baseline:** 8 criteria totaling exactly **110 raw marks**:
  1. Problem / Need Relevance: 30
  2. Innovation / Novelty: 20
  3. Technical Merit: 15
  4. Prototype Functionality: 15
  5. Social / Industrial Impact: 10
  6. Scalability: 10
  7. Sustainability / Cost Effectiveness: 5
  8. Presentation & Demonstration: 5
- **Risk:** External juries and academic evaluators frequently assume a 100-point scale. If an evaluator enters marks assuming 100, scoring distribution is skewed.
- **Rule:** Strict Antigravity Operating Rule #13 prohibits silently converting this rubric to 100 or applying a 100/110 scaling factor. The database, jury UI, validation, and aggregations must explicitly enforce the 110-point maximum until written confirmation or modification is granted.

---

### 4.3 Ambiguity in State Qualification Mechanics
- **FRS Section 12 & 19:** Mandates an "explicitly configured qualification policy" without hardcoding.
- **Ambiguities Identified:**
  1. Does qualification select top $N$ projects per zone across all engineering disciplines combined, or top $N$ projects *per department/discipline* within each zone?
  2. If the #1 and #2 ranked projects in a zone are from the same department, does that exhaust the quota?
  3. Is there a minimum qualifying aggregate score threshold (e.g., minimum 60% / 66 marks out of 110)?
- **Resolution Plan:** The state qualification engine will be designed as a modular rules evaluator supporting:
  - Top $K$ overall per zone
  - Top $K$ per department per zone
  - Minimum score threshold filter

---

### 4.4 Ambiguity in Registration Windows & Deadlines
- **FRS Section 9.2:** Opens "exactly seven calendar days before the event start date and close at the configured deadline in India Standard Time (IST)."
- **Ambiguities Identified:**
  1. Does "7 calendar days before" start at `00:00:00 IST` on Date - 7, or matching the exact start hour of the event?
  2. Can Super Admin or Admin grant an emergency late-registration exemption for an individual project if technical difficulties occur? FRS acceptance criteria 18 state: "Zonal registration is enabled only during the configured window... duplicate registration blocked."
- **Resolution Plan:** Default system configuration will calculate window opening as `EventStartDate - 7 days at 00:00:00 IST`. Any late exception must be an explicit, audited Super Admin bypass flag recorded in the event log.

---

## 5. Risk, Assumptions & Approval Dependencies Register

### 5.1 Project Risk Matrix
| Risk ID | Category | Description | Severity | Likelihood | Mitigation Strategy |
| :--- | :--- | :--- | :--- | :--- | :--- |
| **RSK-01** | Security / Privacy | Accidental leakage of student/mentor phone numbers or email addresses on public QR pages or public API responses. | **Critical** | Low | Implement a strict Data Transfer Object (DTO) allowlist at the API serialization layer. Never return raw database entities to public endpoints. |
| **RSK-02** | Data Integrity | Duplicate registration of the same project for the same zonal event instance due to network retry or concurrent clicks. | **High** | Medium | Enforce database-level unique compound constraints `UNIQUE(project_id, event_id)` and database transaction isolation. |
| **RSK-03** | Infrastructure | Free-tier cloud hosting (Render/Supabase) sleeping during live event day; connection dropouts during simultaneous jury scoring. | **High** | High | Document technical infrastructure limits in Phase 1 & 2. Recommend dedicated serverless or container instances with connection pooling (e.g. PgBouncer) during event windows. |
| **RSK-04** | Operational | Jury quorum not reached before event closing time; incomplete scores prevent ranking generation. | **High** | Medium | Admin dashboard must provide live real-time jury progress trackers with overdue flags and juror reassignment tools. |
| **RSK-05** | Audit / Governance | Unauthorized score manipulation or post-submission changes by administrative staff. | **Critical** | Low | Immutable audit trail (`score_corrections` table) requiring original value, proposed value, justification reason, requester, and approving admin ID. |
| **RSK-06** | UX / Adoption | HoS failing to log weekly updates leading to project disqualification from zonal registration. | **Medium** | High | Automated dashboard overdue indicators and email reminders to HoS 48 hours prior to weekly reporting deadline. |

---

## 6. Comprehensive Project Glossary
Standardized vocabulary strictly aligned with FRS Section 2, Section 7, and Governance instructions:

- **Academic Year / Edition:** The specific competition cycle (e.g., Poly Techfest 2026–27) possessing distinct master data, institutions, events, and rubrics.
- **Admin Correction:** An administrative action returning project metadata to the HoS for revision with a recorded mandatory reason. *Never permits altering jury marks.*
- **Approved for Development:** Project lifecycle status indicating that the submitted project idea has cleared all mandatory departmental/institutional validation gates and is cleared for physical execution.
- **Functional Prototype Built:** A critical project milestone confirmed by the HoS indicating that a tangible, working model exists. *Mandatory prerequisite for zonal event registration.*
- **Head of Section (HoS):** The departmental faculty leader authorized to create, manage, and submit projects strictly within their assigned institution and section.
- **Jury Member:** An independent evaluator assigned by an Admin to evaluate a specific set of projects using the 8-criterion rubric. Evaluates independently without seeing peer juror marks.
- **Mentor:** The single designated faculty guide or authorized external mentor assigned to supervise a project team.
- **Principal:** The institutional head of a Polytechnic, endowed with institution-wide read-only visibility over all departments, projects, progress, and results.
- **Project:** The central entity representing a techfest entry, created by an HoS, comprising 3–5 students, 1 mentor, problem definition, solution, milestones, and audit history. Retains a single permanent Project ID throughout its life.
- **Project ID:** An immutable, permanent alphanumeric identifier generated upon successful submission (Format: `26-PTC-[ZONECODE]-[SEQUENCE]`). Never modified, recycled, or reassigned.
- **Prototype in Progress:** Project lifecycle status indicating physical construction/coding of the prototype is underway.
- **Public Project Page:** A publicly accessible web view reached via project QR code or URL displaying strictly approved public fields; zero exposure of contact details or draft scores.
- **Published Result:** An official ranking and score release authorized and executed by an Admin or Techfest Authority. Scores remain "Draft" prior to this action.
- **Score Correction:** An audited, two-party or authorized procedure for correcting an erroneous submitted jury score, capturing old score, new score, mandatory reason, and approval timestamps.
- **Section / Department:** An academic discipline within a Polytechnic (e.g., Civil, Mechanical, Computer Engineering, Electrical).
- **State Event:** The centralized grand finale event where top-qualifying projects from all 6 zones compete under a state-level jury panel.
- **Student Team:** A group of minimum 3 and maximum 5 verified diploma students enrolled in the participating Polytechnic.
- **Under Process:** Project lifecycle status indicating active background execution between submission/approval and active prototyping.
- **Weekly Progress Update:** A mandatory periodic submission by the HoS recording current status, achievements, blockers, remarks, and optional photos.
- **Withdrawn:** Project lifecycle status indicating the project has been formally terminated or withdrawn with an audited justification.
- **Zone:** One of the six designated administrative geographical clusters for Poly Techfest 2026–27. Each participating Polytechnic district is mapped to exactly one zone.
- **Zonal Event:** The regional competition event hosted at a designated Zonal Polytechnic where registered projects undergo physical demonstration and jury evaluation.
- **Zonal Hosting Principal:** The Principal of the institution hosting a zonal event, granted operational visibility over event schedules, attendee rosters, and published results for that specific zone.

---

## 7. Phase 0 Acceptance Criteria Checklist

| Acceptance Item | Status | Verification Detail |
| :--- | :---: | :--- |
| **1. Strict Boundary Compliance** | **PASSED** | Zero lines of application code written. No repository scaffolding initiated. No packages installed. No modification of existing user code. |
| **2. FRS Source Reconciliation** | **PASSED** | Every section of FRS v1.0 mapped to modules, roles, and implementation phases in the RTM. |
| **3. Classification Integrity** | **PASSED** | Every requirement, preference, and open approval explicitly tagged as `[FRS Requirement]`, `[User Preference]`, `[Implementation Proposal]`, or `[Pending Official Approval]`. |
| **4. Decision Register Completeness** | **PASSED** | All 8 policy decisions from FRS Section 19 plus user preferences (Principal approval, Email-only, Hosting) cataloged with IDs, impacts, and required approvals. |
| **5. Principal Approval Dependency Mapped** | **PASSED** | Detailed workflow divergence diagram and impact analysis produced comparing FRS instant ID generation vs. Principal approval gating. |
| **6. 110-Point Rubric Preserved** | **PASSED** | All 8 criteria with maximum marks summing to 110 recorded without silent compression. |
| **7. Risk & Security Modeling** | **PASSED** | Threat analysis covering privacy leakage, duplicate event registrations, hosting tier limits, and jury quorum failure documented with mitigations. |
| **8. Standardized Glossary** | **PASSED** | 21 canonical project terms defined strictly according to FRS definitions. |

---

## 8. Phase 0 Completion Report & Phase Gate Summary

### Work Delivered
1. **Requirements Traceability Matrix (REQ-001 through REQ-040):** Full bidirectional mapping of functional requirements, roles, classifications, and phase destinations.
2. **Open Decision Register (DEC-01 through DEC-10):** Exhaustive register covering FRS defaults, user preferences, operational impacts, approver roles, and evidence requirements.
3. **Workflow Dependency Analysis:** Complete technical analysis of the Principal Approval vs. Project ID/QR generation sequence.
4. **Project Risk & Mitigation Register (RSK-01 through RSK-06):** Security, database integrity, and operational risk models.
5. **Standardized Project Glossary:** 21 domain terms established.
6. **Master Documentation Artifact:** Saved in the project documentation directory at `d:\polyfest\docs\PHASE_0_REQUIREMENTS_AND_DECISION_REGISTER.md`.

### Outstanding Issues & Pending Decisions Before Phase 3+
- Written sign-off on **DEC-01** (Principal Approval workflow and ID generation trigger).
- Official notification of **DEC-03** (Six-zone district mapping and official zone code abbreviations).
- Departmental confirmation of **DEC-02** (110-point raw rubric intentionality).
- Departmental approval of **DEC-07** (Initial release notification scope: Email-only deviation).

### Next Phase: Phase 1 — Repository and Technical Discovery
- **Objective:** Inspect existing workspace environment, Python/Node runtime, system dependencies, database tools, and any preexisting project assets in `d:\polyfest` or related directories. Report findings, constraints, risks, and architectural options without replacing or modifying existing files.
- **Operating Gate:** **STOPPED.** Awaiting explicit user authorization before commencing Phase 1.
