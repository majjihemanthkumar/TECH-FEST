import os
from typing import List, Optional
from fastapi import APIRouter, Depends, HTTPException, Request, Response, status
from fastapi.responses import FileResponse
from sqlalchemy.orm import Session

from app.core.database import get_db
from app.core.security import RoleEnum
from app.api.deps import get_current_active_user, require_roles
from app.models.user import User
from app.models.project import Project, ProgressUpdate, LifecycleStatusEnum
from app.services.project_service import ProjectService
from app.schemas.project import (
    ProjectCreate,
    ProjectUpdate,
    ProjectSummaryResponse,
    ProjectDetailResponse,
    PrincipalReviewRequest,
    PublicProjectResponse,
    StudentMemberResponse,
    MentorResponse,
    ProgressUpdateCreate,
    ProgressUpdateResponse,
    DashboardMetricsResponse,
    MemberSubstitutionRequest,
)

router = APIRouter(prefix="/projects", tags=["Project Lifecycle & Identity"])
public_router = APIRouter(prefix="/public", tags=["Public Verification & Allowlist"])


def serialize_progress_update(upd: ProgressUpdate) -> ProgressUpdateResponse:
    has_att = bool(upd.attachment_path)
    att_filename = os.path.basename(upd.attachment_path) if has_att else None
    if att_filename and att_filename.startswith("upd_") and len(att_filename) > 13:
        att_filename = att_filename[13:]

    download_url = f"/api/projects/{upd.project_id}/progress/{upd.id}/attachment" if has_att else None

    return ProgressUpdateResponse(
        id=upd.id,
        project_id=upd.project_id,
        submitted_by_user_id=upd.submitted_by_user_id,
        submitted_by_name=upd.submitted_by_user.full_name if upd.submitted_by_user else None,
        status_reported=upd.status_reported,
        progress_remarks=upd.progress_remarks,
        remarks=upd.progress_remarks,
        achievements=upd.achievements,
        challenges=upd.challenges,
        has_attachment=has_att,
        attachment_filename=att_filename,
        attachment_download_url=download_url,
        attachment_path=upd.attachment_path,
        is_prototype_built=(
            upd.status_reported == LifecycleStatusEnum.FUNCTIONAL_PROTOTYPE_BUILT.value
            or (bool(upd.project and upd.project.prototype_built_milestone))
        ),
        created_at=upd.created_at,
    )


def serialize_project_detail(project: Project, db: Optional[Session] = None) -> ProjectDetailResponse:
    from sqlalchemy.orm import object_session
    from app.models.geography import District
    session = db or object_session(project)

    # Historical district snapshot (ADR-01)
    district = None
    if session and project.district_id:
        district = session.query(District).filter(District.id == project.district_id).first()
    if not district and hasattr(project, "district") and project.district:
        district = project.district
    # Historical fallback for legacy projects with NULL district_id
    if not district and project.institution and project.institution.district:
        district = project.institution.district

    # Authoritative zone resolution via DistrictZoneMapping (ADR-02)
    zone = ProjectService.get_project_zone(session, project) if session else None

    is_overdue, days_since, last_update_at = ProjectService.compute_overdue_status(project)

    return ProjectDetailResponse(
        id=project.id,
        edition_id=project.edition_id,
        permanent_project_id=project.permanent_project_id,
        title=project.title,
        problem_statement=project.problem_statement,
        proposed_solution=project.proposed_solution,
        objectives=project.objectives,
        abstract=project.abstract,
        discipline=project.discipline,
        status=project.status,
        qr_code_url=project.qr_code_url,
        prototype_built_milestone=project.prototype_built_milestone,
        prototype_built_at=project.prototype_built_at,
        is_overdue=is_overdue,
        days_since_last_update=days_since,
        last_progress_update_at=last_update_at,
        submitted_at=project.submitted_at,
        principal_approved_at=project.principal_approved_at,
        principal_remarks=project.principal_remarks,
        assigned_validator_id=project.assigned_validator_id,
        returned_by_stage=project.returned_by_stage,
        validator_remarks=project.validator_remarks,
        validator_approved_at=project.validator_approved_at,
        institution_id=project.institution_id,
        institution_code=project.institution.code if project.institution else None,
        institution_name=project.institution.name if project.institution else None,
        department_id=project.department_id,
        department_code=project.department.code if project.department else None,
        department_name=project.department.name if project.department else None,
        zone_code=zone.code if zone else None,
        zone_name=zone.name if zone else None,
        district_id=project.district_id or (district.id if district else None),
        district_name=district.name if district else None,
        hos_user_id=project.hos_user_id,
        hos_name=project.hos_user.full_name if project.hos_user else None,
        students=[
            StudentMemberResponse(
                id=s.id,
                full_name=s.full_name,
                enrollment_no=s.enrollment_no,
                semester=s.semester,
                email=s.email,
                phone=s.phone,
                sequence_order=s.sequence_order,
            )
            for s in project.students
        ],
        mentor=MentorResponse(
            id=project.mentor.id,
            full_name=project.mentor.full_name,
            designation=project.mentor.designation,
            department=project.mentor.department,
            email=project.mentor.email,
            phone=project.mentor.phone,
        )
        if project.mentor
        else None,
        progress_updates=[serialize_progress_update(u) for u in project.progress_updates],
        created_at=project.created_at,
        updated_at=project.updated_at,
    )


