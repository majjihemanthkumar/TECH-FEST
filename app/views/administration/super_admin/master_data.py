from fastapi import APIRouter, Depends, Request
from fastapi.responses import HTMLResponse
from sqlalchemy.orm import Session
from sqlalchemy import func

from app.core.database import get_db
from app.views.deps import templates
from app.views.administration.deps import require_super_admin_context
from app.services.master_service import MasterService
from app.models.geography import Zone, District, DistrictZoneMapping
from app.models.institution import Institution, Department

router = APIRouter()


@router.get("/master-data", response_class=HTMLResponse)
def super_admin_master_data_view(request: Request, db: Session = Depends(get_db)):
    """
    Super Admin Section 3: Master Data Configuration Console (Phase 5).
    Delivers 4 strictly ordered subsections:
    1. Districts -> 2. Zones -> 3. Departments -> 4. Institutions
    Enforces read-only viewing edition context and derived institutional zone mapping.
    """
    user, context_or_redirect = require_super_admin_context(
        request=request,
        db=db,
        active_nav_id="master-data",
    )
    if not user:
        return context_or_redirect

    viewing_edition = context_or_redirect.get("viewing_edition")
    viewing_ed_id = viewing_edition.id if viewing_edition else None
    is_viewing_archived = bool(viewing_edition and viewing_edition.archived_at is not None)

    # 1. Fetch Zones (the 6 competition zones)
    all_zones = db.query(Zone).order_by(Zone.code).all()

    # 2. Fetch District-to-Zone Mappings for the selected viewing edition
    allocations = (
        db.query(DistrictZoneMapping)
        .filter(DistrictZoneMapping.edition_id == viewing_ed_id)
        .all()
        if viewing_ed_id
        else []
    )
    # Mapping dict: district_id -> Zone object
    district_zone_map = {alloc.district_id: alloc.zone for alloc in allocations if alloc.zone}

    # 3. Batch compute institution counts per district
    inst_counts_by_district = dict(
        db.query(Institution.district_id, func.count(Institution.id))
        .group_by(Institution.district_id)
        .all()
    )

    # 4. Fetch Districts Catalog
    all_districts = db.query(District).order_by(District.name).all()
    districts_catalog = []
    for dist in all_districts:
        assigned_zone = district_zone_map.get(dist.id)
        districts_catalog.append({
            "id": dist.id,
            "name": dist.name,
            "state": dist.state,
            "is_active": dist.is_active,
            "zone_id": assigned_zone.id if assigned_zone else None,
            "zone_code": assigned_zone.code if assigned_zone else None,
            "zone_name": assigned_zone.name if assigned_zone else "Unallocated",
            "institutions_count": inst_counts_by_district.get(dist.id, 0),
        })

    # 5. Fetch Zones Catalog with assigned districts & derived institutions
    # Map zone_id -> list of allocated districts
    zone_districts_map = {}
    for alloc in allocations:
        if alloc.district:
            zone_districts_map.setdefault(alloc.zone_id, []).append(alloc.district)

    zones_catalog = []
    for z in all_zones:
        z_districts = zone_districts_map.get(z.id, [])
        z_district_ids = [d.id for d in z_districts]
        z_colleges_count = sum(inst_counts_by_district.get(d_id, 0) for d_id in z_district_ids)
        zones_catalog.append({
            "id": z.id,
            "code": z.code,
            "name": z.name,
            "hosting_institution_id": z.hosting_institution_id,
            "districts": z_districts,
            "districts_count": len(z_districts),
            "institutions_count": z_colleges_count,
        })

    # 6. Batch compute department counts per institution
    dept_counts_by_inst = dict(
        db.query(Department.institution_id, func.count(Department.id))
        .group_by(Department.institution_id)
        .all()
    )

    # 7. Fetch Institutions Catalog with derived zone (Institution -> District -> Zone)
    all_institutions = db.query(Institution).order_by(Institution.name).all()
    institutions_catalog = []
    for inst in all_institutions:
        derived_zone = district_zone_map.get(inst.district_id)
        institutions_catalog.append({
            "id": inst.id,
            "code": inst.code,
            "name": inst.name,
            "address": inst.address or "Address not specified",
            "district_id": inst.district_id,
            "district_name": inst.district.name if inst.district else "Unknown District",
            "derived_zone_id": derived_zone.id if derived_zone else None,
            "derived_zone_code": derived_zone.code if derived_zone else "UNASSIGNED",
            "derived_zone_name": derived_zone.name if derived_zone else "Not Mapped in Season",
            "principal_name": inst.principal_name or "N/A",
            "principal_designation": inst.principal_designation or "Principal",
            "contact_email": inst.contact_email or "N/A",
            "contact_phone": inst.contact_phone or "N/A",
            "is_active": inst.is_active,
            "departments_count": dept_counts_by_inst.get(inst.id, 0),
        })

    # 8. Fetch Departments Catalog
    all_departments = (
        db.query(Department)
        .join(Institution, Department.institution_id == Institution.id)
        .order_by(Institution.name, Department.name)
        .all()
    )
    departments_catalog = []
    for dept in all_departments:
        departments_catalog.append({
            "id": dept.id,
            "code": dept.code,
            "name": dept.name,
            "institution_id": dept.institution_id,
            "institution_name": dept.institution.name if dept.institution else "Unknown Institution",
            "institution_code": dept.institution.code if dept.institution else "N/A",
            "is_active": dept.is_active,
        })

    active_section = request.query_params.get("section", "districts").lower()
    if active_section not in ["districts", "zones", "departments", "institutions"]:
        active_section = "districts"

    context_or_redirect.update({
        "all_zones": all_zones,
        "all_districts": all_districts,
        "all_institutions": all_institutions,
        "districts_catalog": districts_catalog,
        "zones_catalog": zones_catalog,
        "departments_catalog": departments_catalog,
        "institutions_catalog": institutions_catalog,
        "is_viewing_archived": is_viewing_archived,
        "active_section": active_section,
    })

    return templates.TemplateResponse(
        request=request,
        name="administration/super_admin/master_data/index.html",
        context=context_or_redirect,
    )
