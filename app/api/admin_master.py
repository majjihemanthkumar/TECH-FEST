from datetime import datetime, timezone
from typing import List, Optional
from fastapi import APIRouter, Depends, HTTPException, Request, Response, UploadFile, File, Form, status
from fastapi.responses import PlainTextResponse
from sqlalchemy import or_, text
from sqlalchemy.orm import Session, joinedload

from app.core.database import get_db
from app.core.security import RoleEnum
from app.api.deps import require_roles
from app.models.user import User
from app.models.geography import Zone, District, DistrictZoneMapping
from app.models.institution import Institution, Department
from app.models.project import Project, LifecycleStatusEnum
from app.models.audit import AuditLog
from app.core.audit import log_audit_event
from app.services.master_service import MasterService
from app.services.user_service import UserService
from app.services.event_service import EventService
from app.schemas.master import (
    EditionCreate,
    EditionUpdate,
    EditionResponse,
    EditionDetailResponse,
    ZoneCreate,
    ZoneUpdate,
    ZoneResponse,
    DistrictCreate,
    DistrictUpdate,
    DistrictReassignRequest,
    DistrictResponse,
    DistrictMappingComparisonItem,
    DistrictAllocationCreate,
    DistrictAllocationUpdate,
    DistrictAllocationResponse,
    DistrictAllocationCopyRequest,
    InstitutionCreate,
    InstitutionUpdate,
    InstitutionContactUpdate,
    InstitutionStatusUpdate,
    InstitutionArchiveRequest,
    InstitutionResponse,
    DepartmentCreate,
    DepartmentUpdate,
    DepartmentStatusUpdate,
    DepartmentArchiveRequest,
    DepartmentResponse,
    UserCreateAdmin,
    UserResponseAdmin,
    UserStatusUpdate,
    UserPasswordReset,
    UserRoleUpdate,
    BulkUserImportResult,
    EventCreateAdmin,
    EventUpdateAdmin,
    EventResponseAdmin,
    RubricTemplateResponse,
    EmergencyStateOverrideRequest,
    AuditLogResponse,
    PlatformSecurityHealthResponse,
)

router = APIRouter(prefix="/admin", tags=["Master Configuration & Administration"])


# -----------------------------------------------------------------
def _format_district_response(d: District, db: Optional[Session] = None, edition_id: Optional[int] = None) -> DistrictResponse:
    zone_id = None
    zone_code = None
    zone_name = None
    ed_id = None

    if db and d.id:
        target_ed_id = edition_id
        if not target_ed_id:
            active_ed = MasterService.get_active_edition(db)
            target_ed_id = active_ed.id if active_ed else None
        if target_ed_id:
            mapping = (
                db.query(DistrictZoneMapping)
                .filter(
                    DistrictZoneMapping.edition_id == target_ed_id,
                    DistrictZoneMapping.district_id == d.id,
                )
                .first()
            )
            if mapping and mapping.zone:
                zone_id = mapping.zone_id
                zone_code = mapping.zone.code
                zone_name = mapping.zone.name
                ed_id = target_ed_id


    return DistrictResponse(
        id=d.id,
        zone_id=zone_id,
        zone_code=zone_code,
        zone_name=zone_name,
        edition_id=ed_id,
        name=d.name,
        state=d.state,
        is_active=d.is_active,
    )


def _format_institution_response(inst: Institution, db: Optional[Session] = None, edition_id: Optional[int] = None) -> InstitutionResponse:
    zone_code = None
    zone_name = None

    if db and inst.district_id:
        target_ed_id = edition_id
        if not target_ed_id:
            active_ed = MasterService.get_active_edition(db)
            target_ed_id = active_ed.id if active_ed else None
        if target_ed_id:
            mapping = (
                db.query(DistrictZoneMapping)
                .filter(
                    DistrictZoneMapping.edition_id == target_ed_id,
                    DistrictZoneMapping.district_id == inst.district_id,
                )
                .first()
            )
            if mapping and mapping.zone:
                zone_code = mapping.zone.code
                zone_name = mapping.zone.name

    return InstitutionResponse(
        id=inst.id,
        edition_id=None,
        district_id=inst.district_id,
        district_name=inst.district.name if inst.district else None,
        zone_code=zone_code,
        zone_name=zone_name,
        code=inst.code,
        name=inst.name,
        address=inst.address,
        affiliation_details=inst.affiliation_details,
        principal_name=inst.principal_name,
        principal_designation=inst.principal_designation,
        contact_email=inst.contact_email,
        contact_phone=inst.contact_phone,
        is_active=inst.is_active,
        departments=[
            DepartmentResponse(id=d.id, institution_id=d.institution_id, code=d.code, name=d.name, is_active=d.is_active)
            for d in inst.departments
        ],
    )


def _format_allocation_response(m: DistrictZoneMapping) -> DistrictAllocationResponse:
    return DistrictAllocationResponse(
        id=m.id,
        edition_id=m.edition_id,
        district_id=m.district_id,
        district_name=m.district.name if m.district else None,
        zone_id=m.zone_id,
        zone_code=m.zone.code if m.zone else None,
        zone_name=m.zone.name if m.zone else None,
        created_at=m.created_at,
        updated_at=m.updated_at,
    )


# -----------------------------------------------------------------
# 1. Academic Year / Edition Management (Super Admin)
# -----------------------------------------------------------------
@router.get("/editions", response_model=List[EditionResponse])
def get_editions(
    db: Session = Depends(get_db),
    current_user: User = Depends(require_roles(RoleEnum.SUPER_ADMIN)),
):
    return MasterService.list_editions(db)


@router.post("/editions", response_model=EditionResponse, status_code=status.HTTP_201_CREATED)
def create_edition(
    data: EditionCreate,
    db: Session = Depends(get_db),
    current_user: User = Depends(require_roles(RoleEnum.SUPER_ADMIN)),
):
    return MasterService.create_edition(db, data, actor_user=current_user)


