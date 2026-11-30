# POLYTECHFEST 2026–27 — PHASE 10 PENDING DECISIONS AND RISKS
**Phase:** 10 — Notifications, Analytical Reporting, Advanced Dashboards & Export Workflows  
**Document Date:** October 30, 2026  
**Status:** Monitored & Documented  

---

## 1. Overview

In accordance with Section 2 ("Strict Governance Rules") of the Phase 10 Implementation Authorization:
- Antigravity must never invent official policies, hardcode unapproved vendor gateways, or present placeholder layouts as official government endorsements.
- This document formally registers all open decisions, architectural trade-offs, operational dependencies, and system risks relevant to Phase 10.

---

## 2. Pending Policy Decisions Affecting Phase 10

### 2.1 DEC-07: Notification Channel Policy (Email-Only Initial Release vs. Dual-Channel Email + SMS)
- **Authoritative FRS Baseline:** Section 14.0 mandates dual-channel dispatches (Email and SMS) across all 10 triggers.
- **Project Preference:** Initial release operates via Email-only to avoid external SMS gateway vendor dependency, recurring SMS credits, DLT registration overhead, and sender ID pre-registration.
- **Implementation State in Phase 10:**
  - Architected with an extensible provider abstraction (`BaseNotificationProvider`).
  - Active channel defaults to `email`.
  - Development mode (`NOTIFICATION_DEV_MODE=True` or when SMTP is unconfigured) safely redirects outgoing emails to structured logs and records in the database.
  - SMS interface implemented as `MockSmsNotificationProvider`, which strictly outputs `[MOCK SMS GATEWAY - DEC-07]` logs without sending actual SMS messages.
- **Dependency / Unresolved Blocker:** Formal written sign-off from the Department/Sponsor is required to officially endorse the Email-only initial policy. Until signed, it remains recorded as an authorized design preference with mock fallback.

---

### 2.2 Official Government Emblems, State Crests, Letterheads, and Signatures
- **Context:** Official circulars, certificate prints, and administrative PDF summaries frequently require departmental seals, state government crests, Directorate letterheads, and digital signature blocks.
- **Strict Governance Rule:** *Do not fabricate government credentials, official letterheads, signatures, logos or approvals.*
- **Implementation State in Phase 10:**
  - PDF summaries use a clean, neutral slate layout with running headers and footers.
  - An explicit provisional operational disclaimer is rendered on all generated PDF extracts:  
    `[ADMINISTRATIVE SUMMARY — PROVISIONAL OPERATIONAL REPORT — OFFICIAL STATE EMBLEM & SIGNATURE BLOCKS PENDING FORMAL NOTIFICATION]`
- **Dependency:** Replacement with high-resolution vector crests and official signatory blocks can only occur after formal departmental provision and written authorization in Phase 11.

---

### 2.3 Official Publication Approval vs. Internal Evaluation Results
- **Context:** Scorecards, jury deliberations, and raw rankings are highly sensitive and must remain confidential until the State Directorate / Convener formally publishes the results.
- **Implementation State in Phase 10:**
  - In `ExportExcelService.generate_ranked_results`, every generated workbook prominently displays the publication state (`OFFICIALLY PUBLISHED` vs `UNPUBLISHED (INTERNAL AUDIT ONLY)`).
  - Draft jury remarks and individual juror evaluations are completely stripped from public and participant-facing exports.
- **Risk Mitigation:** Prevents premature leakage of preliminary results before dispute resolution or score normalization.

---

## 3. Technical & Operational Risks

| Risk ID | Category | Risk Description | Severity | Mitigation Implemented in Phase 10 |
|---|---|---|---|---|
| **RSK-10-01** | Data Integrity | An external SMTP server timeout or failure causes the parent project proposal or registration transaction to fail. | High | **Enforced Non-Blocking Invariant:** All notification calls in business services use `NotificationService.dispatch_safely`. Notification dispatches commit independently; external SMTP failures or db logging errors never roll back project or event state. |
| **RSK-10-02** | Security | Spreadsheet formula injection (CSV/Excel Formula Injection) through malicious user-provided project titles, descriptions, or student names starting with `=`, `+`, `-`, `@`. | Critical | **Formula Escaping:** `ExportExcelService.sanitize_val` scans every cell string and prepends a single quote (`'`) to any value starting with `=`, `+`, `-`, `@`, `\t`, `\r`. |
| **RSK-10-03** | Privacy | Leakage of private student phone numbers, email addresses, or faculty personal contacts in participant master rosters or zonal exports. | Critical | **Strict Allowlist Filtering:** Master rosters and public event exports completely exclude student and mentor telephone numbers and personal email addresses per FRS §13.0 and REQ-036. |
| **RSK-10-04** | Performance | Large statewide export queries freezing the application event loop under synchronous execution. | Medium | SQLite database indexed on `edition_id`, `institution_id`, `zone_id`, and `department_id`. Excel and PDF files are generated using in-memory ByteIO buffers and streamed via `StreamingResponse` without writing temporary unmanaged files to disk. |
| **RSK-10-05** | Production Secrets | Committing SMTP credentials (`SMTP_PASSWORD`, `SMTP_USERNAME`) or exposing them in logs. | Critical | All SMTP configuration parameters are retrieved strictly from system environment variables via `app/core/config.py`. Never hardcoded, never logged. |

---

## 4. Pending Phase 11 Dependencies

Before moving into Phase 11 (Final System Audit, Packaging & Production Readiness):
1. Written confirmation of `DEC-07` (Email-only initial launch scope).
2. Departmental approval of official assets (state crest and signatory blocks).
3. Finalizing server hosting environment and SMTP relay provider (e.g. Amazon SES, Postmark, or Directorate SMTP server).
