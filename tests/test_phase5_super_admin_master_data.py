"""
POLYTECHFEST 2026–27 — PHASE 5 VALIDATION TEST SUITE
Master Data Management Verification (/admin/master-data)
Verifies:
1. Exact Subsection Order (1. Districts -> 2. Zones -> 3. Departments -> 4. Institutions) and Modals.
2. Strict Server-Side Role Gating (Super Admin 200 vs Admin 403 vs HoS 403 vs Unauthenticated 302).
3. Read-Only Viewing Edition Context (?edition_id=X never activates or mutates DB).
4. District CRUD, Unique Validation & Status Toggling.
5. Edition-Scoped District-Zone Allocations (ADR-01, ADR-02).
6. District Reassignment with Mandatory Justification & Audit Log (ADR-09).
7. Department-Institution Relationships & Duplicate Code Rejection per Institution.
8. Institution Zone Derivation (Institution -> District -> DistrictZoneMapping.zone) & No Direct Zone Column.
9. Deletion Safety Blocks (District with institutions, Institution/Department with projects).
10. Archived Edition Immutability (allocations and reassignments locked).
11. Invalid & Missing References Handling (non-existent foreign keys).
12. Prevention of Unauthorized Direct Institution-to-Zone Assignment.
"""
import pytest
from datetime import datetime, timezone
from fastapi.testclient import TestClient
from sqlalchemy.orm import Session

from app.core.config import settings
from app.core.security import create_access_token, RoleEnum
from app.models.edition import Edition
from app.models.geography import District, Zone, DistrictZoneMapping
from app.models.institution import Institution, Department
from app.models.project import Project, LifecycleStatusEnum
from app.models.audit import AuditLog
from app.schemas.master import InstitutionCreate, InstitutionUpdate


def _set_auth_cookie(client: TestClient, user):
    """Helper to set authenticated session cookie on test client."""
    token = create_access_token({
        "sub": str(user.id),
        "email": user.email,
        "role": user.role,
        "full_name": user.full_name,
    })
    client.cookies.set(settings.COOKIE_NAME, token)
    return token


def _get_auth_headers(user):
    """Helper to generate Bearer Authorization headers for API calls."""
    token = create_access_token({
        "sub": str(user.id),
        "email": user.email,
        "role": user.role,
        "full_name": user.full_name,
    })
    return {"Authorization": f"Bearer {token}"}


# =========================================================================
# 1. Exact Subsection Order & Modal Catalog
# =========================================================================
def test_master_data_view_renders_exact_subsection_order_and_modals(client: TestClient, seeded_data: dict):
    """
    Test 1: Verify Super Admin access to /admin/master-data renders the four
    subsections in EXACT order:
    1. Districts -> 2. Zones -> 3. Departments -> 4. Institutions
    Also checks all 8 modals and script linkage.
    """
    sa_user = seeded_data["super_admin"]
    _set_auth_cookie(client, sa_user)

    res = client.get("/admin/master-data")
    assert res.status_code == 200
    html = res.text

    # 1. Shell & Navigation active state
    assert "admin-shell-container" in html
    assert "Master Data Configuration Console" in html
    assert 'class="admin-nav-item active" data-nav-id="master-data"' in html

    # 2. Strict Tab Order in Navigation Bar
    idx_tab_districts = html.find('id="tab-btn-districts"')
    idx_tab_zones = html.find('id="tab-btn-zones"')
    idx_tab_departments = html.find('id="tab-btn-departments"')
    idx_tab_institutions = html.find('id="tab-btn-institutions"')

    assert idx_tab_districts != -1, "tab-btn-districts not found"
    assert idx_tab_zones != -1, "tab-btn-zones not found"
    assert idx_tab_departments != -1, "tab-btn-departments not found"
    assert idx_tab_institutions != -1, "tab-btn-institutions not found"

    assert idx_tab_districts < idx_tab_zones, "Districts tab must precede Zones tab"
    assert idx_tab_zones < idx_tab_departments, "Zones tab must precede Departments tab"
    assert idx_tab_departments < idx_tab_institutions, "Departments tab must precede Institutions tab"

    # 3. Strict Section Containers Order in Template Content
    idx_sec_districts = html.find('id="section-districts"')
    idx_sec_zones = html.find('id="section-zones"')
    idx_sec_departments = html.find('id="section-departments"')
    idx_sec_institutions = html.find('id="section-institutions"')

    assert idx_sec_districts != -1, "section-districts not found"
    assert idx_sec_zones != -1, "section-zones not found"
    assert idx_sec_departments != -1, "section-departments not found"
    assert idx_sec_institutions != -1, "section-institutions not found"

    assert idx_sec_districts < idx_sec_zones, "Districts section must precede Zones section"
    assert idx_sec_zones < idx_sec_departments, "Zones section must precede Departments section"
    assert idx_sec_departments < idx_sec_institutions, "Departments section must precede Institutions section"

    # 4. Modals presence
    assert 'id="modal-create-district"' in html
    assert 'id="modal-edit-district"' in html
    assert 'id="modal-reassign-district"' in html
    assert 'id="modal-create-department"' in html
    assert 'id="modal-edit-department"' in html
    assert 'id="modal-create-institution"' in html
    assert 'id="modal-edit-institution"' in html
    assert 'id="modal-institution-contacts"' in html

    # 5. Client Script linkage
    assert "/static/js/administration/super_admin/master_data.js" in html


