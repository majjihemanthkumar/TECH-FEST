# POLYTECHFEST 2026–27 — PHASE 10 REQUIREMENT TRACEABILITY
**Document:** Phase 10 Requirements Traceability Matrix  
**Phase:** 10 — Notifications, Analytical Reporting, Advanced Dashboards & Export Workflows  
**Date:** October 30, 2026  
**Status:** 100% Traceable & Implemented  

---

## 1. Traceability Overview

This document provides granular traceability between the authoritative FRS baseline (Version 1.0, Sections 14, 15, and 16), approved project decisions (DEC-02, DEC-05, DEC-07), and the concrete software artifacts implemented in Phase 10.

---

## 2. Notification Triggers (FRS §14.0 & REQ-037)

| Trigger ID | FRS Event Description | Authorized Recipients | Implementation Module & Method | Automated Test & Verification | Status |
|---|---|---|---|---|---|
| **TRIG-01** | HoS project proposal submitted | Institution Principal | `app.services.notification_service.NotificationService.trigger_01_project_submitted` (Hooked in `ProjectService.submit_project`) | `test_notification_all_ten_triggers`, Check 1 in `verify_phase10_live.py` | Implemented |
| **TRIG-02** | Principal approves project | HoS and team members | `NotificationService.trigger_02_project_approved` (Hooked in `ProjectService.principal_review`) | `test_notification_all_ten_triggers`, Check 2 in `verify_phase10_live.py` | Implemented |
| **TRIG-03** | Principal returns project | HoS | `NotificationService.trigger_03_project_returned` (Hooked in `ProjectService.principal_review`) | `test_notification_all_ten_triggers`, Check 3 in `verify_phase10_live.py` | Implemented |
| **TRIG-04** | HoS resubmits corrected project | Institution Principal | `NotificationService.trigger_04_project_resubmitted` (Hooked in `ProjectService.submit_project`) | `test_notification_all_ten_triggers`, Check 3 in `verify_phase10_live.py` | Implemented |
| **TRIG-05** | Zonal registration window opens | Eligible HoSs (Prototype completed) | `NotificationService.trigger_05_zonal_window_opened` | `test_notification_all_ten_triggers`, Check 4 in `verify_phase10_live.py` | Implemented |
| **TRIG-06** | Zonal registration submitted | Zonal Hosting Principal | `NotificationService.trigger_06_zonal_registered` (Hooked in `EventService.register_for_zonal_event`) | `test_notification_all_ten_triggers`, Check 5 in `verify_phase10_live.py` | Implemented |
| **TRIG-07** | Jury assigned to project | Assigned juror | `NotificationService.trigger_07_jury_assigned` (Hooked in `EvaluationService.assign_jury_to_project`) | `test_notification_all_ten_triggers`, Check 6 in `verify_phase10_live.py` | Implemented |
| **TRIG-08** | Project qualifies for state event | HoS, Principal, and team | `NotificationService.trigger_08_state_qualified` (Hooked in `EvaluationService.apply_state_qualification`) | `test_notification_all_ten_triggers`, Check 7 in `verify_phase10_live.py` | Implemented |
| **TRIG-09** | State registration confirmed | Team members and mentor | `NotificationService.trigger_09_state_registered` (Hooked in `EvaluationService.register_for_state_event`) | `test_notification_all_ten_triggers`, Check 8 in `verify_phase10_live.py` | Implemented |
| **TRIG-10** | Official awards and certificates published | Awardees, mentors, and Principals | `NotificationService.trigger_10_awards_published` (Hooked in `EvaluationService.publish_event_results`) | `test_notification_all_ten_triggers`, Check 9 in `verify_phase10_live.py` | Implemented |

---

## 3. Analytical Reporting (FRS §15.0 & REQ-038)

| Report Level | Required Metrics | Role Scope Enforcement | Implementation Module & API Endpoint | Automated Test & Verification | Status |
|---|---|---|---|---|---|
| **Statewide Report** | Total proposed, approved, prototypes, zonal registrations, state finalists, awards, zone breakdown, department participation, score distribution. | Restricted to `SUPER_ADMIN`, `STATE_DIRECTOR`, `ADMIN`. | `ReportingService.get_statewide_report` & `GET /api/reports/statewide` | `test_statewide_report_calculations_and_scoping`, Check 11 in `verify_phase10_live.py` | Implemented |
| **Zonal Report** | Zone-wise projects, institution participation, venue check-ins, jury evaluation progress (rate and counts), score bands, state qualifiers. | Restricted to `SUPER_ADMIN`, `STATE_DIRECTOR`, `ADMIN`, and assigned `ZONAL_PRINCIPAL`. | `ReportingService.get_zonal_report` & `GET /api/reports/zonal/{zone_id}` | `test_zonal_report_scoping`, Check 11 in `verify_phase10_live.py` | Implemented |
| **Institutional Report** | Department-wise breakdown, proposals, approvals, prototype completions, zonal/state qualification status, award counts. | Restricted to `SUPER_ADMIN`, `STATE_DIRECTOR`, `ADMIN`, and institutional `PRINCIPAL`. | `ReportingService.get_institutional_report` & `GET /api/reports/institutional/{institution_id}` | `test_institutional_report_scoping`, Check 11 in `verify_phase10_live.py` | Implemented |

