import os
from datetime import datetime, timezone, timedelta
from typing import List, Optional, Tuple, Dict, Any
from sqlalchemy.orm import Session
from fastapi import HTTPException, status

from app.core.security import RoleEnum
from app.core.audit import log_audit_event
from app.models.event import Event, EventRegistration, EventTypeEnum
from app.models.evaluation import (
    JuryAssignment,
    JuryEvaluation,
    CriterionScore,
    ScoreCorrection,
    ScoreCorrectionRequest,
    EventAward,
    JuryZone,
)
from app.models.project import Project, LifecycleStatusEnum
from app.models.user import User
from app.models.edition import Edition
from app.services.notification_service import NotificationService
from app.schemas.master import (
    JuryAssignmentCreate,
    JuryAssignmentBulkCreate,
    JuryAssignmentResponse,
    JuryZoneCreate,
    JuryZoneResponse,
    CriterionScoreInput,
    JuryEvaluationSave,
    CriterionScoreResponse,
    JuryEvaluationResponse,
    ScoreCorrectionRequestCreate,
    ScoreCorrectionRequestResponse,
    ScoreCorrectionCreate,
    ScoreCorrectionResponse,
    StateQualificationConfig,
    StateQualificationResultItem,
    StateRegistrationEligibility,
    EventRankingItem,
    EventResultsResponse,
    EventAwardCreate,
    EventAwardResponse,
    EventRegistrationCreate,
)

IST = timezone(timedelta(hours=5, minutes=30), name="IST")

OFFICIAL_RUBRIC = [
    {"index": 1, "name": "Problem / Need Relevance", "max_score": 30.0},
    {"index": 2, "name": "Innovation / Novelty", "max_score": 20.0},
    {"index": 3, "name": "Technical Merit", "max_score": 15.0},
    {"index": 4, "name": "Prototype Functionality", "max_score": 15.0},
    {"index": 5, "name": "Social / Industrial Impact", "max_score": 10.0},
    {"index": 6, "name": "Scalability", "max_score": 10.0},
    {"index": 7, "name": "Sustainability / Cost Effectiveness", "max_score": 5.0},
    {"index": 8, "name": "Presentation & Demonstration", "max_score": 5.0},
]
TOTAL_RAW_MAX = sum(c["max_score"] for c in OFFICIAL_RUBRIC)  # 110.00


