# POLYTECHFEST 2026–27 — SYSTEM CREDENTIALS & COMPLETE URL DIRECTORY

**Generated Date:** 2026-11-01  
**Project:** Poly Techfest 2026–27 Enterprise Platform  
**Target Environment:** Local Development & Testing (`http://localhost:8000`)  
**Format:** Export Documentation (Markdown & Printable HTML)

---

## 1. DATABASE CREDENTIALS DIRECTORY

### Security & Password Architecture
In compliance with enterprise security standards, **passwords are never stored in plaintext anywhere in the database**. The system stores one-way cryptographic salted hashes using the **bcrypt** algorithm (12 rounds) in the `users.password_hash` table column.

Below are the known passwords for all pre-configured development and staging test accounts in the local database:

### A. Primary Development Demo Accounts (Standardized Onboarding Set)
*Seeded and re-synchronizable via `python scripts/seed_dev.py` or `python scripts/init_dev_db.py`.*

| ID | Full Name | Role | Email / Login ID | Plaintext Password | Regional / Institutional Scope | Dashboard Path |
| :--- | :--- | :--- | :--- | :--- | :--- | :--- |
| **1** | State Super Administrator | `SUPER_ADMIN` | `superadmin@polytechfest.in` | `SuperAdmin@Dev2026!` | Statewide Full Governance & Master Config | `/admin/master` & `/dashboard` |
| **2** | Nikhil Vidhyadhar | `SUPER_ADMIN` | `nikhilvidhyadhar14@gmail.com` | `asdfghjkl;'` | Statewide Full Governance & Master Config | `/admin/master` & `/dashboard` |
| **2** | Techfest Operations Admin | `ADMIN` | `admin@polytechfest.in` | `Admin@Dev2026!` | Statewide Operations, Scheduling & Logistics | `/dashboard` *(HTTP 403 on `/admin/master`)* |
| **14** | State Director *(Provisional)* | `STATE_DIRECTOR` | `director@polytechfest.in` | `Director@Dev2026!` | Statewide Strategic Oversight & Analytics | `/dashboard` |
| **3** | Dr. S. K. Narayan | `HOS` | `hos.cs@gpt01.ac.in` | `Hos@Dev2026!` | Govt Polytechnic Vijayawada (GPT01) — CSE Dept | `/dashboard` |
| **4** | Dr. K. V. Ramana | `PRINCIPAL` | `principal@gpt01.ac.in` | `Principal@Dev2026!` | Govt Polytechnic Vijayawada (GPT01 View-Only) | `/dashboard` |
| **5** | Dr. M. Venkata Rao | `ZONAL_PRINCIPAL` | `zonal.bc@polytechfest.in` | `Zonal@Dev2026!` | Vijayawada Central Zone (BC) Venue Operations | `/dashboard` |
| **15** | Prof. M. S. Rao *(Step 1 & 3)* | `VALIDATOR` | `validator1@polytechfest.in` | `Validator@Dev2026!` | Assigned Coastal/Central Zones: BC, BN, BS | `/dashboard` |
| **6** | Dr. Anand Verma | `JURY` | `jury.verma@polytechfest.in` | `Jury@Dev2026!` | External Technical Jury Evaluation | `/dashboard` & `/evaluations/scoring-pad` |

> **Provisional Account Clarification (DEC-03):**  
> The `STATE_DIRECTOR` account is strictly provisional and intended for development simulation pending formal appointment notification by the Directorate of Technical Education (DTE). It does not represent officially appointed personnel in production.

---

### B. Staging Acceptance Test Accounts (Password: `StagingPass123!`)
*Maintained via `scripts/verify_staging_roles_and_privacy.py` for multi-tenant isolation and privacy acceptance tests.*

| ID | Full Name | Role | Email / Login ID | Plaintext Password | Regional / Institutional Scope |
| :--- | :--- | :--- | :--- | :--- | :--- |
| **7** | Test SUPER_ADMIN | `SUPER_ADMIN` | `stage_sa@polyfest.local` | `StagingPass123!` | Statewide Governance |
| **8** | Test ADMIN | `ADMIN` | `stage_adm@polyfest.local` | `StagingPass123!` | Statewide Operations |
| **9** | Test HOS 1 | `HOS` | `stage_hos1@polyfest.local` | `StagingPass123!` | Staging Polytechnic 1 — Dept 1 |
| **10** | Test HOS 2 | `HOS` | `stage_hos2@polyfest.local` | `StagingPass123!` | Staging Polytechnic 1 — Dept 2 |
| **11** | Test PRINCIPAL | `PRINCIPAL` | `stage_p1@polyfest.local` | `StagingPass123!` | Staging Polytechnic 1 |
| **12** | Test ZONAL_PRINCIPAL | `ZONAL_PRINCIPAL` | `stage_zp@polyfest.local` | `StagingPass123!` | Staging Zone 1 |
| **13** | Test JURY | `JURY` | `stage_jury@polyfest.local` | `StagingPass123!` | Staging Evaluation Jury |

