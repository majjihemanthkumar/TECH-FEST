from datetime import datetime, timezone
import json
from typing import List, Optional
from fastapi import APIRouter, Depends, HTTPException, Request, status, Query
from sqlalchemy.orm import Session
from sqlalchemy import func

from app.core.database import get_db
from app.core.security import RoleEnum
from app.api.deps import get_current_user, require_roles
from app.models.user import User
from app.models.project import Project, LifecycleStatusEnum, ProjectSubmissionVersion
from app.models.validator import ProjectValidatorAssignment, ProjectValidationHistory
from app.schemas.validator import (
    ValidatorReviewRequest,
    ValidatorAssignmentCreate,
    ValidatorZoneMappingRequest,
    ValidatorWorkloadItem,
    ValidatorProjectListItem,
    ValidatorAssignmentResponse,
    ZoneBrief,
    SubmissionVersionBrief,
    SubmissionVersionDetail,
    ValidationHistoryItem,
    ClaimLockResponse,
    QueueAgingMetricsResponse,
)
from app.services.validator_service import ValidatorService
from app.schemas.project import ProjectDetailResponse

router = APIRouter(prefix="/api/validators", tags=["Validators"])


# -----------------------------------------------------------------------------
# Validator Workpad Endpoints (Role: VALIDATOR)
# -----------------------------------------------------------------------------

@router.get("/my-projects", response_model=List[ValidatorProjectListItem])
def list_my_assigned_projects(
    db: Session = Depends(get_db),
    current_user: User = Depends(require_roles([RoleEnum.VALIDATOR.value])),
):
    """
    Returns all projects actively assigned to the authenticated Validator.
    Strictly isolated: Validators can NEVER see projects assigned to other Validators.
    Enriched with Step 3 versioning, review cycle, claim lock status, and SLA queue aging.
    """
    projects = ValidatorService.list_assigned_projects_for_validator(db, current_user)
    items = []
    now = datetime.now(timezone.utc)
    for p in projects:
        zone = ValidatorService.get_project_zone(p)
        active_assignment = next(
            (a for a in p.validator_assignments if a.is_active and a.validator_user_id == current_user.id),
            None,
        )

        # Versioning & Cycle count
        current_version_num = (
            db.query(func.max(ProjectSubmissionVersion.version_number))
            .filter(ProjectSubmissionVersion.project_id == p.id)
            .scalar()
            or 1
        )
        prior_cycles = (
            db.query(func.count(ProjectValidationHistory.id))
            .filter(ProjectValidationHistory.project_id == p.id)
            .scalar()
            or 0
        )
        review_cycle = prior_cycles + 1

        # Claim Lock Status
        is_locked = active_assignment.is_locked(now) if active_assignment else False
        claimed_by_id = (
            active_assignment.claimed_by_validator_id
            if active_assignment and is_locked
            else None
        )
        claimed_by_name = (
            active_assignment.claimed_by_validator.full_name
            if active_assignment and is_locked and active_assignment.claimed_by_validator
            else None
        )
        lock_expires_at = (
            active_assignment.lock_expires_at
            if active_assignment and is_locked
            else None
        )

        # SLA Queue Aging
        ref_time = (active_assignment.assigned_at if active_assignment and active_assignment.assigned_at else None) or p.submitted_at or p.created_at
        if ref_time.tzinfo is None:
            ref_time = ref_time.replace(tzinfo=timezone.utc)
        hours_in_queue = round((now - ref_time).total_seconds() / 3600.0, 1)

        if hours_in_queue < 24.0:
            sla_status = "FRESH"
        elif hours_in_queue <= 48.0:
            sla_status = "ATTENTION"
        else:
            sla_status = "OVERDUE"

        items.append(
            ValidatorProjectListItem(
                id=p.id,
                permanent_project_id=p.permanent_project_id,
                title=p.title,
                discipline=p.discipline,
                status=p.status,
                institution_id=p.institution_id,
                institution_name=p.institution.name if p.institution else "N/A",
                department_id=p.department_id,
                department_name=p.department.name if p.department else "N/A",
                zone_id=zone.id if zone else 0,
                zone_code=zone.code if zone else "N/A",
                zone_name=zone.name if zone else "Unassigned",
                assigned_at=active_assignment.assigned_at if active_assignment else p.updated_at,
                is_resubmitted=(
                    p.returned_by_stage == "VALIDATOR"
                    and p.status == LifecycleStatusEnum.PENDING_VALIDATOR_REVIEW.value
                ),
                returned_by_stage=p.returned_by_stage,
                principal_remarks=p.principal_remarks,
                submitted_at=p.submitted_at,
                principal_approved_at=p.principal_approved_at,
                version_number=current_version_num,
                review_cycle=review_cycle,
                claimed_by_id=claimed_by_id,
                claimed_by_name=claimed_by_name,
                is_locked=is_locked,
                lock_expires_at=lock_expires_at,
                hours_in_queue=hours_in_queue,
                sla_status=sla_status,
            )
        )
    return items


