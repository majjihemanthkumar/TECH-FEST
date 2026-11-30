from fastapi import APIRouter, Depends, Request
from fastapi.responses import HTMLResponse
from sqlalchemy.orm import Session

from app.core.database import get_db
from app.views.deps import templates
from app.views.administration.deps import require_super_admin_context
from app.services.reporting_service import ReportingService

router = APIRouter()


@router.get("/dashboard", response_class=HTMLResponse)
def super_admin_dashboard_view(request: Request, db: Session = Depends(get_db)):
    """Super Admin Section 1: Statewide Governance Dashboard."""
    user, context_or_redirect = require_super_admin_context(
        request=request,
        db=db,
        active_nav_id="dashboard",
    )
    if not user:
        return context_or_redirect

    viewing_edition = context_or_redirect.get("viewing_edition")
    viewing_edition_id = viewing_edition.id if viewing_edition else None

    # Load aggregated live telemetry & metrics from domain service (Zero N+1)
    metrics = ReportingService.get_super_admin_dashboard_metrics(
        db=db,
        edition_id=viewing_edition_id,
        viewing_edition=viewing_edition,
        active_edition=context_or_redirect.get("active_edition"),
    )

    context_or_redirect.update({
        "metrics": metrics,
        "statewide_overview": metrics["statewide_overview"],
        "edition_overview": metrics["edition_overview"],
        "district_participation": metrics["district_participation"],
        "competition_progress": metrics["competition_progress"],
        "recent_activity": metrics["recent_activity"],
        "system_indicators": metrics["system_indicators"],
    })

    return templates.TemplateResponse(
        request=request,
        name="administration/super_admin/dashboard.html",
        context=context_or_redirect,
    )