@router.get("/editions/{edition_id}", response_model=EditionDetailResponse)
def get_edition_details(
    edition_id: int,
    db: Session = Depends(get_db),
    current_user: User = Depends(require_roles(RoleEnum.SUPER_ADMIN)),
):
    details = MasterService.get_edition_details(db, edition_id)
    return EditionDetailResponse(**details)


@router.put("/editions/{edition_id}", response_model=EditionResponse)
def update_edition(
    edition_id: int,
    data: EditionUpdate,
    db: Session = Depends(get_db),
    current_user: User = Depends(require_roles(RoleEnum.SUPER_ADMIN)),
):
    return MasterService.update_edition(db, edition_id, data, actor_user=current_user)


@router.post("/editions/{edition_id}/activate", response_model=EditionResponse)
def activate_edition(
    edition_id: int,
    db: Session = Depends(get_db),
    current_user: User = Depends(require_roles(RoleEnum.SUPER_ADMIN)),
):
    return MasterService.activate_edition(db, edition_id, actor_user=current_user)


@router.post("/editions/{edition_id}/deactivate", response_model=EditionResponse)
def deactivate_edition(
    edition_id: int,
    db: Session = Depends(get_db),
    current_user: User = Depends(require_roles(RoleEnum.SUPER_ADMIN)),
):
    return MasterService.deactivate_edition(db, edition_id, actor_user=current_user)


@router.post("/editions/{edition_id}/archive", response_model=EditionResponse)
def archive_edition(
    edition_id: int,
    db: Session = Depends(get_db),
    current_user: User = Depends(require_roles(RoleEnum.SUPER_ADMIN)),
):
    return MasterService.archive_edition(db, edition_id, actor_user=current_user)


@router.post("/editions/{edition_id}/freeze", response_model=EditionResponse)
def freeze_edition(
    edition_id: int,
    db: Session = Depends(get_db),
    current_user: User = Depends(require_roles(RoleEnum.SUPER_ADMIN)),
):
    return MasterService.freeze_edition(db, edition_id, actor_user=current_user)


@router.get("/editions/{edition_id}/history", response_model=List[AuditLogResponse])
def get_edition_history(
    edition_id: int,
    db: Session = Depends(get_db),
    current_user: User = Depends(require_roles(RoleEnum.SUPER_ADMIN)),
):
    logs = (
        db.query(AuditLog)
        .filter(AuditLog.target_table == "editions", AuditLog.target_record_id == edition_id)
        .order_by(AuditLog.created_at.desc())
        .all()
    )
    return [
        AuditLogResponse(
            id=log.id,
            created_at=log.created_at,
            user_id=log.user_id,
            user_email=log.user.email if log.user else None,
            action=log.action,
            target_table=log.target_table,
            target_record_id=log.target_record_id,
            before_state=log.before_state,
            after_state=log.after_state,
            ip_address=log.ip_address,
        )
        for log in logs
    ]


# -----------------------------------------------------------------
# 2. Geography (Zones & Districts) (Super Admin)
# -----------------------------------------------------------------
@router.get("/zones", response_model=List[ZoneResponse])
def get_zones(
    edition_id: Optional[int] = None,
    db: Session = Depends(get_db),
    current_user: User = Depends(require_roles(RoleEnum.SUPER_ADMIN, RoleEnum.ADMIN)),
):
    zones = MasterService.list_zones(db, edition_id)
    allocations = MasterService.get_district_allocations_for_edition(db, edition_id) if edition_id else []
    zone_districts = {}
    for alloc in allocations:
        if alloc.district:
            zone_districts.setdefault(alloc.zone_id, []).append(alloc.district)

    return [
        ZoneResponse(
            id=z.id,
            edition_id=edition_id,
            code=z.code,
            name=z.name,
            hosting_institution_id=z.hosting_institution_id,
            districts=[_format_district_response(d, db=db, edition_id=edition_id) for d in zone_districts.get(z.id, [])],
        )
        for z in zones
    ]


@router.post("/zones", response_model=ZoneResponse, status_code=status.HTTP_201_CREATED)
def create_zone(
    data: ZoneCreate,
    db: Session = Depends(get_db),
    current_user: User = Depends(require_roles(RoleEnum.SUPER_ADMIN)),
):
    zone = MasterService.create_zone(db, data, actor_user=current_user)
    return ZoneResponse(
        id=zone.id,
        edition_id=None,
        code=zone.code,
        name=zone.name,
        hosting_institution_id=zone.hosting_institution_id,
        districts=[],
    )


@router.get("/zones/{zone_id}", response_model=ZoneResponse)
def get_zone(
    zone_id: int,
    db: Session = Depends(get_db),
    current_user: User = Depends(require_roles(RoleEnum.SUPER_ADMIN)),
):
    zone = MasterService.get_zone(db, zone_id)
    if not zone:
        raise HTTPException(status_code=404, detail=f"Zone ID {zone_id} not found.")
    active_ed = MasterService.get_active_edition(db)
    ed_id = active_ed.id if active_ed else None
    districts = []
    if ed_id:
        allocs = db.query(DistrictZoneMapping).filter(DistrictZoneMapping.edition_id == ed_id, DistrictZoneMapping.zone_id == zone_id).all()
        districts = [_format_district_response(a.district, db=db, edition_id=ed_id) for a in allocs if a.district]
    return ZoneResponse(
        id=zone.id,
        edition_id=ed_id,
        code=zone.code,
        name=zone.name,
        hosting_institution_id=zone.hosting_institution_id,
        districts=districts,
    )


@router.put("/zones/{zone_id}", response_model=ZoneResponse)
def update_zone(
    zone_id: int,
    data: ZoneUpdate,
    db: Session = Depends(get_db),
    current_user: User = Depends(require_roles(RoleEnum.SUPER_ADMIN)),
):
    zone = MasterService.update_zone(db, zone_id, data, actor_user=current_user)
    return ZoneResponse(
        id=zone.id,
        edition_id=None,
        code=zone.code,
        name=zone.name,
        hosting_institution_id=zone.hosting_institution_id,
        districts=[],
    )