@router.get("/projects/{project_id}", response_model=ProjectDetailResponse)
def get_assigned_project_detail(
    project_id: int,
    db: Session = Depends(get_db),
    current_user: User = Depends(require_roles([RoleEnum.VALIDATOR.value, RoleEnum.SUPER_ADMIN.value, RoleEnum.ADMIN.value])),
):
    """
    Returns full technical details of a project for review.
    Enforces that Validators can only access projects currently assigned to them.
    """
    project = db.query(Project).filter(Project.id == project_id).first()
    if not project:
        raise HTTPException(
            status_code=status.HTTP_404_NOT_FOUND,
            detail=f"Project #{project_id} not found.",
        )

    if current_user.role == RoleEnum.VALIDATOR.value:
        active_assignment = (
            db.query(ProjectValidatorAssignment)
            .filter(
                ProjectValidatorAssignment.project_id == project.id,
                ProjectValidatorAssignment.validator_user_id == current_user.id,
                ProjectValidatorAssignment.is_active == True,
            )
            .first()
        )
        if not active_assignment:
            raise HTTPException(
                status_code=status.HTTP_403_FORBIDDEN,
                detail="Access denied: this project is not assigned to you.",
            )

    return ProjectDetailResponse.model_validate(project)


@router.post("/projects/{project_id}/review")
def submit_validator_review(
    project_id: int,
    payload: ValidatorReviewRequest,
    request: Request,
    db: Session = Depends(get_db),
    current_user: User = Depends(require_roles([RoleEnum.VALIDATOR.value])),
):
    """
    Submits a technical review decision:
    - APPROVE: Approves project for development (status: Approved for Development).
    - RETURN_FOR_CORRECTION: Returns to HoS with mandatory remarks. Routing remains bound to this Validator.
    - REJECT: Terminal technical rejection with mandatory reason.
    """
    client_ip = request.client.host if request.client else None
    base_url = str(request.base_url).rstrip("/")
    project = ValidatorService.validator_review(
        db=db,
        project_id=project_id,
        validator_user=current_user,
        action=payload.action,
        remarks=payload.remarks,
        client_ip=client_ip,
        base_url=base_url,
    )
    return {
        "success": True,
        "project_id": project.id,
        "status": project.status,
        "action": payload.action,
        "validator_approved_at": project.validator_approved_at,
        "validator_remarks": project.validator_remarks,
    }


# -----------------------------------------------------------------------------
# Admin Management Endpoints (Roles: SUPER_ADMIN, ADMIN)
# -----------------------------------------------------------------------------

@router.get("/admin/workload", response_model=List[ValidatorWorkloadItem])
def get_admin_validator_workload(
    db: Session = Depends(get_db),
    current_user: User = Depends(require_roles([RoleEnum.SUPER_ADMIN.value, RoleEnum.ADMIN.value])),
):
    """Admin view: lists all validators, assigned zones, and current active workloads."""
    return ValidatorService.get_admin_workload_overview(db)


@router.get("/admin/unassigned-projects")
def get_unassigned_projects(
    db: Session = Depends(get_db),
    current_user: User = Depends(require_roles([RoleEnum.SUPER_ADMIN.value, RoleEnum.ADMIN.value])),
):
    """Admin view: lists all projects currently in PENDING_VALIDATOR_ASSIGNMENT."""
    projects = ValidatorService.get_unassigned_projects(db)
    items = []
    for p in projects:
        zone = ValidatorService.get_project_zone(p)
        items.append({
            "id": p.id,
            "permanent_project_id": p.permanent_project_id,
            "title": p.title,
            "discipline": p.discipline,
            "institution_name": p.institution.name if p.institution else "N/A",
            "zone_id": zone.id if zone else None,
            "zone_code": zone.code if zone else "N/A",
            "zone_name": zone.name if zone else "Unassigned",
            "principal_approved_at": p.principal_approved_at,
            "status": p.status,
        })
    return items


