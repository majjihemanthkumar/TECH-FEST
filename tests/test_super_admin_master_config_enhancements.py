import pytest
from datetime import datetime, timezone
from fastapi.testclient import TestClient
from sqlalchemy.orm import Session

from app.core.security import RoleEnum, create_access_token
from app.models.edition import Edition
from app.models.geography import Zone, District
from app.models.institution import Institution, Department
from app.models.project import Project, LifecycleStatusEnum
from app.models.audit import AuditLog


def test_season_complete_lifecycle_and_single_active_invariant(client: TestClient, db_session: Session, seeded_data: dict):
    """Test full competition season management: create, edit, activate, deactivate, archive, and single active invariant."""
    sa_token = create_access_token(data={"sub": str(seeded_data["super_admin"].id), "role": RoleEnum.SUPER_ADMIN.value})
    sa_headers = {"Authorization": f"Bearer {sa_token}"}
    admin_token = create_access_token(data={"sub": str(seeded_data["admin"].id), "role": RoleEnum.ADMIN.value})
    admin_headers = {"Authorization": f"Bearer {admin_token}"}

    # 1. Super Admin creates a new season
    payload = {
        "code": "2028-29",
        "name": "Poly Techfest 2028-29",
        "is_active": False
    }
    res = client.post("/api/admin/editions", json=payload, headers=sa_headers)
    assert res.status_code == 201
    ed_id = res.json()["id"]

    # 2. View details
    detail_res = client.get(f"/api/admin/editions/{ed_id}", headers=sa_headers)
    assert detail_res.status_code == 200
    assert detail_res.json()["code"] == "2028-29"
    assert detail_res.json()["is_active"] is False

    # 3. Edit season details
    edit_res = client.put(f"/api/admin/editions/{ed_id}", json={
        "code": "2028-29-REV",
        "name": "Poly Techfest 2028-29 (Revised)",
        "is_frozen": False
    }, headers=sa_headers)
    assert edit_res.status_code == 200
    assert edit_res.json()["code"] == "2028-29-REV"
    assert edit_res.json()["name"] == "Poly Techfest 2028-29 (Revised)"

    # 4. Activate season: verifies deactivation of the previously active season
    active_before = db_session.query(Edition).filter(Edition.is_active.is_(True)).first()
    assert active_before is not None
    assert active_before.id != ed_id

    act_res = client.post(f"/api/admin/editions/{ed_id}/activate", headers=sa_headers)
    assert act_res.status_code == 200
    assert act_res.json()["is_active"] is True

    # Invariant check: precisely 1 active edition in database
    active_editions = db_session.query(Edition).filter(Edition.is_active.is_(True)).all()
    assert len(active_editions) == 1
    assert active_editions[0].id == ed_id

    # 5. Deactivate current season
    deact_res = client.post(f"/api/admin/editions/{ed_id}/deactivate", headers=sa_headers)
    assert deact_res.status_code == 200
    assert deact_res.json()["is_active"] is False

    # 6. Archive season
    arch_res = client.post(f"/api/admin/editions/{ed_id}/archive", headers=sa_headers)
    assert arch_res.status_code == 200
    assert arch_res.json()["archived_at"] is not None

    # Activating an archived season must be rejected with HTTP 400
    re_act = client.post(f"/api/admin/editions/{ed_id}/activate", headers=sa_headers)
    assert re_act.status_code == 400
    assert "immutable" in re_act.json()["detail"].lower()

    # 7. ADMIN role cannot activate, edit, or archive season (strict HTTP 403)
    assert client.put(f"/api/admin/editions/{ed_id}", json={"name": "Hacked"}, headers=admin_headers).status_code == 403
    assert client.post(f"/api/admin/editions/{ed_id}/activate", headers=admin_headers).status_code == 403
    assert client.post(f"/api/admin/editions/{ed_id}/deactivate", headers=admin_headers).status_code == 403
    assert client.post(f"/api/admin/editions/{ed_id}/archive", headers=admin_headers).status_code == 403

    # Restore seeded edition active status for subsequent tests
    client.post(f"/api/admin/editions/{active_before.id}/activate", headers=sa_headers)


