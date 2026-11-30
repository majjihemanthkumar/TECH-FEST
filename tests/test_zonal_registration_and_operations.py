import io
import pytest
from datetime import datetime, date, timedelta, timezone
from fastapi.testclient import TestClient
from sqlalchemy.orm import Session

from app.core.security import create_access_token, RoleEnum
from app.models.event import Event, EventRegistration, EventTypeEnum
from app.models.project import Project, StudentMember, Mentor, LifecycleStatusEnum
from app.services.event_service import EventService, IST


def test_zonal_event_scheduling_7_day_window_enforcement(client: TestClient, db_session: Session, seeded_data: dict):
    """
    REQ-022: Zonal event registration window opens exactly 7 calendar days before event start in IST.
    Any attempt to configure an opening date other than 7 calendar days before event start must fail (HTTP 400).
    """
    token = create_access_token(data={"sub": str(seeded_data["super_admin"].id), "role": RoleEnum.SUPER_ADMIN.value})
    headers = {"Authorization": f"Bearer {token}"}

    edition_id = seeded_data["edition"].id
    zone_id = seeded_data["zone_bc"].id

    event_date = date(2026, 12, 10)
    expected_open_date = event_date - timedelta(days=7)  # 2026-12-03

    # Case A: Exactly 7 calendar days before -> 201 Created
    valid_payload = {
        "edition_id": edition_id,
        "zone_id": zone_id,
        "event_type": "ZONAL",
        "name": "Vijayawada Central Zonal Techfest 2026",
        "event_date": str(event_date),
        "registration_opens_at": datetime(2026, 12, 3, 0, 0, 0, tzinfo=IST).isoformat(),
        "registration_closes_at": datetime(2026, 12, 8, 23, 59, 59, tzinfo=IST).isoformat(),
        "required_jury_count": 2,
    }
    res_valid = client.post("/api/admin/events", json=valid_payload, headers=headers)
    assert res_valid.status_code == 201
    assert res_valid.json()["name"] == "Vijayawada Central Zonal Techfest 2026"

    # Case B: 10 calendar days before (violation of FRS 7-day rule) -> 400 Bad Request
    invalid_payload = dict(valid_payload)
    invalid_payload["name"] = "Invalid 10-day Event"
    invalid_payload["registration_opens_at"] = datetime(2026, 11, 30, 0, 0, 0, tzinfo=IST).isoformat()
    res_inv = client.post("/api/admin/events", json=invalid_payload, headers=headers)
    assert res_inv.status_code == 400
    assert "Per FRS §9.2, Zonal registration window must open exactly 7 calendar days" in res_inv.json()["detail"]


def test_zonal_eligibility_gating_prototype_milestone(client: TestClient, db_session: Session, seeded_data: dict):
    """
    REQ-019 & REQ-023: Project cannot register without Functional Prototype Built milestone.
    """
    hos = seeded_data["hos_cs_1"]
    token = create_access_token(data={"sub": str(hos.id), "role": RoleEnum.HOS.value})
    headers = {"Authorization": f"Bearer {token}"}

    # Create approved project without prototype built milestone
    proj = Project(
        edition_id=seeded_data["edition"].id,
        institution_id=seeded_data["inst_1"].id,
        department_id=seeded_data["dept_cs_1"].id,
        hos_user_id=hos.id,
        permanent_project_id="26-PTC-BC-091",
        title="Automated Irrigation System",
        problem_statement="Water wastage in agriculture",
        proposed_solution="Smart sensor valve control",
        objectives="Save 40% water",
        abstract="Executive abstract text",
        discipline="Computer Science",
        status=LifecycleStatusEnum.APPROVED_FOR_DEVELOPMENT.value,
        prototype_built_milestone=False,  # Not built
    )
    db_session.add(proj)
    db_session.flush()

    # Add 3 students and 1 mentor
    for i in range(1, 4):
        db_session.add(StudentMember(project_id=proj.id, full_name=f"Student {i}", enrollment_no=f"REG-09{i}", sequence_order=i))
    db_session.add(Mentor(project_id=proj.id, full_name="Faculty Mentor"))
    db_session.commit()

    # Check eligibility endpoint
    res = client.get(f"/api/events/eligibility/{proj.id}", headers=headers)
    assert res.status_code == 200
    data = res.json()
    assert data["is_eligible"] is False
    assert any("Functional Prototype Built milestone has not been recorded" in r for r in data["reasons"])

    # Attempt to register via POST -> must fail with 400
    reg_form = {
        "event_id": str(seeded_data["event_bc"].id),
        "project_id": str(proj.id),
        "declaration_confirmed": "true",
    }
    reg_res = client.post("/api/events/register", data=reg_form, headers=headers)
    assert reg_res.status_code == 400
    assert "Functional Prototype Built milestone" in reg_res.json()["detail"]