@router.post("/admin/assign", response_model=ValidatorAssignmentResponse)
def admin_manual_assign(
    payload: ValidatorAssignmentCreate,
    request: Request,
    db: Session = Depends(get_db),
    current_user: User = Depends(require_roles([RoleEnum.SUPER_ADMIN.value, RoleEnum.ADMIN.value])),
):
    """
    Admin override: manually assigns or reassigns a Validator.
    Mandatory reason required if reassigning from an existing active validator.
    """
    client_ip = request.client.host if request.client else None
    base_url = str(request.base_url).rstrip("/")
    assignment = ValidatorService.manual_assign_validator(
        db=db,
        project_id=payload.project_id,
        validator_user_id=payload.validator_user_id,
        admin_user=current_user,
        reason=payload.reason,
        client_ip=client_ip,
        base_url=base_url,
    )
    return ValidatorAssignmentResponse(
        id=assignment.id,
        project_id=assignment.project_id,
        validator_user_id=assignment.validator_user_id,
        validator_name=assignment.validator_user.full_name if assignment.validator_user else None,
        assigned_by_user_id=assignment.assigned_by_user_id,
        assigned_by_name=current_user.full_name,
        assigned_at=assignment.assigned_at,
        is_active=assignment.is_active,
        reassigned_from_id=assignment.reassigned_from_id,
        reassignment_reason=assignment.reassignment_reason,
        decision=assignment.decision,
        decision_at=assignment.decision_at,
        remarks=assignment.remarks,
    )


@router.put("/admin/{user_id}/zones", response_model=List[ZoneBrief])
def update_validator_zones(
    user_id: int,
    payload: ValidatorZoneMappingRequest,
    db: Session = Depends(get_db),
    current_user: User = Depends(require_roles([RoleEnum.SUPER_ADMIN.value, RoleEnum.ADMIN.value])),
):
    """Assigns or updates administrative Zone coverage for a Validator."""
    assigned_zones = ValidatorService.assign_validator_zones(
        db=db,
        validator_user_id=user_id,
        zone_ids=payload.zone_ids,
        admin_user=current_user,
    )
    return [ZoneBrief(id=z.id, code=z.code, name=z.name) for z in assigned_zones]


@router.get("/projects/{project_id}/assignment-history", response_model=List[ValidatorAssignmentResponse])
def get_project_assignment_history(
    project_id: int,
    db: Session = Depends(get_db),
    current_user: User = Depends(require_roles([
        RoleEnum.SUPER_ADMIN.value,
        RoleEnum.ADMIN.value,
        RoleEnum.VALIDATOR.value,
        RoleEnum.PRINCIPAL.value,
    ])),
):
    """Returns the immutable historical assignment audit trail for a project."""
    project = db.query(Project).filter(Project.id == project_id).first()
    if not project:
        raise HTTPException(
            status_code=status.HTTP_404_NOT_FOUND,
            detail=f"Project #{project_id} not found.",
        )

    if current_user.role == RoleEnum.PRINCIPAL.value:
        if project.institution_id != current_user.institution_id:
            raise HTTPException(
                status_code=status.HTTP_403_FORBIDDEN,
                detail="Access denied: project does not belong to your institution.",
            )

    assignments = (
        db.query(ProjectValidatorAssignment)
        .filter(ProjectValidatorAssignment.project_id == project_id)
        .order_by(ProjectValidatorAssignment.assigned_at.desc())
        .all()
    )

    if current_user.role == RoleEnum.VALIDATOR.value:
        has_assigned = any(a.validator_user_id == current_user.id for a in assignments)
        if not has_assigned:
            raise HTTPException(
                status_code=status.HTTP_403_FORBIDDEN,
                detail="Access denied: you have no assignment history for this project.",
            )

    results = []
    for a in assignments:
        now = datetime.now(timezone.utc)
        results.append(
            ValidatorAssignmentResponse(
                id=a.id,
                project_id=a.project_id,
                validator_user_id=a.validator_user_id,
                validator_name=a.validator_user.full_name if a.validator_user else None,
                assigned_by_user_id=a.assigned_by_user_id,
                assigned_by_name=a.assigned_by_user.full_name if a.assigned_by_user else "System (Auto)",
                assigned_at=a.assigned_at,
                is_active=a.is_active,
                reassigned_from_id=a.reassigned_from_id,
                reassignment_reason=a.reassignment_reason,
                decision=a.decision,
                decision_at=a.decision_at,
                remarks=a.remarks,
                claimed_by_validator_id=a.claimed_by_validator_id,
                claimed_at=a.claimed_at,
                lock_expires_at=a.lock_expires_at,
                is_locked=a.is_locked(now),
            )
        )
    return results


