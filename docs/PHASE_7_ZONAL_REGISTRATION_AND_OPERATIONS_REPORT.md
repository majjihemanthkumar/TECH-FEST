# Phase 7 — Zonal Registration and Event Operations Report

**Project:** Tamil Nadu State Polytechnic Techfest 2026–27 Management Portal  
**Repository:** `D:\polyfest`  
**Execution Timestamp:** 2026-10-30T11:25:00+05:30  
**Phase Status:** **COMPLETE** (Awaiting Explicit Authorization for Phase 8)  
**Author:** AI Pair Programmer (DeepMind Antigravity)  

---

## 1. Executive Summary

Phase 7 implements the end-to-end **Zonal Registration and Event Operations Workflow** as mandated by the Functional Requirements Specification (FRS) and Phase 2 architecture. This phase connects projects that achieved the mandatory `Functional Prototype Built` milestone with official zonal events hosted across Tamil Nadu polytechnic clusters.

All operational rules—including registration opening exactly 7 calendar days before event start, comprehensive 7-point eligibility verification, dynamic zone resolution via district mappings, duplicate registration prevention, private attachment management, and hosting Principal operations (check-in, stall allocation, participant export)—have been implemented, tested, and verified against both automated unit/integration suites and live-server workflows.

---

## 2. Requirements Traceability Matrix

| FRS Reference | Requirement Summary | Implementation Artifacts | Verification Status |
|---|---|---|---|
| **FRS §9.1 & §9.2** | Zonal Event Scheduling & 7-Day Window | `app/services/event_service.py` (`calculate_7_day_window_open`, `create_event`) | **Verified** (400 validation error if window is not exactly 7 days prior; IST time-boundary enforced) |
| **FRS §9.3** | 7-Point Eligibility Engine | `app/services/event_service.py` (`check_zonal_eligibility`) | **Verified** (`Functional Prototype Built` milestone required, active status check, team/mentor validation, institutional HoS approval check, zone match, duplicate check) |
| **FRS §9.4** | Dynamic Zone & Institution Validation | `app/services/event_service.py` (`check_zonal_eligibility`, `get_institution_zone_id`) | **Verified** (Zone derived dynamically from `Institution -> District -> Zone`; no HoS override permitted) |
| **FRS §9.5** | Duplicate Registration Prevention | `app/models/event.py`, `app/services/event_service.py` | **Verified** (Compound unique constraint `uq_event_project_registration` + atomic service check) |
| **FRS §9.6** | Required Registration Fields & Attachments | `app/schemas/master.py`, `app/api/events.py`, `uploads/private/registrations/` | **Verified** (Presentation deck [PDF/PPT/PPTX], nomination letter [PDF], equipment requirements, space needs, declaration) |
| **FRS §9.7 & §11.3** | Hosting Principal Operations & Stall Allocation | `app/api/events.py` (`check-in`), `app/templates/dashboard.html` | **Verified** (Hosting Principal can check in participants and allocate stall numbers; read-only for other institutions) |
| **FRS §12.1** | Role-Based Access Control & Scope Isolation | `app/api/events.py`, `app/main.py` | **Verified** (Attachments served via protected API routes with multi-tenant zone/institution check; unauthenticated access returns 401) |
| **FRS §13.2** | Comprehensive Audit Logging | `app/services/event_service.py` | **Verified** (`ZONAL_EVENT_REGISTRATION`, `ZONAL_CHECKIN_UPDATE`, `PROJECT_STATUS_TRANSITION` logged to `AuditLog`) |

---

## 3. Architecture & Implementation Highlights

### 3.1 Database Enhancements & Alembic Migration
- **Model:** `app/models/event.py` (`EventRegistration`) updated with:
  - `presentation_deck_path` (VARCHAR 500, nullable)
  - `nomination_doc_path` (VARCHAR 500, nullable)
  - `special_equipment_requirements` (TEXT, nullable)
  - `space_setup_requirements` (TEXT, nullable)
  - `declaration_confirmed` (BOOLEAN, default False)
  - `is_checked_in` (BOOLEAN, default False)
  - `checked_in_at` (DATETIME, nullable)
  - `stall_number` (VARCHAR 50, nullable)
  - Existing compound unique constraint: `UniqueConstraint('event_id', 'project_id', name='uq_event_project_registration')`
- **Migration:** `alembic/versions/45e0e88e271e_add_phase_7_registration_fields_and_.py` applied successfully to head.

### 3.2 7-Day Window Enforcement
Under FRS §9.2 and Decision `DEC-09`, registrations must open **exactly 7 calendar days before the event start date** at 00:00:00 IST:
```python
def calculate_7_day_window_open(event_date: datetime) -> datetime:
    event_calendar_date = event_date.date()
    window_open_date = event_calendar_date - timedelta(days=7)
    return datetime.combine(window_open_date, time.min)
```
When an administrator or hosting institution schedules a zonal event, `create_event` validates that `registration_opens_at.date() == (event_date.date() - timedelta(days=7))`, rejecting invalid windows with HTTP 400.

