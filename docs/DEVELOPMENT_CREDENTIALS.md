# POLYTECHFEST 2026–27 — Development Demo Login Credentials & Access Guide

> [!WARNING]
> **DEVELOPMENT & TESTING ONLY — STRICT ISOLATION NOTICE**
> 
> The credentials documented below are **exclusively for local development, testing, and team onboarding**. 
> - These are **NOT production credentials**.
> - Never use these credentials or passwords in a live, public, or production deployment.
> - Passwords in this file are known, temporary development secrets configured specifically for the shared development database (`poly_techfest.db`).
> - All passwords in the database are stored as salted bcrypt hashes; plaintext passwords are never stored in the database.

---

## 1. Quick Access Summary

| Role | Email / Username | Temporary Dev Password | Primary Scope / Jurisdiction | Dashboard URL |
|---|---|---|---|---|
| **SUPER_ADMIN** | `superadmin@polytechfest.in` | `SuperAdmin@Dev2026!` | Statewide Platform Governance & Master Config | `/admin/master` |
| **ADMIN** | `admin@polytechfest.in` | `Admin@Dev2026!` | Statewide Operations, Scheduling & Logistics | `/admin/dashboard` |
| **STATE_DIRECTOR** | `director@polytechfest.in` | `Director@Dev2026!` | *Provisional Dev-Only* Statewide Monitoring | `/dashboard` |
| **HOS** | `hos.cs@gpt01.ac.in` | `Hos@Dev2026!` | Govt Polytechnic Vijayawada (GPT01) - CSE Dept | `/dashboard` |
| **PRINCIPAL** | `principal@gpt01.ac.in` | `Principal@Dev2026!` | Govt Polytechnic Vijayawada (GPT01) - View-Only | `/dashboard` |
| **ZONAL_PRINCIPAL**| `zonal.bc@polytechfest.in` | `Zonal@Dev2026!` | Vijayawada Central Zone (BC) Operations | `/dashboard` |
| **VALIDATOR** | `validator1@polytechfest.in` | `Validator@Dev2026!` | Assigned Zones: BC, BN, BS | `/validators/dashboard` |
| **JURY** | `jury.verma@polytechfest.in` | `Jury@Dev2026!` | Assigned Project Evaluation & Rubric Scoring | `/evaluations/scoring-pad` |

---

## 2. Detailed Account Descriptions & Permissions

### 1. `SUPER_ADMIN` (State Super Administrator)
- **Email:** `superadmin@polytechfest.in`
- **Temporary Password:** `SuperAdmin@Dev2026!`
- **Assigned Role:** `SUPER_ADMIN`
- **Purpose:** Highest-level platform governance, master configuration, and security management.
- **Authorized Operations:**
  - Full CRUD lifecycle on Competition Editions / Seasons (activate, archive, edit dates).
  - Global administrative zones and Andhra Pradesh district mapping.
  - Institution and Department master management.
  - Creation, activation, and deactivation of `ADMIN` operator accounts.
  - Evaluation rubric criteria management.
  - Final approval and processing of authorized score corrections.
  - Audit log inspection.
- **Restricted Access:** None. SUPER_ADMIN has platform-wide authority.
- **Default Entry Point:** `http://localhost:8000/admin/master`

---

### 2. `ADMIN` (Techfest Operations Administrator)
- **Email:** `admin@polytechfest.in`
- **Temporary Password:** `Admin@Dev2026!`
- **Assigned Role:** `ADMIN`
- **Purpose:** Day-to-day competition operations, event scheduling, and logistics coordination.
- **Authorized Operations:**
  - Event scheduling (Zonal and State Finale meets).
  - Validator account creation and zone assignments.
  - Jury member account creation, zone assignments, and project allocation.
  - Operational report generation (Excel/PDF exports).
  - Score correction requests submission.
  - Competition results compilation and official publication.
- **Enforced Security Boundaries:**
  - **HTTP 403 Forbidden** on `/admin/master` and all master configuration APIs.
  - Cannot create or modify competition seasons, editions, or global zone mappings.
  - Cannot create or manage other ADMIN or SUPER_ADMIN accounts.
- **Default Entry Point:** `http://localhost:8000/admin/dashboard`

---

### 3. `STATE_DIRECTOR` (Director of Technical Education — Provisional Dev-Only)
- **Email:** `director@polytechfest.in`
- **Temporary Password:** `Director@Dev2026!`
- **Assigned Role:** `STATE_DIRECTOR`
- **Purpose:** Statewide oversight, project portfolio monitoring, and analytical dashboard view.
- **Provisional Notice:**
  > [!IMPORTANT]
  > This account is strictly provisional and intended for development simulation pending formal appointment notification by the Directorate of Technical Education (DTE). It does not represent an officially appointed individual.
- **Authorized Operations:**
  - Read-only analytics across all 6 zones and 26 districts.
  - State-level registration statistics and department participation metrics.
  - Live medal tally and leaderboard observation.
- **Enforced Security Boundaries:**
  - View-only. Cannot alter project statuses, approve submissions, or change scores.
