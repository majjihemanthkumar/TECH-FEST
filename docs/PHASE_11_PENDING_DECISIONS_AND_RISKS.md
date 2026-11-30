# POLYTECHFEST 2026–27 — PHASE 11 PENDING DECISIONS AND RISKS

**Phase:** 11 — Final System Hardening, Production Readiness & Deployment Preparation  
**Document Date:** October 30, 2026  
**Status:** Pre-Production Risk & Approval Assessment  

---

## 1. Overview & Strict Governance Mandate

In strict accordance with Antigravity Project Governance:
- Software implementation existence does **not** equal official government approval.
- No official policies, seals, signatures, or gazetted district allocations may be fabricated or declared approved without formal documented evidence.
- This document catalogs the exact operational status of all open decisions (DEC-01 through DEC-10) and models residual system risks prior to production cutover.

---

## 2. Status of Project Decision Register (DEC-01 to DEC-10)

| Decision ID | Decision Topic | FRS Baseline Specification | Implemented Software State | Formal Departmental Status | Mandatory Action Before Production Launch |
|---|---|---|---|---|---|
| **DEC-01** | Principal Approval Workflow vs Permanent ID Timing | No mandatory Principal gate; ID generated on initial HoS submit. | Mandatory Principal approval gate implemented (`REQUIRE_PRINCIPAL_APPROVAL=True`); permanent ID generated upon approval. | **Pending Official Approval** | Obtain written sign-off from DTE Techfest Steering Committee approving the mandatory Principal review gate. |
| **DEC-02** | Scoring Rubric Scale Total (110 vs 100) | Retain 110 raw marks across 8 specific criteria. | Fully implemented out of strict 110.00 raw marks in evaluation forms, aggregation, and export sheets without scaling. | **Implemented per FRS Baseline** | Retain strict 110 raw marks. Final confirmation minute from Academic Board expected. |
| **DEC-03** | Official District-to-Zone Allocations & Zone Codes | 6 zones; 1-to-1 district mapping; code format `26-PTC-[ZONE]-[SEQ]`. | Configurable master mapping table; automatic derivation operational. Ingestion script ready (`scripts/ingest_official_master_data.py`). | **Pending Official Approval** (Official gazetted list pending) | Ingest officially gazetted Government Order mapping 31 districts to the 6 zones before event registration opens. |
| **DEC-04** | Standardized Jury Quorum & Score Aggregation | Configurable required jury count; arithmetic mean of valid jury totals. | Quorum enforcement blocks aggregate score calculation until exactly $N$ evaluations are submitted and locked. | **Implemented per FRS Baseline** | Confirm standard quorum number ($N=2$ or $N=3$) per competition category. |
| **DEC-05** | Tie-Breaking Hierarchy | Mean &rarr; C1 &rarr; C2 &rarr; C4 &rarr; shared integer rank. | Automated cascade fully implemented in ranking algorithm, dashboard views, and ranked Excel exports. | **Implemented per FRS Baseline** | Obtain Steering Committee minute endorsing the DEC-05 cascade as the official competition rule. |
| **DEC-06** | State Qualification Rules & Thresholds | Explicitly configured qualification rule; no hardcoding. | Configurable parameter-driven engine (`top_k_per_zone`, `min_score_threshold`). Preserves permanent Project ID/QR across rounds. | **Implemented per FRS Baseline** | State Directorate to notify official cut-off threshold numbers for 2026–27. |
| **DEC-07** | Notification Channel Scope (Email vs SMS) | Dual-channel: Email and SMS baseline across 10 triggers. | Extensible provider architecture implemented. Active default is email (with console/file fallback). Mock SMS provider logs dispatches with `[MOCK SMS GATEWAY - DEC-07]`. | **User Preference (Pending Dept Sign-off)** | Obtain written departmental confirmation accepting Email-only launch without paid live SMS gateway. |
| **DEC-08** | Public Names, Media & Certificate Assets | Student/mentor names display subject to approval; zero contact leakage. | Strict privacy allowlist enforced. Certificate layouts and administrative PDFs feature neutral provisional disclaimers. | **Implemented per FRS Baseline & Privacy Invariant** | Directorate to provide approved vector state emblem and authorized signatory PNGs for certificate templates. |
| **DEC-09** | Registration Window & Deadlines | Window opens exactly 7 calendar days before zonal event start; closes at IST deadline. | Enforced strictly in IST timezone. Automatic calculation based on configured `event_date`. | **Implemented per FRS Baseline** | Techfest Organizing Committee to notify official zonal and state event calendar dates. |
| **DEC-10** | Hosting Infrastructure Tier | Documented capacity, security, backups, and SLA. | Production Docker Compose, PostgreSQL 16, Redis 7, Nginx proxy, and automated backup scripts prepared. | **Pending Infrastructure Decision** | Department/Sponsor to approve cloud VPS hosting budget (~$25–$35/month) or state government data center hosting. |

---

## 3. Residual Risk Register (Post-Hardening)

| Risk ID | Risk Description | Pre-Mitigation Severity | Post-Mitigation Severity | Residual Impact & Mitigation Strategy |
|---|---|---|---|---|
| **RSK-11-01** | **Unapproved Master Data Drift:** Using provisional district-to-zone allocations in live competition leading to student disqualification disputes. | High | Low | **Mitigation:** Controlled ingestion script (`ingest_official_master_data.py`) requires `--mode=official --approval-ref="..."` to mark records official. Provisional notice displayed in admin console. |
| **RSK-11-02** | **Production Secret Exposure:** Leaking database credentials or secret keys via accidentally committed configuration. | Critical | Low | **Mitigation:** `.env.production` is strictly git-ignored; `.env.production.example` uses clear placeholders. Settings read exclusively from environment variables. |
| **RSK-11-03** | **Concurrent Database Locking:** High simultaneous write load during zonal check-ins or live jury evaluations. | High | Low | **Mitigation:** Step 11.1 transitioned system to PostgreSQL with connection pooling (`pool_size=10-20`, `max_overflow=20-40`) and non-blocking background workers. |
| **RSK-11-04** | **Data Loss Due to Server Hardware Failure:** Cloud VM disk corruption or hosting provider failure. | High | Low | **Mitigation:** Step 11.5 automated backups every 6 hours with SHA256 integrity verification, offsite archiving, and verified non-destructive restore tool. |
| **RSK-11-05** | **Public URL Portability:** Hardcoding `127.0.0.1` or `localhost` in generated QR code image files. | Medium | Low | **Mitigation:** Step 11.1 and 11.6 added configurable `BASE_URL` setting ensuring all QR URLs embed production domain name. |
| **RSK-11-06** | **Email Deliverability & Spam Flagging:** Bulk notifications flagged as spam by institutional mail servers. | Medium | Low | **Mitigation:** Non-blocking dispatch prevents SMTP delays from impacting web sessions; SPF, DKIM, and DMARC DNS records must be configured on production domain. |

---

## 4. Final Phase 11 Recommendation

All technical and architectural prerequisites for production hosting are **100% completed**.  
The project is **READY FOR PRODUCTION ACCEPTANCE** upon completion of administrative sign-offs on DEC-01, DEC-03, DEC-07, and DEC-10.