# -----------------------------------------------------------------------------
# Step 3: Atomic Review Claim Lock Endpoints (Role: VALIDATOR, ADMIN)
# -----------------------------------------------------------------------------

@router.post("/projects/{project_id}/claim", response_model=ClaimLockResponse)
def claim_project_review_lock(
    project_id: int,
    request: Request,
    lease_minutes: int = Query(30, ge=5, le=120, description="Lease duration in minutes"),
    db: Session = Depends(get_db),
    current_user: User = Depends(require_roles([RoleEnum.VALIDATOR.value])),
):
    """
    Step 3: Acquires an atomic exclusive review claim lock on a project.
    Raises HTTP 409 Conflict if project is currently locked by another Validator.
    """
    client_ip = request.client.host if request.client else None
    assignment = ValidatorService.claim_project_review(
        db=db,
        project_id=project_id,
        validator_user=current_user,
        lease_minutes=lease_minutes,
        client_ip=client_ip,
    )
    now = datetime.now(timezone.utc)
    exp = assignment.lock_expires_at
    if exp.tzinfo is None:
        exp = exp.replace(tzinfo=timezone.utc)
    rem_min = max(0.0, round((exp - now).total_seconds() / 60.0, 1))

    return ClaimLockResponse(
        project_id=project_id,
        assignment_id=assignment.id,
        claimed_by_validator_id=assignment.claimed_by_validator_id,
        claimed_by_name=current_user.full_name,
        claimed_at=assignment.claimed_at,
        lock_expires_at=assignment.lock_expires_at,
        lease_minutes_remaining=rem_min,
        is_active=assignment.is_locked(now),
        is_locked=assignment.is_locked(now),
    )


@router.post("/projects/{project_id}/release-lock")
def release_project_review_lock(
    project_id: int,
    request: Request,
    db: Session = Depends(get_db),
    current_user: User = Depends(require_roles([
        RoleEnum.VALIDATOR.value,
        RoleEnum.SUPER_ADMIN.value,
        RoleEnum.ADMIN.value,
    ])),
):
    """
    Step 3: Releases an active review claim lock.
    """
    client_ip = request.client.host if request.client else None
    success = ValidatorService.release_project_review_lock(
        db=db,
        project_id=project_id,
        user=current_user,
        client_ip=client_ip,
    )
    return {"success": success, "project_id": project_id, "status": "RELEASED", "is_locked": False}


@router.post("/projects/{project_id}/renew-lock", response_model=ClaimLockResponse)
def renew_project_review_lock(
    project_id: int,
    request: Request,
    lease_minutes: int = Query(30, ge=5, le=120),
    db: Session = Depends(get_db),
    current_user: User = Depends(require_roles([RoleEnum.VALIDATOR.value])),
):
    """
    Step 3: Extends the active review claim lock lease.
    """
    client_ip = request.client.host if request.client else None
    assignment = ValidatorService.renew_project_review_lock(
        db=db,
        project_id=project_id,
        validator_user=current_user,
        lease_minutes=lease_minutes,
        client_ip=client_ip,
    )
    now = datetime.now(timezone.utc)
    exp = assignment.lock_expires_at
    if exp.tzinfo is None:
        exp = exp.replace(tzinfo=timezone.utc)
    rem_min = max(0.0, round((exp - now).total_seconds() / 60.0, 1))

    return ClaimLockResponse(
        project_id=project_id,
        assignment_id=assignment.id,
        claimed_by_validator_id=assignment.claimed_by_validator_id,
        claimed_by_name=current_user.full_name,
        claimed_at=assignment.claimed_at,
        lock_expires_at=assignment.lock_expires_at,
        lease_minutes_remaining=rem_min,
        is_active=assignment.is_locked(now),
        is_locked=assignment.is_locked(now),
    )


# -----------------------------------------------------------------------------
# Step 3: Submission Versions & Validation History Endpoints
# -----------------------------------------------------------------------------