def test_institution_management_and_contacts(client: TestClient, db_session: Session, seeded_data: dict):
    """Test full institution lifecycle: add, edit, contacts update, profile view, status toggle, archive, and deletion guards."""
    sa_token = create_access_token(data={"sub": str(seeded_data["super_admin"].id), "role": RoleEnum.SUPER_ADMIN.value})
    sa_headers = {"Authorization": f"Bearer {sa_token}"}
    admin_token = create_access_token(data={"sub": str(seeded_data["admin"].id), "role": RoleEnum.ADMIN.value})
    admin_headers = {"Authorization": f"Bearer {admin_token}"}

    dist = seeded_data["district_1"]

    # 1. Super Admin registers a new polytechnic
    inst_payload = {
        "edition_id": seeded_data["edition"].id,
        "code": "TEST_POLY_99",
        "name": "Test Government Polytechnic 99",
        "district_id": dist.id,
        "address": "Auto Nagar, Vijayawada",
        "affiliation_details": "State Board of Technical Education",
        "is_active": True
    }
    create_res = client.post("/api/admin/institutions", json=inst_payload, headers=sa_headers)
    assert create_res.status_code == 201
    inst_id = create_res.json()["id"]

    # 2. View institution full profile
    prof_res = client.get(f"/api/admin/institutions/{inst_id}", headers=sa_headers)
    assert prof_res.status_code == 200
    pdata = prof_res.json()
    assert pdata["code"] == "TEST_POLY_99"
    assert pdata["district_name"] == dist.name

    # 3. Edit institution master fields
    edit_res = client.put(f"/api/admin/institutions/{inst_id}", json={
        "code": "TEST_POLY_99_UPDATED",
        "name": "Test Govt Polytechnic 99 Updated",
        "district_id": dist.id,
        "address": "Ring Road, Vijayawada",
        "affiliation_details": "Autonomous Govt"
    }, headers=sa_headers)
    assert edit_res.status_code == 200
    assert edit_res.json()["code"] == "TEST_POLY_99_UPDATED"

    # 4. Update institution contact and administrative details
    contact_res = client.put(f"/api/admin/institutions/{inst_id}/contacts", json={
        "principal_name": "Dr. K. Ramana",
        "principal_designation": "Principal & Regional Officer",
        "contact_email": "principal.gp99@ap.gov.in",
        "contact_phone": "+91 9876543210",
        "address": "Ring Road Sector 4, Vijayawada"
    }, headers=sa_headers)
    assert contact_res.status_code == 200
    cdata = contact_res.json()
    assert cdata["principal_name"] == "Dr. K. Ramana"
    assert cdata["contact_email"] == "principal.gp99@ap.gov.in"

    # 5. Toggle active status
    status_res = client.patch(f"/api/admin/institutions/{inst_id}/status", json={"is_active": False}, headers=sa_headers)
    assert status_res.status_code == 200
    assert status_res.json()["is_active"] is False

    # 6. Archive polytechnic
    arch_res = client.post(f"/api/admin/institutions/{inst_id}/archive", json={"reason": "Consolidated into central campus"}, headers=sa_headers)
    assert arch_res.status_code == 200
    assert arch_res.json()["is_active"] is False

    # 7. Safe delete without projects succeeds
    del_res = client.delete(f"/api/admin/institutions/{inst_id}", headers=sa_headers)
    assert del_res.status_code == 200

    # 8. Unsafe delete with existing projects is strictly rejected (HTTP 400)
    inst_1 = seeded_data["inst_1"]
    dept_1 = seeded_data["dept_cs_1"]
    # Seed a project under inst_1 and dept_1
    proj = Project(
        edition_id=seeded_data["edition"].id,
        institution_id=inst_1.id,
        department_id=dept_1.id,
        hos_user_id=seeded_data["hos_cs_1"].id,
        title="Safe Delete Invariant Project",
        discipline="Computer Science",
        problem_statement="Investigate relational integrity.",
        proposed_solution="Enforce cascading blocks.",
        objectives="Preserve references.",
        abstract="Comprehensive validation test.",
        status=LifecycleStatusEnum.DRAFT.value
    )
    db_session.add(proj)
    db_session.commit()

    fail_del = client.delete(f"/api/admin/institutions/{inst_1.id}", headers=sa_headers)
    assert fail_del.status_code == 400
    assert "Cannot delete institution with existing registered projects" in fail_del.json()["detail"]

    # 9. ADMIN role cannot modify institutions (HTTP 403)
    assert client.post("/api/admin/institutions", json=inst_payload, headers=admin_headers).status_code == 403
    assert client.put(f"/api/admin/institutions/{inst_1.id}", json={"name": "Hacked"}, headers=admin_headers).status_code == 403
    assert client.put(f"/api/admin/institutions/{inst_1.id}/contacts", json={"principal_name": "Hacked"}, headers=admin_headers).status_code == 403
    assert client.patch(f"/api/admin/institutions/{inst_1.id}/status", json={"is_active": False}, headers=admin_headers).status_code == 403
    assert client.post(f"/api/admin/institutions/{inst_1.id}/archive", json={"reason": "Hacked"}, headers=admin_headers).status_code == 403
    assert client.delete(f"/api/admin/institutions/{inst_1.id}", headers=admin_headers).status_code == 403


