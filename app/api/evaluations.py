from typing import List, Optional
from fastapi import APIRouter, Depends, HTTPException, Request, Response, status
from sqlalchemy.orm import Session

from app.core.database import get_db
from app.core.security import RoleEnum
from app.api.deps import get_current_active_user, get_optional_current_user, require_roles
from app.models.user import User
from app.models.event import Event, EventRegistration
from app.models.evaluation import JuryAssignment, JuryEvaluation, EventAward, ScoreCorrection, JuryZone
from app.services.evaluation_service import EvaluationService
from app.schemas.master import (
    JuryAssignmentCreate,
    JuryAssignmentBulkCreate,
    JuryAssignmentResponse,
    JuryEvaluationSave,
    JuryEvaluationResponse,
    CriterionScoreResponse,
    ScoreCorrectionRequestCreate,
    ScoreCorrectionRequestResponse,
    ScoreCorrectionCreate,
    ScoreCorrectionResponse,
    JuryZoneCreate,
    JuryZoneResponse,
    StateQualificationConfig,
    StateQualificationResultItem,
    StateAutoPipelineRequest,
    StateRegistrationEligibility,
    EventResultsResponse,
    EventAwardCreate,
    EventAwardResponse,
    EventRegistrationCreate,
    EventRegistrationResponse,
)

router = APIRouter(prefix="/evaluations", tags=["Evaluation, Scoring & State Operations"])


def _serialize_jury_zone(mapping: JuryZone) -> JuryZoneResponse:
    user = mapping.user
    zone = mapping.zone
    return JuryZoneResponse(
        id=mapping.id,
        user_id=mapping.user_id,
        user_name=user.full_name if user else "Unknown User",
        user_email=user.email if user else "Unknown Email",
        zone_id=mapping.zone_id,
        zone_name=zone.name if zone else "Unknown Zone",
        zone_code=zone.code if zone else "Unknown Code",
        is_temporary_floating=mapping.is_temporary_floating,
        authorized_by_admin_id=mapping.authorized_by_admin_id,
        expires_at=mapping.expires_at,
        created_at=mapping.created_at,
    )


def _serialize_assignment(assignment: JuryAssignment) -> JuryAssignmentResponse:
    eval_record = assignment.evaluation
    status_str = "PENDING"
    is_locked = False
    total_score = None
    if eval_record:
        if eval_record.is_locked:
            status_str = "SUBMITTED"
            is_locked = True
        elif eval_record.is_draft:
            status_str = "DRAFT"
        total_score = float(eval_record.total_raw_score) if eval_record.total_raw_score is not None else None

    project = assignment.project
    return JuryAssignmentResponse(
        id=assignment.id,
        event_id=assignment.event_id,
        event_name=assignment.event.name if assignment.event else "Unknown Event",
        jury_user_id=assignment.jury_user_id,
        jury_name=assignment.jury_user.full_name if assignment.jury_user else "Unknown Jury",
        project_id=assignment.project_id,
        project_title=project.title if project else "Unknown Project",
        permanent_project_id=project.permanent_project_id if project else None,
        institution_name=project.institution.name if project and project.institution else None,
        department_name=project.department.name if project and project.department else None,
        is_conflict_declared=assignment.is_conflict_declared,
        evaluation_status=status_str,
        is_locked=is_locked,
        total_raw_score=total_score,
        assigned_at=assignment.assigned_at,
    )


def _serialize_evaluation(eval_record: JuryEvaluation) -> JuryEvaluationResponse:
    project = eval_record.jury_assignment.project
    scores = [
        CriterionScoreResponse(
            id=cs.id,
            criterion_index=cs.criterion_index,
            criterion_name=cs.criterion_name,
            score_awarded=float(cs.score_awarded),
            max_score=float(cs.max_score),
            remarks=cs.remarks,
        )
        for cs in eval_record.criterion_scores
    ]

    return JuryEvaluationResponse(
        id=eval_record.id,
        jury_assignment_id=eval_record.jury_assignment_id,
        event_registration_id=eval_record.event_registration_id,
        project_id=project.id if project else 0,
        project_title=project.title if project else "Unknown Project",
        permanent_project_id=project.permanent_project_id if project else None,
        institution_name=project.institution.name if project and project.institution else None,
        department_name=project.department.name if project and project.department else None,
        is_draft=eval_record.is_draft,
        is_locked=eval_record.is_locked,
        overall_remarks=eval_record.overall_remarks,
        total_raw_score=float(eval_record.total_raw_score) if eval_record.total_raw_score is not None else None,
        submitted_at=eval_record.submitted_at,
        criterion_scores=scores,
    )


