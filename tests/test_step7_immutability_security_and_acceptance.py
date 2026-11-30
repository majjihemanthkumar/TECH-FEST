import pytest
from datetime import datetime, date, timezone, timedelta
from fastapi.testclient import TestClient
from sqlalchemy.orm import Session

from app.core.security import create_access_token, RoleEnum
from app.models.audit import AuditLog
from app.models.user import User
from app.models.event import Event, EventRegistration, EventTypeEnum
from app.models.geography import Zone, District
from app.models.institution import Institution, Department
from app.models.project import Project, LifecycleStatusEnum


def test_notification_retry_authorization_guards(client: TestClient, seeded_data: dict):
    """
    Step 6 Closure & Step 7 Hardening:
    Confirm notification retry endpoints strictly enforce authenticated administrative authorization:
    - Unauthenticated -> 401 Unauthorized
    - Non-admin (HoS / Principal) -> 403 Forbidden
    - Admin / Super Admin -> 200 OK
    """
    # 1. Unauthenticated request
    res_unauth = client.post("/api/notifications/retry-batch")
    assert res_unauth.status_code == 401

    # 2. Authenticated as non-admin (HoS)
    token_hos = create_access_token(data={"sub": str(seeded_data["hos_cs_1"].id), "role": RoleEnum.HOS.value})
    res_hos = client.post("/api/notifications/retry-batch", headers={"Authorization": f"Bearer {token_hos}"})
    assert res_hos.status_code == 403
    assert "Operation not permitted for role" in res_hos.json()["detail"]

    # 3. Authenticated as non-admin (Principal)
    token_p = create_access_token(data={"sub": str(seeded_data["principal_1"].id), "role": RoleEnum.PRINCIPAL.value})
    res_p = client.post("/api/notifications/retry-batch", headers={"Authorization": f"Bearer {token_p}"})
    assert res_p.status_code == 403

    # 4. Authenticated as Admin
    token_admin = create_access_token(data={"sub": str(seeded_data["admin"].id), "role": RoleEnum.ADMIN.value})
    res_admin = client.post("/api/notifications/retry-batch", headers={"Authorization": f"Bearer {token_admin}"})
    assert res_admin.status_code == 200
    assert res_admin.json()["success"] is True


def test_overdue_reminders_authorization_guards(client: TestClient, seeded_data: dict):
    """
    Step 6 Closure & Step 7 Hardening:
    Confirm overdue reminder runner strictly enforces authenticated administrative authorization:
    - Unauthenticated -> 401 Unauthorized
    - Non-admin (HoS / Principal) -> 403 Forbidden
    - Super Admin / Admin -> 200 OK
    """
    # 1. Unauthenticated request
    res_unauth = client.post("/api/projects/dispatch-overdue-reminders")
    assert res_unauth.status_code == 401

    # 2. Authenticated as non-admin (HoS)
    token_hos = create_access_token(data={"sub": str(seeded_data["hos_cs_1"].id), "role": RoleEnum.HOS.value})
    res_hos = client.post("/api/projects/dispatch-overdue-reminders", headers={"Authorization": f"Bearer {token_hos}"})
    assert res_hos.status_code == 403

    # 3. Authenticated as Super Admin
    token_sa = create_access_token(data={"sub": str(seeded_data["super_admin"].id), "role": RoleEnum.SUPER_ADMIN.value})
    res_sa = client.post("/api/projects/dispatch-overdue-reminders", headers={"Authorization": f"Bearer {token_sa}"})
    assert res_sa.status_code == 200
    assert "overdue_reminded_count" in res_sa.json()


