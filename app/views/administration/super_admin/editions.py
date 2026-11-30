from fastapi import APIRouter, Depends, Request
from fastapi.responses import HTMLResponse
from sqlalchemy.orm import Session
from sqlalchemy import func

from app.core.database import get_db
from app.views.deps import templates
from app.views.administration.deps import require_super_admin_context
from app.services.master_service import MasterService
from app.models.project import Project
from app.models.event import Event
from app.models.geography import DistrictZoneMapping
from app.models.institution import Institution

router = APIRouter()


@router.get("/editions", response_class=HTMLResponse)
def super_admin_editions_view(request: Request, db: Session = Depends(get_db)):
    """Super Admin Section 2: Competition Seasons & Lifecycle Management."""
    user, context_or_redirect = require_super_admin_context(
        request=request,
        db=db,
        active_nav_id="editions",
    )
    if not user:
        return context_or_redirect

    all_editions = MasterService.list_editions(db)

    # Batch compute statistics for all editions to prevent N+1 queries
    proj_counts = dict(
        db.query(Project.edition_id, func.count(Project.id))
        .group_by(Project.edition_id)
        .all()
    )

    zone_counts = dict(
        db.query(DistrictZoneMapping.edition_id, func.count(func.distinct(DistrictZoneMapping.zone_id)))
        .group_by(DistrictZoneMapping.edition_id)
        .all()
    )

    inst_counts = dict(
        db.query(DistrictZoneMapping.edition_id, func.count(func.distinct(Institution.id)))
        .join(Institution, Institution.district_id == DistrictZoneMapping.district_id)
        .group_by(DistrictZoneMapping.edition_id)
        .all()
    )

    event_counts = dict(
        db.query(Event.edition_id, func.count(Event.id))
        .group_by(Event.edition_id)
        .all()
    )

    editions_catalog = []
    for ed in all_editions:
        if ed.archived_at is not None:
            status_label = "Archived"
            status_badge_class = "badge-archived"
        elif ed.is_active:
            status_label = "Active"
            status_badge_class = "badge-active"
        else:
            status_label = "Inactive"
            status_badge_class = "badge-inactive"

        editions_catalog.append({
            "id": ed.id,
            "code": ed.code,
            "name": ed.name,
            "is_active": ed.is_active,
            "archived_at": ed.archived_at,
            "created_at": ed.created_at,
            "status_label": status_label,
            "status_badge_class": status_badge_class,
            "zones_count": zone_counts.get(ed.id, 0),
            "institutions_count": inst_counts.get(ed.id, 0),
            "projects_count": proj_counts.get(ed.id, 0),
            "events_count": event_counts.get(ed.id, 0),
        })

    context_or_redirect.update({
        "editions_catalog": editions_catalog,
        "editions_count": len(editions_catalog),
    })

    return templates.TemplateResponse(
        request=request,
        name="administration/super_admin/editions.html",
        context=context_or_redirect,
    )