# -------------------------------------------------------------
# 1. Project Listing & Dashboard Metrics (Role-Scoped)
# -------------------------------------------------------------
@router.get("/dashboard/metrics", response_model=DashboardMetricsResponse)
def get_dashboard_metrics(
    db: Session = Depends(get_db),
    current_user: User = Depends(get_current_active_user),
):
    return ProjectService.get_dashboard_metrics(db, current_user)


@router.get("", response_model=List[ProjectSummaryResponse])
def list_projects(
    status_filter: Optional[str] = None,
    search: Optional[str] = None,
    db: Session = Depends(get_db),
    current_user: User = Depends(get_current_active_user),
):
    projects = ProjectService.list_projects_for_user(db, current_user, status_filter, search)
    response_items = []
    for p in projects:
        is_overdue, days_since, last_update_at = ProjectService.compute_overdue_status(p)
        response_items.append(
            ProjectSummaryResponse(
                id=p.id,
                permanent_project_id=p.permanent_project_id,
                title=p.title,
                discipline=p.discipline,
                status=p.status,
                institution_id=p.institution_id,
                institution_name=p.institution.name if p.institution else None,
                department_id=p.department_id,
                department_name=p.department.name if p.department else None,
                hos_user_id=p.hos_user_id,
                hos_name=p.hos_user.full_name if p.hos_user else None,
                student_count=len(p.students),
                mentor_name=p.mentor.full_name if p.mentor else None,
                qr_code_url=p.qr_code_url,
                prototype_built_milestone=p.prototype_built_milestone,
                is_overdue=is_overdue,
                days_since_last_update=days_since,
                last_progress_update_at=last_update_at,
                submitted_at=p.submitted_at,
                principal_approved_at=p.principal_approved_at,
                created_at=p.created_at,
                updated_at=p.updated_at,
            )
        )
    return response_items


# -------------------------------------------------------------
# 2. HoS Project Draft Creation
# -------------------------------------------------------------
@router.post("", response_model=ProjectDetailResponse, status_code=status.HTTP_201_CREATED)
def create_project(
    data: ProjectCreate,
    request: Request,
    db: Session = Depends(get_db),
    current_user: User = Depends(require_roles(RoleEnum.HOS)),
):
    client_ip = request.client.host if request.client else None
    project = ProjectService.create_draft_project(db, current_user, data, client_ip=client_ip)
    return serialize_project_detail(project, db=db)


# -------------------------------------------------------------
# 3. Project Detail View
# -------------------------------------------------------------
@router.get("/{project_id}", response_model=ProjectDetailResponse)
def get_project_detail(
    project_id: int,
    db: Session = Depends(get_db),
    current_user: User = Depends(get_current_active_user),
):
    project = ProjectService.get_project_by_id(db, project_id, current_user)
    return serialize_project_detail(project, db=db)


