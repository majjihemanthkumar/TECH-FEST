# CENTRAL POLYTECHNIC FESTIVAL GOVERNANCE INITIATIVE
## INTER-INSTITUTIONAL TECHNICAL EDUCATION COMPETITION

---

# POLY TECHFEST 2026–27
## ROLES, RESPONSIBILITIES, AUTHENTICATION AND ACCESS CONTROL REPORT
### A Formal Architectural Specification of User Profiles, Segregation of Duties, Scope-Based Access Governance, Authentication Lifecycles, and Departmental Decision Register

---

**Document Identification:** `PTF26-ARCH-RRAC-01`  
**Document Version:** `1.2` (Geographically Neutral Baseline Release)  
**Security & Distribution Classification:** `FOR OFFICIAL REVIEW / RESTRICTED TO STAKEHOLDERS`  
**Current Operational Status:** `FOR OFFICIAL REVIEW — PENDING FORMAL DEPARTMENTAL SIGN-OFF`  
**Date of Issuance:** October 2026  
**Department / Sponsoring Authority: To be confirmed**  
**Target Audience:** Sponsoring Department Leadership, Steering Committee, System Architects, Security Auditors, Academic Heads of Section, Institutional Principals, and Software Engineering Leads  

---

### Baseline Document References & Traceability
This architectural specification is synthesized directly from and reconciled against the following official project records:
1. **Primary Requirement Specification:** `Poly_Techfest_2026-27_Web_Application_Functional_Requirements.docx` (Official Vendor FRS Version 1.0, dated 16 October 2026).
2. **Reconciled Technical Analysis Baseline:** `new_architecure/FRS_ANALYSIS_REPORT_POLY_TECHFEST_2026.md` (Version 1.2.2 Baseline, 31 October 2026).
3. **Official Stakeholder Directives & Governance:** `new_architecure/FRS_STAKEHOLDER_CLARIFICATIONS.md` (Version 1.2.2 Baseline, 31 October 2026).
4. **Analysis Revision Changelog:** `new_architecure/FRS_ANALYSIS_CHANGELOG.md` (Version 1.2.2 Baseline, 31 October 2026).
5. **Official Stakeholder Requirement on Jury Account Management:** Departmental directive confirming Admin creation of Jury Member accounts, zone-specific associations, and zone-based evaluation access restrictions (October 2026).
6. **Existing Application Implementation:** Complete source code, schema migrations, and security middleware audit (`COMPLETE_CODEBASE_ANALYSIS_POLY_TECHFEST_2026.md`).

---

### Document Control & Revision History

| Version | Date | Primary Author / Role | Summary of Content & Governance Milestone |
| :---: | :---: | :--- | :--- |
| **v0.1** | 22-Oct-2026 | Technical Architecture Team | Initial draft extracting role responsibilities from vendor FRS v1.0. |
| **v0.5** | 28-Oct-2026 | Requirements Engineering Group | Integrated post-FRS stakeholder directives regarding mandatory validation and terminal rejection. |
| **v0.9** | 30-Oct-2026 | Senior Solution Architect | Formulated the dedicated Validator role model, two-tier administrative hierarchy, and zone scoping. |
| **v1.0** | 31-Oct-2026 | Senior Business Analyst & Solution Architect | Formal Baseline Release for Official Departmental Review synthesizing 10 discrete roles, authentication across 11 dimensions, and matrices. |
| **v1.1** | 31-Oct-2026 | Senior Business Analyst & Solution Architect | Official Jury Governance Amendment. Incorporated official departmental requirements on Jury Member account creation by Admin, zone-specific assignment, and evaluation boundary enforcement. |
| **v1.2** | 31-Oct-2026 | Senior Business Analyst & Solution Architect | **Geographically Neutral Baseline Release.** Removed state-specific references and government claims; updated primary sponsoring body to `Department / Sponsoring Authority: To be confirmed`; preserved all architectural structures, roles, matrices, and security specifications. |

---

## Table of Contents