# -------------------------------------------------------------
# 0. Jury Zone Scoping & Allocation (Step 4, FIND-008, DEC-016)
# -------------------------------------------------------------
@router.post("/jury-zones", response_model=JuryZoneResponse, status_code=status.HTTP_201_CREATED)
def allocate_jury_zone(
    data: JuryZoneCreate,
    request: Request,
    db: Session = Depends(get_db),
    current_user: User = Depends(get_current_active_user),
):
    if current_user.role not in [RoleEnum.SUPER_ADMIN.value, RoleEnum.ADMIN.value]:
        raise HTTPException(status_code=403, detail="Unauthorized to allocate jury to zone.")
    mapping = EvaluationService.allocate_jury_to_zone(
        db, data, current_user, request.client.host if request.client else None
    )
    return _serialize_jury_zone(mapping)


@router.get("/jury-zones", response_model=List[JuryZoneResponse])
def list_jury_zones(
    user_id: Optional[int] = None,
    zone_id: Optional[int] = None,
    db: Session = Depends(get_db),
    current_user: User = Depends(get_current_active_user),
):
    if current_user.role not in [
        RoleEnum.SUPER_ADMIN.value,
        RoleEnum.ADMIN.value,
        RoleEnum.STATE_DIRECTOR.value,
        RoleEnum.ZONAL_PRINCIPAL.value,
    ]:
        raise HTTPException(status_code=403, detail="Unauthorized to list jury zone allocations.")
    mappings = EvaluationService.list_jury_zones(db, user_id=user_id, zone_id=zone_id)
    return [_serialize_jury_zone(m) for m in mappings]


@router.delete("/jury-zones/{mapping_id}")
def remove_jury_zone(
    mapping_id: int,
    request: Request,
    db: Session = Depends(get_db),
    current_user: User = Depends(get_current_active_user),
):
    if current_user.role not in [RoleEnum.SUPER_ADMIN.value, RoleEnum.ADMIN.value]:
        raise HTTPException(status_code=403, detail="Unauthorized to deallocate jury from zone.")
    return EvaluationService.remove_jury_from_zone(
        db, mapping_id, current_user, request.client.host if request.client else None
    )


# -------------------------------------------------------------
# 1. Jury Assignments
# -------------------------------------------------------------
@router.post("/assignments", response_model=JuryAssignmentResponse, status_code=status.HTTP_201_CREATED)
def assign_jury(
    data: JuryAssignmentCreate,
    request: Request,
    db: Session = Depends(get_db),
    current_user: User = Depends(get_current_active_user),
):
    assignment = EvaluationService.assign_jury_to_project(
        db, data, current_user, request.client.host if request.client else None
    )
    return _serialize_assignment(assignment)


@router.post("/assignments/bulk", response_model=List[JuryAssignmentResponse], status_code=status.HTTP_201_CREATED)
def bulk_assign_jury(
    data: JuryAssignmentBulkCreate,
    request: Request,
    db: Session = Depends(get_db),
    current_user: User = Depends(get_current_active_user),
):
    assignments = EvaluationService.bulk_assign_jury(
        db, data, current_user, request.client.host if request.client else None
    )
    return [_serialize_assignment(a) for a in assignments]


@router.get("/assignments", response_model=List[JuryAssignmentResponse])
def list_jury_assignments(
    event_id: Optional[int] = None,
    jury_user_id: Optional[int] = None,
    project_id: Optional[int] = None,
    db: Session = Depends(get_db),
    current_user: User = Depends(get_current_active_user),
):
    assignments = EvaluationService.list_jury_assignments(
        db, event_id=event_id, jury_user_id=jury_user_id, project_id=project_id, user=current_user
    )
    return [_serialize_assignment(a) for a in assignments]


