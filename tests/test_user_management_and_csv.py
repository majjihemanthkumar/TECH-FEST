import pytest
import io
from fastapi.testclient import TestClient
from sqlalchemy.orm import Session

from app.core.security import RoleEnum, create_access_token, verify_password
from app.models.user import User
from app.models.audit import AuditLog


def test_single_user_creation_with_valid_scope(client: TestClient, db_session: Session, seeded_data: dict):
    """Verify single user account creation across different roles with required scope bindings."""
    token = create_access_token(data={"sub": str(seeded_data["super_admin"].id), "role": RoleEnum.SUPER_ADMIN.value})
    headers = {"Authorization": f"Bearer {token}"}

    edition_id = seeded_data["edition"].id
    inst_1 = seeded_data["inst_1"]
    dept_cs_1 = seeded_data["dept_cs_1"]
    zone_bc = seeded_data["zone_bc"]

    # 1. Create HoS (requires institution and department)
    hos_payload = {
        "edition_id": edition_id,
        "email": "hos.new@gpt01.ac.in",
        "full_name": "Prof. New HoS",
        "role": "HOS",
        "password": "SecurePassword2026!",
        "institution_id": inst_1.id,
        "department_id": dept_cs_1.id
    }
    res = client.post("/api/admin/users", json=hos_payload, headers=headers)
    assert res.status_code == 201
    data = res.json()
    assert data["email"] == "hos.new@gpt01.ac.in"
    assert data["role"] == "HOS"
    assert data["institution_id"] == inst_1.id
    assert data["department_id"] == dept_cs_1.id

    # 2. Create Principal (requires institution, department set to None)
    prin_payload = {
        "edition_id": edition_id,
        "email": "principal.new@gpt01.ac.in",
        "full_name": "Dr. New Principal",
        "role": "PRINCIPAL",
        "password": "SecurePassword2026!",
        "institution_id": inst_1.id
    }
    p_res = client.post("/api/admin/users", json=prin_payload, headers=headers)
    assert p_res.status_code == 201
    assert p_res.json()["role"] == "PRINCIPAL"
    assert p_res.json()["department_id"] is None

    # 3. Create Zonal Principal (requires assigned_zone_id)
    zonal_payload = {
        "edition_id": edition_id,
        "email": "zonal.new@polytechfest.in",
        "full_name": "Prof. Zonal Host",
        "role": "ZONAL_PRINCIPAL",
        "password": "SecurePassword2026!",
        "assigned_zone_id": zone_bc.id
    }
    z_res = client.post("/api/admin/users", json=zonal_payload, headers=headers)
    assert z_res.status_code == 201
    assert z_res.json()["assigned_zone_id"] == zone_bc.id


def test_single_user_creation_invalid_scope_rejected(client: TestClient, seeded_data: dict):
    """Verify missing required scopes are rejected with 400 Bad Request."""
    token = create_access_token(data={"sub": str(seeded_data["super_admin"].id), "role": RoleEnum.SUPER_ADMIN.value})
    headers = {"Authorization": f"Bearer {token}"}

    edition_id = seeded_data["edition"].id
    inst_1 = seeded_data["inst_1"]

    # HoS missing department
    hos_no_dept = {
        "edition_id": edition_id,
        "email": "hos.bad@gpt01.ac.in",
        "full_name": "Bad HoS",
        "role": "HOS",
        "institution_id": inst_1.id,
        "department_id": None
    }
    res = client.post("/api/admin/users", json=hos_no_dept, headers=headers)
    assert res.status_code == 400

    # Zonal Principal missing zone
    zonal_no_zone = {
        "edition_id": edition_id,
        "email": "zonal.bad@polytechfest.in",
        "full_name": "Bad Zonal",
        "role": "ZONAL_PRINCIPAL",
        "assigned_zone_id": None
    }
    res_z = client.post("/api/admin/users", json=zonal_no_zone, headers=headers)
    assert res_z.status_code == 400


def test_zero_student_accounts_invariant(client: TestClient, seeded_data: dict):
    """Verify attempting to create a student account is strictly rejected."""
    token = create_access_token(data={"sub": str(seeded_data["super_admin"].id), "role": RoleEnum.SUPER_ADMIN.value})
    headers = {"Authorization": f"Bearer {token}"}

    student_payload = {
        "edition_id": seeded_data["edition"].id,
        "email": "student.test@gpt01.ac.in",
        "full_name": "Test Student",
        "role": "STUDENT",
        "password": "Password2026!"
    }
    res = client.post("/api/admin/users", json=student_payload, headers=headers)
    assert res.status_code == 400
    assert "Students cannot have login accounts" in res.json()["detail"]


def test_user_status_update_and_audit(client: TestClient, db_session: Session, seeded_data: dict):
    """Verify user activation/suspension and corresponding audit log."""
    token = create_access_token(data={"sub": str(seeded_data["super_admin"].id), "role": RoleEnum.SUPER_ADMIN.value})
    headers = {"Authorization": f"Bearer {token}"}

    target_user = seeded_data["hos_cs_1"]
    assert target_user.is_active is True

    # Suspend user
    res = client.patch(f"/api/admin/users/{target_user.id}/status", json={"is_active": False}, headers=headers)
    assert res.status_code == 200
    assert res.json()["is_active"] is False

    db_session.refresh(target_user)
    assert target_user.is_active is False

    # Check audit log
    audit = db_session.query(AuditLog).filter(
        AuditLog.action == "USER_STATUS_UPDATED",
        AuditLog.target_record_id == target_user.id
    ).first()
    assert audit is not None
    assert audit.before_state == {"is_active": True}
    assert audit.after_state == {"is_active": False}