# =========================================================================
# 2. Strict Role Gating
# =========================================================================
def test_master_data_strict_role_gating(client: TestClient, seeded_data: dict):
    """
    Test 2: Verify strict server-side authorization:
    - Unauthenticated -> 302/307 Redirect to /login
    - Operational Admin (RoleEnum.ADMIN) -> 403 Forbidden
    - Head of Section (RoleEnum.HOS) -> 403 Forbidden
    """
    # 1. Unauthenticated
    client.cookies.clear()
    res = client.get("/admin/master-data", follow_redirects=False)
    assert res.status_code in (302, 307)
    assert "/login" in res.headers.get("location", "")

    # 2. Operational Admin
    admin_user = seeded_data["admin"]
    _set_auth_cookie(client, admin_user)
    res = client.get("/admin/master-data")
    assert res.status_code == 403
    assert "Super Admin governance only" in res.text

    # 3. Head of Section
    hos_user = seeded_data["hos_cs_1"]
    _set_auth_cookie(client, hos_user)
    res = client.get("/admin/master-data")
    assert res.status_code == 403


# =========================================================================
# 3. Read-Only Viewing Edition Context
# =========================================================================
def test_read_only_viewing_edition_context(client: TestClient, db_session: Session, seeded_data: dict):
    """
    Test 3: Changing ?edition_id=X provides read-only viewing context and
    MUST NEVER activate, deactivate, or mutate any edition in the database.
    """
    sa_user = seeded_data["super_admin"]
    _set_auth_cookie(client, sa_user)

    active_edition = seeded_data["edition"]
    assert active_edition.is_active is True

    # Create an inactive historical edition
    historical_edition = Edition(code="2025-26", name="Poly Techfest 2025-26", is_active=False)
    db_session.add(historical_edition)
    db_session.commit()
    db_session.refresh(historical_edition)
    assert historical_edition.is_active is False

    # Access /admin/master-data with ?edition_id={historical_edition.id}
    res = client.get(f"/admin/master-data?edition_id={historical_edition.id}")
    assert res.status_code == 200
    html = res.text

    # Verifies viewing context banner reflects the historical edition
    assert "Viewing Season: Poly Techfest 2025-26 (2025-26)" in html
    assert "Inactive Historical Season" in html

    # CRITICAL INVARIANT: Database state must be completely untouched
    db_session.refresh(historical_edition)
    db_session.refresh(active_edition)
    assert historical_edition.is_active is False, "Viewing an edition must NOT activate it!"
    assert active_edition.is_active is True, "Active edition must NOT be deactivated by viewing!"