# -------------------------------------------------------------
# 2. Audited Score Correction (FRS §11.3, REQ-031, DEC-017)
# -------------------------------------------------------------
@router.post("/corrections/requests", response_model=ScoreCorrectionRequestResponse, status_code=status.HTTP_201_CREATED)
def create_score_correction_request(
    data: ScoreCorrectionRequestCreate,
    request: Request,
    db: Session = Depends(get_db),
    current_user: User = Depends(get_current_active_user),
):
    """
    Submits a persisted score correction request (DEC-017).
    Requester identity is bound strictly to the authenticated user (no spoofing).
    """
    req = EvaluationService.create_score_correction_request(
        db, data, current_user, request.client.host if request.client else None
    )
    return ScoreCorrectionRequestResponse(
        id=req.id,
        jury_evaluation_id=req.jury_evaluation_id,
        criterion_score_id=req.criterion_score_id,
        old_score=float(req.old_score),
        new_score=float(req.new_score),
        reason=req.reason,
        requested_by_user_id=req.requested_by_user_id,
        status=req.status,
        reviewed_by_user_id=req.reviewed_by_user_id,
        rejection_reason=req.rejection_reason,
        created_at=req.created_at,
        resolved_at=req.resolved_at,
    )


@router.get("/corrections/requests", response_model=List[ScoreCorrectionRequestResponse])
def list_score_correction_requests(
    status: Optional[str] = None,
    jury_evaluation_id: Optional[int] = None,
    db: Session = Depends(get_db),
    current_user: User = Depends(get_current_active_user),
):
    if current_user.role not in [
        RoleEnum.SUPER_ADMIN.value,
        RoleEnum.ADMIN.value,
        RoleEnum.STATE_DIRECTOR.value,
    ]:
        raise HTTPException(status_code=403, detail="Unauthorized to inspect score correction requests.")
    requests = EvaluationService.list_score_correction_requests(
        db, status=status, jury_evaluation_id=jury_evaluation_id
    )
    return [
        ScoreCorrectionRequestResponse(
            id=r.id,
            jury_evaluation_id=r.jury_evaluation_id,
            criterion_score_id=r.criterion_score_id,
            old_score=float(r.old_score),
            new_score=float(r.new_score),
            reason=r.reason,
            requested_by_user_id=r.requested_by_user_id,
            status=r.status,
            reviewed_by_user_id=r.reviewed_by_user_id,
            rejection_reason=r.rejection_reason,
            created_at=r.created_at,
            resolved_at=r.resolved_at,
        )
        for r in requests
    ]


@router.post("/corrections/requests/{request_id}/approve", response_model=ScoreCorrectionResponse)
def approve_score_correction_request(
    request_id: int,
    request: Request,
    db: Session = Depends(get_db),
    current_user: User = Depends(require_roles(RoleEnum.SUPER_ADMIN, RoleEnum.STATE_DIRECTOR)),
):
    """
    Approves a persisted score correction request (DEC-017).
    Enforces that approving user != requesting user.
    """
    correction = EvaluationService.apply_score_correction(
        db, ScoreCorrectionCreate(request_id=request_id), current_user, request.client.host if request.client else None
    )
    return ScoreCorrectionResponse(
        id=correction.id,
        jury_evaluation_id=correction.jury_evaluation_id,
        criterion_score_id=correction.criterion_score_id,
        old_score=float(correction.old_score),
        new_score=float(correction.new_score),
        reason=correction.reason,
        requested_by_user_id=correction.requested_by_user_id,
        approved_by_user_id=correction.approved_by_user_id,
        corrected_at=correction.corrected_at,
    )


