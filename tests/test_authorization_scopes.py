import pytest
from fastapi import HTTPException
from app.api.deps import (
    assert_institution_scope,
    assert_section_scope,
    assert_zone_scope,
    require_roles,
)
from app.core.security import RoleEnum
from app.models.project import StudentMember


def test_role_guard_allows_authorized_role(seeded_data: dict):
    """Verify require_roles succeeds when user role is in the allowed set."""
    checker = require_roles(RoleEnum.SUPER_ADMIN, RoleEnum.ADMIN)
    # Super Admin allowed
    result = checker(current_user=seeded_data["super_admin"])
    assert result.id == seeded_data["super_admin"].id

    # Admin allowed
    result = checker(current_user=seeded_data["admin"])
    assert result.id == seeded_data["admin"].id


def test_role_guard_rejects_unauthorized_role(seeded_data: dict):
    """Verify require_roles blocks unauthorized roles with 403 Forbidden."""
    checker = require_roles(RoleEnum.SUPER_ADMIN)
    with pytest.raises(HTTPException) as exc_info:
        checker(current_user=seeded_data["hos_cs_1"])
    assert exc_info.value.status_code == 403
    assert "Operation not permitted" in exc_info.value.detail


def test_institution_scoping(seeded_data: dict):
    """Verify multi-tenant institutional boundaries are enforced."""
    hos_gpt01 = seeded_data["hos_cs_1"]  # Belongs to Inst 1 (GPT01)
    inst_1_id = seeded_data["inst_1"].id
    inst_2_id = seeded_data["inst_2"].id

    # Own institution: Allowed
    assert_institution_scope(user=hos_gpt01, target_institution_id=inst_1_id)

    # Different institution: Denied
    with pytest.raises(HTTPException) as exc_info:
        assert_institution_scope(user=hos_gpt01, target_institution_id=inst_2_id)
    assert exc_info.value.status_code == 403
    assert "Access denied" in exc_info.value.detail

    # Statewide Admin: Allowed across institutions
    assert_institution_scope(user=seeded_data["admin"], target_institution_id=inst_1_id)
    assert_institution_scope(user=seeded_data["admin"], target_institution_id=inst_2_id)


def test_department_section_scoping(seeded_data: dict):
    """Verify department/section boundaries are enforced for Head of Section."""
    hos_cs = seeded_data["hos_cs_1"]  # Computer Science
    dept_cs_id = seeded_data["dept_cs_1"].id
    dept_me_id = seeded_data["dept_me_1"].id

    # Own department: Allowed
    assert_section_scope(user=hos_cs, target_department_id=dept_cs_id)

    # Other department: Denied
    with pytest.raises(HTTPException) as exc_info:
        assert_section_scope(user=hos_cs, target_department_id=dept_me_id)
    assert exc_info.value.status_code == 403

    # Principal has visibility across all departments in own institution: Allowed
    assert_section_scope(user=seeded_data["principal_1"], target_department_id=dept_cs_id)
    assert_section_scope(user=seeded_data["principal_1"], target_department_id=dept_me_id)


def test_zonal_scoping(seeded_data: dict):
    """Verify zonal hosting principal is restricted to assigned zone."""
    zonal_principal_bc = seeded_data["zonal_principal_bc"]
    zone_bc_id = seeded_data["zone_bc"].id
    zone_nz_id = seeded_data["zone_nz"].id

    # Assigned zone: Allowed
    assert_zone_scope(user=zonal_principal_bc, target_zone_id=zone_bc_id)

    # Different zone: Denied
    with pytest.raises(HTTPException) as exc_info:
        assert_zone_scope(user=zonal_principal_bc, target_zone_id=zone_nz_id)
    assert exc_info.value.status_code == 403


def test_zero_student_accounts_invariant():
    """Verify StudentMember entity cannot be used as an authentication principal."""
    student = StudentMember(full_name="Ramesh Kumar", enrollment_no="GPT01-CS-022", sequence_order=1)
    # Students have no password_hash or login role attributes
    assert not hasattr(student, "password_hash")
    assert not hasattr(student, "role")
    assert not hasattr(student, "is_active")