- **Default Entry Point:** `http://localhost:8000/dashboard`

---

### 4. `HOS` (Head of Section — Department Project Manager)
- **Email:** `hos.cs@gpt01.ac.in`
- **Temporary Password:** `Hos@Dev2026!`
- **Assigned Role:** `HOS`
- **Institution Scope:** Government Polytechnic, Vijayawada (`GPT01`)
- **Department Scope:** Computer Science & Engineering (`CS`)
- **Purpose:** Project nomination, team formation, and department-level progress tracking.
- **Authorized Operations:**
  - Project registration and draft proposal authoring.
  - Student team member and faculty mentor management.
  - Periodic progress milestone and photo/video upload.
  - Formal submission of completed project documentation.
- **Enforced Security Boundaries:**
  - Strictly limited to projects originating within GPT01 - Computer Science & Engineering.
  - Cannot view or manipulate projects from other departments or institutions.
- **Default Entry Point:** `http://localhost:8000/dashboard`

---

### 5. `PRINCIPAL` (Institution Head — Institutional Oversight)
- **Email:** `principal@gpt01.ac.in`
- **Temporary Password:** `Principal@Dev2026!`
- **Assigned Role:** `PRINCIPAL`
- **Institution Scope:** Government Polytechnic, Vijayawada (`GPT01`)
- **Purpose:** Institution-level project review and institutional endorsement.
- **Authorized Operations:**
  - View-only inspection of all projects submitted across all departments of GPT01.
  - Department participation tracking and endorsement review.
  - Institutional summary reports.
- **Enforced Security Boundaries:**
  - Restricted strictly to GPT01. Under Directive A5, review is non-destructive and view-only.
- **Default Entry Point:** `http://localhost:8000/dashboard`

---

### 6. `ZONAL_PRINCIPAL` (Hosting Zonal Principal)
- **Email:** `zonal.bc@polytechfest.in`
- **Temporary Password:** `Zonal@Dev2026!`
- **Assigned Role:** `ZONAL_PRINCIPAL`
- **Zonal Scope:** Vijayawada Central Zone (`BC`)
- **Purpose:** Zonal meet logistics, team check-in, stall allocation, and venue operations.
- **Authorized Operations:**
  - Zonal project roster review for Zone BC.
  - Physical team arrival and check-in confirmation.
  - Exhibition stall and display booth allocation.
  - Local event logistics coordination.
- **Enforced Security Boundaries:**
  - Cannot access projects registered in other zones (BN, BS, MY, NZ, CZ).
  - Cannot alter evaluation scores.
- **Default Entry Point:** `http://localhost:8000/dashboard`

---

### 7. `VALIDATOR` (Preliminary Project Reviewer)
- **Email:** `validator1@polytechfest.in`
- **Temporary Password:** `Validator@Dev2026!`
- **Assigned Role:** `VALIDATOR`
- **Assigned Zones:** Vijayawada Central (`BC`), Kakinada/Godavari (`BN`), Tirupati (`BS`)
- **Purpose:** Independent preliminary review and validation of submitted project abstracts and prototype milestones.
- **Authorized Operations:**
  - Review validation queue for assigned zones.
  - Approve projects for competition or return with remarks for revisions.
  - Versioned submission history inspection.
- **Enforced Security Boundaries:**
  - Cannot review projects belonging to zones outside assigned zones (MY, NZ, CZ).
  - Cannot modify team rosters or assign jury evaluators.
- **Default Entry Point:** `http://localhost:8000/validators/dashboard`

---

### 8. `JURY` (Expert Evaluation Jury Member)
- **Email:** `jury.verma@polytechfest.in`
- **Temporary Password:** `Jury@Dev2026!`
- **Assigned Role:** `JURY`
- **Purpose:** On-site evaluation and objective rubric-based scoring of demonstrated projects.
- **Authorized Operations:**
  - View assigned project exhibits.
  - Record numeric scores across standardized rubric criteria (e.g., Innovation, Methodology, Practicality, Presentation).
  - Submit signed evaluation remarks and locking of scores.
- **Enforced Security Boundaries:**
  - Cannot score unassigned projects.
  - Scores become immutable upon final submission; adjustments require SUPER_ADMIN approved score corrections.
- **Default Entry Point:** `http://localhost:8000/evaluations/scoring-pad`

---

## 3. How to Log In

1. Start the FastAPI development server:
   ```powershell
   uvicorn app.main:app --reload
   ```
2. Open your browser and navigate to:
   ```
   http://localhost:8000/auth/login
   ```
3. Enter the email address and temporary development password from the table above.
4. Click **Sign In**. You will automatically be redirected to the role's appropriate dashboard.
5. To switch roles, click **Sign Out** in the top navigation bar or navigate to `/auth/logout`, then sign in with a different demo account.

---

## 4. Resetting or Updating Passwords

If you wish to re-synchronize or reset all demo accounts to their default documented credentials, run the idempotent seed script at any time:

```powershell
python scripts/seed_dev.py
```

This will safely re-hash and update the passwords for all 8 demo accounts without disturbing any existing project submissions or evaluation records.