def test_college_branches_management(client: TestClient, db_session: Session, seeded_data: dict):
    """Test college branch/department management, duplication prevention, and archival."""
    sa_token = create_access_token(data={"sub": str(seeded_data["super_admin"].id), "role": RoleEnum.SUPER_ADMIN.value})
    sa_headers = {"Authorization": f"Bearer {sa_token}"}
    admin_token = create_access_token(data={"sub": str(seeded_data["admin"].id), "role": RoleEnum.ADMIN.value})
    admin_headers = {"Authorization": f"Bearer {admin_token}"}

    inst = seeded_data["inst_1"]

    # 1. Super Admin adds a new branch
    branch_payload = {
        "institution_id": inst.id,
        "code": "AI_ML",
        "name": "Artificial Intelligence and Machine Learning"
    }
    create_res = client.post("/api/admin/departments", json=branch_payload, headers=sa_headers)
    assert create_res.status_code == 201
    branch_id = create_res.json()["id"]

    # 2. Prevent duplicate branch code within the same polytechnic
    dup_res = client.post("/api/admin/departments", json=branch_payload, headers=sa_headers)
    assert dup_res.status_code == 400
    assert "already exists" in dup_res.json()["detail"]

    # 3. Edit branch details
    edit_res = client.put(f"/api/admin/departments/{branch_id}", json={
        "code": "AIML",
        "name": "AI and Machine Learning Engineering"
    }, headers=sa_headers)
    assert edit_res.status_code == 200
    assert edit_res.json()["code"] == "AIML"

    # 4. Toggle branch active status
    status_res = client.patch(f"/api/admin/departments/{branch_id}/status", json={"is_active": False}, headers=sa_headers)
    assert status_res.status_code == 200
    assert status_res.json()["is_active"] is False

    # 5. Archive branch safely
    arch_res = client.post(f"/api/admin/departments/{branch_id}/archive", json={"reason": "Syllabus restructured"}, headers=sa_headers)
    assert arch_res.status_code == 200

    # 6. Delete unused branch succeeds
    del_res = client.delete(f"/api/admin/departments/{branch_id}", headers=sa_headers)
    assert del_res.status_code == 200

    # 7. Unsafe delete with existing projects is blocked
    dept_cs_1 = seeded_data["dept_cs_1"]
    inst_1 = seeded_data["inst_1"]
    proj = Project(
        edition_id=seeded_data["edition"].id,
        institution_id=inst_1.id,
        department_id=dept_cs_1.id,
        hos_user_id=seeded_data["hos_cs_1"].id,
        title="Department Invariant Project",
        discipline="Computer Science",
        problem_statement="Investigate branch integrity.",
        proposed_solution="Cascading guards.",
        objectives="Preserve branch references.",
        abstract="Comprehensive test.",
        status=LifecycleStatusEnum.DRAFT.value
    )
    db_session.add(proj)
    db_session.commit()

    block_del = client.delete(f"/api/admin/departments/{dept_cs_1.id}", headers=sa_headers)
    assert block_del.status_code == 400
    assert "Cannot delete department branch with associated project proposals" in block_del.json()["detail"]

    # 8. ADMIN role cannot modify branches (HTTP 403)
    assert client.post("/api/admin/departments", json=branch_payload, headers=admin_headers).status_code == 403
    assert client.put(f"/api/admin/departments/{dept_cs_1.id}", json={"name": "Hacked"}, headers=admin_headers).status_code == 403
    assert client.patch(f"/api/admin/departments/{dept_cs_1.id}/status", json={"is_active": False}, headers=admin_headers).status_code == 403
    assert client.post(f"/api/admin/departments/{dept_cs_1.id}/archive", json={"reason": "Hacked"}, headers=admin_headers).status_code == 403
    assert client.delete(f"/api/admin/departments/{dept_cs_1.id}", headers=admin_headers).status_code == 403


