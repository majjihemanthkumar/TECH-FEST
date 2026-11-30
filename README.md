# POLYTECHFEST 2026–27

> **Statewide Polytechnic Technical Exhibition & Project Competition Platform**  
> *Department of Technical Education (DTE), Government of Andhra Pradesh*

---

## 1. Project Overview

**POLYTECHFEST 2026–27** is an enterprise-grade digital platform developed for the Department of Technical Education (DTE), Government of Andhra Pradesh. The application coordinates, governs, evaluates, and showcases student engineering innovations across all government, aided, and private polytechnic institutions in the state.

The platform manages the complete end-to-end competition lifecycle across 6 administrative zones and 26 districts of Andhra Pradesh:
- **Project Nomination & Registration:** Head of Section (HoS) nomination, team roster management, and institutional endorsement.
- **Stage Validation:** Preliminary screening and technical assessment by assigned Zonal Validators.
- **Zonal Meet Logistics:** Event scheduling, venue stall allocation, arrival check-in, and badge distribution.
- **Jury Scoring Pad:** Standardized digital scoring pad with automated multi-jury aggregation, rubric criteria weights, and immutable submission locks.
- **State Finale & Awards:** Automated qualification promotion, statewide medal tally, and digital certificate generation with cryptographic QR verification.
- **Governance & RBAC:** Strict separation of responsibilities between `SUPER_ADMIN` (master configuration, seasons, accounts) and `ADMIN` (operational execution), plus 6 specialized stakeholder roles.

---

## 2. Technology Stack