# =========================================================================
# 4. District CRUD & Validation
# =========================================================================
def test_district_crud_and_validation(client: TestClient, db_session: Session, seeded_data: dict):
    """
    Test 4: Verify District creation, duplicate validation, editing, and activation toggling.
    """
    sa_user = seeded_data["super_admin"]
    sa_headers = _get_auth_headers(sa_user)
    admin_headers = _get_auth_headers(seeded_data["admin"])

    # 1. Super Admin creates district
    payload = {"name": "Guntur", "state": "Andhra Pradesh"}
    create_res = client.post("/api/admin/districts", json=payload, headers=sa_headers)
    assert create_res.status_code == 201
    created_dist = create_res.json()
    assert created_dist["name"] == "Guntur"
    assert created_dist["state"] == "Andhra Pradesh"
    assert created_dist["is_active"] is True
    dist_id = created_dist["id"]

    # 2. Duplicate district name rejected
    dup_res = client.post("/api/admin/districts", json=payload, headers=sa_headers)
    assert dup_res.status_code == 400
    assert "already exists" in dup_res.json()["detail"].lower()

    # 3. Super Admin updates district
    edit_res = client.put(f"/api/admin/districts/{dist_id}", json={"name": "Guntur Urban", "state": "Andhra Pradesh"}, headers=sa_headers)
    assert edit_res.status_code == 200
    assert edit_res.json()["name"] == "Guntur Urban"

    # 4. Status toggle
    status_res = client.patch(f"/api/admin/districts/{dist_id}/status", json={"is_active": False}, headers=sa_headers)
    assert status_res.status_code == 200
    assert status_res.json()["is_active"] is False

    # 5. Operational Admin denied write access
    admin_res = client.post("/api/admin/districts", json={"name": "Prakasam", "state": "Andhra Pradesh"}, headers=admin_headers)
    assert admin_res.status_code == 403


# =========================================================================
# 5. Edition-Scoped District-Zone Allocations
# =========================================================================
def test_edition_scoped_district_zone_allocations(client: TestClient, db_session: Session, seeded_data: dict):
    """
    Test 5: Verify district-to-zone allocations are edition-scoped (ADR-01, ADR-02).
    """
    sa_user = seeded_data["super_admin"]
    sa_headers = _get_auth_headers(sa_user)
    edition = seeded_data["edition"]
    zone_bc = seeded_data["zone_bc"]

    # Create unallocated district
    new_dist = District(name="Chittoor", state="Andhra Pradesh")
    db_session.add(new_dist)
    db_session.commit()
    db_session.refresh(new_dist)

    # 1. Allocate to zone_bc in edition
    alloc_res = client.post(
        f"/api/admin/editions/{edition.id}/allocations",
        json={"district_id": new_dist.id, "zone_id": zone_bc.id},
        headers=sa_headers,
    )
    assert alloc_res.status_code == 201
    alloc_data = alloc_res.json()
    assert alloc_data["district_id"] == new_dist.id
    assert alloc_data["zone_id"] == zone_bc.id
    assert alloc_data["edition_id"] == edition.id

    # 2. Duplicate allocation in same edition rejected
    dup_alloc = client.post(
        f"/api/admin/editions/{edition.id}/allocations",
        json={"district_id": new_dist.id, "zone_id": zone_bc.id},
        headers=sa_headers,
    )
    assert dup_alloc.status_code == 400

    # 3. Create second edition and verify district is NOT allocated there
    ed2 = Edition(code="2027-28", name="Poly Techfest 2027-28", is_active=False)
    db_session.add(ed2)
    db_session.commit()
    db_session.refresh(ed2)

    ed2_allocs = client.get(f"/api/admin/editions/{ed2.id}/allocations", headers=sa_headers)
    assert ed2_allocs.status_code == 200
    ed2_dist_ids = [a["district_id"] for a in ed2_allocs.json()]
    assert new_dist.id not in ed2_dist_ids, "Allocation in edition 1 must not bleed into edition 2"


