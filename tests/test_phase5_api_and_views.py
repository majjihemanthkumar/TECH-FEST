import io
import pytest
from datetime import datetime, timezone
from fastapi.testclient import TestClient
from sqlalchemy.orm import Session

from app.core.config import settings
from app.core.security import RoleEnum, create_access_token
from app.models.edition import Edition
from app.models.geography import Zone, District, DistrictZoneMapping
from app.models.institution import Institution, Department
from app.models.project import Project, LifecycleStatusEnum
from app.models.user import User
from app.models.validator import ProjectValidatorAssignment
from app.services.master_service import MasterService
from app.services.project_service import ProjectService
from tests.test_project_lifecycle_and_identity import make_valid_project_payload
from tests.test_progress_and_dashboards import create_approved_project


# =====================================================================
# 1. Master API Modernization (Step 5.1)
# =====================================================================

def test_global_district_creation_without_zone(client: TestClient, db_session: Session, seeded_data: dict):
    """District creation must not require a zone (Step 5.1)."""
    sa_token = create_access_token(data={"sub": str(seeded_data["super_admin"].id), "role": RoleEnum.SUPER_ADMIN.value})
    headers = {"Authorization": f"Bearer {sa_token}"}

    payload = {
        "name": "Global Test District",
        "state": "Andhra Pradesh"
    }
    res = client.post("/api/admin/districts", json=payload, headers=headers)
    assert res.status_code == 201
    data = res.json()
    assert data["name"] == "Global Test District"
    assert data["zone_id"] is None
    assert data["zone_code"] is None

    # Verify persisted in database
    d = db_session.query(District).filter(District.name == "Global Test District").first()
    assert d is not None


def test_global_zone_creation_without_edition(client: TestClient, db_session: Session, seeded_data: dict):
    """Zone creation must not require an edition (Step 5.1)."""
    sa_token = create_access_token(data={"sub": str(seeded_data["super_admin"].id), "role": RoleEnum.SUPER_ADMIN.value})
    headers = {"Authorization": f"Bearer {sa_token}"}

    payload = {
        "code": "GZ99",
        "name": "Global Test Zone"
    }
    res = client.post("/api/admin/zones", json=payload, headers=headers)
    assert res.status_code == 201
    data = res.json()
    assert data["code"] == "GZ99"
    assert data["name"] == "Global Test Zone"
    assert data.get("edition_id") is None

    # Verify persisted in database
    z = db_session.query(Zone).filter(Zone.code == "GZ99").first()
    assert z is not None


def test_global_institution_creation_without_edition(client: TestClient, db_session: Session, seeded_data: dict):
    """Institution creation must not require an edition and requires a valid permanent district (Step 5.1)."""
    sa_token = create_access_token(data={"sub": str(seeded_data["super_admin"].id), "role": RoleEnum.SUPER_ADMIN.value})
    headers = {"Authorization": f"Bearer {sa_token}"}

    district = seeded_data["district_1"]
    payload = {
        "code": "GINST99",
        "name": "Global Polytechnic 99",
        "district_id": district.id,
        "address": "State Highway, AP",
        "affiliation_details": "SBTET AP"
    }
    res = client.post("/api/admin/institutions", json=payload, headers=headers)
    assert res.status_code == 201
    data = res.json()
    assert data["code"] == "GINST99"
    assert data["district_id"] == district.id
    assert data.get("edition_id") is None

    # Invalid district reference check
    bad_payload = {
        "code": "GINST_BAD",
        "name": "Bad District Poly",
        "district_id": 999999
    }
    bad_res = client.post("/api/admin/institutions", json=bad_payload, headers=headers)
    assert bad_res.status_code in [400, 404]