@router.get("/projects/{project_id}/versions", response_model=List[SubmissionVersionBrief])
def get_project_submission_versions(
    project_id: int,
    db: Session = Depends(get_db),
    current_user: User = Depends(require_roles([
        RoleEnum.VALIDATOR.value,
        RoleEnum.SUPER_ADMIN.value,
        RoleEnum.ADMIN.value,
        RoleEnum.HOS.value,
        RoleEnum.PRINCIPAL.value,
    ])),
):
    """
    Step 3: Returns list of all submission snapshot versions for a project.
    """
    versions = ValidatorService.get_project_submission_versions(db, project_id)
    return [
        SubmissionVersionBrief(
            id=v.id,
            version_number=v.version_number,
            submitted_by_user_id=v.submitted_by_user_id,
            submitted_by_name=v.submitted_by_user.full_name if v.submitted_by_user else "N/A",
            submitted_at=v.submitted_at,
            title=v.title,
            discipline=v.discipline,
            submission_notes=v.submission_notes,
            is_current=v.is_current,
        )
        for v in versions
    ]


@router.get("/projects/{project_id}/versions/{version_number}", response_model=SubmissionVersionDetail)
def get_submission_version_detail(
    project_id: int,
    version_number: int,
    db: Session = Depends(get_db),
    current_user: User = Depends(require_roles([
        RoleEnum.VALIDATOR.value,
        RoleEnum.SUPER_ADMIN.value,
        RoleEnum.ADMIN.value,
        RoleEnum.HOS.value,
        RoleEnum.PRINCIPAL.value,
    ])),
):
    """
    Step 3: Returns exact submission version snapshot including student and mentor rosters.
    """
    v = ValidatorService.get_submission_version_detail(db, project_id, version_number)
    if not v:
        raise HTTPException(
            status_code=status.HTTP_404_NOT_FOUND,
            detail=f"Version {version_number} for Project #{project_id} not found.",
        )

    students_list = json.loads(v.students_snapshot) if v.students_snapshot else []
    mentor_dict = json.loads(v.mentor_snapshot) if v.mentor_snapshot else None

    return SubmissionVersionDetail(
        id=v.id,
        project_id=v.project_id,
        version_number=v.version_number,
        submitted_by_user_id=v.submitted_by_user_id,
        submitted_by_name=v.submitted_by_user.full_name if v.submitted_by_user else "N/A",
        submitted_at=v.submitted_at,
        title=v.title,
        problem_statement=v.problem_statement,
        proposed_solution=v.proposed_solution,
        objectives=v.objectives,
        abstract=v.abstract,
        discipline=v.discipline,
        students=students_list,
        mentor=mentor_dict,
        submission_notes=v.submission_notes,
        is_current=v.is_current,
    )


@router.get("/projects/{project_id}/history", response_model=List[ValidationHistoryItem])
def get_project_validation_history(
    project_id: int,
    db: Session = Depends(get_db),
    current_user: User = Depends(require_roles([
        RoleEnum.VALIDATOR.value,
        RoleEnum.SUPER_ADMIN.value,
        RoleEnum.ADMIN.value,
        RoleEnum.HOS.value,
        RoleEnum.PRINCIPAL.value,
    ])),
):
    """
    Step 3: Returns complete immutable validation history ledger for a project.
    """
    histories = ValidatorService.get_project_validation_history(db, project_id)
    return [
        ValidationHistoryItem(
            id=h.id,
            project_id=h.project_id,
            submission_version_id=h.submission_version_id,
            version_number=h.submission_version.version_number if h.submission_version else None,
            review_cycle_number=h.review_cycle_number,
            validator_id=h.validator_id,
            validator_name=h.validator.full_name if h.validator else "N/A",
            decision=h.decision,
            remarks_text=h.remarks_text,
            decided_at=h.decided_at,
            client_ip=h.client_ip,
        )
        for h in histories
    ]


# -----------------------------------------------------------------------------
# Step 3: Queue Health & SLA Metrics Endpoint (Role: VALIDATOR, ADMIN)
# -----------------------------------------------------------------------------

@router.get("/sla-metrics", response_model=QueueAgingMetricsResponse)
def get_validation_sla_metrics(
    zone_id: Optional[int] = Query(None, description="Optional Zone filter"),
    db: Session = Depends(get_db),
    current_user: User = Depends(require_roles([
        RoleEnum.VALIDATOR.value,
        RoleEnum.SUPER_ADMIN.value,
        RoleEnum.ADMIN.value,
    ])),
):
    """
    Step 3: Returns validation queue aging and SLA turnaround metrics.
    """
    return ValidatorService.get_queue_aging_and_sla_metrics(db, zone_id=zone_id)