# =========================================================================
# 6. District Reassignment & Mandatory Audit Justification
# =========================================================================
def test_district_reassignment_with_mandatory_audit_justification(client: TestClient, db_session: Session, seeded_data: dict):
    """
    Test 6: Verify district reassignment requires mandatory audit reason (>= 5 chars)
    and records an AuditLog event (ADR-09).
    """
    sa_user = seeded_data["super_admin"]
    sa_headers = _get_auth_headers(sa_user)
    admin_headers = _get_auth_headers(seeded_data["admin"])

    edition = seeded_data["edition"]
    dist1 = seeded_data["district_1"]  # initially in zone_bc
    zone_nz = seeded_data["zone_nz"]

    # 1. Empty/short reason rejected
    short_res = client.post(
        f"/api/admin/districts/{dist1.id}/reassign",
        json={"new_zone_id": zone_nz.id, "reason": "tiny"},
        headers=sa_headers,
    )
    assert short_res.status_code in (400, 422)

    # 2. Valid reassignment with audited justification
    valid_reason = "Administrative boundary restructuring for 2026-27"
    reassign_res = client.post(
        f"/api/admin/districts/{dist1.id}/reassign",
        json={"new_zone_id": zone_nz.id, "reason": valid_reason},
        headers=sa_headers,
    )
    assert reassign_res.status_code == 200
    updated_dist = reassign_res.json()
    assert updated_dist["zone_id"] == zone_nz.id
    assert updated_dist["zone_code"] == zone_nz.code

    # 3. Verify AuditLog entry was recorded
    audit_entry = (
        db_session.query(AuditLog)
        .filter(
            AuditLog.action == "DISTRICT_ZONE_REASSIGNED",
            AuditLog.user_id == sa_user.id,
        )
        .order_by(AuditLog.id.desc())
        .first()
    )
    assert audit_entry is not None
    assert audit_entry.after_state and valid_reason in audit_entry.after_state.get("reason", "")

    # 4. Operational Admin denied
    admin_reassign = client.post(
        f"/api/admin/districts/{dist1.id}/reassign",
        json={"new_zone_id": zone_nz.id, "reason": "Unauthorized attempt"},
        headers=admin_headers,
    )
    assert admin_reassign.status_code == 403


# =========================================================================
# 7. Department-Institution Relationships & Validation
# =========================================================================
def test_department_institution_relationships_and_crud(client: TestClient, db_session: Session, seeded_data: dict):
    """
    Test 7: Verify Department CRUD under an institution. Duplicate code
    under same institution is rejected, but same code across different
    institutions is allowed.
    """
    sa_user = seeded_data["super_admin"]
    sa_headers = _get_auth_headers(sa_user)
    inst_1 = seeded_data["inst_1"]
    inst_2 = seeded_data["inst_2"]

    # 1. Create Department under inst_1
    dept_payload = {
        "institution_id": inst_1.id,
        "code": "EEE",
        "name": "Electrical & Electronics Engineering",
    }
    create_res = client.post("/api/admin/departments", json=dept_payload, headers=sa_headers)
    assert create_res.status_code == 201
    created_dept = create_res.json()
    assert created_dept["code"] == "EEE"
    assert created_dept["institution_id"] == inst_1.id
    dept_id = created_dept["id"]

    # 2. Duplicate code under same institution rejected
    dup_res = client.post("/api/admin/departments", json=dept_payload, headers=sa_headers)
    assert dup_res.status_code == 400
    assert "already exists" in dup_res.json()["detail"].lower()

    # 3. Same code under DIFFERENT institution is allowed
    dept_inst2_payload = {
        "institution_id": inst_2.id,
        "code": "EEE",
        "name": "Electrical & Electronics Engineering",
    }
    diff_res = client.post("/api/admin/departments", json=dept_inst2_payload, headers=sa_headers)
    assert diff_res.status_code == 201
    assert diff_res.json()["institution_id"] == inst_2.id

    # 4. Update department
    update_res = client.put(f"/api/admin/departments/{dept_id}", json={"name": "Dept of EEE"}, headers=sa_headers)
    assert update_res.status_code == 200
    assert update_res.json()["name"] == "Dept of EEE"