*(Note: Per FRS §11, Students and Public Viewers do not have accounts or login credentials. Students participate via Head of Section nomination, and public visitors browse public project galleries without authentication.)*

---

## 2. COMPLETE APPLICATION PATHS & URL DIRECTORY

All routes accessible when the local server is running on `http://localhost:8000`.

### Category 1: Interactive Documentation & System Health
| Endpoint URL | Method | Purpose & Description |
| :--- | :--- | :--- |
| `http://localhost:8000/docs` | `GET` | Swagger Interactive API Documentation UI |
| `http://localhost:8000/redoc` | `GET` | ReDoc Visual API Documentation UI |
| `http://localhost:8000/openapi.json` | `GET` | Raw OpenAPI 3.0 JSON Specification Schema |
| `http://localhost:8000/health` | `GET` | Lightweight system health check |
| `http://localhost:8000/api/health` | `GET` | Full JSON system health & readiness check |

---

### Category 2: Public Web Pages (No Authentication Required)
| Endpoint URL | Method | Purpose & Description |
| :--- | :--- | :--- |
| `http://localhost:8000/` | `GET` | Official POLYTECHFEST landing page & event journey |
| `http://localhost:8000/login` | `GET` | Staff authentication portal with password toggle |
| `http://localhost:8000/showcase` | `GET` | Public verified project showcase gallery |
| `http://localhost:8000/projects/{permanent_project_id}` | `GET` | Public project QR scan view (e.g. `/projects/26-PTC-BC-0001`) |
| `http://localhost:8000/verify-certificate/{certificate_number}` | `GET` | Public certificate authenticity verification page |
| `http://localhost:8000/certificates/{certificate_number}/view` | `GET` | Printable digital certificate view (A4 landscape) |
| `http://localhost:8000/favicon.ico` | `GET` | Browser favicon |

---

### Category 3: Authenticated Web UI Dashboards & Workflows
| Endpoint URL | Method | Purpose & Description |
| :--- | :--- | :--- |
| `http://localhost:8000/dashboard` | `GET` | Unified role-based dashboard (dynamically renders for all 8 roles) |
| `http://localhost:8000/admin/master` | `GET` | **SUPER_ADMIN Exclusive:** Statewide Master Configuration console |
| `http://localhost:8000/projects/create` | `GET` | HoS project proposal nomination wizard |
| `http://localhost:8000/dashboard/projects/{project_id}` | `GET` | Detailed project management, team roster & milestone view |
| `http://localhost:8000/dashboard/validator/projects/{project_id}` | `GET` | **VALIDATOR Workstation:** Abstract review, version diffing, SLA timer & review lock |
| `http://localhost:8000/dashboard/evaluations/{assignment_id}` | `GET` | Jury 110-mark live evaluation scoring pad |
| `http://localhost:8000/dashboard/events/{event_id}/results` | `GET` | Event standings, rankings & award ceremony hub |
| `http://localhost:8000/dashboard/certificates` | `GET` | Digital certificate issuance & revocation console |
| `http://localhost:8000/dashboard/reports` | `GET` | Analytical reporting & Excel/PDF download center |
| `http://localhost:8000/auth/logout` | `POST` | Web UI session logout redirect |

---

### Category 4: Authentication API Endpoints
| Endpoint URL | Method | Purpose & Description |
| :--- | :--- | :--- |
| `http://localhost:8000/api/auth/login` | `POST` | Authenticate user & issue JWT bearer token / cookie |
| `http://localhost:8000/api/auth/logout` | `POST` | Invalidate authenticated session |
| `http://localhost:8000/api/auth/me` | `GET` | Retrieve authenticated user profile & permissions |

---

