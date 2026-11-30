import os
from typing import Optional
from fastapi import APIRouter, Depends, Request, Response, HTTPException
from fastapi.responses import HTMLResponse, FileResponse
from sqlalchemy.orm import Session

from app.core.database import get_db
from app.models.project import Project
from app.models.certificate import Certificate
from app.models.evaluation import EventAward
from app.services.master_service import MasterService
from app.services.project_service import ProjectService
from app.services.certificate_service import CertificateService
from app.views.deps import templates, get_optional_user

router = APIRouter(tags=["Public Web Views"])


@router.get("/favicon.ico", include_in_schema=False)
def favicon():
    fav_path = os.path.join(os.path.dirname(os.path.dirname(__file__)), "static", "favicon.svg")
    if os.path.exists(fav_path):
        return FileResponse(fav_path, media_type="image/svg+xml")
    return Response(status_code=204)


@router.get("/", response_class=HTMLResponse)
def index(request: Request, db: Session = Depends(get_db)):
    user = get_optional_user(request, db)
    return templates.TemplateResponse(
        request=request,
        name="landing.html",
        context={"user": user},
    )


@router.get("/showcase", response_class=HTMLResponse)
def public_showcase_page(
    request: Request,
    zone_id: Optional[int] = None,
    discipline: Optional[str] = None,
    search: Optional[str] = None,
    awards_only: bool = False,
    page: int = 1,
    db: Session = Depends(get_db),
):
    """Public Project Showcase Directory with multi-criteria filtering."""
    user = get_optional_user(request, db)
    active_edition = MasterService.get_active_edition(db)
    edition_id = active_edition.id if active_edition else None

    zones = MasterService.list_zones(db, edition_id) if edition_id else []
    disciplines = [
        "Mechanical Engineering",
        "Civil Engineering",
        "Electrical & Electronics Engineering",
        "Electronics & Communication Engineering",
        "Computer Science & Engineering",
        "Automobile Engineering",
        "Mechatronics",
        "Other",
    ]

    limit = 24
    offset = (max(page, 1) - 1) * limit
    showcase_res = CertificateService.get_public_showcase_projects(
        db=db,
        edition_id=edition_id,
        zone_id=zone_id,
        discipline=discipline,
        search=search,
        awards_only=awards_only,
        limit=limit,
        offset=offset,
    )

    return templates.TemplateResponse(
        request=request,
        name="public/showcase.html",
        context={
            "user": user,
            "showcase": showcase_res,
            "zones": zones,
            "disciplines": disciplines,
            "selected_zone_id": zone_id,
            "selected_discipline": discipline,
            "search_query": search or "",
            "awards_only": awards_only,
            "current_page": page,
        },
    )


@router.get("/projects/{permanent_project_id}", response_class=HTMLResponse)
def public_project_page(permanent_project_id: str, request: Request, db: Session = Depends(get_db)):
    """Public QR Verification Page (Accessible without Authentication)."""
    try:
        public_proj = ProjectService.get_public_project(db, permanent_project_id)
    except HTTPException:
        return HTMLResponse(
            "<h2>Project Not Found</h2><p>The requested project ID does not exist or is not verified.</p>",
            status_code=404,
        )

    user = get_optional_user(request, db)
    proj_obj = db.query(Project).filter(Project.permanent_project_id == permanent_project_id.strip()).first()
    awards = db.query(EventAward).filter(EventAward.project_id == proj_obj.id).all() if proj_obj else []
    certificates = (
        db.query(Certificate)
        .filter(Certificate.project_id == proj_obj.id, Certificate.is_revoked == False)
        .all()
        if proj_obj
        else []
    )

    return templates.TemplateResponse(
        request=request,
        name="public/project_view.html",
        context={
            "user": user,
            "project": public_proj,
            "awards": awards,
            "certificates": certificates,
        },
    )


@router.get("/verify-certificate/{certificate_number}", response_class=HTMLResponse)
def public_verify_certificate_page(certificate_number: str, request: Request, db: Session = Depends(get_db)):
    """Tamper-evident public certificate verification view."""
    user = get_optional_user(request, db)
    verification = CertificateService.verify_certificate_public(db, certificate_number)
    return templates.TemplateResponse(
        request=request,
        name="certificates/verify.html",
        context={
            "user": user,
            "cert": verification,
        },
    )


@router.get("/certificates/{certificate_number}/view", response_class=HTMLResponse)
def render_certificate_view(certificate_number: str, request: Request, db: Session = Depends(get_db)):
    """Printable digital certificate view."""
    cert = CertificateService.get_certificate_by_number(db, certificate_number)
    if not cert:
        return HTMLResponse(
            "<h2>Certificate Not Found</h2><p>This certificate ID is invalid or does not exist.</p>",
            status_code=404,
        )
    if cert.is_revoked:
        return HTMLResponse(
            f"<h2>Certificate Revoked</h2><p>This certificate was officially revoked on {cert.revoked_at.strftime('%d-%b-%Y') if cert.revoked_at else ''}. Reason: {cert.revoked_reason}</p>",
            status_code=400,
        )
    user = get_optional_user(request, db)
    geo = CertificateService.get_certificate_geography(db, cert.project) if cert.project else {}
    return templates.TemplateResponse(
        request=request,
        name="certificates/certificate_view.html",
        context={
            "user": user,
            "certificate": cert,
            "project": cert.project,
            "event": cert.event,
            "district_name": geo.get("district_name"),
            "zone_name": geo.get("zone_name"),
            "zone_code": geo.get("zone_code"),
        },
    )