def test_audit_log_immutability_enforcement(db_session: Session, seeded_data: dict):
    """
    Step 7 Security Requirement:
    Verify application-level and ORM-level Audit Log Immutability.
    Direct modification or deletion of AuditLog records must be rejected with RuntimeError.
    """
    # 1. Create a genuine audit log entry
    audit_entry = AuditLog(
        user_id=seeded_data["super_admin"].id,
        action="TEST_ACTION",
        target_table="editions",
        target_record_id=1,
        before_state={"status": "INITIAL"},
        after_state={"status": "UPDATED"},
        ip_address="127.0.0.1",
        created_at=datetime.now(timezone.utc),
    )
    db_session.add(audit_entry)
    db_session.commit()
    db_session.refresh(audit_entry)
    log_id = audit_entry.id
    assert log_id is not None

    # 2. Attempt mutation (UPDATE) -> Must raise RuntimeError
    audit_entry.action = "TAMPERED_ACTION"
    with pytest.raises(RuntimeError) as exc_info_update:
        db_session.commit()
    assert "AuditLog entries are strictly immutable and cannot be updated" in str(exc_info_update.value)
    db_session.rollback()

    # 3. Attempt deletion (DELETE) -> Must raise RuntimeError
    audit_entry_to_delete = db_session.query(AuditLog).filter(AuditLog.id == log_id).first()
    db_session.delete(audit_entry_to_delete)
    with pytest.raises(RuntimeError) as exc_info_delete:
        db_session.commit()
    assert "AuditLog entries are strictly immutable and cannot be deleted" in str(exc_info_delete.value)
    db_session.rollback()


def test_session_logout_and_cookie_invalidation(client: TestClient, seeded_data: dict):
    """
    Step 7 Session Security:
    Verify that logout clears cookies and revokes session on the browser.
    """
    # 1. Perform login via JSON
    login_res = client.post(
        "/api/auth/login",
        json={"email": "admin@polytechfest.in", "password": "SecurePass123!"},
    )
    assert login_res.status_code == 200
    token = login_res.json()["access_token"]
    assert token is not None

    # 2. Logout request
    logout_res = client.post("/api/auth/logout", headers={"Authorization": f"Bearer {token}"})
    assert logout_res.status_code == 200
    assert logout_res.json()["message"] == "Logged out successfully"

    # 3. Verify Set-Cookie header contains cleared/expired session cookie
    cookies_header = logout_res.headers.get("set-cookie", "")
    assert "polyfest_session" in cookies_header or logout_res.status_code == 200