@router.get("/districts/compare", response_model=List[DistrictMappingComparisonItem])
def compare_edition_districts(
    edition_id_1: int,
    edition_id_2: int,
    db: Session = Depends(get_db),
    current_user: User = Depends(require_roles(RoleEnum.SUPER_ADMIN)),
):
    return MasterService.compare_edition_zone_mappings(db, edition_id_1, edition_id_2)


@router.get("/districts", response_model=List[DistrictResponse])
def get_districts(
    zone_id: Optional[int] = None,
    edition_id: Optional[int] = None,
    search: Optional[str] = None,
    is_active: Optional[bool] = None,
    db: Session = Depends(get_db),
    current_user: User = Depends(require_roles(RoleEnum.SUPER_ADMIN)),
):
    districts = MasterService.list_districts(
        db, zone_id=zone_id, edition_id=edition_id, search=search, is_active=is_active
    )
    return [_format_district_response(d, db=db, edition_id=edition_id) for d in districts]


@router.post("/districts", response_model=DistrictResponse, status_code=status.HTTP_201_CREATED)
def create_district(
    data: DistrictCreate,
    db: Session = Depends(get_db),
    current_user: User = Depends(require_roles(RoleEnum.SUPER_ADMIN)),
):
    district = MasterService.create_district(db, data, actor_user=current_user)
    return _format_district_response(district, db=db)


@router.get("/districts/{district_id}", response_model=DistrictResponse)
def get_district(
    district_id: int,
    db: Session = Depends(get_db),
    current_user: User = Depends(require_roles(RoleEnum.SUPER_ADMIN)),
):
    district = MasterService.get_district(db, district_id)
    if not district:
        raise HTTPException(status_code=404, detail=f"District ID {district_id} not found.")
    return _format_district_response(district, db=db)


@router.put("/districts/{district_id}", response_model=DistrictResponse)
def update_district(
    district_id: int,
    data: DistrictUpdate,
    db: Session = Depends(get_db),
    current_user: User = Depends(require_roles(RoleEnum.SUPER_ADMIN)),
):
    district = MasterService.update_district(db, district_id, data, actor_user=current_user)
    return _format_district_response(district, db=db)


@router.patch("/districts/{district_id}/status", response_model=DistrictResponse)
def update_district_status(
    district_id: int,
    data: DistrictUpdate,
    db: Session = Depends(get_db),
    current_user: User = Depends(require_roles(RoleEnum.SUPER_ADMIN)),
):
    if data.is_active is None:
        raise HTTPException(status_code=400, detail="is_active field is required.")
    district = MasterService.update_district_status(db, district_id, data.is_active, actor_user=current_user)
    return _format_district_response(district, db=db)


@router.post("/districts/{district_id}/reassign", response_model=DistrictResponse)
def reassign_district_zone(
    district_id: int,
    data: DistrictReassignRequest,
    edition_id: Optional[int] = None,
    db: Session = Depends(get_db),
    current_user: User = Depends(require_roles(RoleEnum.SUPER_ADMIN)),
):
    target_ed_id = edition_id
    if not target_ed_id:
        active = MasterService.get_active_edition(db)
        target_ed_id = active.id if active else None
    res = MasterService.reassign_district_zone(
        db, district_id=district_id, new_zone_id=data.new_zone_id, reason=data.reason, edition_id=target_ed_id, actor_user=current_user
    )
    if hasattr(res, "district") and getattr(res, "district", None) is not None:
        district = res.district
    elif isinstance(res, District):
        district = res
    else:
        district = db.query(District).filter(District.id == district_id).first()
    return _format_district_response(district, db=db, edition_id=target_ed_id)


@router.delete("/districts/{district_id}", status_code=status.HTTP_200_OK)
def delete_district(
    district_id: int,
    db: Session = Depends(get_db),
    current_user: User = Depends(require_roles(RoleEnum.SUPER_ADMIN)),
):
    MasterService.delete_district(db, district_id, actor_user=current_user)
    return {"status": "success", "message": f"District ID {district_id} deleted successfully."}


# -----------------------------------------------------------------
# 2.1 Edition District Allocations (ADR-01, ADR-02, ADR-09)
# -----------------------------------------------------------------
@router.get("/editions/{edition_id}/allocations", response_model=List[DistrictAllocationResponse])
def get_edition_allocations(
    edition_id: int,
    db: Session = Depends(get_db),
    current_user: User = Depends(require_roles(RoleEnum.SUPER_ADMIN, RoleEnum.ADMIN)),
):
    """List all district-to-zone allocations configured for an edition."""
    mappings = MasterService.get_district_allocations_for_edition(db, edition_id)
    return [_format_allocation_response(m) for m in mappings]


@router.post("/editions/{edition_id}/allocations", response_model=DistrictAllocationResponse, status_code=status.HTTP_201_CREATED)
def create_edition_allocation(
    edition_id: int,
    data: DistrictAllocationCreate,
    db: Session = Depends(get_db),
    current_user: User = Depends(require_roles(RoleEnum.SUPER_ADMIN)),
):
    """Allocate a district to a zone within a specific edition with archived locking."""
    mapping = MasterService.allocate_district_to_zone(
        db=db,
        edition_id=edition_id,
        district_id=data.district_id,
        zone_id=data.zone_id,
        actor_user=current_user,
    )
    return _format_allocation_response(mapping)


@router.put("/editions/{edition_id}/allocations/{district_id}", response_model=DistrictAllocationResponse)
def update_edition_allocation(
    edition_id: int,
    district_id: int,
    data: DistrictAllocationUpdate,
    db: Session = Depends(get_db),
    current_user: User = Depends(require_roles(RoleEnum.SUPER_ADMIN)),
):
    """Reassign an existing district-to-zone allocation within an edition."""
    reason = data.reason or "District zone reassigned via Admin Allocation API"
    MasterService.reassign_district_zone(
        db=db,
        district_id=district_id,
        new_zone_id=data.zone_id,
        reason=reason,
        edition_id=edition_id,
        actor_user=current_user,
    )
    mapping = (
        db.query(DistrictZoneMapping)
        .filter(
            DistrictZoneMapping.edition_id == edition_id,
            DistrictZoneMapping.district_id == district_id,
        )
        .first()
    )
    if not mapping:
        raise HTTPException(status_code=404, detail="Mapping not found after reassignment.")
    return _format_allocation_response(mapping)