# -------------------------------------------------------------
# 4. HoS Update Draft / Returned Project
# -------------------------------------------------------------
@router.put("/{project_id}", response_model=ProjectDetailResponse)
def update_project(
    project_id: int,
    data: ProjectUpdate,
    request: Request,
    db: Session = Depends(get_db),
    current_user: User = Depends(require_roles(RoleEnum.HOS, RoleEnum.SUPER_ADMIN)),
):
    client_ip = request.client.host if request.client else None
    project = ProjectService.update_project(db, project_id, current_user, data, client_ip=client_ip)
    return serialize_project_detail(project, db=db)


# -------------------------------------------------------------
# 5. HoS Submit Project for Institutional Review
# -------------------------------------------------------------
@router.post("/{project_id}/submit", response_model=ProjectDetailResponse)
def submit_project(
    project_id: int,
    request: Request,
    db: Session = Depends(get_db),
    current_user: User = Depends(require_roles(RoleEnum.HOS)),
):
    client_ip = request.client.host if request.client else None
    base_url = str(request.base_url)
    project = ProjectService.submit_project(db, project_id, current_user, client_ip=client_ip, base_url=base_url)
    return serialize_project_detail(project, db=db)


# -------------------------------------------------------------
# 6. Principal Institutional Review (DEC-01 Gate)
# -------------------------------------------------------------
@router.post("/{project_id}/principal-review", response_model=ProjectDetailResponse)
def principal_review_project(
    project_id: int,
    data: PrincipalReviewRequest,
    request: Request,
    db: Session = Depends(get_db),
    current_user: User = Depends(require_roles(RoleEnum.PRINCIPAL)),
):
    client_ip = request.client.host if request.client else None
    base_url = str(request.base_url)
    project = ProjectService.principal_review(
        db=db,
        project_id=project_id,
        principal_user=current_user,
        action=data.action,
        remarks=data.remarks,
        client_ip=client_ip,
        base_url=base_url,
    )
    return serialize_project_detail(project, db=db)


# -------------------------------------------------------------
# 7. Weekly Progress Reports & Milestones (Phase 6)
# -------------------------------------------------------------
@router.post(
    "/{project_id}/progress",
    response_model=ProgressUpdateResponse,
    status_code=status.HTTP_201_CREATED,
)
async def submit_progress_update(
    project_id: int,
    request: Request,
    db: Session = Depends(get_db),
    current_user: User = Depends(require_roles(RoleEnum.HOS, RoleEnum.SUPER_ADMIN)),
):
    """
    Submit a weekly progress report for an approved project.
    Supports both JSON and multipart/form-data (for optional private file attachments).
    """
    content_type = request.headers.get("content-type", "")
    client_ip = request.client.host if request.client else None
    file = None

    if "multipart/form-data" in content_type:
        form = await request.form()
        status_reported = form.get("status_reported")
        progress_remarks = form.get("progress_remarks") or form.get("remarks")
        achievements = form.get("achievements")
        challenges = form.get("challenges")
        raw_proto = form.get("is_prototype_built", False)
        is_prototype_built = str(raw_proto).lower() in ("true", "1", "yes", "on")

        raw_file = form.get("attachment")
        if raw_file and hasattr(raw_file, "filename") and raw_file.filename:
            file = raw_file

        if not status_reported or not progress_remarks:
            raise HTTPException(
                status_code=status.HTTP_400_BAD_REQUEST,
                detail="Fields 'status_reported' and 'progress_remarks' (or 'remarks') are required.",
            )

        data = ProgressUpdateCreate(
            status_reported=str(status_reported),
            progress_remarks=str(progress_remarks),
            achievements=str(achievements) if achievements else None,
            challenges=str(challenges) if challenges else None,
            is_prototype_built=is_prototype_built,
        )
    else:
        body = await request.json()
        try:
            data = ProgressUpdateCreate(**body)
        except Exception as e:
            raise HTTPException(
                status_code=status.HTTP_400_BAD_REQUEST,
                detail=f"Invalid progress payload: {str(e)}",
            )

    update_record = ProjectService.submit_progress_update(
        db=db,
        project_id=project_id,
        user=current_user,
        data=data,
        file=file,
        client_ip=client_ip,
    )
    return serialize_progress_update(update_record)


