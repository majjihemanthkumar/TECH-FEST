import logging
from datetime import datetime, timezone, timedelta
from typing import List, Optional, Tuple, Dict, Any
from sqlalchemy.orm import Session
from sqlalchemy import func, and_, or_
from fastapi import HTTPException, status

from app.core.security import RoleEnum
from app.core.audit import log_audit_event
from app.models.user import User
from app.models.project import Project, LifecycleStatusEnum, ProjectSubmissionVersion
from app.models.geography import Zone, District, DistrictZoneMapping
from app.models.institution import Institution
from app.models.validator import ValidatorZone, ProjectValidatorAssignment, ProjectValidationHistory
from app.schemas.validator import ValidatorWorkloadItem, ZoneBrief

logger = logging.getLogger("polyfest.validator")


class ValidatorService:

    @staticmethod
    def get_project_zone(project: Project, db: Optional[Session] = None) -> Optional[Zone]:
        """
        Derive the administrative Zone for a given project using edition-scoped DistrictZoneMapping (ADR-02).
        Uses Project.edition_id and Project.district_id (with fallback to project.institution.district_id).
        """
        district_id = project.district_id
        if not district_id and project.institution:
            district_id = project.institution.district_id

        if not district_id or not project.edition_id:
            return None

        session = db
        if session is None:
            from sqlalchemy.orm import object_session
            session = object_session(project)

        if session is None:
            if project.district and hasattr(project.district, "district_zone_mappings"):
                for m in project.district.district_zone_mappings:
                    if m.edition_id == project.edition_id:
                        return m.zone
            return None

        mapping = (
            session.query(DistrictZoneMapping)
            .filter(
                DistrictZoneMapping.edition_id == project.edition_id,
                DistrictZoneMapping.district_id == district_id,
            )
            .first()
        )
        return mapping.zone if mapping else None

    @staticmethod
    def get_eligible_validators_for_zone(db: Session, zone_id: int) -> List[User]:
        """
        Retrieves active Validators assigned to the given Zone.
        Locks rows in PostgreSQL (with_for_update) to serialize concurrent allocations.
        """
        query = (
            db.query(User)
            .join(ValidatorZone, User.id == ValidatorZone.user_id)
            .filter(
                ValidatorZone.zone_id == zone_id,
                User.role == RoleEnum.VALIDATOR.value,
                User.is_active == True,
            )
        )
        try:
            # PostgreSQL row-level locking for concurrency safety
            # (harmless no-op or ignored on SQLite dialects without row-lock support)
            return query.with_for_update().all()
        except Exception:
            # Fallback if dialect does not support SELECT FOR UPDATE
            return query.all()

    @staticmethod
    def get_active_workload_count(db: Session, validator_user_id: int) -> int:
        """
        Calculates the active pending review workload for a Validator.
        Active workload = count of projects where this validator is actively assigned
        and status is PENDING_VALIDATOR_REVIEW.
        """
        return (
            db.query(func.count(Project.id))
            .filter(
                Project.assigned_validator_id == validator_user_id,
                Project.status == LifecycleStatusEnum.PENDING_VALIDATOR_REVIEW.value,
            )
            .scalar() or 0
        )

    @classmethod
    def allocate_validator_for_project(
        cls,
        db: Session,
        project: Project,
        assigned_by_user: Optional[User] = None,
        reassignment_reason: Optional[str] = None,
        base_url: str = "",
    ) -> Tuple[Optional[ProjectValidatorAssignment], str]:
        """
        Concurrency-safe hybrid Validator allocation:
        1. Resolves the project's zone.
        2. Retrieves eligible, active Validators assigned to that zone.
        3. Ranks validators by (active_workload ASC, user.id ASC) for deterministic tie-breaking.
        4. If an eligible validator exists:
           - Deactivates previous assignment if any.
           - Creates new active ProjectValidatorAssignment.
           - Sets project.assigned_validator_id.
           - Sets project.status = PENDING_VALIDATOR_REVIEW.
           - Logs audit event & dispatches notification.
        5. If NO eligible validator is available:
           - Sets project.status = PENDING_VALIDATOR_ASSIGNMENT.
           - Logs allocation failure in audit trail.
           - Dispatches notification to Admins.
        """
        zone = cls.get_project_zone(project)
        if not zone:
            logger.warning(f"Project #{project.id} does not map to a valid Zone.")
            project.status = LifecycleStatusEnum.PENDING_VALIDATOR_ASSIGNMENT.value
            db.flush()
            return None, "NO_ZONE_MAPPING"

        eligible_validators = cls.get_eligible_validators_for_zone(db, zone.id)
        if not eligible_validators:
            logger.warning(f"No active Validators found for Zone '{zone.code}' (Zone ID: {zone.id}).")
            project.status = LifecycleStatusEnum.PENDING_VALIDATOR_ASSIGNMENT.value
            db.flush()

            log_audit_event(
                db=db,
                user_id=assigned_by_user.id if assigned_by_user else None,
                action="VALIDATOR_ALLOCATION_FAILED",
                target_table="projects",
                target_record_id=project.id,
                before_state={"status": project.status},
                after_state={
                    "status": LifecycleStatusEnum.PENDING_VALIDATOR_ASSIGNMENT.value,
                    "zone_code": zone.code,
                    "reason": "NO_ELIGIBLE_VALIDATOR_IN_ZONE",
                },
            )

            # Deferred import to avoid circular dependency
            from app.services.notification_service import NotificationService
            NotificationService.dispatch_safely(
                NotificationService.trigger_validator_allocation_failed, db, project, base_url
            )

            return None, "NO_ELIGIBLE_VALIDATOR"

        # Deterministic sorting: lowest active workload, then user.id ascending
        ranked_validators = []
        for v in eligible_validators:
            workload = cls.get_active_workload_count(db, v.id)
            ranked_validators.append((workload, v.id, v))

        ranked_validators.sort(key=lambda item: (item[0], item[1]))
        selected_workload, selected_id, selected_validator = ranked_validators[0]

        # Deactivate any existing active assignment for this project
        previous_assignment = (
            db.query(ProjectValidatorAssignment)
            .filter(
                ProjectValidatorAssignment.project_id == project.id,
                ProjectValidatorAssignment.is_active == True,
            )
            .first()
        )
        reassigned_from_id = None
        if previous_assignment:
            previous_assignment.is_active = False
            reassigned_from_id = previous_assignment.id

        # Create new active assignment
        now = datetime.now(timezone.utc)
        assignment = ProjectValidatorAssignment(
            project_id=project.id,
            validator_user_id=selected_validator.id,
            assigned_by_user_id=assigned_by_user.id if assigned_by_user else None,
            assigned_at=now,
            is_active=True,
            reassigned_from_id=reassigned_from_id,
            reassignment_reason=reassignment_reason,
            created_at=now,
            updated_at=now,
        )
        db.add(assignment)

        # Update Project record
        project.assigned_validator_id = selected_validator.id
        project.status = LifecycleStatusEnum.PENDING_VALIDATOR_REVIEW.value
        db.flush()

        log_audit_event(
            db=db,
            user_id=assigned_by_user.id if assigned_by_user else None,
            action="VALIDATOR_ALLOCATED",
            target_table="project_validator_assignments",
            target_record_id=assignment.id,
            before_state=None,
            after_state={
                "project_id": project.id,
                "validator_user_id": selected_validator.id,
                "validator_email": selected_validator.email,
                "zone_code": zone.code,
                "allocation_type": "AUTOMATIC" if not assigned_by_user else "MANUAL",
                "reassigned_from_id": reassigned_from_id,
            },
        )

        from app.services.notification_service import NotificationService
        NotificationService.dispatch_safely(
            NotificationService.trigger_validator_assigned, db, assignment, base_url
        )

        return assignment, "SUCCESS"

    @classmethod
    def manual_assign_validator(
        cls,
        db: Session,
        project_id: int,
        validator_user_id: int,
        admin_user: User,
        reason: Optional[str] = None,
        client_ip: Optional[str] = None,
        base_url: str = "",
    ) -> ProjectValidatorAssignment:
        """
        Admin override: manually assigns or reassigns a Validator to a project.
        Enforces:
        - Admin role verification.
        - Selected user is an active VALIDATOR.
        - Selected validator is assigned to the project's zone.
        - Mandatory reason if reassigning from an existing assigned validator.
        - Immutable assignment history preservation.
        """
        if admin_user.role not in [RoleEnum.SUPER_ADMIN.value, RoleEnum.ADMIN.value]:
            raise HTTPException(
                status_code=status.HTTP_403_FORBIDDEN,
                detail="Only Super Admins or Admins can manually assign or reassign Validators.",
            )

        project = db.query(Project).filter(Project.id == project_id).first()
        if not project:
            raise HTTPException(
                status_code=status.HTTP_404_NOT_FOUND,
                detail=f"Project ID #{project_id} not found.",
            )

        validator = db.query(User).filter(User.id == validator_user_id).first()
        if not validator or validator.role != RoleEnum.VALIDATOR.value:
            raise HTTPException(
                status_code=status.HTTP_400_BAD_REQUEST,
                detail="Selected user is not a valid Validator.",
            )
        if not validator.is_active:
            raise HTTPException(
                status_code=status.HTTP_400_BAD_REQUEST,
                detail="Selected Validator account is deactivated.",
            )

        zone = cls.get_project_zone(project)
        if not zone:
            raise HTTPException(
                status_code=status.HTTP_400_BAD_REQUEST,
                detail="Project does not map to a recognized administrative Zone.",
            )

        # Validate zone coverage
        is_mapped_to_zone = (
            db.query(ValidatorZone)
            .filter(
                ValidatorZone.user_id == validator.id,
                ValidatorZone.zone_id == zone.id,
            )
            .first()
        )
        if not is_mapped_to_zone:
            raise HTTPException(
                status_code=status.HTTP_400_BAD_REQUEST,
                detail=f"Validator '{validator.full_name}' is not assigned to project's Zone '{zone.name}' ({zone.code}).",
            )

        # Check existing active assignment
        existing_assignment = (
            db.query(ProjectValidatorAssignment)
            .filter(
                ProjectValidatorAssignment.project_id == project.id,
                ProjectValidatorAssignment.is_active == True,
            )
            .first()
        )

        reassigned_from_id = None
        action_name = "VALIDATOR_MANUALLY_ASSIGNED"
        if existing_assignment:
            if existing_assignment.validator_user_id == validator.id:
                raise HTTPException(
                    status_code=status.HTTP_400_BAD_REQUEST,
                    detail=f"Validator '{validator.full_name}' is already actively assigned to this project.",
                )
            if not reason or not reason.strip():
                raise HTTPException(
                    status_code=status.HTTP_400_BAD_REQUEST,
                    detail="A mandatory reassignment reason must be provided when reassigning a Validator.",
                )
            existing_assignment.is_active = False
            reassigned_from_id = existing_assignment.id
            action_name = "VALIDATOR_REASSIGNED"

        now = datetime.now(timezone.utc)
        assignment = ProjectValidatorAssignment(
            project_id=project.id,
            validator_user_id=validator.id,
            assigned_by_user_id=admin_user.id,
            assigned_at=now,
            is_active=True,
            reassigned_from_id=reassigned_from_id,
            reassignment_reason=reason.strip() if reason else None,
            created_at=now,
            updated_at=now,
        )
        db.add(assignment)

        project.assigned_validator_id = validator.id
        if project.status == LifecycleStatusEnum.PENDING_VALIDATOR_ASSIGNMENT.value:
            project.status = LifecycleStatusEnum.PENDING_VALIDATOR_REVIEW.value

        db.commit()
        db.refresh(assignment)
        db.refresh(project)

        log_audit_event(
            db=db,
            user_id=admin_user.id,
            action=action_name,
            target_table="project_validator_assignments",
            target_record_id=assignment.id,
            before_state={"previous_assignment_id": reassigned_from_id},
            after_state={
                "project_id": project.id,
                "validator_user_id": validator.id,
                "reassignment_reason": reason,
                "status": project.status,
            },
            ip_address=client_ip,
        )

        from app.services.notification_service import NotificationService
        NotificationService.dispatch_safely(
            NotificationService.trigger_validator_assigned, db, assignment, base_url
        )

        return assignment

    @classmethod
    def validator_review(
        cls,
        db: Session,
        project_id: int,
        validator_user: User,
        action: str,
        remarks: Optional[str] = None,
        client_ip: Optional[str] = None,
        base_url: str = "",
    ) -> Project:
        """
        Executes a technical review decision by the assigned Validator.
        Allowed decisions:
        - APPROVE: Moves project to APPROVED_FOR_DEVELOPMENT.
        - RETURN_FOR_CORRECTION: Requires mandatory remarks. Moves project to RETURNED_FOR_CORRECTION,
          stamps returned_by_stage="VALIDATOR", and preserves assignment so resubmissions route to SAME validator.
        - REJECT: Requires mandatory remarks. Moves project to REJECTED_BY_VALIDATOR (terminal state).
        """
        if validator_user.role != RoleEnum.VALIDATOR.value:
            raise HTTPException(
                status_code=status.HTTP_403_FORBIDDEN,
                detail="Only authenticated Validators can submit project validation reviews.",
            )

        project = db.query(Project).filter(Project.id == project_id).first()
        if not project:
            raise HTTPException(
                status_code=status.HTTP_404_NOT_FOUND,
                detail=f"Project ID #{project_id} not found.",
            )

        # Enforce that project has an active assignment and validator has coverage
        active_assignment = (
            db.query(ProjectValidatorAssignment)
            .filter(
                ProjectValidatorAssignment.project_id == project.id,
                ProjectValidatorAssignment.is_active == True,
            )
            .first()
        )
        if not active_assignment:
            raise HTTPException(
                status_code=status.HTTP_403_FORBIDDEN,
                detail="Access denied: this project is not actively assigned for validation.",
            )

        is_assigned = (active_assignment.validator_user_id == validator_user.id)
        proj_zone = cls.get_project_zone(project)
        has_zone = False
        if proj_zone:
            has_zone = (
                db.query(ValidatorZone)
                .filter(ValidatorZone.user_id == validator_user.id, ValidatorZone.zone_id == proj_zone.id)
                .first() is not None
            )

        if not is_assigned and not has_zone and validator_user.role not in [RoleEnum.SUPER_ADMIN.value, RoleEnum.ADMIN.value]:
            raise HTTPException(
                status_code=status.HTTP_403_FORBIDDEN,
                detail="Access denied: you do not have validation coverage for this project's zone.",
            )

        if project.status != LifecycleStatusEnum.PENDING_VALIDATOR_REVIEW.value:
            raise HTTPException(
                status_code=status.HTTP_400_BAD_REQUEST,
                detail=f"Project in status '{project.status}' cannot be reviewed by Validator.",
            )

        now = datetime.now(timezone.utc)

        # Step 3 Review Claim Lock Check: verify no other validator currently holds active lock
        if active_assignment.is_locked_by_other(validator_user.id, now):
            lock_holder = active_assignment.claimed_by_validator
            holder_name = lock_holder.full_name if lock_holder else f"Validator #{active_assignment.claimed_by_validator_id}"
            raise HTTPException(
                status_code=status.HTTP_409_CONFLICT,
                detail=f"Project is currently locked for review by {holder_name} until {active_assignment.lock_expires_at.isoformat()}.",
            )

        # Retrieve current submission version snapshot
        current_version = (
            db.query(ProjectSubmissionVersion)
            .filter(
                ProjectSubmissionVersion.project_id == project.id,
                ProjectSubmissionVersion.is_current == True,
            )
            .first()
        )

        # Calculate review cycle number
        prior_reviews_count = (
            db.query(func.count(ProjectValidationHistory.id))
            .filter(ProjectValidationHistory.project_id == project.id)
            .scalar() or 0
        )
        review_cycle_number = prior_reviews_count + 1

        act = action.strip().upper()

        if act == "APPROVE":
            project.status = LifecycleStatusEnum.APPROVED_FOR_DEVELOPMENT.value
            project.validator_approved_at = now
            project.validator_remarks = remarks.strip() if remarks else None
            project.returned_by_stage = None

            active_assignment.decision = "APPROVE"
            active_assignment.decision_at = now
            active_assignment.remarks = remarks.strip() if remarks else None
            active_assignment.updated_at = now

            action_name = "PROJECT_APPROVED_BY_VALIDATOR"

            # Record immutable validation history ledger entry
            history_entry = ProjectValidationHistory(
                project_id=project.id,
                submission_version_id=current_version.id if current_version else None,
                review_cycle_number=review_cycle_number,
                validator_id=validator_user.id,
                decision=act,
                remarks_text=remarks.strip() if remarks else "Approved for Development",
                decided_at=now,
                client_ip=client_ip,
                created_at=now,
            )
            db.add(history_entry)

            # Release atomic review lock upon decision
            active_assignment.claimed_by_validator_id = None
            active_assignment.claimed_at = None
            active_assignment.lock_expires_at = None

            db.commit()
            db.refresh(project)

            from app.services.notification_service import NotificationService
            NotificationService.dispatch_safely(
                NotificationService.trigger_validator_approved, db, project, base_url
            )

        elif act == "RETURN_FOR_CORRECTION":
            if not remarks or not remarks.strip():
                raise HTTPException(
                    status_code=status.HTTP_400_BAD_REQUEST,
                    detail="Mandatory remarks/reason must be provided when returning a project for correction.",
                )

            project.status = LifecycleStatusEnum.RETURNED_FOR_CORRECTION.value
            project.returned_by_stage = "VALIDATOR"
            project.validator_remarks = remarks.strip()

            active_assignment.decision = "RETURN_FOR_CORRECTION"
            active_assignment.decision_at = now
            active_assignment.remarks = remarks.strip()
            active_assignment.updated_at = now
            # CRITICAL INVARIANT: active_assignment.is_active remains True
            # so that upon HoS resubmission, project stays routed to this same Validator!

            action_name = "PROJECT_RETURNED_BY_VALIDATOR"

            # Record immutable validation history ledger entry
            history_entry = ProjectValidationHistory(
                project_id=project.id,
                submission_version_id=current_version.id if current_version else None,
                review_cycle_number=review_cycle_number,
                validator_id=validator_user.id,
                decision=act,
                remarks_text=remarks.strip(),
                decided_at=now,
                client_ip=client_ip,
                created_at=now,
            )
            db.add(history_entry)

            # Release atomic review lock upon decision
            active_assignment.claimed_by_validator_id = None
            active_assignment.claimed_at = None
            active_assignment.lock_expires_at = None

            db.commit()
            db.refresh(project)

            from app.services.notification_service import NotificationService
            NotificationService.dispatch_safely(
                NotificationService.trigger_validator_returned, db, project, remarks.strip(), base_url
            )

        elif act == "REJECT":
            if not remarks or not remarks.strip():
                raise HTTPException(
                    status_code=status.HTTP_400_BAD_REQUEST,
                    detail="Mandatory rejection reason must be provided when rejecting a project.",
                )

            project.status = LifecycleStatusEnum.REJECTED_BY_VALIDATOR.value
            project.returned_by_stage = "VALIDATOR"
            project.validator_remarks = remarks.strip()

            active_assignment.decision = "REJECT"
            active_assignment.decision_at = now
            active_assignment.remarks = remarks.strip()
            active_assignment.updated_at = now
            # Assignment decision recorded for terminal state

            action_name = "PROJECT_REJECTED_BY_VALIDATOR"

            # Record immutable validation history ledger entry
            history_entry = ProjectValidationHistory(
                project_id=project.id,
                submission_version_id=current_version.id if current_version else None,
                review_cycle_number=review_cycle_number,
                validator_id=validator_user.id,
                decision=act,
                remarks_text=remarks.strip(),
                decided_at=now,
                client_ip=client_ip,
                created_at=now,
            )
            db.add(history_entry)

            # Release atomic review lock upon decision
            active_assignment.claimed_by_validator_id = None
            active_assignment.claimed_at = None
            active_assignment.lock_expires_at = None

            db.commit()
            db.refresh(project)

            from app.services.notification_service import NotificationService
            NotificationService.dispatch_safely(
                NotificationService.trigger_validator_rejected, db, project, remarks.strip(), base_url
            )

        else:
            raise HTTPException(
                status_code=status.HTTP_400_BAD_REQUEST,
                detail=f"Invalid review action '{action}'. Must be APPROVE, RETURN_FOR_CORRECTION, or REJECT.",
            )

        log_audit_event(
            db=db,
            user_id=validator_user.id,
            action=action_name,
            target_table="projects",
            target_record_id=project.id,
            before_state={"status": LifecycleStatusEnum.PENDING_VALIDATOR_REVIEW.value},
            after_state={
                "status": project.status,
                "validator_id": validator_user.id,
                "decision": act,
                "remarks": remarks,
                "review_cycle_number": review_cycle_number,
                "submission_version_id": current_version.id if current_version else None,
            },
            ip_address=client_ip,
        )

        return project

    @staticmethod
    def assign_validator_zones(
        db: Session,
        validator_user_id: int,
        zone_ids: List[int],
        admin_user: User,
    ) -> List[Zone]:
        """
        Assigns a Validator to one or multiple administrative Zones.
        Replaces previous zone mappings and preserves uniqueness.
        """
        if admin_user.role not in [RoleEnum.SUPER_ADMIN.value, RoleEnum.ADMIN.value]:
            raise HTTPException(
                status_code=status.HTTP_403_FORBIDDEN,
                detail="Only Admins can configure Validator zone assignments.",
            )

        validator = db.query(User).filter(User.id == validator_user_id).first()
        if not validator or validator.role != RoleEnum.VALIDATOR.value:
            raise HTTPException(
                status_code=status.HTTP_400_BAD_REQUEST,
                detail="Specified user is not a Validator.",
            )

        # Clear existing mappings
        db.query(ValidatorZone).filter(ValidatorZone.user_id == validator.id).delete()

        # Add new mappings
        assigned_zones = []
        for zid in set(zone_ids):
            zone = db.query(Zone).filter(Zone.id == zid).first()
            if zone:
                vz = ValidatorZone(user_id=validator.id, zone_id=zone.id)
                db.add(vz)
                assigned_zones.append(zone)

        db.commit()
        return assigned_zones

    @staticmethod
    def list_assigned_projects_for_validator(db: Session, validator_user: User) -> List[Project]:
        """
        Lists all projects actively assigned to the given Validator.
        """
        return (
            db.query(Project)
            .join(
                ProjectValidatorAssignment,
                and_(
                    Project.id == ProjectValidatorAssignment.project_id,
                    ProjectValidatorAssignment.validator_user_id == validator_user.id,
                    ProjectValidatorAssignment.is_active == True,
                )
            )
            .filter(Project.status != LifecycleStatusEnum.WITHDRAWN.value)
            .order_by(Project.updated_at.desc())
            .all()
        )

    @classmethod
    def get_admin_workload_overview(cls, db: Session) -> List[ValidatorWorkloadItem]:
        """
        Provides Admin visibility into all Validators, assigned zones, and active workloads.
        """
        validators = db.query(User).filter(User.role == RoleEnum.VALIDATOR.value).all()
        overview = []
        for v in validators:
            zones = (
                db.query(Zone)
                .join(ValidatorZone, Zone.id == ValidatorZone.zone_id)
                .filter(ValidatorZone.user_id == v.id)
                .all()
            )
            active_workload = cls.get_active_workload_count(db, v.id)
            total_reviewed = (
                db.query(func.count(ProjectValidatorAssignment.id))
                .filter(
                    ProjectValidatorAssignment.validator_user_id == v.id,
                    ProjectValidatorAssignment.decision.isnot(None),
                )
                .scalar() or 0
            )

            overview.append(
                ValidatorWorkloadItem(
                    validator_id=v.id,
                    full_name=v.full_name,
                    email=v.email,
                    is_active=v.is_active,
                    assigned_zones=[ZoneBrief(id=z.id, code=z.code, name=z.name) for z in zones],
                    active_workload=active_workload,
                    total_reviewed=total_reviewed,
                )
            )
        return overview

    @staticmethod
    def get_unassigned_projects(db: Session) -> List[Project]:
        """
        Returns all projects currently awaiting Validator assignment.
        """
        return (
            db.query(Project)
            .filter(Project.status == LifecycleStatusEnum.PENDING_VALIDATOR_ASSIGNMENT.value)
            .order_by(Project.created_at.asc())
            .all()
        )

    # -------------------------------------------------------------------------
    # Step 3: Atomic Review Claim Lock Engine
    # -------------------------------------------------------------------------

    @classmethod
    def claim_project_review(
        cls,
        db: Session,
        project_id: int,
        validator_user: User,
        lease_minutes: int = 30,
        client_ip: Optional[str] = None,
    ) -> ProjectValidatorAssignment:
        """
        Acquires an atomic exclusive review claim lock on a project for designated lease duration.
        Raises HTTP 409 Conflict if project is currently locked by another Validator.
        """
        project = db.query(Project).filter(Project.id == project_id).first()
        if not project:
            raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail=f"Project #{project_id} not found.")

        active_assignment = (
            db.query(ProjectValidatorAssignment)
            .filter(
                ProjectValidatorAssignment.project_id == project.id,
                ProjectValidatorAssignment.is_active == True,
            )
            .first()
        )
        if not active_assignment:
            raise HTTPException(
                status_code=status.HTTP_403_FORBIDDEN,
                detail="Access denied: this project is not actively assigned for validation.",
            )

        is_assigned = (active_assignment.validator_user_id == validator_user.id)
        proj_zone = cls.get_project_zone(project)
        has_zone = False
        if proj_zone:
            has_zone = (
                db.query(ValidatorZone)
                .filter(ValidatorZone.user_id == validator_user.id, ValidatorZone.zone_id == proj_zone.id)
                .first() is not None
            )

        if not is_assigned and not has_zone and validator_user.role not in [RoleEnum.SUPER_ADMIN.value, RoleEnum.ADMIN.value]:
            raise HTTPException(
                status_code=status.HTTP_403_FORBIDDEN,
                detail="Access denied: you do not have validation coverage for this project's zone.",
            )

        now = datetime.now(timezone.utc)
        if active_assignment.is_locked_by_other(validator_user.id, now):
            lock_holder = active_assignment.claimed_by_validator
            holder_name = lock_holder.full_name if lock_holder else f"Validator #{active_assignment.claimed_by_validator_id}"
            raise HTTPException(
                status_code=status.HTTP_409_CONFLICT,
                detail=f"Project is currently locked for review by {holder_name} until {active_assignment.lock_expires_at.isoformat()}.",
            )

        active_assignment.claimed_by_validator_id = validator_user.id
        active_assignment.claimed_at = now
        active_assignment.lock_expires_at = now + timedelta(minutes=lease_minutes)
        if active_assignment.validator_user_id != validator_user.id:
            active_assignment.validator_user_id = validator_user.id

        db.commit()
        db.refresh(active_assignment)

        log_audit_event(
            db=db,
            user_id=validator_user.id,
            action="VALIDATOR_REVIEW_CLAIMED",
            target_table="project_validator_assignments",
            target_record_id=active_assignment.id,
            before_state=None,
            after_state={
                "project_id": project.id,
                "claimed_by_validator_id": validator_user.id,
                "claimed_at": now.isoformat(),
                "lock_expires_at": active_assignment.lock_expires_at.isoformat(),
            },
            ip_address=client_ip,
        )
        return active_assignment

    @classmethod
    def release_project_review_lock(
        cls,
        db: Session,
        project_id: int,
        user: User,
        client_ip: Optional[str] = None,
    ) -> bool:
        """
        Releases an active review claim lock.
        Allowed by the claiming Validator, Super Admin, or Admin.
        """
        active_assignment = (
            db.query(ProjectValidatorAssignment)
            .filter(
                ProjectValidatorAssignment.project_id == project_id,
                ProjectValidatorAssignment.is_active == True,
            )
            .first()
        )
        if not active_assignment or not active_assignment.lock_expires_at:
            return True

        now = datetime.now(timezone.utc)
        if active_assignment.is_locked(now):
            if active_assignment.claimed_by_validator_id != user.id and user.role not in [RoleEnum.SUPER_ADMIN.value, RoleEnum.ADMIN.value]:
                raise HTTPException(
                    status_code=status.HTTP_403_FORBIDDEN,
                    detail="Cannot release review lock held by another Validator.",
                )

        active_assignment.claimed_by_validator_id = None
        active_assignment.claimed_at = None
        active_assignment.lock_expires_at = None

        db.commit()
        db.refresh(active_assignment)

        log_audit_event(
            db=db,
            user_id=user.id,
            action="VALIDATOR_REVIEW_LOCK_RELEASED",
            target_table="project_validator_assignments",
            target_record_id=active_assignment.id,
            before_state=None,
            after_state={"project_id": project_id, "status": "RELEASED"},
            ip_address=client_ip,
        )
        return True

    @classmethod
    def renew_project_review_lock(
        cls,
        db: Session,
        project_id: int,
        validator_user: User,
        lease_minutes: int = 30,
        client_ip: Optional[str] = None,
    ) -> ProjectValidatorAssignment:
        """
        Renews an active review claim lock lease.
        """
        active_assignment = (
            db.query(ProjectValidatorAssignment)
            .filter(
                ProjectValidatorAssignment.project_id == project_id,
                ProjectValidatorAssignment.is_active == True,
            )
            .first()
        )
        if not active_assignment:
            raise HTTPException(
                status_code=status.HTTP_404_NOT_FOUND,
                detail="No active validator assignment found for this project.",
            )

        now = datetime.now(timezone.utc)
        if active_assignment.claimed_by_validator_id != validator_user.id:
            raise HTTPException(
                status_code=status.HTTP_403_FORBIDDEN,
                detail="Access denied: you do not hold an active review lock for this project.",
            )

        active_assignment.claimed_at = now
        active_assignment.lock_expires_at = now + timedelta(minutes=lease_minutes)

        db.commit()
        db.refresh(active_assignment)
        return active_assignment

    # -------------------------------------------------------------------------
    # Step 3: Queue Health & SLA Aging Metrics (DEC-023 / FIND-025)
    # -------------------------------------------------------------------------

    @classmethod
    def get_queue_aging_and_sla_metrics(
        cls,
        db: Session,
        zone_id: Optional[int] = None,
    ) -> Dict[str, Any]:
        """
        Calculates queue aging and validation SLA turnaround metrics:
        - Fresh (< 24 hours in queue)
        - Attention (24 - 48 hours in queue)
        - Overdue (> 48 hours in queue - SLA breach per DEC-023)
        - Average turnaround time across historical reviews.
        """
        now = datetime.now(timezone.utc)
        query = (
            db.query(Project)
            .filter(Project.status == LifecycleStatusEnum.PENDING_VALIDATOR_REVIEW.value)
        )
        if zone_id:
            query = (
                query.join(
                    DistrictZoneMapping,
                    (DistrictZoneMapping.edition_id == Project.edition_id)
                    & (DistrictZoneMapping.district_id == Project.district_id),
                )
                .filter(DistrictZoneMapping.zone_id == zone_id)
            )

        pending_projects = query.all()

        fresh_count = 0
        attention_count = 0
        overdue_count = 0
        zone_dist: Dict[str, Dict[str, Any]] = {}

        for p in pending_projects:
            zone = cls.get_project_zone(p)
            z_code = zone.code if zone else "UNKNOWN"
            if z_code not in zone_dist:
                zone_dist[z_code] = {
                    "zone_name": zone.name if zone else "Unknown",
                    "pending": 0,
                    "overdue": 0,
                }
            zone_dist[z_code]["pending"] += 1

            # Determine entry time into review queue (prefer active validator assignment assigned_at)
            active_asgn = next((a for a in p.validator_assignments if a.is_active), None)
            if active_asgn and active_asgn.assigned_at:
                ref_time = active_asgn.assigned_at
            else:
                ref_time = p.submitted_at or p.created_at

            if ref_time.tzinfo is None:
                ref_time = ref_time.replace(tzinfo=timezone.utc)

            age_hours = (now - ref_time).total_seconds() / 3600.0
            if age_hours < 24.0:
                fresh_count += 1
            elif age_hours <= 48.0:
                attention_count += 1
            else:
                overdue_count += 1
                zone_dist[z_code]["overdue"] += 1

        # Historical decisions and turnaround
        histories = db.query(ProjectValidationHistory).all()
        approved_cnt = sum(1 for h in histories if h.decision == "APPROVE")
        returned_cnt = sum(1 for h in histories if h.decision == "RETURN_FOR_CORRECTION")
        rejected_cnt = sum(1 for h in histories if h.decision == "REJECT")

        turnaround_hours_list = []
        for h in histories:
            if h.decided_at and h.submission_version and h.submission_version.submitted_at:
                sub_dt = h.submission_version.submitted_at
                dec_dt = h.decided_at
                if sub_dt.tzinfo is None:
                    sub_dt = sub_dt.replace(tzinfo=timezone.utc)
                if dec_dt.tzinfo is None:
                    dec_dt = dec_dt.replace(tzinfo=timezone.utc)
                diff = (dec_dt - sub_dt).total_seconds() / 3600.0
                if diff >= 0:
                    turnaround_hours_list.append(diff)

        avg_turnaround = (
            round(sum(turnaround_hours_list) / len(turnaround_hours_list), 2)
            if turnaround_hours_list
            else None
        )

        return {
            "total_pending": len(pending_projects),
            "fresh_under_24h": fresh_count,
            "attention_24_to_48h": attention_count,
            "overdue_over_48h": overdue_count,
            "fresh_count": fresh_count,
            "attention_count": attention_count,
            "overdue_count": overdue_count,
            "sla_threshold_hours": 48,
            "avg_turnaround_hours": avg_turnaround,
            "total_approved": approved_cnt,
            "total_returned": returned_cnt,
            "total_rejected": rejected_cnt,
            "zone_distribution": zone_dist,
        }

    # -------------------------------------------------------------------------
    # Step 3: Submission Versions & Validation History Retrieval
    # -------------------------------------------------------------------------

    @classmethod
    def get_project_submission_versions(cls, db: Session, project_id: int) -> List[ProjectSubmissionVersion]:
        """Returns all submission snapshot versions for a project in descending order."""
        return (
            db.query(ProjectSubmissionVersion)
            .filter(ProjectSubmissionVersion.project_id == project_id)
            .order_by(ProjectSubmissionVersion.version_number.desc())
            .all()
        )

    @classmethod
    def get_submission_version_detail(
        cls, db: Session, project_id: int, version_number: int
    ) -> Optional[ProjectSubmissionVersion]:
        """Returns exact submission version snapshot for a project."""
        return (
            db.query(ProjectSubmissionVersion)
            .filter(
                ProjectSubmissionVersion.project_id == project_id,
                ProjectSubmissionVersion.version_number == version_number,
            )
            .first()
        )

    @classmethod
    def get_project_validation_history(cls, db: Session, project_id: int) -> List[ProjectValidationHistory]:
        """Returns complete immutable validation decision history ledger for a project."""
        return (
            db.query(ProjectValidationHistory)
            .filter(ProjectValidationHistory.project_id == project_id)
            .order_by(ProjectValidationHistory.decided_at.desc())
            .all()
        )

