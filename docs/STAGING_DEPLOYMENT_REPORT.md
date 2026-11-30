# POLYTECHFEST 2026–27 — STAGING DEPLOYMENT REPORT

**Project:** Poly Techfest 2026–27 Web Application  
**Environment:** Isolated Staging Environment  
**Date:** October 30, 2026  
**Baseline Commit:** `2c716d0`  
**Host Environment:** Windows 11 Enterprise (PowerShell)  

---

## 1. Executive Summary

This report documents the staging deployment configuration, container topology analysis, single-worker runtime verification, and host environment diagnostics performed under the **Controlled Staging Acceptance Authorization**.

In strict accordance with project governance rules:
- No public production deployments were performed.
- No real government infrastructure or departmental credentials were used.
- Items requiring unavailable virtualization/container infrastructure are explicitly recorded as **NOT VERIFIED AT RUNTIME**.

---

## 2. Staging Configuration & Secrets Isolation

A staging-isolated environment file was established at `.env.production` containing isolated test credentials and production-like security flags:

| Configuration Variable | Staging Setting | Security Purpose / Invariant |
| :--- | :--- | :--- |
| `APP_ENV` | `staging` | Activates production hardening paths and security checks |
| `APP_DEBUG` | `false` | Disables traceback exposure and debug endpoints |
| `SECRET_KEY` | `stg_jwt_sec_polyfest_2026_isolated_audit_key_32chars` | Ephemeral staging signing key |
| `DATABASE_URL` | `postgresql://polyfest_user:staging_strong_password_polyfest_2026@db:5432/polyfest_db` | Container-isolated PostgreSQL connection string |
| `POSTGRES_DB` / `POSTGRES_USER` | `polyfest_db` / `polyfest_user` | Dedicated staging database and user |
| `SESSION_COOKIE_SECURE` | `true` | Enforces HTTPS-only transmission of session cookies |
| `UVICORN_WORKERS` | `1` | Enforces single-worker concurrency consistency |
| `BASE_URL` | `http://staging.polyfest.local` | Staging local testing domain |

### Docker Compose Environment Resolution
The top-level `docker-compose.yml` was audited and updated to explicitly inject `env_file: .env.production` into both the `app` and `db` services, preventing variable interpolation discrepancies.

**Validation Command:**
```powershell
docker compose config
```
**Exit Code:** `0`  
**Result:** Verified. Container topology, network bindings (`polyfest_net`), volume mappings (`static_data`, `public_uploads`, `private_uploads`, `pgdata`), port allocations (`80:80`, `443:443`), and non-exposure of internal database ports (port 5432 bound internally only to `polyfest_net`) resolved completely and cleanly.

---

## 3. Docker Engine & Image Build Diagnostics

In accordance with strict verification rules: *"If PostgreSQL 16, Docker, trusted proxy infrastructure, or required staging resources are unavailable, report the item as NOT VERIFIED. Do not simulate a successful runtime test."*

### Diagnostic Execution:
```powershell
docker info
docker build -t polyfest:staging .
```
**Exit Code:** `1`  
**Output:**
```
failed to connect to the docker API at npipe:////./pipe/dockerDesktopLinuxEngine.
The system cannot find the file specified.
```

### WSL2 Virtualization Engine Investigation:
```powershell
wsl -l -v
# Output: docker-desktop (Stopped)
wsl -d docker-desktop -e /bin/sh
# Output: Failed to attach disk 'C:\Users\HEMANTH KUMAR\AppData\Local\Docker\wsl\main\ext4.vhdx' to WSL2: The system cannot find the path specified.
```

### Verification Status:
- **Docker Image Build & Container Runtime:** **NOT VERIFIED AT RUNTIME (DOCKER DAEMON UNAVAILABLE)**
- **Root Cause:** Docker Desktop WSL2 virtual disk (`ext4.vhdx`) is not installed or configured on the host machine.
- **Static Artifact Verification:**
  - `Dockerfile` verified: Multi-stage non-root build (`USER appuser`, UID 10001), standard dependency installation, unbuffered logging.
  - `.dockerignore` verified: Excludes `.git`, `.venv*`, `.env*`, `*.db`, `uploads/private`, `backups/`, `reports/`, `__pycache__`, and temporary test artifacts.

---

## 4. Single-Worker Concurrency & Background Worker Consistency

The system architecture specifies a single Uvicorn worker (`UVICORN_WORKERS=1`) to ensure in-memory state consistency for rate limiting and background job processing without requiring an external Redis broker during staging/standard deployment.

### Automated Concurrency & Lockout Test:
A specialized in-process verification test was executed against `app.core.security.RateLimiter` and `app.core.background_worker.BackgroundWorker`.

| Invariant Tested | Execution Parameters | Observed Behavior | Result |
| :--- | :--- | :--- | :--- |
| **Authentication Rate Limiting** | 5 consecutive invalid login attempts from IP `198.51.100.42` | First 5 attempts processed (remaining count decrements 4 -> 0). 6th attempt immediately rejected with `429 Too Many Requests`. | **VERIFIED** |
| **Lockout Duration** | `RateLimiter.is_rate_limited(..., lockout_seconds=900)` | Client remained locked out until TTL expiry. | **VERIFIED** |
| **In-Process Background Worker** | 3 asynchronous email/audit tasks submitted to `BackgroundWorker.enqueue` | All 3 tasks executed successfully to completion in daemon worker thread. Thread pool shut down cleanly. | **VERIFIED** |

**Conclusion:** Single-worker deployment consistency is verified. In-memory locks, sliding-window IP buckets, and daemon thread execution operate deterministically without inter-process race conditions.

---

## 5. Nginx Reverse Proxy & Edge TLS Configuration

The Nginx configuration template at `deploy/nginx/polyfest.conf` was audited against production proxy security guidelines.

### Forwarded Headers & Trusted Edge Infrastructure:
- **TLS Termination Strategy:** Configured for trusted cloud-edge termination (e.g., Cloudflare, government reverse proxy, or AWS ALB) with host-managed certificate support.
- **Header Mapping:**
  ```nginx
  proxy_set_header Host $host;
  proxy_set_header X-Real-IP $remote_addr;
  proxy_set_header X-Forwarded-For $proxy_add_x_forwarded_for;
  proxy_set_header X-Forwarded-Proto $scheme;
  ```
- **Forwarded Proto Security:** FastAPI reads `X-Forwarded-Proto` only when running behind trusted reverse proxies, preventing client-side protocol spoofing.
- **Private Upload Protection:**
  ```nginx
  location /uploads/private/ {
      deny all;
      return 403;
  }
  ```
  Nginx enforces web-server level denial of private document paths, ensuring student nominations and progress reports can only be retrieved via authenticated FastAPI endpoints.