# =========================================================================
# 8. Institution Zone Derivation & Direct Zone Column Prevention
# =========================================================================
def test_institution_zone_derivation_and_crud(client: TestClient, db_session: Session, seeded_data: dict):
    """
    Test 8: Verify institution's zone is DERIVED via Institution -> District -> Zone.
    Also verifies Institution model and create schemas contain NO direct zone_id column.
    """
    sa_user = seeded_data["super_admin"]
    sa_headers = _get_auth_headers(sa_user)
    district_1 = seeded_data["district_1"]  # Mapped to zone_bc

    # 1. Architectural Invariant Check: Institution model has NO zone_id column
    inst_columns = [col.name for col in Institution.__table__.columns]
    assert "zone_id" not in inst_columns, "Critical Invariant: Institution table must NOT have a zone_id column!"

    # 2. Architectural Invariant Check: Schemas do not accept zone_id
    schema_fields = list(InstitutionCreate.__fields__.keys())
    assert "zone_id" not in schema_fields, "InstitutionCreate schema must NOT accept zone_id!"

    # 3. Super Admin creates institution under district_1
    inst_payload = {
        "district_id": district_1.id,
        "code": "GPT03",
        "name": "Govt Polytechnic Machilipatnam",
        "address": "Machilipatnam, Krishna Dist",
        "principal_name": "Dr. K. Rao",
        "principal_designation": "Principal",
        "contact_email": "principal.gpt03@gov.in",
        "contact_phone": "9876543210",
    }
    create_res = client.post("/api/admin/institutions", json=inst_payload, headers=sa_headers)
    assert create_res.status_code == 201
    created_inst = create_res.json()
    assert created_inst["code"] == "GPT03"
    assert created_inst["district_id"] == district_1.id
    # API response computes derived zone
    assert created_inst["zone_code"] is not None

    # 4. Check UI view renders derived zone
    _set_auth_cookie(client, sa_user)
    ui_res = client.get("/admin/master-data?section=institutions")
    assert ui_res.status_code == 200
    assert "Govt Polytechnic Machilipatnam" in ui_res.text
    assert "GPT03" in ui_res.text


# =========================================================================
# 9. Deletion Safety Blocks
# =========================================================================
def test_deletion_safety_blocks(client: TestClient, db_session: Session, seeded_data: dict):
    """
    Test 9: Verify deletion protection:
    - District with institutions cannot be deleted (400).
    - Institution with project proposals cannot be deleted (400).
    - Department with project proposals cannot be deleted (400).
    """
    sa_user = seeded_data["super_admin"]
    sa_headers = _get_auth_headers(sa_user)
    district_1 = seeded_data["district_1"]
    inst_1 = seeded_data["inst_1"]
    dept_cs_1 = seeded_data["dept_cs_1"]
    edition = seeded_data["edition"]

    # 1. District has inst_1 -> deletion must fail
    dist_del_res = client.delete(f"/api/admin/districts/{district_1.id}", headers=sa_headers)
    assert dist_del_res.status_code == 400
    assert "referenced by institutions" in dist_del_res.json()["detail"].lower()

    # 2. Create a project under inst_1 / dept_cs_1
    proj = Project(
        edition_id=edition.id,
        institution_id=inst_1.id,
        department_id=dept_cs_1.id,
        hos_user_id=seeded_data["hos_cs_1"].id,
        title="Autonomous Drone for Disaster Relief",
        discipline="Computer Science",
        problem_statement="Investigate relational integrity.",
        proposed_solution="Enforce cascading blocks.",
        objectives="Preserve references.",
        abstract="Comprehensive validation test.",
        status=LifecycleStatusEnum.DRAFT.value,
    )
    db_session.add(proj)
    db_session.commit()

    # 3. Institution deletion must fail
    inst_del_res = client.delete(f"/api/admin/institutions/{inst_1.id}", headers=sa_headers)
    assert inst_del_res.status_code == 400
    assert "project" in inst_del_res.json()["detail"].lower()

    # 4. Department deletion must fail
    dept_del_res = client.delete(f"/api/admin/departments/{dept_cs_1.id}", headers=sa_headers)
    assert dept_del_res.status_code == 400
    assert "project" in dept_del_res.json()["detail"].lower()


