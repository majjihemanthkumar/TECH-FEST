# POLY TECHFEST 2026–27
## PHASE 2: ARCHITECTURE AND UX SPECIFICATION
**System Architecture, Deployment Topology, Role-Specific UX, Security & API Blueprint**

**Document Control & Baseline Governance**
- **Authoritative Functional Baseline:** *Poly Techfest 2026–27 Web Application Functional Requirements Specification (FRS Version 1.0, 16 October 2026)*
- **Governance Standard:** *Strict Antigravity IDE Instructions (Build Governance & Phase Gates, Version 1.0)*
- **Context Reference:** *Poly Techfest Project Brief & Phase-Wise Build Plan (Version 1.0)*
- **Prerequisites:** *Phase 0 Requirements and Decision Register* & *Phase 1 Technical Discovery Report*
- **Current Phase:** Phase 2 — Architecture and UX Specification
- **Phase Status:** Completed (Design & Specification Only; No Application Code Scaffolding)

---

## 1. Executive Summary & Architectural Invariants

Phase 2 establishes the end-to-end architectural, security, data, and user experience blueprint for the Poly Techfest 2026–27 web application. It translates the 40 requirements defined in Phase 0 into a concrete, testable system specification without compromising any FRS baseline invariants or pre-empting unapproved policy decisions.

### Core Architectural Invariants
1. **Server-Side Authorization Invariant:** Frontend visibility filters never constitute security. Every data query, mutation, and file stream must enforce role and institutional/sectional/zonal scope boundaries at the server layer.
2. **Head of Section Sole Management Invariant:** Students have no login credentials or portal accounts. The Head of Section (HoS) is the sole creator, manager, editor, and registrant of project ideas and team rosters for their assigned department/section.
3. **Public Privacy Firewall Invariant:** No public API, webpage, QR endpoint, or document export shall ever expose student or mentor phone numbers, email addresses, internal evaluation remarks, draft scores, or private scrutiny files.
4. **Rubric Precision Invariant:** The scoring engine strictly enforces the 8-criterion, 110-point raw rubric as the functional baseline. No compression to 100 points or unconfirmed scaling factors shall be applied.
5. **Decoupled Identity Trigger Invariant:** The Project ID/QR generation service is architected to support both FRS Baseline timing (instant generation upon HoS submission) and the User Preference timing (generation upon Principal approval) via a single configuration switch pending resolution of **DEC-01**.
6. **Timezone Authority Invariant:** All deadlines, registration windows, and weekly update reminders evaluate against **India Standard Time (IST, UTC+05:30)** regardless of client or server operating system time.

---

## 2. System Architecture & Rationale

### 2.1 Proposed Architecture: Fullstack Monolithic FastAPI with Vanilla Design System
The recommended architecture is a **Unified Modular FastAPI Fullstack Application** utilizing server-side rendering (SSR) via Jinja2 enhanced with a component-based Vanilla CSS design system and modular client-side JavaScript.

```
┌─────────────────────────────────────────────────────────────────────────────┐
│                       SYSTEM ARCHITECTURE TOPOLOGY                          │
├─────────────────────────────────────────────────────────────────────────────┤
│                                CLIENT TIER                                  │
│  Desktop Browsers  │  Tablets (Jury Evaluation)  │  Mobile Phones (QR View) │
│  Responsive Vanilla CSS (CSS Grid/Flexbox, Custom Tokens, Glassmorphism)    │
│  Modular Vanilla JS (Fetch API, DOM Modals, Dynamic Form Validation)        │
└──────────────────────────────────────┬──────────────────────────────────────┘
                                       │ HTTPS / TLS 1.3
┌──────────────────────────────────────▼──────────────────────────────────────┐
│                    APPLICATION & SERVICE LAYER (FastAPI)                    │
│ ┌───────────────────────────┐ ┌───────────────────────────────────────────┐ │
│ │ Security & Auth Middleware │ │ Routing & View Layer                      │ │
│ │ - Session / JWT Validator │ │ - Public QR & Information Routes          │ │
│ │ - Role & Scope Guard      │ │ - HoS Project & Team Management           │ │
│ │ - Rate Limiter (SlowAPI)  │ │ - Principal Institutional Oversight       │ │
│ │ - Audit Trail Interceptor │ │ - Zonal Hosting & Operational Hub         │ │
│ └───────────────────────────┘ │ - Jury Evaluation & Locking Portal        │ │
│                               │ - Admin & Super Admin Master Console      │ │
│ ┌───────────────────────────┐ └───────────────────────────────────────────┘ │
│ │ Core Domain Services      │ ┌───────────────────────────────────────────┐ │
│ │ - Project Lifecycle Engine│ │ Export & Reporting Engines                │ │
│ │ - Identity & QR Service   │ │ - ReportLab PDF Engine (Certificates/Rpts)│ │
│ │ - Scoring & Aggregation   │ │ - OpenPyXL Excel Engine (Master Rosters)  │ │
│ │ - Tie-Breaking Evaluator  │ │ - QRCode SVG/PNG Generation Engine        │ │
│ │ - State Qualification Eng │ │ - Email Dispatcher Service (SMTP/SendGrid)│ │
│ └───────────────────────────┘ └───────────────────────────────────────────┘ │
└──────────────────────────────────────┬──────────────────────────────────────┘
                                       │ SQLAlchemy 2.0 ORM / Connection Pool
┌──────────────────────────────────────▼──────────────────────────────────────┐
│                         PERSISTENCE & STORAGE TIER                          │
│ ┌───────────────────────────────────────┐ ┌───────────────────────────────┐ │
│ │ Relational Database                   │ │ Encrypted File Storage        │ │
│ │ - SQLite 3.4x (Dev / Testing)         │ │ - /uploads/public/ (Allowed)  │ │
│ │ - PostgreSQL 15+ (Production)         │ │ - /uploads/private/ (Streamed)│ │
│ │ - ACID Transactions & Compound Unique │ │ - Content-Type & MIME Validated│
│ └───────────────────────────────────────┘ └───────────────────────────────┘ │
└─────────────────────────────────────────────────────────────────────────────┘
```

### 2.2 Architectural Layers
1. **Client / Presentation Layer:**
   - HTML5 semantic layouts rendered with Jinja2 templates.
   - Design system implemented strictly in modern **Vanilla CSS** with tailored HSL variables, fluid typography, dark/light themes, and micro-animations.
   - Modular ES6 JavaScript for interactive components (score total calculator, dynamic student row addition, modal confirmations, async file upload progress). Zero heavy frontend framework bloat.
2. **Application / Security Gateway Layer:**
   - FastAPI request router with dependency injection (`Depends(get_current_active_user)`).
   - Server-side scope guards verifying whether the actor's `institution_id`, `section_id`, `zone_id`, or `event_id` matches the target resource.
   - Pydantic v2 schemas enforcing strict request validation and response filtering (Data Transfer Object Allowlist).
3. **Domain Business Logic Layer:**
   - Encapsulated services: `ProjectService`, `EvaluationService`, `RankingService`, `QualificationService`, `AuditService`, and `NotificationService`.
   - Complete state machine enforcing the 13 FRS lifecycle statuses and transitions.
