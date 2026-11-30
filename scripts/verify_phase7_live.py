import os
import sys
import io
from datetime import datetime, date, timedelta
import httpx

BASE_URL = os.environ.get("POLYFEST_BASE_URL", "http://127.0.0.1:8000")


def run_phase7_live_verification():
    client = httpx.Client(base_url=BASE_URL, timeout=15.0)

    print("=======================================================")
    print("POLY TECHFEST 2026–27: PHASE 7 LIVE SYSTEM VERIFICATION")
    print("=======================================================")

    print("\n--- STEP 1: Verify API Health & Live Server State ---")
    res = client.get("/health")
    assert res.status_code == 200, f"Health check failed: {res.status_code}"
    print("Server Health OK:", res.json())

    print("\n--- STEP 2: Authenticate Super Admin ---")
    sa_login = client.post("/api/auth/login", json={"email": "superadmin@polytechfest.in", "password": "DevPassword2026!"})
    if sa_login.status_code != 200:
        sa_login = client.post("/api/auth/login", json={"email": "superadmin@polytechfest.in", "password": "SecurePass123!"})
    assert sa_login.status_code == 200, f"Super Admin login failed: {sa_login.text}"
    sa_token = sa_login.json()["access_token"]
    sa_headers = {"Authorization": f"Bearer {sa_token}"}
    print("Super Admin authenticated successfully.")

    print("\n--- STEP 3: Discover Active Users (HoS, Principal, Zonal Principal) ---")
    users_res = client.get("/api/admin/users", headers=sa_headers)
    assert users_res.status_code == 200
    users = users_res.json()

    # Discover HoS
    hos_candidates = [u for u in users if u.get("role") == "HOS" and u.get("is_active")]
    assert len(hos_candidates) > 0, "No active HoS found."
    hos_user = hos_candidates[0]
    inst_id = hos_user["institution_id"]

    # Discover Institutional Principal
    princ_candidates = [u for u in users if u.get("role") == "PRINCIPAL" and u.get("institution_id") == inst_id and u.get("is_active")]
    assert len(princ_candidates) > 0, "No active Principal found."
    princ_user = princ_candidates[0]

    # Discover Zonal Hosting Principal
    zp_candidates = [u for u in users if u.get("role") == "ZONAL_PRINCIPAL" and u.get("is_active")]
    assert len(zp_candidates) > 0, "No active Zonal Hosting Principal found."
    zp_user = zp_candidates[0]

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
        r = client.post("/api/auth/login", json={"email": princ_user["email"], "password": pwd})
        if r.status_code == 200:
            princ_token = r.json()["access_token"]
            break
    assert princ_token, f"Principal login failed for {princ_user['email']}"
    princ_headers = {"Authorization": f"Bearer {princ_token}"}
    print(f"Principal ({princ_user['email']}) authenticated.")

    # Authenticate Zonal Hosting Principal
    zp_token = ""
    for pwd in ["ZonalPassword123!", "DevPassword2026!", "SecurePass123!"]:
        r = client.post("/api/auth/login", json={"email": zp_user["email"], "password": pwd})
        if r.status_code == 200:
            zp_token = r.json()["access_token"]
            break
    assert zp_token, f"Zonal Principal login failed for {zp_user['email']}"
    zp_headers = {"Authorization": f"Bearer {zp_token}"}
    print(f"Zonal Hosting Principal ({zp_user['email']}) authenticated for Zone #{zp_user.get('assigned_zone_id')}.")

    print("\n--- STEP 4: Configure Live Zonal Event with 7-Day Window Enforcement ---")
    active_ed_res = client.get("/api/admin/editions", headers=sa_headers)
    ed_id = active_ed_res.json()[0]["id"]
    zone_id = zp_user["assigned_zone_id"]

    event_date = date.today() + timedelta(days=20)
    open_date = event_date - timedelta(days=7)

    # Valid event payload opening exactly 7 calendar days before
    event_payload = {
        "edition_id": ed_id,
        "zone_id": zone_id,
        "event_type": "ZONAL",
        "name": f"Live Regional Zonal Techfest 2026 ({event_date})",
        "event_date": str(event_date),
        "registration_opens_at": f"{open_date}T00:00:00",
        "registration_closes_at": f"{event_date - timedelta(days=2)}T23:59:59",
        "required_jury_count": 2,
    }
    ev_res = client.post("/api/admin/events", json=event_payload, headers=sa_headers)
    assert ev_res.status_code == 201
    live_event = ev_res.json()
    event_id = live_event["id"]
    print(f"Zonal Event Created: ID={event_id}, Name='{live_event['name']}', EventDate={live_event['event_date']}")

    # Verify that trying to create an event with 10-day opening fails
    bad_event_payload = dict(event_payload)
    bad_event_payload["name"] = "Bad 10-day Window Event"
    bad_event_payload["registration_opens_at"] = f"{event_date - timedelta(days=10)}T00:00:00"
    bad_res = client.post("/api/admin/events", json=bad_event_payload, headers=sa_headers)
    assert bad_res.status_code == 400
    print("7-Calendar-Day opening enforcement verified (invalid 10-day window correctly blocked with HTTP 400).")

    print("\n--- STEP 5: Create, Approve, and Progress Project to Prototype Built ---")
    create_proj_payload = {
        "title": "Live Autonomous Solar Water Purifier",
        "problem_statement": "Contaminated drinking water in remote villages lacking power grid access.",
        "proposed_solution": "Photocatalytic water purification driven by an automated MPPT solar array.",
        "objectives": "1. 99.9% pathogen elimination; 2. 500 liters/day automated throughput.",
        "abstract": "This project implements an autonomous solar-powered water filtration device with real-time turbidity sensing.",
        "discipline": "Computer Science & Engineering",
        "is_declaration_accepted": True,
        "mentor": {
            "full_name": "Dr. V. N. Rao",
            "designation": "Selection Grade Lecturer",
            "department": "Computer Science",
            "email": "vnrao@gpt.ac.in",
            "phone": "+91 98450 99887"
        },
        "students": [
            {"full_name": "Karthik Gowda", "enrollment_no": f"26CS70_{int(datetime.now().timestamp()) % 1000}", "semester": "6th Sem", "sequence_order": 1},
            {"full_name": "Pooja Hegde", "enrollment_no": f"26CS71_{int(datetime.now().timestamp()) % 1000}", "semester": "6th Sem", "sequence_order": 2},
            {"full_name": "Manjunath K", "enrollment_no": f"26CS72_{int(datetime.now().timestamp()) % 1000}", "semester": "6th Sem", "sequence_order": 3}
        ]
    }
    p_res = client.post("/api/projects", json=create_proj_payload, headers=hos_headers)
    assert p_res.status_code == 201
    live_proj = p_res.json()
    proj_id = live_proj["id"]
    print(f"Project Draft Created: ID={proj_id}, Title='{live_proj['title']}'")

    # HoS submits for Principal Review
    sub_res = client.post(f"/api/projects/{proj_id}/submit", headers=hos_headers)
    assert sub_res.status_code == 200

    # Principal Approves
    appr_res = client.post(f"/api/projects/{proj_id}/principal-review", json={"action": "APPROVE", "remarks": "Approved for Techfest fabrication"}, headers=princ_headers)
    assert appr_res.status_code == 200
    live_proj = appr_res.json()
    permanent_id = live_proj["permanent_project_id"]
    print(f"Project Approved: Permanent ID={permanent_id}")

    # Check eligibility BEFORE prototype is built -> must be ineligible
    elig_pre = client.get(f"/api/events/eligibility/{proj_id}", headers=hos_headers)
    assert elig_pre.status_code == 200
    assert elig_pre.json()["is_eligible"] is False
    assert any("Prototype Built milestone has not been recorded" in r for r in elig_pre.json()["reasons"])
    print("Eligibility Gate Verified: Ineligible before prototype built milestone.")

    # HoS Submits Prototype Built Milestone
    milestone_res = client.post(
        f"/api/projects/{proj_id}/progress",
        json={
            "status_reported": "Functional Prototype Built",
            "remarks": "Completed chassis assembly, solar wiring, and successful water flow filtration tests.",
            "achievements": "Hardware operational with 99.8% turbidity reduction.",
            "is_prototype_built": True,
        },
        headers=hos_headers,
    )
    assert milestone_res.status_code == 201, f"Milestone submit failed: {milestone_res.text}"
    print("Milestone Recorded: Functional Prototype Built achieved.")

    print("\n--- STEP 6: Execute Official Zonal Event Registration ---")
    # For live test registration, configure event window to be currently open
    active_now_event = {
        "edition_id": ed_id,
        "zone_id": zone_id,
        "event_type": "ZONAL",
        "name": f"Current Active Zonal Techfest ({date.today()})",
        "event_date": str(date.today() + timedelta(days=7)),
        "registration_opens_at": f"{date.today()}T00:00:00",
        "registration_closes_at": f"{date.today() + timedelta(days=5)}T23:59:59",
        "required_jury_count": 2,
    }
    act_res = client.post("/api/admin/events", json=active_now_event, headers=sa_headers)
    assert act_res.status_code == 201
    active_event_id = act_res.json()["id"]
    print(f"Active Zonal Event Ready: ID={active_event_id}")

    # Check eligibility now -> Must be ELIGIBLE
    elig_post = client.get(f"/api/events/eligibility/{proj_id}?event_id={active_event_id}", headers=hos_headers)
    assert elig_post.status_code == 200
    assert elig_post.json()["is_eligible"] is True, f"Eligibility failed: {elig_post.json()}"
    print("Eligibility Gate Verified: Project is ELIGIBLE for active zonal event.")

    # Submit official registration with deck and nomination letter
    deck_data = b"%PDF-1.4 Mock Presentation Deck for Poly Techfest 2026"
    nom_data = b"%PDF-1.4 Institutional Nomination Letter signed by Principal"

    reg_data = {
        "event_id": str(active_event_id),
        "project_id": str(proj_id),
        "declaration_confirmed": "true",
        "special_equipment_requirements": "Single phase 230V AC socket, water drainage outlet",
        "space_setup_requirements": "Standard table + 1 poster display board",
    }
    reg_files = {
        "presentation_deck": ("deck.pdf", io.BytesIO(deck_data), "application/pdf"),
        "nomination_doc": ("nomination.pdf", io.BytesIO(nom_data), "application/pdf"),
    }
    reg_res = client.post("/api/events/register", data=reg_data, files=reg_files, headers=hos_headers)
    assert reg_res.status_code == 201
    reg = reg_res.json()
    reg_id = reg["id"]
    assert reg["registration_status"] == "REGISTERED"
    assert reg["has_presentation_deck"] is True
    assert reg["has_nomination_doc"] is True
    print(f"Official Registration Recorded: RegID={reg_id}, Status='{reg['registration_status']}'")

    print("\n--- STEP 7: Verify Duplicate Registration Block ---")
    dup_res = client.post("/api/events/register", data=reg_data, headers=hos_headers)
    assert dup_res.status_code == 400
    assert "already registered" in dup_res.json()["detail"].lower()
    print("Duplicate registration prevention verified: Second registration blocked with HTTP 400.")

    print("\n--- STEP 8: Verify Secure Attachment Downloads & Access Scoping ---")
    # In-scope HoS can download deck
    dl_hos = client.get(f"/api/events/registrations/{reg_id}/attachments/deck", headers=hos_headers)
    assert dl_hos.status_code == 200
    print("In-scope HoS attachment download: OK (HTTP 200)")

    # Unauthenticated download blocked (using clean client without session cookie)
    unauth_client = httpx.Client(base_url=BASE_URL, timeout=10.0)
    dl_unauth = unauth_client.get(f"/api/events/registrations/{reg_id}/attachments/deck")
    assert dl_unauth.status_code == 401, f"Expected 401, got {dl_unauth.status_code}"
    print("Unauthenticated attachment download: OK (HTTP 401 Unauthorized)")

    # Direct static path access blocked (private isolation)
    direct_res = client.get(f"/uploads/private/registrations/{proj_id}/deck.pdf")
    assert direct_res.status_code == 404
    print("Direct public access to private attachments: OK (HTTP 404 Not Found)")

    print("\n--- STEP 9: Zonal Hosting Principal Operations & Team Check-In ---")
    # Zonal Hosting Principal lists registrations
    zp_list = client.get("/api/events/registrations", headers=zp_headers)
    assert zp_list.status_code == 200
    zp_regs = zp_list.json()
    assert any(r["id"] == reg_id for r in zp_regs)
    print(f"Zonal Hosting Principal view verified: {len(zp_regs)} registered project(s) in assigned zone.")

    # Zonal Hosting Principal checks in the team and allocates stall
    checkin_payload = {
        "is_checked_in": True,
        "stall_number": "STALL-ZN-204"
    }
    chk_res = client.post(f"/api/events/registrations/{reg_id}/check-in", json=checkin_payload, headers=zp_headers)
    assert chk_res.status_code == 200
    chk_data = chk_res.json()
    assert chk_data["is_checked_in"] is True
    assert chk_data["stall_number"] == "STALL-ZN-204"
    assert chk_data["checked_in_at"] is not None
    print(f"Event Day Check-in Verified: Checked-in={chk_data['is_checked_in']}, Stall='{chk_data['stall_number']}'")

    print("\n=======================================================")
    print("ALL 9 PHASE 7 LIVE SYSTEM VERIFICATION CHECKS PASSED!")
    print("=======================================================")


if __name__ == "__main__":
    run_phase7_live_verification()