---

## 4. Structured Excel Exports (FRS §15.0 & REQ-038)

| Export Target | Key Features & Business Rules | Security & Formula Invariant | Implementation Method & Route | Test Verification |
|---|---|---|---|---|
| **1. Jury Scoring Pads** | 8 criteria (110 marks), assigned juror names, project codes, blank/submitted scores. | `sanitize_val` escapes untrusted text. | `ExportExcelService.generate_jury_scoring_pad` & `GET /api/reports/export/excel/jury-scoring-pad/{event_id}` | `test_excel_exports_generation_and_formulas`, Check 12 |
| **2. Participant Master Rosters** | Student rosters, sequence, stall allocations, check-in flags. | Excludes student phone and email (REQ-036). | `ExportExcelService.generate_participant_roster` & `GET /api/reports/export/excel/participant-roster/{event_id}` | `test_privacy_invariant_in_exports`, Check 12 |
| **3. Ranked Results** | Unrounded score aggregation, DEC-05 tie-breaker cascade (C1, C2, C4). Distinct PUBLISHED vs DRAFT flag. | Protected against formula injection. | `ExportExcelService.generate_ranked_results` & `GET /api/reports/export/excel/results/{event_id}` | `test_excel_exports_generation_and_formulas`, Check 12 |
| **4. Statewide Summary** | Multi-sheet KPI summary, zone breakdowns, and departmental counts. | Role-scoped download authorization. | `ExportExcelService.generate_statewide_report` & `GET /api/reports/export/excel/statewide` | `test_excel_exports_generation_and_formulas`, Check 12 |
| **5. Zonal Performance** | Multi-sheet operations overview, college participation, score distribution. | Zone-scoped authorization. | `ExportExcelService.generate_zonal_report` & `GET /api/reports/export/excel/zonal/{zone_id}` | `test_excel_exports_generation_and_formulas`, Check 12 |
| **6. Institutional Performance** | Multi-sheet executive summary and departmental performance. | Institution-scoped authorization. | `ExportExcelService.generate_institutional_report` & `GET /api/reports/export/excel/institutional/{institution_id}` | `test_excel_exports_generation_and_formulas`, Check 12 |

---

## 5. Printable PDF Summary Reports (FRS §15.0 & REQ-038)

| Report Type | Document Structure & Layout | Governance & Legal Protection | Implementation Method & Route | Test Verification |
|---|---|---|---|---|
| **Statewide PDF** | Summary table, zone distribution table, department participation table. | Clean, neutral layout with Running Header, `NumberedCanvas` footer (`Page X of Y`), and explicit provisional disclaimer. | `ExportPdfService.generate_statewide_pdf` & `GET /api/reports/export/pdf/statewide` | `test_pdf_export_generation_and_metadata`, Check 13 |
| **Zonal PDF** | Operational metrics, participant check-in counters, jury evaluation rates, college breakdown. | Neutral layout; no fabricated official emblems or signatures. | `ExportPdfService.generate_zonal_pdf` & `GET /api/reports/export/pdf/zonal/{zone_id}` | `test_pdf_export_generation_and_metadata`, Check 13 |
| **Institutional PDF** | Institutional summary, departmental breakdown table, qualification counts. | Neutral layout; no fabricated official emblems or signatures. | `ExportPdfService.generate_institutional_pdf` & `GET /api/reports/export/pdf/institutional/{institution_id}` | `test_pdf_export_generation_and_metadata`, Check 13 |

---

## 6. Advanced Role-Scoped Dashboards (FRS §3, §15.0 & REQ-009)

| Role Dashboard | Metrics Rendered | Scope & View Restriction | Implementation Artifacts | Test Verification |
|---|---|---|---|---|
| **Super Admin / State Director** | Participating colleges, proposals, prototypes, zonal registrations, state finalists, awards, and complete zone breakdown. | Statewide scope. | `app/templates/dashboard.html` (`statewide_summary`) & `app/main.py` (`dashboard_page`) | Check 15 in `verify_phase10_live.py` |
| **Principal** | Institutional proposals, approvals, prototypes built, zonal registered, state finalists, awards. | Institution scope (`user.institution_id`). | `app/templates/dashboard.html` (`institutional_summary`) & `app/main.py` (`dashboard_page`) | Check 15 in `verify_phase10_live.py` |
| **Zonal Hosting Principal** | Zonal registrations, venue check-in counters, jury evaluation completion rate and count, state qualifiers. | Assigned zone scope (`user.assigned_zone_id`). | `app/templates/dashboard.html` (`zonal_summary`) & `app/main.py` (`dashboard_page`) | Check 15 in `verify_phase10_live.py` |
| **Reports Hub** | Centralized card hub linking to statewide, zonal, institutional, and event-specific operational extracts. | Role-adaptive UI rendering. | `app/templates/reports/reports_hub.html` & `GET /dashboard/reports` | Check 14 in `verify_phase10_live.py` |