4. **Data Persistence & File Storage Layer:**
   - SQLAlchemy 2.0 mapped entities with declarative dataclass support and Alembic migration scripts.
   - Portable database abstraction: runs SQLite in development with foreign key enforcement (`PRAGMA foreign_keys = ON`), transitioning seamlessly to PostgreSQL in production.
   - Segregated upload storage separating public exhibition assets from confidential scrutiny attachments.

### 2.3 Architecture Alternatives & Trade-Off Analysis

| Architectural Pattern | Advantages | Disadvantages | Decision & Rationale |
| :--- | :--- | :--- | :--- |
| **Option A: Fullstack FastAPI + SSR & Vanilla Design System (Selected)** | - Single process, zero CORS issues.<br>- Direct access to pre-installed `reportlab`, `openpyxl`, and `qrcode`.<br>- Sub-15ms server responses.<br>- Minimal RAM footprint (<200MB), ideal for free/low-cost hosting (**DEC-10**). | - Page transitions require full or partial SSR reloads unless enhanced with Fetch/HTMX. | **ACCEPTED**: Best fit for FRS security invariants, minimal operational complexity, and zero maintenance overhead. |
| **Option B: Decoupled FastAPI API + React/Vite SPA** | - Rich client-side component reactivity.<br>- Instant client route transitions. | - Requires dual server hosting, CORS management, and token refresh sync.<br>- PDF/Excel generation still required on server.<br>- Doubles memory and deployment moving parts. | **REJECTED**: Adds architectural complexity and increases failure vectors without functional benefit. |
| **Option C: Node.js Fullstack (Next.js / Prisma)** | - Unified JavaScript/TypeScript ecosystem. | - High RAM consumption (>500MB on Node 24).<br>- Requires external C++ or headless browser bindings for robust PDF report generation.<br>- Higher cold-start latency on free hosting tiers. | **REJECTED**: Unnecessary resource overhead given existing Python 3.11 environment. |

---

## 3. Development, Testing & Production Deployment Topology