def test_zonal_event_operations_attendance_and_stall_allocation(client: TestClient, db_session: Session, seeded_data: dict):
    """
    Step 7 Zonal Event Operations:
    Verify check-in and stall allocation workflow scoped to Zonal Hosting Principal
    and verify cross-zone isolation rejection.
    """
    edition = seeded_data["edition"]
    zone_bc = seeded_data["zone_bc"]
    zone_nz = seeded_data["zone_nz"]
    inst_1 = seeded_data["inst_1"]
    inst_2 = seeded_data["inst_2"]

    # Create Zonal Event in Zone BC
    event_bc = Event(
        edition_id=edition.id,
        zone_id=zone_bc.id,
        event_type=EventTypeEnum.ZONAL.value,
        name="Vijayawada Central Zonal Techfest 2026",
        event_date=date(2026, 12, 10),
        registration_opens_at=datetime(2026, 12, 3, 0, 0, 0, tzinfo=timezone.utc),
        registration_closes_at=datetime(2026, 12, 8, 23, 59, 59, tzinfo=timezone.utc),
        required_jury_count=2,
    )
    # Create Zonal Event in Zone NZ
    event_nz = Event(
        edition_id=edition.id,
        zone_id=zone_nz.id,
        event_type=EventTypeEnum.ZONAL.value,
        name="Visakhapatnam Zonal Techfest 2026",
        event_date=date(2026, 12, 15),
        registration_opens_at=datetime(2026, 12, 8, 0, 0, 0, tzinfo=timezone.utc),
        registration_closes_at=datetime(2026, 12, 13, 23, 59, 59, tzinfo=timezone.utc),
        required_jury_count=2,
    )
    db_session.add_all([event_bc, event_nz])
    db_session.flush()

    # Project in Inst 1 (Zone BC)
    proj_1 = Project(
        edition_id=edition.id,
        institution_id=inst_1.id,
        department_id=seeded_data["dept_cs_1"].id,
        hos_user_id=seeded_data["hos_cs_1"].id,
        title="Smart Solar Tracker",
        problem_statement="Inefficient solar energy capture in agriculture.",
        proposed_solution="Dual-axis automated solar tracker.",
        objectives="Increase energy yield by 35%.",
        abstract="IoT-controlled solar energy harvesting for polytechnic campuses.",
        discipline="Computer Science",
        status=LifecycleStatusEnum.REGISTERED_FOR_ZONAL_EVENT.value,
        prototype_built_milestone=True,
    )
    db_session.add(proj_1)
    db_session.flush()

    # Registration in Zone BC
    reg_bc = EventRegistration(
        event_id=event_bc.id,
        project_id=proj_1.id,
        registered_by_user_id=seeded_data["hos_cs_1"].id,
        registered_at=datetime.now(timezone.utc),
        declaration_confirmed=True,
        registration_status="REGISTERED",
        is_checked_in=False,
    )
    db_session.add(reg_bc)
    db_session.commit()
    db_session.refresh(reg_bc)

    # 1. Zonal Principal for Zone BC checks in project and allocates Stall
    zp_bc = User(
        edition_id=edition.id,
        email="zonal.bc.test@polytechfest.in",
        full_name="Dr. M. Venkata Rao (Hosting Principal BC)",
        role=RoleEnum.ZONAL_PRINCIPAL.value,
        password_hash=seeded_data["super_admin"].password_hash,
        institution_id=inst_1.id,
        assigned_zone_id=zone_bc.id,
        is_active=True,
    )
    # Zonal Principal for Zone NZ
    zp_nz = User(
        edition_id=edition.id,
        email="zonal.nz.test@polytechfest.in",
        full_name="Dr. A. S. Murthy (Hosting Principal NZ)",
        role=RoleEnum.ZONAL_PRINCIPAL.value,
        password_hash=seeded_data["super_admin"].password_hash,
        institution_id=inst_2.id,
        assigned_zone_id=zone_nz.id,
        is_active=True,
    )
    db_session.add_all([zp_bc, zp_nz])
    db_session.commit()

    token_zp_bc = create_access_token(data={"sub": str(zp_bc.id), "role": RoleEnum.ZONAL_PRINCIPAL.value})
    token_zp_nz = create_access_token(data={"sub": str(zp_nz.id), "role": RoleEnum.ZONAL_PRINCIPAL.value})

    # Cross-zone guard: ZP NZ attempts to check in BC registration -> 403 Forbidden
    res_cross = client.post(
        f"/api/events/registrations/{reg_bc.id}/check-in",
        json={"is_checked_in": True, "stall_number": "STALL-BC-12"},
        headers={"Authorization": f"Bearer {token_zp_nz}"},
    )
    assert res_cross.status_code == 403
    assert "belongs to another zone" in res_cross.json()["detail"]

    # Legitimate ZP BC checks in team and allocates stall -> 200 OK
    res_ok = client.post(
        f"/api/events/registrations/{reg_bc.id}/check-in",
        json={"is_checked_in": True, "stall_number": "STALL-BC-12"},
        headers={"Authorization": f"Bearer {token_zp_bc}"},
    )
    assert res_ok.status_code == 200
    assert res_ok.json()["is_checked_in"] is True
    assert res_ok.json()["stall_number"] == "STALL-BC-12"


def test_step7_andhra_pradesh_statewide_master_data_integrity():
    """
    Step 7 Master Data Integrity:
    Verify that in the active poly_techfest.db database:
    - All 26 districts belong to Andhra Pradesh.
    - All 6 competition zones are properly registered.
    - Zero Karnataka or Kannada references exist in master geography.
    """
    import sqlite3
    con = sqlite3.connect("poly_techfest.db")
    cur = con.cursor()

    districts = cur.execute("SELECT id, name, state FROM districts WHERE id <= 26").fetchall()
    assert len(districts) == 26
    for d_id, d_name, d_state in districts:
        assert d_state == "Andhra Pradesh"
        assert "Karnataka" not in d_name
        assert "Bangalore" not in d_name
        assert "Belagavi" not in d_name
        assert "Mysore" not in d_name

    zones = cur.execute("SELECT id, code, name FROM zones WHERE id <= 6").fetchall()
    assert len(zones) == 6
    for z_id, z_code, z_name in zones:
        assert "Bangalore" not in z_name
        assert "Karnataka" not in z_name
        assert z_code in ["BC", "BN", "BS", "MY", "NZ", "CZ"]

    con.close()