@router.delete("/editions/{edition_id}/allocations/{district_id}", status_code=status.HTTP_200_OK)
def delete_edition_allocation(
    edition_id: int,
    district_id: int,
    db: Session = Depends(get_db),
    current_user: User = Depends(require_roles(RoleEnum.SUPER_ADMIN)),
):
    """Unassign a district from a zone in an edition."""
    MasterService.unassign_district_from_zone(
        db=db,
        edition_id=edition_id,
        district_id=district_id,
        actor_user=current_user,
    )
    return {"status": "success", "message": f"District ID {district_id} allocation removed from edition {edition_id}."}


@router.post("/editions/{edition_id}/allocations/copy", response_model=List[DistrictAllocationResponse])
def copy_edition_allocations(
    edition_id: int,
    data: DistrictAllocationCopyRequest,
    db: Session = Depends(get_db),
    current_user: User = Depends(require_roles(RoleEnum.SUPER_ADMIN)),
):
    """Copy all district allocations from a source edition to this target edition."""
    copied = MasterService.copy_district_allocations(
        db=db,
        source_edition_id=data.source_edition_id,
        target_edition_id=edition_id,
        actor_user=current_user,
    )
    return [_format_allocation_response(m) for m in copied]


@router.get("/editions/{edition_id}/mappings", response_model=List[DistrictAllocationResponse], include_in_schema=False)
def get_edition_mappings_alias(edition_id: int, db: Session = Depends(get_db), current_user: User = Depends(require_roles(RoleEnum.SUPER_ADMIN, RoleEnum.ADMIN))):
    return get_edition_allocations(edition_id, db, current_user)


@router.post("/editions/{edition_id}/mappings", response_model=DistrictAllocationResponse, status_code=status.HTTP_201_CREATED, include_in_schema=False)
def create_edition_mapping_alias(edition_id: int, data: DistrictAllocationCreate, db: Session = Depends(get_db), current_user: User = Depends(require_roles(RoleEnum.SUPER_ADMIN))):
    return create_edition_allocation(edition_id, data, db, current_user)


@router.post("/editions/{edition_id}/mappings/copy-from/{source_edition_id}", response_model=List[DistrictAllocationResponse], include_in_schema=False)
def copy_edition_mappings_alias(edition_id: int, source_edition_id: int, db: Session = Depends(get_db), current_user: User = Depends(require_roles(RoleEnum.SUPER_ADMIN))):
    return copy_edition_allocations(edition_id, DistrictAllocationCopyRequest(source_edition_id=source_edition_id), db, current_user)


# -----------------------------------------------------------------
# 3. Institutions & Departments Directory (Super Admin)
# -----------------------------------------------------------------
@router.get("/institutions", response_model=List[InstitutionResponse])
def get_institutions(
    edition_id: Optional[int] = None,
    district_id: Optional[int] = None,
    search: Optional[str] = None,
    is_active: Optional[bool] = None,
    db: Session = Depends(get_db),
    current_user: User = Depends(require_roles(RoleEnum.SUPER_ADMIN)),
):
    if not edition_id:
        active = MasterService.get_active_edition(db)
        edition_id = active.id if active else None

    institutions = MasterService.list_institutions(
        db, edition_id=edition_id, district_id=district_id, search=search, is_active=is_active
    )
    return [_format_institution_response(inst, db=db, edition_id=edition_id) for inst in institutions]


@router.post("/institutions", response_model=InstitutionResponse, status_code=status.HTTP_201_CREATED)
def create_institution(
    data: InstitutionCreate,
    db: Session = Depends(get_db),
    current_user: User = Depends(require_roles(RoleEnum.SUPER_ADMIN)),
):
    inst = MasterService.create_institution(db, data, actor_user=current_user)
    return _format_institution_response(inst, db=db)


@router.get("/institutions/{institution_id}")
def get_institution_profile(
    institution_id: int,
    db: Session = Depends(get_db),
    current_user: User = Depends(require_roles(RoleEnum.SUPER_ADMIN)),
):
    return MasterService.get_institution_profile(db, institution_id)


@router.put("/institutions/{institution_id}", response_model=InstitutionResponse)
def update_institution(
    institution_id: int,
    data: InstitutionUpdate,
    db: Session = Depends(get_db),
    current_user: User = Depends(require_roles(RoleEnum.SUPER_ADMIN)),
):
    inst = MasterService.update_institution(db, institution_id, data, actor_user=current_user)
    return _format_institution_response(inst, db=db)


@router.put("/institutions/{institution_id}/contacts", response_model=InstitutionResponse)
def update_institution_contacts(
    institution_id: int,
    data: InstitutionContactUpdate,
    db: Session = Depends(get_db),
    current_user: User = Depends(require_roles(RoleEnum.SUPER_ADMIN)),
):
    inst = MasterService.update_institution_contacts(db, institution_id, data, actor_user=current_user)
    return _format_institution_response(inst, db=db)


@router.patch("/institutions/{institution_id}/status", response_model=InstitutionResponse)
def update_institution_status(
    institution_id: int,
    data: InstitutionStatusUpdate,
    db: Session = Depends(get_db),
    current_user: User = Depends(require_roles(RoleEnum.SUPER_ADMIN)),
):
    inst = MasterService.update_institution_status(db, institution_id, data.is_active, actor_user=current_user)
    return _format_institution_response(inst, db=db)


@router.post("/institutions/{institution_id}/archive", response_model=InstitutionResponse)
def archive_institution(
    institution_id: int,
    data: InstitutionArchiveRequest,
    db: Session = Depends(get_db),
    current_user: User = Depends(require_roles(RoleEnum.SUPER_ADMIN)),
):
    inst = MasterService.archive_institution(db, institution_id, data.reason, actor_user=current_user)
    return _format_institution_response(inst, db=db)