@router.post("/corrections/requests/{request_id}/reject", response_model=ScoreCorrectionRequestResponse)
def reject_score_correction_request(
    request_id: int,
    rejection_reason: Optional[str] = None,
    request: Request = None,
    db: Session = Depends(get_db),
    current_user: User = Depends(require_roles(RoleEnum.SUPER_ADMIN, RoleEnum.STATE_DIRECTOR)),
):
    req = EvaluationService.reject_score_correction_request(
        db, request_id, rejection_reason or "Rejected by reviewing authority", current_user, request.client.host if request and request.client else None
    )
    return ScoreCorrectionRequestResponse(
        id=req.id,
        jury_evaluation_id=req.jury_evaluation_id,
        criterion_score_id=req.criterion_score_id,
        old_score=float(req.old_score),
        new_score=float(req.new_score),
        reason=req.reason,
        requested_by_user_id=req.requested_by_user_id,
        status=req.status,
        reviewed_by_user_id=req.reviewed_by_user_id,
        rejection_reason=req.rejection_reason,
        created_at=req.created_at,
        resolved_at=req.resolved_at,
    )


@router.post("/corrections", response_model=ScoreCorrectionResponse, status_code=status.HTTP_201_CREATED)
def apply_score_correction(
    data: ScoreCorrectionCreate,
    request: Request,
    db: Session = Depends(get_db),
    current_user: User = Depends(require_roles(RoleEnum.SUPER_ADMIN, RoleEnum.STATE_DIRECTOR)),
):
    correction = EvaluationService.apply_score_correction(
        db, data, current_user, request.client.host if request.client else None
    )
    return ScoreCorrectionResponse(
        id=correction.id,
        jury_evaluation_id=correction.jury_evaluation_id,
        criterion_score_id=correction.criterion_score_id,
        old_score=float(correction.old_score),
        new_score=float(correction.new_score),
        reason=correction.reason,
        requested_by_user_id=correction.requested_by_user_id,
        approved_by_user_id=correction.approved_by_user_id,
        corrected_at=correction.corrected_at,
    )


@router.get("/corrections", response_model=List[ScoreCorrectionResponse])
def list_score_corrections(
    evaluation_id: Optional[int] = None,
    project_id: Optional[int] = None,
    db: Session = Depends(get_db),
    current_user: User = Depends(get_current_active_user),
):
    if current_user.role not in [
        RoleEnum.SUPER_ADMIN.value,
        RoleEnum.ADMIN.value,
        RoleEnum.STATE_DIRECTOR.value,
    ]:
        raise HTTPException(status_code=403, detail="Unauthorized to list score corrections.")
    corrections = EvaluationService.list_score_corrections(
        db, evaluation_id=evaluation_id, project_id=project_id
    )
    return [
        ScoreCorrectionResponse(
            id=c.id,
            jury_evaluation_id=c.jury_evaluation_id,
            criterion_score_id=c.criterion_score_id,
            old_score=float(c.old_score),
            new_score=float(c.new_score),
            reason=c.reason,
            requested_by_user_id=c.requested_by_user_id,
            approved_by_user_id=c.approved_by_user_id,
            corrected_at=c.corrected_at,
        )
        for c in corrections
    ]


# -------------------------------------------------------------
# 3. Evaluation Scoring Pad (110-Point Rubric)
# -------------------------------------------------------------
@router.get("/{assignment_id}", response_model=JuryEvaluationResponse)
def get_evaluation(
    assignment_id: int,
    db: Session = Depends(get_db),
    current_user: User = Depends(get_current_active_user),
):
    eval_record = EvaluationService.get_evaluation_by_assignment(db, assignment_id, current_user)
    return _serialize_evaluation(eval_record)


@router.post("/{evaluation_id}/draft", response_model=JuryEvaluationResponse)
def save_evaluation_draft(
    evaluation_id: int,
    data: JuryEvaluationSave,
    request: Request,
    db: Session = Depends(get_db),
    current_user: User = Depends(get_current_active_user),
):
    eval_record = EvaluationService.save_evaluation_draft(
        db, evaluation_id, data, current_user, request.client.host if request.client else None
    )
    return _serialize_evaluation(eval_record)