@router.get("/{project_id}/progress", response_model=List[ProgressUpdateResponse])
def get_project_progress_history(
    project_id: int,
    db: Session = Depends(get_db),
    current_user: User = Depends(get_current_active_user),
):
    """
    Retrieve chronological progress history for a project within user's institutional/department scope.
    """
    updates = ProjectService.get_progress_updates(db, project_id, current_user)
    return [serialize_progress_update(u) for u in updates]


@router.get("/{project_id}/progress/{update_id}/attachment")
def download_progress_attachment(
    project_id: int,
    update_id: int,
    db: Session = Depends(get_db),
    current_user: User = Depends(get_current_active_user),
):
    """
    Secure download endpoint for private progress report attachments.
    Enforces multi-tenant institutional and departmental authorization boundaries server-side.
    """
    disk_path, filename = ProjectService.get_attachment_file(db, project_id, update_id, current_user)
    return FileResponse(
        path=disk_path,
        filename=filename,
        media_type="application/octet-stream",
    )


# -------------------------------------------------------------
# 7. Step 5 Automated Operations (Overdue Reminders, Duplicate Check, Substitution)
# -------------------------------------------------------------
@router.post("/dispatch-overdue-reminders", status_code=status.HTTP_200_OK)
def dispatch_overdue_reminders(
    request: Request,
    db: Session = Depends(get_db),
    current_user: User = Depends(require_roles(RoleEnum.SUPER_ADMIN, RoleEnum.ADMIN, RoleEnum.STATE_DIRECTOR)),
):
    client_ip = request.client.host if request.client else None
    base_url = str(request.base_url)
    return ProjectService.dispatch_weekly_progress_overdue_reminders(
        db, current_user, base_url=base_url, client_ip=client_ip
    )


@router.get("/{project_id}/duplicate-check")
def check_project_duplicates(
    project_id: int,
    similarity_threshold: float = 0.5,
    db: Session = Depends(get_db),
    current_user: User = Depends(require_roles(RoleEnum.SUPER_ADMIN, RoleEnum.ADMIN, RoleEnum.STATE_DIRECTOR, RoleEnum.VALIDATOR)),
):
    return ProjectService.detect_duplicate_projects(db, project_id, similarity_threshold=similarity_threshold)


@router.post("/{project_id}/substitute-member", response_model=StudentMemberResponse)
def substitute_student_member(
    project_id: int,
    data: MemberSubstitutionRequest,
    request: Request,
    db: Session = Depends(get_db),
    current_user: User = Depends(require_roles(RoleEnum.HOS, RoleEnum.SUPER_ADMIN)),
):
    client_ip = request.client.host if request.client else None
    member = ProjectService.substitute_student_member(
        db=db,
        project_id=project_id,
        old_student_id=data.old_student_id,
        new_name=data.new_name,
        new_roll_number=data.new_roll_number,
        new_email=data.new_email,
        new_phone=data.new_phone,
        new_semester=data.new_semester,
        reason=data.reason,
        actor_user=current_user,
        client_ip=client_ip,
    )
    return StudentMemberResponse(
        id=member.id,
        full_name=member.full_name,
        enrollment_no=member.enrollment_no,
        email=member.email,
        phone=member.phone,
        semester=member.semester,
        sequence_order=member.sequence_order,
    )


# -------------------------------------------------------------
# 8. Public Project Verification (Privacy Filtered Allowlist & DEC-018 Rate Limiting)
# -------------------------------------------------------------
@public_router.get("/projects/{permanent_project_id}", response_model=PublicProjectResponse)
def get_public_project(
    permanent_project_id: str,
    request: Request,
    db: Session = Depends(get_db),
):
    client_ip = request.client.host if request.client else "127.0.0.1"
    from app.core.rate_limiter import RateLimiter
    RateLimiter.check_public_rate_limit(client_ip)
    return ProjectService.get_public_project(db, permanent_project_id)
