from typing import Optional
from fastapi import APIRouter, Depends, Request, HTTPException
from fastapi.responses import HTMLResponse, RedirectResponse
from sqlalchemy.orm import Session

from app.core.database import get_db
from app.core.security import RoleEnum
from app.models.project import LifecycleStatusEnum
from app.models.event import Event, EventRegistration, EventTypeEnum
from app.services.project_service import ProjectService
from app.services.event_service import EventService
from app.services.evaluation_service import EvaluationService
from app.views.deps import templates, get_optional_user

router = APIRouter(tags=["HoS & Project Views"])


@router.get("/dashboard/projects", response_class=HTMLResponse)
def projects_roster_page(
    request: Request,
    search: Optional[str] = None,
    discipline: Optional[str] = None,
    status_filter: Optional[str] = None,
    overdue_only: bool = False,
    db: Session = Depends(get_db),
):
    """Dedicated Project Proposals & Milestone Deliverables Roster Page."""
    user = get_optional_user(request, db)
    if not user or not user.is_active:
        return RedirectResponse(url="/login", status_code=302)

    try:
        raw_projects = ProjectService.list_projects_for_user(db, user)
        metrics = ProjectService.get_dashboard_metrics(db, user)
    except Exception:
        raw_projects = []
        metrics = None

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

    # Enrich with overdue information and apply optional filters
    enriched_projects = []
    for p in raw_projects:
        is_overdue, days_since, last_update_at = ProjectService.compute_overdue_status(p)

        # Filters
        if discipline and p.discipline != discipline:
            continue
        if status_filter:
            if status_filter == LifecycleStatusEnum.WITHDRAWN.value:
                if p.status != LifecycleStatusEnum.WITHDRAWN.value:
                    continue
            elif status_filter == LifecycleStatusEnum.FUNCTIONAL_PROTOTYPE_BUILT.value:
                if p.status == LifecycleStatusEnum.WITHDRAWN.value:
                    continue
                if p.status != LifecycleStatusEnum.FUNCTIONAL_PROTOTYPE_BUILT.value and not p.prototype_built_milestone:
                    continue
            elif p.status != status_filter:
                continue
        if overdue_only and not is_overdue:
            continue
        if search:
            q = search.strip().lower()
            title_match = q in p.title.lower() if p.title else False
            id_match = q in (p.permanent_project_id or "").lower()
            dept_match = q in (p.department.name.lower() if p.department else "")
            inst_match = q in (p.institution.name.lower() if p.institution else "")
            mentor_match = q in (p.mentor.full_name.lower() if p.mentor else "")
            if not (title_match or id_match or dept_match or inst_match or mentor_match):
                continue

        enriched_projects.append({
            "project": p,
            "is_overdue": is_overdue,
            "days_since_last_update": days_since,
            "last_progress_update_at": last_update_at,
        })

    return templates.TemplateResponse(
        request=request,
        name="projects/roster.html",
        context={
            "user": user,
            "enriched_projects": enriched_projects,
            "metrics": metrics,
            "disciplines": disciplines,
            "search_query": search or "",
            "selected_discipline": discipline,
            "selected_status": status_filter,
            "overdue_only": overdue_only,
        },
    )


@router.get("/projects/create", response_class=HTMLResponse)
def project_create_page(request: Request, db: Session = Depends(get_db)):
    """HoS project proposal form."""
    user = get_optional_user(request, db)
    if not user or not user.is_active:
        return RedirectResponse(url="/login", status_code=302)
    if user.role != RoleEnum.HOS.value:
        return RedirectResponse(url="/dashboard", status_code=302)
    return templates.TemplateResponse(request=request, name="projects/create.html", context={"user": user})