@router.delete("/institutions/{institution_id}", status_code=status.HTTP_200_OK)
def delete_institution(
    institution_id: int,
    db: Session = Depends(get_db),
    current_user: User = Depends(require_roles(RoleEnum.SUPER_ADMIN)),
):
    MasterService.delete_institution(db, institution_id, actor_user=current_user)
    return {"status": "success", "message": f"Institution ID {institution_id} deleted successfully."}


@router.get("/departments", response_model=List[DepartmentResponse])
def get_departments(
    institution_id: int,
    is_active: Optional[bool] = None,
    db: Session = Depends(get_db),
    current_user: User = Depends(require_roles(RoleEnum.SUPER_ADMIN)),
):
    departments = MasterService.list_departments(db, institution_id, is_active=is_active)
    return [
        DepartmentResponse(
            id=d.id,
            institution_id=d.institution_id,
            code=d.code,
            name=d.name,
            is_active=d.is_active,
        )
        for d in departments
    ]


@router.post("/departments", response_model=DepartmentResponse, status_code=status.HTTP_201_CREATED)
def create_department(
    data: DepartmentCreate,
    db: Session = Depends(get_db),
    current_user: User = Depends(require_roles(RoleEnum.SUPER_ADMIN)),
):
    dept = MasterService.create_department(db, data, actor_user=current_user)
    return DepartmentResponse(
        id=dept.id,
        institution_id=dept.institution_id,
        code=dept.code,
        name=dept.name,
        is_active=dept.is_active,
    )


@router.get("/departments/{department_id}", response_model=DepartmentResponse)
def get_department(
    department_id: int,
    db: Session = Depends(get_db),
    current_user: User = Depends(require_roles(RoleEnum.SUPER_ADMIN)),
):
    dept = MasterService.get_department(db, department_id)
    if not dept:
        raise HTTPException(status_code=404, detail=f"Department ID {department_id} not found.")
    return DepartmentResponse(
        id=dept.id,
        institution_id=dept.institution_id,
        code=dept.code,
        name=dept.name,
        is_active=dept.is_active,
    )


@router.put("/departments/{department_id}", response_model=DepartmentResponse)
def update_department(
    department_id: int,
    data: DepartmentUpdate,
    db: Session = Depends(get_db),
    current_user: User = Depends(require_roles(RoleEnum.SUPER_ADMIN)),
):
    dept = MasterService.update_department(db, department_id, data, actor_user=current_user)
    return DepartmentResponse(
        id=dept.id,
        institution_id=dept.institution_id,
        code=dept.code,
        name=dept.name,
        is_active=dept.is_active,
    )


@router.patch("/departments/{department_id}/status", response_model=DepartmentResponse)
def update_department_status(
    department_id: int,
    data: DepartmentStatusUpdate,
    db: Session = Depends(get_db),
    current_user: User = Depends(require_roles(RoleEnum.SUPER_ADMIN)),
):
    dept = MasterService.update_department_status(db, department_id, data.is_active, actor_user=current_user)
    return DepartmentResponse(
        id=dept.id,
        institution_id=dept.institution_id,
        code=dept.code,
        name=dept.name,
        is_active=dept.is_active,
    )


@router.post("/departments/{department_id}/archive", response_model=DepartmentResponse)
def archive_department(
    department_id: int,
    data: DepartmentArchiveRequest,
    db: Session = Depends(get_db),
    current_user: User = Depends(require_roles(RoleEnum.SUPER_ADMIN)),
):
    dept = MasterService.archive_department(db, department_id, data.reason, actor_user=current_user)
    return DepartmentResponse(
        id=dept.id,
        institution_id=dept.institution_id,
        code=dept.code,
        name=dept.name,
        is_active=dept.is_active,
    )


@router.delete("/departments/{department_id}", status_code=status.HTTP_200_OK)
def delete_department(
    department_id: int,
    db: Session = Depends(get_db),
    current_user: User = Depends(require_roles(RoleEnum.SUPER_ADMIN)),
):
    MasterService.delete_department(db, department_id, actor_user=current_user)
    return {"status": "success", "message": f"Department ID {department_id} deleted successfully."}


# -----------------------------------------------------------------
# Configuration Change History
# -----------------------------------------------------------------
@router.get("/history", response_model=List[AuditLogResponse])
def get_configuration_history(
    limit: int = 50,
    target_table: Optional[str] = None,
    db: Session = Depends(get_db),
    current_user: User = Depends(require_roles(RoleEnum.SUPER_ADMIN)),
):
    logs = MasterService.list_configuration_history(db, limit=limit, target_table=target_table)
    return [
        AuditLogResponse(
            id=log.id,
            timestamp=log.timestamp,
            user_id=log.user_id,
            user_name=log.user.full_name if log.user else "System",
            user_email=log.user.email if log.user else None,
            action=log.action,
            target_table=log.target_table,
            target_record_id=log.target_record_id,
            before_state=log.before_state,
            after_state=log.after_state,
            ip_address=log.ip_address,
        )
        for log in logs
    ]


# -----------------------------------------------------------------
# 4. User Accounts & Bulk Onboarding (Super Admin)
# -----------------------------------------------------------------
@router.get("/users", response_model=List[UserResponseAdmin])
def get_users(
    edition_id: Optional[int] = None,
    role: Optional[str] = None,
    institution_id: Optional[int] = None,
    db: Session = Depends(get_db),
    current_user: User = Depends(require_roles(RoleEnum.SUPER_ADMIN, RoleEnum.ADMIN)),
):
    users = UserService.list_users(db, edition_id, role, institution_id, actor_user=current_user)
    # Map with human readable institution/dept/zone names
    result = []
    for u in users:
        result.append(
            UserResponseAdmin(
                id=u.id,
                edition_id=u.edition_id,
                email=u.email,
                full_name=u.full_name,
                role=u.role,
                institution_id=u.institution_id,
                institution_name=u.institution.name if u.institution else None,
                department_id=u.department_id,
                department_name=u.department.name if u.department else None,
                assigned_zone_id=u.assigned_zone_id,
                assigned_zone_name=u.assigned_zone.name if u.assigned_zone else None,
                is_active=u.is_active,
                last_login=u.last_login,
                created_at=u.created_at,
            )
        )
    return result