@router.post("/{evaluation_id}/submit", response_model=JuryEvaluationResponse)
def submit_evaluation(
    evaluation_id: int,
    data: JuryEvaluationSave,
    request: Request,
    db: Session = Depends(get_db),
    current_user: User = Depends(get_current_active_user),
):
    eval_record = EvaluationService.submit_evaluation(
        db, evaluation_id, data, current_user, request.client.host if request.client else None
    )
    return _serialize_evaluation(eval_record)


# -------------------------------------------------------------
# 4. State Qualification Engine (FRS §12, DEC-06)
# -------------------------------------------------------------
@router.post("/state-qualification", response_model=List[StateQualificationResultItem])
def process_state_qualification(
    config: StateQualificationConfig,
    request: Request,
    db: Session = Depends(get_db),
    current_user: User = Depends(get_current_active_user),
):
    return EvaluationService.process_state_qualification(
        db, config, current_user, request.client.host if request.client else None
    )


# -------------------------------------------------------------
# 5. State Event Registration Workflows (FRS §12)
# -------------------------------------------------------------
@router.get("/state-registration/eligibility/{project_id}/{event_id}", response_model=StateRegistrationEligibility)
def check_state_registration_eligibility(
    project_id: int,
    event_id: int,
    db: Session = Depends(get_db),
    current_user: User = Depends(get_current_active_user),
):
    return EvaluationService.check_state_registration_eligibility(db, project_id, event_id)


@router.post("/state-registration", response_model=EventRegistrationResponse, status_code=status.HTTP_201_CREATED)
def register_for_state_event(
    data: EventRegistrationCreate,
    request: Request,
    db: Session = Depends(get_db),
    current_user: User = Depends(get_current_active_user),
):
    reg = EvaluationService.register_for_state_event(
        db, data, current_user, request.client.host if request.client else None
    )
    project = reg.project
    event = reg.event
    return EventRegistrationResponse(
        id=reg.id,
        event_id=reg.event_id,
        event_name=event.name if event else "State Grand Finale",
        event_date=event.event_date,
        zone_code=None,
        zone_name="State Level",
        project_id=project.id,
        permanent_project_id=project.permanent_project_id,
        project_title=project.title,
        institution_name=project.institution.name if project.institution else None,
        department_name=project.department.name if project.department else None,
        registered_by_user_id=reg.registered_by_user_id,
        registered_by_name=current_user.full_name,
        registered_at=reg.registered_at,
        registration_status=reg.registration_status,
        special_equipment_requirements=reg.special_equipment_requirements,
        space_setup_requirements=reg.space_setup_requirements,
        declaration_confirmed=reg.declaration_confirmed,
        has_presentation_deck=False,
        has_nomination_doc=False,
        deck_download_url=None,
        nomination_download_url=None,
        is_checked_in=reg.is_checked_in,
        checked_in_at=reg.checked_in_at,
        stall_number=reg.stall_number,
        final_rank=reg.final_rank,
        is_qualified_for_state=True,
    )


@router.post(
    "/state-registration/auto-pipeline",
    response_model=List[EventRegistrationResponse],
    status_code=status.HTTP_201_CREATED,
)
def auto_register_state_finalists(
    data: StateAutoPipelineRequest,
    request: Request,
    db: Session = Depends(get_db),
    current_user: User = Depends(get_current_active_user),
):
    regs = EvaluationService.auto_register_state_finalists(
        db, data.zonal_event_id, data.state_event_id, current_user, request.client.host if request.client else None
    )
    results = []
    for reg in regs:
        project = reg.project
        event = reg.event
        results.append(
            EventRegistrationResponse(
                id=reg.id,
                event_id=reg.event_id,
                event_name=event.name if event else "State Grand Finale",
                event_date=event.event_date,
                zone_code=None,
                zone_name="State Level",
                project_id=project.id,
                permanent_project_id=project.permanent_project_id,
                project_title=project.title,
                institution_name=project.institution.name if project.institution else None,
                department_name=project.department.name if project.department else None,
                registered_by_user_id=reg.registered_by_user_id,
                registered_by_name=current_user.full_name,
                registered_at=reg.registered_at,
                registration_status=reg.registration_status,
                special_equipment_requirements=reg.special_equipment_requirements,
                space_setup_requirements=reg.space_setup_requirements,
                declaration_confirmed=reg.declaration_confirmed,
                has_presentation_deck=False,
                has_nomination_doc=False,
                deck_download_url=None,
                nomination_download_url=None,
                is_checked_in=reg.is_checked_in,
                checked_in_at=reg.checked_in_at,
                stall_number=reg.stall_number,
                final_rank=reg.final_rank,
                is_qualified_for_state=True,
            )
        )
    return results