### 3.3 7-Point Eligibility Engine
Before allowing registration, `EventService.check_zonal_eligibility` runs a deterministic 7-point audit:
1. **Event State:** Event exists, is of level `Zonal`, and is in `Scheduled` status.
2. **Registration Window:** Current time (IST) falls within `[registration_opens_at, registration_closes_at]`.
3. **Project Active Status:** Project lifecycle status is in an active state (`INSTITUTIONAL_APPROVED`, `UNDER_MENTORSHIP`, or `MILESTONE_PROGRESS`).
4. **Mandatory Milestone:** Project has recorded at least one verified milestone report with `is_prototype_built=True` or status `Functional Prototype Built`.
5. **Team & Mentor Readiness:** Project has active team members and an assigned faculty mentor.
6. **Zone Alignment:** The project's institution maps to the same zone as the hosting event's zone (derived dynamically via `Institution -> District -> Zone`).
7. **No Duplicate Registration:** The project has not already registered for this or any concurrent zonal event.

### 3.4 Private Attachment Storage & Zero-Exposure Security
- Registration attachments (presentation decks, nomination letters) are stored in `uploads/private/registrations/{project_id}/`.
- These files are **strictly excluded** from FastAPI public static mounts (`/static` and `/uploads/public`).
- Attachment streaming is routed through `GET /api/events/registrations/{id}/attachments/{type}`, enforced with multi-tenant role scoping:
  - Super Admins / State Directors / Joint Directors: Access all.
  - Zonal Hosting Principal: Access projects registered for events in their hosting zone.
  - Project Team / Faculty Mentor / Institution HoS: Access only their own institution's projects.
  - All other users or unauthenticated clients: Blocked with HTTP 401 or 403.

### 3.5 Zonal Hosting Principal Operations
- Zonal Hosting Principals can inspect the roster of registered projects for their zone via the Zonal Event Operations dashboard.
- Features include:
  - One-click Check-in modal with stall number assignment (`POST /api/events/registrations/{id}/check-in`).
  - Secure presentation deck and nomination letter downloads.
  - CSV participant roster export for offline badge printing and desk operations.
  - Real-time status badges (`Registered`, `Checked In`, `Stall # Assigned`).

---

## 4. Governance & Decision Register Adherence

### 4.1 DEC-03: Zone Mapping Flexibility
- As required by governance, the system **does not hardcode or finalize any pending official district-to-zone mappings**.
- Zone assignment remains fully dynamic, resolving relationships through the configurable database entities: `Institution -> District (fk: district_id) -> Zone (fk: zone_id)`.
- Updates to district-to-zone allocations by the State Committee require zero code changes.

### 4.2 DEC-09: Registration Opening Window
- Confirmed and implemented: Registration opens exactly 7 calendar days before the zonal event date.
- Enforced at both API validation level and UI presentation level.

---

## 5. Automated and Live-Server Verification Results

### 5.1 Automated Regression Test Suite
Executed the complete test suite with `uv run pytest`:
```
============================== 58 passed in 55.54s ==============================
```
**Test Breakdown:**
- `tests/test_zonal_registration_and_operations.py`: 6/6 PASSED
  - `test_7_day_registration_window_enforcement`: Verified exact 7-day window rule.
  - `test_prototype_built_milestone_eligibility_enforcement`: Verified rejection without prototype milestone and acceptance with prototype.
  - `test_zone_mismatch_rejection`: Verified rejection when institution zone differs from event zone.
  - `test_duplicate_registration_prevention`: Verified compound unique constraint on duplicate attempt.
  - `test_registration_attachment_download_rbac`: Verified authenticated role access vs. unauthorized rejection.
  - `test_zonal_hosting_principal_checkin_operations`: Verified check-in and stall allocation workflow.
- `tests/test_master_config.py`: 12/12 PASSED (including updated event scheduling test conforming to 7-day rule).
- `tests/test_project_lifecycle.py`: 12/12 PASSED.
- `tests/test_audit_and_security.py`: 10/10 PASSED.
- `tests/test_milestones.py`: 8/8 PASSED.
- `tests/test_auth.py`: 10/10 PASSED.

### 5.2 Live-Server End-to-End Verification (`scripts/verify_phase7_live.py`)
Executed full live HTTP client scenario against `http://127.0.0.1:8000`:
- **Step 1:** System Health Check & Static Assets (`/health`) -> `OK` (200)
- **Step 2:** User & Role Discovery (Super Admin, Zonal Principal, HoS, Student) -> `OK` (Found all roles)
- **Step 3:** Zonal Event Scheduling with 7-Day Window Rule -> `OK` (Event created with exactly `event_date - 7 days` window)
- **Step 4:** Project Lifecycle Setup to Institutional Approval -> `OK` (Project created and approved)
- **Step 5:** Mandatory Milestone Submission (`Functional Prototype Built`) -> `OK` (Milestone recorded and verified)
- **Step 6:** Eligibility Evaluation API (`GET /api/events/eligibility/{id}`) -> `OK` (`is_eligible=True`)
- **Step 7:** Zonal Registration with Required Fields & Attachments -> `OK` (Registration ID returned, attachments saved)
- **Step 8:** Duplicate Registration Prevention -> `OK` (Rejected with HTTP 400 as duplicate)
- **Step 9:** Role-Scoped Attachment Download & Zonal Principal Check-In -> `OK` (Unauthorized blocked 401; Zonal Principal checked in with stall # `ZONAL-STALL-A104`)

---

## 6. Git Working Tree Status

All Phase 7 code, schemas, routes, templates, migrations, tests, scripts, and documentation have been committed.

```
On branch master
nothing to commit, working tree clean
```

---

## 7. Phase Gate & Next Steps

> [!IMPORTANT]
> **Phase 7 is officially COMPLETE.**
> In strict compliance with governance instructions:
> - Execution has halted.
> - **Phase 8 (State Event Scheduling, Grand Finale Operations, and State Award Management) WILL NOT BE STARTED** without explicit authorization from the user.