def test_zone_mismatch_and_district_mapping_validation(client: TestClient, db_session: Session, seeded_data: dict):
    """
    REQ-021 & REQ-023: Zone is derived automatically from district mapping.
    Projects from Northern Zone (NZ) cannot register for Vijayawada Central (BC) zonal event.
    """
    hos_nz = seeded_data["hos_cs_2"]  # Visakhapatnam -> Northern Zone (NZ)
    token = create_access_token(data={"sub": str(hos_nz.id), "role": RoleEnum.HOS.value})
    headers = {"Authorization": f"Bearer {token}"}

    proj_nz = Project(
        edition_id=seeded_data["edition"].id,
        institution_id=seeded_data["inst_2"].id,
        department_id=seeded_data["dept_cs_2"].id,
        hos_user_id=hos_nz.id,
        permanent_project_id="26-PTC-NZ-001",
        title="Wind Turbine Blade Monitor",
        problem_statement="Vibration fatigue",
        proposed_solution="Piezoelectric vibration harvester",
        objectives="Real-time alert",
        abstract="Executive abstract",
        discipline="Computer Science",
        status=LifecycleStatusEnum.READY_FOR_EXHIBITION.value,
        prototype_built_milestone=True,
    )
    db_session.add(proj_nz)
    db_session.flush()

    for i in range(1, 4):
        db_session.add(StudentMember(project_id=proj_nz.id, full_name=f"Student NZ {i}", sequence_order=i))
    db_session.add(Mentor(project_id=proj_nz.id, full_name="Mentor NZ"))
    db_session.commit()

    # Attempt to register Northern Zone project for Vijayawada Central (BC) event
    reg_form = {
        "event_id": str(seeded_data["event_bc"].id),
        "project_id": str(proj_nz.id),
        "declaration_confirmed": "true",
    }
    res = client.post("/api/events/register", data=reg_form, headers=headers)
    assert res.status_code == 400
    assert "does not match event zone" in res.json()["detail"]