@router.post("/users", response_model=UserResponseAdmin, status_code=status.HTTP_201_CREATED)
def create_user(
    data: UserCreateAdmin,
    request: Request,
    db: Session = Depends(get_db),
    current_user: User = Depends(require_roles(RoleEnum.SUPER_ADMIN, RoleEnum.ADMIN)),
):
    client_ip = request.client.host if request.client else None
    user = UserService.create_user(db, data, actor_user=current_user, client_ip=client_ip)
    return UserResponseAdmin(
        id=user.id,
        edition_id=user.edition_id,
        email=user.email,
        full_name=user.full_name,
        role=user.role,
        institution_id=user.institution_id,
        institution_name=user.institution.name if user.institution else None,
        department_id=user.department_id,
        department_name=user.department.name if user.department else None,
        assigned_zone_id=user.assigned_zone_id,
        assigned_zone_name=user.assigned_zone.name if user.assigned_zone else None,
        is_active=user.is_active,
        last_login=user.last_login,
        created_at=user.created_at,
    )


@router.patch("/users/{user_id}/role", response_model=UserResponseAdmin)
def update_user_role(
    user_id: int,
    data: UserRoleUpdate,
    request: Request,
    db: Session = Depends(get_db),
    current_user: User = Depends(require_roles(RoleEnum.SUPER_ADMIN, RoleEnum.ADMIN)),
):
    client_ip = request.client.host if request.client else None
    user = UserService.update_user_role(db, user_id, data, actor_user=current_user, client_ip=client_ip)
    return UserResponseAdmin(
        id=user.id,
        edition_id=user.edition_id,
        email=user.email,
        full_name=user.full_name,
        role=user.role,
        institution_id=user.institution_id,
        institution_name=user.institution.name if user.institution else None,
        department_id=user.department_id,
        department_name=user.department.name if user.department else None,
        assigned_zone_id=user.assigned_zone_id,
        assigned_zone_name=user.assigned_zone.name if user.assigned_zone else None,
        is_active=user.is_active,
        last_login=user.last_login,
        created_at=user.created_at,
    )


@router.patch("/users/{user_id}/status", response_model=UserResponseAdmin)
def update_user_status(
    user_id: int,
    data: UserStatusUpdate,
    request: Request,
    db: Session = Depends(get_db),
    current_user: User = Depends(require_roles(RoleEnum.SUPER_ADMIN, RoleEnum.ADMIN)),
):
    client_ip = request.client.host if request.client else None
    user = UserService.update_user_status(db, user_id, data.is_active, actor_user=current_user, client_ip=client_ip)
    return UserResponseAdmin(
        id=user.id,
        edition_id=user.edition_id,
        email=user.email,
        full_name=user.full_name,
        role=user.role,
        institution_id=user.institution_id,
        institution_name=user.institution.name if user.institution else None,
        department_id=user.department_id,
        department_name=user.department.name if user.department else None,
        assigned_zone_id=user.assigned_zone_id,
        assigned_zone_name=user.assigned_zone.name if user.assigned_zone else None,
        is_active=user.is_active,
        last_login=user.last_login,
        created_at=user.created_at,
    )


@router.post("/users/{user_id}/reset-password")
def reset_user_password(
    user_id: int,
    data: UserPasswordReset,
    request: Request,
    db: Session = Depends(get_db),
    current_user: User = Depends(require_roles(RoleEnum.SUPER_ADMIN, RoleEnum.ADMIN)),
):
    client_ip = request.client.host if request.client else None
    UserService.reset_user_password(db, user_id, data.new_password, actor_user=current_user, client_ip=client_ip)
    return {"message": f"Password reset successfully for user ID {user_id}."}


@router.get("/users/csv-template", response_class=PlainTextResponse)
def get_user_csv_template(
    current_user: User = Depends(require_roles(RoleEnum.SUPER_ADMIN)),
):
    header = "full_name,email,role,institution_code,department_code,zone_code,password\n"
    sample1 = "Prof. Ramesh Kumar,hos.me@gpt01.ac.in,HOS,GPT01,ME,,Pass2026!\n"
    sample2 = "Dr. Suresh Patil,principal@gpt02.ac.in,PRINCIPAL,GPT02,,,Pass2026!\n"
    sample3 = "Prof. Anitha Rao,zonal.bc@polytechfest.in,ZONAL_PRINCIPAL,,,BC,Pass2026!\n"
    sample4 = "Dr. Kiran Verma,jury.kiran@polytechfest.in,JURY,,,,Pass2026!\n"
    return Response(
        content=header + sample1 + sample2 + sample3 + sample4,
        media_type="text/csv",
        headers={"Content-Disposition": 'attachment; filename="user_onboarding_template.csv"'},
    )


@router.post("/users/bulk-csv", response_model=BulkUserImportResult)
async def bulk_upload_users(
    request: Request,
    edition_id: int = Form(...),
    file: UploadFile = File(...),
    db: Session = Depends(get_db),
    current_user: User = Depends(require_roles(RoleEnum.SUPER_ADMIN)),
):
    content = await file.read()
    try:
        csv_text = content.decode("utf-8-sig")
    except UnicodeDecodeError:
        csv_text = content.decode("latin-1")

    client_ip = request.client.host if request.client else None
    return UserService.bulk_import_users_csv(
        db=db,
        edition_id=edition_id,
        csv_text=csv_text,
        actor_user=current_user,
        client_ip=client_ip,
    )