### Category 5: Validator Role & Workflow API Endpoints (Step 1 & Step 3)
| Endpoint URL | Method | Purpose & Description |
| :--- | :--- | :--- |
| `http://localhost:8000/api/validators/my-projects` | `GET` | List projects currently assigned to logged-in validator |
| `http://localhost:8000/api/validators/projects/{project_id}` | `GET` | Fetch detailed project review payload and team details |
| `http://localhost:8000/api/validators/projects/{project_id}/assignment-history` | `GET` | View full assignment audit history and reassignments |
| `http://localhost:8000/api/validators/projects/{project_id}/claim` | `POST` | Claim 30-minute review lock to prevent concurrent validator collision |
| `http://localhost:8000/api/validators/projects/{project_id}/renew-lock` | `POST` | Extend active review lock duration |
| `http://localhost:8000/api/validators/projects/{project_id}/release-lock` | `POST` | Explicitly release project review lock back to queue |
| `http://localhost:8000/api/validators/projects/{project_id}/review` | `POST` | Submit validation decision (Approve for Development / Return for Revision) |
| `http://localhost:8000/api/validators/projects/{project_id}/versions` | `GET` | List submission version snapshots (Step 3 immutable versioning) |
| `http://localhost:8000/api/validators/projects/{project_id}/versions/{version_number}` | `GET` | Inspect payload of a specific historical submission version |
| `http://localhost:8000/api/validators/projects/{project_id}/history` | `GET` | Fetch chronological validation cycle history with remarks |
| `http://localhost:8000/api/validators/sla-metrics` | `GET` | Fetch validation queue aging metrics (Fresh <24h, Attention 24-48h, Overdue >48h) |
| `http://localhost:8000/api/validators/admin/workload` | `GET` | Admin view of all validator workloads and assigned queues |
| `http://localhost:8000/api/validators/admin/unassigned-projects` | `GET` | Admin list of projects pending validator assignment |
| `http://localhost:8000/api/validators/admin/assign` | `POST` | Admin manual assignment or reassignment of validator to project |
| `http://localhost:8000/api/validators/admin/{user_id}/zones` | `PUT` | Admin update validator geographic zone allocations |

---

### Category 6: Project Proposal & Lifecycle API Endpoints
| Endpoint URL | Method | Purpose & Description |
| :--- | :--- | :--- |
| `http://localhost:8000/api/projects` | `GET` | List scoped projects for user role |
| `http://localhost:8000/api/projects` | `POST` | Create new project proposal nomination (HoS only) |
| `http://localhost:8000/api/projects/{project_id}` | `GET` | Fetch single project detail payload |
| `http://localhost:8000/api/projects/{project_id}` | `PUT` | Update project draft proposal (HoS only, prior to approval) |
| `http://localhost:8000/api/projects/{project_id}/submit` | `POST` | Submit proposal for review / validation gate |
| `http://localhost:8000/api/projects/{project_id}/principal-review` | `POST` | Principal review proposal |
| `http://localhost:8000/api/projects/{project_id}/progress` | `POST` | Post milestone progress update with photo/video attachment |
| `http://localhost:8000/api/projects/{project_id}/progress` | `GET` | Fetch project chronological milestone update history |
| `http://localhost:8000/api/projects/{project_id}/progress/{update_id}/attachment` | `GET` | Download private progress attachment |
| `http://localhost:8000/api/projects/{project_id}/substitute-member` | `POST` | Emergency student member substitution (Step 7 audited substitution) |
| `http://localhost:8000/api/projects/{project_id}/duplicate-check` | `GET` | Check similarity and prevent duplicate project titles/abstracts |
| `http://localhost:8000/api/projects/dispatch-overdue-reminders` | `POST` | Trigger background dispatch of overdue progress reminders |
| `http://localhost:8000/api/projects/dashboard/metrics` | `GET` | KPI summary statistics for user dashboard |
| `http://localhost:8000/api/showcase` | `GET` | Filtered public showcase project list |
| `http://localhost:8000/api/public/projects/{permanent_project_id}` | `GET` | Public privacy-filtered project API |

---

### Category 7: Competition Events & Zonal Operations API Endpoints
| Endpoint URL | Method | Purpose & Description |
| :--- | :--- | :--- |
| `http://localhost:8000/api/events/eligibility/{project_id}` | `GET` | Validate project eligibility for zonal event registration |
| `http://localhost:8000/api/events/register` | `POST` | Register eligible project for zonal meet |
| `http://localhost:8000/api/events/registrations` | `GET` | List event registrations for assigned zone |
| `http://localhost:8000/api/events/registrations/{registration_id}` | `GET` | Get registration detail & stall allocation |
| `http://localhost:8000/api/events/registrations/{registration_id}/check-in` | `POST` | Mark team attendance & assign venue stall (Zonal Principal) |
| `http://localhost:8000/api/events/registrations/{registration_id}/attachments/{attachment_type}` | `GET` | Download nomination letter or presentation deck |