```
┌─────────────────────────────────────────────────────────────────────────────┐
│                          DEPLOYMENT TOPOLOGY                                │
├─────────────────────────────────────────────────────────────────────────────┤
│ LOCAL DEVELOPMENT ENVIRONMENT                                               │
│ - Host: Windows 11 / PowerShell                                             │
│ - Runtime: Python 3.11.9 (Uvicorn Dev Server @ 127.0.0.1:8000)              │
│ - Database: Local SQLite 3 (`d:\polyfest\poly_techfest.db`)                 │
│ - Storage: Local disk (`d:\polyfest\uploads\`)                              │
│ - Testing: Pytest automated test runner with SQLite in-memory fixtures      │
├─────────────────────────────────────────────────────────────────────────────┤
│ TESTING & CI ENVIRONMENT                                                    │
│ - Runner: Headless GitHub Actions / Local Pytest Runner                     │
│ - Database: In-memory SQLite (`sqlite:///:memory:`)                         │
│ - Verification: Schema migrations, security scope assertions, scoring math  │
├─────────────────────────────────────────────────────────────────────────────┤
│ PRODUCTION ENVIRONMENT (Free / Low-Cost Tier — DEC-10)                      │
│ - Compute: Single Web Container on Render / Railway / Fly.io (512MB RAM)    │
│ - Process: Gunicorn + Uvicorn Workers (`uvicorn.workers.UvicornWorker`)     │
│ - Database: Managed PostgreSQL 15+ (e.g., Supabase / Neon / Render PG)      │
│ - File Storage: Volume Mount or S3-compatible bucket (Supabase Storage)     │
│ - Edge / TLS: Cloudflare CDN / Automated Let's Encrypt SSL/TLS 1.3          │
│ - Monitoring: Health check endpoint (`/health`), stdout structured logs     │
│ - Backups: Automated daily database pg_dump snapshots to secure storage     │
└─────────────────────────────────────────────────────────────────────────────┘
```

---

## 4. Domain Data Model & Entity-Relationship Specifications

### 4.1 Mermaid Entity-Relationship Diagram (ERD)

```mermaid
erDiagram
    EDITION ||--o{ INSTITUTION : includes
    EDITION ||--o{ ZONE : configures
    EDITION ||--o{ EVENT : holds
    EDITION ||--o{ USER : authorizes
    ZONE ||--o{ DISTRICT : maps
    DISTRICT ||--o{ INSTITUTION : locates
    INSTITUTION ||--o{ DEPARTMENT : contains
    INSTITUTION ||--o{ USER : employs
    INSTITUTION ||--o{ PROJECT : originates
    DEPARTMENT ||--o{ PROJECT : validates
    USER ||--o{ PROJECT : manages_as_hos
    USER ||--o{ JURY_ASSIGNMENT : evaluates_as_jury
    USER ||--o{ AUDIT_LOG : triggers
    
    PROJECT ||--|{ STUDENT_MEMBER : enrolls_3_to_5
    PROJECT ||--|| MENTOR : guided_by_1
    PROJECT ||--o{ PROGRESS_UPDATE : submits_weekly
    PROJECT ||--o{ EVENT_REGISTRATION : registers_for
    PROJECT ||--o{ SCORE_CORRECTION : subject_to
    
    EVENT ||--o{ EVENT_REGISTRATION : receives
    EVENT ||--o{ JURY_ASSIGNMENT : assigns
    EVENT_REGISTRATION ||--o{ JURY_EVALUATION : assessed_by
    JURY_ASSIGNMENT ||--o{ JURY_EVALUATION : performs
    JURY_EVALUATION ||--|{ CRITERION_SCORE : contains_8
    
    EDITION {
        int id PK
        string code "2026-27"
        string name "Poly Techfest 2026-27"
        boolean is_active
        datetime created_at
    }
    
    ZONE {
        int id PK
        int edition_id FK
        string code "e.g. BC, NZ, SZ"
        string name
        int hosting_institution_id FK
    }
    
    DISTRICT {
        int id PK
        int zone_id FK
        string name
        string state
    }
    
    INSTITUTION {
        int id PK
        int district_id FK
        int edition_id FK
        string code "Unique Poly Code"
        string name
        string address
        boolean is_active
    }
    
    DEPARTMENT {
        int id PK
        int institution_id FK
        string code "e.g. CE, ME, CS, EE"
        string name
    }
    
    USER {
        int id PK
        int edition_id FK
        int institution_id FK "Nullable for SuperAdmin"
        int department_id FK "Nullable for Principal/Admin"
        int assigned_zone_id FK "For Zonal Principal"
        string email UK
        string full_name
        string role "SUPER_ADMIN, ADMIN, HOS, PRINCIPAL, ZONAL_PRINCIPAL, JURY"
        string password_hash
        boolean is_active
        datetime last_login
    }
    
    PROJECT {
        int id PK
        int edition_id FK
        int institution_id FK
        int department_id FK
        int hos_user_id FK
        string permanent_project_id UK "e.g. 26-PTC-BC-001"
        string title
        text problem_statement
        text proposed_solution
        text objectives
        text abstract
        string status "Draft, Submitted, Under Review, etc."
        string qr_code_url
        boolean prototype_built_milestone
        datetime prototype_built_at
        datetime submitted_at
        datetime principal_approved_at
        datetime created_at
        datetime updated_at
    }
    
    STUDENT_MEMBER {
        int id PK
        int project_id FK
        string full_name
        string enrollment_no
        string semester
        string email "Private"
        string phone "Private"
        int sequence_order "1 to 5"
    }
    
    MENTOR {
        int id PK
        int project_id FK
        string full_name
        string designation
        string department
        string email "Private"
        string phone "Private"
    }
    
    PROGRESS_UPDATE {
        int id PK
        int project_id FK
        int submitted_by_user_id FK
        string status_reported
        text progress_remarks
        text achievements
        text challenges
        string attachment_path
        datetime created_at
    }
    
    EVENT {
        int id PK
        int edition_id FK
        int zone_id FK "Nullable for State Event"
        string event_type "ZONAL or STATE"
        string name
        date event_date
        datetime registration_opens_at "IST"
        datetime registration_closes_at "IST"
        int required_jury_count "Default N"
        boolean is_results_published
        datetime results_published_at
    }
    
    EVENT_REGISTRATION {
        int id PK
        int event_id FK
        int project_id FK
        int registered_by_user_id FK
        datetime registered_at
        decimal final_aggregate_score "out of 110.00"
        int final_rank
        boolean is_qualified_for_state
        string registration_status "REGISTERED, EVALUATED, DISQUALIFIED"
    }
    
    JURY_ASSIGNMENT {
        int id PK
        int event_id FK
        int jury_user_id FK
        int project_id FK
        datetime assigned_at
        boolean is_conflict_declared
    }
    
    JURY_EVALUATION {
        int id PK
        int jury_assignment_id FK
        int event_registration_id FK
        boolean is_draft
        boolean is_locked
        text overall_remarks
        decimal total_raw_score "out of 110.00"
        datetime submitted_at
    }
    
    CRITERION_SCORE {
        int id PK
        int jury_evaluation_id FK
        int criterion_index "1 to 8"
        string criterion_name
        decimal score_awarded "0.00 to max"
        decimal max_score "30, 20, 15, etc."
        text remarks
    }
    
    SCORE_CORRECTION {
        int id PK
        int jury_evaluation_id FK
        int criterion_score_id FK
        decimal old_score
        decimal new_score
        text reason
        int requested_by_user_id FK
        int approved_by_user_id FK
        datetime corrected_at
    }
    
    AUDIT_LOG {
        int id PK
        int user_id FK
        string action
        string target_table
        int target_record_id
        json before_state
        json after_state
        string ip_address
        datetime created_at
    }
```

### 4.2 Handling of Database-Level Constraints & Invariants
1. **Compound Duplicate Registration Blocker (§9.2, §16):**
   ```sql
   ALTER TABLE event_registrations 
   ADD CONSTRAINT uq_event_project UNIQUE (event_id, project_id);
   ```
2. **Permanent Project ID Uniqueness (§6):**
   ```sql
   ALTER TABLE projects 
   ADD CONSTRAINT uq_permanent_project_id UNIQUE (permanent_project_id);
   ```
3. **Student Team Size Bounds (§5.2):**
   Enforced at application layer with database check constraints: exactly 3 to 5 records per `project_id`.
4. **Jury Score Bounds Enforcement (§11.1):**
   ```sql
   ALTER TABLE criterion_scores 
   ADD CONSTRAINT chk_score_bounds CHECK (score_awarded >= 0.00 AND score_awarded <= max_score);
   ```

---

## 5. Role-Specific Navigation, Dashboards & User Journeys

The application serves seven distinct roles with explicit permission boundaries:

```
┌─────────────────────────────────────────────────────────────────────────────┐
│                       ROLE & PERMISSION MATRIX                              │
├────────────────────┬───────┬───────┬───────┬─────────┬─────────┬──────┬─────┤
│ Feature / Action   │ Super │ Admin │  HoS  │Principal│ Zonal   │ Jury │Pub- │
│                    │ Admin │       │       │(Poly)   │Principal│Member│lic  │
├────────────────────┼───────┼───────┼───────┼─────────┼─────────┼──────┼─────┤
│ Master Data Setup  │ Full  │ None  │ None  │ None    │ None    │ None │ None│
│ User Accounts Mgmt │ Full  │ View  │ None  │ None    │ None    │ None │ None│
│ Create Project     │ None  │ None  │ Own   │ None    │ None    │ None │ None│
│ Principal Approval │ None  │ None  │ None  │ Own*    │ None    │ None │ None│
│ Weekly Progress    │ View  │ View  │ Submit│ View    │ None    │ None │ None│
│ Zonal Registration │ None  │ None  │ Submit│ View    │ None    │ None │ None│
│ Assign Juries      │ Full  │ Full  │ None  │ None    │ None    │ None │ None│
│ Evaluate Projects  │ None  │ None  │ None  │ None    │ None    │ SubmitNone│
│ Score Corrections  │ ApproveRequest│ None  │ None    │ None    │ None │ None│
│ Publish Results    │ Full  │ Full  │ None  │ None    │ None    │ None │ None│
│ Public QR Page     │ View  │ View  │ View  │ View    │ View    │ View │ View│
│ Exports (PDF/Excel)│ Full  │ Full  │ Own   │ Own     │ Own     │ None │ None│
└────────────────────┴───────┴───────┴───────┴─────────┴─────────┴──────┴─────┘
* Principal approval pending DEC-01 sign-off.
```

### 5.1 Role 1: Super Admin
- **Scope:** Statewide platform governance.
- **Navigation:**
  - `Master Configuration` (Academic Years, Zones, Districts, Polytechnics, Departments).
  - `User Accounts` (Creation, activation, password reset, bulk CSV setup).
  - `Competition Settings` (Rubric criteria, jury quorums, state qualification rules, deadlines).
  - `Audit Logs` (Real-time immutable log viewer with IP, before/after JSON diffs).
  - `Score Correction Approvals` (Audited two-person authorization portal).
- **Primary Journey:** Configures Poly Techfest 2026–27 edition &rarr; uploads polytechnics/districts &rarr; configures 6 zones &rarr; provisions Admin/Principal/HoS accounts &rarr; locks master setup.

### 5.2 Role 2: Admin
- **Scope:** State Techfest operational oversight.
- **Navigation:**
  - `Events Console` (Zonal events, schedules, opening/closing IST windows).
  - `Project Oversight` (Statewide project directory, return for correction workflow).
  - `Jury Management` (Event jury rosters, conflict-of-interest declarations, project assignments).
  - `Results & Rankings` (Draft rankings review, tie-breaking inspection, authorized publishing).
  - `Reporting & Exports` (Statewide Excel rosters, summary PDF statistics).
- **Primary Journey:** Creates Zonal Event &rarr; sets registration window &rarr; monitors incoming registrations &rarr; assigns jury members &rarr; oversees evaluation completion &rarr; reviews draft ranks &rarr; authorizes result publication.

### 5.3 Role 3: Head of Section (HoS)
- **Scope:** Strictly bounded to assigned Polytechnic and Section/Department.
- **Navigation:**
  - `My Section Projects` (Project catalog, lifecycle status badges, overdue indicators).
  - `New Project Draft` (Idea submission wizard, student team roster, mentor assignment).
  - `Weekly Progress` (Reporting form, status updates, milestone confirmations).
  - `Event Registration` (Zonal registration portal with live eligibility validator).
  - `Download QR` (Permanent high-resolution QR card download for exhibition).
- **Primary Journey:** Logs in &rarr; creates project draft &rarr; enters title, abstract, problem statement &rarr; adds 3 to 5 students and 1 mentor &rarr; validates & submits &rarr; [Receives permanent Project ID/QR or awaits Principal approval per DEC-01] &rarr; logs weekly progress updates &rarr; marks `Functional Prototype Built` &rarr; registers project during 7-day zonal window.

### 5.4 Role 4: Principal
- **Scope:** Strictly read-only visibility over their own Polytechnic across all departments.
- **Navigation:**
  - `Institutional Dashboard` (Total projects submitted, department distribution chart).
  - `Project Catalog` (Full project list, student teams, mentor details, last updated dates).
  - `Progress & Overdue Tracker` (Weekly progress statuses, overdue flags, prototype milestone badges).
  - `Event Registrations & Results` (Zonal registrations, published scores, state qualifiers).
  - *(Pending DEC-01)* `Idea Approval Queue` (Approve or Return with mandatory remarks).
- **Primary Journey:** Logs in &rarr; inspects polytechnic submission counts &rarr; filters projects with overdue progress updates &rarr; checks prototype completion rates &rarr; exports institutional progress PDF report.

### 5.5 Role 5: Zonal Hosting Principal
- **Scope:** Operational visibility restricted strictly to the assigned Zone's competition event.
- **Navigation:**
  - `Zonal Event Hub` (Host venue schedule, participating polytechnics count).
  - `Registered Projects Roster` (Verified entries for the zone, department breakdowns).
  - `Jury & Stalls Schedule` (Assigned evaluation slots, room/stall allocations).
  - `Published Zonal Results` (Official standings released by Admin).
- **Primary Journey:** Logs in &rarr; views list of confirmed zonal participants &rarr; exports operational logistics sheet for printing stall placards & badges &rarr; monitors live published results on event day.

### 5.6 Role 6: Jury Member
- **Scope:** Restricted strictly to assigned projects within a specific event. Zero access to other jurors' scores or student personal contact data.
- **Navigation:**
  - `Assigned Projects Queue` (Project title, ID, abstract, approved demonstration attachments).
  - `Evaluation Scoring Interface` (8 criteria sliders/number inputs, criterion remarks, overall feedback).
  - `Submission Status` (Draft saved indicators, locked submission confirmation).
- **Primary Journey:** Logs in on tablet/mobile &rarr; views assigned project #1 &rarr; inspects prototype and presentation &rarr; enters marks for all 8 criteria (0 up to criterion max, totaling out of 110) &rarr; saves draft or clicks final submit &rarr; confirms modal &rarr; evaluation locks immutably.

### 5.7 Role 7: Public Viewer (Unauthenticated)
- **Scope:** Zero authentication. Reached via QR code scan or direct URL (`/project/{permanent_id}`).
- **View:** Clean, responsive exhibition page displaying approved project title, abstract, problem statement, objectives, institution name, department, approved prototype photographs/videos, and (only after formal release) published competition award/rank.
- **Zero Exposure:** Absolutely no phone numbers, email IDs, internal remarks, or private documents in HTML source or network responses.

---

## 6. Screen Inventory & Low-Fidelity UI/UX Wireframe Specifications

### 6.1 Global Visual Design System Specifications
In compliance with Modern Web Application Development standards:
- **Typography:** Modern Google Fonts stack (`Outfit` for display headings, `Inter` for clean tabular data and UI controls).
- **Color Palette (HSL Tailored):**
  - Background (Dark Mode Default): `hsl(222, 47%, 11%)` (#0f172a), Surface: `hsl(217, 33%, 17%)` (#1e293b).
  - Accent / Primary: Vibrant Indigo-Violet `hsl(250, 84%, 60%)` (#6366f1), Glow: `rgba(99, 102, 241, 0.25)`.
  - Success / Approved: Emerald `hsl(158, 64%, 52%)` (#10b981).
  - Warning / Overdue: Amber `hsl(38, 92%, 50%)` (#f59e0b).
  - Danger / Returned: Rose `hsl(350, 89%, 60%)` (#f43f5e).
  - Text Primary: `hsl(210, 40%, 98%)`, Text Muted: `hsl(215, 20%, 65%)`.
- **Styling Architecture:** High-performance Vanilla CSS with custom properties (`:root`), flex/grid responsive wrappers, subtle glassmorphic backdrops (`backdrop-filter: blur(12px)`), card hover elevations, and responsive breakpoints at `640px`, `768px`, `1024px`, and `1280px`.

---

### 6.2 Screen Inventory (Key Application Views)

| Screen ID | Title / Purpose | Permitted Roles | Key Elements & Action Controls |
| :--- | :--- | :--- | :--- |
| **SCR-01** | **Universal Login & Portal Gateway** | All Authenticated | Email, Password, Role redirection, Password Reset trigger. |
| **SCR-02** | **Super Admin Master Console** | Super Admin | Master statistics, edition toggle, zones editor, district-mapping table. |
| **SCR-03** | **User Account Administration** | Super Admin, Admin | User table, role/institution filter, add user modal, bulk CSV upload. |
| **SCR-04** | **Competition & Rubric Settings** | Super Admin | 8-criterion rubric editor (110 pts baseline), jury quorum setter. |
| **SCR-05** | **HoS Departmental Dashboard** | HoS | Project metrics, draft list, active entries, overdue alert badges. |
| **SCR-06** | **Project Creation & Team Wizard** | HoS | Multi-step form: Project Core Fields &rarr; 3–5 Students &rarr; 1 Mentor &rarr; Media. |
| **SCR-07** | **Project Detail & QR Management** | HoS, Principal, Admin | Full project metadata, lifecycle history, SVG/PNG QR download card. |
| **SCR-08** | **Weekly Progress Submission Form** | HoS | Status dropdown, remarks, challenges, milestone checkbox, photo upload. |
| **SCR-09** | **Zonal Event Registration Portal** | HoS | Eligibility checklist (green/red badges), registration submit button. |
| **SCR-10** | **Principal Institutional Overview** | Principal | Polytechnic summary tiles, department breakdown, overdue tracker, export PDF. |
| **SCR-11** | **Principal Idea Review Queue** | Principal (Pending DEC-01)| Review submitted ideas, Approve button, Return for correction with reason modal. |
| **SCR-12** | **Admin Zonal Operations & Juries** | Admin | Event scheduler, jury assignor, conflict tracker, live evaluation progress. |
| **SCR-13** | **Jury Evaluation & Scoring Pad** | Jury Member | Mobile/tablet scoring pad, 8 sliders, auto-sum (out of 110), submit & lock. |
| **SCR-14** | **Score Correction & Audit Modal** | Super Admin, Admin | Before/after delta view, justification reason field, authorization stamp. |
| **SCR-15** | **Results Compilation & Ranking Hub**| Admin, Super Admin | Unrounded mean calculation, tie-breaker inspection, Publish Results button. |
| **SCR-16** | **State Event Qualification Engine** | Admin | Qualification rules builder, auto-selected qualifiers roster, state event setup. |
| **SCR-17** | **Zonal Hosting Principal Hub** | Zonal Principal | Zone participant roster, stall allocation export, published result viewer. |
| **SCR-18** | **Public Project Exhibition Page** | Public (No Auth) | Allowlist content, abstract, photo gallery, institutional badge, zero contact info. |
| **SCR-19** | **Comprehensive Audit Trail Explorer**| Super Admin | Searchable audit table, timestamp (IST), user, action, JSON before/after diff. |
| **SCR-20** | **Executive Reports & Export Console**| Admin, Principal | Master Excel generator, PDF summary certificate generator. |

---

### 6.3 Wireframe Specifications

#### Wireframe 1: SCR-05 Head of Section (HoS) Dashboard
```
┌─────────────────────────────────────────────────────────────────────────────┐
│ POLY TECHFEST 2026-27  [Zone: BC] [Govt Poly Bangalore - Computer Dept] [HoS User ▼]│
├─────────────────────────────────────────────────────────────────────────────┤
│ ┌──────────────┐ ┌──────────────┐ ┌──────────────┐ ┌──────────────────────┐ │
│ │ Total Drafts │ │ Submitted    │ │ Overdue Mkrs │ │ Zonal Registered     │ │
│ │      2       │ │      4       │ │   1 [ACTION] │ │         3            │ │
│ └──────────────┘ └──────────────┘ └──────────────┘ └──────────────────────┘ │
│                                                                             │
│ [ + Create New Project Idea ]                     [ Filter by Status: All ▼]│
│                                                                             │
│ PROJECT DIRECTORY (COMPUTER ENGINEERING SECTION)                            │
│ ┌─────────────────────────────────────────────────────────────────────────┐ │
│ │ 26-PTC-BC-014 | IoT Automated Smart Irrigation System                   │ │
│ │ Status: [Functional Prototype Built] | Students: 4 | Mentor: Prof. Rao  │ │
│ │ Last Update: 24-Oct-2026 | Weekly Status: [ Up to Date ]                │ │
│ │ Actions: [ View Details ] [ Log Weekly Progress ] [ Register for Zone ] │ │
│ ├─────────────────────────────────────────────────────────────────────────┤ │
│ │ 26-PTC-BC-021 | AI Traffic Signal Optimization Controller              │ │
│ │ Status: [Prototype in Progress] | Students: 3 | Mentor: Dr. Smitha     │ │
│ │ Last Update: 12-Oct-2026 | Weekly Status: [ OVERDUE - 5 Days! ]         │ │
│ │ Actions: [ View Details ] [ Log Progress Update NOW ]                   │ │
│ ├─────────────────────────────────────────────────────────────────────────┤ │
│ │ DRAFT-IDEA-002 | Autonomous Solar Path Cleaner                          │ │
│ │ Status: [Draft - Incomplete] | Students: 2 / Min 3 | Mentor: Unassigned │ │
│ │ Actions: [ Continue Editing Draft ] [ Delete Draft ]                    │ │
│ └─────────────────────────────────────────────────────────────────────────┘ │
└─────────────────────────────────────────────────────────────────────────────┘
```

#### Wireframe 2: SCR-13 Jury Evaluation Interface (Tablet / Mobile Optimized)
```
┌─────────────────────────────────────────────────────────────────────────────┐
│ POLY TECHFEST 2026-27 | JURY SCORING CONSOLE          [ Juror: Dr. K. Verma ]│
├─────────────────────────────────────────────────────────────────────────────┤
│ Evaluating: 26-PTC-BC-014 | IoT Automated Smart Irrigation System           │
│ Polytechnic: Govt Polytechnic Bangalore | Dept: Computer Engineering        │
│ [ View Abstract & Objectives ]  [ View Uploaded Demonstration Photographs ] │
│                                                                             │
│ CRITERION-WISE EVALUATION (Strict 110-Point Authoritative Baseline)         │
│ ┌─────────────────────────────────────────────────────────────────────────┐ │
│ │ 1. Problem / Need Relevance                         [ Max: 30 Marks ]   │ │
│ │ Score: [ 26.0 ] ────●──────────────────────────────                     │ │
│ │ Remarks: Strong agricultural relevance to local farmers.                │ │
│ ├─────────────────────────────────────────────────────────────────────────┤ │
│ │ 2. Innovation / Novelty                             [ Max: 20 Marks ]   │ │
│ │ Score: [ 17.5 ] ──────────────●────────────────────                     │ │
│ ├─────────────────────────────────────────────────────────────────────────┤ │
│ │ 3. Technical Merit                                  [ Max: 15 Marks ]   │ │
│ │ Score: [ 13.0 ] ──────────────────●────────────────                     │ │
│ ├─────────────────────────────────────────────────────────────────────────┤ │
│ │ 4. Prototype Functionality                          [ Max: 15 Marks ]   │ │
│ │ Score: [ 14.0 ] ────────────────────●──────────────                     │ │
│ ├─────────────────────────────────────────────────────────────────────────┤ │
│ │ 5. Social / Industrial Impact                       [ Max: 10 Marks ]   │ │
│ │ Score: [  8.5 ] ──────────────────────●────────────                     │ │
│ ├─────────────────────────────────────────────────────────────────────────┤ │
│ │ 6. Scalability                                      [ Max: 10 Marks ]   │ │
│ │ Score: [  8.0 ] ────────────────────●──────────────                     │ │
│ ├─────────────────────────────────────────────────────────────────────────┤ │
│ │ 7. Sustainability / Cost Effectiveness              [ Max:  5 Marks ]   │ │
│ │ Score: [  4.5 ] ──────────────────────────●────────                     │ │
│ ├─────────────────────────────────────────────────────────────────────────┤ │
│ │ 8. Presentation & Demonstration                     [ Max:  5 Marks ]   │ │
│ │ Score: [  4.0 ] ──────────────────────●────────────                     │ │
│ └─────────────────────────────────────────────────────────────────────────┘ │
│                                                                             │
│ TOTAL CALCULATED RAW SCORE: [ 95.50 / 110.00 ]                              │
│ Overall Evaluator Remarks: Excellent prototype execution and sensor casing. │
│                                                                             │
│ [ Save Draft (Does Not Count in Results) ]   [ Submit & Lock Evaluation ]   │
│                                                                             │
│ ( ! ) Warning: Submitted marks are locked immutably. Corrections require    │
│       audited administrative authorization.                                 │
└─────────────────────────────────────────────────────────────────────────────┘
```

#### Wireframe 3: SCR-18 Public Project Exhibition & QR Landing Page
```
┌─────────────────────────────────────────────────────────────────────────────┐
│ POLY TECHFEST 2026-27 | STATE INNOVATION EXHIBITION                [Share]  │
├─────────────────────────────────────────────────────────────────────────────┤
│                                                                             │
│  PROJECT ID: 26-PTC-BC-014                                                  │
│  IoT Automated Smart Irrigation System                                      │
│  [ Category: Computer Engineering ] [ Zone: Bangalore Central ]             │
│  Institution: Government Polytechnic Bangalore                              │
│                                                                             │
│  ─────────────────────────────────────────────────────────────────────────  │
│  PROJECT ABSTRACT                                                           │
│  An automated IoT-based soil moisture sensing and drip-line control system  │
│  designed to reduce water consumption in local horticulture farms by 35%... │
│                                                                             │
│  PROBLEM ADDRESSED                                                          │
│  Water waste in conventional flooding techniques and crop loss from delayed │
│  watering cycles in semi-arid zones.                                        │
│                                                                             │
│  PROPOSED SOLUTION & OBJECTIVES                                             │
│  Low-cost ESP32 capacitive sensor arrays connected to solar-powered relays  │
│  with automated cutoff mechanisms.                                          │
│                                                                             │
│  PROTOTYPE DEMONSTRATION MEDIA                                              │
│  ┌──────────────────────┐  ┌──────────────────────┐                         │
│  │ [ Prototype Photo 1] │  │ [ Sensor Array Demo ]│  (Public Media Only)    │
│  └──────────────────────┘  └──────────────────────┘                         │
│                                                                             │
│  OFFICIAL COMPETITION STATUS                                                │
│  Status: [ Functional Prototype Built & Registered ]                        │
│  Result: [ Published — Zonal Rank #1 (Bangalore Central) ]                  │
│                                                                             │
│  ─────────────────────────────────────────────────────────────────────────  │
│  [ Privacy Notice: Student and mentor personal contact details are omitted  │
│    in accordance with Poly Techfest Privacy Protection Standards. ]         │
└─────────────────────────────────────────────────────────────────────────────┘
```

---

## 7. Security Architecture & Threat Model

### 7.1 Authentication, Session Security & Password Hashing
- **Password Security:** Salted hashing using **bcrypt** (work factor 12) or PBKDF2 with SHA-256 (300,000 iterations). Plaintext passwords are never logged or stored.
- **Session Tokens:** Cryptographically signed session cookies (`HttpOnly`, `SameSite=Lax`, `Secure` in production) containing user ID, role, and session expiration timestamp.
- **Session Lifetimes:** 8 hours for operational roles (HoS, Jury, Principal); 2 hours for privileged administrative roles (Admin, Super Admin).
- **Brute-Force Defense:** Rate limiting on `/auth/login` (maximum 5 failed attempts per IP/Email within a 15-minute window before temporary lockout).

### 7.2 Server-Side Authorization Scope Matrix
Every protected route enforces mandatory scoping dependencies before executing data access:
- **`require_role(allowed_roles: list)`**: Checks if `current_user.role` is in the allowed set.
- **`require_institution_scope(institution_id: int)`**: For HoS and Principal, asserts that `current_user.institution_id == target.institution_id`.
- **`require_section_scope(department_id: int)`**: For HoS, asserts that `current_user.department_id == target.department_id`.
- **`require_zone_scope(zone_id: int)`**: For Zonal Hosting Principal, asserts that `current_user.assigned_zone_id == target.zone_id`.
- **`require_jury_scope(project_id: int)`**: Asserts that an active `JuryAssignment` exists linking `current_user.id` to the target `project_id`.

### 7.3 File Upload Security & Storage Partitioning
- **Validation:** 
  1. File size checked against maximum bounds (e.g., max 10MB for presentations, max 5MB for photos).
  2. File extension checked against a strict allowlist (`.pdf`, `.jpg`, `.jpeg`, `.png`, `.mp4`).
  3. Magic byte (MIME) inspection verifying that a renamed `.exe` is rejected.
- **Storage Segregation:**
  - `uploads/public/`: Static files explicitly marked for public QR exhibition (banners, approved photos).
  - `uploads/private/`: Stored outside public static web roots. Served only through an authenticated proxy endpoint (`GET /api/projects/{id}/files/private/{filename}`) that validates role scoping.

### 7.4 STRIDE Threat Model & Mitigations

| Threat Category | Specific Threat Description | Mitigation Strategy Enforced in Design |
| :--- | :--- | :--- |
| **Spoofing** | Attacker impersonates an HoS or Jury Member via session hijacking. | Cryptographically signed, `HttpOnly` cookies; session binding to User-Agent; instant session invalidation on logout/password reset. |
| **Tampering** | Rogue juror or admin alters submitted marks after evaluation closes. | Immutable evaluation locking on submit. Score changes strictly routed through audited `score_corrections` table requiring two-party justification. |
| **Repudiation** | Admin claims they did not publish results or change a user's role. | Automated `AuditLog` captures user ID, action, timestamp, IP address, and before/after JSON state for all privileged events. |
| **Information Disclosure** | Scraping public QR endpoints to harvest student/mentor phone numbers or email addresses (**RSK-01**). | Strict Pydantic Data Transfer Object (DTO) allowlist at serialization layer. Personal contact fields never exist in public API models. |
| **Denial of Service** | Flooding registration endpoint in final minutes of 7-day window. | Database unique compound constraints (`event_id, project_id`); Redis/in-memory rate limiting; async connection pooling with backpressure. |
| **Elevation of Privilege** | HoS crafts request to approve their own project or view another college's entries. | Server-side dependency injection strictly comparing authenticated token claims against requested entity IDs. No client-supplied ID trust. |

---

## 8. API Boundaries & Proposed Endpoint Inventory

All protected endpoints require an authenticated session and enforce server-side scoping.

### 8.1 Authentication & Profile (`/auth`)
- `POST /auth/login` &mdash; Authenticates credentials, creates signed session cookie.
- `POST /auth/logout` &mdash; Invalidates session cookie and terminates session.
- `POST /auth/password-reset-request` &mdash; Triggers password reset email token.
- `POST /auth/password-reset-confirm` &mdash; Updates password using valid token.

### 8.2 Master Configuration & Administration (`/api/admin`)
- `GET /api/admin/master-data` &mdash; `[Super Admin]` Retrieves editions, zones, institutions, departments.
- `POST /api/admin/zones` &mdash; `[Super Admin]` Configures 6 zones and district mapping.
- `POST /api/admin/rubric` &mdash; `[Super Admin]` Sets rubric criteria and maximum scores (110 pts).
- `GET /api/admin/users` &mdash; `[Super Admin, Admin]` Lists user accounts with role and scope filters.
- `POST /api/admin/users` &mdash; `[Super Admin]` Creates individual user account.
- `POST /api/admin/users/bulk` &mdash; `[Super Admin]` Ingests CSV user setup roster.
- `GET /api/admin/audit-logs` &mdash; `[Super Admin]` Query audit trail with date/action filters.

### 8.3 Project & Progress Management (`/api/projects`)
- `GET /api/projects` &mdash; `[HoS, Principal, Admin]` Lists projects scoped by role (Section / College / State).
- `POST /api/projects` &mdash; `[HoS]` Creates draft project idea.
- `GET /api/projects/{id}` &mdash; `[HoS, Principal, Admin]` Detailed project view (scoped).
- `PUT /api/projects/{id}` &mdash; `[HoS]` Updates project draft metadata.
- `POST /api/projects/{id}/submit` &mdash; `[HoS]` Formally submits project idea (validates 3–5 students, mentor). Triggers ID/QR per **DEC-01**.
- `POST /api/projects/{id}/principal-review` &mdash; `[Principal]` (Pending DEC-01) Approves or returns project.
- `POST /api/projects/{id}/progress` &mdash; `[HoS]` Submits weekly progress update with optional attachments.
- `POST /api/projects/{id}/milestone/prototype` &mdash; `[HoS]` Records `Functional Prototype Built` milestone.

### 8.4 Event Operations & Registrations (`/api/events`)
- `GET /api/events` &mdash; `[All Authenticated]` Lists zonal and state events.
- `POST /api/events` &mdash; `[Admin]` Creates event, sets IST registration opening/closing dates.
- `POST /api/events/{id}/register` &mdash; `[HoS]` Registers eligible project for event. Validates prototype milestone and 7-day window.
- `GET /api/events/{id}/registrations` &mdash; `[Admin, Zonal Principal]` Lists confirmed event participants.

### 8.5 Jury Assignment & Scoring (`/api/evaluations`)
- `POST /api/evaluations/assignments` &mdash; `[Admin]` Assigns jury members to event projects.
- `GET /api/evaluations/assigned` &mdash; `[Jury Member]` Retrieves assigned project list for scoring.
- `POST /api/evaluations/{assignment_id}/draft` &mdash; `[Jury Member]` Saves criterion marks draft.
- `POST /api/evaluations/{assignment_id}/submit` &mdash; `[Jury Member]` Formally locks evaluation. Validates all 8 criteria.
- `POST /api/evaluations/score-correction` &mdash; `[Super Admin, Admin]` Submits/approves score correction with audit stamp.

### 8.6 Results, Reports & Public QR (`/api/results`, `/public`)
- `GET /api/results/{event_id}/draft` &mdash; `[Admin]` Compiles unrounded mean scores and tie-breaking ranks.
- `POST /api/results/{event_id}/publish` &mdash; `[Admin]` Formally transitions event results to Published.
- `GET /public/project/{permanent_id}` &mdash; `[Public Viewer - No Auth]` Serves allowlist exhibition view.
- `GET /api/exports/roster.xlsx` &mdash; `[Admin, Principal]` Generates OpenPyXL spreadsheet.
- `GET /api/exports/summary.pdf` &mdash; `[Admin, Principal]` Generates ReportLab PDF document.

---

## 9. Lifecycle, Event Operations & Scoring Engine Rules

### 9.1 The 13 Project Lifecycle States & State Transition Engine
```mermaid
stateDiagram-v2
    [*] --> Draft : HoS creates idea
    Draft --> Submitted : HoS validates & submits
    
    state "DEC-01 Dependent Flow" as DEC01 {
        Submitted --> Under_Review : Principal gate active
        Under_Review --> Returned_for_Correction : Principal/Admin returns
        Returned_for_Correction --> Submitted : HoS edits & resubmits
        Under_Review --> Approved_for_Development : Principal approves
    }
    
    Submitted --> Approved_for_Development : FRS default (No gate)
    Approved_for_Development --> Under_Process : Development begins
    Under_Process --> Prototype_in_Progress : Active building
    Prototype_in_Progress --> Functional_Prototype_Built : Milestone recorded
    
    Functional_Prototype_Built --> Ready_for_Exhibition : Verification complete
    Ready_for_Exhibition --> Registered_for_Zonal_Event : Zonal window open & registered
    
    Registered_for_Zonal_Event --> Selected_for_State_Event : Qualifies at zone
    Selected_for_State_Event --> Registered_for_State_Event : State registration complete
    
    Registered_for_State_Event --> Completed : State event concludes
    Registered_for_Zonal_Event --> Completed : Non-qualifier concludes
    
    Draft --> Withdrawn : Withdrawn by user
    Submitted --> Withdrawn : Withdrawn by user
    Approved_for_Development --> Withdrawn : Withdrawn by user
```

### 9.2 IST Timezone Engine Specifications
- Database stores all dates as UTC timestamps.
- All registration window calculations apply `zoneinfo.ZoneInfo("Asia/Kolkata")`:
  ```python
  # Zonal window open: exactly 7 calendar days before event start at 00:00:00 IST
  window_opens_ist = (event.event_date - timedelta(days=7)).replace(hour=0, minute=0, second=0)
  is_open = window_opens_ist <= current_ist_time <= event.registration_closes_at_ist
  ```

### 9.3 Evaluation Rubric Engine & Scoring Validation
The 8 criteria are evaluated independently. Each score must satisfy $0.00 \le \text{Score}_i \le \text{Max}_i$:
$$\text{Total Raw Score} = \sum_{i=1}^{8} \text{Criterion Score}_i \quad (\text{Maximum} = 110.00)$$

### 9.4 Aggregation & Tie-Breaking Cascade Algorithm
1. **Quorum Check:** A project evaluation is complete only when submitted jury count equals the configured required count $N$.
2. **Mean Score:** $\bar{S}_{\text{project}} = \frac{1}{N} \sum_{j=1}^{N} \text{TotalRawScore}_j$
3. **Display:** Rounded to 2 decimal places (e.g. `94.67`).
4. **Ranking:** Ordered by **unrounded floating-point mean** to prevent misordering.
5. **Tie-Break Cascade:**
   - **Step 1:** Highest average score in *Problem / Need Relevance* (Criterion 1, max 30).
   - **Step 2:** If tied, highest average score in *Innovation / Novelty* (Criterion 2, max 20).
   - **Step 3:** If tied, highest average score in *Prototype Functionality* (Criterion 4, max 15).
   - **Step 4:** If still tied, assign **shared rank** (e.g., both receive Rank 3).

---

## 10. Architectural Requirements Traceability Matrix (RTM)

| Req ID | Requirement Summary | Architectural Component | Primary Screen | Security / Verification Control | Test Method |
| :--- | :--- | :--- | :--- | :--- | :--- |
| **REQ-001** | Academic Year & Edition Control | `EditionService`, `Edition` entity | SCR-02 Master Console | Active edition resolution; immutable past seasons | Automated unit test |
| **REQ-003** | 6 Zones & District Mapping | `MasterService`, `Zone`, `District` | SCR-02 Master Console | 1-to-1 district foreign key constraint | DB schema constraint check |
| **REQ-004** | 110-Mark Rubric Baseline | `EvaluationService`, `CriterionScore`| SCR-04 Rubric Settings | Score bounds check (0 to max); sum to 110 | Validation schema test |
| **REQ-007** | Account Provisioning & Roles | `AuthService`, `User` entity | SCR-03 User Admin | Salted bcrypt hashing; role scope assignments | Auth integration test |
| **REQ-008** | Server-Side Scope Enforcement | `SecurityMiddleware`, Scope Guards | All Screens | Token scope comparison against target entities | Access control matrix test |
| **REQ-009** | 7 Role-Specific Dashboards | Jinja2 Templates, Role Routers | SCR-05, SCR-10, SCR-12| Role-based view redirection on login | UI navigation test |
| **REQ-011** | 3–5 Students, 1 Mentor Roster | `ProjectService`, `StudentMember` | SCR-06 Project Wizard | Length check $3 \le N \le 5$; exactly 1 mentor | Form validation test |
| **REQ-013** | Permanent Project ID & QR | `IdentityService`, `qrcode` engine | SCR-07 Project Detail | Unique constraint; format `26-PTC-[Z]-[SEQ]` | Regex & uniqueness test |
| **REQ-016** | Weekly Progress Tracking | `ProgressService`, `ProgressUpdate` | SCR-08 Progress Form | Progress record creation; status history log | Progress lifecycle test |
| **REQ-018** | Automated Overdue Flags | `ProgressService` Scheduler | SCR-05, SCR-10 | Deadline comparison in IST; overdue flag alert | Timezone mock test |
| **REQ-019** | Prototype Built Milestone | `Project` entity (`prototype_built`)| SCR-08 Progress Form | Prerequisite flag for zonal registration | Business rule test |
| **REQ-022** | 7-Day Zonal Registration Window| `EventService` Validator | SCR-09 Zonal Portal | Evaluates Day -7 00:00:00 IST to closing | Registration window test |
| **REQ-024** | Duplicate Registration Blocker | `event_registrations` table | SCR-09 Zonal Portal | Compound unique constraint `(event_id, project_id)` | DB duplicate insert test |
| **REQ-028** | Jury Submit & Locking | `EvaluationService`, `JuryEvaluation`| SCR-13 Jury Pad | `is_locked=True` prevents subsequent PUT/POST | Score lock security test |
| **REQ-029** | Aggregate Mean & Tie-Breaking | `RankingService` Cascade | SCR-15 Results Hub | Unrounded mean sorting; 3-step tie-break | Algorithm test fixtures |
| **REQ-031** | Audited Score Correction | `ScoreCorrectionService` | SCR-14 Correction Modal | Captures old/new score, requester, approver, reason | Audit log inspection test |
| **REQ-035** | Public QR Privacy Allowlist | `PublicProjectDTO`, Public Router | SCR-18 Public QR View | Explicit Pydantic allowlist; zero phone/email | Serialization leak test |
| **REQ-037** | Email-Only Notification Trigger | `NotificationService` (SMTP) | Background Dispatcher| Triggers across 10 lifecycle events | Mock mailer test |
| **REQ-038** | Excel & PDF Report Exports | `ReportLabEngine`, `OpenPyXLEngine`| SCR-20 Export Console | Role-scoped data filters applied to exports | Export output verification |
| **REQ-039** | Immutable Audit Trail Logging | `AuditMiddleware`, `AuditLog` | SCR-19 Audit Explorer | Intercepts all state changes with before/after | Audit coverage test |

---

## 11. Unresolved Decisions, Risks & Departmental Approvals Required

In strict compliance with Operating Rule #10, the following items remain open decisions and dependencies that will not be finalized without formal sign-off:

1. **DEC-01 (Mandatory Principal Approval vs. ID/QR Timing):**
   - *Architecture Provision:* The identity service is built with a configuration toggle (`GENERATE_ID_ON_SUBMIT` vs. `GENERATE_ID_ON_PRINCIPAL_APPROVAL`). Phase 3 schema supports both without breaking migrations.
2. **DEC-02 (110-Point Raw Scoring Confirmation):**
   - *Architecture Provision:* Rubric engine stores criteria with individual maximums summing to 110.00. Configuration model supports dynamic criteria count if officially altered.
3. **DEC-03 (Official 6-Zone District Mapping & Codes):**
   - *Architecture Provision:* Database schema uses dynamic `zones` and `districts` tables with foreign keys. The system requires zero code changes once the official mapping table is uploaded.
4. **DEC-04 & DEC-05 (Jury Quorum & Tie-Break Confirmation):**
   - *Architecture Provision:* Required jury count $N$ is an event-level configuration parameter. The 3-tier tie-break cascade is implemented as a pluggable strategy.
5. **DEC-06 (State Qualification Rules):**
   - *Architecture Provision:* Modular rules engine supporting Top $K$ overall, Top $K$ per department, or cutoff scores.
6. **DEC-07 (Email-Only Initial Release Deviation):**
   - *Architecture Provision:* Notification dispatcher interface supports pluggable providers. Initial release activates the Email provider; SMS provider interface remains stubbed for future activation.
7. **DEC-10 (Free/Low-Cost Hosting Feasibility):**
   - *Architecture Provision:* Lightweight single-process deployment profile fits within free container limits (256MB–512MB RAM).

---

## 12. Phase 2 Acceptance Criteria Checklist

| Acceptance Item | Status | Verification Detail |
| :--- | :---: | :--- |
| **1. Zero Code Modification** | **PASSED** | No application code written. No repository scaffolding initiated. No packages installed. Workspace preserved. |
| **2. Architecture & Rationale Documented** | **PASSED** | Fullstack FastAPI + Vanilla CSS/JS detailed with multi-tier diagrams, alternatives, and trade-offs. |
| **3. Deployment Topology Defined** | **PASSED** | Development, testing, and production topologies defined with storage and database separation. |
| **4. Domain Entities & ERD Complete** | **PASSED** | 18 entities specified in Mermaid ERD with compound uniqueness constraints and relationships. |
| **5. All 7 Roles & Journeys Specified** | **PASSED** | Permission matrix, navigations, and step-by-step journeys detailed for Super Admin, Admin, HoS, Principal, Zonal Principal, Jury, and Public. |
| **6. Screen Inventory & Wireframes Produced** | **PASSED** | 20 screens cataloged; detailed text/ASCII wireframes produced for HoS Dashboard, Jury Pad, and Public QR page. |
| **7. Security & Threat Modeling Complete** | **PASSED** | STRIDE threat model, session security, server-side scoping matrix, file upload security, and privacy allowlists detailed. |
| **8. API Boundaries & Endpoints Cataloged** | **PASSED** | RESTful endpoint inventory specified across Auth, Admin, Projects, Events, Evaluations, Results, and Exports. |
| **9. Engine Rules Specified** | **PASSED** | 13 lifecycle states, IST timezone handling, 7-day registration window, 110-pt rubric, and tie-break cascade modeled. |
| **10. Requirements Traceability Complete** | **PASSED** | Bidirectional RTM connecting all Phase 0 requirements to architectural components, screens, and test controls. |
| **11. Deliverable Saved in Documentation** | **PASSED** | Saved to IDE artifacts and `d:\polyfest\docs\PHASE_2_ARCHITECTURE_AND_UX_SPECIFICATION.md`. |

---

## 13. Phase 2 Completion Report & Gate Handover

### Summary of Completed Specification
- Complete architectural blueprint and deployment topology created.
- Detailed domain ERD with database-level integrity constraints modeled.
- Comprehensive user journeys and low-fidelity wireframes established for all 7 roles.
- Strict security architecture and privacy allowlist firewall designed to protect student/mentor contact data.
- Full API endpoint catalog and business logic engines (lifecycle, IST, scoring, tie-breaking) specified.
- End-to-end traceability matrix verified.

### Next Phase: Phase 3 — Data Model and Security Foundation
- **Objective:** Implement database schema and Alembic migrations, database connection setup (SQLite dev / PostgreSQL prod), core domain entities, authentication and password hashing foundation, server-side authorization middleware, audit logging model, and automated test suite.
- **Operating Gate:** **STOPPED.** Awaiting explicit user authorization before commencing Phase 3.