# =========================================================================
# 10. Archived Edition Restrictions
# =========================================================================
def test_archived_edition_restrictions(client: TestClient, db_session: Session, seeded_data: dict):
    """
    Test 10: Verify allocations and reassignments in archived editions are immutable.
    """
    sa_user = seeded_data["super_admin"]
    sa_headers = _get_auth_headers(sa_user)
    district_1 = seeded_data["district_1"]
    zone_bc = seeded_data["zone_bc"]
    zone_nz = seeded_data["zone_nz"]

    # Create archived edition
    archived_ed = Edition(
        code="2023-24",
        name="Poly Techfest 2023-24",
        is_active=False,
        archived_at=datetime.now(timezone.utc),
    )
    db_session.add(archived_ed)
    db_session.commit()
    db_session.refresh(archived_ed)

    # 1. Attempt to create allocation in archived edition -> 400 Bad Request
    create_alloc_res = client.post(
        f"/api/admin/editions/{archived_ed.id}/allocations",
        json={"district_id": district_1.id, "zone_id": zone_bc.id},
        headers=sa_headers,
    )
    assert create_alloc_res.status_code == 400
    assert "archived" in create_alloc_res.json()["detail"].lower()

    # 2. Attempt to reassign in archived edition -> 400 Bad Request
    reassign_res = client.put(
        f"/api/admin/editions/{archived_ed.id}/allocations/{district_1.id}",
        json={"zone_id": zone_nz.id, "reason": "Testing immutability on archived season"},
        headers=sa_headers,
    )
    assert reassign_res.status_code == 400
    assert "archived" in reassign_res.json()["detail"].lower()


# =========================================================================
# 11. Invalid & Missing References Handling
# =========================================================================
def test_invalid_and_missing_references(client: TestClient, seeded_data: dict):
    """
    Test 11: Verify non-existent foreign keys return appropriate 404 or 400 errors.
    """
    sa_user = seeded_data["super_admin"]
    sa_headers = _get_auth_headers(sa_user)
    edition = seeded_data["edition"]

    # 1. Create institution with non-existent district_id=99999
    inst_res = client.post(
        "/api/admin/institutions",
        json={"district_id": 99999, "code": "FAKE01", "name": "Nonexistent District Poly"},
        headers=sa_headers,
    )
    assert inst_res.status_code in (400, 404)

    # 2. Create department with non-existent institution_id=99999
    dept_res = client.post(
        "/api/admin/departments",
        json={"institution_id": 99999, "code": "CS", "name": "Computer Science"},
        headers=sa_headers,
    )
    assert dept_res.status_code in (400, 404)

    # 3. Allocate non-existent district_id=99999
    alloc_res = client.post(
        f"/api/admin/editions/{edition.id}/allocations",
        json={"district_id": 99999, "zone_id": seeded_data["zone_bc"].id},
        headers=sa_headers,
    )
    assert alloc_res.status_code in (400, 404)

    # 4. Reassign district to non-existent zone_id=99999
    reassign_res = client.post(
        f"/api/admin/districts/{seeded_data['district_1'].id}/reassign",
        json={"new_zone_id": 99999, "reason": "Attempting invalid zone reassignment"},
        headers=sa_headers,
    )
    assert reassign_res.status_code in (400, 404)