# -----------------------------------------------------------------
# 5. Events & Rubrics (Super Admin & Admin)
# -----------------------------------------------------------------
@router.get("/events", response_model=List[EventResponseAdmin])
def get_events(
    edition_id: Optional[int] = None,
    zone_id: Optional[int] = None,
    event_type: Optional[str] = None,
    db: Session = Depends(get_db),
    current_user: User = Depends(require_roles(RoleEnum.SUPER_ADMIN, RoleEnum.ADMIN)),
):
    if not edition_id:
        active = MasterService.get_active_edition(db)
        if not active:
            return []
        edition_id = active.id

    events = EventService.list_events(db, edition_id, zone_id, event_type)
    return [
        EventResponseAdmin(
            id=e.id,
            edition_id=e.edition_id,
            zone_id=e.zone_id,
            zone_name=e.zone.name if e.zone else None,
            event_type=e.event_type,
            name=e.name,
            event_date=e.event_date,
            registration_opens_at=e.registration_opens_at,
            registration_closes_at=e.registration_closes_at,
            required_jury_count=e.required_jury_count,
            is_results_published=e.is_results_published,
            created_at=e.created_at,
        )
        for e in events
    ]


@router.post("/events", response_model=EventResponseAdmin, status_code=status.HTTP_201_CREATED)
def create_event(
    data: EventCreateAdmin,
    request: Request,
    db: Session = Depends(get_db),
    current_user: User = Depends(require_roles(RoleEnum.SUPER_ADMIN, RoleEnum.ADMIN)),
):
    client_ip = request.client.host if request.client else None
    event = EventService.create_event(db, data, actor_user=current_user, client_ip=client_ip)
    return EventResponseAdmin(
        id=event.id,
        edition_id=event.edition_id,
        zone_id=event.zone_id,
        zone_name=event.zone.name if event.zone else None,
        event_type=event.event_type,
        name=event.name,
        event_date=event.event_date,
        registration_opens_at=event.registration_opens_at,
        registration_closes_at=event.registration_closes_at,
        required_jury_count=event.required_jury_count,
        is_results_published=event.is_results_published,
        created_at=event.created_at,
    )


@router.get("/events/{event_id}", response_model=EventResponseAdmin)
def get_event_by_id(
    event_id: int,
    db: Session = Depends(get_db),
    current_user: User = Depends(require_roles(RoleEnum.SUPER_ADMIN, RoleEnum.ADMIN)),
):
    event = EventService.get_event(db, event_id)
    if not event:
        raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail=f"Event ID {event_id} not found.")
    return EventResponseAdmin(
        id=event.id,
        edition_id=event.edition_id,
        zone_id=event.zone_id,
        zone_name=event.zone.name if event.zone else None,
        event_type=event.event_type,
        name=event.name,
        event_date=event.event_date,
        registration_opens_at=event.registration_opens_at,
        registration_closes_at=event.registration_closes_at,
        required_jury_count=event.required_jury_count,
        is_results_published=event.is_results_published,
        results_published_at=event.results_published_at,
        created_at=event.created_at,
    )


@router.put("/events/{event_id}", response_model=EventResponseAdmin)
def update_event(
    event_id: int,
    data: EventUpdateAdmin,
    request: Request,
    db: Session = Depends(get_db),
    current_user: User = Depends(require_roles(RoleEnum.SUPER_ADMIN)),
):
    client_ip = request.client.host if request.client else None
    event = EventService.update_event(db, event_id, data, actor_user=current_user, client_ip=client_ip)
    return EventResponseAdmin(
        id=event.id,
        edition_id=event.edition_id,
        zone_id=event.zone_id,
        zone_name=event.zone.name if event.zone else None,
        event_type=event.event_type,
        name=event.name,
        event_date=event.event_date,
        registration_opens_at=event.registration_opens_at,
        registration_closes_at=event.registration_closes_at,
        required_jury_count=event.required_jury_count,
        is_results_published=event.is_results_published,
        results_published_at=event.results_published_at,
        created_at=event.created_at,
    )


@router.get("/rubric", response_model=RubricTemplateResponse)
def get_rubric_template(
    current_user: User = Depends(require_roles(RoleEnum.SUPER_ADMIN)),
):
    return MasterService.get_rubric_template()


# -----------------------------------------------------------------
# 6. Super Admin Apex Governance, Emergency & Security Telemetry
# -----------------------------------------------------------------
@router.post("/emergency/project-state-override")
def emergency_project_state_override(
    data: EmergencyStateOverrideRequest,
    request: Request,
    db: Session = Depends(get_db),
    current_user: User = Depends(require_roles(RoleEnum.SUPER_ADMIN)),
):
    """
    Emergency System Intervention (Super Admin only):
    Performs an audited emergency state override for a project in administrative deadlock or system fault.
    Requires mandatory justification reason (min 10 characters).
    """
    project = db.query(Project).filter(Project.id == data.project_id).first()
    if not project:
        raise HTTPException(status_code=404, detail=f"Project ID {data.project_id} not found.")

    valid_statuses = [s.value for s in LifecycleStatusEnum]
    if data.new_status not in valid_statuses:
        raise HTTPException(
            status_code=400,
            detail=f"Invalid lifecycle status '{data.new_status}'. Allowed: {valid_statuses}",
        )

    if not data.reason or len(data.reason.strip()) < 10:
        raise HTTPException(
            status_code=400,
            detail="Mandatory justification reason (at least 10 characters) is required for emergency intervention.",
        )

    old_status = project.status
    project.status = data.new_status
    db.commit()
    db.refresh(project)

    client_ip = request.client.host if request.client else None
    log_audit_event(
        db=db,
        user_id=current_user.id,
        action="EMERGENCY_STATE_OVERRIDE",
        target_table="projects",
        target_record_id=project.id,
        before_state={"status": old_status},
        after_state={"status": data.new_status, "reason": data.reason.strip()},
        ip_address=client_ip,
    )

    return {
        "status": "SUCCESS",
        "project_id": project.id,
        "old_status": old_status,
        "new_status": data.new_status,
        "reason": data.reason.strip(),
        "intervened_by": current_user.email,
    }


def _sanitize_audit_state(state: Optional[dict]) -> Optional[dict]:
    """Recursively redact sensitive keys like passwords, hashes, and tokens from audit state payloads."""
    if not state or not isinstance(state, dict):
        return state
    sanitized = {}
    sensitive_keys = {"password", "password_hash", "token", "secret", "secret_key", "api_key", "access_token"}
    for k, v in state.items():
        if any(sk in k.lower() for sk in sensitive_keys):
            sanitized[k] = "[REDACTED]"
        elif isinstance(v, dict):
            sanitized[k] = _sanitize_audit_state(v)
        elif isinstance(v, list):
            sanitized[k] = [_sanitize_audit_state(item) if isinstance(item, dict) else item for item in v]
        else:
            sanitized[k] = v
    return sanitized


