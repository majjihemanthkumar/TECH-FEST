import re
import pytest
from datetime import datetime, timezone, timedelta
from fastapi.testclient import TestClient
from sqlalchemy.orm import Session

from app.core.security import RoleEnum
from app.models.project import Project, LifecycleStatusEnum, ProjectSubmissionVersion
from app.models.validator import ProjectValidatorAssignment, ProjectValidationHistory
from app.services.validator_service import ValidatorService


def get_auth_headers(client: TestClient, email: str, password: str = "SecurePass123!") -> dict:
    resp = client.post("/api/auth/login", json={"email": email, "password": password})
    assert resp.status_code == 200, f"Login failed for {email}: {resp.text}"
    token = resp.json()["access_token"]
    return {"Authorization": f"Bearer {token}"}


def make_project_payload(title="Autonomous Drone Sprayer"):
    return {
        "title": title,
        "problem_statement": "Manual pesticide spraying exposes farmers to toxicity and uneven crop distribution.",
        "proposed_solution": "Autonomous quadcopter payload delivery mechanism with computer vision obstacle avoidance.",
        "objectives": "1. Uniform spray coverage; 2. Eliminate human chemical exposure.",
        "abstract": "Precision agricultural drone for targeted biochemical pesticide application.",
        "discipline": "Computer Science & Engineering",
        "is_declaration_accepted": True,
        "mentor": {
            "full_name": "Prof. R. V. Hegde",
            "designation": "HOD / Lecturer",
            "department": "Computer Science",
            "email": "hegde@poly.edu",
            "phone": "+91 98450 77889"
        },
        "students": [
            {
                "full_name": f"Student {i}",
                "enrollment_no": f"26CS0{i}",
                "semester": "6th Sem",
                "email": f"student{i}@poly.edu",
                "phone": f"+91 900000000{i}",
                "sequence_order": i
            }
            for i in range(1, 4)
        ]
    }


def create_and_principal_approve_project(client: TestClient, title="Autonomous Drone Sprayer") -> int:
    hos_headers = get_auth_headers(client, "hos.cs@gpt01.ac.in")
    prin_headers = get_auth_headers(client, "principal@gpt01.ac.in")

    create_resp = client.post("/api/projects", headers=hos_headers, json=make_project_payload(title=title))
    assert create_resp.status_code == 201
    proj_id = create_resp.json()["id"]

    sub_resp = client.post(f"/api/projects/{proj_id}/submit", headers=hos_headers)
    assert sub_resp.status_code == 200

    review_resp = client.post(
        f"/api/projects/{proj_id}/principal-review",
        headers=prin_headers,
        json={"action": "APPROVE", "remarks": "Approved by Principal"}
    )
    assert review_resp.status_code == 200
    assert review_resp.json()["status"] == LifecycleStatusEnum.PENDING_VALIDATOR_REVIEW.value
    return proj_id


def test_initial_submission_creates_version_1_snapshot(client: TestClient, seeded_data: dict, db_session: Session):
    """
    Step 3 Verification:
    HoS project submission automatically snapshots the proposal as Version 1 (ProjectSubmissionVersion).
    """
    proj_id = create_and_principal_approve_project(client, "AI Sorting Conveyor")

    # Verify ProjectSubmissionVersion in DB
    versions = db_session.query(ProjectSubmissionVersion).filter(
        ProjectSubmissionVersion.project_id == proj_id
    ).all()
    assert len(versions) == 1
    v1 = versions[0]
    assert v1.version_number == 1
    assert v1.is_current is True
    assert v1.title == "AI Sorting Conveyor"
    assert "Student 1" in v1.students_snapshot
    assert "Prof. R. V. Hegde" in (v1.mentor_snapshot or "")


