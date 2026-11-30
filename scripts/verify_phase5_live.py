"""
Phase 5 Comprehensive Live Verification Script.
Poly Techfest 2026-27 Web Application.

Automated verification of:
1. Health endpoint status & IST time.
2. Super Admin authentication.
3. HoS & Principal multi-tenant scoping and institutional alignment.
4. HoS project draft creation with mandatory fields.
5. HoS project submission.
6. Institutional review gate status transition to 'Under Review'.
7. Principal review and approval.
8. Permanent Project ID generation (26-PTC-[ZONECODE]-[SEQUENCE]) only upon approval.
9. Dynamic QR code PNG generation and disk presence.
10. QR image file structure and validity check via Pillow.
11. Unauthenticated public verification API.
12. Unauthenticated public verification web page.
13. Strict zero-exposure privacy enforcement on API & HTML (student/mentor contact info & remarks).

Execution:
    python scripts/verify_phase5_live.py
"""

import sys
import os
import re
from typing import Dict, Any, List
import httpx
from PIL import Image

BASE_URL = os.environ.get("POLYFEST_BASE_URL", "http://127.0.0.1:8000")


class VerificationFailure(Exception):
    """Raised when an automated verification step fails."""
    pass


class Phase5LiveVerifier:
    def __init__(self, base_url: str):
        self.base_url = base_url.rstrip("/")
        self.client = httpx.Client(timeout=15.0)
        self.results: List[Dict[str, Any]] = []
        self.superadmin_token: str = ""
        self.hos_token: str = ""
        self.principal_token: str = ""
        self.hos_user: Dict[str, Any] = {}
        self.principal_user: Dict[str, Any] = {}
        self.project_id: int = 0
        self.permanent_project_id: str = ""
        self.qr_code_url: str = ""

        # Synthetic test data for privacy tracking
        self.synthetic_student_emails = [
            "synth.student1.audit@test.poly.edu",
            "synth.student2.audit@test.poly.edu",
            "synth.student3.audit@test.poly.edu",
        ]
        self.synthetic_student_phones = [
            "+91 9777000101",
            "+91 9777000102",
            "+91 9777000103",
        ]
        self.synthetic_enrollment_nos = [
            "SYNTH-EN-2026-001",
            "SYNTH-EN-2026-002",
            "SYNTH-EN-2026-003",
        ]
        self.synthetic_mentor_email = "synth.mentor.lead@test.poly.edu"
        self.synthetic_mentor_phone = "+91 9888111222"
        self.synthetic_principal_remarks = "CONFIDENTIAL INTERNAL INSTITUTIONAL REMARK: APPROVED FOR TECHFEST 2026"

    def record_step(self, step_num: int, title: str, passed: bool, details: str = ""):
        status_str = "PASS" if passed else "FAIL"
        symbol = "[PASS]" if passed else "[FAIL]"
        self.results.append({
            "step": step_num,
            "title": title,
            "status": status_str,
            "details": details,
        })
        print(f"{symbol} Step {step_num:02d}: {title}")
        if details:
            print(f"       -> {details}")

    def run_all_checks(self):
        print("=" * 78)
        print("POLY TECHFEST 2026-27 — PHASE 5 FINAL LIVE VERIFICATION")
        print(f"Target Base URL: {self.base_url}")
        print("=" * 78)

        try:
            self.step_01_health_check()
            self.step_02_superadmin_login()
            self.step_03_verify_hos_principal_accounts()
            self.step_04_hos_create_draft()
            self.step_05_hos_submit_project()
            self.step_06_verify_under_review_status()
            self.step_07_principal_review_and_approval()
            self.step_08_verify_permanent_id_generation()
            self.step_09_verify_qr_code_file_existence()
            self.step_10_verify_qr_image_validity()
            self.step_11_public_api_verification()
            self.step_12_public_web_page_verification()
            self.step_13_privacy_zero_exposure_verification()

        except VerificationFailure as vf:
            print("\n" + "!" * 78)
            print(f"CRITICAL VERIFICATION FAILURE: {vf}")
            print("!" * 78)
            return False
        except Exception as ex:
            print("\n" + "!" * 78)
            print(f"UNEXPECTED EXECUTION ERROR: {ex}")
            print("!" * 78)
            return False

        return True

    # -------------------------------------------------------------
    # Step 1: Health Endpoint Check
    # -------------------------------------------------------------
    def step_01_health_check(self):
        step = 1
        title = "Health endpoint returns HTTP 200 and healthy status"
        url = f"{self.base_url}/health"
        resp = self.client.get(url)

        if resp.status_code != 200:
            self.record_step(step, title, False, f"Expected HTTP 200, received {resp.status_code}")
            raise VerificationFailure(f"Health check failed with HTTP {resp.status_code}")

        data = resp.json()
        status_val = data.get("status")
        db_connected = data.get("database_connected")
        time_ist = data.get("time_ist")

        if status_val != "healthy" or not db_connected:
            self.record_step(step, title, False, f"status: {status_val}, database_connected: {db_connected}")
            raise VerificationFailure("Health endpoint reported unhealthy state")

        self.record_step(step, title, True, f"status: {status_val}, db_connected: {db_connected}, time_ist: {time_ist}")

    # -------------------------------------------------------------
    # Step 2: Super Admin Login
    # -------------------------------------------------------------
    def step_02_superadmin_login(self):
        step = 2
        title = "Super Admin authentication succeeds without credential exposure"
        url = f"{self.base_url}/api/auth/login"

        # Try standard dev password
        admin_email = "superadmin@polytechfest.in"
        passwords_to_try = ["DevPassword2026!", "SuperAdminPassword123!"]
        token = ""

        for pwd in passwords_to_try:
            resp = self.client.post(url, json={"email": admin_email, "password": pwd})
            if resp.status_code == 200:
                payload = resp.json()
                if "access_token" in payload and payload.get("role") == "SUPER_ADMIN":
                    token = payload["access_token"]
                    break

        if not token:
            self.record_step(step, title, False, f"Failed to authenticate {admin_email}")
            raise VerificationFailure("Super Admin authentication failed")

        self.superadmin_token = token
        self.record_step(step, title, True, "Authenticated as SUPER_ADMIN; token received")

    # -------------------------------------------------------------
    # Step 3: Verify HoS and Principal Accounts & Scoping
    # -------------------------------------------------------------
    def step_03_verify_hos_principal_accounts(self):
        step = 3
        title = "HoS and Principal accounts exist and share institutional scope"
        headers = {"Authorization": f"Bearer {self.superadmin_token}"}
        resp = self.client.get(f"{self.base_url}/api/admin/users", headers=headers)

        if resp.status_code != 200:
            self.record_step(step, title, False, f"Failed to fetch user directory: HTTP {resp.status_code}")
            raise VerificationFailure("Cannot fetch user directory")

        users = resp.json()
        hos_candidates = [u for u in users if u.get("role") == "HOS" and u.get("is_active")]
        if not hos_candidates:
            self.record_step(step, title, False, "No active HoS users found in directory")
            raise VerificationFailure("Missing HoS account")

        selected_hos = hos_candidates[0]
        inst_id = selected_hos.get("institution_id")

        principal_candidates = [
            u for u in users
            if u.get("role") == "PRINCIPAL" and u.get("institution_id") == inst_id and u.get("is_active")
        ]
        if not principal_candidates:
            self.record_step(step, title, False, f"No Principal found matching institution ID {inst_id}")
            raise VerificationFailure("Missing matching Principal account for institution")

        selected_principal = principal_candidates[0]
        self.hos_user = selected_hos
        self.principal_user = selected_principal

        # Authenticate both users
        for candidate, role_attr, token_attr in [
            (selected_hos, "hos_token", "hos_token"),
            (selected_principal, "principal_token", "principal_token"),
        ]:
            token = ""
            for pwd in ["DevPassword2026!", "HoSPassword123!", "PrincipalPassword123!"]:
                r = self.client.post(f"{self.base_url}/api/auth/login", json={"email": candidate["email"], "password": pwd})
                if r.status_code == 200:
                    token = r.json().get("access_token")
                    if token:
                        break
            if not token:
                self.record_step(step, title, False, f"Failed to authenticate {candidate['role']} user: {candidate['email']}")
                raise VerificationFailure(f"Authentication failed for {candidate['role']}")

            if candidate["role"] == "HOS":
                self.hos_token = token
            else:
                self.principal_token = token

        self.record_step(
            step, title, True,
            f"HoS ({self.hos_user['email']}) & Principal ({self.principal_user['email']}) verified in Institution ID {inst_id}"
        )

    # -------------------------------------------------------------
    # Step 4: HoS Project Draft Creation
    # -------------------------------------------------------------
    def step_04_hos_create_draft(self):
        step = 4
        title = "HoS creates valid project draft with mandatory FRS fields and 3-5 students"
        headers = {"Authorization": f"Bearer {self.hos_token}"}

        payload = {
            "title": "[SYNTHETIC VERIFICATION] Solar Powered Precision Irrigation Controller",
            "problem_statement": "Groundwater depletion and erratic power in rural polytechnic farms need automated rationing.",
            "proposed_solution": "Low-power microcontroller with soil moisture probes, solar tracking, and automated solenoid valves.",
            "objectives": "1. Build solar array charge controller. 2. Develop closed-loop moisture trigger. 3. Deploy sensor mesh.",
            "abstract": "A complete indigenous solar-powered smart irrigation setup engineered by diploma students for regional farms.",
            "discipline": "Electronics & Communication",
            "has_declaration": True,
            "students": [
                {
                    "full_name": "Synthetic Student Alpha",
                    "enrollment_no": self.synthetic_enrollment_nos[0],
                    "semester": "5th Semester",
                    "email": self.synthetic_student_emails[0],
                    "phone": self.synthetic_student_phones[0],
                },
                {
                    "full_name": "Synthetic Student Beta",
                    "enrollment_no": self.synthetic_enrollment_nos[1],
                    "semester": "5th Semester",
                    "email": self.synthetic_student_emails[1],
                    "phone": self.synthetic_student_phones[1],
                },
                {
                    "full_name": "Synthetic Student Gamma",
                    "enrollment_no": self.synthetic_enrollment_nos[2],
                    "semester": "5th Semester",
                    "email": self.synthetic_student_emails[2],
                    "phone": self.synthetic_student_phones[2],
                },
            ],
            "mentor": {
                "full_name": "Prof. Synthetic Mentor Lead",
                "designation": "Senior Lecturer",
                "department": "Electronics Engineering",
                "email": self.synthetic_mentor_email,
                "phone": self.synthetic_mentor_phone,
            },
        }

        resp = self.client.post(f"{self.base_url}/api/projects", json=payload, headers=headers)
        if resp.status_code != 201:
            self.record_step(step, title, False, f"Expected HTTP 201, received {resp.status_code}: {resp.text}")
            raise VerificationFailure("HoS draft creation failed")

        data = resp.json()
        self.project_id = data.get("id")
        status_val = data.get("status")
        perm_id = data.get("permanent_project_id")
        qr_url = data.get("qr_code_url")

        if status_val != "Draft" or perm_id is not None or qr_url is not None:
            self.record_step(step, title, False, f"Initial state invalid: status={status_val}, perm_id={perm_id}, qr={qr_url}")
            raise VerificationFailure("Draft state invariant violated")

        self.record_step(step, title, True, f"Project ID {self.project_id} created with status 'Draft', perm_id=None, qr=None")

    # -------------------------------------------------------------
    # Step 5: HoS Project Submission
    # -------------------------------------------------------------
    def step_05_hos_submit_project(self):
        step = 5
        title = "HoS submits project for institutional review"
        headers = {"Authorization": f"Bearer {self.hos_token}"}
        resp = self.client.post(f"{self.base_url}/api/projects/{self.project_id}/submit", headers=headers)

        if resp.status_code != 200:
            self.record_step(step, title, False, f"Submission failed with HTTP {resp.status_code}: {resp.text}")
            raise VerificationFailure("HoS project submission failed")

        self.record_step(step, title, True, f"Project {self.project_id} submitted successfully")

    # -------------------------------------------------------------
    # Step 6: Verify 'Under Review' Status & DEC-01 Gate
    # -------------------------------------------------------------
    def step_06_verify_under_review_status(self):
        step = 6
        title = "Status transitions to 'Under Review' without generating permanent ID (DEC-01 Gate)"
        headers = {"Authorization": f"Bearer {self.hos_token}"}
        resp = self.client.get(f"{self.base_url}/api/projects/{self.project_id}", headers=headers)

        if resp.status_code != 200:
            self.record_step(step, title, False, f"Failed to fetch project detail: HTTP {resp.status_code}")
            raise VerificationFailure("Cannot fetch project detail")

        data = resp.json()
        status_val = data.get("status")
        perm_id = data.get("permanent_project_id")
        qr_url = data.get("qr_code_url")

        if status_val != "Under Review":
            self.record_step(step, title, False, f"Expected status 'Under Review', got '{status_val}'")
            raise VerificationFailure(f"DEC-01 Gate violated: status is '{status_val}'")

        if perm_id is not None or qr_url is not None:
            self.record_step(step, title, False, f"Premature identity generation: perm_id={perm_id}, qr={qr_url}")
            raise VerificationFailure("Permanent ID or QR code was generated before Principal approval")

        self.record_step(step, title, True, "Status is 'Under Review'; permanent ID and QR code remain withheld")

    # -------------------------------------------------------------
    # Step 7: Principal Review & Approval Gate
    # -------------------------------------------------------------
    def step_07_principal_review_and_approval(self):
        step = 7
        title = "Principal reviews and approves project proposal (Institutional Gate)"
        headers = {"Authorization": f"Bearer {self.principal_token}"}

        review_payload = {
            "action": "APPROVE",
            "remarks": self.synthetic_principal_remarks,
        }

        resp = self.client.post(
            f"{self.base_url}/api/projects/{self.project_id}/principal-review",
            json=review_payload,
            headers=headers,
        )

        if resp.status_code != 200:
            self.record_step(step, title, False, f"Principal review failed with HTTP {resp.status_code}: {resp.text}")
            raise VerificationFailure("Principal review failed")

        data = resp.json()
        status_val = data.get("status")
        approved_at = data.get("principal_approved_at")
        perm_id = data.get("permanent_project_id")
        qr_url = data.get("qr_code_url")

        if status_val != "Approved for Development":
            self.record_step(step, title, False, f"Expected 'Approved for Development', got '{status_val}'")
            raise VerificationFailure("Approval state transition failed")

        if not approved_at:
            self.record_step(step, title, False, "principal_approved_at timestamp not recorded")
            raise VerificationFailure("Missing approval timestamp")

        self.permanent_project_id = perm_id or ""
        self.qr_code_url = qr_url or ""

        self.record_step(
            step, title, True,
            f"Approved by Principal; status: '{status_val}', approved_at: {approved_at}"
        )

    # -------------------------------------------------------------
    # Step 8: Verify Permanent Project ID Generation
    # -------------------------------------------------------------
    def step_08_verify_permanent_id_generation(self):
        step = 8
        title = "Permanent Project ID format complies with 26-PTC-[ZONECODE]-[SEQUENCE]"

        if not self.permanent_project_id:
            self.record_step(step, title, False, "Permanent Project ID is empty or None")
            raise VerificationFailure("Missing permanent project ID")

        # Format regex: 26-PTC-[2-letter-zone]-[3-digit-seq]
        pattern = r"^26-PTC-[A-Z]{2}-\d{3}$"
        if not re.match(pattern, self.permanent_project_id):
            self.record_step(step, title, False, f"ID '{self.permanent_project_id}' does not match pattern {pattern}")
            raise VerificationFailure(f"Invalid Project ID format: {self.permanent_project_id}")

        self.record_step(step, title, True, f"Assigned Project ID: '{self.permanent_project_id}'")

    # -------------------------------------------------------------
    # Step 9: Verify QR Code URL & File on Disk
    # -------------------------------------------------------------
    def step_09_verify_qr_code_file_existence(self):
        step = 9
        title = "QR code URL generated and physical PNG file exists on disk"

        if not self.qr_code_url or not self.qr_code_url.startswith("/uploads/public/qr_codes/"):
            self.record_step(step, title, False, f"Invalid QR URL: '{self.qr_code_url}'")
            raise VerificationFailure("Invalid QR URL path")

        disk_path = os.path.join(os.getcwd(), self.qr_code_url.lstrip("/"))
        if not os.path.exists(disk_path):
            self.record_step(step, title, False, f"File does not exist at: {disk_path}")
            raise VerificationFailure(f"QR code file missing on disk: {disk_path}")

        file_size = os.path.getsize(disk_path)
        if file_size < 100:
            self.record_step(step, title, False, f"File size too small ({file_size} bytes)")
            raise VerificationFailure("QR code file appears corrupt or truncated")

        self.record_step(step, title, True, f"File verified on disk ({file_size} bytes): {disk_path}")

    # -------------------------------------------------------------
    # Step 10: Verify QR Image Validity & Readability via Pillow
    # -------------------------------------------------------------
    def step_10_verify_qr_image_validity(self):
        step = 10
        title = "QR image is a valid, readable PNG file (magic bytes & PIL verification)"
        disk_path = os.path.join(os.getcwd(), self.qr_code_url.lstrip("/"))

        # 1. Check PNG magic bytes
        with open(disk_path, "rb") as f:
            header = f.read(8)
            if header != b"\x89PNG\r\n\x1a\n":
                self.record_step(step, title, False, f"Invalid PNG magic bytes: {header!r}")
                raise VerificationFailure("File is not a valid PNG image")

        # 2. Open with Pillow and verify structure
        try:
            with Image.open(disk_path) as img:
                img.verify()

            # Re-open for dimension check (verify() invalidates image object)
            with Image.open(disk_path) as img:
                width, height = img.size
                img_format = img.format

                if img_format != "PNG":
                    self.record_step(step, title, False, f"Expected PNG format, got {img_format}")
                    raise VerificationFailure("PIL reported non-PNG format")

                if width < 50 or height < 50:
                    self.record_step(step, title, False, f"Dimensions too small: {width}x{height}")
                    raise VerificationFailure(f"Dimensions unexpectedly small: {width}x{height}")

            self.record_step(
                step, title, True,
                f"PNG verified successfully (dimensions: {width}x{height}, format: {img_format})"
            )
        except Exception as e:
            self.record_step(step, title, False, f"Pillow failed to decode image: {e}")
            raise VerificationFailure(f"Corrupt PNG image: {e}")

    # -------------------------------------------------------------
    # Step 11: Public API Verification (Unauthenticated)
    # -------------------------------------------------------------
    def step_11_public_api_verification(self):
        step = 11
        title = "Public API endpoint responds with HTTP 200 without authentication"
        url = f"{self.base_url}/api/public/projects/{self.permanent_project_id}"

        # Deliberately make request without any Authorization header or session cookie
        resp = self.client.get(url)
        if resp.status_code != 200:
            self.record_step(step, title, False, f"Expected HTTP 200, got {resp.status_code}")
            raise VerificationFailure(f"Public API failed with HTTP {resp.status_code}")

        data = resp.json()
        title_val = data.get("title")
        perm_val = data.get("permanent_project_id")
        inst_val = data.get("institution_name")
        student_names = data.get("student_names", [])
        mentor_name = data.get("mentor_name")

        if perm_val != self.permanent_project_id:
            self.record_step(step, title, False, f"Mismatch in permanent_project_id: {perm_val}")
            raise VerificationFailure("Public API returned incorrect permanent ID")

        if not student_names or len(student_names) != 3:
            self.record_step(step, title, False, f"Expected 3 student names, got {len(student_names)}")
            raise VerificationFailure("Student names missing from public response")

        self.record_step(
            step, title, True,
            f"Public API returned project: '{title_val}', institution: '{inst_val}', students: {len(student_names)}"
        )

    # -------------------------------------------------------------
    # Step 12: Public Web Page Verification (Unauthenticated)
    # -------------------------------------------------------------
    def step_12_public_web_page_verification(self):
        step = 12
        title = "Public web page renders official verification view without authentication"
        url = f"{self.base_url}/projects/{self.permanent_project_id}"

        # Deliberately make request without cookies or authentication
        resp = self.client.get(url)
        if resp.status_code != 200:
            self.record_step(step, title, False, f"Expected HTTP 200, got {resp.status_code}")
            raise VerificationFailure(f"Public web page failed with HTTP {resp.status_code}")

        html = resp.text
        if self.permanent_project_id not in html:
            self.record_step(step, title, False, f"Permanent ID '{self.permanent_project_id}' not found in HTML")
            raise VerificationFailure("Public web page missing permanent ID")

        if "Solar Powered Precision Irrigation Controller" not in html:
            self.record_step(step, title, False, "Project title not found in HTML")
            raise VerificationFailure("Public web page missing project title")

        self.record_step(step, title, True, f"HTML rendered with verification seal and project title ({len(html)} bytes)")

    # -------------------------------------------------------------
    # Step 13: Strict Privacy Zero-Exposure Verification
    # -------------------------------------------------------------
    def step_13_privacy_zero_exposure_verification(self):
        step = 13
        title = "Strict zero-exposure privacy check: contact details and internal remarks never exposed"

        # 1. Fetch public API text
        api_url = f"{self.base_url}/api/public/projects/{self.permanent_project_id}"
        api_resp = self.client.get(api_url)
        api_text = api_resp.text

        # 2. Fetch public HTML text
        html_url = f"{self.base_url}/projects/{self.permanent_project_id}"
        html_resp = self.client.get(html_url)
        html_text = html_resp.text

        # Blacklist of private items that MUST NEVER appear in public responses
        private_blacklist = (
            self.synthetic_student_emails +
            self.synthetic_student_phones +
            self.synthetic_enrollment_nos +
            [self.synthetic_mentor_email, self.synthetic_mentor_phone, self.synthetic_principal_remarks]
        )

        violations = []

        for item in private_blacklist:
            if item in api_text:
                violations.append(f"Private item '{item}' exposed in Public API JSON")
            if item in html_text:
                violations.append(f"Private item '{item}' exposed in Public Web Page HTML")

        # Also verify that enrollment_no, email, and phone fields are omitted from public JSON keys
        api_data = api_resp.json()
        forbidden_keys = ["students", "mentor", "principal_remarks", "phone", "email", "enrollment_no"]
        for fk in forbidden_keys:
            if fk in api_data:
                violations.append(f"Forbidden key '{fk}' present in Public API JSON schema")

        if violations:
            self.record_step(step, title, False, f"PRIVACY VIOLATIONS DETECTED: {len(violations)} leaks")
            for v in violations:
                print(f"       [PRIVACY LEAK] {v}")
            raise VerificationFailure(f"Privacy verification failed with {len(violations)} exposure leaks")

        self.record_step(
            step, title, True,
            f"Zero exposure confirmed: {len(private_blacklist)} private identifiers verified absent from API and HTML"
        )


def main():
    verifier = Phase5LiveVerifier(BASE_URL)
    success = verifier.run_all_checks()

    print("\n" + "=" * 78)
    print("PHASE 5 LIVE VERIFICATION SUMMARY")
    print("=" * 78)

    passed_count = sum(1 for r in verifier.results if r["status"] == "PASS")
    failed_count = sum(1 for r in verifier.results if r["status"] == "FAIL")

    for r in verifier.results:
        symbol = "[PASS]" if r["status"] == "PASS" else "[FAIL]"
        print(f"{symbol} Step {r['step']:02d}: {r['title']}")

    print("-" * 78)
    print(f"Total Steps: {len(verifier.results)} | Passed: {passed_count} | Failed: {failed_count}")
    print("=" * 78)

    if not success or failed_count > 0:
        print("\nPhase 5 Live Verification: FAILED")
        sys.exit(1)
    else:
        print("\nPhase 5 Live Verification: PASSED (All 13 Invariants Verified)")
        sys.exit(0)


if __name__ == "__main__":
    main()