@router.get("/dashboard/projects/{project_id}", response_class=HTMLResponse)
def project_detail_page(project_id: int, request: Request, db: Session = Depends(get_db)):
    """Comprehensive project detail view, milestone progression, and zonal/state event status."""
    user = get_optional_user(request, db)
    if not user or not user.is_active:
        return RedirectResponse(url="/login", status_code=302)

    try:
        project = ProjectService.get_project_by_id(db, project_id, user)
    except HTTPException:
        return RedirectResponse(url="/dashboard", status_code=302)

    zone = ProjectService.get_project_zone(db, project)
    district = project.district if hasattr(project, "district") and project.district else (project.institution.district if project.institution else None)
    is_overdue, days_since, last_update_at = ProjectService.compute_overdue_status(project)

    can_submit_progress = (
        user.role in [RoleEnum.HOS.value, RoleEnum.SUPER_ADMIN.value]
        and (user.role == RoleEnum.SUPER_ADMIN.value or project.hos_user_id == user.id)
        and project.status in [
            LifecycleStatusEnum.APPROVED_FOR_DEVELOPMENT.value,
            LifecycleStatusEnum.UNDER_PROCESS.value,
            LifecycleStatusEnum.PROTOTYPE_IN_PROGRESS.value,
            LifecycleStatusEnum.FUNCTIONAL_PROTOTYPE_BUILT.value,
            LifecycleStatusEnum.READY_FOR_EXHIBITION.value,
        ]
    )

    # Phase 7: Fetch Zonal Event Eligibility & Existing Registration
    existing_registration = None
    try:
        existing_registration = (
            db.query(EventRegistration)
            .join(Event, EventRegistration.event_id == Event.id)
            .filter(
                EventRegistration.project_id == project.id,
                Event.event_type == EventTypeEnum.ZONAL.value,
            )
            .first()
        )
    except Exception:
        existing_registration = None

    eligibility_info = None
    try:
        eligibility_info = EventService.check_zonal_eligibility(db, project.id, user)
    except Exception:
        eligibility_info = None

    project_data = {
        "id": project.id,
        "permanent_project_id": project.permanent_project_id,
        "title": project.title,
        "problem_statement": project.problem_statement,
        "proposed_solution": project.proposed_solution,
        "objectives": project.objectives,
        "abstract": project.abstract,
        "discipline": project.discipline,
        "status": project.status,
        "qr_code_url": project.qr_code_url,
        "prototype_built_milestone": project.prototype_built_milestone,
        "prototype_built_at": project.prototype_built_at,
        "is_overdue": is_overdue,
        "days_since_last_update": days_since,
        "last_progress_update_at": last_update_at,
        "submitted_at": project.submitted_at,
        "principal_approved_at": project.principal_approved_at,
        "principal_remarks": project.principal_remarks,
        "institution_id": project.institution_id,
        "institution_code": project.institution.code if project.institution else None,
        "institution_name": project.institution.name if project.institution else None,
        "department_id": project.department_id,
        "department_code": project.department.code if project.department else None,
        "department_name": project.department.name if project.department else None,
        "zone_code": zone.code if zone else None,
        "zone_name": zone.name if zone else None,
        "hos_user_id": project.hos_user_id,
        "students": project.students,
        "mentor": project.mentor,
        "progress_updates": project.progress_updates,
        "can_submit_progress": can_submit_progress,
        "existing_registration": existing_registration,
        "eligibility": eligibility_info,
    }

    # Phase 8: Fetch State Registration & Awards for Project Detail
    state_registration = None
    state_eligibility = None
    state_events = []
    project_awards = []
    try:
        state_registration = (
            db.query(EventRegistration)
            .join(Event, EventRegistration.event_id == Event.id)
            .filter(
                EventRegistration.project_id == project.id,
                Event.event_type == EventTypeEnum.STATE.value,
            )
            .first()
        )
        state_events = db.query(Event).filter(Event.event_type == EventTypeEnum.STATE.value).all()
        if state_events and not state_registration:
            state_eligibility = EvaluationService.check_state_registration_eligibility(
                db, project.id, state_events[0].id
            )
        project_awards = EvaluationService.list_awards(db, project_id=project.id)
    except Exception:
        state_registration = None
        state_eligibility = None
        state_events = []
        project_awards = []

    project_data["state_registration"] = state_registration
    project_data["state_eligibility"] = state_eligibility
    project_data["state_events"] = state_events
    project_data["project_awards"] = project_awards

    return templates.TemplateResponse(
        request=request,
        name="projects/detail.html",
        context={"user": user, "project": project_data},
    )
