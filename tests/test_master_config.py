import pytest
from datetime import datetime, date, timedelta, timezone
from fastapi.testclient import TestClient
from sqlalchemy.orm import Session

from app.core.security import RoleEnum, create_access_token
from app.models.edition import Edition
from app.models.geography import Zone, District
from app.models.institution import Institution, Department
from app.models.event import Event


def test_list_and_create_edition(client: TestClient, db_session: Session, seeded_data: dict):
    """Verify listing editions, creating new edition, and switching active edition."""
    token = create_access_token(data={"sub": str(seeded_data["super_admin"].id), "role": RoleEnum.SUPER_ADMIN.value})
    headers = {"Authorization": f"Bearer {token}"}

    # 1. List existing editions
    res = client.get("/api/admin/editions", headers=headers)
    assert res.status_code == 200
    data = res.json()
    assert len(data) >= 1
    assert data[0]["code"] == "2026-27"

    # 2. Create a new edition
    new_ed = {
        "code": "2027-28",
        "name": "Poly Techfest 2027-28",
        "is_active": True
    }
    create_res = client.post("/api/admin/editions", json=new_ed, headers=headers)
    assert create_res.status_code == 201
    created = create_res.json()
    assert created["code"] == "2027-28"
    assert created["is_active"] is True

    # Verify previous edition is now deactivated
    old_ed = db_session.query(Edition).filter(Edition.code == "2026-27").first()
    assert old_ed.is_active is False

    # 3. Duplicate code rejection
    dup_res = client.post("/api/admin/editions", json=new_ed, headers=headers)
    assert dup_res.status_code == 400

    # 4. Activate old edition back
    act_res = client.post(f"/api/admin/editions/{old_ed.id}/activate", headers=headers)
    assert act_res.status_code == 200
    db_session.refresh(old_ed)
    assert old_ed.is_active is True


def test_zones_and_compound_uniqueness(client: TestClient, db_session: Session, seeded_data: dict):
    """Verify zone creation and compound uniqueness (edition_id, code)."""
    token = create_access_token(data={"sub": str(seeded_data["super_admin"].id), "role": RoleEnum.SUPER_ADMIN.value})
    headers = {"Authorization": f"Bearer {token}"}

    edition_id = seeded_data["edition"].id

    # 1. Create a new zone
    zone_payload = {
        "edition_id": edition_id,
        "code": "SZ",
        "name": "Southern Zone",
        "hosting_institution_id": None
    }
    res = client.post("/api/admin/zones", json=zone_payload, headers=headers)
    assert res.status_code == 201
    data = res.json()
    assert data["code"] == "SZ"

    # 2. Duplicate zone code in same edition must be rejected
    dup_res = client.post("/api/admin/zones", json=zone_payload, headers=headers)
    assert dup_res.status_code == 400

    # 3. List zones for edition
    list_res = client.get(f"/api/admin/zones?edition_id={edition_id}", headers=headers)
    assert list_res.status_code == 200
    zone_codes = [z["code"] for z in list_res.json()]
    assert "SZ" in zone_codes
    assert "BC" in zone_codes


def test_districts_1_to_1_mapping(client: TestClient, db_session: Session, seeded_data: dict):
    """Verify 1-to-1 district mapping to zones."""
    token = create_access_token(data={"sub": str(seeded_data["super_admin"].id), "role": RoleEnum.SUPER_ADMIN.value})
    headers = {"Authorization": f"Bearer {token}"}

    zone_bc = seeded_data["zone_bc"]

    dist_payload = {
        "zone_id": zone_bc.id,
        "name": "Guntur",
        "state": "Andhra Pradesh"
    }
    res = client.post("/api/admin/districts", json=dist_payload, headers=headers)
    assert res.status_code == 201
    assert res.json()["name"] == "Guntur"

    # Duplicate in same zone must fail
    dup_res = client.post("/api/admin/districts", json=dist_payload, headers=headers)
    assert dup_res.status_code == 400

    # List districts filtered by zone
    list_res = client.get(f"/api/admin/districts?zone_id={zone_bc.id}", headers=headers)
    assert list_res.status_code == 200
    dist_names = [d["name"] for d in list_res.json()]
    assert "Guntur" in dist_names


def test_institutions_and_departments(client: TestClient, db_session: Session, seeded_data: dict):
    """Verify institution and department management."""
    token = create_access_token(data={"sub": str(seeded_data["super_admin"].id), "role": RoleEnum.SUPER_ADMIN.value})
    headers = {"Authorization": f"Bearer {token}"}

    edition_id = seeded_data["edition"].id
    district_id = seeded_data["district_1"].id

    inst_payload = {
        "edition_id": edition_id,
        "district_id": district_id,
        "code": "GPT99",
        "name": "Govt Polytechnic Guntur",
        "address": "Main Road, Guntur",
        "is_active": True
    }
    res = client.post("/api/admin/institutions", json=inst_payload, headers=headers)
    assert res.status_code == 201
    inst_id = res.json()["id"]

    # Duplicate code fails
    dup_res = client.post("/api/admin/institutions", json=inst_payload, headers=headers)
    assert dup_res.status_code == 400

    # Add department to this institution
    dept_payload = {
        "institution_id": inst_id,
        "code": "EC",
        "name": "Electronics & Communication Eng"
    }
    dept_res = client.post("/api/admin/departments", json=dept_payload, headers=headers)
    assert dept_res.status_code == 201
    assert dept_res.json()["code"] == "EC"

    # Duplicate dept code in same institution fails
    dup_dept = client.post("/api/admin/departments", json=dept_payload, headers=headers)
    assert dup_dept.status_code == 400

    # List departments for institution
    list_depts = client.get(f"/api/admin/departments?institution_id={inst_id}", headers=headers)
    assert list_depts.status_code == 200
    assert len(list_depts.json()) == 1