def test_global_department_creation_under_institution(client: TestClient, db_session: Session, seeded_data: dict):
    """Departments must belong to global institutions (Step 5.1)."""
    sa_token = create_access_token(data={"sub": str(seeded_data["super_admin"].id), "role": RoleEnum.SUPER_ADMIN.value})
    headers = {"Authorization": f"Bearer {sa_token}"}

    inst = seeded_data["inst_1"]
    payload = {
        "institution_id": inst.id,
        "code": "AI",
        "name": "Artificial Intelligence & Data Science"
    }
    res = client.post("/api/admin/departments", json=payload, headers=headers)
    assert res.status_code == 201
    data = res.json()
    assert data["code"] == "AI"
    assert data["institution_id"] == inst.id


# =====================================================================
# 2. Edition Allocation API (Step 5.2)
# =====================================================================

def test_edition_allocation_crud_and_archived_locking(client: TestClient, db_session: Session, seeded_data: dict):
    """Test full CRUD operations on edition allocations including duplicate prevention and archived lock."""
    sa_token = create_access_token(data={"sub": str(seeded_data["super_admin"].id), "role": RoleEnum.SUPER_ADMIN.value})
    sa_headers = {"Authorization": f"Bearer {sa_token}"}

    edition = seeded_data["edition"]

    # Create new district and zone via MasterService
    new_dist = MasterService.create_district(db_session, {"name": "P5 District CRUD", "state": "Andhra Pradesh"})
    new_zone = MasterService.create_zone(db_session, {"code": "P5Z", "name": "P5 Zone"})

    # 1. CREATE Allocation
    res = client.post(
        f"/api/admin/editions/{edition.id}/allocations",
        json={"district_id": new_dist.id, "zone_id": new_zone.id},
        headers=sa_headers,
    )
    assert res.status_code == 201
    alloc_data = res.json()
    assert alloc_data["edition_id"] == edition.id
    assert alloc_data["district_id"] == new_dist.id
    assert alloc_data["zone_id"] == new_zone.id

    # 2. DUPLICATE Allocation Rejection
    dup_res = client.post(
        f"/api/admin/editions/{edition.id}/allocations",
        json={"district_id": new_dist.id, "zone_id": new_zone.id},
        headers=sa_headers,
    )
    assert dup_res.status_code in [400, 409]

    # 3. GET Allocations
    get_res = client.get(f"/api/admin/editions/{edition.id}/allocations", headers=sa_headers)
    assert get_res.status_code == 200
    allocations = get_res.json()
    assert any(a["district_id"] == new_dist.id and a["zone_id"] == new_zone.id for a in allocations)

    # 4. UPDATE / Reassign Allocation
    target_zone = seeded_data["zone_bc"]
    update_res = client.put(
        f"/api/admin/editions/{edition.id}/allocations/{new_dist.id}",
        json={"zone_id": target_zone.id, "reason": "Administrative rebalance"},
        headers=sa_headers,
    )
    assert update_res.status_code == 200
    assert update_res.json()["zone_id"] == target_zone.id

    # 5. DELETE Allocation
    del_res = client.delete(f"/api/admin/editions/{edition.id}/allocations/{new_dist.id}", headers=sa_headers)
    assert del_res.status_code == 200

    # Verify removed
    check_mapping = db_session.query(DistrictZoneMapping).filter(
        DistrictZoneMapping.edition_id == edition.id,
        DistrictZoneMapping.district_id == new_dist.id
    ).first()
    assert check_mapping is None

    # 6. ARCHIVED Edition Locking
    archived_edition = Edition(code="2020-21", name="Archived Edition", is_active=False)
    db_session.add(archived_edition)
    db_session.commit()
    db_session.refresh(archived_edition)
    MasterService.archive_edition(db_session, archived_edition.id)

    arch_res = client.post(
        f"/api/admin/editions/{archived_edition.id}/allocations",
        json={"district_id": new_dist.id, "zone_id": new_zone.id},
        headers=sa_headers,
    )
    assert arch_res.status_code == 400
    assert "archived" in arch_res.json()["detail"].lower()