def test_duplicate_registration_prevention(client: TestClient, db_session: Session, seeded_data: dict):
    """
    REQ-024: Compound unique constraint blocks duplicate project registration for the same event.
    """
    hos = seeded_data["hos_cs_1"]
    token = create_access_token(data={"sub": str(hos.id), "role": RoleEnum.HOS.value})
    headers = {"Authorization": f"Bearer {token}"}

    # Configure active registration window around today
    event_bc = seeded_data["event_bc"]
    event_bc.event_date = date.today() + timedelta(days=5)
    event_bc.registration_opens_at = datetime.now(timezone.utc) - timedelta(days=2)
    event_bc.registration_closes_at = datetime.now(timezone.utc) + timedelta(days=3)
    db_session.commit()

    # Project with prototype built
    proj = Project(
        edition_id=seeded_data["edition"].id,
        institution_id=seeded_data["inst_1"].id,
        department_id=seeded_data["dept_cs_1"].id,
        hos_user_id=hos.id,
        permanent_project_id="26-PTC-BC-092",
        title="Solar Powered Quadcopter",
        problem_statement="Short flight endurance",
        proposed_solution="Lightweight solar wings",
        objectives="Increase flight time by 200%",
        abstract="Executive abstract text",
        discipline="Computer Science",
        status=LifecycleStatusEnum.READY_FOR_EXHIBITION.value,
        prototype_built_milestone=True,
    )
    db_session.add(proj)
    db_session.flush()

    for i in range(1, 4):
        db_session.add(StudentMember(project_id=proj.id, full_name=f"Student {i}", sequence_order=i))
    db_session.add(Mentor(project_id=proj.id, full_name="Faculty Mentor"))
    db_session.commit()

    # First Registration -> Success 201
    reg_form = {
        "event_id": str(event_bc.id),
        "project_id": str(proj.id),
        "declaration_confirmed": "true",
        "special_equipment_requirements": "High voltage test bench",
        "space_setup_requirements": "Outdoor flight area",
    }
    deck_content = b"%PDF-1.4 Mock Presentation Deck Content"
    files = {
        "presentation_deck": ("deck.pdf", io.BytesIO(deck_content), "application/pdf"),
    }

    res1 = client.post("/api/events/register", data=reg_form, files=files, headers=headers)
    assert res1.status_code == 201
    reg_data = res1.json()
    assert reg_data["registration_status"] == "REGISTERED"
    assert reg_data["has_presentation_deck"] is True

    # Verify project status automatically transitioned to REGISTERED_FOR_ZONAL_EVENT
    db_session.refresh(proj)
    assert proj.status == LifecycleStatusEnum.REGISTERED_FOR_ZONAL_EVENT.value

    # Second Registration for the same event -> Blocked with 400 Bad Request
    res2 = client.post("/api/events/register", data=reg_form, headers=headers)
    assert res2.status_code == 400
    assert "already registered" in res2.json()["detail"].lower()


def test_private_attachment_protection_and_scope_guards(client: TestClient, db_session: Session, seeded_data: dict):
    """
    Private registration attachments (presentation decks / nomination letters)
    are protected by multi-tenant institutional and departmental scope guards.
    """
    hos_1 = seeded_data["hos_cs_1"]
    hos_nz = seeded_data["hos_cs_2"]
    token_hos1 = create_access_token(data={"sub": str(hos_1.id), "role": RoleEnum.HOS.value})
    token_hos_nz = create_access_token(data={"sub": str(hos_nz.id), "role": RoleEnum.HOS.value})

    event_bc = seeded_data["event_bc"]
    event_bc.event_date = date.today() + timedelta(days=5)
    event_bc.registration_opens_at = datetime.now(timezone.utc) - timedelta(days=2)
    event_bc.registration_closes_at = datetime.now(timezone.utc) + timedelta(days=3)
    db_session.commit()

    proj = Project(
        edition_id=seeded_data["edition"].id,
        institution_id=seeded_data["inst_1"].id,
        department_id=seeded_data["dept_cs_1"].id,
        hos_user_id=hos_1.id,
        permanent_project_id="26-PTC-BC-093",
        title="Confidential Drone AI",
        problem_statement="Obstacle avoidance",
        proposed_solution="LiDAR slam",
        objectives="Autonomous nav",
        abstract="Abstract",
        discipline="Computer Science",
        status=LifecycleStatusEnum.READY_FOR_EXHIBITION.value,
        prototype_built_milestone=True,
    )
    db_session.add(proj)
    db_session.flush()

    for i in range(1, 4):
        db_session.add(StudentMember(project_id=proj.id, full_name=f"Student {i}", sequence_order=i))
    db_session.add(Mentor(project_id=proj.id, full_name="Faculty Mentor"))
    db_session.commit()

    reg_form = {
        "event_id": str(event_bc.id),
        "project_id": str(proj.id),
        "declaration_confirmed": "true",
    }
    files = {
        "presentation_deck": ("deck.pdf", io.BytesIO(b"%PDF mock deck"), "application/pdf"),
    }
    res_reg = client.post("/api/events/register", data=reg_form, files=files, headers={"Authorization": f"Bearer {token_hos1}"})
    assert res_reg.status_code == 201
    reg_id = res_reg.json()["id"]

    # In-scope HoS can download attachment -> 200
    res_dl = client.get(f"/api/events/registrations/{reg_id}/attachments/deck", headers={"Authorization": f"Bearer {token_hos1}"})
    assert res_dl.status_code == 200

    # Cross-institution HoS is forbidden -> 403
    res_cross = client.get(f"/api/events/registrations/{reg_id}/attachments/deck", headers={"Authorization": f"Bearer {token_hos_nz}"})
    assert res_cross.status_code == 403

    # Unauthenticated download is unauthorized -> 401
    res_unauth = client.get(f"/api/events/registrations/{reg_id}/attachments/deck")
    assert res_unauth.status_code == 401


