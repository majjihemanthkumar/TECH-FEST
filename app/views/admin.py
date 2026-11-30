from fastapi import APIRouter, Depends, Request
from fastapi.responses import HTMLResponse, RedirectResponse
from sqlalchemy.orm import Session

from app.core.database import get_db
from app.core.security import RoleEnum
from app.services.certificate_service import CertificateService
from app.services.event_service import EventService
from app.services.project_service import ProjectService
from app.views.deps import templates, get_optional_user

router = APIRouter(tags=["Admin Views"])


@router.get("/dashboard/certificates", response_class=HTMLResponse)
def admin_certificates_page(request: Request, db: Session = Depends(get_db)):
    """Administrative Certificate Management Hub."""
    user = get_optional_user(request, db)
    if not user or not user.is_active:
        return RedirectResponse(url="/login", status_code=302)

    if user.role not in [
        RoleEnum.SUPER_ADMIN.value,
        RoleEnum.STATE_DIRECTOR.value,
        RoleEnum.ADMIN.value,
        RoleEnum.PRINCIPAL.value,
    ]:
        return RedirectResponse(url="/dashboard", status_code=302)

    certificates = CertificateService.list_certificates(db, user=user)
    events = EventService.list_events(db)
    projects = ProjectService.list_projects_for_user(db, user)

    return templates.TemplateResponse(
        request=request,
        name="certificates/admin_hub.html",
        context={
            "user": user,
            "certificates": certificates,
            "events": events,
            "projects": projects,
        },
    )