def test_cross_edition_allocation_isolation(client: TestClient, db_session: Session, seeded_data: dict):
    """A district can be assigned to different zones in different editions (ADR-02)."""
    sa_token = create_access_token(data={"sub": str(seeded_data["super_admin"].id), "role": RoleEnum.SUPER_ADMIN.value})
    sa_headers = {"Authorization": f"Bearer {sa_token}"}

    ed1 = seeded_data["edition"]
    ed2 = Edition(code="2027-28-ISO", name="Polyfest 2027-28", is_active=False)
    db_session.add(ed2)
    db_session.commit()
    db_session.refresh(ed2)

    dist = MasterService.create_district(db_session, {"name": "Floating District", "state": "Andhra Pradesh"})
    zone_a = MasterService.create_zone(db_session, {"code": "ZA", "name": "Zone Alpha"})
    zone_b = MasterService.create_zone(db_session, {"code": "ZB", "name": "Zone Beta"})

    # Allocate dist -> zone_a in ed1
    res1 = client.post(
        f"/api/admin/editions/{ed1.id}/allocations",
        json={"district_id": dist.id, "zone_id": zone_a.id},
        headers=sa_headers,
    )
    assert res1.status_code == 201

    # Allocate dist -> zone_b in ed2
    res2 = client.post(
        f"/api/admin/editions/{ed2.id}/allocations",
        json={"district_id": dist.id, "zone_id": zone_b.id},
        headers=sa_headers,
    )
    assert res2.status_code == 201

    # Verify isolation
    m1 = db_session.query(DistrictZoneMapping).filter(
        DistrictZoneMapping.edition_id == ed1.id,
        DistrictZoneMapping.district_id == dist.id,
    ).first()
    m2 = db_session.query(DistrictZoneMapping).filter(
        DistrictZoneMapping.edition_id == ed2.id,
        DistrictZoneMapping.district_id == dist.id,
    ).first()
    assert m1.zone_id == zone_a.id
    assert m2.zone_id == zone_b.id


def test_allocation_api_copy_and_rbac(client: TestClient, db_session: Session, seeded_data: dict):
    """Test copying allocations between editions and enforcing RBAC on allocation endpoints."""
    sa_token = create_access_token(data={"sub": str(seeded_data["super_admin"].id), "role": RoleEnum.SUPER_ADMIN.value})
    sa_headers = {"Authorization": f"Bearer {sa_token}"}
    admin_token = create_access_token(data={"sub": str(seeded_data["admin"].id), "role": RoleEnum.ADMIN.value})
    admin_headers = {"Authorization": f"Bearer {admin_token}"}

    ed_source = seeded_data["edition"]
    ed_target = Edition(code="2029-30-CPY", name="Polyfest 2029-30 Target", is_active=False)
    db_session.add(ed_target)
    db_session.commit()
    db_session.refresh(ed_target)

    # RBAC: Admin can view allocations
    view_res = client.get(f"/api/admin/editions/{ed_source.id}/allocations", headers=admin_headers)
    assert view_res.status_code == 200

    # RBAC: Admin cannot copy allocations (Super Admin only)
    admin_copy_res = client.post(
        f"/api/admin/editions/{ed_target.id}/allocations/copy",
        json={"source_edition_id": ed_source.id},
        headers=admin_headers,
    )
    assert admin_copy_res.status_code == 403

    # Super Admin performs copy
    copy_res = client.post(
        f"/api/admin/editions/{ed_target.id}/allocations/copy",
        json={"source_edition_id": ed_source.id},
        headers=sa_headers,
    )
    assert copy_res.status_code == 200
    copied_mappings = copy_res.json()
    assert len(copied_mappings) >= 2
    assert all(m["edition_id"] == ed_target.id for m in copied_mappings)


# =====================================================================
# 3. Project API Modernization (Step 5.3)
# =====================================================================

