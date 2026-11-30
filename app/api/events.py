import os
from typing import List, Optional
from fastapi import APIRouter, Depends, HTTPException, Request, Response, UploadFile, File, Form, status
from fastapi.responses import FileResponse
from sqlalchemy.orm import Session

from app.core.database import get_db
from app.core.security import RoleEnum
from app.api.deps import get_current_active_user, require_roles
from app.models.user import User
from app.models.event import EventRegistration, Event
from app.services.event_service import EventService
from app.schemas.master import (
    EventEligibilityCheck,
    EventRegistrationResponse,
    CheckInUpdateRequest,
)

router = APIRouter(prefix="/events", tags=["Zonal Event Registration & Operations"])


def serialize_registration_response(reg: EventRegistration) -> EventRegistrationResponse:
    event = reg.event
    project = reg.project

    # Event-specific zone preserved (Step 5.4)
    zone = event.zone if event and event.zone else None
    if not zone and project:
        from sqlalchemy.orm import object_session
        from app.services.project_service import ProjectService
        session = object_session(reg) or object_session(project)
        if session:
            zone = ProjectService.get_project_zone(session, project)
    has_deck = bool(reg.presentation_deck_path)
    has_nom = bool(reg.nomination_doc_path)
    deck_url = f"/api/events/registrations/{reg.id}/attachments/deck" if has_deck else None
    nom_url = f"/api/events/registrations/{reg.id}/attachments/nomination" if has_nom else None

    return EventRegistrationResponse(
        id=reg.id,
        event_id=reg.event_id,
        event_name=event.name if event else "Unknown Event",
        event_date=event.event_date if event else project.created_at.date(),
        zone_code=zone.code if zone else None,
        zone_name=zone.name if zone else None,
        project_id=reg.project_id,
        permanent_project_id=project.permanent_project_id if project else None,
        project_title=project.title if project else "Unknown Project",
        institution_name=project.institution.name if project and project.institution else None,
        department_name=project.department.name if project and project.department else None,
        registered_by_user_id=reg.registered_by_user_id,
        registered_by_name=reg.registered_by_user.full_name if reg.registered_by_user else None,
        registered_at=reg.registered_at,
        registration_status=reg.registration_status,
        special_equipment_requirements=reg.special_equipment_requirements,
        space_setup_requirements=reg.space_setup_requirements,
        declaration_confirmed=reg.declaration_confirmed,
        has_presentation_deck=has_deck,
        has_nomination_doc=has_nom,
        deck_download_url=deck_url,
        nomination_download_url=nom_url,
        is_checked_in=reg.is_checked_in,
        checked_in_at=reg.checked_in_at,
        stall_number=reg.stall_number,
        final_rank=reg.final_rank,
        is_qualified_for_state=reg.is_qualified_for_state,
    )


# -------------------------------------------------------------
# 1. Eligibility Check (HoS, Principal, Admin)
# -------------------------------------------------------------
@router.get("/eligibility/{project_id}", response_model=EventEligibilityCheck)
def check_event_eligibility(
    project_id: int,
    event_id: Optional[int] = None,
    db: Session = Depends(get_db),
    current_user: User = Depends(get_current_active_user),
):
    """
    Evaluates the 7 FRS §9.2 eligibility rules for zonal event registration.
    Returns whether the project is eligible, active window status, and explicit reasons if ineligible.
    """
    return EventService.check_zonal_eligibility(
        db=db,
        project_id=project_id,
        user=current_user,
        target_event_id=event_id,
    )


