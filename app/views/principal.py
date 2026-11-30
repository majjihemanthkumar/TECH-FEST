import logging
from typing import Optional
from fastapi import APIRouter, Depends, Request, HTTPException
from fastapi.responses import HTMLResponse, RedirectResponse
from sqlalchemy.orm import Session

from app.core.database import get_db
from app.core.security import RoleEnum
from app.models.event import Event
from app.models.geography import Zone
from app.services.event_service import EventService
from app.views.deps import templates, get_optional_user

logger = logging.getLogger("polyfest")

router = APIRouter(tags=["Principal & Zonal Hosting Operations"])


@router.get("/dashboard/registrations", response_class=HTMLResponse)
def registrations_page(
    request: Request,
    event_id: Optional[int] = None,
    zone_id: Optional[int] = None,
    status_filter: Optional[str] = None,
    checkin_filter: Optional[str] = None,
    search: Optional[str] = None,
    db: Session = Depends(get_db),
):
    """Dedicated Zonal Techfest Event Registrations & Rosters Management Page."""
    user = get_optional_user(request, db)
    if not user or not user.is_active:
        return RedirectResponse(url="/login", status_code=302)

    # Scoped authorization: Super Admin, Admin, State Director, Zonal Principal, Principal, HoS
    authorized_roles = [
        RoleEnum.SUPER_ADMIN.value,
        RoleEnum.ADMIN.value,
        RoleEnum.STATE_DIRECTOR.value,
        RoleEnum.ZONAL_PRINCIPAL.value,
        RoleEnum.PRINCIPAL.value,
        RoleEnum.HOS.value,
    ]
    if user.role not in authorized_roles:
        return RedirectResponse(url="/dashboard", status_code=302)

    try:
        registrations = EventService.list_zonal_registrations(
            db=db,
            user=user,
            event_id=event_id,
            zone_id=zone_id,
            status_filter=status_filter,
            search=search,
        )
    except HTTPException:
        registrations = []
    except Exception as e:
        logger.exception(f"Error loading registrations: {e}")
        registrations = []

    # Optional check-in attendance filter
    if checkin_filter == "checked_in":
        registrations = [r for r in registrations if r.is_checked_in]
    elif checkin_filter == "pending":
        registrations = [r for r in registrations if not r.is_checked_in]

    # Metrics calculation
    total_count = len(registrations)
    checked_in_count = sum(1 for r in registrations if r.is_checked_in)
    pending_count = total_count - checked_in_count
    assigned_stalls_count = sum(1 for r in registrations if r.stall_number)
    state_qualified_count = sum(1 for r in registrations if r.is_qualified_for_state)

    # Scoped events
    all_events = db.query(Event).order_by(Event.event_date.desc()).all()
    if user.role == RoleEnum.ZONAL_PRINCIPAL.value and user.assigned_zone_id:
        user_events = [e for e in all_events if e.zone_id == user.assigned_zone_id]
    else:
        user_events = all_events

    all_zones = db.query(Zone).order_by(Zone.name.asc()).all()

    return templates.TemplateResponse(
        request=request,
        name="events/registrations.html",
        context={
            "user": user,
            "registrations": registrations,
            "events": user_events,
            "all_zones": all_zones,
            "metrics": {
                "total": total_count,
                "checked_in": checked_in_count,
                "pending": pending_count,
                "assigned_stalls": assigned_stalls_count,
                "state_qualified": state_qualified_count,
            },
            "selected_event_id": event_id,
            "selected_zone_id": zone_id,
            "selected_status": status_filter,
            "selected_checkin": checkin_filter,
            "search_query": search or "",
        },
    )
