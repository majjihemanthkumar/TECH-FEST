from datetime import timezone, timedelta
from fastapi import APIRouter, Depends, Request
from fastapi.responses import HTMLResponse
from sqlalchemy.orm import Session, joinedload, selectinload

from app.core.database import get_db
from app.models.event import Event
from app.services.master_service import MasterService
from app.services.event_service import EventService
from app.views.deps import templates
from app.views.administration.deps import require_super_admin_context

router = APIRouter()
IST = timezone(timedelta(hours=5, minutes=30), name="IST")


@router.get("/event-config", response_class=HTMLResponse)
def super_admin_event_evaluation_view(request: Request, db: Session = Depends(get_db)):
    """Super Admin Section 5: Event Scheduling, Registration Windows, and Rubric Configuration."""
    user, context_or_redirect = require_super_admin_context(
        request=request,
        db=db,
        active_nav_id="event-config",
    )
    if not user:
        return context_or_redirect

    viewing_edition = context_or_redirect.get("viewing_edition")
    is_archived = (viewing_edition.archived_at is not None) if viewing_edition else False

    events = []
    zones = []
    if viewing_edition:
        # Load events with joined zone and preloaded counts
        events = (
            db.query(Event)
            .filter(Event.edition_id == viewing_edition.id)
            .options(
                joinedload(Event.zone),
                selectinload(Event.jury_assignments),
                selectinload(Event.registrations),
            )
            .order_by(Event.event_date.asc())
            .all()
        )
        zones = MasterService.list_zones(db, edition_id=viewing_edition.id)

    rubric = MasterService.get_rubric_template()
    now_ist = EventService.get_ist_now()

    # Annotate events with IST-aware registration window status & counts
    for ev in events:
        req_opens = ev.registration_opens_at
        if req_opens.tzinfo is None:
            req_opens = req_opens.replace(tzinfo=IST)
        else:
            req_opens = req_opens.astimezone(IST)

        req_closes = ev.registration_closes_at
        if req_closes.tzinfo is None:
            req_closes = req_closes.replace(tzinfo=IST)
        else:
            req_closes = req_closes.astimezone(IST)

        if now_ist < req_opens:
            ev.window_status = "UPCOMING"
        elif req_opens <= now_ist <= req_closes:
            ev.window_status = "OPEN"
        else:
            ev.window_status = "CLOSED"

        ev.assigned_jury_count = len(ev.jury_assignments) if ev.jury_assignments else 0
        ev.registered_projects_count = len(ev.registrations) if ev.registrations else 0

    stats = {
        "total_events": len(events),
        "zonal_events": sum(1 for e in events if e.event_type == "ZONAL"),
        "state_events": sum(1 for e in events if e.event_type == "STATE"),
        "results_published": sum(1 for e in events if e.is_results_published),
        "rubric_total_score": rubric.total_raw_score,
        "rubric_criteria_count": len(rubric.criteria),
    }

    context_or_redirect.update({
        "events": events,
        "zones": zones,
        "rubric": rubric,
        "is_archived": is_archived,
        "stats": stats,
    })

    return templates.TemplateResponse(
        request=request,
        name="administration/super_admin/event_evaluation.html",
        context=context_or_redirect,
    )