# -------------------------------------------------------------
# 6. Awards Management
# -------------------------------------------------------------
@router.post("/awards", response_model=EventAwardResponse, status_code=status.HTTP_201_CREATED)
def assign_award(
    data: EventAwardCreate,
    request: Request,
    db: Session = Depends(get_db),
    current_user: User = Depends(get_current_active_user),
):
    award = EvaluationService.assign_award(
        db, data, current_user, request.client.host if request.client else None
    )
    project = award.project
    return EventAwardResponse(
        id=award.id,
        event_id=award.event_id,
        project_id=award.project_id,
        project_title=project.title if project else "Unknown Project",
        permanent_project_id=project.permanent_project_id if project else None,
        institution_name=project.institution.name if project and project.institution else None,
        award_name=award.award_name,
        award_category=award.award_category,
        rank=award.rank,
        citation=award.citation,
        certificate_issued=award.certificate_issued,
        assigned_by_user_id=award.assigned_by_user_id,
        created_at=award.created_at,
    )


@router.get("/awards", response_model=List[EventAwardResponse])
def list_awards(
    event_id: Optional[int] = None,
    project_id: Optional[int] = None,
    db: Session = Depends(get_db),
    current_user: User = Depends(get_current_active_user),
):
    awards = EvaluationService.list_awards(db, event_id=event_id, project_id=project_id)
    results = []
    for a in awards:
        p = a.project
        results.append(
            EventAwardResponse(
                id=a.id,
                event_id=a.event_id,
                project_id=a.project_id,
                project_title=p.title if p else "Unknown",
                permanent_project_id=p.permanent_project_id if p else None,
                institution_name=p.institution.name if p and p.institution else None,
                award_name=a.award_name,
                award_category=a.award_category,
                rank=a.rank,
                citation=a.citation,
                certificate_issued=a.certificate_issued,
                assigned_by_user_id=a.assigned_by_user_id,
                created_at=a.created_at,
            )
        )
    return results


# -------------------------------------------------------------
# 7. Event Results & Authorized Publication (FRS §11.2, REQ-032)
# -------------------------------------------------------------
@router.post("/events/{event_id}/calculate-rankings")
def calculate_event_rankings(
    event_id: int,
    db: Session = Depends(get_db),
    current_user: User = Depends(get_current_active_user),
):
    if current_user.role not in [
        RoleEnum.SUPER_ADMIN.value,
        RoleEnum.STATE_DIRECTOR.value,
        RoleEnum.ADMIN.value,
    ]:
        raise HTTPException(status_code=403, detail="Unauthorized to trigger ranking calculations.")
    results = EvaluationService.calculate_event_rankings(db, event_id)
    return {"status": "SUCCESS", "event_id": event_id, "processed_projects_count": len(results)}


@router.post("/events/{event_id}/publish")
def publish_event_results(
    event_id: int,
    request: Request,
    db: Session = Depends(get_db),
    current_user: User = Depends(get_current_active_user),
):
    event = EvaluationService.publish_event_results(
        db, event_id, current_user, request.client.host if request.client else None
    )
    return {
        "status": "SUCCESS",
        "event_id": event.id,
        "is_results_published": event.is_results_published,
        "results_published_at": event.results_published_at.isoformat() if event.results_published_at else None,
    }


@router.get("/events/{event_id}/results", response_model=EventResultsResponse)
def get_event_results(
    event_id: int,
    db: Session = Depends(get_db),
    current_user: Optional[User] = Depends(get_optional_current_user),
):
    return EvaluationService.get_event_results(db, event_id, current_user)