def test_version_retrieval_api_endpoints(client: TestClient, seeded_data: dict):
    """
    Step 3 Verification:
    Validator and authorized roles can retrieve submission version listings and detailed snapshots.
    """
    proj_id = create_and_principal_approve_project(client, "Robotic Arm Armature")
    val_headers = get_auth_headers(client, "validator1@polytechfest.in")

    # 1. List versions
    list_resp = client.get(f"/api/validators/projects/{proj_id}/versions", headers=val_headers)
    assert list_resp.status_code == 200
    v_list = list_resp.json()
    assert len(v_list) == 1
    assert v_list[0]["version_number"] == 1
    assert v_list[0]["is_current"] is True

    # 2. Get specific version detail
    detail_resp = client.get(f"/api/validators/projects/{proj_id}/versions/1", headers=val_headers)
    assert detail_resp.status_code == 200
    v_detail = detail_resp.json()
    assert v_detail["version_number"] == 1
    assert v_detail["title"] == "Robotic Arm Armature"
    assert len(v_detail["students"]) == 3
    assert v_detail["mentor"] is not None
    assert v_detail["mentor"]["full_name"] == "Prof. R. V. Hegde"

    # 3. Requesting non-existent version returns 404
    bad_v = client.get(f"/api/validators/projects/{proj_id}/versions/99", headers=val_headers)
    assert bad_v.status_code == 404


def test_atomic_review_claim_locking_and_conflict_resolution(client: TestClient, seeded_data: dict):
    """
    Step 3 Verification (DEC-026):
    - Assigned validator can claim exclusive 30-minute review lease.
    - Another validator claiming or submitting review on locked project receives HTTP 409 Conflict.
    - Unlocked / released project can be claimed.
    """
    proj_id = create_and_principal_approve_project(client, "Solar Water Purifier")
    val1_headers = get_auth_headers(client, "validator1@polytechfest.in")
    val2_headers = get_auth_headers(client, "validator2@polytechfest.in")
    admin_headers = get_auth_headers(client, "admin@polytechfest.in")

    # Give Validator 2 coverage for zone_bc so they are an authorized co-validator in the zone
    val2 = seeded_data["validator_2"]
    zone_bc = seeded_data["zone_bc"]
    client.put(
        f"/api/validators/admin/{val2.id}/zones",
        headers=admin_headers,
        json={"zone_ids": [seeded_data["zone_nz"].id, zone_bc.id]}
    )

    # Step 1: Validator 1 claims lock
    claim_resp = client.post(f"/api/validators/projects/{proj_id}/claim", headers=val1_headers)
    assert claim_resp.status_code == 200
    claim_data = claim_resp.json()
    assert claim_data["is_locked"] is True
    assert claim_data["claimed_by_name"] == "Validator BC (Eng. Expert)"
    assert claim_data["lock_expires_at"] is not None

    # Step 2: Validator 2 attempts to claim while locked -> 409 Conflict
    conflict_claim = client.post(f"/api/validators/projects/{proj_id}/claim", headers=val2_headers)
    assert conflict_claim.status_code == 409
    assert "locked for review by" in conflict_claim.json()["detail"]

    # Step 3: Validator 2 attempts to submit review while locked by Validator 1 -> 409 Conflict
    conflict_review = client.post(
        f"/api/validators/projects/{proj_id}/review",
        headers=val2_headers,
        json={"action": "APPROVE", "remarks": "Looks great"}
    )
    assert conflict_review.status_code == 409
    assert "locked for review by" in conflict_review.json()["detail"]

    # Step 4: Validator 1 can renew lock (+30 mins)
    renew_resp = client.post(f"/api/validators/projects/{proj_id}/renew-lock", headers=val1_headers)
    assert renew_resp.status_code == 200
    assert renew_resp.json()["is_locked"] is True

    # Step 5: Validator 2 cannot release Validator 1's lock -> 403 Forbidden
    unauth_release = client.post(f"/api/validators/projects/{proj_id}/release-lock", headers=val2_headers)
    assert unauth_release.status_code == 403

    # Step 6: Validator 1 explicitly releases lock
    rel_resp = client.post(f"/api/validators/projects/{proj_id}/release-lock", headers=val1_headers)
    assert rel_resp.status_code == 200
    assert rel_resp.json()["is_locked"] is False


