from fastapi import APIRouter, Depends, Request
from fastapi.responses import HTMLResponse, RedirectResponse
from sqlalchemy.orm import Session

from app.core.database import get_db
from app.core.security import RoleEnum
from app.models.event import Event
from app.services.reporting_service import ReportingService
from app.views.deps import templates, get_optional_user

router = APIRouter(tags=["Reports Views"])


@router.get("/dashboard/reports", response_class=HTMLResponse)
def reports_page(request: Request, db: Session = Depends(get_db)):
    """Analytical Reporting & Verified Excel/PDF Export Center."""
    user = get_optional_user(request, db)
    if not user or not user.is_active:
        return RedirectResponse(url="/login", status_code=302)

    statewide_report = None
    zonal_report = None
    institutional_report = None
    events = []

    try:
        events = db.query(Event).order_by(Event.event_date.desc()).all()
        if user.role in [RoleEnum.SUPER_ADMIN.value, RoleEnum.ADMIN.value, RoleEnum.STATE_DIRECTOR.value]:
            statewide_report = ReportingService.get_statewide_report(db, user)
        if user.role == RoleEnum.ZONAL_PRINCIPAL.value and user.assigned_zone_id:
            zonal_report = ReportingService.get_zonal_report(db, user, user.assigned_zone_id)
        if user.role == RoleEnum.PRINCIPAL.value and user.institution_id:
            institutional_report = ReportingService.get_institutional_report(db, user, user.institution_id)
    except Exception:
        pass

    return templates.TemplateResponse(
        request=request,
        name="reports/reports_hub.html",
        context={
            "user": user,
            "statewide_report": statewide_report,
            "zonal_report": zonal_report,
            "institutional_report": institutional_report,
            "events": events,
        },
    )