def test_districts_and_season_wise_zonal_mapping(client: TestClient, db_session: Session, seeded_data: dict):
    """Test district management, season-wise zone reassignment with audited reason, and season comparison."""
    sa_token = create_access_token(data={"sub": str(seeded_data["super_admin"].id), "role": RoleEnum.SUPER_ADMIN.value})
    sa_headers = {"Authorization": f"Bearer {sa_token}"}
    admin_token = create_access_token(data={"sub": str(seeded_data["admin"].id), "role": RoleEnum.ADMIN.value})
    admin_headers = {"Authorization": f"Bearer {admin_token}"}

    zone_bc = seeded_data["zone_bc"]
    zone_nz = seeded_data["zone_nz"]

    # 1. Add an official AP district
    dist_payload = {
        "name": "Prakasam Test",
        "zone_id": zone_bc.id,
        "state": "Andhra Pradesh"
    }
    res = client.post("/api/admin/districts", json=dist_payload, headers=sa_headers)
    assert res.status_code == 201
    dist_id = res.json()["id"]

    # 2. Edit district details
    edit_res = client.put(f"/api/admin/districts/{dist_id}", json={
        "name": "Prakasam Test (Ongole)",
        "zone_id": zone_bc.id,
        "state": "Andhra Pradesh"
    }, headers=sa_headers)
    assert edit_res.status_code == 200
    assert edit_res.json()["name"] == "Prakasam Test (Ongole)"

    # 3. Reassign district to another zone with required audited reason
    # Missing/blank reason must be rejected
    fail_reassign = client.post(f"/api/admin/districts/{dist_id}/reassign", json={
        "new_zone_id": zone_nz.id,
        "reason": "   "
    }, headers=sa_headers)
    assert fail_reassign.status_code in [400, 422]

    # Valid reassignment
    reassign_res = client.post(f"/api/admin/districts/{dist_id}/reassign", json={
        "new_zone_id": zone_nz.id,
        "reason": "Administrative realignment for 2026-27 logistics as per GO Ms No 45"
    }, headers=sa_headers)
    assert reassign_res.status_code == 200
    assert reassign_res.json()["zone_id"] == zone_nz.id

    # Verify audit log was recorded for the reassignment
    audit_entry = db_session.query(AuditLog).filter(
        AuditLog.action == "DISTRICT_ZONE_REASSIGNED",
        AuditLog.target_record_id == dist_id
    ).order_by(AuditLog.id.desc()).first()
    assert audit_entry is not None
    assert "GO Ms No 45" in str(audit_entry.after_state)

    # 4. Season comparison tool
    # Create another edition for comparison
    ed2_res = client.post("/api/admin/editions", json={
        "code": "2029-30-COMP",
        "name": "Season 2029-30 Compare",
        "is_active": False
    }, headers=sa_headers)
    ed2_id = ed2_res.json()["id"]

    comp_res = client.get(f"/api/admin/districts/compare?edition_id_1={seeded_data['edition'].id}&edition_id_2={ed2_id}", headers=sa_headers)
    assert comp_res.status_code == 200
    comp_data = comp_res.json()
    assert isinstance(comp_data, list)

    # 5. Delete district guards: Attempting to delete district with polytechnics is blocked
    dist_with_inst = seeded_data["district_1"]
    block_dist_del = client.delete(f"/api/admin/districts/{dist_with_inst.id}", headers=sa_headers)
    assert block_dist_del.status_code == 400
    assert "Cannot delete district referenced by institutions" in block_dist_del.json()["detail"]

    # 6. ADMIN role cannot modify districts (HTTP 403)
    assert client.post("/api/admin/districts", json=dist_payload, headers=admin_headers).status_code == 403
    assert client.put(f"/api/admin/districts/{dist_id}", json={"name": "Hacked"}, headers=admin_headers).status_code == 403
    assert client.post(f"/api/admin/districts/{dist_id}/reassign", json={"new_zone_id": zone_bc.id, "reason": "Hacked"}, headers=admin_headers).status_code == 403
    assert client.delete(f"/api/admin/districts/{dist_id}", headers=admin_headers).status_code == 403


def test_master_configuration_audit_history_endpoint(client: TestClient, db_session: Session, seeded_data: dict):
    """Test retrieving configuration change history through the dedicated audit history API."""
    sa_token = create_access_token(data={"sub": str(seeded_data["super_admin"].id), "role": RoleEnum.SUPER_ADMIN.value})
    sa_headers = {"Authorization": f"Bearer {sa_token}"}
    admin_token = create_access_token(data={"sub": str(seeded_data["admin"].id), "role": RoleEnum.ADMIN.value})
    admin_headers = {"Authorization": f"Bearer {admin_token}"}

    # Super Admin can view audit history
    res = client.get("/api/admin/history", headers=sa_headers)
    assert res.status_code == 200
    logs = res.json()
    assert isinstance(logs, list)

    # Filter by target_table
    filtered_res = client.get("/api/admin/history?target_table=editions", headers=sa_headers)
    assert filtered_res.status_code == 200

    # Admin is blocked from master audit history (HTTP 403)
    admin_res = client.get("/api/admin/history", headers=admin_headers)
    assert admin_res.status_code == 403