def test_project_district_snapshot_and_zone_resolution(client: TestClient, db_session: Session, seeded_data: dict):
    """Project district snapshot must resolve zone via DistrictZoneMapping and remain historically stable."""
    hos = seeded_data["hos_cs_1"]
    hos_token = create_access_token(data={"sub": str(hos.id), "role": RoleEnum.HOS.value})
    headers = {"Authorization": f"Bearer {hos_token}"}

    inst = seeded_data["inst_1"]
    dist1 = seeded_data["district_1"]

    # 1. Create project as HoS with valid team bounds (3 students)
    create_payload = make_valid_project_payload(title="Phase 5 Autonomous Solar Rover", student_count=3)
    create_res = client.post("/api/projects", json=create_payload, headers=headers)
    assert create_res.status_code == 201
    proj_data = create_res.json()
    proj_id = proj_data["id"]

    # Verify snapshot and zone resolution
    assert proj_data["district_id"] == dist1.id
    assert proj_data["zone_code"] == seeded_data["zone_bc"].code

    # 2. Historical stability check: Move the institution to a different district
    dist2 = seeded_data["district_2"]
    inst.district_id = dist2.id
    db_session.commit()

    # Re-fetch project detail
    detail_res = client.get(f"/api/projects/{proj_id}", headers=headers)
    assert detail_res.status_code == 200
    refetched = detail_res.json()

    # The project's district MUST NOT be derived from the institution's current district (ADR-01)
    assert refetched["district_id"] == dist1.id
    assert refetched["zone_code"] == seeded_data["zone_bc"].code


# =====================================================================
# 4. User Service CSV Bulk Import (Step 5.5)
# =====================================================================

def test_csv_bulk_import_global_institutions_and_cross_edition_isolation(
    client: TestClient, db_session: Session, seeded_data: dict
):
    """Test CSV bulk import with global institutions, department validation, and edition zone isolation."""
    sa_token = create_access_token(data={"sub": str(seeded_data["super_admin"].id), "role": RoleEnum.SUPER_ADMIN.value})
    headers = {"Authorization": f"Bearer {sa_token}"}

    edition1 = seeded_data["edition"]

    # Create Edition 2 and a foreign zone allocated only in Edition 2
    edition2 = Edition(code="2028-CSV-ED2", name="Edition 2", is_active=False)
    db_session.add(edition2)
    db_session.commit()
    db_session.refresh(edition2)

    foreign_zone = MasterService.create_zone(db_session, {"code": "FZ99", "name": "Foreign Zone for Edition 2", "edition_id": edition2.id})
    foreign_dist = MasterService.create_district(db_session, {"name": "Foreign Dist", "state": "AP"})
    MasterService.allocate_district_to_zone(db_session, edition2.id, foreign_dist.id, foreign_zone.id)

    # Create a Global Institution
    global_inst = MasterService.create_institution(db_session, {
        "code": "GINST_CSV",
        "name": "Global Polytechnic CSV Test",
        "district_id": seeded_data["district_1"].id,
    })

    global_dept = Department(
        institution_id=global_inst.id,
        code="MEC",
        name="Mechanical Engineering",
    )
    db_session.add(global_dept)
    db_session.commit()

    # CSV with:
    # 1. Valid user under global institution and allocated zone in Edition 1
    # 2. User with foreign_zone (not allocated to Edition 1) -> must fail with isolation error
    # 3. User with unknown institution code -> must fail
    # 4. User with invalid department under global institution -> must fail
    csv_content = (
        "full_name,email,role,institution_code,department_code,zone_code,password\n"
        "Prof. Valid Global,valid.global@polyfest.in,HOS,GINST_CSV,MEC,,Secret123!\n"
        "Prof. Cross Leak,cross.leak@polyfest.in,ZONAL_PRINCIPAL,,,FZ99,Secret123!\n"
        "Dr. Bad Inst,bad.inst@polyfest.in,PRINCIPAL,UNKNOWN99,,,Secret123!\n"
        "Prof. Bad Dept,bad.dept@polyfest.in,HOS,GINST_CSV,INVALID_DEPT,,Secret123!\n"
    )

    files = {"file": ("test_import.csv", io.BytesIO(csv_content.encode("utf-8")), "text/csv")}
    data = {"edition_id": edition1.id}

    res = client.post("/api/admin/users/bulk-csv", data=data, files=files, headers=headers)
    assert res.status_code == 200
    res_data = res.json()

    assert res_data["total_processed"] == 4
    assert res_data["created_count"] == 1
    assert len(res_data["errors"]) == 3

    errors_text = [e["error"] for e in res_data["errors"]]
    assert any("not allocated to edition" in err for err in errors_text)
    assert any("Unknown institution code" in err for err in errors_text)
    assert any("Department code 'INVALID_DEPT' not found" in err for err in errors_text)

    # Verify valid user was created and linked to global institution and resolved zone
    created_user = db_session.query(User).filter(User.email == "valid.global@polyfest.in").first()
    assert created_user is not None
    assert created_user.institution_id == global_inst.id
    assert created_user.department_id == global_dept.id
    # Zone resolved via DistrictZoneMapping for GINST_CSV district (district_1 -> zone_bc)
    assert created_user.assigned_zone_id == seeded_data["zone_bc"].id