# -------------------------------------------------------------
# 2. Register Project for Zonal Event (HoS Only)
# -------------------------------------------------------------
@router.post("/register", response_model=EventRegistrationResponse, status_code=status.HTTP_201_CREATED)
async def register_project_for_event(
    request: Request,
    event_id: int = Form(...),
    project_id: int = Form(...),
    declaration_confirmed: bool = Form(...),
    special_equipment_requirements: Optional[str] = Form(None),
    space_setup_requirements: Optional[str] = Form(None),
    presentation_deck: Optional[UploadFile] = File(None),
    nomination_doc: Optional[UploadFile] = File(None),
    db: Session = Depends(get_db),
    current_user: User = Depends(require_roles(RoleEnum.HOS, RoleEnum.SUPER_ADMIN)),
):
    """
    Official registration endpoint for Zonal Events with strict FRS §9.2 gating,
    duplicate prevention, optional deck/nomination uploads, and audit logging.
    """
    client_ip = request.client.host if request.client else None
    registration = EventService.register_for_zonal_event(
        db=db,
        project_id=project_id,
        event_id=event_id,
        user=current_user,
        declaration_confirmed=declaration_confirmed,
        special_equipment_requirements=special_equipment_requirements,
        space_setup_requirements=space_setup_requirements,
        presentation_deck=presentation_deck,
        nomination_doc=nomination_doc,
        client_ip=client_ip,
    )
    return serialize_registration_response(registration)


# -------------------------------------------------------------
# 3. List Event Registrations (Role-Scoped)
# -------------------------------------------------------------
@router.get("/registrations", response_model=List[EventRegistrationResponse])
def list_registrations(
    event_id: Optional[int] = None,
    zone_id: Optional[int] = None,
    status_filter: Optional[str] = None,
    search: Optional[str] = None,
    db: Session = Depends(get_db),
    current_user: User = Depends(get_current_active_user),
):
    """
    List registered projects with multi-tenant scoping:
    - Zonal Hosting Principal sees only assigned zone registrations.
    - Institutional Principal sees only own Polytechnic's registrations.
    - HoS sees only departmental registrations.
    - Admin / Super Admin has statewide visibility.
    """
    registrations = EventService.list_zonal_registrations(
        db=db,
        user=current_user,
        event_id=event_id,
        zone_id=zone_id,
        status_filter=status_filter,
        search=search,
    )
    return [serialize_registration_response(r) for r in registrations]


# -------------------------------------------------------------
# 4. Get Registration Details
# -------------------------------------------------------------
@router.get("/registrations/{registration_id}", response_model=EventRegistrationResponse)
def get_registration_detail(
    registration_id: int,
    db: Session = Depends(get_db),
    current_user: User = Depends(get_current_active_user),
):
    reg = EventService.get_registration_by_id(db, registration_id, current_user)
    return serialize_registration_response(reg)


# -------------------------------------------------------------
# 5. Check-In & Stall Allocation (Zonal Hosting Principal & Admin)
# -------------------------------------------------------------
@router.post("/registrations/{registration_id}/check-in", response_model=EventRegistrationResponse)
def update_check_in(
    registration_id: int,
    data: CheckInUpdateRequest,
    request: Request,
    db: Session = Depends(get_db),
    current_user: User = Depends(require_roles(RoleEnum.ZONAL_PRINCIPAL, RoleEnum.ADMIN, RoleEnum.SUPER_ADMIN)),
):
    """
    Event day operation: mark team attendance and assign exhibition stall number.
    """
    client_ip = request.client.host if request.client else None
    reg = EventService.update_check_in_status(
        db=db,
        registration_id=registration_id,
        data=data,
        user=current_user,
        client_ip=client_ip,
    )
    return serialize_registration_response(reg)


# -------------------------------------------------------------
# 6. Secure Attachment Download
# -------------------------------------------------------------
@router.get("/registrations/{registration_id}/attachments/{attachment_type}")
def download_registration_attachment(
    registration_id: int,
    attachment_type: str,
    db: Session = Depends(get_db),
    current_user: User = Depends(get_current_active_user),
):
    """
    Secure download endpoint for registration presentations or nomination files.
    Enforces server-side institutional, departmental, and zonal scope guards.
    """
    if attachment_type not in ["deck", "nomination"]:
        raise HTTPException(
            status_code=status.HTTP_400_BAD_REQUEST,
            detail="Invalid attachment type. Must be 'deck' or 'nomination'.",
        )

    disk_path, filename = EventService.get_registration_attachment_file(
        db=db,
        registration_id=registration_id,
        attachment_type=attachment_type,
        user=current_user,
    )
    return FileResponse(
        path=disk_path,
        filename=filename,
        media_type="application/octet-stream",
    )