def test_zonal_hosting_principal_participant_management_and_checkin(client: TestClient, db_session: Session, seeded_data: dict):
    """
    REQ-025: Zonal Hosting Principal view restricted strictly to assigned zone.
    Can check-in teams and assign stall numbers.
    """
    zonal_principal = seeded_data["zonal_principal_bc"]
    token_zp = create_access_token(data={"sub": str(zonal_principal.id), "role": RoleEnum.ZONAL_PRINCIPAL.value})
    headers_zp = {"Authorization": f"Bearer {token_zp}"}

    event_bc = seeded_data["event_bc"]
    event_bc.event_date = date.today() + timedelta(days=5)
    event_bc.registration_opens_at = datetime.now(timezone.utc) - timedelta(days=2)
    event_bc.registration_closes_at = datetime.now(timezone.utc) + timedelta(days=3)
    db_session.commit()

    proj = Project(
        edition_id=seeded_data["edition"].id,
        institution_id=seeded_data["inst_1"].id,
        department_id=seeded_data["dept_cs_1"].id,
        hos_user_id=seeded_data["hos_cs_1"].id,
        permanent_project_id="26-PTC-BC-094",
        title="EV Battery Management",
        problem_statement="Overheating",
        proposed_solution="Immersion cooling",
        objectives="Optimal safety",
        abstract="Executive abstract",
        discipline="Computer Science",
        status=LifecycleStatusEnum.READY_FOR_EXHIBITION.value,
        prototype_built_milestone=True,
    )
    db_session.add(proj)
    db_session.flush()

    for i in range(1, 4):
        db_session.add(StudentMember(project_id=proj.id, full_name=f"Student {i}", sequence_order=i))
    db_session.add(Mentor(project_id=proj.id, full_name="Faculty Mentor"))
    db_session.commit()

    token_hos = create_access_token(data={"sub": str(seeded_data["hos_cs_1"].id), "role": RoleEnum.HOS.value})
    reg_form = {
        "event_id": str(event_bc.id),
        "project_id": str(proj.id),
        "declaration_confirmed": "true",
    }
    res_reg = client.post("/api/events/register", data=reg_form, headers={"Authorization": f"Bearer {token_hos}"})
    assert res_reg.status_code == 201
    reg_id = res_reg.json()["id"]

    # Zonal Hosting Principal lists registrations for assigned zone -> contains project
    res_list = client.get("/api/events/registrations", headers=headers_zp)
    assert res_list.status_code == 200
    regs = res_list.json()
    assert any(r["id"] == reg_id for r in regs)

    # Zonal Hosting Principal performs check-in & stall assignment
    checkin_payload = {
        "is_checked_in": True,
        "stall_number": "STALL-BC-12"
    }
    res_chk = client.post(f"/api/events/registrations/{reg_id}/check-in", json=checkin_payload, headers=headers_zp)
    assert res_chk.status_code == 200
    chk_data = res_chk.json()
    assert chk_data["is_checked_in"] is True
    assert chk_data["stall_number"] == "STALL-BC-12"
    assert chk_data["checked_in_at"] is not None