# =====================================================================
# 5. Views and Templates Modernization (Steps 5.6 & 5.7)
# =====================================================================

def test_hos_view_zone_display(client: TestClient, db_session: Session, seeded_data: dict):
    """HoS project detail view renders zone correctly using ProjectService."""
    proj_id, hos_headers, _ = create_approved_project(client, db_session, seeded_data, "P5 HoS View Project")
    res = client.get(f"/dashboard/projects/{proj_id}", headers=hos_headers)
    assert res.status_code == 200
    assert "text/html" in res.headers["content-type"]
    assert seeded_data["zone_bc"].code in res.text


def test_validator_view_zone_display(client: TestClient, db_session: Session, seeded_data: dict):
    """Validator review page renders zone_name from view context without legacy template traversal."""
    proj_id, _, _ = create_approved_project(client, db_session, seeded_data, "P5 Validator View Project")
    val_user = seeded_data["validator_1"]
    val_token = create_access_token(data={"sub": str(val_user.id), "role": RoleEnum.VALIDATOR.value})
    headers = {"Authorization": f"Bearer {val_token}"}

    # Ensure active assignment
    assignment = db_session.query(ProjectValidatorAssignment).filter(
        ProjectValidatorAssignment.project_id == proj_id,
        ProjectValidatorAssignment.validator_user_id == val_user.id,
        ProjectValidatorAssignment.is_active == True,
    ).first()
    if not assignment:
        assignment = ProjectValidatorAssignment(
            project_id=proj_id,
            validator_user_id=val_user.id,
            assigned_at=datetime.now(timezone.utc),
            is_active=True,
        )
        db_session.add(assignment)
        db_session.commit()

    res = client.get(f"/dashboard/validator/projects/{proj_id}", headers=headers)
    assert res.status_code == 200
    assert "text/html" in res.headers["content-type"]
    assert "Zone:" in res.text
    assert seeded_data["zone_bc"].name in res.text


def test_super_admin_master_page_allocations_and_badges(client: TestClient, db_session: Session, seeded_data: dict):
    """Super Admin Master console renders allocations and institution zone badges cleanly via /admin/master redirect."""
    sa_token = create_access_token(data={"sub": str(seeded_data["super_admin"].id), "role": RoleEnum.SUPER_ADMIN.value})
    headers = {"Authorization": f"Bearer {sa_token}"}

    res = client.get("/admin/master", headers=headers)
    assert res.status_code == 200
    assert "text/html" in res.headers["content-type"]
    assert "Allocated Zone" in res.text or "Zone" in res.text
    assert "Master Data Configuration Console" in res.text or "District" in res.text