class EvaluationService:
    @staticmethod
    def get_ist_now() -> datetime:
        return datetime.now(timezone.utc).astimezone(IST)

    # -----------------------------------------------------------------
    # Jury Zone Allocation & Scoping Protocol (Report v1.2 §7.4, §12.4)
    # -----------------------------------------------------------------
    @staticmethod
    def is_jury_authorized_for_zone(db: Session, jury_user: User, zone_id: int) -> bool:
        """
        Verifies if jury user is authorized to evaluate projects in the given competition zone (Report v1.2 §7.4).
        """
        now = datetime.now(timezone.utc)
        active_mappings = [
            jz for jz in jury_user.jury_zone_mappings
            if jz.expires_at is None or (jz.expires_at.replace(tzinfo=timezone.utc) if jz.expires_at.tzinfo is None else jz.expires_at) > now
        ]
        if active_mappings:
            return any(jz.zone_id == zone_id for jz in active_mappings)
        if jury_user.assigned_zone_id is not None:
            return jury_user.assigned_zone_id == zone_id
        return True

    @staticmethod
    def allocate_jury_to_zone(
        db: Session,
        data: JuryZoneCreate,
        actor_user: User,
        client_ip: Optional[str] = None,
    ) -> JuryZone:
        if actor_user.role not in [RoleEnum.SUPER_ADMIN.value, RoleEnum.ADMIN.value]:
            raise HTTPException(
                status_code=status.HTTP_403_FORBIDDEN,
                detail="Only Super Admin or Admin can allocate Jury Members to zones.",
            )

        jury_user = db.query(User).filter(User.id == data.user_id).first()
        if not jury_user:
            raise HTTPException(status_code=404, detail=f"User ID {data.user_id} not found.")

        if jury_user.role not in [RoleEnum.JURY.value, "JURY", "JURY_MEMBER"]:
            raise HTTPException(
                status_code=400,
                detail=f"User ID {data.user_id} has role '{jury_user.role}', which cannot be mapped as a Jury Member.",
            )

        from app.models.geography import Zone
        zone = db.query(Zone).filter(Zone.id == data.zone_id).first()
        if not zone:
            raise HTTPException(status_code=404, detail=f"Zone ID {data.zone_id} not found.")

        existing = (
            db.query(JuryZone)
            .filter(JuryZone.user_id == data.user_id, JuryZone.zone_id == data.zone_id)
            .first()
        )
        if existing:
            raise HTTPException(
                status_code=status.HTTP_400_BAD_REQUEST,
                detail=f"User ID {data.user_id} is already allocated to Zone ID {data.zone_id}.",
            )

        mapping = JuryZone(
            user_id=data.user_id,
            zone_id=data.zone_id,
            is_temporary_floating=data.is_temporary_floating,
            authorized_by_admin_id=actor_user.id,
            expires_at=data.expires_at,
        )
        db.add(mapping)
        db.commit()
        db.refresh(mapping)

        log_audit_event(
            db=db,
            user_id=actor_user.id,
            action="JURY_ZONE_ALLOCATED",
            target_table="jury_zones",
            target_record_id=mapping.id,
            before_state=None,
            after_state={
                "user_id": mapping.user_id,
                "zone_id": mapping.zone_id,
                "is_temporary_floating": mapping.is_temporary_floating,
                "reason": getattr(data, "reason", None),
            },
            ip_address=client_ip,
        )

        return mapping

    @staticmethod
    def list_jury_zones(
        db: Session,
        user_id: Optional[int] = None,
        zone_id: Optional[int] = None,
    ) -> List[JuryZone]:
        query = db.query(JuryZone)
        if user_id:
            query = query.filter(JuryZone.user_id == user_id)
        if zone_id:
            query = query.filter(JuryZone.zone_id == zone_id)
        return query.order_by(JuryZone.created_at.desc()).all()

    @staticmethod
    def remove_jury_from_zone(
        db: Session,
        mapping_id: int,
        actor_user: User,
        client_ip: Optional[str] = None,
    ) -> dict:
        if actor_user.role not in [RoleEnum.SUPER_ADMIN.value, RoleEnum.ADMIN.value]:
            raise HTTPException(
                status_code=status.HTTP_403_FORBIDDEN,
                detail="Only Super Admin or Admin can revoke Jury Zone allocations.",
            )

        mapping = db.query(JuryZone).filter(JuryZone.id == mapping_id).first()
        if not mapping:
            raise HTTPException(status_code=404, detail="Jury zone mapping not found.")

        log_audit_event(
            db=db,
            user_id=actor_user.id,
            action="JURY_ZONE_REVOKED",
            target_table="jury_zones",
            target_record_id=mapping.id,
            before_state={"user_id": mapping.user_id, "zone_id": mapping.zone_id},
            after_state=None,
            ip_address=client_ip,
        )

        db.delete(mapping)
        db.commit()
        return {"status": "SUCCESS", "mapping_id": mapping_id}

    # -----------------------------------------------------------------
    # Jury Assignment Workflows
    # -----------------------------------------------------------------
    @staticmethod
    def assign_jury_to_project(
        db: Session,
        data: JuryAssignmentCreate,
        actor_user: User,
        client_ip: Optional[str] = None,
    ) -> JuryAssignment:
        if actor_user.role not in [
            RoleEnum.SUPER_ADMIN.value,
            RoleEnum.STATE_DIRECTOR.value,
            RoleEnum.ADMIN.value,
            RoleEnum.ZONAL_PRINCIPAL.value,
        ]:
            raise HTTPException(
                status_code=status.HTTP_403_FORBIDDEN,
                detail="Only organizers and administrators can assign jury members.",
            )

        event = db.query(Event).filter(Event.id == data.event_id).first()
        if not event:
            raise HTTPException(status_code=404, detail=f"Event ID {data.event_id} not found.")

        if actor_user.role == RoleEnum.ZONAL_PRINCIPAL.value:
            if actor_user.assigned_zone_id and event.zone_id != actor_user.assigned_zone_id:
                raise HTTPException(
                    status_code=status.HTTP_403_FORBIDDEN,
                    detail="Access denied: event is outside your assigned competition zone.",
                )

        jury_user = db.query(User).filter(User.id == data.jury_user_id).first()
        if not jury_user:
            raise HTTPException(status_code=404, detail=f"User ID {data.jury_user_id} not found.")

        project = db.query(Project).filter(Project.id == data.project_id).first()
        if not project:
            raise HTTPException(status_code=404, detail=f"Project ID {data.project_id} not found.")

        # Zonal Boundary Check: Jury Member must be authorized for event's competition zone
        if event.event_type == EventTypeEnum.ZONAL.value and event.zone_id:
            if not EvaluationService.is_jury_authorized_for_zone(db, jury_user, event.zone_id):
                raise HTTPException(
                    status_code=status.HTTP_403_FORBIDDEN,
                    detail="CROSS_ZONE_ASSIGNMENT_PROHIBITED: Jury member is not authorized for this competition zone.",
                )

        # Verify project is registered for this event
        reg = (
            db.query(EventRegistration)
            .filter(
                EventRegistration.event_id == data.event_id,
                EventRegistration.project_id == data.project_id,
            )
            .first()
        )
        if not reg:
            raise HTTPException(
                status_code=400,
                detail=f"Project ID {data.project_id} is not registered for Event ID {data.event_id}.",
            )

        # Check Conflict of Interest (e.g. jury from same institution as project)
        is_conflict = False
        if jury_user.institution_id and project.institution_id:
            if jury_user.institution_id == project.institution_id:
                is_conflict = True

        # Check existing assignment
        existing = (
            db.query(JuryAssignment)
            .filter(
                JuryAssignment.event_id == data.event_id,
                JuryAssignment.jury_user_id == data.jury_user_id,
                JuryAssignment.project_id == data.project_id,
            )
            .first()
        )
        if existing:
            return existing

        assignment = JuryAssignment(
            event_id=data.event_id,
            jury_user_id=data.jury_user_id,
            project_id=data.project_id,
            is_conflict_declared=is_conflict,
        )
        db.add(assignment)
        db.commit()
        db.refresh(assignment)

        # Pre-seed JuryEvaluation template with 8 criteria
        EvaluationService._ensure_evaluation_template(db, assignment, reg)

        log_audit_event(
            db=db,
            user_id=actor_user.id,
            action="JURY_ASSIGNMENT_CREATED",
            target_table="jury_assignments",
            target_record_id=assignment.id,
            before_state=None,
            after_state={
                "event_id": assignment.event_id,
                "jury_user_id": assignment.jury_user_id,
                "project_id": assignment.project_id,
                "is_conflict_declared": assignment.is_conflict_declared,
            },
            ip_address=client_ip,
        )

        # Phase 10 Notification Trigger (Non-blocking): TRIG-07
        NotificationService.dispatch_safely(
            NotificationService.trigger_07_jury_assigned, db, assignment, ""
        )

        return assignment

    @staticmethod
    def bulk_assign_jury(
        db: Session,
        data: JuryAssignmentBulkCreate,
        actor_user: User,
        client_ip: Optional[str] = None,
    ) -> List[JuryAssignment]:
        results = []
        for pid in data.project_ids:
            single_data = JuryAssignmentCreate(
                event_id=data.event_id,
                jury_user_id=data.jury_user_id,
                project_id=pid,
            )
            assign = EvaluationService.assign_jury_to_project(db, single_data, actor_user, client_ip)
            results.append(assign)
        return results

    @staticmethod
    def list_jury_assignments(
        db: Session,
        event_id: Optional[int] = None,
        jury_user_id: Optional[int] = None,
        project_id: Optional[int] = None,
        user: Optional[User] = None,
    ) -> List[JuryAssignment]:
        query = db.query(JuryAssignment)
        if event_id:
            query = query.filter(JuryAssignment.event_id == event_id)
        if jury_user_id:
            query = query.filter(JuryAssignment.jury_user_id == jury_user_id)
        if project_id:
            query = query.filter(JuryAssignment.project_id == project_id)

        # Multi-tenant Scope: Jury member sees ONLY their assigned projects
        if user and user.role in [RoleEnum.JURY.value, "JURY", "JURY_MEMBER"]:
            query = query.filter(JuryAssignment.jury_user_id == user.id)

        return query.order_by(JuryAssignment.assigned_at.desc()).all()

    # -----------------------------------------------------------------
    # Evaluation Scoring Pad Workflows (110-Point Rubric)
    # -----------------------------------------------------------------
    @staticmethod
    def _ensure_evaluation_template(
        db: Session,
        assignment: JuryAssignment,
        reg: EventRegistration,
    ) -> JuryEvaluation:
        eval_record = (
            db.query(JuryEvaluation)
            .filter(JuryEvaluation.jury_assignment_id == assignment.id)
            .first()
        )
        if not eval_record:
            eval_record = JuryEvaluation(
                jury_assignment_id=assignment.id,
                event_registration_id=reg.id,
                is_draft=True,
                is_locked=False,
                total_raw_score=0.0,
            )
            db.add(eval_record)
            db.commit()
            db.refresh(eval_record)

            # Seed 8 criteria
            for item in OFFICIAL_RUBRIC:
                c_score = CriterionScore(
                    jury_evaluation_id=eval_record.id,
                    criterion_index=item["index"],
                    criterion_name=item["name"],
                    score_awarded=0.0,
                    max_score=item["max_score"],
                    remarks=None,
                )
                db.add(c_score)
            db.commit()
            db.refresh(eval_record)

        return eval_record

    @staticmethod
    def get_evaluation_by_assignment(
        db: Session,
        assignment_id: int,
        user: User,
    ) -> JuryEvaluation:
        assignment = db.query(JuryAssignment).filter(JuryAssignment.id == assignment_id).first()
        if not assignment:
            raise HTTPException(status_code=404, detail="Jury assignment not found.")

        if user.role in [RoleEnum.JURY.value, "JURY", "JURY_MEMBER"]:
            if assignment.jury_user_id != user.id:
                raise HTTPException(status_code=403, detail="Access denied to this evaluation.")
            if assignment.is_conflict_declared:
                raise HTTPException(
                    status_code=status.HTTP_403_FORBIDDEN,
                    detail="Conflict of interest declared for this project. Evaluation is prohibited.",
                )
            if assignment.event.event_type == EventTypeEnum.ZONAL.value and assignment.event.zone_id:
                if not EvaluationService.is_jury_authorized_for_zone(db, user, assignment.event.zone_id):
                    raise HTTPException(
                        status_code=status.HTTP_403_FORBIDDEN,
                        detail="CROSS_ZONE_EVALUATION_PROHIBITED: Jury member cannot access evaluations outside authorized competition zone.",
                    )
        elif user.role == RoleEnum.ZONAL_PRINCIPAL.value:
            if user.assigned_zone_id and assignment.event.zone_id != user.assigned_zone_id:
                raise HTTPException(
                    status_code=status.HTTP_403_FORBIDDEN,
                    detail="Access denied: event is outside your assigned competition zone.",
                )
        elif user.role in [RoleEnum.SUPER_ADMIN.value, RoleEnum.ADMIN.value, RoleEnum.STATE_DIRECTOR.value]:
            pass  # Statewide access
        else:
            raise HTTPException(
                status_code=status.HTTP_403_FORBIDDEN,
                detail=f"Role '{user.role}' is not authorized to access jury evaluations.",
            )

        reg = (
            db.query(EventRegistration)
            .filter(
                EventRegistration.event_id == assignment.event_id,
                EventRegistration.project_id == assignment.project_id,
            )
            .first()
        )
        if not reg:
            raise HTTPException(status_code=404, detail="Event registration record not found.")

        return EvaluationService._ensure_evaluation_template(db, assignment, reg)

    @staticmethod
    def save_evaluation_draft(
        db: Session,
        evaluation_id: int,
        data: JuryEvaluationSave,
        user: User,
        client_ip: Optional[str] = None,
    ) -> JuryEvaluation:
        eval_record = db.query(JuryEvaluation).filter(JuryEvaluation.id == evaluation_id).first()
        if not eval_record:
            raise HTTPException(status_code=404, detail="Evaluation record not found.")

        if user.role not in [RoleEnum.JURY.value, "JURY", "JURY_MEMBER"] or eval_record.jury_assignment.jury_user_id != user.id:
            raise HTTPException(status_code=403, detail="You can only save evaluations assigned to you.")

        if eval_record.jury_assignment.is_conflict_declared:
            raise HTTPException(
                status_code=status.HTTP_403_FORBIDDEN,
                detail="Conflict of interest declared for this project. Evaluation is prohibited.",
            )

        event = eval_record.jury_assignment.event
        if event:
            event_ed = event.edition or db.query(Edition).filter(Edition.id == event.edition_id).first()
            if event_ed and not event_ed.is_active:
                raise HTTPException(
                    status_code=status.HTTP_400_BAD_REQUEST,
                    detail="Competition edition is concluded and frozen. Evaluations cannot be modified.",
                )

        if event and event.event_type == EventTypeEnum.ZONAL.value and event.zone_id:
            if not EvaluationService.is_jury_authorized_for_zone(db, user, event.zone_id):
                raise HTTPException(
                    status_code=status.HTTP_403_FORBIDDEN,
                    detail="CROSS_ZONE_EVALUATION_PROHIBITED: Jury member cannot access evaluations outside authorized competition zone.",
                )

        if eval_record.is_locked:
            raise HTTPException(
                status_code=400,
                detail="Evaluation is locked and cannot be modified without an authorized score correction.",
            )

        # Update criterion scores
        score_map = {cs.criterion_index: cs for cs in eval_record.criterion_scores}
        total = 0.0

        for item in data.criterion_scores:
            if item.criterion_index in score_map:
                target_c = score_map[item.criterion_index]
                if item.score_awarded < 0.0 or item.score_awarded > target_c.max_score:
                    raise HTTPException(
                        status_code=400,
                        detail=(
                            f"Score {item.score_awarded} out of bounds for "
                            f"'{target_c.criterion_name}' (0.00 to {target_c.max_score})."
                        ),
                    )
                target_c.score_awarded = round(item.score_awarded, 2)
                target_c.remarks = item.remarks

        total = sum(float(cs.score_awarded) for cs in eval_record.criterion_scores if cs.score_awarded is not None)
        eval_record.total_raw_score = round(total, 2)
        eval_record.overall_remarks = data.overall_remarks
        eval_record.is_draft = True

        db.commit()
        db.refresh(eval_record)

        log_audit_event(
            db=db,
            user_id=user.id,
            action="JURY_EVALUATION_DRAFT_SAVED",
            target_table="jury_evaluations",
            target_record_id=eval_record.id,
            before_state=None,
            after_state={"total_raw_score": float(eval_record.total_raw_score), "is_draft": True},
            ip_address=client_ip,
        )

        return eval_record

    @staticmethod
    def submit_evaluation(
        db: Session,
        evaluation_id: int,
        data: JuryEvaluationSave,
        user: User,
        client_ip: Optional[str] = None,
    ) -> JuryEvaluation:
        eval_record = db.query(JuryEvaluation).filter(JuryEvaluation.id == evaluation_id).first()
        if not eval_record:
            raise HTTPException(status_code=404, detail="Evaluation record not found.")

        if user.role not in [RoleEnum.JURY.value, "JURY", "JURY_MEMBER"] or eval_record.jury_assignment.jury_user_id != user.id:
            raise HTTPException(status_code=403, detail="You can only submit evaluations assigned to you.")

        if eval_record.jury_assignment.is_conflict_declared:
            raise HTTPException(
                status_code=status.HTTP_403_FORBIDDEN,
                detail="Conflict of interest declared for this project. Evaluation is prohibited.",
            )

        event = eval_record.jury_assignment.event
        if event:
            event_ed = event.edition or db.query(Edition).filter(Edition.id == event.edition_id).first()
            if event_ed and not event_ed.is_active:
                raise HTTPException(
                    status_code=status.HTTP_400_BAD_REQUEST,
                    detail="Competition edition is concluded and frozen. Evaluations cannot be submitted.",
                )

        if event and event.event_type == EventTypeEnum.ZONAL.value and event.zone_id:
            if not EvaluationService.is_jury_authorized_for_zone(db, user, event.zone_id):
                raise HTTPException(
                    status_code=status.HTTP_403_FORBIDDEN,
                    detail="CROSS_ZONE_EVALUATION_PROHIBITED: Jury member cannot access evaluations outside authorized competition zone.",
                )

        if eval_record.is_locked:
            raise HTTPException(
                status_code=400,
                detail="Evaluation is already submitted and locked.",
            )

        # Check all 8 criteria are evaluated
        score_map = {cs.criterion_index: cs for cs in eval_record.criterion_scores}
        input_map = {item.criterion_index: item for item in data.criterion_scores}

        for idx in range(1, 9):
            if idx not in input_map and (idx not in score_map or score_map[idx].score_awarded is None):
                raise HTTPException(
                    status_code=400,
                    detail=f"Per FRS §11.1, all 8 criteria must be scored prior to submission (Criterion {idx} missing).",
                )

        for item in data.criterion_scores:
            if item.criterion_index in score_map:
                target_c = score_map[item.criterion_index]
                if item.score_awarded < 0.0 or item.score_awarded > target_c.max_score:
                    raise HTTPException(
                        status_code=400,
                        detail=(
                            f"Score {item.score_awarded} out of bounds for "
                            f"'{target_c.criterion_name}' (0.00 to {target_c.max_score})."
                        ),
                    )
                target_c.score_awarded = round(item.score_awarded, 2)
                target_c.remarks = item.remarks

        total = sum(float(cs.score_awarded) for cs in eval_record.criterion_scores if cs.score_awarded is not None)
        eval_record.total_raw_score = round(total, 2)
        eval_record.overall_remarks = data.overall_remarks
        eval_record.is_draft = False
        eval_record.is_locked = True
        eval_record.submitted_at = datetime.now(timezone.utc)

        # Check quorum on the project
        event_id = eval_record.jury_assignment.event_id
        reg = eval_record.event_registration
        reg.registration_status = "EVALUATED"

        db.commit()
        db.refresh(eval_record)

        log_audit_event(
            db=db,
            user_id=user.id,
            action="JURY_EVALUATION_SUBMITTED",
            target_table="jury_evaluations",
            target_record_id=eval_record.id,
            before_state={"is_locked": False, "is_draft": True},
            after_state={
                "total_raw_score": float(eval_record.total_raw_score),
                "is_locked": True,
                "is_draft": False,
                "submitted_at": eval_record.submitted_at.isoformat(),
            },
            ip_address=client_ip,
        )

        # Automatically recalculate event rankings
        EvaluationService.calculate_event_rankings(db, event_id)

        return eval_record

    # -----------------------------------------------------------------
    # -----------------------------------------------------------------
    # Audited Score Correction Workflow (FRS §11.3, REQ-031, DEC-017)
    # -----------------------------------------------------------------
    @staticmethod
    def create_score_correction_request(
        db: Session,
        data: ScoreCorrectionRequestCreate,
        requester_user: User,
        client_ip: Optional[str] = None,
    ) -> ScoreCorrectionRequest:
        """
        Creates a formal persisted score correction request (DEC-017).
        The requester's identity is derived strictly from authentication to prevent requester-ID spoofing.
        """
        if requester_user.role not in [
            RoleEnum.SUPER_ADMIN.value,
            RoleEnum.ADMIN.value,
            RoleEnum.STATE_DIRECTOR.value,
            RoleEnum.JURY.value,
            "JURY_MEMBER",
        ]:
            raise HTTPException(
                status_code=403,
                detail="Unauthorized: Only Admin, Super Admin, State Director, or Jury can request score corrections.",
            )

        cs = db.query(CriterionScore).filter(CriterionScore.id == data.criterion_score_id).first()
        if not cs:
            raise HTTPException(status_code=404, detail="Criterion score record not found.")

        if not data.reason or len(data.reason.strip()) < 5:
            raise HTTPException(status_code=400, detail="Mandatory justification reason (at least 5 chars) required.")

        if data.new_score < 0.0 or data.new_score > cs.max_score:
            raise HTTPException(
                status_code=400,
                detail=f"Proposed score {data.new_score} out of bounds (0.00 to {cs.max_score}).",
            )

        req = ScoreCorrectionRequest(
            jury_evaluation_id=cs.jury_evaluation_id,
            criterion_score_id=cs.id,
            old_score=float(cs.score_awarded),
            new_score=round(data.new_score, 2),
            reason=data.reason.strip(),
            requested_by_user_id=requester_user.id,
            status="PENDING",
        )
        db.add(req)
        db.commit()
        db.refresh(req)

        log_audit_event(
            db=db,
            user_id=requester_user.id,
            action="SCORE_CORRECTION_REQUESTED",
            target_table="score_correction_requests",
            target_record_id=req.id,
            before_state={"old_score": float(cs.score_awarded)},
            after_state={"new_score": float(req.new_score), "reason": req.reason},
            ip_address=client_ip,
        )
        return req

    @staticmethod
    def reject_score_correction_request(
        db: Session,
        request_id: int,
        rejection_reason: str,
        actor_user: User,
        client_ip: Optional[str] = None,
    ) -> ScoreCorrectionRequest:
        """
        Rejects a persisted score correction request (DEC-017).
        """
        if actor_user.role not in [RoleEnum.SUPER_ADMIN.value, RoleEnum.STATE_DIRECTOR.value]:
            raise HTTPException(
                status_code=403,
                detail="Only Super Admin or State Director can resolve score correction requests.",
            )

        req = db.query(ScoreCorrectionRequest).filter(ScoreCorrectionRequest.id == request_id).first()
        if not req:
            raise HTTPException(status_code=404, detail="Score correction request not found.")

        if req.status != "PENDING":
            raise HTTPException(status_code=400, detail=f"Request is already resolved ({req.status}).")

        if req.requested_by_user_id == actor_user.id:
            raise HTTPException(
                status_code=400,
                detail="Two-person separation enforced: requester must never resolve their own correction request (DEC-017).",
            )

        req.status = "REJECTED"
        req.reviewed_by_user_id = actor_user.id
        req.rejection_reason = rejection_reason.strip() if rejection_reason else "Rejected by reviewing authority"
        req.resolved_at = datetime.now(timezone.utc)
        db.commit()
        db.refresh(req)

        log_audit_event(
            db=db,
            user_id=actor_user.id,
            action="SCORE_CORRECTION_REQUEST_REJECTED",
            target_table="score_correction_requests",
            target_record_id=req.id,
            before_state={"status": "PENDING"},
            after_state={"status": "REJECTED", "rejection_reason": req.rejection_reason},
            ip_address=client_ip,
        )
        return req

    @staticmethod
    def list_score_correction_requests(
        db: Session,
        status: Optional[str] = None,
        jury_evaluation_id: Optional[int] = None,
    ) -> List[ScoreCorrectionRequest]:
        query = db.query(ScoreCorrectionRequest)
        if status:
            query = query.filter(ScoreCorrectionRequest.status == status.upper())
        if jury_evaluation_id:
            query = query.filter(ScoreCorrectionRequest.jury_evaluation_id == jury_evaluation_id)
        return query.order_by(ScoreCorrectionRequest.created_at.desc()).all()

    @staticmethod
    def apply_score_correction(
        db: Session,
        data: ScoreCorrectionCreate,
        actor_user: User,
        client_ip: Optional[str] = None,
    ) -> ScoreCorrection:
        if actor_user.role not in [RoleEnum.SUPER_ADMIN.value, RoleEnum.STATE_DIRECTOR.value]:
            raise HTTPException(
                status_code=403,
                detail="Only Super Admin or State Director can authorize score corrections.",
            )

        persisted_req = None
        if data.request_id:
            persisted_req = db.query(ScoreCorrectionRequest).filter(ScoreCorrectionRequest.id == data.request_id).first()
            if not persisted_req:
                raise HTTPException(status_code=404, detail="Persisted score correction request not found.")
            if persisted_req.status != "PENDING":
                raise HTTPException(status_code=400, detail=f"Correction request is already resolved ({persisted_req.status}).")
            criterion_score_id = persisted_req.criterion_score_id
            new_score_val = float(persisted_req.new_score)
            reason_text = persisted_req.reason
            requester_id = persisted_req.requested_by_user_id
        else:
            if not data.criterion_score_id or data.new_score is None:
                raise HTTPException(status_code=400, detail="criterion_score_id and new_score required when request_id is not provided.")
            criterion_score_id = data.criterion_score_id
            new_score_val = float(data.new_score)
            reason_text = data.reason or "Score correction applied"
            if not data.requested_by_user_id:
                raise HTTPException(
                    status_code=400,
                    detail="Two-person separation enforced: requested_by_user_id is mandatory (DEC-017).",
                )
            req_user = db.query(User).filter(User.id == data.requested_by_user_id).first()
            if not req_user:
                raise HTTPException(status_code=404, detail="Requester user not found.")
            requester_id = req_user.id

        if requester_id == actor_user.id:
            raise HTTPException(
                status_code=400,
                detail="Two-person separation enforced: requester must never approve their own score correction (DEC-017).",
            )

        cs = db.query(CriterionScore).filter(CriterionScore.id == criterion_score_id).first()
        if not cs:
            raise HTTPException(status_code=404, detail="Criterion score record not found.")

        if new_score_val < 0.0 or new_score_val > cs.max_score:
            raise HTTPException(
                status_code=400,
                detail=f"Proposed score {new_score_val} out of bounds (0.00 to {cs.max_score}).",
            )

        old_score = float(cs.score_awarded)
        eval_record = cs.jury_evaluation

        if not persisted_req:
            persisted_req = ScoreCorrectionRequest(
                jury_evaluation_id=eval_record.id,
                criterion_score_id=cs.id,
                old_score=old_score,
                new_score=round(new_score_val, 2),
                reason=reason_text.strip(),
                requested_by_user_id=requester_id,
                status="PENDING",
            )
            db.add(persisted_req)
            db.flush()

        # Mark request approved
        persisted_req.status = "APPROVED"
        persisted_req.reviewed_by_user_id = actor_user.id
        persisted_req.resolved_at = datetime.now(timezone.utc)

        correction = ScoreCorrection(
            jury_evaluation_id=eval_record.id,
            criterion_score_id=cs.id,
            old_score=old_score,
            new_score=round(new_score_val, 2),
            reason=reason_text.strip(),
            requested_by_user_id=requester_id,
            approved_by_user_id=actor_user.id,
        )
        db.add(correction)

        # Apply new score
        cs.score_awarded = round(new_score_val, 2)
        eval_record.total_raw_score = round(
            sum(float(c.score_awarded) for c in eval_record.criterion_scores if c.score_awarded is not None), 2
        )

        db.commit()
        db.refresh(correction)

        log_audit_event(
            db=db,
            user_id=actor_user.id,
            action="SCORE_CORRECTION_APPLIED",
            target_table="score_corrections",
            target_record_id=correction.id,
            before_state={"old_score": old_score},
            after_state={
                "new_score": float(correction.new_score),
                "reason": correction.reason,
                "criterion_index": cs.criterion_index,
                "criterion_name": cs.criterion_name,
            },
            ip_address=client_ip,
        )

        # Automatically recalculate rankings after correction per FRS §11.3
        EvaluationService.calculate_event_rankings(db, eval_record.jury_assignment.event_id)

        return correction

    @staticmethod
    def list_score_corrections(
        db: Session,
        evaluation_id: Optional[int] = None,
        project_id: Optional[int] = None,
    ) -> List[ScoreCorrection]:
        query = db.query(ScoreCorrection)
        if evaluation_id:
            query = query.filter(ScoreCorrection.jury_evaluation_id == evaluation_id)
        if project_id:
            query = query.join(JuryEvaluation).join(JuryAssignment).filter(JuryAssignment.project_id == project_id)
        return query.order_by(ScoreCorrection.corrected_at.desc()).all()

    # -----------------------------------------------------------------
    # Score Aggregation & Tie-Breaking Engine (FRS §11.2, REQ-029, REQ-030)
    # -----------------------------------------------------------------
    @staticmethod
    def calculate_event_rankings(db: Session, event_id: int) -> List[Dict[str, Any]]:
        """
        Calculates aggregate scores and assigns ranks using the FRS §11.2 & DEC-05 tie-breaker:
        1. Arithmetic mean of valid submitted jury totals (out of 110.00).
        2. Ordered by unrounded floating-point mean to prevent misordering.
        3. Tie-breaking cascade:
           - Criterion 1 (Problem / Need Relevance, max 30) avg
           - Criterion 2 (Innovation / Novelty, max 20) avg
           - Criterion 4 (Prototype Functionality, max 15) avg
           - Shared rank for identical scores.
        """
        event = db.query(Event).filter(Event.id == event_id).first()
        if not event:
            raise HTTPException(status_code=404, detail="Event not found.")

        registrations = (
            db.query(EventRegistration)
            .filter(EventRegistration.event_id == event_id)
            .all()
        )

        project_metrics = []

        for reg in registrations:
            # Gather completed, locked evaluations
            evals = [e for e in reg.evaluations if e.is_locked and not e.is_draft]
            eval_count = len(evals)
            quorum_met = eval_count >= event.required_jury_count

            if quorum_met and eval_count > 0:
                raw_totals = [float(e.total_raw_score) for e in evals]
                unrounded_mean = sum(raw_totals) / float(eval_count)
                rounded_aggregate = round(unrounded_mean, 2)

                # Tie-breaker Criterion 1 (Problem Relevance, max 30)
                c1_scores = []
                # Tie-breaker Criterion 2 (Innovation / Novelty, max 20)
                c2_scores = []
                # Tie-breaker Criterion 4 (Prototype Functionality, max 15)
                c4_scores = []

                for e in evals:
                    for cs in e.criterion_scores:
                        if cs.criterion_index == 1:
                            c1_scores.append(float(cs.score_awarded))
                        elif cs.criterion_index == 2:
                            c2_scores.append(float(cs.score_awarded))
                        elif cs.criterion_index == 4:
                            c4_scores.append(float(cs.score_awarded))

                c1_avg = sum(c1_scores) / len(c1_scores) if c1_scores else 0.0
                c2_avg = sum(c2_scores) / len(c2_scores) if c2_scores else 0.0
                c4_avg = sum(c4_scores) / len(c4_scores) if c4_scores else 0.0

                project_metrics.append({
                    "reg": reg,
                    "unrounded": unrounded_mean,
                    "rounded": rounded_aggregate,
                    "c1_avg": c1_avg,
                    "c2_avg": c2_avg,
                    "c4_avg": c4_avg,
                    "eval_count": eval_count,
                    "quorum_met": True,
                })
            else:
                reg.final_aggregate_score = None
                reg.final_unrounded_score = None
                reg.final_rank = None
                project_metrics.append({
                    "reg": reg,
                    "unrounded": -1.0,
                    "rounded": None,
                    "c1_avg": -1.0,
                    "c2_avg": -1.0,
                    "c4_avg": -1.0,
                    "eval_count": eval_count,
                    "quorum_met": False,
                })

        # Sort projects that met quorum by tie-break cascade
        ranked_pool = [pm for pm in project_metrics if pm["quorum_met"]]
        ranked_pool.sort(
            key=lambda x: (x["unrounded"], x["c1_avg"], x["c2_avg"], x["c4_avg"]),
            reverse=True,
        )

        # Assign standard competition ranks (with shared rank on exact ties)
        for idx, item in enumerate(ranked_pool):
            if idx == 0:
                item["rank"] = 1
            else:
                prev = ranked_pool[idx - 1]
                # Compare all 4 tie-break metrics
                if (
                    item["unrounded"] == prev["unrounded"]
                    and item["c1_avg"] == prev["c1_avg"]
                    and item["c2_avg"] == prev["c2_avg"]
                    and item["c4_avg"] == prev["c4_avg"]
                ):
                    item["rank"] = prev["rank"]
                else:
                    item["rank"] = idx + 1

            # Update database record
            reg = item["reg"]
            reg.final_aggregate_score = item["rounded"]
            reg.final_unrounded_score = item["unrounded"]
            reg.final_rank = item["rank"]

        db.commit()
        return project_metrics

    # -----------------------------------------------------------------
    # State Qualification Engine (FRS §12, DEC-06)
    # -----------------------------------------------------------------
    @staticmethod
    def process_state_qualification(
        db: Session,
        config: StateQualificationConfig,
        actor_user: User,
        client_ip: Optional[str] = None,
    ) -> List[StateQualificationResultItem]:
        """
        Selects top-ranked projects from a completed Zonal Event to qualify for State Grand Finale.
        Follows configurable rule without hardcoding:
        - top_k_per_zone: default 2 or configured
        - min_score_threshold: optional cutoff
        """
        if actor_user.role not in [
            RoleEnum.SUPER_ADMIN.value,
            RoleEnum.STATE_DIRECTOR.value,
            RoleEnum.ADMIN.value,
        ]:
            raise HTTPException(status_code=403, detail="Unauthorized to process state qualification.")

        zonal_event = db.query(Event).filter(Event.id == config.zonal_event_id).first()
        if not zonal_event:
            raise HTTPException(status_code=404, detail="Zonal event not found.")

        if zonal_event.event_type != EventTypeEnum.ZONAL.value:
            raise HTTPException(status_code=400, detail="Qualification source must be a Zonal event.")

        # Ensure rankings are freshly calculated
        EvaluationService.calculate_event_rankings(db, zonal_event.id)

        registrations = (
            db.query(EventRegistration)
            .filter(
                EventRegistration.event_id == zonal_event.id,
                EventRegistration.final_rank.isnot(None),
            )
            .order_by(EventRegistration.final_rank.asc())
            .all()
        )

        results = []
        qualified_count = 0
        discipline_counts = {}

        for reg in registrations:
            project = reg.project
            score = float(reg.final_aggregate_score) if reg.final_aggregate_score else 0.0
            rank = reg.final_rank
            discipline = (project.discipline or "General").strip()

            is_qual = False
            reason = ""

            # Check minimum score threshold if set
            if config.min_score_threshold and score < config.min_score_threshold:
                is_qual = False
                reason = f"Score {score:.2f} below minimum threshold {config.min_score_threshold}."
            elif config.by_discipline:
                current_disc_count = discipline_counts.get(discipline, 0)
                if current_disc_count < config.top_k_per_zone:
                    is_qual = True
                    discipline_counts[discipline] = current_disc_count + 1
                    reason = f"Rank {rank} within Top {config.top_k_per_zone} quota for discipline '{discipline}'."
                else:
                    is_qual = False
                    reason = f"Rank {rank} exceeds Top {config.top_k_per_zone} quota for discipline '{discipline}'."
            elif qualified_count < config.top_k_per_zone:
                is_qual = True
                qualified_count += 1
                reason = f"Rank {rank} within Top {config.top_k_per_zone} of Zone."
            else:
                is_qual = False
                reason = f"Rank {rank} exceeds Top {config.top_k_per_zone} quota."

            # Update qualification status
            reg.is_qualified_for_state = is_qual

            # Transition project status if qualified
            if is_qual:
                project.status = LifecycleStatusEnum.SELECTED_FOR_STATE_EVENT.value
                # Phase 10 Notification Trigger (Non-blocking): TRIG-08
                NotificationService.dispatch_safely(
                    NotificationService.trigger_08_state_qualified, db, reg, ""
                )
            elif project.status == LifecycleStatusEnum.SELECTED_FOR_STATE_EVENT.value:
                project.status = LifecycleStatusEnum.REGISTERED_FOR_ZONAL_EVENT.value

            zone_code = zonal_event.zone.code if zonal_event.zone else None
            results.append(
                StateQualificationResultItem(
                    project_id=project.id,
                    permanent_project_id=project.permanent_project_id,
                    project_title=project.title,
                    institution_name=project.institution.name if project.institution else None,
                    zone_code=zone_code,
                    zonal_rank=rank,
                    zonal_score=score,
                    qualified=is_qual,
                    reason=reason,
                )
            )

        db.commit()

        log_audit_event(
            db=db,
            user_id=actor_user.id,
            action="STATE_QUALIFICATION_PROCESSED",
            target_table="events",
            target_record_id=zonal_event.id,
            before_state=None,
            after_state={
                "zonal_event_id": zonal_event.id,
                "top_k_per_zone": config.top_k_per_zone,
                "min_score_threshold": config.min_score_threshold,
                "total_evaluated": len(registrations),
                "qualified_count": qualified_count,
            },
            ip_address=client_ip,
        )

        return results

    # -----------------------------------------------------------------
    # State Event Registration Workflows (FRS §12)
    # -----------------------------------------------------------------
    @staticmethod
    def check_state_registration_eligibility(
        db: Session,
        project_id: int,
        state_event_id: int,
    ) -> StateRegistrationEligibility:
        project = db.query(Project).filter(Project.id == project_id).first()
        if not project:
            return StateRegistrationEligibility(
                is_eligible=False,
                reasons=[f"Project ID {project_id} does not exist."],
                project_id=project_id,
                window_status_message="Project not found",
            )

        state_event = db.query(Event).filter(Event.id == state_event_id).first()
        if not state_event:
            return StateRegistrationEligibility(
                is_eligible=False,
                reasons=[f"State Event ID {state_event_id} does not exist."],
                project_id=project_id,
                window_status_message="Event not found",
            )

        if state_event.event_type != EventTypeEnum.STATE.value:
            return StateRegistrationEligibility(
                is_eligible=False,
                reasons=["Specified event is not a State Grand Finale event."],
                project_id=project_id,
                window_status_message="Invalid event type",
            )

        reasons = []
        ist_now = EvaluationService.get_ist_now()

        # Registration window check in IST
        opens_at = state_event.registration_opens_at
        if opens_at.tzinfo is None:
            opens_at = opens_at.replace(tzinfo=IST)
        else:
            opens_at = opens_at.astimezone(IST)

        closes_at = state_event.registration_closes_at
        if closes_at.tzinfo is None:
            closes_at = closes_at.replace(tzinfo=IST)
        else:
            closes_at = closes_at.astimezone(IST)

        window_open = opens_at <= ist_now <= closes_at
        if ist_now < opens_at:
            window_msg = f"Registration opens on {opens_at.strftime('%Y-%m-%d %H:%M IST')}"
            reasons.append(window_msg)
        elif ist_now > closes_at:
            window_msg = f"Registration closed on {closes_at.strftime('%Y-%m-%d %H:%M IST')}"
            reasons.append(window_msg)
        else:
            window_msg = f"Registration is open until {closes_at.strftime('%Y-%m-%d %H:%M IST')}"

        # Qualification Verification
        # Project must have status SELECTED_FOR_STATE_EVENT or have is_qualified_for_state=True on a zonal registration
        has_zonal_qualification = (
            db.query(EventRegistration)
            .join(Event, EventRegistration.event_id == Event.id)
            .filter(
                EventRegistration.project_id == project_id,
                Event.event_type == EventTypeEnum.ZONAL.value,
                EventRegistration.is_qualified_for_state.is_(True),
            )
            .first()
        )

        if not has_zonal_qualification and project.status != LifecycleStatusEnum.SELECTED_FOR_STATE_EVENT.value:
            reasons.append(
                "Project has not been officially qualified and selected from a Zonal Event."
            )

        # Duplicate check: cannot register twice for same State event
        existing_reg = (
            db.query(EventRegistration)
            .filter(
                EventRegistration.event_id == state_event_id,
                EventRegistration.project_id == project_id,
            )
            .first()
        )
        if existing_reg:
            reasons.append("Project is already registered for this State Grand Finale event.")

        is_eligible = len(reasons) == 0 and window_open

        return StateRegistrationEligibility(
            is_eligible=is_eligible,
            reasons=reasons,
            project_id=project_id,
            state_event_id=state_event.id,
            state_event_name=state_event.name,
            window_open=window_open,
            window_status_message=window_msg,
        )

    @staticmethod
    def register_for_state_event(
        db: Session,
        data: EventRegistrationCreate,
        actor_user: User,
        client_ip: Optional[str] = None,
    ) -> EventRegistration:
        eligibility = EvaluationService.check_state_registration_eligibility(
            db, data.project_id, data.event_id
        )
        if not eligibility.is_eligible:
            raise HTTPException(
                status_code=400,
                detail=f"State registration rejected: {'; '.join(eligibility.reasons)}",
            )

        project = db.query(Project).filter(Project.id == data.project_id).first()

        # Multi-tenant Scope: only Team, Mentor, HoS, or Admin can register
        if actor_user.role in [RoleEnum.STUDENT.value, RoleEnum.FACULTY_MENTOR.value, RoleEnum.HOS.value]:
            if project.institution_id != actor_user.institution_id:
                raise HTTPException(status_code=403, detail="Access denied: project belongs to another institution.")

        # Create separate State EventRegistration record per FRS §12
        state_reg = EventRegistration(
            event_id=data.event_id,
            project_id=data.project_id,
            registered_by_user_id=actor_user.id,
            special_equipment_requirements=data.special_equipment_requirements,
            space_setup_requirements=data.space_setup_requirements,
            declaration_confirmed=data.declaration_confirmed,
            registration_status="REGISTERED_FOR_STATE",
        )
        db.add(state_reg)

        # Transition Project status per FRS §12
        before_status = project.status
        project.status = LifecycleStatusEnum.REGISTERED_FOR_STATE_EVENT.value

        db.commit()
        db.refresh(state_reg)

        log_audit_event(
            db=db,
            user_id=actor_user.id,
            action="STATE_EVENT_REGISTRATION",
            target_table="event_registrations",
            target_record_id=state_reg.id,
            before_state={"status": before_status},
            after_state={
                "id": state_reg.id,
                "event_id": state_reg.event_id,
                "project_id": state_reg.project_id,
                "status": project.status,
            },
            ip_address=client_ip,
        )

        # Phase 10 Notification Trigger (Non-blocking): TRIG-09
        NotificationService.dispatch_safely(
            NotificationService.trigger_09_state_registered, db, state_reg, ""
        )

        return state_reg

    @staticmethod
    def auto_register_state_finalists(
        db: Session,
        zonal_event_id: int,
        state_event_id: int,
        actor_user: User,
        client_ip: Optional[str] = None,
    ) -> List[EventRegistration]:
        """
        Automated State Grand Finale Progression Pipeline (FRS §12.0, FIND-014).
        Batch-promotes and registers all qualified finalists from a completed Zonal Event
        into the State Event, preserving permanent project ID and QR code.
        """
        if actor_user.role not in [
            RoleEnum.SUPER_ADMIN.value,
            RoleEnum.ADMIN.value,
            RoleEnum.STATE_DIRECTOR.value,
        ]:
            raise HTTPException(
                status_code=403,
                detail="Unauthorized: only Super Admin, Admin, or State Director can run the state registration pipeline.",
            )

        zonal_event = db.query(Event).filter(Event.id == zonal_event_id).first()
        if not zonal_event or zonal_event.event_type != EventTypeEnum.ZONAL.value:
            raise HTTPException(status_code=400, detail="Invalid source: zonal_event_id must refer to a Zonal event.")

        state_event = db.query(Event).filter(Event.id == state_event_id).first()
        if not state_event or state_event.event_type != EventTypeEnum.STATE.value:
            raise HTTPException(status_code=400, detail="Invalid target: state_event_id must refer to a State event.")

        qualified_regs = (
            db.query(EventRegistration)
            .filter(
                EventRegistration.event_id == zonal_event_id,
                EventRegistration.is_qualified_for_state.is_(True),
            )
            .all()
        )

        if not qualified_regs:
            raise HTTPException(
                status_code=400,
                detail="No qualified finalists found for this Zonal event. Run state qualification first.",
            )

        created_state_regs = []
        for q_reg in qualified_regs:
            proj = q_reg.project
            # Check duplicate state registration
            existing = (
                db.query(EventRegistration)
                .filter(
                    EventRegistration.event_id == state_event_id,
                    EventRegistration.project_id == proj.id,
                )
                .first()
            )
            if existing:
                continue

            state_reg = EventRegistration(
                event_id=state_event_id,
                project_id=proj.id,
                registered_by_user_id=actor_user.id,
                special_equipment_requirements=q_reg.special_equipment_requirements,
                space_setup_requirements=q_reg.space_setup_requirements,
                declaration_confirmed=True,
                registration_status="REGISTERED_FOR_STATE",
            )
            db.add(state_reg)
            proj.status = LifecycleStatusEnum.REGISTERED_FOR_STATE_EVENT.value
            created_state_regs.append(state_reg)

        db.commit()
        for r in created_state_regs:
            db.refresh(r)

        log_audit_event(
            db=db,
            user_id=actor_user.id,
            action="STATE_FINALISTS_AUTO_PIPELINE_EXECUTED",
            target_table="event_registrations",
            target_record_id=state_event_id,
            before_state={"zonal_event_id": zonal_event_id, "qualified_count": len(qualified_regs)},
            after_state={"registered_count": len(created_state_regs), "state_event_id": state_event_id},
            ip_address=client_ip,
        )

        return created_state_regs

    # -----------------------------------------------------------------
    # State Award Management & Authorized Publication (FRS §11.2, REQ-032)
    # -----------------------------------------------------------------
    @staticmethod
    def assign_award(
        db: Session,
        data: EventAwardCreate,
        actor_user: User,
        client_ip: Optional[str] = None,
    ) -> EventAward:
        if actor_user.role not in [
            RoleEnum.SUPER_ADMIN.value,
            RoleEnum.STATE_DIRECTOR.value,
            RoleEnum.ADMIN.value,
        ]:
            raise HTTPException(status_code=403, detail="Only Admins can assign competition awards.")

        event = db.query(Event).filter(Event.id == data.event_id).first()
        if not event:
            raise HTTPException(status_code=404, detail="Event not found.")

        project = db.query(Project).filter(Project.id == data.project_id).first()
        if not project:
            raise HTTPException(status_code=404, detail="Project not found.")

        reg = (
            db.query(EventRegistration)
            .filter(
                EventRegistration.event_id == data.event_id,
                EventRegistration.project_id == data.project_id,
            )
            .first()
        )
        if not reg:
            raise HTTPException(status_code=400, detail="Project is not registered for this event.")

        existing = (
            db.query(EventAward)
            .filter(
                EventAward.event_id == data.event_id,
                EventAward.project_id == data.project_id,
                EventAward.award_name == data.award_name,
            )
            .first()
        )
        if existing:
            existing.award_category = data.award_category
            existing.rank = data.rank
            existing.citation = data.citation
            db.commit()
            db.refresh(existing)
            return existing

        award = EventAward(
            event_id=data.event_id,
            project_id=data.project_id,
            award_name=data.award_name.strip(),
            award_category=data.award_category.strip() if data.award_category else None,
            rank=data.rank,
            citation=data.citation.strip() if data.citation else None,
            assigned_by_user_id=actor_user.id,
        )
        db.add(award)

        # Update award_title on EventRegistration
        reg.award_title = award.award_name

        db.commit()
        db.refresh(award)

        log_audit_event(
            db=db,
            user_id=actor_user.id,
            action="STATE_AWARD_ASSIGNED",
            target_table="event_awards",
            target_record_id=award.id,
            before_state=None,
            after_state={
                "event_id": award.event_id,
                "project_id": award.project_id,
                "award_name": award.award_name,
                "rank": award.rank,
            },
            ip_address=client_ip,
        )

        return award

    @staticmethod
    def list_awards(
        db: Session,
        event_id: Optional[int] = None,
        project_id: Optional[int] = None,
    ) -> List[EventAward]:
        query = db.query(EventAward)
        if event_id:
            query = query.filter(EventAward.event_id == event_id)
        if project_id:
            query = query.filter(EventAward.project_id == project_id)
        return query.order_by(EventAward.rank.asc(), EventAward.created_at.asc()).all()

    @staticmethod
    def publish_event_results(
        db: Session,
        event_id: int,
        actor_user: User,
        client_ip: Optional[str] = None,
    ) -> Event:
        if actor_user.role not in [RoleEnum.SUPER_ADMIN.value, RoleEnum.ADMIN.value, RoleEnum.STATE_DIRECTOR.value]:
            raise HTTPException(
                status_code=403,
                detail="Only Admin, Super Admin or State Director can publish official competition results.",
            )

        event = db.query(Event).filter(Event.id == event_id).first()
        if not event:
            raise HTTPException(status_code=404, detail="Event not found.")

        # Ensure rankings are freshly calculated before publication
        EvaluationService.calculate_event_rankings(db, event_id)

        event.is_results_published = True
        event.results_published_at = datetime.now(timezone.utc)

        db.commit()
        db.refresh(event)

        log_audit_event(
            db=db,
            user_id=actor_user.id,
            action="RESULTS_PUBLISHED",
            target_table="events",
            target_record_id=event.id,
            before_state={"is_results_published": False},
            after_state={
                "is_results_published": True,
                "results_published_at": event.results_published_at.isoformat(),
            },
            ip_address=client_ip,
        )

        # Phase 10 Notification Trigger (Non-blocking): TRIG-10
        NotificationService.dispatch_safely(
            NotificationService.trigger_10_awards_published, db, event, ""
        )

        return event

    @staticmethod
    def get_event_results(
        db: Session,
        event_id: int,
        user: Optional[User] = None,
    ) -> EventResultsResponse:
        event = db.query(Event).filter(Event.id == event_id).first()
        if not event:
            raise HTTPException(status_code=404, detail="Event not found.")

        # Confidentiality Check: If not published, only Admins / State Directors can view rankings
        is_admin = user and user.role in [
            RoleEnum.SUPER_ADMIN.value,
            RoleEnum.STATE_DIRECTOR.value,
            RoleEnum.ADMIN.value,
        ]
        if not event.is_results_published and not is_admin:
            raise HTTPException(
                status_code=403,
                detail="Official results for this event have not been published yet.",
            )

        registrations = (
            db.query(EventRegistration)
            .filter(EventRegistration.event_id == event_id)
            .order_by(
                EventRegistration.final_rank.asc().nullslast(),
                EventRegistration.final_unrounded_score.desc().nullslast(),
            )
            .all()
        )

        completed_evals = 0
        ranking_items = []

        for reg in registrations:
            evals = [e for e in reg.evaluations if e.is_locked and not e.is_draft]
            completed_evals += len(evals)
            q_met = len(evals) >= event.required_jury_count

            # Tie breaker averages
            c1_scores, c2_scores, c4_scores = [], [], []
            for e in evals:
                for cs in e.criterion_scores:
                    if cs.criterion_index == 1:
                        c1_scores.append(float(cs.score_awarded))
                    elif cs.criterion_index == 2:
                        c2_scores.append(float(cs.score_awarded))
                    elif cs.criterion_index == 4:
                        c4_scores.append(float(cs.score_awarded))

            item = EventRankingItem(
                rank=reg.final_rank,
                project_id=reg.project.id,
                permanent_project_id=reg.project.permanent_project_id,
                project_title=reg.project.title,
                institution_name=reg.project.institution.name if reg.project.institution else None,
                department_name=reg.project.department.name if reg.project.department else None,
                aggregate_score=float(reg.final_aggregate_score) if reg.final_aggregate_score else None,
                unrounded_score=float(reg.final_unrounded_score) if is_admin and reg.final_unrounded_score else None,
                criterion_1_avg=round(sum(c1_scores) / len(c1_scores), 2) if is_admin and c1_scores else None,
                criterion_2_avg=round(sum(c2_scores) / len(c2_scores), 2) if is_admin and c2_scores else None,
                criterion_4_avg=round(sum(c4_scores) / len(c4_scores), 2) if is_admin and c4_scores else None,
                evaluations_count=len(evals),
                quorum_met=q_met,
                award_title=reg.award_title,
                is_qualified_for_state=reg.is_qualified_for_state,
                is_checked_in=reg.is_checked_in,
                stall_number=reg.stall_number,
            )
            ranking_items.append(item)

        return EventResultsResponse(
            event_id=event.id,
            event_name=event.name,
            event_type=event.event_type,
            is_published=event.is_results_published,
            results_published_at=event.results_published_at,
            required_jury_count=event.required_jury_count,
            total_registrations=len(registrations),
            completed_evaluations_count=completed_evals,
            rankings=ranking_items,
        )