def test_validator_decision_records_immutable_history_ledger(client: TestClient, seeded_data: dict, db_session: Session):
    """
    Step 3 Verification (Report v1.2 §9.4.2 & FRS Analysis §5):
    Review decisions must write an immutable record to ProjectValidationHistory and auto-release review lock.
    """
    proj_id = create_and_principal_approve_project(client, "Hybrid EV Inverter")
    val1_headers = get_auth_headers(client, "validator1@polytechfest.in")

    # Claim review lock
    client.post(f"/api/validators/projects/{proj_id}/claim", headers=val1_headers)

    # Submit RETURN_FOR_CORRECTION
    review_resp = client.post(
        f"/api/validators/projects/{proj_id}/review",
        headers=val1_headers,
        json={
            "action": "RETURN_FOR_CORRECTION",
            "remarks": "Inverter schematic lacks overload protection circuit. Please revise."
        }
    )
    assert review_resp.status_code == 200
    res_data = review_resp.json()
    assert res_data["status"] == LifecycleStatusEnum.RETURNED_FOR_CORRECTION.value

    # Verify lock auto-released
    assignment = db_session.query(ProjectValidatorAssignment).filter(
        ProjectValidatorAssignment.project_id == proj_id,
        ProjectValidatorAssignment.is_active == True
    ).first()
    assert assignment.claimed_by_validator_id is None
    assert assignment.lock_expires_at is None

    # Verify ProjectValidationHistory created
    histories = db_session.query(ProjectValidationHistory).filter(
        ProjectValidationHistory.project_id == proj_id
    ).all()
    assert len(histories) == 1
    h1 = histories[0]
    assert h1.review_cycle_number == 1
    assert h1.decision == "RETURN_FOR_CORRECTION"
    assert "Inverter schematic lacks overload protection" in h1.remarks_text

    # Verify history API endpoint
    api_hist = client.get(f"/api/validators/projects/{proj_id}/history", headers=val1_headers)
    assert api_hist.status_code == 200
    hist_json = api_hist.json()
    assert len(hist_json) == 1
    assert hist_json[0]["review_cycle_number"] == 1
    assert hist_json[0]["decision"] == "RETURN_FOR_CORRECTION"
    assert hist_json[0]["validator_name"] == "Validator BC (Eng. Expert)"


def test_hos_resubmission_increments_version_and_preserves_ledger(client: TestClient, seeded_data: dict, db_session: Session):
    """
    Step 3 Verification (DEC-027 & FRS Analysis §6, §10):
    - HoS resubmission bypasses principal approval and routes back to Validator as Version 2 snapshot.
    - Historical validation ledger remains untouched and increments to review cycle 2 upon second review.
    """
    proj_id = create_and_principal_approve_project(client, "Biogas Power Unit")
    val1_headers = get_auth_headers(client, "validator1@polytechfest.in")
    hos_headers = get_auth_headers(client, "hos.cs@gpt01.ac.in")

    # Cycle 1 Review: RETURN_FOR_CORRECTION
    client.post(
        f"/api/validators/projects/{proj_id}/review",
        headers=val1_headers,
        json={"action": "RETURN_FOR_CORRECTION", "remarks": "Need safety sensor specification."}
    )

    # HoS updates project problem statement and resubmits
    client.put(
        f"/api/projects/{proj_id}",
        headers=hos_headers,
        json={
            "title": "Biogas Power Unit v2",
            "problem_statement": "Methane gas leakage poses explosion risks without active sniffing sensors.",
            "proposed_solution": "Low-cost MQ-4 sensor array connected to ESP32 with solenoid valve cutoff.",
            "objectives": "1. Detect methane leaks <200ppm; 2. Auto-trip gas flow within 500ms.",
            "abstract": "Enhanced biogas power generation safety module with active cutoff.",
            "discipline": "Computer Science & Engineering"
        }
    )

    resub_resp = client.post(f"/api/projects/{proj_id}/submit", headers=hos_headers)
    assert resub_resp.status_code == 200
    # Status immediately transitions back to PENDING_VALIDATOR_REVIEW per Directive A4
    assert resub_resp.json()["status"] == LifecycleStatusEnum.PENDING_VALIDATOR_REVIEW.value

    # Verify 2 ProjectSubmissionVersion snapshots exist
    versions = db_session.query(ProjectSubmissionVersion).filter(
        ProjectSubmissionVersion.project_id == proj_id
    ).order_by(ProjectSubmissionVersion.version_number.asc()).all()
    assert len(versions) == 2
    assert versions[0].version_number == 1
    assert versions[0].is_current is False
    assert versions[1].version_number == 2
    assert versions[1].is_current is True
    assert versions[1].title == "Biogas Power Unit v2"

    # Cycle 2 Review: APPROVE
    review2_resp = client.post(
        f"/api/validators/projects/{proj_id}/review",
        headers=val1_headers,
        json={"action": "APPROVE", "remarks": "Safety module design is sound. Approved for prototyping."}
    )
    assert review2_resp.status_code == 200
    assert review2_resp.json()["status"] == LifecycleStatusEnum.APPROVED_FOR_DEVELOPMENT.value

    # Verify both history ledger entries exist in chronological sequence
    histories = db_session.query(ProjectValidationHistory).filter(
        ProjectValidationHistory.project_id == proj_id
    ).order_by(ProjectValidationHistory.review_cycle_number.asc()).all()
    assert len(histories) == 2
    assert histories[0].review_cycle_number == 1
    assert histories[0].decision == "RETURN_FOR_CORRECTION"
    assert histories[1].review_cycle_number == 2
    assert histories[1].decision == "APPROVE"


