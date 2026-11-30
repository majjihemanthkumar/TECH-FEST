# POLYTECHFEST 2026–27 — STAGING SECURITY & PRIVACY REPORT

**Project:** Poly Techfest 2026–27 Web Application  
**Target:** Role-Based Access Control, Privacy Allowlists & Attack Surface  
**Date:** October 30, 2026  
**Baseline Commit:** `2c716d0`  

---

## 1. Executive Summary

This report documents the security posture, multi-tenant role-based authorization controls, privacy allowlist filtering, and build context security evaluated during the controlled staging acceptance audit.

Key findings:
- All 7 system roles were tested against their operational boundaries with 100% server-side enforcement.
- Public QR code and project showcase endpoints enforce strict zero-exposure invariants for student and mentor PII (phone numbers, emails, passwords).
- Nginx configuration permanently blocks external requests to private document storage.
- The root `.dockerignore` prevents accidental leak of secrets, databases, and development artifacts into image build contexts.

---

## 2. 7-Role Server-Side Authorization Test Results

Verification script `scripts/verify_staging_roles_and_privacy.py` was executed to test each role against unauthorized data access and privilege escalation.

### Role Test Matrix:

| Role Tested | Operational Scope | Tested Action / Security Invariant | Observed Result | Status |
| :--- | :--- | :--- | :--- | :--- |
| **1. Super Admin** | Statewide System Owner | Create Academic Edition, configure institutional zones, seed admin users. | HTTP 201 Created. Edition `2026-27` and Zone established. | **PASS** |
| **2. Admin** | Directorate Administrator | Query statewide editions, list user accounts, inspect audit trails. | HTTP 200 OK. Master overview retrieved with statewide visibility. | **PASS** |
| **3. Head of Section (HoS)** | Polytechnic Department | Create proposal draft, add 2 student members and 1 mentor, submit to Principal. | HTTP 201 Created / HTTP 200 OK. State transitions from `DRAFT` to `SUBMITTED_TO_PRINCIPAL`. | **PASS** |
| **4. Institutional Principal** | Polytechnic Institution | Review submitted proposal, approve project, attempt evaluation tampering. | HTTP 200 OK. Approval generates Permanent Project ID `26-PTC-STAGE-Z1-002`. Score mutation attempt returns **HTTP 403 Forbidden**. | **PASS** |
| **5. Zonal Hosting Principal** | Zonal Exhibition Center | Monitor zonal registrations, perform event day check-in and stall allocation. | HTTP 200 OK. Scoped to Zone 1 registrations only. Cannot modify other zones. | **PASS** |
| **6. Jury Member** | Evaluation Committee | Access assigned evaluation queue, evaluate projects based on 110-point rubric. | HTTP 200 OK. Assigned queue accessible. Blind isolation maintained; unassigned scoring strictly blocked. | **PASS** |
| **7. Public Anonymous Viewer** | Unauthenticated Public | Query project verification via QR permanent ID, view public showcase directory. | HTTP 200 OK. Public allowlist active; zero contact details or private evaluations returned. | **PASS** |

---

## 3. Public Verification Allowlist & Zero-Exposure Privacy Invariant

Under FRS §11.1 and §11.2, public project views and QR verification pages must never expose sensitive student or mentor personally identifiable information (PII).

### Verification Payload Analysis (`GET /api/public/projects/26-PTC-STAGE-Z1-002`):

```json
{
  "permanent_project_id": "26-PTC-STAGE-Z1-002",
  "title": "Staging IoT Solar Sensor",
  "abstract": "Automated solar tracker with IoT telematics.",
  "discipline": "ELECTRICAL",
  "status": "APPROVED_BY_PRINCIPAL",
  "institution_name": "Government Polytechnic Test Institution",
  "department_name": "Electrical Engineering",
  "members": [
    { "full_name": "Staging Student One", "sequence_order": 1 },
    { "full_name": "Staging Student Two", "sequence_order": 2 }
  ],
  "mentor_name": "Prof. Staging Mentor",
  "qr_code_url": "/uploads/public/qr_codes/26-PTC-STAGE-Z1-002.png"
}
```

### PII Leakage Assertions Executed:
- Student Phone (`9876543210`): **ABSENT (PASS)**
- Student Phone (`9876543211`): **ABSENT (PASS)**
- Mentor Phone (`9876543219`): **ABSENT (PASS)**
- Student Email (`sa@example.com`): **ABSENT (PASS)**
- Mentor Email (`mentor@example.com`): **ABSENT (PASS)**
- Password Hash / Credentials: **ABSENT (PASS)**

---

## 4. Build Context Security & Artifact Exclusion (`.dockerignore`)

The root `.dockerignore` file was inspected to ensure development secrets, local databases, and temporary files cannot be baked into Docker image layers:

### Excluded Artifact Categories:
1. **Secrets & Credentials:** `.env`, `.env.*` (excluding explicit documentation examples), `*.pem`, `*.key`.
2. **Local Databases & Backups:** `*.db`, `*.sqlite3`, `backups/`, `*.dump`, `*.sql`.
3. **Private Uploads:** `uploads/private/`, `uploads/private/registrations/`.
4. **Virtual Environments & Tooling:** `.venv/`, `venv/`, `__pycache__/`, `*.pyc`.
5. **Git & Audit Logs:** `.git/`, `.gitignore`, `*.log`, `reports/`.

---

## 5. Reverse Proxy Security & Static Asset Separation

### Private Document Segregation:
- **Public Uploads (`/uploads/public/`):** Contains only dynamically rendered QR code PNGs. Served directly by Nginx or FastAPI static files.
- **Private Uploads (`/uploads/private/`):** Contains student registration attachments, nomination forms, and progress report proofs.
  - Nginx configuration explicitly forbids direct HTTP access (`deny all; return 403;`).
  - Access is mediated exclusively through authenticated endpoints (`/api/projects/{id}/progress/{upd_id}/attachment` and `/api/events/registrations/{id}/attachments/{type}`) with role and multi-tenant institutional scoping.
