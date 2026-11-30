import os
import sys
import io
import httpx

BASE_URL = os.environ.get("POLYFEST_BASE_URL", "http://127.0.0.1:8000")

def run_verification():
    client = httpx.Client(base_url=BASE_URL, timeout=15.0)

    print("--- STEP 1: Health Check ---")
    res = client.get("/health")
    assert res.status_code == 200, f"Health check failed: {res.status_code}"
    print("Health check OK:", res.json())

    print("\n--- STEP 2: Authenticate Super Admin ---")
    sa_login = client.post("/api/auth/login", json={"email": "superadmin@polytechfest.in", "password": "DevPassword2026!"})
    assert sa_login.status_code == 200, f"Super Admin login failed: {sa_login.text}"
    sa_token = sa_login.json()["access_token"]
    sa_headers = {"Authorization": f"Bearer {sa_token}"}
    print("Super Admin authenticated successfully.")

    print("\n--- STEP 3: Discover Active HoS and Principal in Same Institution ---")
    users_res = client.get("/api/admin/users", headers=sa_headers)
    assert users_res.status_code == 200
    users = users_res.json()
    hos_candidates = [u for u in users if u.get("role") == "HOS" and u.get("is_active")]
    assert len(hos_candidates) > 0, "No active HoS found."
    hos_user = hos_candidates[0]
    inst_id = hos_user["institution_id"]

    principal_candidates = [u for u in users if u.get("role") == "PRINCIPAL" and u.get("institution_id") == inst_id and u.get("is_active")]
    assert len(principal_candidates) > 0, f"No active Principal found for institution {inst_id}."
    principal_user = principal_candidates[0]

    # Authenticate HoS
    hos_token = ""
    for pwd in ["HoSPassword123!", "DevPassword2026!", "SecurePass123!"]:
        r = client.post("/api/auth/login", json={"email": hos_user["email"], "password": pwd})
        if r.status_code == 200:
            hos_token = r.json()["access_token"]
            break
    assert hos_token, f"HoS login failed for {hos_user['email']}"
    hos_headers = {"Authorization": f"Bearer {hos_token}"}
    print(f"HoS ({hos_user['email']}) authenticated.")

    # Authenticate Principal
    princ_token = ""
    for pwd in ["PrincipalPassword123!", "DevPassword2026!", "SecurePass123!"]:
        r = client.post("/api/auth/login", json={"email": principal_user["email"], "password": pwd})
        if r.status_code == 200:
            princ_token = r.json()["access_token"]
            break
    assert princ_token, f"Principal login failed for {principal_user['email']}"
    princ_headers = {"Authorization": f"Bearer {princ_token}"}
    print(f"Principal ({principal_user['email']}) authenticated.")

    print("\n--- STEP 4: Verify Role-Scoped Dashboard Metrics ---")
    res_m_hos = client.get("/api/projects/dashboard/metrics", headers=hos_headers)
    assert res_m_hos.status_code == 200
    m_hos = res_m_hos.json()
    assert m_hos["scope_type"] == "DEPARTMENT"
    print(f"HoS Dashboard Metrics OK: scope='{m_hos['scope_name']}', total={m_hos['total_projects']}, overdue={m_hos['overdue_count']}")

    res_m_princ = client.get("/api/projects/dashboard/metrics", headers=princ_headers)
    assert res_m_princ.status_code == 200
    m_princ = res_m_princ.json()
    assert m_princ["scope_type"] == "INSTITUTION"
    print(f"Principal Dashboard Metrics OK: scope='{m_princ['scope_name']}', total={m_princ['total_projects']}, approved={m_princ['approved_count']}")

    res_m_sa = client.get("/api/projects/dashboard/metrics", headers=sa_headers)
    assert res_m_sa.status_code == 200
    m_sa = res_m_sa.json()
    assert m_sa["scope_type"] == "STATE"
    print(f"Super Admin Dashboard Metrics OK: scope='{m_sa['scope_name']}', total={m_sa['total_projects']}")

    print("\n--- STEP 5: Create and Approve a Live Test Project for Progress Tracking ---")
    create_payload = {
        "title": "Live IoT Solar Microgrid Controller",
        "problem_statement": "Unreliable power in rural polytechnic laboratory workshops.",
        "proposed_solution": "Smart MPPT solar charge controller with remote battery telemetry.",
        "objectives": "1. 98% MPPT efficiency; 2. Real-time battery State of Health reporting.",
        "abstract": "This project develops a high efficiency solar microgrid power management unit.",
        "discipline": "Computer Science & Engineering",
        "is_declaration_accepted": True,
        "mentor": {
            "full_name": "Prof. S. R. Kulkarni",
            "designation": "Lecturer",
            "department": "Computer Science",
            "email": "kulkarni@gpt.ac.in",
            "phone": "+91 98450 11223"
        },
        "students": [
            {"full_name": "Ravi Kumar", "enrollment_no": "26CS01", "semester": "6th Sem", "sequence_order": 1},
            {"full_name": "Sneha Patil", "enrollment_no": "26CS02", "semester": "6th Sem", "sequence_order": 2},
            {"full_name": "Anand Naik", "enrollment_no": "26CS03", "semester": "6th Sem", "sequence_order": 3}
        ]
    }
    p_res = client.post("/api/projects", json=create_payload, headers=hos_headers)
    assert p_res.status_code == 201
    proj = p_res.json()
    proj_id = proj["id"]
    print(f"Project Draft Created: ID={proj_id}")

    # HoS submits
    client.post(f"/api/projects/{proj_id}/submit", headers=hos_headers)
    # Principal approves (DEC-01 Gate)
    appr_res = client.post(
        f"/api/projects/{proj_id}/principal-review",
        json={"action": "APPROVE", "remarks": "Approved for development phase."},
        headers=princ_headers
    )
    assert appr_res.status_code == 200
    approved_proj = appr_res.json()
    perm_id = approved_proj["permanent_project_id"]
    print(f"Project Approved: Permanent ID={perm_id}")

    print("\n--- STEP 6: HoS Submits Weekly Progress Report with Private Attachment ---")
    dummy_pdf = b"%PDF-1.4 Live Verification Progress Report Attachment"
    files = {"attachment": ("weekly_report_w1.pdf", dummy_pdf, "application/pdf")}
    data = {
        "status_reported": "Prototype in Progress",
        "remarks": "Assembled MPPT circuit board and started battery sensor calibration.",
        "achievements": "PCB etched, MOSFET gate drivers tested successfully.",
        "challenges": "Current sensor noise at low loads.",
        "is_prototype_built": "false"
    }

    prog_res = client.post(f"/api/projects/{proj_id}/progress", data=data, files=files, headers=hos_headers)
    assert prog_res.status_code == 201, f"Progress submit failed: {prog_res.text}"
    update_info = prog_res.json()
    update_id = update_info["id"]
    print(f"Progress Report Submitted: UpdateID={update_id}, status={update_info['status_reported']}")
    assert update_info["has_attachment"] is True

    print("\n--- STEP 7: Submit Milestone: Functional Prototype Built ---")
    milestone_res = client.post(
        f"/api/projects/{proj_id}/progress",
        json={
            "status_reported": "Functional Prototype Built",
            "remarks": "Complete working prototype built and tested with 24V battery bank.",
            "achievements": "Full closed-loop telemetry working.",
            "is_prototype_built": True
        },
        headers=hos_headers
    )
    assert milestone_res.status_code == 201
    detail_res = client.get(f"/api/projects/{proj_id}", headers=hos_headers)
    assert detail_res.status_code == 200
    detail = detail_res.json()
    assert detail["status"] == "Functional Prototype Built"
    assert detail["prototype_built_milestone"] is True
    assert detail["prototype_built_at"] is not None
    print(f"Milestone Confirmed: status={detail['status']}, milestone={detail['prototype_built_milestone']}")

    print("\n--- STEP 8: Verify Private Attachment Security & Access Controls ---")
    # 1. HoS can download
    dl_hos = client.get(f"/api/projects/{proj_id}/progress/{update_id}/attachment", headers=hos_headers)
    assert dl_hos.status_code == 200 and dl_hos.content == dummy_pdf
    print("HoS authenticated download: OK (200)")

    # 2. Principal can download
    dl_princ = client.get(f"/api/projects/{proj_id}/progress/{update_id}/attachment", headers=princ_headers)
    assert dl_princ.status_code == 200 and dl_princ.content == dummy_pdf
    print("Principal authenticated download: OK (200)")

    # 3. Unauthenticated user blocked (using separate unauthenticated client without session cookie)
    anon_client = httpx.Client(base_url=BASE_URL, timeout=10.0)
    dl_anon = anon_client.get(f"/api/projects/{proj_id}/progress/{update_id}/attachment")
    assert dl_anon.status_code == 401
    print("Unauthenticated download blocked: OK (401)")

    # 4. Direct public static access blocked (404)
    raw_disk_subpath = update_info["attachment_path"].replace("\\", "/")
    static_attempt = anon_client.get(f"/{raw_disk_subpath}")
    assert static_attempt.status_code == 404
    print("Direct public static access blocked: OK (404 Not Found)")

    print("\n--- STEP 9: Public Project Verification ---")
    pub_res = client.get(f"/api/public/projects/{perm_id}")
    assert pub_res.status_code == 200
    pub_data = pub_res.json()
    assert pub_data["title"] == create_payload["title"]
    assert "problem_statement" not in pub_data  # Privacy allowlist verified
    print(f"Public API OK: Title='{pub_data['title']}', Student Names={pub_data['student_names']}")

    print("\n=======================================================")
    print("ALL 9 PHASE 6 LIVE VERIFICATION CHECKS PASSED PERFECTLY!")
    print("=======================================================")

if __name__ == "__main__":
    run_verification()