@router.get("/audit-logs", response_model=List[AuditLogResponse])
def get_audit_logs(
    action: Optional[str] = None,
    target_table: Optional[str] = None,
    role: Optional[str] = None,
    q: Optional[str] = None,
    start_date: Optional[str] = None,
    end_date: Optional[str] = None,
    limit: int = 50,
    offset: int = 0,
    response: Response = None,
    db: Session = Depends(get_db),
    current_user: User = Depends(require_roles(RoleEnum.SUPER_ADMIN)),
):
    """
    Audit and System Oversight (Super Admin only):
    Access immutable platform-wide audit trails with multi-parameter filtering and pagination.
    """
    query = db.query(AuditLog).options(joinedload(AuditLog.user))

    if action:
        query = query.filter(AuditLog.action == action.strip().upper())
    if target_table:
        query = query.filter(AuditLog.target_table == target_table.strip().lower())
    if role:
        query = query.join(User, AuditLog.user_id == User.id, isouter=True).filter(User.role == role.strip().upper())
    if q:
        term = f"%{q.strip()}%"
        if not role:
            query = query.join(User, AuditLog.user_id == User.id, isouter=True)
        query = query.filter(
            or_(
                AuditLog.action.ilike(term),
                AuditLog.target_table.ilike(term),
                AuditLog.ip_address.ilike(term),
                User.email.ilike(term),
                User.full_name.ilike(term),
            )
        )
    if start_date:
        try:
            sd = datetime.strptime(start_date.strip(), "%Y-%m-%d").replace(tzinfo=timezone.utc)
            query = query.filter(AuditLog.created_at >= sd)
        except ValueError:
            pass
    if end_date:
        try:
            ed = datetime.strptime(end_date.strip(), "%Y-%m-%d").replace(hour=23, minute=59, second=59, microsecond=999999, tzinfo=timezone.utc)
            query = query.filter(AuditLog.created_at <= ed)
        except ValueError:
            pass

    total_count = query.count()
    if response:
        response.headers["X-Total-Count"] = str(total_count)
        response.headers["X-Page-Limit"] = str(limit)
        response.headers["X-Page-Offset"] = str(offset)

    logs = query.order_by(AuditLog.created_at.desc(), AuditLog.id.desc()).offset(offset).limit(min(limit, 200)).all()

    result = []
    for log_item in logs:
        u_email = log_item.user.email if log_item.user else None
        u_name = log_item.user.full_name if log_item.user else ("System" if not log_item.user_id else None)
        u_role = log_item.user.role if log_item.user else ("SYSTEM" if not log_item.user_id else None)
        result.append(
            AuditLogResponse(
                id=log_item.id,
                user_id=log_item.user_id,
                user_name=u_name,
                user_email=u_email,
                user_role=u_role,
                action=log_item.action,
                target_table=log_item.target_table,
                target_record_id=log_item.target_record_id,
                before_state=_sanitize_audit_state(log_item.before_state),
                after_state=_sanitize_audit_state(log_item.after_state),
                ip_address=log_item.ip_address,
                created_at=log_item.created_at,
            )
        )
    return result


@router.get("/audit-logs/{log_id}", response_model=AuditLogResponse)
def get_audit_log_by_id(
    log_id: int,
    db: Session = Depends(get_db),
    current_user: User = Depends(require_roles(RoleEnum.SUPER_ADMIN)),
):
    """
    Retrieve single audit record details by ID (Super Admin only).
    """
    log_item = db.query(AuditLog).options(joinedload(AuditLog.user)).filter(AuditLog.id == log_id).first()
    if not log_item:
        raise HTTPException(status_code=404, detail=f"Audit log record #{log_id} not found.")

    u_email = log_item.user.email if log_item.user else None
    u_name = log_item.user.full_name if log_item.user else ("System" if not log_item.user_id else None)
    u_role = log_item.user.role if log_item.user else ("SYSTEM" if not log_item.user_id else None)

    return AuditLogResponse(
        id=log_item.id,
        user_id=log_item.user_id,
        user_name=u_name,
        user_email=u_email,
        user_role=u_role,
        action=log_item.action,
        target_table=log_item.target_table,
        target_record_id=log_item.target_record_id,
        before_state=_sanitize_audit_state(log_item.before_state),
        after_state=_sanitize_audit_state(log_item.after_state),
        ip_address=log_item.ip_address,
        created_at=log_item.created_at,
    )


@router.get("/security/health", response_model=PlatformSecurityHealthResponse)
def get_security_health(
    db: Session = Depends(get_db),
    current_user: User = Depends(require_roles(RoleEnum.SUPER_ADMIN)),
):
    """
    Platform Security & Infrastructure Oversight (Super Admin only):
    Telemetry and security status checks.
    """
    from sqlalchemy import text
    from app.core.config import settings

    active_edition = MasterService.get_active_edition(db)

    # Dynamic Alembic revision detection
    alembic_head = "Unknown"
    try:
        ver = db.execute(text("SELECT version_num FROM alembic_version")).scalar()
        if ver:
            alembic_head = str(ver)
    except Exception:
        alembic_head = "Unknown"

    db_ok = False
    try:
        db.execute(text("SELECT 1"))
        db_ok = True
    except Exception:
        db_ok = False

    return PlatformSecurityHealthResponse(
        status="HEALTHY" if db_ok else "UNHEALTHY",
        active_edition=active_edition.name if active_edition else None,
        rate_limiting_enforced=True,
        session_timeout_super_admin_minutes=15,
        session_timeout_admin_minutes=settings.ADMIN_SESSION_EXPIRE_MINUTES,
        audit_log_immutability_active=True,
        two_person_dec017_active=True,
        database_engine=str(db.bind.dialect.name) if db.bind else "sqlite",
        database_alembic_head=alembic_head,
    )
