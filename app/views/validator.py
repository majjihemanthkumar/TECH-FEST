from datetime import datetime, timezone
from fastapi import APIRouter, Depends, Request
from fastapi.responses import HTMLResponse, RedirectResponse
from sqlalchemy.orm import Session

from app.core.database import get_db
from app.core.security import RoleEnum
from app.models.project import Project
from app.models.validator import ProjectValidatorAssignment
from app.services.validator_service import ValidatorService
from app.services.project_service import ProjectService
from app.views.deps import templates, get_optional_user

router = APIRouter(tags=["Validator Views"])


@router.get("/dashboard/validator/projects/{project_id}", response_class=HTMLResponse)
def validator_project_review_page(project_id: int, request: Request, db: Session = Depends(get_db)):
    """Validator 30-min locked review screen and submission versions workspace."""
    user = get_optional_user(request, db)
    if not user or not user.is_active:
        return RedirectResponse(url="/login", status_code=302)
    if user.role != RoleEnum.VALIDATOR.value:
        return RedirectResponse(url="/dashboard", status_code=302)

    project = db.query(Project).filter(Project.id == project_id).first()
    if not project:
        return RedirectResponse(url="/dashboard", status_code=302)

    # Verify project is assigned to this validator
    active_assignment = db.query(ProjectValidatorAssignment).filter(
        ProjectValidatorAssignment.project_id == project.id,
        ProjectValidatorAssignment.validator_user_id == user.id,
        ProjectValidatorAssignment.is_active == True,
    ).first()
    if not active_assignment:
        return RedirectResponse(url="/dashboard", status_code=302)

    # Step 3: Fetch submission versions, validation history, and lock status
    submission_versions = ValidatorService.get_project_submission_versions(db, project.id)
    current_version = submission_versions[0] if submission_versions else None
    validation_history = ValidatorService.get_project_validation_history(db, project.id)
    review_cycle = len(validation_history) + 1

    now = datetime.now(timezone.utc)
    is_locked = active_assignment.is_locked(now)
    is_locked_by_other = active_assignment.is_locked_by_other(user.id, now)

    # Zone resolution via DistrictZoneMapping (ADR-02)
    project_zone = ProjectService.get_project_zone(db, project)
    zone_name = project_zone.name if project_zone else "Unassigned"

    return templates.TemplateResponse(
        request=request,
        name="validators/review.html",
        context={
            "user": user,
            "project": project,
            "assignment": active_assignment,
            "submission_versions": submission_versions,
            "current_version": current_version,
            "validation_history": validation_history,
            "review_cycle": review_cycle,
            "is_locked": is_locked,
            "is_locked_by_other": is_locked_by_other,
            "zone_name": zone_name,
        },
    )