---

### Category 8: Jury Evaluations & Scoring API Endpoints
| Endpoint URL | Method | Purpose & Description |
| :--- | :--- | :--- |
| `http://localhost:8000/api/evaluations/assignments` | `GET` | List jury evaluation assignments |
| `http://localhost:8000/api/evaluations/assignments` | `POST` | Assign jury member to project |
| `http://localhost:8000/api/evaluations/assignments/bulk` | `POST` | Bulk jury assignment |
| `http://localhost:8000/api/evaluations/jury-zones` | `GET` | List jury zone assignments |
| `http://localhost:8000/api/evaluations/jury-zones` | `POST` | Allocate jury member to administrative zone |
| `http://localhost:8000/api/evaluations/jury-zones/{mapping_id}` | `DELETE` | Remove jury zone allocation |
| `http://localhost:8000/api/evaluations/{assignment_id}` | `GET` | Fetch evaluation sheet and criteria rubric |
| `http://localhost:8000/api/evaluations/{evaluation_id}/draft` | `POST` | Save draft evaluation scores |
| `http://localhost:8000/api/evaluations/{evaluation_id}/submit` | `POST` | Submit locked 110-mark evaluation with digital signature |
| `http://localhost:8000/api/evaluations/events/{event_id}/calculate-rankings` | `POST` | Compute rankings with standardized tie-breakers |
| `http://localhost:8000/api/evaluations/events/{event_id}/results` | `GET` | Retrieve official ranked standings |
| `http://localhost:8000/api/evaluations/events/{event_id}/publish` | `POST` | Publish event results publicly |
| `http://localhost:8000/api/evaluations/awards` | `POST` | Concur state award / trophy title |
| `http://localhost:8000/api/evaluations/corrections` | `POST` | Submit audited score correction request |
| `http://localhost:8000/api/evaluations/state-qualification` | `POST` | Qualify top zonal project for State Grand Finale |
| `http://localhost:8000/api/evaluations/state-registration` | `POST` | Register qualified project for State Grand Finale |
| `http://localhost:8000/api/evaluations/state-registration/auto-pipeline` | `POST` | Automated batch registration pipeline for State Finalists |
| `http://localhost:8000/api/evaluations/state-registration/eligibility/{project_id}/{event_id}` | `GET` | Check state registration eligibility status |

---

### Category 9: Digital Certificates & Verification API Endpoints
| Endpoint URL | Method | Purpose & Description |
| :--- | :--- | :--- |
| `http://localhost:8000/api/certificates` | `GET` | List issued digital certificates |
| `http://localhost:8000/api/certificates/issue` | `POST` | Issue individual certificate & generate cryptographic QR code |
| `http://localhost:8000/api/certificates/bulk-issue` | `POST` | Bulk issue certificates for entire project team |
| `http://localhost:8000/api/certificates/verify/{certificate_number}` | `GET` | Cryptographic certificate verification API |
| `http://localhost:8000/api/certificates/{certificate_number}` | `GET` | Get full certificate metadata (Admin only) |
| `http://localhost:8000/api/certificates/{certificate_id}/revoke` | `POST` | Revoke certificate with immutable audit reason |

---

### Category 10: Analytical Reporting & Exports API Endpoints
| Endpoint URL | Method | Purpose & Description |
| :--- | :--- | :--- |
| `http://localhost:8000/api/reports/statewide` | `GET` | Live statewide analytical summary |
| `http://localhost:8000/api/reports/zonal/{zone_id}` | `GET` | Zonal exhibition center analytics |
| `http://localhost:8000/api/reports/institutional/{institution_id}` | `GET` | College-level participation report |
| `http://localhost:8000/api/reports/export/excel/statewide` | `GET` | Download statewide summary spreadsheet (`.xlsx`) |
| `http://localhost:8000/api/reports/export/excel/zonal/{zone_id}` | `GET` | Download zonal performance spreadsheet (`.xlsx`) |
| `http://localhost:8000/api/reports/export/excel/institutional/{institution_id}` | `GET` | Download institutional report (`.xlsx`) |
| `http://localhost:8000/api/reports/export/excel/master-roster/{event_id}` | `GET` | Download event master roster spreadsheet (`.xlsx`) |
| `http://localhost:8000/api/reports/export/excel/jury-scoring/{event_id}` | `GET` | Download event jury scoring sheet (`.xlsx`) |
| `http://localhost:8000/api/reports/export/excel/ranked-results/{event_id}` | `GET` | Download official ranked results (`.xlsx`) |
| `http://localhost:8000/api/reports/export/pdf/statewide` | `GET` | Download statewide executive summary report (`.pdf`) |
| `http://localhost:8000/api/reports/export/pdf/zonal/{zone_id}` | `GET` | Download zonal performance summary report (`.pdf`) |
| `http://localhost:8000/api/reports/export/pdf/institutional/{institution_id}` | `GET` | Download institutional summary report (`.pdf`) |
| `http://localhost:8000/api/reports/export/pdf/state-finale-manifest` | `GET` | Download official State Grand Finale Manifest (`.pdf`) |
| `http://localhost:8000/api/reports/export/pdf/zonal-ledger/{event_id}` | `GET` | Download official Zonal Evaluation Ledger (`.pdf`) |