def test_events_scheduling_and_ist_window(client: TestClient, db_session: Session, seeded_data: dict):
    """Verify event creation and validation of IST registration window."""
    token = create_access_token(data={"sub": str(seeded_data["super_admin"].id), "role": RoleEnum.SUPER_ADMIN.value})
    headers = {"Authorization": f"Bearer {token}"}

    edition_id = seeded_data["edition"].id
    zone_id = seeded_data["zone_bc"].id

    now = datetime.now(timezone.utc)
    ev_date = (now + timedelta(days=20)).date()
    # Per FRS §9.2, Zonal registration window opens exactly 7 calendar days before event start
    reg_opens = (datetime.combine(ev_date - timedelta(days=7), datetime.min.time())).isoformat()
    reg_closes = (datetime.combine(ev_date - timedelta(days=2), datetime.max.time())).isoformat()

    valid_event = {
        "edition_id": edition_id,
        "zone_id": zone_id,
        "event_type": "ZONAL",
        "name": "Vijayawada Central Zonal Techfest 2027",
        "event_date": str(ev_date),
        "registration_opens_at": reg_opens,
        "registration_closes_at": reg_closes,
        "required_jury_count": 3
    }
    res = client.post("/api/admin/events", json=valid_event, headers=headers)
    assert res.status_code == 201
    assert res.json()["required_jury_count"] == 3

    # Invalid window: closes before opens
    invalid_event = dict(valid_event)
    invalid_event["name"] = "Invalid Event"
    invalid_event["registration_opens_at"] = (now + timedelta(days=10)).isoformat()
    invalid_event["registration_closes_at"] = (now + timedelta(days=5)).isoformat()

    inv_res = client.post("/api/admin/events", json=invalid_event, headers=headers)
    assert inv_res.status_code == 400


def test_rubric_template_criteria_and_max_sum(client: TestClient, seeded_data: dict):
    """Verify baseline 8 criteria and 110 raw marks sum."""
    token = create_access_token(data={"sub": str(seeded_data["super_admin"].id), "role": RoleEnum.SUPER_ADMIN.value})
    headers = {"Authorization": f"Bearer {token}"}

    res = client.get("/api/admin/rubric", headers=headers)
    assert res.status_code == 200
    data = res.json()
    assert data["total_raw_score"] == 110.0
    assert len(data["criteria"]) == 8

    expected_criteria = [
        (1, "Problem / Need Relevance", 30.0),
        (2, "Innovation / Novelty", 20.0),
        (3, "Technical Merit", 15.0),
        (4, "Prototype Functionality", 15.0),
        (5, "Social / Industrial Impact", 10.0),
        (6, "Scalability", 10.0),
        (7, "Sustainability / Cost Effectiveness", 5.0),
        (8, "Presentation & Demonstration", 5.0),
    ]

    for idx, (expected_idx, expected_name, expected_max) in enumerate(expected_criteria):
        c = data["criteria"][idx]
        assert c["criterion_index"] == expected_idx
        assert c["name"] == expected_name
        assert c["max_score"] == expected_max


def test_admin_master_api_role_gating(client: TestClient, seeded_data: dict):
    """Verify unauthorized role (e.g. HoS, Jury) cannot access master config endpoints."""
    hos_token = create_access_token(data={"sub": str(seeded_data["hos_cs_1"].id), "role": RoleEnum.HOS.value})
    headers = {"Authorization": f"Bearer {hos_token}"}

    res = client.get("/api/admin/editions", headers=headers)
    assert res.status_code == 403

    res_post = client.post("/api/admin/zones", json={"edition_id": 1, "code": "X", "name": "X"}, headers=headers)
    assert res_post.status_code == 403


def test_admin_master_html_page_renders_cleanly(client: TestClient, seeded_data: dict):
    """Verify Super Admin accessing /admin/master redirects cleanly to /admin/master-data and renders 200 OK."""
    from app.core.config import settings
    token = create_access_token(data={"sub": str(seeded_data["super_admin"].id), "role": RoleEnum.SUPER_ADMIN.value})
    client.cookies.set(settings.COOKIE_NAME, token)

    res = client.get("/admin/master")
    assert res.status_code == 200
    assert "Master Data Configuration Console" in res.text or "Master Data Management" in res.text
    assert "Viewing Season" in res.text or "Active Season" in res.text