def test_queue_aging_and_sla_metrics_calculation(client: TestClient, seeded_data: dict, db_session: Session):
    """
    Step 3 Verification (DEC-023 / FIND-025):
    - SLA categories: Fresh (<24h), Attention (24-48h), Overdue (>48h).
    - API returns aggregate metrics and per-project SLA status.
    """
    val1_headers = get_auth_headers(client, "validator1@polytechfest.in")

    # Create 3 projects
    p1 = create_and_principal_approve_project(client, "Fresh Project Alpha")
    p2 = create_and_principal_approve_project(client, "Attention Project Beta")
    p3 = create_and_principal_approve_project(client, "Overdue Project Gamma")

    now = datetime.now(timezone.utc)

    # Manually adjust assigned_at to simulate queue aging in db_session
    a2 = db_session.query(ProjectValidatorAssignment).filter(
        ProjectValidatorAssignment.project_id == p2,
        ProjectValidatorAssignment.is_active == True
    ).first()
    a2.assigned_at = now - timedelta(hours=30)  # Attention: 24h - 48h

    a3 = db_session.query(ProjectValidatorAssignment).filter(
        ProjectValidatorAssignment.project_id == p3,
        ProjectValidatorAssignment.is_active == True
    ).first()
    a3.assigned_at = now - timedelta(hours=55)  # Overdue: >48h

    db_session.commit()

    # Query SLA metrics endpoint
    sla_resp = client.get("/api/validators/sla-metrics", headers=val1_headers)
    assert sla_resp.status_code == 200
    metrics = sla_resp.json()
    assert metrics["fresh_count"] >= 1
    assert metrics["attention_count"] >= 1
    assert metrics["overdue_count"] >= 1
    assert metrics["sla_threshold_hours"] == 48

    # Query my-projects list and verify enriched SLA tags
    list_resp = client.get("/api/validators/my-projects", headers=val1_headers)
    assert list_resp.status_code == 200
    projects = {p["id"]: p for p in list_resp.json()}

    assert projects[p1]["sla_status"] == "FRESH"
    assert projects[p2]["sla_status"] == "ATTENTION"
    assert projects[p3]["sla_status"] == "OVERDUE"
    assert projects[p3]["hours_in_queue"] >= 54


def test_unauthorized_access_to_step3_actions(client: TestClient, seeded_data: dict):
    """
    Step 3 RBAC Verification:
    - HoS and unauthenticated callers are prohibited from review claim locks and SLA metrics.
    """
    proj_id = create_and_principal_approve_project(client, "Security Check Project")
    hos_headers = get_auth_headers(client, "hos.cs@gpt01.ac.in")

    # HoS cannot claim review lock
    claim_resp = client.post(f"/api/validators/projects/{proj_id}/claim", headers=hos_headers)
    assert claim_resp.status_code == 403

    # HoS cannot release review lock
    rel_resp = client.post(f"/api/validators/projects/{proj_id}/release-lock", headers=hos_headers)
    assert rel_resp.status_code == 403

    # HoS cannot access SLA metrics
    sla_resp = client.get("/api/validators/sla-metrics", headers=hos_headers)
    assert sla_resp.status_code == 403

    # Unauthenticated callers receive 401
    client.cookies.clear()
    assert client.post(f"/api/validators/projects/{proj_id}/claim").status_code == 401
    assert client.get(f"/api/validators/sla-metrics").status_code == 401