---

### Category 11: Master Admin Configuration API Endpoints (SUPER_ADMIN Only)
| Endpoint URL | Method | Purpose & Description |
| :--- | :--- | :--- |
| `http://localhost:8000/api/admin/editions` | `GET`, `POST` | List and create competition editions / seasons |
| `http://localhost:8000/api/admin/editions/{edition_id}` | `PUT` | Update edition name and operational dates |
| `http://localhost:8000/api/admin/editions/{edition_id}/activate` | `POST` | Set active competition edition (enforces single active edition) |
| `http://localhost:8000/api/admin/editions/{edition_id}/archive` | `POST` | Soft-archive historical competition edition |
| `http://localhost:8000/api/admin/editions/{edition_id}/restore` | `POST` | Restore archived competition edition |
| `http://localhost:8000/api/admin/zones` | `GET`, `POST` | Manage 6 administrative zones |
| `http://localhost:8000/api/admin/zones/{zone_id}` | `PUT` | Update administrative zone details and hosting polytechnic |
| `http://localhost:8000/api/admin/districts` | `GET`, `POST` | Manage 26 Andhra Pradesh district-to-zone mappings |
| `http://localhost:8000/api/admin/districts/{district_id}` | `PUT` | Reassign district to a different administrative zone |
| `http://localhost:8000/api/admin/institutions` | `GET`, `POST` | Manage polytechnic college directory |
| `http://localhost:8000/api/admin/institutions/{institution_id}` | `PUT` | Update institution details, principal, contact email & phone |
| `http://localhost:8000/api/admin/departments` | `GET`, `POST` | Manage academic departments directory |
| `http://localhost:8000/api/admin/departments/{department_id}` | `PUT` | Update academic department code and name |
| `http://localhost:8000/api/admin/users` | `GET`, `POST` | Staff user account provisioning (SUPER_ADMIN creates ADMIN accounts) |
| `http://localhost:8000/api/admin/users/bulk-csv` | `POST` | Bulk user onboarding via CSV file upload |
| `http://localhost:8000/api/admin/users/csv-template` | `GET` | Download standard bulk user onboarding CSV template |
| `http://localhost:8000/api/admin/users/{user_id}/status` | `PATCH` | Suspend or activate staff user account |
| `http://localhost:8000/api/admin/users/{user_id}/reset-password` | `POST` | Reset staff user password |
| `http://localhost:8000/api/admin/score-corrections` | `GET` | List submitted score correction requests for Super Admin review |
| `http://localhost:8000/api/admin/score-corrections/{request_id}/approve` | `POST` | Approve score correction with immutable audit trail |
| `http://localhost:8000/api/admin/score-corrections/{request_id}/reject` | `POST` | Reject score correction request with reason |
| `http://localhost:8000/api/admin/audit-logs` | `GET` | Master platform audit trail log inspection viewer |
| `http://localhost:8000/api/admin/events` | `GET`, `POST` | Schedule competition events |
| `http://localhost:8000/api/admin/rubric` | `GET` | View 110-point standardized rubric criteria definitions |

---

### Category 12: Notification Tracking & Delivery API Endpoints
| Endpoint URL | Method | Purpose & Description |
| :--- | :--- | :--- |
| `http://localhost:8000/api/notifications` | `GET` | List scoped notification delivery logs |
| `http://localhost:8000/api/notifications/{notification_id}/retry` | `POST` | Retry failed notification transmission |
| `http://localhost:8000/api/notifications/retry-batch` | `POST` | Batch retry all pending/failed notifications |