| Layer | Technology | Version / Spec |
|---|---|---|
| **Backend Framework** | [FastAPI](https://fastapi.tiangolo.com/) | 0.110+ (Asynchronous Python ASGI) |
| **ASGI Server** | [Uvicorn](https://www.uvicorn.org/) | 0.28+ |
| **Language** | Python | 3.11+ / 3.12 |
| **ORM & Database Engine** | [SQLAlchemy](https://www.sqlalchemy.org/) 2.0 & [Alembic](https://alembic.sqlalchemy.org/) | Declarative Mapped models, typed schemas |
| **Primary Dev Database** | [SQLite](https://www.sqlite.org/) | Embedded (`poly_techfest.db`, included) |
| **Production Database** | [PostgreSQL](https://www.postgresql.org/) 16+ | Supported via `psycopg2-binary` connection strings |
| **Templating & UI** | Jinja2 & Vanilla CSS | Responsive design, CSS variables, zero bloated node dependencies |
| **Authentication & Tokens** | Native `bcrypt` + `python-jose` | JWT session cookies, rate limiting, brute force lockout |
| **Document Generation** | ReportLab & OpenPyXL | Cryptographic QR certificates & official Excel rosters |

---

## 3. Prerequisites

Before setting up the project, ensure your workstation meets the following minimum requirements:

- **Operating System:** Windows 10/11, macOS 12+, or Ubuntu/Debian Linux 22.04+
- **Python:** Version 3.11 or higher installed and added to your system `PATH`.
  - Check your Python version:
    ```powershell
    python --version
    ```
- **Git:** Version 2.30 or higher installed.
  - Check your Git version:
    ```powershell
    git --version
    ```

---

## 4. Repository Cloning

Clone the GitHub repository to your local development machine:

```powershell
git clone https://github.com/majjihemanthkumar/polyfest_26-27.git
cd polyfest_26-27
```

*Linux / macOS:*
```bash
git clone https://github.com/majjihemanthkumar/polyfest_26-27.git
cd polyfest_26-27
```

---

## 5. Python Virtual Environment Creation

Always isolate project dependencies using a dedicated virtual environment.

### Windows (PowerShell)
```powershell
# Create virtual environment named '.venv'
python -m venv .venv

# Activate virtual environment
.\.venv\Scripts\Activate.ps1
```

> [!TIP]
> **PowerShell ExecutionPolicy Note:** If you see `script execution is disabled on this system`, run PowerShell as Administrator and execute:
> ```powershell
> Set-ExecutionPolicy -ExecutionPolicy RemoteSigned -Scope CurrentUser
> ```
> Then re-run `.\.venv\Scripts\Activate.ps1`.

### macOS / Linux (Bash or Zsh)
```bash
# Create virtual environment named '.venv'
python3 -m venv .venv

# Activate virtual environment
source .venv/bin/activate
```

When activated, your terminal prompt will be prefixed with `(.venv)`.

---

## 6. Dependency Installation

With your virtual environment active, install all required dependencies:

```powershell
python -m pip install --upgrade pip
pip install -r requirements.txt
```

---

## 7. Environment Configuration

The repository includes a ready-to-use template file `.env.example`.

### Windows (PowerShell)
```powershell
Copy-Item .env.example .env
```

### macOS / Linux
```bash
cp .env.example .env
```

The preconfigured `.env` works out of the box with SQLite. Key development settings include:
- `APP_ENV=development`
- `DATABASE_URL=sqlite:///./poly_techfest.db`
- `SECRET_KEY=dev-secret-key-polytechfest-2026-27-at-least-32-bytes-long`
- `BASE_URL=http://localhost:8000`

---

## 8. Shared Database Setup (Two Supported Options)

### Option A — Use the Included Shared Database (Recommended)

The repository **includes the pre-populated development database** (`poly_techfest.db`). It contains:
- Complete database schema migrated to the latest Alembic revision.
- Active competition season `2026-27`.
- All 6 zones and 26 official Andhra Pradesh districts.
- Verified test polytechnics (`GPT01`, `GPT02`) and engineering departments.
- Pre-seeded project proposals and sample teams for hands-on exploration.
- All 8 role-specific development demo accounts.

**No manual database setup is necessary!** You can immediately proceed to Step 10 to start the application.

---

### Option B — Recreate or Re-seed the Database from Scratch

If you ever need to reconstruct or re-synchronize the database, execute the automated initialization script:

```powershell
python scripts/init_dev_db.py
```

This single command:
1. Applies all pending Alembic migrations (`alembic upgrade head`).
2. Idempotently configures baseline editions, zones, and districts.
3. Sets up or updates all 8 development demo accounts with documented credentials.
4. Preserves existing user projects without data loss.

---

## 9. Database Initialization and Migration Commands

For fine-grained control over migrations and seeding, the following utilities are available:

| Action | PowerShell Command | macOS / Linux Command |
|---|---|---|
| **Apply All Migrations** | `alembic upgrade head` | `alembic upgrade head` |
| **Check Current Revision** | `alembic current` | `alembic current` |
| **Sync Demo Accounts** | `python scripts/seed_dev.py` | `python3 scripts/seed_dev.py` |
| **One-Click Init & Seed** | `python scripts/init_dev_db.py` | `python3 scripts/init_dev_db.py` |
| **Run Automated Tests** | `pytest -q` | `pytest -q` |

---

## 10. Starting the FastAPI Application

Launch the local development server using `uvicorn`:

### Windows (PowerShell)
```powershell
uvicorn app.main:app --reload --host 127.0.0.1 --port 8000
```

### macOS / Linux
```bash
uvicorn app.main:app --reload --host 127.0.0.1 --port 8000
```

The terminal will display:
```
INFO:     Uvicorn running on http://127.0.0.1:8000 (Press CTRL+C to quit)
INFO:     Started reloader process
INFO:     Application startup complete.
```

---

## 11. Opening the Application in a Browser

Once the server is running, open your web browser:

- **Public Landing Page:** [http://localhost:8000/](http://localhost:8000/)
- **Unified Login Screen:** [http://localhost:8000/auth/login](http://localhost:8000/auth/login)
- **Public Project Showcase:** [http://localhost:8000/public/showcase](http://localhost:8000/public/showcase)
- **Interactive API Docs (Swagger UI):** [http://localhost:8000/docs](http://localhost:8000/docs)
- **Alternative API Docs (ReDoc):** [http://localhost:8000/redoc](http://localhost:8000/redoc)

---

## 12. Development Login Credentials

For testing and development, 8 demo accounts have been prepared. Detailed documentation is maintained in [`docs/DEVELOPMENT_CREDENTIALS.md`](docs/DEVELOPMENT_CREDENTIALS.md).

| Role | Email | Temporary Dev Password | Primary Scope | Default Dashboard |
|---|---|---|---|---|
| **SUPER_ADMIN** | `superadmin@polytechfest.in` | `SuperAdmin@Dev2026!` | Statewide Master Config & Governance | `/admin/master` |
| **ADMIN** | `admin@polytechfest.in` | `Admin@Dev2026!` | Competition Operations & Scheduling | `/admin/dashboard` |
| **STATE_DIRECTOR** | `director@polytechfest.in` | `Director@Dev2026!` | *Provisional* Statewide Monitoring | `/dashboard` |
| **HOS** | `hos.cs@gpt01.ac.in` | `Hos@Dev2026!` | GPT01 - Computer Science Dept | `/dashboard` |
| **PRINCIPAL** | `principal@gpt01.ac.in` | `Principal@Dev2026!` | GPT01 - Institutional View-Only | `/dashboard` |
| **ZONAL_PRINCIPAL**| `zonal.bc@polytechfest.in` | `Zonal@Dev2026!` | Vijayawada Central Zone (BC) | `/dashboard` |
| **VALIDATOR** | `validator1@polytechfest.in` | `Validator@Dev2026!` | Zones BC, BN, BS | `/validators/dashboard` |
| **JURY** | `jury.verma@polytechfest.in` | `Jury@Dev2026!` | Evaluation Scoring Pad | `/evaluations/scoring-pad` |

---

## 13. Available Roles and Their Dashboards

### Platform Governance & Competition Management
- **`SUPER_ADMIN`**: Exclusive authority over global master configuration (`/admin/master`). Manages competition seasons, zone mappings, college masters, evaluation rubrics, ADMIN operator accounts, and authorized score corrections.
- **`ADMIN`**: Manages competition operations (`/admin/dashboard`). Schedules zonal/state meets, manages validator and jury allocations, generates operational reports, and publishes official results.

### Institutional Stakeholders
- **`HOS` (Head of Section)**: Manages department project nominations (`/dashboard`). Registers project titles, abstracts, team members, faculty mentors, and submits progress updates.
- **`PRINCIPAL`**: Institutional oversight dashboard (`/dashboard`). Under Directive A5, provides a view-only overview of all projects submitted across all departments in the institution.

### Operational & Evaluation Roles
- **`ZONAL_PRINCIPAL`**: Hosting principal dashboard (`/dashboard`). Manages on-site zonal meet logistics, venue booth allocations, and physical team arrivals.
- **`VALIDATOR`**: Preliminary validation dashboard (`/validators/dashboard`). Reviews submitted abstracts and prototype milestones for assigned zones, approving submissions or returning them with revision remarks.
- **`JURY`**: Scoring pad interface (`/evaluations/scoring-pad`). Performs objective evaluations using standardized criteria weights with automatic signature locking.
- **`STATE_DIRECTOR`**: Statewide analytical dashboard (`/dashboard`). Provides read-only strategic oversight across all 6 zones and 26 districts (provisional dev-only simulation).

---

## 14. Troubleshooting Common Setup Errors

### 1. PowerShell Script Execution Disabled
- **Symptom:** `.\.venv\Scripts\Activate.ps1 cannot be loaded because running scripts is disabled`.
- **Solution:** Execute:
  ```powershell
  Set-ExecutionPolicy -ExecutionPolicy RemoteSigned -Scope CurrentUser
  ```

### 2. Port 8000 Already in Use
- **Symptom:** `[Errno 10048] error while attempting to bind on address ('127.0.0.1', 8000)`.
- **Solution:** Run uvicorn on a different port:
  ```powershell
  uvicorn app.main:app --reload --port 8080
  ```
  *(Update `BASE_URL=http://localhost:8080` in your `.env` file accordingly).*

### 3. Database is Locked (`sqlite3.OperationalError: database is locked`)
- **Symptom:** SQLite concurrency lock during parallel tasks.
- **Solution:** Close any external SQLite GUI tools (e.g., DB Browser for SQLite) or restart the FastAPI development server.

### 4. Missing Dependencies or ModuleNotFoundError
- **Symptom:** `ModuleNotFoundError: No module named 'fastapi'`.
- **Solution:** Verify that your virtual environment is active (`(.venv)` prefix in terminal) and re-run:
  ```powershell
  pip install -r requirements.txt
  ```

---

## 15. Switching from SQLite Development to PostgreSQL

POLYTECHFEST is built with full database engine abstraction. While SQLite is preconfigured for lightweight zero-setup local development, PostgreSQL 16+ is supported for staging and production:

1. Install a local PostgreSQL instance or start a PostgreSQL container using Docker:
   ```bash
   docker run --name polyfest-pg -e POSTGRES_USER=polyfest_user -e POSTGRES_PASSWORD=polyfest_password -e POSTGRES_DB=polyfest_db -p 5432:5432 -d postgres:16-alpine
   ```
2. Update the `DATABASE_URL` entry in your `.env` file:
   ```env
   DATABASE_URL=postgresql://polyfest_user:polyfest_password@localhost:5432/polyfest_db
   ```
3. Run migrations and seed baseline data:
   ```powershell
   python scripts/init_dev_db.py
   ```

---

## 16. Development versus Production Warnings

> [!CAUTION]
> **CRITICAL PRODUCTION DEPLOYMENT RULES**
>
> 1. **Never Commit Secrets:** Real production API keys, SMTP credentials, or session secrets must **never** be committed to Git. The `.gitignore` file is strictly configured to exclude `.env`, `backups/`, and private keys.
> 2. **Change All Passwords:** All demo accounts (`SuperAdmin@Dev2026!`, etc.) must be decommissioned or rotated with strong, unique passwords before production release.
> 3. **Enable HTTPS & Secure Cookies:** In production environments, set `SESSION_COOKIE_SECURE=True` in `.env` to enforce HTTPS transport security.
> 4. **Disable Debug Mode:** Ensure `DEBUG=False` in production to prevent technical stack traces from being exposed in HTTP error responses.
> 5. **Single Active Edition:** Only one competition edition can be active (`is_active = True`) at any given time, enforced by database-level unique constraints.

---

## Project Team & Handover Contacts

- **Platform Architect & Lead Developer:** Hemanth Kumar Majji
- **Organization:** Department of Technical Education (DTE), Government of Andhra Pradesh
- **Repository:** [majjihemanthkumar/polyfest_26-27](https://github.com/majjihemanthkumar/polyfest_26-27)