- [1. Executive Summary & Architectural Baseline](#1-executive-summary--architectural-baseline)
  - [1.1 Background, Scope, and Purpose](#11-background-scope-and-purpose)
  - [1.2 Foundational Architectural Principles](#12-foundational-architectural-principles)
  - [1.3 The Seven-Tier Decision Governance Taxonomy](#13-the-seven-tier-decision-governance-taxonomy)
  - [1.4 Summary of User Roles and Operational Scopes](#14-summary-of-user-roles-and-operational-scopes)
- [2. Administrative Hierarchy and Functional Relationships](#2-administrative-hierarchy-and-functional-relationships)
  - [2.1 Administrative Line Management vs. Operational Profiles](#21-administrative-line-management-vs-operational-profiles)
  - [2.2 Segregation of Validator Management and Jury Member Management](#22-segregation-of-validator-management-and-jury-member-management)
  - [2.3 Organizational and Functional Relationship Architecture](#23-organizational-and-functional-relationship-architecture)
  - [2.4 Separation of Duties (SoD) & Conflict of Interest (CoI) Matrix](#24-separation-of-duties-sod--conflict-of-interest-coi-matrix)
  - [2.5 Administrative vs. Operational Authority Boundaries](#25-administrative-vs-operational-authority-boundaries)
- [3. Comprehensive Role-by-Role Specification](#3-comprehensive-role-by-role-specification)
  - [3.1 Super Admin (System-Wide Governance & Audited Emergency Override)](#31-super-admin-system-wide-governance--audited-emergency-override)
  - [3.2 Admin (Operational Administration & Event/Validator/Jury Management)](#32-admin-operational-administration--eventvalidatorjury-management)
  - [3.3 Validator (Technical & Regulatory Project Validation Gate)](#33-validator-technical--regulatory-project-validation-gate)
  - [3.4 Head of Section (HoS) (Academic Lead & Primary Project Actor)](#34-head-of-section-hos-academic-lead--primary-project-actor)
  - [3.5 Institutional Principal (Executive Oversight & View-Only Monitoring)](#35-institutional-principal-executive-oversight--view-only-monitoring)
  - [3.6 Zonal Hosting Principal (ZHP) (Venue Logistics & Event Host Coordination)](#36-zonal-hosting-principal-zhp-venue-logistics--event-host-coordination)
  - [3.7 Jury Member (Zone-Scoped Independent Evaluation & Locked Scoring)](#37-jury-member-zone-scoped-independent-evaluation--locked-scoring)
  - [3.8 Student Team Member (Project Innovator & Passive Recipient)](#38-student-team-member-project-innovator--passive-recipient)
  - [3.9 Faculty Mentor (Technical Guide & Passive Recipient)](#39-faculty-mentor-technical-guide--passive-recipient)
  - [3.10 Public Viewer (External Consumer & QR Showcase Access)](#310-public-viewer-external-consumer--qr-showcase-access)
- [4. Login Methods and Authentication Requirements](#4-login-methods-and-authentication-requirements)
  - [4.1 Security Dimension Framework (The 11 Analysis Parameters)](#41-security-dimension-framework-the-11-analysis-parameters)
  - [4.2 Role-by-Role Authentication Specifications](#42-role-by-role-authentication-specifications)
- [5. Consolidated Login Method Comparison Matrix](#5-consolidated-login-method-comparison-matrix)
- [6. Comprehensive Role-Permission Matrix](#6-comprehensive-role-permission-matrix)
  - [6.1 Master Permission Table](#61-master-permission-table)
  - [6.2 Permission Explanations & Conditional Execution Rules](#62-permission-explanations--conditional-execution-rules)
- [7. Zone-Based and Edition-Based Access Control Architecture](#7-zone-based-and-edition-based-access-control-architecture)
  - [7.1 Multi-Edition Scoping & Seasonal Data Partitioning](#71-multi-edition-scoping--seasonal-data-partitioning)
  - [7.2 Validator Zone Allocation Protocol](#72-validator-zone-allocation-protocol)
  - [7.3 Strict Zone-Boundary Enforcement & Query Isolation for Validation](#73-strict-zone-boundary-enforcement--query-isolation-for-validation)
  - [7.4 Jury Member Zone-Based Assignment, Isolation & Cross-Zone Policy](#74-jury-member-zone-based-assignment-isolation--cross-zone-policy)
  - [7.5 Temporary Cross-Zone Authorization Protocol](#75-temporary-cross-zone-authorization-protocol)
  - [7.6 Scope Revocation, Reassignment, and Seasonal Inactivation](#76-scope-revocation-reassignment-and-seasonal-inactivation)
- [8. Account Lifecycle Management](#8-account-lifecycle-management)
  - [8.1 Universal Account Lifecycle Stages](#81-universal-account-lifecycle-stages)
  - [8.2 Authorized Actor Operations Matrix](#82-authorized-actor-operations-matrix)
  - [8.3 Deactivation, Reassignment, and Historical Invariant Preservation](#83-deactivation-reassignment-and-historical-invariant-preservation)
- [9. Security, Confidentiality, and Audit Architecture](#9-security-confidentiality-and-audit-architecture)
  - [9.1 Cryptographic Credential Storage & Password Hygiene](#91-cryptographic-credential-storage--password-hygiene)
  - [9.2 Session Security, Token Lifetimes, and Transport Governance](#92-session-security-token-lifetimes-and-transport-governance)
  - [9.3 Rate Limiting, Brute-Force Defense, and DDoS Mitigation](#93-rate-limiting-brute-force-defense-and-ddos-mitigation)
  - [9.4 Audit Logging Invariants & Immutable Historical Ledgers](#94-audit-logging-invariants--immutable-historical-ledgers)
- [10. Official Clarification Register (High-Priority Departmental Decisions)](#10-official-clarification-register-high-priority-departmental-decisions)
- [11. Requirement Traceability Matrix & Cross-Document Reconciliation](#11-requirement-traceability-matrix--cross-document-reconciliation)
- [12. Implementation Roadmap & Phased Delivery Strategy](#12-implementation-roadmap--phased-delivery-strategy)
- [13. Conclusion & Official Departmental Sign-Off Block](#13-conclusion--official-departmental-sign-off-block)
- [14. Appendices](#14-appendices)
  - [Appendix A: Glossary of Terms & Standard Acronyms](#appendix-a-glossary-of-terms--standard-acronyms)
  - [Appendix B: Granular Operation Reference & REST Endpoint Scoping](#appendix-b-granular-operation-reference--rest-endpoint-scoping)

---

## 1. Executive Summary & Architectural Baseline

### 1.1 Background, Scope, and Purpose

The **POLY TECHFEST 2026–27** is the premier state-wide technical competition organized under the auspices of the designated **Department / Sponsoring Authority (To be confirmed)**. The annual event brings together engineering and technical talent from all participating government and government-aided polytechnic institutions, fostering hands-on engineering innovation, collaborative prototyping, and inter-institutional problem solving.

The digital platform powering Poly Techfest 2026–27 serves as the operational nerve center for the entire festival lifecycle. It manages:
- Institutional project idea generation, team formation, and faculty mentoring.
- Strict technical compliance screening and multi-stage administrative validation.
- Longitudinal weekly progress tracking, technical milestone reporting, and media verification.
- Two-tier competition event administration: regional Zonal Level competitions and the state-level Grand Finale.
- Independent, rubric-based digital scoring by external industry and academic jury panels assigned to specific competition zones.
- Public project showcases accessible via printed QR codes displayed on physical exhibits.

To guarantee institutional integrity, data protection, procedural fairness, and seamless operational execution, the application must be governed by an ironclad **Role-Based and Scope-Based Access Control (RBAC/SBAC)** architecture. 

This document defines the comprehensive governance, authentication, and permission framework for all application participants. It establishes an unambiguous boundary between confirmed official requirements, working engineering proposals, and pending departmental policy decisions, presented in a geographically neutral format suitable for formal departmental review and executive sign-off.

---

### 1.2 Foundational Architectural Principles

The access control architecture is engineered upon six foundational security and operational principles:

1. **Principle of Least Privilege (PoLP):**  
   Every user profile is granted strictly the minimum permissions required to execute its designated functional responsibilities. Operational convenience is never accepted as a justification for excessive data exposure or administrative rights.

2. **Segregation of Duties (SoD) & Management Separation:**  
   High-risk operations—specifically administrative management, project validation, and jury evaluation—are strictly separated across independent actor profiles. Crucially, **Validator Management** (screening project proposals) and **Jury Member Management** (scoring physical exhibits) represent two distinct operational responsibilities managed separately by the Admin. An administrator who creates accounts cannot validate projects or score exhibits.

3. **Multi-Dimensional Scope Isolation (SBAC):**  
   Authorization is never purely role-based; it is strictly bounded by geographic, institutional, and temporal scopes. A user authorized as a Validator can only review proposals within their assigned zone (`ZoneScope`); a user authorized as a Jury Member can access only the projects and evaluation activities authorized for their specific assigned competition zone.

4. **Absolute Traceability and Audit Invariant:**  
   Every high-impact state change—project submission, validation decision, weekly progress logging, score submission, score correction, and account state modification—must be permanently recorded in an append-only audit trail capturing the actor's verified identity, timestamp in Indian Standard Time (IST), client telemetry, submission snapshot reference (`submission_version_id`), and mandatory written remarks.

5. **Terminal Rejection State Machine Invariant:**  
   In compliance with official stakeholder directives, project rejection is an absolute, terminal state within the standard competition workflow. Once rejected, a project cannot be edited, resubmitted, or reopened through standard user interfaces. Any exceptional grievance redressal must follow an audited departmental intervention mechanism.

6. **The Locked-Score Evaluation Principle:**  
   To prevent evaluation tampering and guarantee competitive impartiality, jury scores become immutably locked immediately upon submission. No jury member or operational administrator possesses unilateral authority to alter submitted scores. Post-submission corrections require an audited, two-person administrative workflow involving formal justification, administrative submission, and independent Super Admin approval.

---

### 1.3 The Seven-Tier Decision Governance Taxonomy

Throughout this report, every responsibility, permission, restriction, login requirement, and workflow rule is classified using a standardized, rigorous seven-tier governance taxonomy:

```
+------------------------------------------------------------------------------------------------------+
|                                    GOVERNANCE CLASSIFICATION TAXONOMY                               |
+======================================================================================================+
| [1] CONFIRMED BY FRS                                                                                 |
|     Explicitly mandated in the approved Functional Requirements Specification (FRS v1.0, Oct 2026).   |
+------------------------------------------------------------------------------------------------------+
| [2] CONFIRMED BY STAKEHOLDER CLARIFICATION                                                           |
|     Officially communicated by departmental leadership post-FRS v1.0 (Directives A1 through A5).     |
+------------------------------------------------------------------------------------------------------+
| [3] CONFIRMED BY USER-PROVIDED OFFICIAL CLARIFICATION                                                |
|     Officially mandated through explicit departmental directive on Jury Member Account Management    |
|     and Zone-Specific Allocation (October 2026).                                                     |
+------------------------------------------------------------------------------------------------------+
| [4] SELECTED PROPOSED DESIGN – PENDING DEPARTMENTAL APPROVAL                                         |
|     Working architectural model engineered by technical team and selected by working committee,      |
|     subject to formal departmental written sign-off before implementation.                           |
+------------------------------------------------------------------------------------------------------+
| [5] RECOMMENDATION – NOT APPROVED                                                                    |
|     Technical enhancement or security best practice formulated to mitigate operational risks,        |
|     not yet formally reviewed or accepted by the department.                                         |
+------------------------------------------------------------------------------------------------------+
| [6] PENDING OFFICIAL DECISION / PENDING OFFICIAL CONFIRMATION                                        |
|     Critical operational rule, quota, exact login method, or cross-zone policy parameter requiring   |
|     explicit confirmation from departmental leadership.                                              |
+------------------------------------------------------------------------------------------------------+
| [7] NOT APPLICABLE (N/A)                                                                             |
|     Dimension or capability that does not apply to the specific role or entity.                      |
+------------------------------------------------------------------------------------------------------+
```

---

### 1.4 Summary of User Roles and Operational Scopes

The application governs **ten discrete user profiles** distributed across six operational domains:

| Role # | Role Designation | Operational Domain | Primary Functional Purpose | Authorized Data Scope |
| :---: | :--- | :--- | :--- | :--- |
| **1** | **Super Admin** | Administrative Governance | Top-level system governance, master configuration, database health, audit inspection, and audited emergency intervention. | Unrestricted System-Wide (All Editions, Zones, and Institutes). |
| **2** | **Admin** | Operational Administration | Operational administration, event scheduling, validator provisioning, project workload balancing, zone-specific jury account management, and result publishing. | System-Wide for Active Edition (Administrative & Operational Data). |
| **3** | **Validator** | Technical Validation Gate | Rigorous technical and compliance screening of submitted project proposals; execution of Approve, Return, or Reject decisions. | Assigned Zone(s) within Active Competition Edition. |
| **4** | **Head of Section (HoS)** | Institutional Operations | Academic lead responsible for project creation, student team curation (3–5 members), mentor assignment, proposal submission, and weekly monitoring. | Own Academic Section within Own Polytechnic Institute. |
| **5** | **Principal** | Institutional Oversight | Institutional executive monitoring overall participation, submission metrics, and validation progress across all departments. | Own Polytechnic Institute (All Sections) — **Strictly View-Only by Default**. |
| **6** | **Zonal Hosting Principal** | Zonal Logistics | Host institutional head coordinating physical venue logistics, exhibit spaces, safety, and check-in for zonal competitions. | Assigned Competition Zone Logistics & Roster Data. |
| **7** | **Jury Member** | Competitive Evaluation | Independent industry/academic expert appointed to a specific zone; executes rubric-based evaluation across the 110-point scale; locked score entry. | Authorized Projects in Assigned Competition Zone Only. |
| **8** | **Student Team Member** | Project Innovation | Core student innovator designing prototypes and preparing weekly updates; passive notification recipient in current baseline. | Own Assigned Project Team Profile (No Default Login). |
| **9** | **Faculty Mentor** | Academic Mentorship | Institutional faculty advisor providing continuous technical and ethical project guidance; passive notification recipient in baseline. | Own Mentored Project Profile (No Default Login). |
| **10** | **Public Viewer** | Public Engagement | External academic, industry, or public observer inspecting verified project showcases via mobile/printed QR codes. | Public Project Showcase (Explicitly Whitelisted Attributes Only). |

---

## 2. Administrative Hierarchy and Functional Relationships

### 2.1 Administrative Line Management vs. Operational Profiles

A frequent structural error in early requirements interpretations was the conflation of the **administrative reporting hierarchy** with the **operational project lifecycle**. In particular, placing academic heads, principals, or jury panels underneath operational validators or administrative staff completely violates organizational governance and institutional autonomy.

In the Poly Techfest 2026–27 architecture, a strict distinction is maintained between:
1. **The Administrative Line Management Tier:** Governing user account provisioning, system configuration, competition scheduling, zone allocations, queue monitoring, and system-wide audits.
2. **Independent Functional and Operational Profiles:** Operating within distinct institutional, evaluative, or public domains, interacting with the system horizontally across defined workflow boundaries.

#### The Administrative Management Tier
- **Super Admin (Tier 1):** Exercises apex governance over the entire digital infrastructure. Manages core system configurations, creates and supervises operational Admin accounts, enforces security baselines, and holds audited emergency override authority. Super Admin does *not* participate in day-to-day project validation or jury scoring.
- **Admin (Tier 2):** Serves as the operational engine of the festival. Operates with two distinct, segregated management responsibilities:
  - **Validator Management Subsystem:** Provisions, activates, and deactivates Validator accounts; assigns Validators to competition zones; monitors validation workload queues, turnaround times, and SLAs.
  - **Jury Member Management Subsystem:** Provisions, activates, and manages Jury Member accounts **specifically for corresponding competition zones** (`CONFIRMED BY USER-PROVIDED OFFICIAL CLARIFICATION`); associates each Jury Member with their appointed zone; assigns projects/panels within the zone; and monitors evaluation completion.
  - **Crucially, Admins do NOT make ordinary project validation decisions, nor do they evaluate projects or input jury scores.**

---

### 2.2 Segregation of Validator Management and Jury Member Management

A paramount architectural principle confirmed by departmental leadership is that **Validator Management and Jury Member Management are separate operational responsibilities** that must never be confused or merged:

```
+-----------------------------------------------------------------------------------------------------------------+
|                         OPERATIONAL SEGREGATION: VALIDATOR MANAGEMENT VS. JURY MANAGEMENT                       |
+=================================================================================================================+
| DIMENSION                  | VALIDATOR MANAGEMENT SUBSYSTEM               | JURY MEMBER MANAGEMENT SUBSYSTEM    |
+----------------------------+----------------------------------------------+-------------------------------------+
| Administrative Manager     | Admin                                        | Admin                               |
| Purpose of Managed Role    | Technical screening of proposal submissions  | Competitive evaluation of exhibits  |
| Account Creation Model     | Admin provisions for zone queue screening    | Admin creates specifically for zone |
| Zone Association           | Scoped to competition zone(s)                | Strictly associated with appointed  |
|                            | (1 primary + floating backups)              | competition zone                    |
| Automatic Statewide Access | Strictly Prohibited                          | Strictly Prohibited                 |
| Lifecycle Timing           | Active during pre-competition review campaign| Active during competition event days|
| Decision Output            | APPROVE / RETURN FOR CORRECTION / REJECT     | 110-Point Scorecard (Locked)        |
| Operational Entity         | Technical gatekeepers                        | Independent evaluators              |
+-----------------------------------------------------------------------------------------------------------------+
```

Admins maintain separate administration consoles, assignment workflows, and telemetry dashboards for Validators and Jury Members.

---

### 2.3 Organizational and Functional Relationship Architecture

The structural and operational relationships between all ten roles are illustrated in the architecture diagram below:

```
========================================================================================================================
                              POLY TECHFEST 2026–27: ORGANIZATIONAL & FUNCTIONAL TOPOLOGY
========================================================================================================================

    [ ADMINISTRATIVE GOVERNANCE HIERARCHY ]                      [ INDEPENDENT FUNCTIONAL & OPERATIONAL PROFILES ]
    ======================================                      =================================================

                +-----------------------+
                |      SUPER ADMIN      | <---------------------------------- [ Department / Sponsoring Authority ]
                |  (System Governance,  |
                |  Master Config, Audit)|
                +-----------+-----------+
                            |
                            | (Manages & Supervises)
                            v
                +-----------------------+                                [ INSTITUTIONAL ACADEMIC DOMAIN ]
                |         ADMIN         |                                ---------------------------------
                |  (Operations, Events, |                                +-------------------------------+
                |   Validator Mgmt,     |                                |          PRINCIPAL            |
                |   Jury Member Mgmt,   |                                |   (Executive Institutional    |
                |   Result Publishing)  |                                |     Oversight - View Only)    |
                +-----+-----------+-----+                                +---------------+---------------+
                      |           |                                                      | (Supervises within College)
        (Provisions,  |           | (Provisions specifically for Zone;                   v
         Assigns Zone)|           |  Assigns Panels; Monitors Scores)    +---------------+---------------+
                      v           v                                      |     HEAD OF SECTION (HoS)     |
                +-----------+   +-----------+   Reviews Proposals        |  (Project Creator, Team Lead, |
                | VALIDATOR |   |JURY MEMBER| <========================> |   Submitter, Weekly Reporter) |
                | (Proposal |   |  (Exhibit |   Returns Feedback         +-------+---------------+-------+
                | Screening |   | Evaluation| (Validator Reviews Prop;           |               |
                | Gatekeeper|   | Locked-Sc)|  Jury Evaluates Exhibit)           | Forms Team    | Assigns
                +-----------+   +-----+-----+                                    v               v
                      |               |                                  +-------+----+    +-----+-------+
                      |               | Evaluates Exhibits in Zone       |  STUDENTS  |    |   FACULTY   |
                      |               v                                  |  (3-5 per  |    |   MENTOR    |
    [ VENUE LOGISTICS DOMAIN ]   +------------------------+              |   Project) |    |  (1 Mentor) |
    --------------------------   | ZONAL HOSTING PRINCIPAL|              +-------+----+    +-----+-------+
    +------------------------+   | (Host Venue Logistics, |                      |               |
    | ZONAL HOSTING PRINCIPAL|   |  Physical Facilities,  |                      +-------+-------+
    | (Host Venue Logistics, |   |  Check-In Coordination)|                              |
    |  Physical Facilities,  |   +-----------+------------+                              | (Passive Notification
    |  Check-In Coordination)|               |                                           |  Recipients - No Login)
    +-----------+------------+               | Coordinates Physical                      v
                |                            | Exhibition Space            [ PUBLIC ENGAGEMENT DOMAIN ]
                +----------------------------+---------------------------> ----------------------------
                                                                           +--------------------------+
                                                                           |      PUBLIC VIEWER       |
                                                                           | (Unauthenticated QR Scan,|
                                                                           |  Approved Showcases Only)|
                                                                           +--------------------------+

========================================================================================================================
                                     KEY WORKFLOW INTERACTION BOUNDARIES
========================================================================================================================
  ─── Line Management:     Super Admin manages Admin.
  ─── Admin Operations:    Admin manages Validator accounts and Jury Member accounts as separate operational duties.
  ═══ Regulatory Gate:     HoS submits proposals to Validator queue; Validator executes Approve/Return/Reject.
  ─── Institutional Line:  Principal monitors HoS submissions within institution (strictly decoupled from validation).
  ─── Evaluation Line:     Admin provisions Jury specifically for Zone; Jury independently scores approved exhibits in Zone.
  ─── Public Showcase:     Approved projects generate verified QR profiles for public consumption (PII redacted).
========================================================================================================================
```

---

### 2.4 Separation of Duties (SoD) & Conflict of Interest (CoI) Matrix

To guarantee competitive fairness, data security, and operational integrity, the system enforces strict Separation of Duties (SoD) and Conflict of Interest (CoI) boundaries:

| Segregation Boundary / Conflict Rule | Rule Description & System Enforcement | Operational Rationale | Governing Decision & Baseline Ref |
| :--- | :--- | :--- | :--- |
| **SoD-01: Admin vs. Validator Separation** | Users possessing the `Admin` role are strictly prohibited from performing ordinary project validation decisions (`Approve`, `Return for Correction`, `Reject`). Validation decisions are reserved exclusively for authorized `Validator` accounts. | Prevents administrative officers from bypassing technical screening or exerting undue operational influence over competitive project selection. | `DEC-024`, Stakeholder Clarifications §5.1. Status: **SELECTED PROPOSED DESIGN – PENDING DEPARTMENTAL APPROVAL**. |
| **SoD-02: Validator Institutional Conflict Firewall** | A `Validator` must not be assigned to review, or permitted to claim, any project proposal originating from their own parent polytechnic institute or academic department. | Eliminates institutional bias, favoritism, or conflicts of interest during technical qualification. | `DEC-025`, `DEC-022`. Status: **SELECTED PROPOSED DESIGN – PENDING DEPARTMENTAL APPROVAL**. |
| **SoD-03: Jury Institutional Conflict Firewall** | A `Jury Member` is strictly prohibited from evaluating, viewing scoring rubrics for, or submitting scores for any project originating from an institution with which they are currently or recently affiliated. | Guarantees absolute impartiality in competitive award determinations and state qualification rankings. | `DEC-016` (Jury Conflict). Status: **PENDING OFFICIAL DECISION**. |
| **SoD-04: Locked-Score Two-Person Rule** | Once a `Jury Member` submits an evaluation score, it is immutably locked. No single administrator can alter it. Any post-submission correction requires an official written request from an `Admin` and independent electronic approval by the `Super Admin`. | Eliminates unilateral score manipulation or tampering while providing a legally defensible correction audit trail. | `DEC-017` (Score Correction Segregation). Status: **PENDING OFFICIAL DECISION**. |
| **SoD-05: HoS Self-Validation Prohibition** | A `Head of Section (HoS)` can create, edit draft proposals, and submit projects, but can never validate, approve, return, or reject any project proposal, including their own. | Enforces independent, objective regulatory scrutiny over all project submissions. | `Directive A1`, `Directive A2`. Status: **CONFIRMED BY STAKEHOLDER CLARIFICATION**. |
| **SoD-06: Principal Operational Isolation** | The `Principal` role is strictly read-only by default (`REQ-PRJ-010`). Principals cannot create projects, edit proposals, submit updates, validate submissions, or alter jury marks. | Decouples institutional administrative oversight from competitive technical validation (`Directive A5`, `DEC-020`). | `Directive A5`, `DEC-020`. Status: **CONFIRMED BY STAKEHOLDER CLARIFICATION**. |
| **SoD-07: Dual Role Restriction** | No individual user account may simultaneously hold active credentials for both an institutional role (`HoS`, `Principal`) and an evaluation/validation role (`Validator`, `Jury Member`) within the same competition edition. | Prevents role-switching exploits and ensures complete separation between applicant and evaluation entities. | Section 10 (`Q-18`). Status: **PENDING OFFICIAL DECISION**. |
| **SoD-08: Jury Zone Isolation Firewall** | A `Jury Member` can access only the projects and evaluation activities authorized for their assigned zone. They must not automatically receive access to all zones. | Enforces strict zone-based evaluation boundaries and prevents unauthorized access to competing zones (`CONFIRMED BY USER-PROVIDED OFFICIAL CLARIFICATION`). | User Official Clarification (Oct 2026). Status: **CONFIRMED BY USER-PROVIDED OFFICIAL CLARIFICATION**. |

---

### 2.5 Administrative vs. Operational Authority Boundaries

The boundary between administrative authority and operational validation/evaluation authority must be maintained with absolute clarity:

```
+-----------------------------------------------------------------------------------------------------------------+
|                                 ADMINISTRATIVE VS. OPERATIONAL AUTHORITY BOUNDARIES                             |
+=================================================================================================================+
| DIMENSION                  | ADMINISTRATIVE TIER (Super Admin / Admin)    | OPERATIONAL TIER (Validator / Jury) |
+----------------------------+----------------------------------------------+-------------------------------------+
| User Account Management    | Full Authority (Create, Activate, Deactivate)| No Authority (Consumers of Accounts)|
| Validator Management       | Full Authority (Admin manages Validators)    | No Authority                        |
| Jury Member Management     | Full Authority (Admin creates specifically   | No Authority                        |
|                            | for Zone and assigns panels)                 |                                     |
| System & Event Config      | Full Authority (Dates, Zones, Quotas)        | No Authority (Read Schedules Only)  |
| Queue Workload Management  | Full Authority (Monitor, Assign, Reassign)   | Claim / Process Assigned Workload   |
| Project Technical Screening| NO DECISION AUTHORITY (Strictly Prohibited)  | FULL AUTHORITY (Approve/Return/Rej) |
| Score Entry & Rubric Eval  | NO EVALUATION AUTHORITY (Strictly Prohibited)| FULL AUTHORITY (Independent Marks)  |
| Score Modification Post-Sub| Two-Person Rule (Admin Request + SA Approval)| No Authority (Permanently Locked)   |
| Result Publication         | Full Authority (Admin publishes results)     | No Authority                        |
| Emergency State Override   | Super Admin Only (Mandatory Audit Logging)   | No Authority                        |
+-----------------------------------------------------------------------------------------------------------------+
```

## 3. Comprehensive Role-by-Role Specification


### 3.1 Super Admin (System-Wide Governance & Audited Emergency Override)

#### 3.1.1 Role Overview
- **Purpose of the Role:** Serves as the ultimate technical and security custodian of the Poly Techfest digital platform. The Super Admin is responsible for system-level configuration, master entity management, security policy enforcement, high-level operational supervision, and audited emergency intervention.
- **Position within Application Hierarchy:** Apex tier of the administrative hierarchy (Tier 1). Operates directly above operational Admins.
- **Scope of Authority:** Global and unrestricted across all competition editions, geographic zones, polytechnic institutions, academic sections, and user accounts.
- **Role Classification:** Administrative Governance & Master Security Authority.

#### 3.1.2 Formal Responsibilities
1. Initialize, configure, and archive competition editions (e.g., Poly Techfest 2026–27 academic season).
2. Configure master district-to-zone geographical mappings (`DEC-019`) and maintain polytechnic institution catalogs.
3. Provision, activate, supervise, suspend, and deprovision operational `Admin` accounts.
4. Establish and enforce platform-wide security policies, password hygiene rules, session timeouts, and rate limits.
5. Review immutable platform-wide audit trails, security event telemetry, and administrative access logs.
6. Review, evaluate, and formally approve or reject extraordinary two-person jury score correction requests submitted by Admins (`DEC-017`).
7. Execute emergency system interventions, technical data corrections, and state recovery in the event of software faults or administrative impasses, subject to mandatory audit logging.
8. Maintain disaster recovery, cryptographic key management, and database operational health.

#### 3.1.3 Action-Level Permissions
- **Configure:** Full authority to create, modify, and delete global system settings, competition editions, district-zone allocations, evaluation criteria, and rubric score caps.
- **Manage Accounts:** Full authority to create, activate, deactivate, unlock, and reset credentials for operational `Admin` accounts; emergency override access for all accounts.
- **View:** Unrestricted visibility into all application entities, projects, validation queues, historical review cycles, raw jury scores, audit logs, and security telemetry.
- **Approve / Reject (Emergency Scope):** Authority to approve or reject two-person score correction requests (`DEC-017`).
- **Emergency State Override:** Authority to manually transition project or account states during operational crises, subject to non-bypassable audit logging (`AdminOverrideLog`).
- **Validate (Ordinary):** `NO`. Does NOT perform routine project validation decisions.
- **Evaluate (Jury):** `NO`. Does NOT evaluate projects or enter jury scores.
- **Publish Results:** `NO` (Routine publishing delegated to Admin; Super Admin possesses supervisory inspection rights).

#### 3.1.4 Prohibitions & Explicit Restrictions
1. **No Routine Project Validation:** The Super Admin must not claim or process projects in routine validation queues (`DEC-024`). Validation is strictly reserved for designated Validators.
2. **No Routine Jury Scoring:** The Super Admin must not act as a jury member, evaluate exhibits, or input competitive scores.
3. **No Unilateral Score Tampering:** The Super Admin cannot alter a submitted jury score unilaterally; modifications strictly require a formal submission by an Admin followed by Super Admin concurrence (`DEC-017`).
4. **No Direct Project Creation:** The Super Admin cannot create project proposals or student teams, ensuring separation between applicant institutions and platform custodians.

#### 3.1.5 Data Access Scope
- **Geographic Scope:** Statewide / All 6 Competition Zones.
- **Institutional Scope:** All polytechnic colleges and academic departments.
- **Temporal Scope:** Multi-Edition / All Historical and Active Seasons.
- **Entity Scope:** All operational, technical, institutional, evaluative, and audit records.

#### 3.1.6 Accountability & Supervision
- **Account Management:** Seeded securely via cryptographic migration scripts during deployment; managed directly by the designated Department / Sponsoring Authority.
- **Supervision:** Directly accountable to the Director and Steering Committee of the designated Department / Sponsoring Authority.
- **Audit Logging:** Every administrative action, configuration change, score correction approval, and emergency state override must generate an immutable record in `AuditLog` and `AdminOverrideLog` recording `actor_id`, `action`, `target_entity`, `old_value`, `new_value`, `ip_address`, and `timestamp_ist`.

#### 3.1.7 Role Interactions
- **With Admin:** Provisions Admin accounts; supervises operational performance; reviews and adjudicates score correction requests submitted by Admins; steps in during administrative deadlocks.
- **With Validators & Juries:** Inspects performance and audit logs; does not interact directly in routine workflows.
- **With System:** Enforces database constraints, backups, and encryption.

#### 3.1.8 Traceability & Decision Statuses
- **FRS Baseline:** Traced to FRS §4.2 (Super Admin administrative oversight).
- **Stakeholder Directives:** Stakeholder Clarifications §5.1 (Administrative Line Management).
- **Decision Status:** `CONFIRMED BY FRS` (Governance role); `SELECTED PROPOSED DESIGN – PENDING DEPARTMENTAL APPROVAL` (Exclusion from ordinary validation queues).

### 3.2 Admin (Operational Administration & Event/Validator/Jury Management)

#### 3.2.1 Role Overview
- **Purpose of the Role:** Acts as the chief operational administrator for the Poly Techfest competition. The Admin manages competition timelines, provisions and assigns operational validators, balances validation queues, creates and manages Jury Member accounts specifically for corresponding competition zones, coordinates zonal events, and publishes finalized competition results.
- **Position within Application Hierarchy:** Mid-tier administrative management (Tier 2), operating beneath the Super Admin and exercising operational management over Validators and Jury accounts.
- **Scope of Authority:** Statewide operational administration across the active competition edition.
- **Role Classification:** Operational Administration & Event Management.

#### 3.2.2 Formal Responsibilities
1. Provision, activate, monitor, suspend, and deactivate operational `Validator` accounts (`DEC-029`).
2. Assign Validators to specific competition zones based on institutional enrollment and geographic allocations (`DEC-025`).
3. Monitor validator queue depths, review turnaround times, SLA compliance, and backlog accumulation (`DEC-023`, `DEC-030`).
4. Reassign projects between validator queues or grant time-bounded cross-zone authorization to floating validators to resolve regional bottlenecks (`DEC-022`, `DEC-025`).
5. Configure zonal competition dates, event venues, presentation schedules, and registration window boundaries (`REQ-EVT-001`, `DEC-007`).
6. **Manage Jury Member Accounts & Zone Assignments:**
   - **Create Jury Member accounts** specifically for corresponding competition zones (`CONFIRMED BY USER-PROVIDED OFFICIAL CLARIFICATION`).
   - **Associate each Jury Member with their appointed competition zone**, ensuring they do not automatically receive access to all zones (`CONFIRMED BY USER-PROVIDED OFFICIAL CLARIFICATION`).
   - Manage Jury Member account lifecycles, zone associations, and panel assignments separately from Validator management.
   - Enforce that Jury Members can access only projects and evaluation activities authorized for their assigned zone.
7. Review locked jury score tables, identify discrepancies or technical scoring errors, and submit formal score correction requests to Super Admin (`DEC-017`).
8. Publish finalized, validated competition rankings and zonal/state results (`REQ-EVT-004`).
9. Generate operational reports, participation statistics, and institutional compliance dashboards for departmental leadership.

#### 3.2.3 Action-Level Permissions
- **Manage Validator Accounts:** Full authority to create, activate, deactivate, and reset passwords for `Validator` accounts (`DEC-029`).
- **Assign / Reassign Validators:** Full authority to assign Validators to competition zones, reassign pending projects between validators, and grant temporary cross-zone authorization (`DEC-025`).
- **Manage Jury Accounts & Zone Allocations:** Full authority to create, activate, deactivate, and manage `Jury Member` accounts specifically for corresponding competition zones, associating each jury member with their appointed zone (`CONFIRMED BY USER-PROVIDED OFFICIAL CLARIFICATION`).
- **Configure Events:** Authority to define registration window opening/closing timestamps, event dates, and physical venue parameters.
- **View:** Authority to view all project submissions, validation queues, historical review cycles, validator remarks, locked jury scores, and institutional statistics across all zones.
- **Request Score Correction:** Authority to initiate a formal, audited score correction request requiring Super Admin approval (`DEC-017`).
- **Publish:** Authority to publish finalized competition results, rankings, and award rosters (`REQ-EVT-004`).
- **Validate Projects (Ordinary):** `NO`. Strictly prohibited from executing `Approve`, `Return for Correction`, or `Reject` decisions on project submissions.
- **Evaluate Projects (Jury):** `NO`. Strictly prohibited from entering evaluation marks.
- **Manage Super Admin Accounts:** `NO`. Cannot create, edit, or deactivate Super Admin accounts.

#### 3.2.4 Prohibitions & Explicit Restrictions
1. **Strict Exclusion from Validation Decisions:** Admins must NOT perform project validation decisions (`DEC-024`). Technical screening is reserved exclusively for independent Validators.
2. **Strict Exclusion from Jury Scoring:** Admins must NOT enter jury scores, participate in scoring deliberations, or evaluate exhibits.
3. **No Unilateral Score Modification:** Admins cannot modify or overwrite submitted jury scores; any adjustment must be submitted as a formal request to Super Admin (`DEC-017`).
4. **No Direct Project Submission:** Admins cannot author, edit, or submit project proposals or student rosters on behalf of academic sections.
5. **Separation of Validator and Jury Management:** Admins must manage Jury accounts and Validator accounts as distinct operational duties; they must not merge jury credentials into validator pools or grant statewide evaluation access to zone-specific juries.

#### 3.2.5 Data Access Scope
- **Geographic Scope:** Statewide across all 6 competition zones for the active competition edition.
- **Institutional Scope:** All participating polytechnics and departments.
- **Temporal Scope:** Active competition edition (read-only historical access to prior archived editions).
- **Entity Scope:** User accounts (Validators, Juries), projects, validation queues, schedules, scores, and event logistics.

#### 3.2.6 Accountability & Supervision
- **Account Management:** Created, provisioned, and supervised directly by the `Super Admin`.
- **Supervision:** Accountable to the Super Admin and State Steering Committee.
- **Audit Logging:** All validator account modifications, jury account creations, zone assignments, cross-zone grants, project queue re-routings, event configurations, score correction requests, and result publication events are logged to `AuditLog`.

#### 3.2.7 Role Interactions
- **With Super Admin:** Receives operational mandate; submits score correction requests; escalates operational deadlocks.
- **With Validators:** Provisions credentials; assigns geographic zones; monitors review SLAs; reallocates overloaded queues.
- **With Juries:** Provisions panel credentials specifically for assigned zones; associates jury accounts with zones; schedules evaluation rosters; monitors score completion.
- **With Zonal Hosting Principals:** Coordinates physical venue setups, booth allocations, and check-in rosters.
- **With HoSs:** Monitored at an aggregate level; does not intervene in individual submissions except via system notifications.

#### 3.2.8 Traceability & Decision Statuses
- **FRS Baseline:** Traced to FRS §4.2 (Admin operational management), §5.5 (Jury management).
- **Stakeholder Directives:** Stakeholder Clarifications §5.1 (Separation of Admin Management from Validation); Official Stakeholder Requirement on Jury Account Management (October 2026).
- **Decision Status:** `CONFIRMED BY FRS` (Event management); `CONFIRMED BY USER-PROVIDED OFFICIAL CLARIFICATION` (Jury Member account creation by Admin, zone-specific assignment, management of jury accounts); `SELECTED PROPOSED DESIGN – PENDING DEPARTMENTAL APPROVAL` (Validator provisioning, zone assignment, exclusion from validation decisions).

### 3.3 Validator (Technical & Regulatory Project Validation Gate)

#### 3.3.1 Role Overview
- **Purpose of the Role:** Acts as the mandatory technical screening authority and regulatory compliance gate for all project proposals submitted by Heads of Section (`Directive A1`). Validators rigorously evaluate project problem statements, technical feasibility, methodology, student eligibility (3–5 members), mentor assignments, and safety compliance, ensuring only high-quality, compliant proposals advance.
- **Position within Application Hierarchy:** Specialized technical review role, administratively managed by the Admin, operating independently within assigned geographic competition zones.
- **Scope of Authority:** Strictly scoped to assigned competition zone(s) within the active competition edition (`DEC-025`).
- **Role Classification:** Technical Validation & Regulatory Compliance Gate.

#### 3.3.2 Formal Responsibilities
1. Access and inspect assigned project proposals within the designated competition zone queue.
2. Conduct comprehensive technical screening against established departmental criteria:
   - Clarity and originality of the problem statement.
   - Engineering and technical feasibility within polytechnic constraints.
   - Compliance of student team composition (mandatory 3 to 5 enrolled students) (`REQ-PRJ-002`).
   - Compliance of faculty mentor assignment (exactly one assigned mentor) (`REQ-PRJ-003`).
   - Absence of duplicate or substantially overlapping submissions (`DEC-021`).
3. Execute exactly one of three authorized validation decisions for every reviewed submission (`Directive A2`):
   - **`APPROVE`:** Advances project to active development and weekly progress tracking.
   - **`RETURN FOR CORRECTION`:** Returns project to the submitting HoS with mandatory written remarks specifying required adjustments (`Directive A4`).
   - **`REJECT`:** Permanently terminates the project's progression in the competition (`Directive A3`).
4. Enter detailed, constructive, and legally defensible written remarks for all `RETURN FOR CORRECTION` and `REJECT` decisions.
5. Re-evaluate resubmitted proposals that were previously returned, inspecting the specific corrective changes made by the HoS against historical submission versions (`Directive A4`).
6. Adhere to departmental review turnaround SLAs (e.g., initial review within 48–72 working hours) (`DEC-023`).

#### 3.3.3 Action-Level Permissions
- **View:** Authority to view full project submission details, student rosters, mentor profiles, uploaded technical documents, and historical review cycles for projects residing within their authorized zone.
- **Claim:** Authority to claim an unassigned project from their authorized zone queue, locking it for review (`DEC-022`).
- **Approve:** Authority to issue an `APPROVE` decision, transitioning project status to `APPROVED_FOR_DEVELOPMENT`.
- **Return for Correction:** Authority to issue a `RETURN FOR CORRECTION` decision with mandatory written feedback.
- **Reject:** Authority to issue a `REJECT` decision (subject to the confirmed rejection authority model under `DEC-028`).
- **View Validation History:** Authority to view all prior review cycles, historical return remarks, and resubmission snapshots linked to `submission_version_id`.
- **Cross-Zone Access:** Permitted ONLY WHEN explicitly granted temporary cross-zone authorization by an Admin (`DEC-025`).
- **Edit Project Submissions:** `NO`. Cannot edit or alter any technical data, problem statement, or student details submitted by HoS.
- **Manage User Accounts:** `NO`. Cannot create, edit, or deactivate any user accounts.
- **Configure Events / Dates:** `NO`. Cannot modify competition deadlines or rules.
- **Evaluate / Score (Jury):** `NO`. Cannot enter jury scores or alter competition rankings.
- **Publish Results:** `NO`. Cannot publish results.

#### 3.3.4 Prohibitions & Explicit Restrictions
1. **No Cross-Zone Infiltration:** Validators must NOT access, view, or review projects from zones outside their assigned zone, unless granted explicit, audited cross-zone access (`DEC-025`).
2. **Conflict of Interest Prohibition:** Validators are strictly prohibited from reviewing submissions originating from their own polytechnic college or academic department (`SoD-02`).
3. **No Direct Project Alteration:** Validators cannot make edits to project proposals. If data is flawed, they must issue a `RETURN FOR CORRECTION`.
4. **No Reversal of Terminal Rejection:** A Validator cannot unilaterally reopen or un-reject a project once a `REJECT` decision is finalized in the system (`Directive A3`).
5. **No Delegation of Decision Rights:** A Validator cannot delegate their login credentials or review tasks to unverified third parties.

#### 3.3.5 Data Access Scope
- **Geographic Scope:** Strictly restricted to assigned competition zone(s) (1 to 6).
- **Institutional Scope:** Projects from all polytechnics mapped to the assigned zone, excluding the Validator's parent institution.
- **Temporal Scope:** Active competition edition.
- **Entity Scope:** Assigned project submissions, team rosters, uploaded project documentation, and historical validation logs.

#### 3.3.6 Accountability & Supervision
- **Account Management:** Created, provisioned, assigned to zones, and managed by operational `Admin` accounts (`DEC-029`).
- **Supervision:** Supervised by `Admin` for queue velocity, review quality, and SLA adherence.
- **Audit Logging:** Every validation decision (`APPROVE`, `RETURN FOR CORRECTION`, `REJECT`) must be immutably recorded in `ProjectValidationHistory` capturing `validator_id`, `project_id`, `submission_version_id`, review cycle number, decision, mandatory remarks, and timestamp in IST.

#### 3.3.7 Role Interactions
- **With Head of Section (HoS):** Reviews proposals submitted by HoS; issues approvals, returns with feedback, or terminal rejections; evaluates resubmissions.
- **With Admin:** Provisioned and assigned to zones by Admin; monitored for workload balance; receives reassigned projects or temporary cross-zone grants.
- **With Principal & Students:** Interacts asynchronously via system notifications; no direct communication channel within the application.

#### 3.3.8 Traceability & Decision Statuses
- **FRS Baseline:** Replaces optional admin approval toggle in FRS v1.0 (§5.3, REQ-PRJ-008) based on post-FRS directives.
- **Stakeholder Directives:** Stakeholder Clarification Directives A1, A2, A3, A4.
- **Decision Status:** `SELECTED PROPOSED DESIGN – PENDING DEPARTMENTAL APPROVAL` (Dedicated Validator role `DEC-024`, zone scoping `DEC-025`, account management `DEC-029`); `PENDING OFFICIAL DECISION` (Unilateral vs concurred rejection authority `DEC-028`, assignment routing `DEC-026`, SLA rules `DEC-023`).

### 3.4 Head of Section (HoS) (Academic Lead & Primary Project Actor)

#### 3.4.1 Role Overview
- **Purpose of the Role:** Acts as the primary operational and academic anchor for student engineering projects within their polytechnic institute. The HoS is responsible for identifying innovative student concepts, assembling eligible student teams (3–5 members), assigning a qualified faculty mentor, submitting formal project proposals, submitting weekly longitudinal progress reports, and addressing corrective feedback from Validators.
- **Position within Application Hierarchy:** Institutional departmental lead, operating within their specific polytechnic college and academic section. Reports institutionally to the college Principal.
- **Scope of Authority:** Strictly bounded to projects and student teams belonging to their own academic section and polytechnic institute.
- **Role Classification:** Institutional Academic Lead & Primary Project Initiator.

#### 3.4.2 Formal Responsibilities
1. Conceptualize and author project proposals representing their academic department (e.g., Civil, Mechanical, Electrical, Computer, Electronics).
2. Curate and register student teams, verifying that each team consists of strictly **3 to 5 eligible, enrolled polytechnic students** (`REQ-PRJ-002`).
3. Appoint and link **exactly one faculty mentor** per project from the departmental faculty roster (`REQ-PRJ-003`).
4. Complete all mandatory project metadata fields: Project Title, Abstract, Problem Statement, Objectives, Technical Methodology, Category/Domain, Hardware/Software Components, and Estimated Budget.
5. Formally submit project proposals for validation before the institutional submission cutoff timestamp.
6. Conduct ongoing longitudinal project monitoring and submit **mandatory weekly progress updates** (consisting of progress percentage, milestone notes, media attachments, and prototype photographs) throughout the active development window (`REQ-MON-001`, `DEC-013`).
7. Review returned project proposals, address the specific corrective remarks provided by the Validator, modify necessary proposal data, and formally resubmit the project for revalidation (`Directive A4`).
8. Facilitate team coordination and physical presence for approved projects at Zonal and State competition venues.

#### 3.4.3 Action-Level Permissions
- **Create:** Authority to create draft project proposals and student teams within their assigned academic section (`REQ-PRJ-001`).
- **Edit (Draft State):** Full authority to edit all proposal fields, swap student team members, and modify mentor assignments while the project is in `DRAFT` status.
- **Submit:** Authority to formally transition a draft proposal to `SUBMITTED / PENDING_VALIDATION`.
- **Edit & Resubmit (Correction State):** Authority to edit requested fields and resubmit a project residing in `RETURNED_FOR_CORRECTION` status, transitioning it to `RESUBMITTED / PENDING_REVALIDATION`.
- **Submit Weekly Updates:** Authority to create, edit, and submit weekly progress reports and upload progress media for projects in `APPROVED_FOR_DEVELOPMENT` status (`REQ-MON-001`).
- **View:** Authority to view all project proposals, student rosters, validation statuses, historical validator remarks, and weekly progress histories belonging exclusively to their own academic section.
- **Validate Projects:** `NO`. Strictly prohibited from approving, returning, or rejecting any project proposal.
- **Edit Submitted / In-Review Projects:** `NO`. Project editing is strictly locked while under review.
- **Edit / Reopen Rejected Projects:** `NO`. Rejection is terminal in the standard competition workflow (`Directive A3`).
- **View Other Institutions' Projects:** `NO`. Cannot view unapproved drafts, proposals, or private data of other polytechnics.
- **Evaluate / Score:** `NO`. Cannot access jury scoring interfaces or enter marks.

#### 3.4.4 Prohibitions & Explicit Restrictions
1. **Self-Validation Prohibition:** An HoS can never validate, approve, return, or reject their own department's project submissions (`Directive A1`, `SoD-05`).
2. **Post-Submission Edit Lock:** Once a project is submitted (`SUBMITTED / PENDING_VALIDATION`), the HoS cannot alter project details or team composition unless the project is formally returned by a Validator.
3. **Terminal Rejection Invariant:** An HoS cannot edit, resubmit, or reopen a project that has been marked `REJECTED` by a Validator (`Directive A3`).
4. **Institutional Boundary Enforcement:** An HoS cannot view, access, or edit projects submitted by other academic sections or other polytechnic institutions.
5. **Team Size Enforcement:** The HoS cannot submit a team with fewer than 3 or more than 5 student members (`REQ-PRJ-002`).

#### 3.4.5 Data Access Scope
- **Geographic Scope:** Localized to their parent polytechnic institution's mapped zone.
- **Institutional Scope:** Strictly restricted to their parent polytechnic institute.
- **Section Scope:** Strictly restricted to their assigned academic section/department.
- **Temporal Scope:** Active competition edition.
- **Entity Scope:** Departmental project proposals, student team rosters, mentor assignments, weekly update records, and validator review remarks.

#### 3.4.6 Accountability & Supervision
- **Account Management:** Account creation and identity verification procedure is currently `PENDING OFFICIAL DECISION` (`DEC-029`, Section 10 `Q-01`, `Q-02`). Proposed model recommends Admin-provisioned accounts based on institutional faculty verification.
- **Supervision:** Supervised institutionally by their college `Principal`; supervised operationally by the assigned `Validator` through regulatory decisions.
- **Audit Logging:** All project creations, edits, submissions, resubmissions, team modifications, and weekly update postings are logged in `AuditLog` capturing `hos_user_id`, `project_id`, action, and IST timestamp.

#### 3.4.7 Role Interactions
- **With Students & Mentors:** Enrolls students, forms teams, and assigns mentors; gathers weekly technical updates.
- **With Validators:** Submits proposals for technical validation; receives approvals, returns with remarks, or rejections; resubmits corrected proposals.
- **With Principal:** Provides institutional visibility into departmental project submission volumes and weekly reporting progress.

#### 3.4.8 Traceability & Decision Statuses
- **FRS Baseline:** Traced to FRS §4.2, §5.1 (REQ-PRJ-001 to REQ-PRJ-004), §5.2, §5.4 (REQ-MON-001).
- **Stakeholder Directives:** Stakeholder Clarification Directives A1, A2, A3, A4.
- **Decision Status:** `CONFIRMED BY FRS` (Project creation, team composition, submission, weekly updates); `CONFIRMED BY STAKEHOLDER CLARIFICATION` (Mandatory validation queue re-entry, terminal rejection prohibition).

### 3.5 Institutional Principal (Executive Oversight & View-Only Monitoring)

#### 3.5.1 Role Overview
- **Purpose of the Role:** Serves as the executive head of a participating polytechnic institution, exercising institutional-level governance, progress monitoring, and compliance oversight across all academic sections within their college.
- **Position within Application Hierarchy:** Institutional executive tier. Operates above the Heads of Section within their specific college.
- **Scope of Authority:** Entire parent polytechnic institution across all academic departments.
- **Role Classification:** Institutional Executive Oversight (**Strictly View-Only by Default**).

#### 3.5.2 Formal Responsibilities
1. Monitor institution-wide participation metrics, project proposal volumes, and departmental distribution across all engineering branches within the polytechnic.
2. Track the operational status of all institutional projects through the competition lifecycle (`DRAFT`, `SUBMITTED`, `APPROVED`, `RETURNED_FOR_CORRECTION`, `REJECTED`, `REGISTERED_ZONAL`).
3. Monitor weekly progress reporting compliance and identify academic sections that are falling behind on mandatory milestone updates (`REQ-MON-001`, `DEC-013`).
4. Review validator return remarks and institutional rejection rates to maintain high academic and engineering submission standards.
5. Export institutional summary reports, participant rosters, and performance dashboards for institutional governance and departmental reporting.

#### 3.5.3 Action-Level Permissions
- **View:** Authority to view institutional dashboard, all project proposals, student rosters, mentor assignments, validation statuses, validator return remarks, rejection notices, and weekly progress submissions across all academic departments of their polytechnic college.
- **Export Reports:** Authority to export institutional project lists, participant directories, and weekly progress summaries.
- **Create / Edit Projects:** `NO`. Strictly prohibited from creating, authoring, editing, or deleting project proposals.
- **Submit Projects:** `NO`. Project submission is the exclusive operational responsibility of the HoS.
- **Validate Projects:** `NO`. Strictly prohibited from approving, returning, or rejecting project proposals (`Directive A5`, `DEC-020`).
- **Submit Weekly Updates:** `NO`. Weekly reporting is executed by the HoS.
- **Manage User Accounts:** `NO`. Cannot create, activate, or deactivate HoS or Validator accounts.
- **Evaluate / Score:** `NO`. Cannot enter jury evaluation marks.
- **Publish Results:** `NO`. Cannot publish competition results.

#### 3.5.4 Prohibitions & Explicit Restrictions
1. **Strictly Read-Only Operational Restriction:** The Principal role is **read-only by default** (`REQ-PRJ-010`, `Directive A5`). A Principal cannot intervene in project data, edit team members, or alter submission texts.
2. **No Project Validation Authority:** The Principal does not possess validation decision authority (`Directive A5`, `DEC-020`). Validation is an independent regulatory gate conducted by external Validators.
3. **No Cross-Institutional Visibility:** A Principal cannot access unapproved draft proposals, student details, or internal review remarks of any other polytechnic college.
4. **No Score Modification Authority:** A Principal cannot view raw jury marks prior to official publication, nor influence the evaluation process.

#### 3.5.5 Data Access Scope
- **Geographic Scope:** Localized to their parent polytechnic institution's mapped zone.
- **Institutional Scope:** Strictly restricted to their parent polytechnic institute (all departments).
- **Temporal Scope:** Active competition edition (with read-only access to historical institutional archives).
- **Entity Scope:** Institutional project proposals, participant directories, validation status summaries, and weekly reporting compliance logs.

#### 3.5.6 Accountability & Supervision
- **Account Management:** Account creation and identity verification procedure is currently `PENDING OFFICIAL DECISION` (`DEC-020`, Section 10 `Q-03`, `Q-05`). Proposed model recommends Admin-provisioned accounts based on official institutional executive registers.
- **Supervision:** Directly accountable to the designated Department / Sponsoring Authority.
- **Audit Logging:** All Principal portal logins, dashboard views, and report exports are logged in `AuditLog` for data access transparency.

#### 3.5.7 Role Interactions
- **With Head of Section (HoS):** Monitors departmental submission counts and compliance; conducts internal institutional reviews outside the application.
- **With Validator:** Completely decoupled from validation workflows (`Directive A5`); can view the outcome of validation decisions but cannot communicate or intervene within the system.
- **With Admin & Department:** Receives institutional notices and circulars.

#### 3.5.8 Traceability & Decision Statuses
- **FRS Baseline:** Traced to FRS §4.2, §5.3 (REQ-PRJ-010: View-only institutional monitoring dashboard).
- **Stakeholder Directives:** Stakeholder Clarification Directive A5, Decision DEC-020.
- **Decision Status:** `CONFIRMED BY STAKEHOLDER CLARIFICATION` (Decoupling of Principal review from validation; read-only default confirmed).

### 3.6 Zonal Hosting Principal (ZHP) (Venue Logistics & Event Host Coordination)

#### 3.6.1 Role Overview
- **Purpose of the Role:** Acts as the host institutional authority responsible for on-the-ground physical venue logistics, exhibit infrastructure, presentation staging, safety compliance, and physical registration check-in for a designated Zonal Level Competition event (`REQ-EVT-001`).
- **Position within Application Hierarchy:** Institutional head designated as the physical host for an entire geographic competition zone.
- **Scope of Authority:** Bounded to event logistics, venue coordination, and check-in rosters for projects allocated to their designated hosting zone.
- **Role Classification:** Zonal Event Host & Physical Logistics Coordinator.

#### 3.6.2 Formal Responsibilities
1. Coordinate physical venue infrastructure, presentation halls, exhibition stalls, 230V electrical power hookups, Wi-Fi connectivity, and display tables for competing project teams within the zone.
2. Review the official roster of approved projects registered for the zonal competition event within their host zone.
3. Manage physical team check-in and verify institutional attendance upon arrival at the competition venue.
4. Facilitate physical logistics, hospitality, and private evaluation room allocations for appointed Jury Members.
5. Enforce on-site laboratory safety, electrical fire prevention, and institutional conduct standards during physical project demonstrations.
6. Export logistical summaries, stall allocation rosters, and check-in attendance records for event administration.

#### 3.6.3 Action-Level Permissions
- **View Logistical Rosters:** Authority to view the list of approved, registered projects scheduled to exhibit at their host zone venue.
- **View Team Presentation Rosters:** Authority to view project titles, domain categories, exhibiting student names, and assigned stall/room allocations.
- **Mark Check-In Attendance:** Authority to mark physical team arrival and exhibit readiness in the event coordination interface (subject to departmental confirmation).
- **Export Rosters:** Authority to export stall allocation charts, security visitor passes, and venue check-in logs.
- **Validate Projects:** `NO`. Strictly prohibited from technical validation of project proposals.
- **Evaluate / Score Projects:** `NO`. Strictly prohibited from entering jury scores or evaluating exhibits.
- **Modify Competition Data:** `NO`. Cannot alter event dates, jury assignments, project technical descriptions, or competition rules.
- **Publish Results:** `NO`. Cannot publish competition results.

#### 3.6.4 Prohibitions & Explicit Restrictions
1. **No Evaluation Interference:** The Zonal Hosting Principal must NOT participate in project evaluation, influence jury deliberations, or view raw jury scoring rubrics.
2. **No Technical Submission Modification:** The ZHP cannot edit project proposals, replace student team members, or alter project titles.
3. **No Cross-Zone Logistical Access:** The ZHP cannot access venue data or project rosters belonging to other competition zones.
4. **No Account Provisioning:** The ZHP cannot create, activate, or deactivate Jury or Validator accounts.

#### 3.6.5 Data Access Scope
- **Geographic Scope:** Strictly restricted to their assigned hosting competition zone.
- **Institutional Scope:** Cross-institutional access limited strictly to projects registered to exhibit within their host zone.
- **Temporal Scope:** Active competition edition during the zonal event window.
- **Entity Scope:** Zonal project exhibit rosters, stall allocations, team attendance records, and venue schedules.

#### 3.6.6 Accountability & Supervision
- **Account Management:** Account creation and provisioning authority is currently `PENDING OFFICIAL DECISION` (`DEC-001`, Section 10 `Q-06`). Proposed model recommends Admin-provisioned host accounts tied to the host polytechnic's Principal profile.
- **Supervision:** Supervised administratively by the `Admin` and the State Steering Committee.
- **Audit Logging:** All venue check-in events, stall reallocations, and logistical report downloads are logged in `AuditLog`.

#### 3.6.7 Role Interactions
- **With Admin:** Coordinates event timelines, stall counts, and jury room requirements.
- **With Jury Members:** Provides physical hospitality and logistical support at the host institution.
- **With Student Teams & Mentors:** Manages physical venue check-in, stall distribution, and power arrangements upon arrival.

#### 3.6.8 Traceability & Decision Statuses
- **FRS Baseline:** Traced to FRS §4.2 (Zonal Event Management & Host Institution Coordination).
- **Stakeholder Directives:** Aligned with Zonal Competition operational structure.
- **Decision Status:** `PARTIALLY CONFIRMED BY FRS` (Host role recognized; precise operational permissions, check-in rights, and account provisioning require departmental operational sign-off under Section 10 `Q-06`).

### 3.7 Jury Member (Zone-Scoped Independent Evaluation & Locked Scoring)

#### 3.7.1 Role Overview
- **Purpose of the Role:** Acts as the independent technical evaluation authority responsible for conducting objective, rigorous, and impartial assessments of physical project prototypes, technical demonstrations, and oral presentations during Zonal and State Grand Finale competition events (`REQ-JRY-001`).
- **Position within Application Hierarchy:** Independent evaluation authority, appointed, provisioned, and managed by the Admin specifically for a designated competition zone (`CONFIRMED BY USER-PROVIDED OFFICIAL CLARIFICATION`).
- **Scope of Authority:** Strictly restricted to assigned projects and evaluation activities authorized for their assigned competition zone and evaluation panel.
- **Zone Association Mandate:** Each Jury Member must be associated with the zone for which they are appointed. Jury Members must NOT automatically receive access to all zones (`CONFIRMED BY USER-PROVIDED OFFICIAL CLARIFICATION`).
- **Role Classification:** Competitive Technical Evaluation Authority (Zone-Scoped).

#### 3.7.2 Formal Responsibilities
In strict accordance with official departmental directives, the Jury Member's responsibilities are bounded to:
1. **Reviewing Assigned Projects:** Inspecting project abstracts, engineering summaries, and presentation materials for projects explicitly assigned to their evaluation panel within their authorized competition zone.
2. **Evaluating Projects According to Approved Scoring Criteria:** Evaluating physical prototypes, technical demonstrations, and oral presentations against the approved evaluation rubric and criteria (the 110-point scale across 8 criteria, `DEC-002`).
3. **Entering Scores and Evaluation Remarks:** Entering individual criteria marks and qualitative evaluation remarks/feedback into the digital evaluation sheet, where required.
4. **Submitting Evaluation Results:** Formally submitting completed evaluation scorecards through the evaluation interface within the official competition session.
5. **Following the Approved Evaluation Process:** Adhering strictly to official evaluation guidelines, maintaining confidentiality, and declaring institutional conflicts of interest prior to judging (`DEC-016`, `SoD-03`).

*(Note: In compliance with departmental instructions, no additional responsibilities beyond those supported by the FRS and official decisions are assigned).*

#### 3.7.3 Action-Level Permissions
- **View Assigned Projects:** Authority to view project titles, abstracts, category, and technical summaries for projects explicitly assigned to their panel within their authorized competition zone.
- **Evaluate Assigned Projects:** Authority to evaluate physical demonstrations and prototypes for assigned projects within their authorized competition zone.
- **Enter Scores & Remarks:** Authority to input numeric marks (within valid criteria bounds) and enter evaluation remarks into the digital scorecard.
- **Submit Evaluation Results:** Authority to formally submit completed evaluation scorecards, transitioning score status to `LOCKED`.
- **View Own Submitted Scores:** Authority to view their own submitted score history in read-only mode.
- **Score Modification Post-Submission:** `NO`. Submitted scores CANNOT be modified or retracted by the Jury Member under any circumstances (the locked-score invariant, `REQ-JRY-004`).
- **Score Correction Workflow:** Score corrections require an authorized administrative process—specifically the two-person rule requiring an Admin request and Super Admin approval, recorded in `JuryScoreAuditLog` (`DEC-017`).
- **Access to Other Zones:** `NO`. Jury Members cannot view or evaluate projects in other competition zones unless an explicitly authorized cross-zone arrangement is established (`PENDING OFFICIAL CONFIRMATION`).
- **View Other Juries' Scores:** `NO`. Blind evaluation; cannot view scores entered by fellow jury members prior to official publication.
- **Validate Proposals:** `NO`. Cannot perform technical proposal validation or execute Approve/Return/Reject decisions.
- **Edit Project Submissions:** `NO`. Cannot edit proposal metadata, student details, or team rosters.
- **Publish Results:** `NO`. Cannot publish competition rankings or award winners.

#### 3.7.4 Prohibitions & Explicit Restrictions
1. **Zone-Based Access Restrictions:** A Jury Member should be able to access ONLY the projects and evaluation activities authorized for their assigned zone. Jury Members must NOT access projects belonging to other zones unless an explicitly authorized cross-zone arrangement is established (`CONFIRMED BY USER-PROVIDED OFFICIAL CLARIFICATION`). Cross-zone access exceptions remain `PENDING OFFICIAL CONFIRMATION`.
2. **The Locked-Score Invariant:** A Jury Member can NEVER edit, overwrite, or retract a score once submitted (`REQ-JRY-004`). Any modification requires an authorized administrative process (`DEC-017`).
3. **Institutional Conflict of Interest:** A Jury Member is strictly barred from evaluating or scoring projects originating from their own affiliated polytechnic or organization (`DEC-016`, `SoD-03`).
4. **No Cross-Panel / Unassigned Visibility:** A Jury Member cannot inspect marks awarded by other panel members during live judging, nor view projects unassigned to their panel.
5. **No Project Validation Authority:** A Jury Member cannot perform project technical screening or alter project qualification statuses.
6. **No Account Delegation:** Jury credentials are non-transferable and must be used exclusively by the assigned expert.

#### 3.7.5 Data Access Scope
- **Geographic Scope:** Strictly restricted to assigned competition zone (1 to 6).
- **Institutional Scope:** Cross-institutional access strictly limited to assigned non-conflicting projects within their host zone.
- **Temporal Scope:** Active evaluation window of the assigned competition event.
- **Entity Scope:** Assigned project abstracts, technical summaries, scoring rubric forms, and own submitted score logs.

#### 3.7.6 Accountability & Supervision
- **Account Management:** Created, provisioned, and assigned to specific competition zones exclusively by operational `Admin` accounts (`CONFIRMED BY USER-PROVIDED OFFICIAL CLARIFICATION`).
- **Zone Assignment Responsibility:** Admin is responsible for managing Jury Member accounts and their corresponding zone assignments.
- **Supervision:** Supervised by `Admin` for attendance, panel quorum, and evaluation completion.
- **Audit Logging:** Every score submission is immutably logged in `JuryScore` recording `jury_id`, `project_id`, `zone_id`, criteria marks, remarks, and timestamp (IST). Score adjustments are tracked in `JuryScoreAuditLog`.

#### 3.7.7 Role Interactions
- **With Admin:** Provisioned by Admin specifically for an appointed zone; receives panel assignments; monitored for quorum completion.
- **With Student Teams:** Inspects physical exhibits, witnesses demonstrations, and poses technical defense questions.
- **With Fellow Juries:** Operates within the same judging panel, scoring independently without visibility into peers' live marks.

#### 3.7.8 Traceability & Decision Statuses
- **FRS Baseline:** Traced to FRS §4.2, §5.5 (REQ-JRY-001 to REQ-JRY-005: Jury evaluation and locked scorecards).
- **Stakeholder Directives:** Official Stakeholder Requirement on Jury Account Management (October 2026); Decisions DEC-002, DEC-003, DEC-015, DEC-016, DEC-017.
- **Decision Status:** 
  - Jury Member account creation by Admin: `CONFIRMED BY USER-PROVIDED OFFICIAL CLARIFICATION`.
  - Zone-specific Jury Member assignment: `CONFIRMED BY USER-PROVIDED OFFICIAL CLARIFICATION`.
  - Enforced zone-based evaluation access: `CONFIRMED BY USER-PROVIDED OFFICIAL CLARIFICATION`.
  - Exact login method: `PENDING OFFICIAL CONFIRMATION` (unless specified elsewhere in source documents).
  - Cross-zone access exceptions: `PENDING OFFICIAL CONFIRMATION`.
  - Locked scores and two-person correction rule: `CONFIRMED BY FRS` (`REQ-JRY-004`) / `PENDING OFFICIAL DECISION` (`DEC-017`).

### 3.8 Student Team Member (Project Innovator & Passive Recipient)

#### 3.8.1 Role Overview
- **Purpose of the Role:** Acts as the primary innovator, prototype builder, and presenter in the Poly Techfest competition. Polytechnic students formulate engineering ideas, collaborate within a mandated team structure (strictly 3 to 5 students), execute physical prototype fabrication under mentor guidance, assemble weekly technical progress materials, and demonstrate their working engineering projects to jury panels.
- **Position within Application Hierarchy:** Direct competition participant and beneficiary.
- **Scope of Authority:** Individual assigned project team scope.
- **Role Classification:** Project Innovator & Participant (**Passive Notification Recipient in Current Baseline**).

#### 3.8.2 Formal Responsibilities
1. Conceptualize and design innovative engineering solutions to real-world technical or societal challenges.
2. Maintain active enrollment in good standing in a participating Government or Government-Aided Polytechnic institute.
3. Form a collaborative project team consisting of **strictly 3 to 5 enrolled students** (`REQ-PRJ-002`).
4. Provide technical descriptions, component lists, and budget estimates to the Head of Section for formal proposal authoring.
5. Execute physical prototyping, lab fabrication, software coding, and testing under the guidance of the assigned Faculty Mentor.
6. Provide weekly progress data, milestone achievements, test logs, and prototype photographs to the HoS for mandatory weekly system logging (`REQ-MON-001`).
7. Attend designated Zonal and State competition venues, setup exhibition stalls, operate prototypes, and deliver technical defense presentations to Jury Members.

#### 3.8.3 Action-Level Permissions
- **Application Login:** `NO`. Under the current official baseline, students do NOT possess dedicated application login credentials (`DEC-009`: PASSIVE RECIPIENTS).
- **Receive Notifications:** Authority to receive system-generated transactional notifications via email/SMS regarding project submission, validation approval, return for correction, zonal qualification, stall allocation, and awards.
- **Public QR Access:** Authority to scan and view public project showcase profiles via QR code (`REQ-PUB-001`).
- **Download Certificate (Future Scope):** If direct portal login is approved under `DEC-009` / `DEC-010`, authority would be limited strictly to downloading digital, QR-verifiable participation certificates.
- **Create / Edit / Submit Projects:** `NO`. Project proposals are authored and submitted exclusively by the HoS.
- **Submit Weekly Updates:** `NO`. Weekly progress reports are submitted into the system exclusively by the HoS.
- **View Administrative Data:** `NO`. Cannot access internal validator remarks, jury scoring sheets, or administrative logs.

#### 3.8.4 Prohibitions & Explicit Restrictions
1. **No Direct System Modification:** Students cannot log into the administrative portal, alter proposal data, or upload files directly into system queues.
2. **Team Size Restriction:** Students cannot participate in teams of fewer than 3 or more than 5 members (`REQ-PRJ-002`).
3. **Single-Project Participation Invariant:** A student cannot be registered simultaneously across multiple competing project teams within the same competition edition (`DEC-021`).
4. **No Direct Validation or Score Visibility:** Students cannot view intermediate validator notes or individual jury score breakdowns prior to official result publication.

#### 3.8.5 Data Access Scope
- **Geographic Scope:** N/A (No authenticated access).
- **Institutional Scope:** Own enrolled polytechnic institute.
- **Temporal Scope:** Active competition edition.
- **Entity Scope:** Passive notification payloads and public showcase attributes only.

#### 3.8.6 Accountability & Supervision
- **Account Management:** No login account in baseline. Student profile metadata (Full Name, Student Roll/Enrollment Number, Email, Mobile, Semester, Gender) is entered and verified by the `Head of Section`.
- **Supervision:** Supervised academically and technically by the `Faculty Mentor` and institutionally by the `Head of Section`.
- **Audit Logging:** Student profile additions, substitutions, and deletions performed by HoS are logged in `AuditLog`.

#### 3.8.7 Role Interactions
- **With Head of Section (HoS):** Enrolled into system by HoS; submits weekly update content to HoS.
- **With Faculty Mentor:** Receives regular technical guidance, laboratory supervision, and project direction.
- **With Jury Members:** Presents physical prototype demonstrations and answers technical questions during competition events.

#### 3.8.8 Traceability & Decision Statuses
- **FRS Baseline:** Traced to FRS §5.1 (REQ-PRJ-002: Team of 3 to 5 students), §5.2 (Participant management).
- **Stakeholder Directives:** Decision DEC-009 (Student & Mentor Portal Login).
- **Decision Status:** `CONFIRMED BY FRS` (Team composition of 3–5 students); `CONFIRMED AS NOTIFICATION-ONLY IN CURRENT BASELINE` (Direct student portal login is `PENDING OFFICIAL DECISION` under DEC-009).

### 3.9 Faculty Mentor (Technical Guide & Passive Recipient)

#### 3.9.1 Role Overview
- **Purpose of the Role:** Acts as the institutional academic and technical guide appointed to supervise a student project team. The Faculty Mentor provides continuous subject-matter guidance, oversees laboratory and workshop safety, verifies engineering methodologies, reviews weekly development milestones before submission, and accompanies student teams to competition venues.
- **Position within Application Hierarchy:** Institutional academic advisor within a specific polytechnic department.
- **Scope of Authority:** Assigned project team scope within their polytechnic institute.
- **Role Classification:** Academic Mentor & Technical Guide (**Passive Notification Recipient in Current Baseline**).

#### 3.9.2 Formal Responsibilities
1. Guide student teams through literature review, technical architecture formulation, component selection, and prototype development.
2. Supervise laboratory testing, workshop machining, high-voltage electrical experimentation, and chemical safety protocols.
3. Review and verify weekly technical progress reports, milestone percentages, and test results before the HoS submits them to the digital platform (`REQ-MON-001`).
4. Uphold academic integrity, verify originality, and ensure the project avoids plagiarism or intellectual property infringement.
5. Accompany the student team to Zonal and State competition venues, facilitating physical setup and ensuring institutional conduct standards.

#### 3.9.3 Action-Level Permissions
- **Application Login:** `NO`. Under the current official baseline, faculty mentors do NOT possess dedicated application login credentials (`DEC-009`: PASSIVE RECIPIENTS).
- **Receive Notifications:** Authority to receive system-generated transactional notifications via email/SMS regarding project validation decisions, return remarks, event schedules, and awards.
- **Public QR Access:** Authority to scan and view public project showcase profiles via QR code (`REQ-PUB-001`).
- **Download Certificate (Future Scope):** If direct portal login is approved under `DEC-009` / `DEC-010`, authority would be limited to viewing the mentored project profile and downloading a verifiable digital Mentorship Certificate.
- **Create / Edit / Submit Projects:** `NO`. Project proposals are authored and submitted exclusively by the HoS.
- **Validate Projects:** `NO`. Cannot validate proposals or execute Approve/Return/Reject decisions.
- **Evaluate Projects:** `NO`. Cannot act as a jury member or score projects.

#### 3.9.4 Prohibitions & Explicit Restrictions
1. **No Direct System Modification:** Mentors cannot log into the platform, alter project data, or submit weekly updates directly.
2. **One Mentor Per Project Invariant:** A project cannot have multiple mentors; exactly one faculty mentor must be assigned per project (`REQ-PRJ-003`).
3. **No Self-Evaluation:** A faculty mentor can never evaluate or score their own mentored projects in competition events (`SoD-03`).
4. **No Direct Validation Rights:** A mentor cannot perform project technical validation.

#### 3.9.5 Data Access Scope
- **Geographic Scope:** N/A (No authenticated access).
- **Institutional Scope:** Own polytechnic institute and academic department.
- **Temporal Scope:** Active competition edition.
- **Entity Scope:** Passive notification payloads and public showcase attributes only.

#### 3.9.6 Accountability & Supervision
- **Account Management:** No login account in baseline. Mentor profile metadata (Full Name, Designation, Department, Email, Mobile) is entered and linked to the project proposal by the `Head of Section`.
- **Supervision:** Supervised institutionally by the `Head of Section` and the `Principal`.
- **Audit Logging:** Mentor assignments and modifications performed by HoS are logged in `AuditLog`.

#### 3.9.7 Role Interactions
- **With Students:** Provides regular technical mentorship, prototype testing supervision, and presentation coaching.
- **With Head of Section (HoS):** Collaborates on project definition; reviews weekly progress before HoS submits updates.
- **With Zonal Hosts & Event Organizers:** Coordinates travel and attendance logistics at competition venues.

#### 3.9.8 Traceability & Decision Statuses
- **FRS Baseline:** Traced to FRS §5.1 (REQ-PRJ-003: Exactly one mentor per project).
- **Stakeholder Directives:** Decision DEC-009 (Student & Mentor Portal Login).
- **Decision Status:** `CONFIRMED BY FRS` (One mentor requirement); `CONFIRMED AS NOTIFICATION-ONLY IN CURRENT BASELINE` (Direct mentor portal login is `PENDING OFFICIAL DECISION` under DEC-009).

### 3.10 Public Viewer (External Consumer & QR Showcase Access)

#### 3.10.1 Role Overview
- **Purpose of the Role:** Represents external citizens, industry representatives, prospective employers, academic visitors, and fellow students accessing verified, non-confidential project showcase profiles by scanning physical or digital QR codes displayed on competition exhibits (`REQ-PUB-001`).
- **Position within Application Hierarchy:** External, unauthenticated public consumer tier.
- **Scope of Authority:** Strictly limited to whitelisted, public-facing project showcase attributes for officially approved projects.
- **Role Classification:** Public Showcase Consumer (Unauthenticated).

#### 3.10.2 Formal Responsibilities
1. Scan printed or mobile QR codes displayed on project posters, exhibition stalls, or event badges.
2. Inspect verified project summaries, technical abstracts, engineering domains, and approved demonstration media.
3. Access verified project authenticity details (e.g., official competition edition, participating polytechnic name, unique Project ID).

#### 3.10.3 Action-Level Permissions
- **View Public Project Profile:** Authority to view publicly exposed project attributes via unique, tamper-evident QR URLs (`/public/projects/{qr_token}`).
- **View Showcase Attributes:** Authority to inspect:
  - Unique Project Identification Code (`project_id`).
  - Project Title and Academic Domain / Engineering Category.
  - Public Abstract and Problem Statement Synopsis.
  - Participating Polytechnic College Name and District.
  - Active Competition Edition (e.g., 2026–27).
  - Approved Public Media (photographs of prototype, approved demonstration videos).
  - Public Award Badges / State Finalist status (post-official publication).
- **View Private / PII Data:** `NO`. Strictly prohibited from viewing student mobile numbers, emails, home addresses, student roll numbers, or mentor personal contact details.
- **View Internal Operational Data:** `NO`. Cannot view validator identities, return remarks, rejection logs, or intermediate raw jury scores.
- **Edit / Submit Data:** `NO`. Read-only consumption; cannot input data or alter system state.

#### 3.10.4 Prohibitions & Explicit Restrictions
1. **Strict Exclusion of Student PII:** The public QR endpoint must NEVER expose sensitive Personally Identifiable Information (PII) including student phone numbers, email addresses, enrollment numbers, or residential data (`DEC-006`). Exposing student/mentor names is subject to official departmental confirmation under `DEC-006`.
2. **No Access to Unapproved Submissions:** Projects in `DRAFT`, `SUBMITTED`, `RETURNED_FOR_CORRECTION`, or `REJECTED` states must NEVER generate publicly accessible QR profiles.
3. **No Access to Evaluation Deliberations:** Public viewers cannot view individual jury criteria marks, judge identities, or live score tallies.
4. **Anti-Scraping Compliance:** Public endpoint access is subject to strict IP-based rate limiting to prevent bulk scraping or denial-of-service (`DEC-018`).

#### 3.10.5 Data Access Scope
- **Geographic Scope:** Statewide / Public Internet.
- **Institutional Scope:** Whitelisted attributes of approved projects across all participating polytechnics.
- **Temporal Scope:** Published projects across active and historical competition editions.
- **Entity Scope:** Public showcase projection of `Project` entity (`title`, `abstract`, `category`, `institution_name`, `media_urls`).

#### 3.10.6 Accountability & Supervision
- **Account Management:** No user account required. Completely unauthenticated public access.
- **Supervision:** Monitored via platform security telemetry, web application firewall (WAF), and automated rate-limiting middleware.
- **Audit Logging:** Anonymized HTTP access logs capture IP address, user-agent, requested `qr_token`, and timestamp in IST.

#### 3.10.7 Role Interactions
- **With System:** Interacts asynchronously via HTTPS GET requests to QR code endpoints.
- **With Physical Exhibits:** Provides immediate digital context to physical prototypes showcased at Zonal and State exhibitions.

#### 3.10.8 Traceability & Decision Statuses
- **FRS Baseline:** Traced to FRS §5.6 (REQ-PUB-001 to REQ-PUB-003: Public project information via QR codes).
- **Stakeholder Directives:** Decision DEC-006 (Public Display of Names and PII Protection), Decision DEC-018 (Public QR Anti-Scraping Rate Limits).
- **Decision Status:** `CONFIRMED BY FRS` (Public QR project profile); `PENDING OFFICIAL DECISION` (PII redaction policy regarding student/mentor names under `DEC-006`, rate-limiting thresholds under `DEC-018`).

## 4. Login Methods and Authentication Requirements

### 4.1 Security Dimension Framework (The 11 Analysis Parameters)

To ensure comprehensive security engineering and prevent undocumented assumptions, the authentication architecture evaluates every user role across **eleven standardized security dimensions**:

```
+-------------------------------------------------------------------------------------------------------------------+
|                                  THE ELEVEN AUTHENTICATION ANALYSIS PARAMETERS                                    |
+===================================================================================================================+
| [D-01] Login Requirement:        Whether authenticated interactive portal access is required for the role.       |
| [D-02] Login Identifier:         The primary unique credential used to identify the account (Email, Mobile, UID).|
| [D-03] Authentication Method:    The verification factor (Password, Time-based OTP, SMS OTP, FIDO2/MFA).         |
| [D-04] Account Creation:         The provisioning actor and mechanism (Admin-created, Super Admin, Self-reg).    |
| [D-05] Identity Verification:    The protocol used to verify identity prior to issuing active credentials.        |
| [D-06] Initial Password Setup:   The mechanism used to establish initial secure credentials on first access.     |
| [D-07] Password Reset / Recovery:The procedure for credential recovery upon loss or compromise.                  |
| [D-08] Activation / Deactivation:Lifecycle controls governing account suspension, reactivation, and offboarding. |
| [D-09] Session & Token Lifetime: Session duration, idle timeouts, JWT token lifetimes, and explicit revocation.  |
| [D-10] Lockout & Rate Limiting:  Thresholds for progressive delay, failed-attempt lockouts, and unlock mechanics.|
| [D-11] Audit & Telemetry:        Security event logging, login history, client IP, user-agent, and IST timestamps.|
+-------------------------------------------------------------------------------------------------------------------+
```

> [!IMPORTANT]
> **Strict Authentication Rule:** In strict accordance with departmental governance directives:
> 1. Parameters officially confirmed by source documents or official user clarifications are designated as **`CONFIRMED BY FRS`**, **`CONFIRMED BY STAKEHOLDER CLARIFICATION`**, or **`CONFIRMED BY USER-PROVIDED OFFICIAL CLARIFICATION`** (e.g., Jury Member account creation by Admin specifically for a competition zone).
> 2. Authentication mechanisms that are not explicitly mandated in source documents (such as exact login identifiers, passwords vs. OTP, or cross-zone access exceptions) are formally designated as **`PENDING OFFICIAL CONFIRMATION`**. While recommended technical implementations are provided for architectural planning, they are segregated from confirmed requirements and must not be treated as approved policies until formal written sign-off is granted.

---

### 4.2 Role-by-Role Authentication Specifications

---

#### 4.2.1 Super Admin Authentication Specification
- **[D-01] Login Required:** **YES (Mandatory).**
- **[D-02] Login Identifier:** 
  - *Confirmed Status:* **`PENDING OFFICIAL CONFIRMATION`** (FRS §4.2 mentions secure login but does not fix the identifier).
  - *Recommended Technical Architecture:* Dedicated institutional administrative email address (e.g., `superadmin@techfest.gov.in`) or immutable system username.
- **[D-03] Authentication Method:**
  - *Confirmed Status:* **`PENDING OFFICIAL CONFIRMATION`** (Password is implicit in FRS §4.2; MFA requirement is unconfirmed).
  - *Recommended Technical Architecture:* Cryptographically salted password (Bcrypt work factor 12) coupled with mandatory Multi-Factor Authentication (Time-based One-Time Password - TOTP via RFC 6238 / Google Authenticator) (`REC-SEC-001`).
- **[D-04] Account Creation Method:** Initial bootstrap account created via offline database migration scripts; subsequent accounts created exclusively by existing Super Admin.
- **[D-05] Identity Verification:** In-person / official departmental executive authorization by the Sponsoring Authority.
- **[D-06] Initial Password Setup:** Cryptographically random initial secret generated during migration; mandatory forced password change upon first interactive login.
- **[D-07] Password Reset & Recovery:** Offline cryptographic recovery procedure via secure command-line tooling requiring server-level host access; no unauthenticated public email reset endpoint to prevent takeover.
- **[D-08] Activation / Deactivation:** Super Admin accounts can only be deactivated by another authorized Super Admin or via direct database migration.
- **[D-09] Session & Token Lifetime:** Short-lived JWT access tokens (15 minutes); idle session timeout of 15 minutes; absolute maximum session lifetime of 4 hours; explicit revocation on logout.
- **[D-10] Lockout & Rate Limiting:** Account locked after 3 consecutive failed attempts; requires 30-minute cooling period or host-level administrative unlock; progressive delay on login endpoint.
- **[D-11] Audit & Telemetry:** Every login attempt (successful or failed), password change, and session termination must be permanently logged in `AuditLog` with IP address, user-agent, and IST timestamp.

---

#### 4.2.2 Admin Authentication Specification
- **[D-01] Login Required:** **YES (Mandatory).**
- **[D-02] Login Identifier:**
  - *Confirmed Status:* **`PENDING OFFICIAL CONFIRMATION`** (FRS §4.2).
  - *Recommended Technical Architecture:* Official departmental email address (e.g., `admin@techfest.gov.in`).
- **[D-03] Authentication Method:**
  - *Confirmed Status:* **`PENDING OFFICIAL CONFIRMATION`**.
  - *Recommended Technical Architecture:* High-entropy password (minimum 12 characters) with mandatory MFA (TOTP / SMS OTP) recommended for all operational administrators (`REC-SEC-002`).
- **[D-04] Account Creation Method:** Created and provisioned exclusively by the `Super Admin` (`CONFIRMED BY GOVERNANCE BASELINE`).
- **[D-05] Identity Verification:** Administrative order issued by Sponsoring Authority appointing the official as Competition Administrator.
- **[D-06] Initial Password Setup:** Time-bounded, cryptographically signed activation token sent to the administrator's verified departmental email; mandatory password initialisation on first login.
- **[D-07] Password Reset & Recovery:** Assisted administrative reset initiated exclusively by the `Super Admin`; temporary one-time reset link delivered to verified email.
- **[D-08] Activation / Deactivation:** Controlled directly by `Super Admin` via administrative toggle; deactivation immediately revokes all active JWT tokens.
- **[D-09] Session & Token Lifetime:** 30-minute access token lifetime; 30-minute idle session timeout; 8-hour maximum continuous session duration; strict token invalidation upon explicit logout.
- **[D-10] Lockout & Rate Limiting:** Account locked after 5 consecutive failed login attempts; requires 15-minute lockout period or Super Admin unlock.
- **[D-11] Audit & Telemetry:** Immutable logging of all login successes, failures, IP addresses, session identifiers, and account modifications in `AuditLog`.

---

#### 4.2.3 Validator Authentication Specification
- **[D-01] Login Required:** **YES (Mandatory).**
- **[D-02] Login Identifier:**
  - *Confirmed Status:* **`PENDING OFFICIAL CONFIRMATION`** (Section 10 `Q-09`).
  - *Recommended Technical Architecture:* Institutional academic email address (e.g., `validator.civil@polytechnic.gov.in`).
- **[D-03] Authentication Method:**
  - *Confirmed Status:* **`PENDING OFFICIAL CONFIRMATION`** (Whether passwords, OTP, or dual factors are required is unconfirmed).
  - *Recommended Technical Architecture:* High-entropy password; optional email-based OTP verification during validation campaign weeks (`REC-SEC-003`).
- **[D-04] Account Creation Method:** Created, provisioned, and activated exclusively by operational `Admin` accounts (`SELECTED PROPOSED DESIGN – PENDING DEPARTMENTAL APPROVAL`, `DEC-029`). No self-registration.
- **[D-05] Identity Verification:** Verification of polytechnic faculty credentials and technical review appointment order by the Admin prior to account activation.
- **[D-06] Initial Password Setup:** System generates secure, single-use activation URL (valid for 24 hours) delivered to the validator's institutional email; mandatory password creation on first access.
- **[D-07] Password Reset & Recovery:** Self-service password reset via signed email link, or assisted reset by an `Admin`.
- **[D-08] Activation / Deactivation:** Managed directly by `Admin` (`DEC-029`). Validators are activated prior to validation windows and deactivated or archived post-competition.
- **[D-09] Session & Token Lifetime:** 30-minute access token; 20-minute idle session timeout; forced re-authentication after 8 hours; active session termination on deactivation.
- **[D-10] Lockout & Rate Limiting:** Account locked for 15 minutes after 5 failed attempts; IP-based rate limiting on login endpoint (max 10 attempts per minute).
- **[D-11] Audit & Telemetry:** All authentication events logged in `AuditLog`; all validation decisions logged in `ProjectValidationHistory` capturing `validator_id`, timestamp, and client IP.

---

#### 4.2.4 Head of Section (HoS) Authentication Specification
- **[D-01] Login Required:** **YES (Mandatory).**
- **[D-02] Login Identifier:**
  - *Confirmed Status:* **`PENDING OFFICIAL CONFIRMATION`** (Section 10 `Q-04`).
  - *Recommended Technical Architecture:* Institutional departmental email address or official institutional mobile number.
- **[D-03] Authentication Method:**
  - *Confirmed Status:* **`PENDING OFFICIAL CONFIRMATION`** (Password vs OTP vs Institutional SSO is unconfirmed).
  - *Recommended Technical Architecture:* Salted password (minimum 8 characters) with email-based password recovery (`REC-SEC-004`).
- **[D-04] Account Creation Method:**
  - *Confirmed Status:* **`PENDING OFFICIAL CONFIRMATION`** (Section 10 `Q-01`).
  - *Recommended Technical Architecture:* Admin-provisioned accounts based on institutional staff registers submitted by polytechnic principals, or departmental verified onboarding. Self-registration without administrative verification is strongly discouraged.
- **[D-05] Identity Verification:** Verification against official polytechnic faculty directories and Principal endorsement (`Q-02`).
- **[D-06] Initial Password Setup:** Secure activation link dispatched to verified departmental email; mandatory password initialisation.
- **[D-07] Password Reset & Recovery:** Self-service password reset via time-bounded (15-minute) email token; fallback assisted reset by Admin (`Q-10`).
- **[D-08] Activation / Deactivation:** Activated by Admin for the active competition season; deactivated or transitioned to read-only upon academic transfer or festival conclusion.
- **[D-09] Session & Token Lifetime:** 60-minute access token; 30-minute idle timeout; token invalidation on explicit logout.
- **[D-10] Lockout & Rate Limiting:** 5 consecutive failed attempts trigger a 15-minute account lock; progressive delay applied to login endpoint.
- **[D-11] Audit & Telemetry:** All logins, failed attempts, proposal submissions, and weekly update edits logged in `AuditLog` with `hos_user_id` and IST timestamp.

---

#### 4.2.5 Institutional Principal Authentication Specification
- **[D-01] Login Required:** **YES (Mandatory).**
- **[D-02] Login Identifier:**
  - *Confirmed Status:* **`PENDING OFFICIAL CONFIRMATION`** (Section 10 `Q-05`).
  - *Recommended Technical Architecture:* Official institutional executive email (e.g., `principal@polytechnic.gov.in`).
- **[D-03] Authentication Method:**
  - *Confirmed Status:* **`PENDING OFFICIAL CONFIRMATION`** (Section 10 `Q-05`).
  - *Recommended Technical Architecture:* High-entropy password; discrete from HoS credentials (`REC-SEC-005`).
- **[D-04] Account Creation Method:**
  - *Confirmed Status:* **`PENDING OFFICIAL CONFIRMATION`** (Section 10 `Q-03`).
  - *Recommended Technical Architecture:* Admin-provisioned based on official gazetted Principal postings. Must NOT share accounts with HoS.
- **[D-05] Identity Verification:** Direct departmental executive verification by Sponsoring Authority.
- **[D-06] Initial Password Setup:** Secure activation link sent to the official principal email address; mandatory credential setup.
- **[D-07] Password Reset & Recovery:** Self-service email reset token; assisted reset by Super Admin / Admin upon official request.
- **[D-08] Activation / Deactivation:** Maintained across academic years; updated by Admin upon administrative transfers of polytechnic leadership.
- **[D-09] Session & Token Lifetime:** 60-minute access token; 30-minute idle session timeout; explicit session invalidation on logout.
- **[D-10] Lockout & Rate Limiting:** 5 failed attempts trigger 15-minute lockout; IP rate limits enforced.
- **[D-11] Audit & Telemetry:** All logins, report exports, and institutional dashboard views logged in `AuditLog`.

---

#### 4.2.6 Zonal Hosting Principal (ZHP) Authentication Specification
- **[D-01] Login Required:** **YES (Mandatory for Host Venue Coordination).**
- **[D-02] Login Identifier:**
  - *Confirmed Status:* **`PENDING OFFICIAL CONFIRMATION`** (Section 10 `Q-06`).
  - *Recommended Technical Architecture:* Host institutional email address or host-specific administrative login identifier.
- **[D-03] Authentication Method:**
  - *Confirmed Status:* **`PENDING OFFICIAL CONFIRMATION`**.
  - *Recommended Technical Architecture:* Secure password; dual-scoped profile linked to host principal account (`REC-SEC-006`).
- **[D-04] Account Creation Method:**
  - *Confirmed Status:* **`PENDING OFFICIAL CONFIRMATION`** (Section 10 `Q-06`).
  - *Recommended Technical Architecture:* Provisioned by `Admin` upon finalizing zonal host polytechnic selections.
- **[D-05] Identity Verification:** Official notification designating the polytechnic as the Zonal Competition Host.
- **[D-06] Initial Password Setup:** Activation email with time-limited credential setup token.
- **[D-07] Password Reset & Recovery:** Self-service email reset; assisted reset by Admin.
- **[D-08] Activation / Deactivation:** Activated 30 days prior to zonal competition; deactivated following completion of zonal event logistics.
- **[D-09] Session & Token Lifetime:** 60-minute access token; 30-minute idle timeout.
- **[D-10] Lockout & Rate Limiting:** Standard 5-attempt threshold with 15-minute lockout.
- **[D-11] Audit & Telemetry:** Logistical views, stall allocations, and check-in actions recorded in `AuditLog`.

---

#### 4.2.7 Jury Member Authentication Specification
- **[D-01] Login Required:** **YES (Mandatory for Scoring).**
- **[D-02] Login Identifier:**
  - *Confirmed Status:* **`PENDING OFFICIAL CONFIRMATION`** (Section 10 `Q-07`, unless specified elsewhere in source documents).
  - *Recommended Technical Architecture:* Registered professional email address or verified mobile number.
- **[D-03] Authentication Method:**
  - *Confirmed Status:* **`PENDING OFFICIAL CONFIRMATION`** (Whether standard password, SMS OTP, or email OTP is required).
  - *Recommended Technical Architecture:* High-entropy password, or secure single-session mobile/email OTP issued during physical event check-in (`REC-SEC-007`).
- **[D-04] Account Creation Method:**
  - *Confirmed Status:* **`CONFIRMED BY USER-PROVIDED OFFICIAL CLARIFICATION`**.
  - **Jury Member accounts are created exclusively by the Admin.**
  - **Admin creates Jury Member accounts specifically for the corresponding competition zone.**
  - Admin is responsible for managing Jury Member accounts and their corresponding zone assignments.
- **[D-05] Zone Association Mandate:**
  - *Confirmed Status:* **`CONFIRMED BY USER-PROVIDED OFFICIAL CLARIFICATION`**.
  - **Each Jury Member must be associated with the zone for which they are appointed.**
  - **Jury Members must NOT automatically receive access to all zones.**
  - The system must enforce zone-based access restrictions. A Jury Member can access only the projects and evaluation activities authorized for their assigned zone.
  - Cross-zone access exceptions: **`PENDING OFFICIAL CONFIRMATION`** (unless an explicitly authorized cross-zone arrangement is established).
- **[D-06] Identity Verification:** Verification via official appointment letter and government photo ID check upon physical venue arrival.
- **[D-07] Initial Password Setup:** Secure activation link dispatched to verified email prior to event, or pre-generated secure credential envelope issued at venue check-in.
- **[D-08] Password Reset & Recovery:** Immediate on-site assisted reset by operational Admin present at the competition venue.
- **[D-09] Activation / Deactivation:** Activated on the morning of the competition event; deactivated immediately following score finalization and quorum verification.
- **[D-10] Session & Token Lifetime:** Event-bounded session (4 to 8 hours); active token auto-revoked upon panel score completion.
- **[D-11] Lockout & Rate Limiting:** 5 failed attempts trigger a 10-minute lockout; on-site admin unlock available.
- **[D-12] Audit & Telemetry:** Score submissions logged immutably in `JuryScore`; score adjustments tracked in `JuryScoreAuditLog`.

---

#### 4.2.8 Student Team Member Authentication Specification
- **[D-01] Login Required:** **`NO` (Current Baseline).**
- **[D-02] Login Identifier:** **`NOT APPLICABLE`** (Passive Notification Recipient; DEC-009). If future student portal is approved: Student Roll / Enrollment Number or verified student email.
- **[D-03] Authentication Method:** **`NOT APPLICABLE`** (Current Baseline). If future portal is approved: Password or Mobile OTP.
- **[D-04] Account Creation Method:** **`NOT APPLICABLE`** (Profile metadata entered by HoS).
- **[D-05] Identity Verification:** Polytechnic enrollment verified by Head of Section.
- **[D-06] Initial Password Setup:** **`NOT APPLICABLE`**.
- **[D-07] Password Reset & Recovery:** **`NOT APPLICABLE`**.
- **[D-08] Activation / Deactivation:** **`NOT APPLICABLE`**.
- **[D-09] Session & Token Lifetime:** **`NOT APPLICABLE`**.
- **[D-10] Lockout & Rate Limiting:** **`NOT APPLICABLE`**.
- **[D-11] Audit & Telemetry:** Notification delivery logs (SMS/Email) tracked in communication dispatch telemetry.

---

#### 4.2.9 Faculty Mentor Authentication Specification
- **[D-01] Login Required:** **`NO` (Current Baseline).**
- **[D-02] Login Identifier:** **`NOT APPLICABLE`** (Passive Notification Recipient; DEC-009). If future portal is approved: Institutional faculty email.
- **[D-03] Authentication Method:** **`NOT APPLICABLE`** (Current Baseline).
- **[D-04] Account Creation Method:** **`NOT APPLICABLE`** (Profile metadata entered by HoS).
- **[D-05] Identity Verification:** Verified by Head of Section during project assignment.
- **[D-06] Initial Password Setup:** **`NOT APPLICABLE`**.
- **[D-07] Password Reset & Recovery:** **`NOT APPLICABLE`**.
- **[D-08] Activation / Deactivation:** **`NOT APPLICABLE`**.
- **[D-09] Session & Token Lifetime:** **`NOT APPLICABLE`**.
- **[D-10] Lockout & Rate Limiting:** **`NOT APPLICABLE`**.
- **[D-11] Audit & Telemetry:** Notification dispatch logs recorded in system communications ledger.

---

#### 4.2.10 Public Viewer Authentication Specification
- **[D-01] Login Required:** **`NO` (Completely Unauthenticated).**
- **[D-02] Login Identifier:** **`NOT APPLICABLE`** (Anonymous QR Access).
- **[D-03] Authentication Method:** **`NOT APPLICABLE`** (No Credentials).
- **[D-04] Account Creation Method:** **`NOT APPLICABLE`** (No Account).
- **[D-05] Identity Verification:** **`NOT APPLICABLE`**.
- **[D-06] Initial Password Setup:** **`NOT APPLICABLE`**.
- **[D-07] Password Reset & Recovery:** **`NOT APPLICABLE`**.
- **[D-08] Activation / Deactivation:** **`NOT APPLICABLE`**.
- **[D-09] Session & Token Lifetime:** Stateless HTTP GET requests; no user sessions.
- **[D-10] Lockout & Rate Limiting:** Strict IP-based rate limiting (e.g., maximum 60 requests per minute per IP address) to prevent data scraping (`DEC-018`).
- **[D-11] Audit & Telemetry:** Anonymized HTTP access logs capturing IP, user-agent, requested token, and IST timestamp.

---

## 5. Consolidated Login Method Comparison Matrix

The table below provides a consolidated comparative evaluation of authentication requirements across all ten user roles. In accordance with strict governance guidelines, all unconfirmed parameters are explicitly designated as **`PENDING OFFICIAL CONFIRMATION`**, with recommended technical approaches segregated into a dedicated column:

| # | Role Designation | Login Required | Login Identifier (Status) | Authentication Method (Status) | Account Created By | Verification Method | Recommended Technical Architecture (Proposal) | Decision Status |
| :---: | :--- | :---: | :--- | :--- | :--- | :--- | :--- | :---: |
| **1** | **Super Admin** | **YES** | Admin Email / Username (`PENDING`) | Salted Password + MFA (`PENDING`) | DB Seed / Super Admin | DTE Executive Order | Bcrypt Password + TOTP (Authenticator App) | **PARTIALLY CONFIRMED** |
| **2** | **Admin** | **YES** | Departmental Email (`PENDING`) | Salted Password + MFA (`PENDING`) | Super Admin | Official DTE Order | Bcrypt Password + Time-based MFA / SMS OTP | **PARTIALLY CONFIRMED** |
| **3** | **Validator** | **YES** | Academic Email (`PENDING`) | Password / OTP (`PENDING`) | Admin (`PROPOSED`) | DTE Faculty Order | Bcrypt Password + Email Validation Token | **PROPOSED** |
| **4** | **Head of Section (HoS)**| **YES** | Departmental Email / Mobile (`PENDING`) | Password / OTP (`PENDING`) | Admin / DTE (`PENDING`) | Principal Endorsement| Bcrypt Password + Email Verification Link | **PENDING OFFICIAL CONFIRMATION** |
| **5** | **Principal** | **YES** | Executive Email (`PENDING`) | Password (`PENDING`) | Admin / DTE (`PENDING`) | DTE Executive Record| Bcrypt Password (Discrete Account from HoS)| **PENDING OFFICIAL CONFIRMATION** |
| **6** | **Zonal Hosting Principal**| **YES** | Host Institutional Email (`PENDING`)| Password (`PENDING`) | Admin (`PENDING`) | DTE Host Order | Scoped Host Profile linked to Principal UID | **PENDING OFFICIAL CONFIRMATION** |
| **7** | **Jury Member** | **YES** | Professional Email / Mobile (`PENDING`)| Password / Event OTP (`PENDING`)| **Admin specifically for Zone** (`CONFIRMED`)| Govt ID at Venue | On-site Single-Session Mobile / Email OTP | **PARTIALLY CONFIRMED** [J1] |
| **8** | **Student Team Member** | **NO** | N/A (`DEC-009`) | N/A (`DEC-009`) | N/A (HoS Enrolls) | Polytechnic Enrolled | Passive Notification Recipient (No Login) | **CONFIRMED BY BASELINE** |
| **9** | **Faculty Mentor** | **NO** | N/A (`DEC-009`) | N/A (`DEC-009`) | N/A (HoS Assigns) | Faculty Directory | Passive Notification Recipient (No Login) | **CONFIRMED BY BASELINE** |
| **10**| **Public Viewer** | **NO** | N/A (Unauthenticated)| N/A (No Auth) | N/A (Anonymous) | N/A | Rate-limited HTTPS GET to QR Endpoints | **CONFIRMED BY FRS** |

> **`[J1]` Jury Member Decision Status Note:** Jury Member account creation by Admin and zone-specific assignment are **`CONFIRMED BY USER-PROVIDED OFFICIAL CLARIFICATION`**. The exact login method and cross-zone access exceptions remain **`PENDING OFFICIAL CONFIRMATION`**.

---

## 6. Comprehensive Role-Permission Matrix

### 6.1 Master Permission Table

The permission matrix below provides an action-level definition of capabilities across all ten user roles. Every permission is explicitly mapped to one of four states:
- **`YES`:** Unconditionally permitted within the role's authorized data scope.
- **`NO`:** Strictly prohibited by system security controls and architecture.
- **`CONDITIONAL`:** Permitted only when specific business, workflow, or security conditions are satisfied (detailed in Section 6.2).
- **`PENDING`:** Operational authority or workflow gate awaiting formal departmental sign-off.

| # | Action / System Capability | Super Admin | Admin | Validator | HoS | Principal | Zonal Host | Jury Member | Student | Mentor | Public Viewer |
| :---: | :--- | :---: | :---: | :---: | :---: | :---: | :---: | :---: | :---: | :---: | :---: |
| **1** | View System Dashboard | **YES** | **YES** | **YES** | **YES** | **YES** | **YES** | **YES** | **NO** | **NO** | **NO** |
| **2** | View Platform Audit Logs | **YES** | **NO** | **NO** | **NO** | **NO** | **NO** | **NO** | **NO** | **NO** | **NO** |
| **3** | Configure Editions & Seasons | **YES** | **NO** | **NO** | **NO** | **NO** | **NO** | **NO** | **NO** | **NO** | **NO** |
| **4** | Configure District-Zone Mappings | **YES** | **NO** | **NO** | **NO** | **NO** | **NO** | **NO** | **NO** | **NO** | **NO** |
| **5** | Manage Admin Accounts | **YES** | **NO** | **NO** | **NO** | **NO** | **NO** | **NO** | **NO** | **NO** | **NO** |
| **6** | Manage Validator Accounts | **YES** | **YES** | **NO** | **NO** | **NO** | **NO** | **NO** | **NO** | **NO** | **NO** |
| **7** | Assign Validators to Zones | **NO** | **YES** | **NO** | **NO** | **NO** | **NO** | **NO** | **NO** | **NO** | **NO** |
| **8** | Grant Temp Cross-Zone to Validators | **YES** [C1] | **YES** [C2] | **NO** | **NO** | **NO** | **NO** | **NO** | **NO** | **NO** | **NO** |
| **9** | Manage Jury Member Accounts | **YES** | **YES** [C15]| **NO** | **NO** | **NO** | **NO** | **NO** | **NO** | **NO** | **NO** |
| **10**| Assign Jury Members to Zones | **NO** | **YES** [C15]| **NO** | **NO** | **NO** | **NO** | **NO** | **NO** | **NO** | **NO** |
| **11**| Configure Events & Windows | **YES** | **YES** | **NO** | **NO** | **NO** | **NO** | **NO** | **NO** | **NO** | **NO** |
| **12**| View All Statewide Projects | **YES** | **YES** | **NO** | **NO** | **NO** | **NO** | **NO** | **NO** | **NO** | **NO** |
| **13**| View Assigned Zone Projects | **YES** | **YES** | **YES** [C3] | **NO** | **NO** | **YES** [C4] | **YES** [C7] | **NO** | **NO** | **NO** |
| **14**| Access Projects in Other Zones | **YES** | **YES** | **NO** [C1]  | **NO** | **NO** | **NO** | **NO** [C16] | **NO** | **NO** | **NO** |
| **15**| View Own Institution Projects | **YES** | **YES** | **COND** [C5]| **YES** [C6] | **YES** | **NO** | **NO** | **NO** | **NO** | **NO** |
| **16**| View Assigned Evaluation Projects | **YES** | **YES** | **NO** | **NO** | **NO** | **NO** | **YES** [C7] | **NO** | **NO** | **NO** |
| **17**| Create Draft Project Proposal | **NO** | **NO** | **NO** | **YES** | **NO** | **NO** | **NO** | **NO** | **NO** | **NO** |
| **18**| Edit Draft Project Proposal | **NO** | **NO** | **NO** | **YES** [C8] | **NO** | **NO** | **NO** | **NO** | **NO** | **NO** |
| **19**| Submit Project for Validation | **NO** | **NO** | **NO** | **YES** [C9] | **NO** | **NO** | **NO** | **NO** | **NO** | **NO** |
| **20**| Validate: APPROVE Project | **NO** | **NO** | **YES** [C3] | **NO** | **NO** | **NO** | **NO** | **NO** | **NO** | **NO** |
| **21**| Validate: RETURN FOR CORRECTION| **NO** | **NO** | **YES** [C3] | **NO** | **NO** | **NO** | **NO** | **NO** | **NO** | **NO** |
| **22**| Validate: REJECT Project | **NO** | **NO** | **PEND** [P1]| **NO** | **NO** | **NO** | **NO** | **NO** | **NO** | **NO** |
| **23**| Edit & Resubmit Returned Proposal| **NO** | **NO** | **NO** | **YES** [C10]| **NO** | **NO** | **NO** | **NO** | **NO** | **NO** |
| **24**| Reassign Projects in Queue | **YES** | **YES** [P2] | **NO** | **NO** | **NO** | **NO** | **NO** | **NO** | **NO** | **NO** |
| **25**| Submit Weekly Progress Updates | **NO** | **NO** | **NO** | **YES** [C11]| **NO** | **NO** | **NO** | **NO** | **NO** | **NO** |
| **26**| View Validation Audit History | **YES** | **YES** | **YES** [C3] | **YES** [C6] | **YES** | **NO** | **NO** | **NO** | **NO** | **NO** |
| **27**| Enter & Submit Jury Scores | **NO** | **NO** | **NO** | **NO** | **NO** | **NO** | **YES** [C12]| **NO** | **NO** | **NO** |
| **28**| Request Jury Score Correction | **NO** | **YES** [C13]| **NO** | **NO** | **NO** | **NO** | **NO** | **NO** | **NO** | **NO** |
| **29**| Approve Score Correction | **YES** [C13]| **NO** | **NO** | **NO** | **NO** | **NO** | **NO** | **NO** | **NO** | **NO** |
| **30**| Publish Competition Results | **NO** | **YES** | **NO** | **NO** | **NO** | **NO** | **NO** | **NO** | **NO** | **NO** |
| **31**| View Public QR Project Profile | **YES** | **YES** | **YES** | **YES** | **YES** | **YES** | **YES** | **YES** | **YES** | **YES** [C14]|

---

### 6.2 Permission Explanations & Conditional Execution Rules

The conditional (`COND`) and pending (`PEND`) entries in the master permission matrix are governed by the following operational constraints:

- **`[C1]` Super Admin Cross-Zone Override:** Super Admin possesses global override authority to authorize cross-zone access or reassign reviewers across any zone during operational emergencies, logged in `AdminOverrideLog`.
- **`[C2]` Admin Cross-Zone Grant for Validators:** Permitted only when a designated floating backup validator requires temporary, time-bounded access to absorb backlog in an overloaded zone, with mandatory justification and expiry (`DEC-025`).
- **`[C3]` Assigned Zone Scope for Validators:** Validators can only view, claim, approve, or return projects that belong to their officially assigned competition zone, and only while the project is in `SUBMITTED / PENDING_VALIDATION` or `RESUBMITTED / PENDING_REVALIDATION` status.
- **`[C4]` Host Zone Scope:** Zonal Hosting Principal access is strictly limited to projects registered to exhibit at their specific host venue, and only for logistical roster views.
- **`[C5]` Validator Conflict Check:** A Validator can only view own institution projects if they are NOT reviewing them, and in practice, validators are barred from reviewing projects from their own polytechnic college (`SoD-02`).
- **`[C6]` Academic Section Scope:** HoS can only view projects, student teams, and reviews belonging strictly to their own academic section/department.
- **`[C7]` Assigned Zone & Panel Scope for Jury:** Jury Members can view and evaluate only those projects explicitly assigned to their evaluation panel within their authorized competition zone (`CONFIRMED BY USER-PROVIDED OFFICIAL CLARIFICATION`).
- **`[C8]` Draft Proposal Editing:** HoS can edit proposal details and modify team members ONLY while the project is in `DRAFT` status. Editing is locked once submitted.
- **`[C9]` Project Submission Gate:** HoS can submit ONLY when all mandatory fields are completed, team contains strictly 3 to 5 students (`REQ-PRJ-002`), exactly one mentor is assigned (`REQ-PRJ-003`), and the submission window is open.
- **`[C10]` Resubmission of Returned Projects:** HoS can edit and resubmit ONLY when the project is in `RETURNED_FOR_CORRECTION` status. Once resubmitted, the project transitions to `RESUBMITTED / PENDING_REVALIDATION` and editing is locked.
- **`[C11]` Weekly Progress Submissions:** HoS can submit weekly updates ONLY for projects in `APPROVED_FOR_DEVELOPMENT` status during active, open reporting weeks (`DEC-013`).
- **`[C12]` Locked Score Submission:** Jury Members can enter marks within the 110-point scale (`DEC-002`) and enter remarks where required. Upon submission, the score is permanently locked. No editing or resubmission is permitted.
- **`[C13]` Two-Person Score Correction Rule:** Admin can only *request* a score correction by providing written justification; Super Admin independently reviews and *approves* or *rejects* the request (`DEC-017`).
- **`[C14]` Public QR View Scope:** Public viewers can access only approved project showcases via valid QR tokens. PII (phone numbers, emails, addresses, roll numbers) is strictly redacted (`DEC-006`).
- **`[C15]` Admin Jury Management Scope:** Admin creates Jury Member accounts specifically for the corresponding competition zone, associates each Jury Member with their appointed zone, and manages panel rosters. Admin does NOT evaluate projects (`CONFIRMED BY USER-PROVIDED OFFICIAL CLARIFICATION`).
- **`[C16]` Jury Cross-Zone Access Restriction:** A Jury Member can access only the projects and evaluation activities authorized for their assigned zone. Access to other zones is strictly prohibited unless an explicitly authorized cross-zone arrangement is established. Cross-zone access exceptions remain **PENDING OFFICIAL CONFIRMATION**.
- **`[P1]` Unilateral Validator Rejection (`DEC-028`):** The proposed operational model grants Validators independent rejection authority. However, whether a rejection decision is unilaterally final or requires secondary Admin concurrence remains **PENDING FORMAL DEPARTMENTAL SIGN-OFF**.
- **`[P2]` Automated vs. Manual Queue Reassignment (`DEC-026`):** Automated FIFO queue routing is a proposed recommendation; manual Admin reassignment is operational. Final queue routing mechanics remain **PENDING OFFICIAL CONFIRMATION**.

---

## 7. Zone-Based and Edition-Based Access Control Architecture

### 7.1 Multi-Edition Scoping & Seasonal Data Partitioning

Poly Techfest is executed as an annual recurring event (e.g., 2026–27, 2027–28). To guarantee data isolation, prevent cross-season data corruption, and ensure legal archiving, the platform enforces **Multi-Edition Scoping** at the data layer:

```
+-----------------------------------------------------------------------------------------------------------------+
|                                     MULTI-EDITION DATA PARTITIONING SCHEMA                                      |
+=================================================================================================================+
|  [ Edition Entity ]                                                                                             |
|  edition_id | academic_year | is_active | registration_start_at | registration_end_at | state_quota_formula     |
+-----------------------------------------------------------------------------------------------------------------+
        | 1:N
        v
|  [ EditionZone Entity ]                                                                                         |
|  edition_zone_id | edition_id | zone_code | zone_name | host_institution_id                                    |
+-----------------------------------------------------------------------------------------------------------------+
        | 1:N
        v
|  [ EditionDistrictZoneMapping Entity ]                                                                          |
|  mapping_id | edition_zone_id | district_id | is_active                                                        |
+-----------------------------------------------------------------------------------------------------------------+
```

#### Core Edition Scoping Rules:
1. **Single Active Edition Invariant:** Only one `Edition` record can be marked `is_active = True` at any given time.
2. **Archived Edition Read-Only Policy:** Historical editions remain accessible for audit, institutional reporting, and public verification, but all write, edit, validation, and evaluation mutations are strictly blocked.
3. **Edition-Scoped Foreign Keys:** All operational entities—including `Project`, `ProjectValidationQueue`, `ValidatorZoneAssignment`, `JuryZoneAssignment`, and `ZonalRegistration`—must include an immutable `edition_id` foreign key.
4. **Dynamic District-to-Zone Reconfiguration (`DEC-019`):** District-to-zone allocations are versioned per edition. If the Directorate reorganizes the 6 competition zones between years, historical mappings are preserved without affecting prior results.

---

### 7.2 Validator Zone Allocation Protocol

To ensure geographic proximity, technical workload balancing, and institutional integrity, operational Validators are bound to specific competition zones via the `ValidatorZoneAssignment` model:

1. **One Primary Zone per Validator:** In routine operations, an operational `Validator` account is assigned to exactly **one primary competition zone** (`zone_id`) for the duration of the active edition (`DEC-025`).
2. **Workload Sizing Standard:** Based on the official peak workload sizing calculation (500 to 1,000 project submissions, 25 minutes average review time, 6 hours/day over a 7-working-day review window), the platform requires approximately **10 full-time equivalent Validators** statewide. Under a 6-zone structure, this equates to 1 primary validator per zone plus 3–4 floating backup validators deployed to absorb regional surges (`DEC-030`).
3. **Admin Assignment Authority:** Operational `Admin` accounts possess exclusive day-to-day authority to assign, adjust, or rebalance validator zone mappings (`DEC-029`).

---

### 7.3 Strict Zone-Boundary Enforcement & Query Isolation for Validation

Zone boundaries are enforced at the architectural and database levels, not merely in the presentation layer:

1. **SQL-Level Scope Invariant for Validators:** Every query executed by a Validator against project lists, validation queues, or submission details must append an enforced boundary filter:
   ```sql
   WHERE project.edition_id = :active_edition_id 
     AND project.zone_id = :validator_assigned_zone_id
     AND project.institution_id != :validator_parent_institution_id
   ```
2. **Rejection of Out-of-Scope API Calls:** If a Validator attempts to access an endpoint for a project belonging to another zone (`GET /api/v1/projects/{foreign_project_id}`), the authorization middleware intercepts the request and terminates it with `HTTP 403 Forbidden` (`INSUFFICIENT_ZONE_SCOPE`).
3. **Zero Visibility into Foreign Queues:** Validators cannot view backlog depths, project titles, or team details of other zones unless explicitly authorized.

---

### 7.4 Jury Member Zone-Based Assignment, Isolation & Cross-Zone Policy

In compliance with explicit departmental requirements (`CONFIRMED BY USER-PROVIDED OFFICIAL CLARIFICATION`), the system enforces strict zone-based access control over Jury Members and evaluation activities:

```
+-----------------------------------------------------------------------------------------------------------------+
|                                 JURY MEMBER ZONE-BASED ACCESS CONTROL ARCHITECTURE                              |
+=================================================================================================================+
|  1. Account Creation:     Admin creates Jury Member accounts specifically for the corresponding competition     |
|                           zone (DEC-CONFIRMED).                                                                 |
|  2. Zone Association:     Each Jury Member must be explicitly associated with their appointed zone in the data  |
|                           layer (JuryZoneAssignment).                                                           |
|  3. No Automatic Access:  Jury Members do NOT automatically receive access to all zones. Access to foreign       |
|                           zones is blocked by default.                                                          |
|  4. Scope Enforcement:    Jury Members can access ONLY the projects and evaluation activities authorized        |
|                           for their assigned zone.                                                              |
|  5. Cross-Zone Exception: Jury Members must not access projects belonging to other zones unless an explicitly  |
|                           authorized cross-zone arrangement is established (Status: PENDING CONFIRMATION).      |
|  6. Separate Management:  Admin manages Jury Member accounts and zone allocations separately from Validators.    |
+-----------------------------------------------------------------------------------------------------------------+
```

#### Architectural Enforcement Invariants:
1. **Database-Level Zone Linking (`JuryZoneAssignment`):** Every Jury Member profile is linked to an immutable `zone_id` for the active edition:
   ```sql
   SELECT project_id, title, category, stall_number 
   FROM projects 
   WHERE edition_id = :active_edition_id 
     AND zone_id = :jury_assigned_zone_id
     AND project_id IN (SELECT project_id FROM jury_panel_projects WHERE panel_id = :jury_panel_id);
   ```
2. **API Middleware Interception:** If a Jury Member attempts to access an evaluation endpoint for a project outside their assigned zone (`POST /api/v1/jury/projects/{foreign_project_id}/scores`), the request is rejected with `HTTP 403 Forbidden` (`CROSS_ZONE_EVALUATION_PROHIBITED`).
3. **Cross-Zone Exception Status:** While the system architecture supports administrative assignment of multi-zone panels in emergency cases, the formal policy governing whether and under what conditions Jury Members may evaluate projects across zone boundaries remains **`PENDING OFFICIAL CONFIRMATION`**.

---

### 7.5 Temporary Cross-Zone Authorization Protocol

In scenarios where a specific competition zone experiences an unexpected submission spike, or a primary zone validator is temporarily incapacitated, floating backup validators may be deployed across regional boundaries. 

To maintain security and prevent unregulated cross-zone data exposure, cross-zone access must strictly adhere to the **Temporary Cross-Zone Authorization Protocol**:

```
+-----------------------------------------------------------------------------------------------------------------+
|                                 TEMPORARY CROSS-ZONE AUTHORIZATION PROTOCOL                                     |
+=================================================================================================================+
| 1. Backlog Detection:     Admin monitors queue telemetry; identifies SLA breach risk in Zone X.                 |
| 2. Floating Grant:        Admin authorizes floating Validator V to access Zone X as a secondary zone.           |
| 3. Mandatory Parameters:  - target_zone_id: Specific secondary zone granted.                                    |
|                           - expires_at: Hard expiration timestamp (maximum 72 hours).                           |
|                           - authorization_reason: Mandatory written operational justification.                  |
| 4. System Logging:        Logged immutably to ValidatorZoneAssignment with authorized_by_admin_id.              |
| 5. Automated Revocation:  System background job revokes grant instantly upon reaching expires_at.              |
| 6. Emergency Override:    Super Admin possesses global authority to revoke or grant access unconditionally.     |
+-----------------------------------------------------------------------------------------------------------------+
```

#### Governance Invariants:
- **No Permanent Cross-Zone Clearance:** Permanent multi-zone permissions are strictly prohibited.
- **Time-Bounded Expiry:** Every cross-zone authorization must carry an explicit `expires_at` timestamp.
- **Immutable Justification:** An Admin cannot authorize cross-zone access without recording a mandatory business justification text.

---

### 7.6 Scope Revocation, Reassignment, and Seasonal Inactivation

When an active competition edition concludes, or when a validator/judge transitions roles:
1. **Automated Seasonal Scope Revocation:** Upon archiving an edition, all active `ValidatorZoneAssignment` and `JuryZoneAssignment` records are transitioned to `is_active = False`.
2. **Deactivation Session Termination:** If an Admin deactivates a Validator or Jury account, all active JWT tokens for that user are immediately blacklisted in Redis/cache, severing active connections instantly.
3. **Preservation of Audit Records:** While the user's active permissions are revoked, their historical decisions, remarks, scores, timestamps, and identifiers remain permanently linked in `ProjectValidationHistory` and `JuryScore`.

---

## 8. Account Lifecycle Management

### 8.1 Universal Account Lifecycle Stages

To ensure end-to-end security governance, every authenticated account in the Poly Techfest application transitions through an explicit ten-stage lifecycle:

```
  [1. Provisioning] ───> [2. Identity Verification] ───> [3. Activation Token] ───> [4. First Login]
                                                                                           │
  [7. Deactivation] <─── [6. Scope Reallocation] <─── [5. Active Operation] <──────────────┘
         │
         v
  [8. Archival & Audit Retention]
```

1. **Stage 1: Provisioning:** Account entity is created in the database with basic administrative metadata. Account state is initialized as `PENDING_VERIFICATION`. For Jury Members, accounts are created by the Admin specifically for the corresponding competition zone (`CONFIRMED BY USER-PROVIDED OFFICIAL CLARIFICATION`).
2. **Stage 2: Identity Verification:** The subject's official identity, academic affiliation, and departmental appointment order are validated against DTE records.
3. **Stage 3: Credential Dispatch & Activation Token:** A cryptographically random, single-use activation token (valid for 24 hours) is dispatched to the user's verified email address. Account state advances to `PENDING_ACTIVATION`.
4. **Stage 4: First Interactive Login & Credential Initialisation:** User accesses the platform via the activation link, establishes a high-entropy password complying with security policy, configures MFA (if mandated), and accepts platform terms of use. Account state becomes `ACTIVE`.
5. **Stage 5: Scope Allocation:** User is assigned their authorized operational scope (`ZoneScope`, `InstitutionScope`, `EditionScope`).
6. **Stage 6: Active Operational Use:** User performs authorized duties within scope boundaries. All transactions generate structured audit entries.
7. **Stage 7: Scope Reallocation / Modification:** In the event of workload rebalancing or administrative transfers, scope parameters are adjusted by an authorized administrator with mandatory justification logging.
8. **Stage 8: Temporary Suspension / Security Lockout:** Triggered automatically upon 5 failed login attempts or manually by an administrator during security investigations. Account state transitions to `SUSPENDED`.
9. **Stage 9: Deactivation & Offboarding:** At competition conclusion or faculty transfer, account state is set to `DEACTIVATED`. Active sessions are immediately terminated; interactive login is blocked. For Jury Members, deactivation occurs immediately post-evaluation.
10. **Stage 10: Permanent Archival & Audit Trail Retention:** Account records are retained permanently in an archived state to guarantee historical traceability and legal compliance. User records are never hard-deleted from the database.

---

### 8.2 Authorized Actor Operations Matrix

The table below defines the exact authority matrix governing who is permitted to perform lifecycle operations across each user profile:

| Target User Profile | Provisioned By | Identity Verified By | Initial Credential Dispatch | Zone / Scope Assigned By | Temporary Suspension Authority | Password Reset Authority | Permanent Deactivation |
| :--- | :--- | :--- | :--- | :--- | :--- | :--- | :--- |
| **Super Admin** | DB Migration / Super Admin | DTE Director | Offline CLI / Secure Migration | Self / Master Config | Super Admin (Dual Sign-off) | Offline Secure Script | Super Admin (Dual Sign-off)|
| **Admin** | Super Admin | DTE Steering Committee | Super Admin via Activation Email | Super Admin | Super Admin | Super Admin | Super Admin |
| **Validator** | Admin (`DEC-029`)| Admin / DTE Faculty Order| Automated System Activation Email| Admin (`DEC-025`) | Admin / Super Admin | Self-Service / Admin Reset | Admin / Super Admin |
| **Head of Section** | Admin / DTE (`Q-01`)| College Principal / DTE | Institutional Activation Dispatch | Admin / System Config | Admin / Super Admin | Self-Service Email / Admin | Admin / Super Admin |
| **Principal** | Admin / DTE (`Q-03`)| DTE Directorate | Departmental Executive Dispatch | Admin / System Config | Admin / Super Admin | Self-Service Email / Admin | Admin / Super Admin |
| **Zonal Host Principal**| Admin (`Q-06`) | DTE Zonal Appointment | Departmental Host Dispatch | Admin | Admin / Super Admin | Self-Service Email / Admin | Admin / Super Admin |
| **Jury Member** | **Admin specifically for Zone** (`CONFIRMED`)| Govt ID at Venue / DTE | Pre-event Email / On-site OTP | **Admin** (`CONFIRMED`) | Admin / Super Admin | On-site Admin Reset | Admin (Post-event Auto-deact)|
| **Student Team Member** | HoS Enrolls | HoS Academic Check | N/A (No Login in Baseline) | HoS (Project Level) | HoS (Removes from Team) | N/A (No Login) | HoS (Deletes Draft) |
| **Faculty Mentor** | HoS Assigns | HoS / Principal | N/A (No Login in Baseline) | HoS (Project Level) | HoS (Reassigns Mentor) | N/A (No Login) | HoS (Reassigns) |
| **Public Viewer** | N/A (Anonymous) | N/A (Unauthenticated) | N/A | N/A (Public Scope) | WAF / IP Rate Limiter | N/A | N/A |

---

### 8.3 Deactivation, Reassignment, and Historical Invariant Preservation

A paramount architectural requirement is the **Absolute Preservation of Historical Audit Invariants**:
1. **No Cascading Deletions:** Deactivating or reassigning a user must NEVER cascade to or nullify historical transaction records.
2. **Immutable Author References:** If a Validator or Jury Member is deactivated, all entries previously logged by that user in `ProjectValidationHistory` or `JuryScore` must retain their original `validator_id` / `jury_id`, decision, marks, remarks, and timestamp.
3. **Faculty Transfer Protocol:** If an HoS or Principal transfers to a different polytechnic institution mid-season:
   - Their original account must be deactivated and archived to preserve past submission signatures.
   - A new account with distinct credentials and institutional foreign keys must be provisioned for their new institutional posting (`Section 10, Q-11`).

---

## 9. Security, Confidentiality, and Audit Architecture

### 9.1 Cryptographic Credential Storage & Password Hygiene

In compliance with modern enterprise security standards and government digital protection baselines, user authentication data must be protected against credential dumping, dictionary attacks, and unauthorized access:

1. **Cryptographic Password Hashing:**
   - All passwords must be hashed using **Bcrypt** (minimum cost factor of 12) or **Argon2id** (memory cost 64 MB, time cost 3 iterations, parallelism 4 threads).
   - Clear-text passwords must NEVER be logged, cached, transmitted in query parameters, or stored in any database column or system backup.
   - Salt generation must utilize cryptographically secure pseudo-random number generators (`CSPRNG`).

2. **Mandatory Password Policy Enforcement:**
   - **Minimum Length:** 10 characters for standard academic roles (HoS, Principal, Validator); 12 characters for administrative accounts (Admin, Super Admin).
   - **Complexity Rules:** Must contain at least one uppercase letter `[A-Z]`, one lowercase letter `[a-z]`, one numeric digit `[0-9]`, and one non-alphanumeric special character `[!@#$%^&*()_+\-=\[\]{};':",.<>/?]`.
   - **Dictionary & Common Phrase Blacklisting:** Passwords matching common leaked lists, institutional names, or personal usernames must be rejected automatically.
   - **Credential Aging:** Optional 90-day password expiration recommended for administrative profiles; mandatory forced password change on first login.

3. **Multi-Factor Authentication (MFA) & OTP Specifications:**
   - *Governance Classification:* **`RECOMMENDATION – NOT APPROVED`** (Awaiting formal departmental mandate under Section 10 `Q-08`).
   - *Technical Specification (If Approved):* Time-based One-Time Password (TOTP) conforming to **RFC 6238** (6-digit numeric codes with 30-second refresh windows) utilizing Google Authenticator, Microsoft Authenticator, or free software equivalents.
   - *SMS / Email OTP Standards:* 6-digit numeric OTP generated via CSPRNG, cryptographically hashed in database/cache, valid for strictly 5 minutes, with maximum 3 validation attempts before mandatory invalidation.

---

### 9.2 Session Security, Token Lifetimes, and Transport Governance

Session management is engineered using signed **JSON Web Tokens (JWT)** governed by strict transport and expiration constraints:

```
+-----------------------------------------------------------------------------------------------------------------+
|                                        DUAL-TOKEN SESSION ARCHITECTURE                                          |
+=================================================================================================================+
|  1. Access Token (Short-Lived):                                                                                 |
|     - Cryptographically signed using asymmetric ECDSA (ES256) or RSA (RS256).                                   |
|     - Lifetime: 15 minutes (Admin / Super Admin); 30 minutes (Validator); 60 minutes (HoS / Principal).         |
|     - Contains user_id, active_role, zone_scope, institution_scope, and token_family.                           |
|     - Transmitted via Authorization: Bearer header.                                                             |
+-----------------------------------------------------------------------------------------------------------------+
|  2. Refresh Token (Long-Lived & State-Tracked):                                                                 |
|     - Cryptographically random 256-bit opaque string stored hashed in Redis / database session table.           |
|     - Lifetime: 8 hours (Standard Working Day).                                                                 |
|     - Transport: Stored exclusively in an HttpOnly, Secure, SameSite=Strict browser cookie.                    |
|     - Token Rotation & Family Invariant: Every refresh rotation issues a new token pair and invalidates old.    |
|       Replay detection of an old refresh token instantly invalidates the entire token family (takeover defense).|
+-----------------------------------------------------------------------------------------------------------------+
```

#### Transport & Network Governance:
- **Mandatory HTTPS:** All traffic must be encrypted using Transport Layer Security (TLS 1.3 preferred; TLS 1.2 minimum). Plain HTTP requests must be redirected immediately to HTTPS with HTTP Strict Transport Security (`HSTS`, `max-age=31536000; includeSubDomains; preload`).
- **Cross-Site Request Forgery (CSRF) Defense:** Mutating requests (`POST`, `PUT`, `DELETE`, `PATCH`) must validate double-submit CSRF tokens or rely on `SameSite=Strict` cookie boundaries.
- **Content Security Policy (CSP):** Strict CSP headers preventing unauthorized inline scripts, framing (`X-Frame-Options: DENY`), and MIME-type sniffing (`X-Content-Type-Options: nosniff`).

---

### 9.3 Rate Limiting, Brute-Force Defense, and DDoS Mitigation

To protect authentication endpoints and sensitive project data against automated attacks, the application incorporates multi-tiered rate limiting:

1. **Authentication Endpoint Defense (`/api/v1/auth/login`):**
   - Maximum 5 failed attempts per IP address per minute.
   - Maximum 5 failed attempts per user identifier within a 15-minute sliding window.
   - Progressive exponential delay added to response times upon successive failures.
   - Account temporarily locked for 15 minutes upon exceeding 5 failed attempts.

2. **Public QR Code Endpoint Defense (`/public/projects/{qr_token}`):**
   - Maximum 60 requests per minute per IP address (`DEC-018`).
   - Anti-scraping response payload obfuscation: student and mentor contact details are completely omitted from API response schemas.

3. **File Upload Endpoints (`/api/v1/projects/{id}/attachments`, `/api/v1/monitoring/updates`):**
   - Strict file type whitelisting based on magic bytes inspection (PDF, PNG, JPG, JPEG only; executable formats `.exe`, `.bat`, `.sh`, `.php` strictly blocked).
   - Maximum file size caps enforced at web server and API levels (e.g., 5 MB for progress photos, 10 MB for project reports).

---

### 9.4 Audit Logging Invariants & Immutable Historical Ledgers

An absolute system requirement is the maintenance of comprehensive, immutable audit trails. The system deploys an append-only architecture across four specialized ledgers:

#### 1. Universal Security Audit Trail (`AuditLog`)
Records all high-impact system state changes, configuration updates, and security events.

| Column Name | Data Type | Description & Invariant |
| :--- | :--- | :--- |
| `audit_id` | `UUID` (PK) | Unique, non-sequential cryptographic identifier. |
| `timestamp_ist` | `TIMESTAMP` | Precise event timestamp in Indian Standard Time (UTC+05:30). |
| `actor_user_id` | `UUID` (FK) | Unique identifier of the authenticated user executing the action (or NULL for unauthenticated). |
| `actor_role` | `VARCHAR(50)` | Active role under which the action was authorized. |
| `action_name` | `VARCHAR(100)`| Standardized action verb (e.g., `USER_LOGIN`, `SUBMIT_PROJECT`, `ASSIGN_ZONE`, `LOCK_SCORE`). |
| `entity_type` | `VARCHAR(50)` | Target database entity (e.g., `Project`, `User`, `EditionZone`). |
| `entity_id` | `VARCHAR(100)`| Primary key identifier of the modified entity. |
| `old_state_json` | `JSONB` | Snapshot of affected entity attributes prior to mutation. |
| `new_state_json` | `JSONB` | Snapshot of affected entity attributes following mutation. |
| `ip_address` | `INET` | Client IP address captured from verified proxy headers. |
| `user_agent` | `TEXT` | Client browser / device user-agent string. |

---

#### 2. Specialized Validation Ledger (`ProjectValidationHistory`)
Mandated by Stakeholder Directives A1 through A4, this ledger records the complete historical review trajectory for every project submission. Under no circumstances may a new submission attempt overwrite prior records:

| Column Name | Data Type | Description & Invariant |
| :--- | :--- | :--- |
| `validation_history_id`| `UUID` (PK) | Unique validation record identifier. |
| `project_id` | `UUID` (FK) | Target project reference. |
| `submission_version_id`| `UUID` (FK) | Cryptographic pointer to the exact submission snapshot reviewed. |
| `review_cycle_number` | `INTEGER` | Monotonically increasing review counter (1 for initial, 2 for first resubmission, etc.). |
| `validator_id` | `UUID` (FK) | Verified user ID of the reviewing Validator. |
| `decision` | `VARCHAR(30)` | Exactly one of: `APPROVE`, `RETURN_FOR_CORRECTION`, `REJECT`. |
| `remarks_text` | `TEXT` | Mandatory written comments justifying the decision. |
| `decided_at_ist` | `TIMESTAMP` | Precise timestamp of decision execution. |

---

#### 3. Specialized Jury Score Correction Ledger (`JuryScoreAuditLog`)
Enforces the locked-score principle and two-person rule (`DEC-017`):

| Column Name | Data Type | Description & Invariant |
| :--- | :--- | :--- |
| `score_audit_id` | `UUID` (PK) | Unique score audit identifier. |
| `jury_score_id` | `UUID` (FK) | Reference to original locked `JuryScore` record. |
| `project_id` | `UUID` (FK) | Evaluated project reference. |
| `original_score_json` | `JSONB` | Detailed breakdown of original 8 criteria marks. |
| `corrected_score_json`| `JSONB` | Detailed breakdown of corrected criteria marks. |
| `justification_reason` | `TEXT` | Mandatory formal written justification for adjustment. |
| `requested_by_admin_id`| `UUID` (FK) | Operational Admin who identified error and submitted request. |
| `approved_by_sa_id` | `UUID` (FK) | Super Admin who independently reviewed and authorized correction. |
| `approved_at_ist` | `TIMESTAMP` | Precise timestamp of dual-authorization execution. |

---

#### 4. Specialized Emergency Intervention Ledger (`AdminOverrideLog`)
Tracks extraordinary administrative bypasses, queue reassignments, and emergency manual state changes:

| Column Name | Data Type | Description & Invariant |
| :--- | :--- | :--- |
| `override_id` | `UUID` (PK) | Unique override identifier. |
| `authorized_by_id` | `UUID` (FK) | Super Admin executing the emergency override. |
| `override_category` | `VARCHAR(50)` | Category (e.g., `CROSS_ZONE_BYPASS`, `DEADLINE_EXTENSION`, `STATE_RECOVERY`). |
| `target_entity_type` | `VARCHAR(50)` | Affected table/entity name. |
| `target_entity_id` | `VARCHAR(100)`| Affected entity primary key. |
| `operational_justification`| `TEXT` | Mandatory operational rationale explaining why standard workflow was bypassed. |
| `executed_at_ist` | `TIMESTAMP` | Timestamp of emergency execution. |

---

## 10. Official Clarification Register (High-Priority Departmental Decisions)

To transition from architectural analysis to production implementation, departmental officials must formally review and resolve the prioritized governance questions detailed below.

> [!IMPORTANT]
> In accordance with strict software engineering ethics and departmental protocol:
> 1. Questions formally resolved by official directives are updated with **`CONFIRMED`** status labels (such as **`Q-07`** regarding Jury Member account creation by Admin and zone-specific assignment).
> 2. The technical team **does NOT answer pending questions on behalf of officials**. Recommended options are provided strictly as expert engineering proposals to assist departmental decision-making, and are formally classified as **`RECOMMENDATION – NOT APPROVED`** until written sign-off is recorded.

| Question ID | Governance Domain | Formal Question for Department Leadership | Architectural & Operational Impact | Recommended Technical Option (Proposed) | Current Decision Status |
| :---: | :--- | :--- | :--- | :--- | :---: |
| **`Q-01`** | Account Management | **Who creates Head of Section (HoS) accounts?** Does the Admin provision them, does the college Principal create them, or do HoSs self-register? | Dictates whether a public self-registration workflow and verification queue must be built, or if batch administrative provisioning is required. | **Admin-provisioned** based on certified faculty lists submitted by Principals. Prevents rogue account creation. | **PENDING OFFICIAL DECISION** |
| **`Q-02`** | Identity Verification | **How are HoS identities verified prior to granting project submission privileges?** | Prevents unauthorized individuals from claiming institutional departments or submitting unauthorized student teams. | **Official DTE faculty directory check** and counter-verification by college Principal before credential activation. | **PENDING OFFICIAL DECISION** |
| **`Q-03`** | Account Separation | **Do Heads of Section (HoS) and Principals use strictly separate accounts?** Or can an HoS access the Principal view? | Determines authorization boundaries, database user schemas, and institutional oversight segregation. | **Strictly separate accounts.** Discrete credentials prevent privilege creep and uphold view-only oversight integrity. | **PENDING OFFICIAL DECISION** |
| **`Q-04`** | Authentication | **What exact login method should Heads of Section use?** (Email + Password, Mobile + OTP, or Institutional Single Sign-On?) | Directs the frontend login UI design, authentication endpoints, and third-party SMS/email gateway integration costs. | **Institutional Email + Bcrypt Password** with secure email password recovery. Minimizes SMS gateway dependencies. | **PENDING OFFICIAL DECISION** |
| **`Q-05`** | Authentication | **What exact login method should Institutional Principals use?** | Determines authentication complexity, session duration, and mobile compatibility for executive dashboards. | **Official Institutional Email + Password**. Clean, standardized web portal access for read-only oversight. | **PENDING OFFICIAL DECISION** |
| **`Q-06`** | Zonal Logistics | **Who creates and manages Zonal Hosting Principal accounts?** Are host privileges an add-on role to a Principal account? | Governs whether a separate `ZonalHost` entity exists, or if a temporary host venue permission is toggled on a Principal UID. | **Role-scoped permission toggle** on the host college Principal's existing account, managed by operational Admin. | **PENDING OFFICIAL DECISION** |
| **`Q-07`** | Jury Management | **Who creates and manages Jury Member accounts, and how are zone allocations and login methods structured?** | Directly impacts physical venue registration logistics, credential security, and scoring panel initialization. | **Confirmed Directive:** Admin creates Jury Member accounts specifically for corresponding competition zones; each Jury Member is associated with their appointed zone; no automatic statewide access. Admin manages jury accounts and zone assignments separately from Validators. Exact login method and cross-zone exceptions remain pending confirmation. | **CONFIRMED BY USER-PROVIDED OFFICIAL CLARIFICATION** (Account Creation & Zone Assignment) / **PENDING OFFICIAL CONFIRMATION** (Exact Login & Cross-Zone Policy) |
| **`Q-08`** | Security Governance | **Should administrative accounts (Super Admin and Admin) require mandatory Multi-Factor Authentication (MFA)?** | Significantly enhances platform defenses against administrative credential compromise, but adds onboarding friction. | **Mandatory MFA (TOTP via Authenticator App)** for Super Admin and Admin accounts. Critical enterprise security best practice. | **PENDING OFFICIAL DECISION** |
| **`Q-09`** | Authentication | **Should Validators use standard passwords, email/SMS OTP, or both for session authentication?** | Dictates authentication middleware complexity, session refresh logic, and telecom integration dependencies. | **High-entropy Password** with optional email OTP during high-volume validation campaign weeks. | **PENDING OFFICIAL DECISION** |
| **`Q-10`** | Credential Recovery | **Who is authorized to reset passwords for locked or forgotten accounts across each role?** | Determines self-service password reset capabilities versus administrative support overhead for DTE staff. | **Self-service password reset via signed email link** for academic roles; Super Admin assisted reset for Admin accounts. | **PENDING OFFICIAL DECISION** |
| **`Q-11`** | Faculty Transfers | **What procedure must be followed when an HoS or Principal transfers to a different polytechnic institution mid-season?** | Affects institutional foreign keys, project authorship signatures, and historical audit trail integrity. | **Deactivate original account** to preserve audit signatures; provision new account under new institution with fresh credentials. | **PENDING OFFICIAL DECISION** |
| **`Q-12`** | Validator Logistics | **What operational workflow applies when an active Validator changes assigned zones mid-campaign?** | Determines how active project review locks (`claimed_by`) and queue depths are handed over between reviewers. | **Admin releases unclaimed queue locks**, updates `ValidatorZoneAssignment`, and records mandatory reassignment justification. | **PENDING OFFICIAL DECISION** |
| **`Q-13`** | Cross-Zone Access | **Can an operational Validator receive temporary cross-zone authorization to clear backlogs in other zones?** | Required to resolve regional validation bottlenecks while preventing unregulated cross-zone data exposure. | **Permitted strictly for designated floating validators**, requiring time-bounded expiry and mandatory justification. | **PENDING OFFICIAL DECISION** |
| **`Q-14`** | Authorization Authority| **Who possesses authority to grant temporary cross-zone access to a Validator?** | Establishes the operational chain of command for workload leveling versus emergency system intervention. | **Admin grants operational cross-zone access** (max 72h); Super Admin possesses emergency override authority. | **PENDING OFFICIAL DECISION** |
| **`Q-15`** | Participant Access | **Is dedicated portal login access required for Students or Faculty Mentors in any future project phase?** | Decides whether the database schema must prepare user accounts for ~3,000 students and ~500 mentors (`DEC-009`). | **Maintain passive notification baseline** for current edition; architect student/mentor entities with optional user linkage. | **PENDING OFFICIAL DECISION** |
| **`Q-16`** | Account Recovery | **What fallback account recovery process applies if a user loses access to their institutional email?** | Dictates identity re-verification protocols to prevent unauthorized social-engineering account takeovers. | **Formal administrative re-verification** requiring Principal / DTE written endorsement prior to Admin email update. | **PENDING OFFICIAL DECISION** |
| **`Q-17`** | Account Deactivation | **Who is authorized to suspend or permanently deactivate accounts for each specific role?** | Establishes governance authority over offboarding, security suspensions, and disciplinary interventions. | **Super Admin manages Admin accounts; Admin manages Validator, Jury, and HoS accounts.** All actions audited. | **PENDING OFFICIAL DECISION** |
| **`Q-18`** | Dual-Role Holding | **Can a single individual simultaneously hold multiple roles within the application?** (e.g., HoS and Validator, or Mentor and Jury?) | Critical to preventing severe conflict of interest, evaluation bias, and privilege escalation vulnerabilities. | **Strict Prohibition:** An individual cannot hold an applicant/mentor role and an evaluation/validation role in the same season. | **PENDING OFFICIAL DECISION** |
| **`Q-19`** | Rejection Governance | **Does an individual Validator possess final unilateral rejection authority, or does rejection require secondary Admin concurrence? (`DEC-028`)** | Fundamental legal and procedural decision governing project termination finality, academic disputes, and fairness. | **Dual Sign-off Recommended:** Validator recommends rejection with remarks; Admin formally concurs before project becomes terminal. | **PENDING DEPARTMENTAL APPROVAL** |
| **`Q-20`** | Queue Assignment | **Should project validation queue routing be fully automated (FIFO), or manually assigned by Admins? (`DEC-026`)** | Influences queue concurrency, load balancing, reviewer cherry-picking prevention, and backend queue logic. | **Automated FIFO queue routing** with dynamic zone balancing; manual Admin reassignment available for exceptions. | **PENDING OFFICIAL DECISION** |
| **`Q-21`** | Revalidation Routing | **Should a resubmitted project route back to the original reviewing Validator, or to any available zone reviewer? (`DEC-027`)** | Affects review consistency, turnaround velocity, and reviewer bias mitigation during resubmission cycles. | **Original Validator routing** with 24-hour timeout; if inactive, automatically re-routed to any available zone reviewer. | **PENDING OFFICIAL DECISION** |
| **`Q-22`** | Privacy & PII | **Are student and mentor names permitted to be displayed on public QR showcase pages? (`DEC-006`)** | Balances student public recognition against data privacy, minor protection, and digital harassment risks. | **Display Student Full Names & Department;** strictly redact personal phone numbers, emails, addresses, and roll numbers. | **PENDING OFFICIAL DECISION** |
| **`Q-23`** | Evaluation Quorum | **What constitutes a valid jury evaluation quorum per project? (`DEC-003`)** (e.g., minimum 2 or 3 independent jury scores?) | Directly impacts jury staffing requirements, physical judging schedules, and score aggregation formulas. | **Minimum 2 independent jury evaluations** per project; average score computed via exact rational cross-multiplication. | **PENDING OFFICIAL DECISION** |
| **`Q-24`** | State Qualification | **What exact formula determines project qualification from Zonal Competitions to the State Grand Finale? (`DEC-005`)** | Determines whether zonal winners, category toppers, or top $N$ percentile advance to state-level judging. | **Top $N$ projects per category per zone** plus statewide wildcard allocations based on standardized raw score ranks. | **PENDING OFFICIAL DECISION** |

---

## 11. Requirement Traceability Matrix & Cross-Document Reconciliation

To ensure 100% architectural rigor and prevent undocumented requirements, every functional role, responsibility, permission, and access control constraint is formally mapped to its authoritative baseline source:

| Architectural Component / Constraint | Primary FRS v1.0 Requirement | Stakeholder Directive | Master Decision ID | Technical Finding / Analysis Ref | Final Governance Classification |
| :--- | :--- | :--- | :--- | :--- | :---: |
| **Super Admin Governance Role** | FRS §4.2 | §5.1 Baseline | N/A | Analysis Report §5.1 | **CONFIRMED BY FRS** |
| **Admin Operational Management** | FRS §4.2, §5.5 | §5.1 Baseline | DEC-024, DEC-029 | Analysis Report §5.1 | **CONFIRMED BY FRS** |
| **Dedicated Validator Role** | Replaces §5.3 (REQ-PRJ-008)| Directives A1, A2 | DEC-024, DEC-025 | F-02, F-03, F-04 | **SELECTED PROPOSED DESIGN – PENDING DEPT APPROVAL** |
| **Mandatory Project Validation (100%)**| Contradicts FRS §5.3 | Directive A1 | DEC-008 | Reconciled Baseline §3 | **CONFIRMED BY STAKEHOLDER CLARIFICATION** |
| **Three-Way Validation Decision** | FRS §5.3 (Implicit) | Directive A2 | DEC-014, DEC-024 | F-02, Analysis §5.3 | **CONFIRMED BY STAKEHOLDER CLARIFICATION** |
| **Terminal Rejection State Machine** | Not in FRS v1.0 | Directive A3 | DEC-014, DEC-028 | F-03, Analysis §5.3 | **CONFIRMED BY STAKEHOLDER CLARIFICATION** |
| **Unilateral Validator Rejection** | Not in FRS v1.0 | Working Proposal | DEC-028 | Analysis §5.3 | **SELECTED PROPOSED DESIGN – PENDING DEPT APPROVAL** |
| **Resubmission Queue Re-entry** | FRS §5.3 (§90) | Directive A4 | DEC-014, DEC-027 | F-04, Analysis §5.3 | **CONFIRMED BY STAKEHOLDER CLARIFICATION** |
| **Decoupled Principal Oversight (View-Only)**| FRS §5.3 (REQ-PRJ-010) | Directive A5 | DEC-020 | F-05, Analysis §5.3 | **CONFIRMED BY STAKEHOLDER CLARIFICATION** |
| **Head of Section Project Authoring** | FRS §5.1 (REQ-PRJ-001) | Baseline | N/A | Analysis §5.1 | **CONFIRMED BY FRS** |
| **Team Size Mandate (3 to 5 Students)**| FRS §5.1 (REQ-PRJ-002) | Baseline | N/A | Analysis §5.1 | **CONFIRMED BY FRS** |
| **Single Faculty Mentor Assignment**| FRS §5.1 (REQ-PRJ-003) | Baseline | N/A | Analysis §5.1 | **CONFIRMED BY FRS** |
| **Weekly Progress Monitoring** | FRS §5.4 (REQ-MON-001) | Baseline | DEC-013 | Analysis §5.4 | **CONFIRMED BY FRS** |
| **Zonal Hosting Venue Coordination**| FRS §4.2, §5.5 | Baseline | DEC-001 | Analysis §5.5 | **PARTIALLY CONFIRMED BY FRS** |
| **Jury Member Account Creation by Admin**| FRS §5.5 (REQ-JRY-001) | User Clarification (Oct 2026)| N/A | Section 3.7.1, 8.2 | **CONFIRMED BY USER-PROVIDED OFFICIAL CLARIFICATION** |
| **Zone-Specific Jury Assignment** | FRS §5.5 | User Clarification (Oct 2026)| N/A | Section 3.7.1, 7.4 | **CONFIRMED BY USER-PROVIDED OFFICIAL CLARIFICATION** |
| **Enforced Zone-Based Evaluation Access**| FRS §5.5 | User Clarification (Oct 2026)| N/A | Section 3.7.4, 7.4 | **CONFIRMED BY USER-PROVIDED OFFICIAL CLARIFICATION** |
| **Jury Exact Login Method** | Not in FRS v1.0 | Unspecified | N/A | Section 4.2.7 | **PENDING OFFICIAL CONFIRMATION** |
| **Jury Cross-Zone Access Exceptions** | Not in FRS v1.0 | Unspecified | N/A | Section 3.7.4, 7.4 | **PENDING OFFICIAL CONFIRMATION** |
| **Locked Scorecard Invariant** | FRS §5.5 (REQ-JRY-004) | Baseline | DEC-017 | Analysis §5.5 | **CONFIRMED BY FRS** |
| **Two-Person Score Correction Rule**| Not in FRS v1.0 | Proposed Security | DEC-017 | Security Architecture §9 | **SELECTED PROPOSED DESIGN – PENDING DEPT APPROVAL** |
| **Passive Student/Mentor Recipients** | FRS §5.1, §5.2 | Baseline | DEC-009 | Analysis §5.1 | **CONFIRMED AS NOTIFICATION-ONLY IN BASELINE** |
| **Public Project QR Code Showcase** | FRS §5.6 (REQ-PUB-001) | Baseline | DEC-006, DEC-018 | Analysis §5.6 | **CONFIRMED BY FRS** (PII redaction pending DEC-006) |
| **Zone Scoping (`EditionZone`)** | FRS §4.2 | Working Proposal | DEC-019, DEC-025 | Database Architecture §7| **SELECTED PROPOSED DESIGN – PENDING DEPT APPROVAL** |
| **Temporary Cross-Zone Grant Protocol**| Not in FRS v1.0 | Proposed Sizing | DEC-022, DEC-025 | Capacity Architecture §7| **SELECTED PROPOSED DESIGN – PENDING DEPT APPROVAL** |
| **Validator Peak Sizing (~10 FTEs)** | Not in FRS v1.0 | Proposed Sizing | DEC-030 | Sizing Model §6 | **SELECTED PROPOSED DESIGN – PENDING DEPT APPROVAL** |

---

## 12. Implementation Roadmap & Phased Delivery Strategy

To ensure seamless, risk-mitigated execution, the implementation of the roles, authentication, and access control architecture must proceed across four structured, sequential phases:

```
  [ PHASE 1: Governance & Policy ]  ───>  [ PHASE 2: Core Identity & Auth ]
  - Sign off on Clarification Register     - Deploy User, Role, and Scope Schema
  - Issue formal FRS v1.1 written revision - Implement Bcrypt & Dual-Token JWT Engine
  - Approve Validator Model (DEC-024/028)   - Build RBAC/SBAC Authorization Middleware
                 │                                           │
                 v                                           v
  [ PHASE 3: Validation & Workflows ] ───>  [ PHASE 4: Logistics & Evaluation ]
  - Implement Validation Queue & Locking   - Deploy Zone-Specific Jury Account Provisioning
  - Build Project Versioning Ledger         - Deploy Jury Evaluation & Score Lock Engine
  - Deploy Weekly Progress Subsystem        - Security Audit, Rate Limiting & Final UAT
```

### Phase 1: Departmental Alignment & Policy Sign-Off (Weeks 1–2)
- Sponsoring Authority formal review and written sign-off on the **Official Clarification Register** (`Q-01` through `Q-24`).
- Formal departmental issuance of **FRS Version 1.1**, codifying mandatory project validation (`Directive A1`), terminal rejection (`Directive A3`), and decoupling of Principal oversight (`Directive A5`).
- Formal approval of the dedicated Validator role model (`DEC-024`) and confirmed rejection authority rule (`DEC-028`).

### Phase 2: Core Identity, RBAC, and Authentication Engine (Weeks 3–4)
- Database migration deploying core identity models: `User`, `Role`, `Edition`, `EditionZone`, `EditionDistrictZoneMapping`, `ValidatorZoneAssignment`, `JuryZoneAssignment`.
- Implementation of cryptographically secure password hashing (Bcrypt / Argon2id) and JWT session management with HttpOnly refresh cookies.
- Deployment of FastAPI / Python authorization dependencies enforcing Role-Based, Zone-Scoped, and Panel-Scoped access controls.
- Deployment of universal `AuditLog` append-only database triggers.

### Phase 3: Project Validation, Queue Routing & Versioning (Weeks 5–6)
- Implementation of the multi-version project snapshot model (`ProjectSubmissionVersion`) and immutable review history (`ProjectValidationHistory`).
- Implementation of zone-isolated validation queues with atomic review claiming (`claimed_by`) and SLA turnaround tracking.
- Deployment of HoS draft, submission, return-correction, and weekly progress monitoring interfaces.

### Phase 4: Zonal Logistics, Jury Scoring, and Security Hardening (Weeks 7–8)
- Implementation of Admin-managed Jury Member account provisioning specifically for designated competition zones.
- Implementation of the independent Jury digital scoring rubric (110-point scale) with immediate post-submission score locking and zone-isolated project access.
- Deployment of the audited two-person score correction workflow (`JuryScoreAuditLog`).
- Integration of public QR endpoints with strict PII redaction and IP-based rate limiting (`DEC-018`).
- End-to-end security penetration testing, vulnerability assessment, and User Acceptance Testing (UAT).

---

## 13. Conclusion & Official Departmental Sign-Off Block

This **Roles, Responsibilities, Authentication and Access Control Report** establishes a complete, technically sound, and legally defensible architectural foundation for the POLY TECHFEST 2026–27 digital platform.

By establishing an absolute separation between administrative governance, independent technical validation, institutional project authoring, and zone-specific competitive jury evaluation, the proposed architecture guarantees:
1. **Competitive Fairness & Academic Integrity:** No institutional actor can validate or score their own projects; evaluations are locked upon submission; and administrative officers cannot bypass technical screening or alter jury marks.
2. **Operational Scalability & Zone Governance:** Scoped zone allocations and workload-balanced validator queues ensure smooth processing; zone-specific jury appointments guarantee that evaluators only access projects authorized for their designated competition zone.
3. **Data Protection & Legal Auditability:** Strict multi-tenant isolation, multi-edition archiving, and append-only audit ledgers guarantee complete evidentiary integrity for every submission, decision, and score adjustment.

The architecture is fully documented and prepared for implementation. Software engineering will commence immediately upon formal executive sign-off below.

---

### Formal Departmental Review & Approval Block

| Review Role / Sponsoring Authority | Official Name & Designation | Department / Sponsoring Body | Signature & Official Seal | Date of Approval |
| :--- | :--- | :--- | :--- | :--- |
| **Lead Solution Architect** | Senior Software Architect | Architecture & Engineering Team | _______________________ | _____ / _____ / 2026 |
| **Convener, Steering Committee** | State Project Coordinator | Sponsoring Department | _______________________ | _____ / _____ / 2026 |
| **Director / Sponsoring Executive**| Director / Head of Department | Sponsoring Authority (TBD) | _______________________ | _____ / _____ / 2026 |

---

## 14. Appendices

### Appendix A: Glossary of Terms & Standard Acronyms

| Term / Acronym | Full Definition & Architectural Context |
| :--- | :--- |
| **Bcrypt** | Adaptive cryptographic hash function based on the Blowfish cipher, utilized for secure password hashing. |
| **CoI** | **Conflict of Interest:** A circumstance where a reviewer or judge has personal or institutional affiliations that could compromise objective evaluation. |
| **CSPRNG** | **Cryptographically Secure Pseudo-Random Number Generator:** Algorithmic entropy generator used for security tokens and salts. |
| **FIFO** | **First-In, First-Out:** Queue scheduling algorithm where proposals are processed in the strict order of arrival. |
| **FTE** | **Full-Time Equivalent:** Sizing metric representing the workload capacity of one full-time reviewer working standard hours. |
| **HoS** | **Head of Section:** Senior faculty member heading an academic engineering department within a polytechnic institute. |
| **IST** | **Indian Standard Time (UTC+05:30):** The mandatory official timezone enforced across all system timestamps and audit ledgers. |
| **JWT** | **JSON Web Token:** RFC 7519 open standard for securely transmitting cryptographically signed claims between parties. |
| **MFA / 2FA** | **Multi-Factor Authentication:** Security protocol requiring two or more independent verification factors for access. |
| **PII** | **Personally Identifiable Information:** Data that can identify an individual (e.g., student mobile numbers, home addresses). |
| **PoLP** | **Principle of Least Privilege:** Security practice granting users strictly the minimum necessary access rights. |
| **RBAC / SBAC**| **Role-Based and Scope-Based Access Control:** Security framework governing access based on both user role and contextual scope (zone, edition). |
| **SLA** | **Service Level Agreement:** Mandated operational turnaround timeframe for processing project proposals. |
| **SoD** | **Segregation of Duties:** Separation of critical operational privileges to prevent fraud, bias, or administrative abuse. |
| **Sponsoring Authority**| The state departmental governing body sponsoring the Poly Techfest (to be confirmed). |
| **TOTP** | **Time-based One-Time Password:** RFC 6238 standard algorithm generating temporary authentication codes based on shared secret and time. |
| **ZHP** | **Zonal Hosting Principal:** Polytechnic Principal designated to host and manage physical venue logistics for a competition zone. |

---

### Appendix B: Granular Operation Reference & REST Endpoint Scoping

The table below outlines the core API endpoint topology, mapping REST endpoints to authorized roles and required scope filters:

| API Route / Endpoint Path | HTTP Verb | Operational Description | Authorized Roles | Required Scope Filter |
| :--- | :---: | :--- | :--- | :--- |
| `/api/v1/auth/login` | `POST` | User credential authentication & token issuance | All Authenticated Roles | Public Endpoint (Rate Limited) |
| `/api/v1/auth/refresh` | `POST` | Refresh short-lived access token | All Authenticated Roles | Valid Refresh Cookie |
| `/api/v1/admin/validators` | `POST` | Provision new Validator account | Super Admin, Admin | Active Edition Scope |
| `/api/v1/admin/validators/{id}/zone`| `PUT` | Assign Validator to competition zone | Admin | Active Edition Scope |
| `/api/v1/admin/jury/accounts` | `POST` | Create Jury Member account specifically for Zone | Admin | Active Edition & Target Zone Scope |
| `/api/v1/admin/jury/panels` | `POST` | Create jury panel & assign zone projects | Admin | Active Edition & Zone Scope |
| `/api/v1/admin/score-corrections`| `POST` | Request two-person score correction | Admin | Mandatory Written Justification |
| `/api/v1/superadmin/score-corrections/{id}`| `PUT` | Approve/Reject score correction | Super Admin | Unrestricted System Scope |
| `/api/v1/projects` | `POST` | Create draft project proposal | Head of Section (HoS) | Own Section & Institution Scope |
| `/api/v1/projects/{id}` | `PUT` | Edit draft project proposal | Head of Section (HoS) | Project in `DRAFT` State Only |
| `/api/v1/projects/{id}/submit`| `POST` | Formally submit proposal for validation | Head of Section (HoS) | Team Size 3–5, 1 Mentor Verified |
| `/api/v1/validation/queue` | `GET` | View assigned validation backlog | Validator | Assigned Zone Scope Only |
| `/api/v1/validation/projects/{id}/claim`| `POST` | Claim project from zone queue | Validator | Assigned Zone Scope (Atomic Lock) |
| `/api/v1/validation/projects/{id}/decision`| `POST` | Execute Approve / Return / Reject | Validator | Assigned Zone Scope; Mandatory Remarks |
| `/api/v1/monitoring/projects/{id}/updates`| `POST` | Submit weekly progress update | Head of Section (HoS) | Project in `APPROVED` State Only |
| `/api/v1/institutional/dashboard`| `GET` | View institutional project statistics | Principal, HoS | Own Institution Scope (Read-Only) |
| `/api/v1/zonal-host/roster` | `GET` | View host venue logistical exhibit roster| Zonal Hosting Principal | Assigned Host Zone Scope Only |
| `/api/v1/jury/projects` | `GET` | View assigned evaluation roster in Zone | Jury Member | Assigned Zone & Panel Scope Only |
| `/api/v1/jury/projects/{id}/scores`| `POST` | Submit finalized evaluation marks & remarks | Jury Member | Assigned Zone & Panel; 110-Pt Bound; Locks Score |
| `/api/v1/audit/logs` | `GET` | Inspect system-wide audit telemetry | Super Admin | Unrestricted System Scope |
| `/public/projects/{qr_token}` | `GET` | Public project showcase view | Public Viewer (Anonymous) | Valid QR Token; PII Redacted |

---
*End of Roles, Responsibilities, Authentication and Access Control Report.*