def test_user_password_reset_and_audit(client: TestClient, db_session: Session, seeded_data: dict):
    """Verify administrator password reset for an account."""
    token = create_access_token(data={"sub": str(seeded_data["super_admin"].id), "role": RoleEnum.SUPER_ADMIN.value})
    headers = {"Authorization": f"Bearer {token}"}

    target_user = seeded_data["hos_cs_1"]
    new_pass = "ResetPassword999!"

    res = client.post(f"/api/admin/users/{target_user.id}/reset-password", json={"new_password": new_pass}, headers=headers)
    assert res.status_code == 200

    db_session.refresh(target_user)
    assert verify_password(new_pass, target_user.password_hash) is True


def test_csv_bulk_import_valid(client: TestClient, db_session: Session, seeded_data: dict):
    """Verify batch user onboarding via CSV file upload."""
    token = create_access_token(data={"sub": str(seeded_data["super_admin"].id), "role": RoleEnum.SUPER_ADMIN.value})
    headers = {"Authorization": f"Bearer {token}"}

    csv_content = (
        "full_name,email,role,institution_code,department_code,zone_code,password\n"
        "Prof. Anita Rao,anita.hos@gpt01.ac.in,HOS,GPT01,CS,,Secret123!\n"
        "Dr. Govind Patil,govind.p@gpt02.ac.in,PRINCIPAL,GPT02,,,Secret123!\n"
        "Prof. Vikram Zonal,vikram.z@polyfest.in,ZONAL_PRINCIPAL,,,BC,Secret123!\n"
        "Dr. Meena Jury,meena.jury@polyfest.in,JURY,,,,Secret123!\n"
    )

    files = {
        "file": ("users.csv", io.BytesIO(csv_content.encode("utf-8")), "text/csv")
    }
    data = {
        "edition_id": seeded_data["edition"].id
    }

    res = client.post("/api/admin/users/bulk-csv", data=data, files=files, headers=headers)
    assert res.status_code == 200
    res_data = res.json()

    assert res_data["total_processed"] == 4
    assert res_data["created_count"] == 4
    assert res_data["skipped_count"] == 0
    assert len(res_data["errors"]) == 0

    # Verify users are in database
    u_hos = db_session.query(User).filter(User.email == "anita.hos@gpt01.ac.in").first()
    assert u_hos is not None
    assert u_hos.institution_id == seeded_data["inst_1"].id
    assert u_hos.department_id == seeded_data["dept_cs_1"].id

    u_jury = db_session.query(User).filter(User.email == "meena.jury@polyfest.in").first()
    assert u_jury is not None
    assert u_jury.role == "JURY"

    # Confirm audit log was generated
    audit = db_session.query(AuditLog).filter(AuditLog.action == "USER_BULK_IMPORTED").first()
    assert audit is not None


def test_csv_bulk_import_invalid_role_and_missing_scopes(client: TestClient, db_session: Session, seeded_data: dict):
    """Verify row-level validation errors for student roles, missing scopes, and duplicate emails."""
    token = create_access_token(data={"sub": str(seeded_data["super_admin"].id), "role": RoleEnum.SUPER_ADMIN.value})
    headers = {"Authorization": f"Bearer {token}"}

    csv_content = (
        "full_name,email,role,institution_code,department_code,zone_code,password\n"
        "Rahul Student,rahul.student@gpt01.ac.in,STUDENT,GPT01,CS,,Secret123!\n"
        "Prof. Missing Dept,missing.dept@gpt01.ac.in,HOS,GPT01,,,Secret123!\n"
        "Existing User,superadmin@polytechfest.in,ADMIN,,,,Secret123!\n"
    )

    files = {
        "file": ("bad_users.csv", io.BytesIO(csv_content.encode("utf-8")), "text/csv")
    }
    data = {
        "edition_id": seeded_data["edition"].id
    }

    res = client.post("/api/admin/users/bulk-csv", data=data, files=files, headers=headers)
    assert res.status_code == 200
    res_data = res.json()

    assert res_data["total_processed"] == 3
    assert res_data["created_count"] == 0
    assert len(res_data["errors"]) == 3

    error_msgs = [e["error"] for e in res_data["errors"]]
    assert any("Students cannot have login accounts" in m for m in error_msgs)
    assert any("HoS requires valid institution_code and department_code" in m for m in error_msgs)
    assert any("Duplicate email skipped" in m for m in error_msgs)


def test_csv_template_download(client: TestClient, seeded_data: dict):
    """Verify CSV template download endpoint returns text/csv."""
    token = create_access_token(data={"sub": str(seeded_data["super_admin"].id), "role": RoleEnum.SUPER_ADMIN.value})
    headers = {"Authorization": f"Bearer {token}"}

    res = client.get("/api/admin/users/csv-template", headers=headers)
    assert res.status_code == 200
    assert "text/csv" in res.headers["content-type"]
    assert "full_name,email,role,institution_code,department_code,zone_code,password" in res.text
