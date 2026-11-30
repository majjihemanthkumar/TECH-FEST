import os
import re
import uuid
import json
from datetime import datetime, timezone
from typing import List, Optional, Tuple
from sqlalchemy.orm import Session
from fastapi import HTTPException, UploadFile, status

from app.core.config import settings
from app.core.security import RoleEnum
from app.core.audit import log_audit_event
from app.models.project import (
    Project,
    StudentMember,
    Mentor,
    ProgressUpdate,
    LifecycleStatusEnum,
    ProjectSubmissionVersion,
)
from app.models.user import User
from app.models.edition import Edition
from app.models.institution import Institution
from app.models.geography import Zone, District, DistrictZoneMapping
from app.models.validator import ProjectValidatorAssignment
from app.models.evaluation import JuryAssignment
from app.schemas.project import (
    ProjectCreate,
    ProjectUpdate,
    PublicProjectResponse,
    ProgressUpdateCreate,
    DashboardMetricsResponse,
)
from app.services.identity_service import IdentityService
from app.services.notification_service import NotificationService


ACTIVE_DEVELOPMENT_STATUSES = [
    LifecycleStatusEnum.APPROVED_FOR_DEVELOPMENT.value,
    LifecycleStatusEnum.UNDER_PROCESS.value,
    LifecycleStatusEnum.PROTOTYPE_IN_PROGRESS.value,
    LifecycleStatusEnum.FUNCTIONAL_PROTOTYPE_BUILT.value,
    LifecycleStatusEnum.READY_FOR_EXHIBITION.value,
    LifecycleStatusEnum.REGISTERED_FOR_ZONAL_EVENT.value,
    LifecycleStatusEnum.SELECTED_FOR_STATE_EVENT.value,
    LifecycleStatusEnum.REGISTERED_FOR_STATE_EVENT.value,
    LifecycleStatusEnum.COMPLETED.value,
]

ALLOWED_ATTACHMENT_EXTENSIONS = {".pdf", ".png", ".jpg", ".jpeg", ".zip", ".docx", ".xlsx"}

# 13-stage Lifecycle transition rules for development
DEVELOPMENT_TRANSITIONS = {
    LifecycleStatusEnum.APPROVED_FOR_DEVELOPMENT.value: [
        LifecycleStatusEnum.UNDER_PROCESS.value,
        LifecycleStatusEnum.PROTOTYPE_IN_PROGRESS.value,
        LifecycleStatusEnum.FUNCTIONAL_PROTOTYPE_BUILT.value,
        LifecycleStatusEnum.WITHDRAWN.value,
    ],
    LifecycleStatusEnum.UNDER_PROCESS.value: [
        LifecycleStatusEnum.PROTOTYPE_IN_PROGRESS.value,
        LifecycleStatusEnum.FUNCTIONAL_PROTOTYPE_BUILT.value,
        LifecycleStatusEnum.READY_FOR_EXHIBITION.value,
        LifecycleStatusEnum.WITHDRAWN.value,
    ],
    LifecycleStatusEnum.PROTOTYPE_IN_PROGRESS.value: [
        LifecycleStatusEnum.FUNCTIONAL_PROTOTYPE_BUILT.value,
        LifecycleStatusEnum.READY_FOR_EXHIBITION.value,
        LifecycleStatusEnum.WITHDRAWN.value,
    ],
    LifecycleStatusEnum.FUNCTIONAL_PROTOTYPE_BUILT.value: [
        LifecycleStatusEnum.READY_FOR_EXHIBITION.value,
        LifecycleStatusEnum.REGISTERED_FOR_ZONAL_EVENT.value,
        LifecycleStatusEnum.WITHDRAWN.value,
    ],
    LifecycleStatusEnum.READY_FOR_EXHIBITION.value: [
        LifecycleStatusEnum.REGISTERED_FOR_ZONAL_EVENT.value,
        LifecycleStatusEnum.WITHDRAWN.value,
    ],
    LifecycleStatusEnum.REGISTERED_FOR_ZONAL_EVENT.value: [
        LifecycleStatusEnum.SELECTED_FOR_STATE_EVENT.value,
        LifecycleStatusEnum.COMPLETED.value,
        LifecycleStatusEnum.WITHDRAWN.value,
    ],
    LifecycleStatusEnum.SELECTED_FOR_STATE_EVENT.value: [
        LifecycleStatusEnum.REGISTERED_FOR_STATE_EVENT.value,
        LifecycleStatusEnum.COMPLETED.value,
        LifecycleStatusEnum.WITHDRAWN.value,
    ],
    LifecycleStatusEnum.REGISTERED_FOR_STATE_EVENT.value: [
        LifecycleStatusEnum.COMPLETED.value,
        LifecycleStatusEnum.WITHDRAWN.value,
    ],
}



class ProjectService:
    # -----------------------------------------------------------------
    # Project Queries & Scoping
    # -----------------------------------------------------------------
    @staticmethod
    def get_project_zone(db: Session, project: Project) -> Optional[Zone]:
        """
        Resolves the competition Zone for a given project using edition-scoped DistrictZoneMapping (ADR-02).
        Uses project.edition_id and project.district_id snapshot.
        Handles missing district_id or unmapped districts explicitly.
        """
        district_id = project.district_id
        if not district_id and project.institution:
            district_id = project.institution.district_id

        if not district_id or not project.edition_id:
            return None

        mapping = (
            db.query(DistrictZoneMapping)
            .filter(
                DistrictZoneMapping.edition_id == project.edition_id,
                DistrictZoneMapping.district_id == district_id,
            )
            .first()
        )
        return mapping.zone if mapping else None

    @staticmethod
    def list_projects_for_user(
        db: Session,
        user: User,
        status_filter: Optional[str] = None,
        search: Optional[str] = None,
    ) -> List[Project]:
        query = db.query(Project)

        # Server-side Scope Enforcement
        if user.role == RoleEnum.HOS.value:
            query = query.filter(
                Project.institution_id == user.institution_id,
                Project.department_id == user.department_id,
            )
        elif user.role == RoleEnum.PRINCIPAL.value:
            query = query.filter(
                Project.institution_id == user.institution_id,
                Project.status != LifecycleStatusEnum.DRAFT.value,
            )
        elif user.role == RoleEnum.ZONAL_PRINCIPAL.value:
            if user.assigned_zone_id:
                # Find all projects allocated to this zone in their edition via DistrictZoneMapping (ADR-02)
                subq = (
                    db.query(Project.id)
                    .join(
                        DistrictZoneMapping,
                        (DistrictZoneMapping.edition_id == Project.edition_id)
                        & (DistrictZoneMapping.district_id == Project.district_id),
                    )
                    .filter(DistrictZoneMapping.zone_id == user.assigned_zone_id)
                    .subquery()
                )
                query = query.filter(
                    Project.id.in_(subq),
                    Project.status != LifecycleStatusEnum.DRAFT.value,
                )
            else:
                return []
        elif user.role == RoleEnum.VALIDATOR.value:
            subq = (
                db.query(ProjectValidatorAssignment.project_id)
                .filter(
                    ProjectValidatorAssignment.validator_user_id == user.id,
                    ProjectValidatorAssignment.is_active == True,
                )
                .subquery()
            )
            query = query.filter(Project.id.in_(subq))
        elif user.role in [RoleEnum.JURY.value, "JURY_MEMBER"]:
            subq = (
                db.query(JuryAssignment.project_id)
                .filter(JuryAssignment.jury_user_id == user.id)
                .subquery()
            )
            query = query.filter(Project.id.in_(subq))
        elif user.role in [RoleEnum.SUPER_ADMIN.value, RoleEnum.ADMIN.value, RoleEnum.STATE_DIRECTOR.value]:
            pass  # Statewide access
        else:
            raise HTTPException(
                status_code=status.HTTP_403_FORBIDDEN,
                detail=f"Role '{user.role}' is not authorized to list projects.",
            )

        if status_filter:
            query = query.filter(Project.status == status_filter.strip())
        if search:
            query = query.filter(
                (Project.title.ilike(f"%{search.strip()}%"))
                | (Project.permanent_project_id.ilike(f"%{search.strip()}%"))
            )

        return query.order_by(Project.created_at.desc()).all()

    @staticmethod
    def get_project_by_id(db: Session, project_id: int, user: User) -> Project:
        project = db.query(Project).filter(Project.id == project_id).first()
        if not project:
            raise HTTPException(
                status_code=status.HTTP_404_NOT_FOUND,
                detail=f"Project ID {project_id} not found.",
            )

        # Server-Side Authorization check
        if user.role == RoleEnum.HOS.value:
            if project.institution_id != user.institution_id or project.department_id != user.department_id:
                raise HTTPException(
                    status_code=status.HTTP_403_FORBIDDEN,
                    detail="Access denied: project does not belong to your department/institution.",
                )
        elif user.role == RoleEnum.PRINCIPAL.value:
            if project.institution_id != user.institution_id:
                raise HTTPException(
                    status_code=status.HTTP_403_FORBIDDEN,
                    detail="Access denied: project does not belong to your institution.",
                )
            if project.status == LifecycleStatusEnum.DRAFT.value:
                raise HTTPException(
                    status_code=status.HTTP_403_FORBIDDEN,
                    detail="Access denied: project proposal is still in draft by HoS and has not been submitted.",
                )
        elif user.role == RoleEnum.ZONAL_PRINCIPAL.value:
            proj_zone = ProjectService.get_project_zone(db, project)
            if not proj_zone or (user.assigned_zone_id and proj_zone.id != user.assigned_zone_id):
                raise HTTPException(
                    status_code=status.HTTP_403_FORBIDDEN,
                    detail="Access denied: project is outside your assigned competition zone.",
                )
            if project.status == LifecycleStatusEnum.DRAFT.value:
                raise HTTPException(
                    status_code=status.HTTP_403_FORBIDDEN,
                    detail="Access denied: project proposal is still in draft by HoS.",
                )
        elif user.role == RoleEnum.VALIDATOR.value:
            assigned = (
                db.query(ProjectValidatorAssignment)
                .filter(
                    ProjectValidatorAssignment.project_id == project.id,
                    ProjectValidatorAssignment.validator_user_id == user.id,
                    ProjectValidatorAssignment.is_active == True,
                )
                .first()
            )
            if not assigned:
                raise HTTPException(
                    status_code=status.HTTP_403_FORBIDDEN,
                    detail="Access denied: project is not actively assigned to this Validator.",
                )
        elif user.role in [RoleEnum.JURY.value, "JURY_MEMBER"]:
            assigned = (
                db.query(JuryAssignment)
                .filter(
                    JuryAssignment.project_id == project.id,
                    JuryAssignment.jury_user_id == user.id,
                )
                .first()
            )
            if not assigned:
                raise HTTPException(
                    status_code=status.HTTP_403_FORBIDDEN,
                    detail="Access denied: project is not assigned to you for jury evaluation.",
                )
        elif user.role in [RoleEnum.SUPER_ADMIN.value, RoleEnum.ADMIN.value, RoleEnum.STATE_DIRECTOR.value]:
            pass  # Global/statewide scope
        else:
            raise HTTPException(
                status_code=status.HTTP_403_FORBIDDEN,
                detail=f"Role '{user.role}' is not authorized to access projects.",
            )

        return project

    # -----------------------------------------------------------------
    # Draft Creation (HoS Only)
    # -----------------------------------------------------------------
    @staticmethod
    def create_draft_project(
        db: Session,
        user: User,
        data: ProjectCreate,
        client_ip: Optional[str] = None,
    ) -> Project:
        if user.role != RoleEnum.HOS.value:
            raise HTTPException(
                status_code=status.HTTP_403_FORBIDDEN,
                detail="Only Head of Section (HoS) can create new project proposals.",
            )
        if not user.institution_id or not user.department_id:
            raise HTTPException(
                status_code=status.HTTP_400_BAD_REQUEST,
                detail="HoS user account lacks assigned institution or department scope.",
            )

        # Load and validate institution & permanent district (ADR-01, ADR-03)
        institution = db.query(Institution).filter(Institution.id == user.institution_id).first()
        if not institution:
            raise HTTPException(
                status_code=status.HTTP_404_NOT_FOUND,
                detail=f"Institution ID {user.institution_id} not found.",
            )
        if not institution.district_id:
            raise HTTPException(
                status_code=status.HTTP_400_BAD_REQUEST,
                detail=f"Institution '{institution.name}' is not assigned to a permanent district.",
            )

        # Ensure competition edition is active, not frozen, and not archived
        edition_id = user.edition_id
        if edition_id:
            edition = db.query(Edition).filter(Edition.id == edition_id).first()
            if edition and not edition.is_active:
                raise HTTPException(
                    status_code=status.HTTP_400_BAD_REQUEST,
                    detail="Competition edition is concluded and frozen. New project proposals cannot be created.",
                )
            if edition and edition.archived_at is not None:
                raise HTTPException(
                    status_code=status.HTTP_400_BAD_REQUEST,
                    detail="Competition edition is archived. New project proposals cannot be created.",
                )

            # Validate that the project edition has an active mapping for that district (ADR-02)
            mapping = (
                db.query(DistrictZoneMapping)
                .filter(
                    DistrictZoneMapping.edition_id == edition_id,
                    DistrictZoneMapping.district_id == institution.district_id,
                )
                .first()
            )
            if not mapping:
                raise HTTPException(
                    status_code=status.HTTP_400_BAD_REQUEST,
                    detail=f"Institution's district (ID: {institution.district_id}) is not allocated to any zone in edition ID {edition_id}.",
                )

        # Team composition validation: strictly 3 to 5 students
        if len(data.students) < 3 or len(data.students) > 5:
            raise HTTPException(
                status_code=status.HTTP_400_BAD_REQUEST,
                detail=f"Team roster must contain between 3 and 5 student members. Provided: {len(data.students)}",
            )

        # Unique roll numbers within the project
        enrollment_nos = [s.enrollment_no.strip().upper() for s in data.students if s.enrollment_no]
        if len(enrollment_nos) != len(set(enrollment_nos)):
            raise HTTPException(
                status_code=status.HTTP_400_BAD_REQUEST,
                detail="Duplicate student roll/enrollment numbers detected within the team roster.",
            )

        project = Project(
            edition_id=user.edition_id,
            institution_id=user.institution_id,
            department_id=user.department_id,
            district_id=institution.district_id,  # Snapshot permanent district at creation time (ADR-03)
            hos_user_id=user.id,
            title=data.title.strip(),
            problem_statement=data.problem_statement.strip(),
            proposed_solution=data.proposed_solution.strip(),
            objectives=data.objectives.strip(),
            abstract=data.abstract.strip(),
            discipline=data.discipline.strip(),
            status=LifecycleStatusEnum.DRAFT.value,
        )
        db.add(project)
        db.flush()

        # Add students with sequence numbers 1..N
        for idx, s in enumerate(data.students, start=1):
            student_entry = StudentMember(
                project_id=project.id,
                full_name=s.full_name.strip(),
                enrollment_no=s.enrollment_no.strip() if s.enrollment_no else None,
                semester=s.semester.strip() if s.semester else None,
                email=s.email.strip().lower() if s.email else None,
                phone=s.phone.strip() if s.phone else None,
                sequence_order=idx,
            )
            db.add(student_entry)

        # Add single mentor
        mentor_entry = Mentor(
            project_id=project.id,
            full_name=data.mentor.full_name.strip(),
            designation=data.mentor.designation.strip() if data.mentor.designation else None,
            department=data.mentor.department.strip() if data.mentor.department else None,
            email=data.mentor.email.strip().lower() if data.mentor.email else None,
            phone=data.mentor.phone.strip() if data.mentor.phone else None,
        )
        db.add(mentor_entry)
        db.commit()
        db.refresh(project)

        log_audit_event(
            db=db,
            user_id=user.id,
            action="PROJECT_CREATED",
            target_table="projects",
            target_record_id=project.id,
            before_state=None,
            after_state={
                "id": project.id,
                "title": project.title,
                "status": project.status,
                "student_count": len(data.students),
                "mentor": data.mentor.full_name,
            },
            ip_address=client_ip,
        )

        return project

    # -----------------------------------------------------------------
    # Draft / Correction Editing
    # -----------------------------------------------------------------
    @staticmethod
    def update_project(
        db: Session,
        project_id: int,
        user: User,
        data: ProjectUpdate,
        client_ip: Optional[str] = None,
    ) -> Project:
        project = ProjectService.get_project_by_id(db, project_id, user)

        # Only HoS owner or Super Admin can edit
        if user.role == RoleEnum.HOS.value and project.hos_user_id != user.id:
            raise HTTPException(
                status_code=status.HTTP_403_FORBIDDEN,
                detail="You can only edit projects you manage.",
            )

        # State check: editable only in DRAFT or RETURNED_FOR_CORRECTION
        allowed_states = [
            LifecycleStatusEnum.DRAFT.value,
            LifecycleStatusEnum.RETURNED_FOR_CORRECTION.value,
        ]
        if project.status not in allowed_states:
            raise HTTPException(
                status_code=status.HTTP_400_BAD_REQUEST,
                detail=f"Project in status '{project.status}' cannot be edited. Edits are restricted to Draft or Returned for Correction.",
            )

        old_state = {"title": project.title, "status": project.status}

        if data.title is not None:
            project.title = data.title.strip()
        if data.problem_statement is not None:
            project.problem_statement = data.problem_statement.strip()
        if data.proposed_solution is not None:
            project.proposed_solution = data.proposed_solution.strip()
        if data.objectives is not None:
            project.objectives = data.objectives.strip()
        if data.abstract is not None:
            project.abstract = data.abstract.strip()
        if data.discipline is not None:
            project.discipline = data.discipline.strip()

        # Update students if provided
        if data.students is not None:
            if len(data.students) < 3 or len(data.students) > 5:
                raise HTTPException(
                    status_code=status.HTTP_400_BAD_REQUEST,
                    detail=f"Team roster must contain between 3 and 5 student members. Provided: {len(data.students)}",
                )
            # Delete existing student members and flush to avoid unique constraint collisions
            db.query(StudentMember).filter(StudentMember.project_id == project.id).delete()
            db.flush()
            db.expire(project, ["students"])
            for idx, s in enumerate(data.students, start=1):
                student_entry = StudentMember(
                    project_id=project.id,
                    full_name=s.full_name.strip(),
                    enrollment_no=s.enrollment_no.strip() if s.enrollment_no else None,
                    semester=s.semester.strip() if s.semester else None,
                    email=s.email.strip().lower() if s.email else None,
                    phone=s.phone.strip() if s.phone else None,
                    sequence_order=idx,
                )
                db.add(student_entry)

        # Update mentor if provided
        if data.mentor is not None:
            if project.mentor:
                project.mentor.full_name = data.mentor.full_name.strip()
                project.mentor.designation = data.mentor.designation.strip() if data.mentor.designation else None
                project.mentor.department = data.mentor.department.strip() if data.mentor.department else None
                project.mentor.email = data.mentor.email.strip().lower() if data.mentor.email else None
                project.mentor.phone = data.mentor.phone.strip() if data.mentor.phone else None
            else:
                mentor_entry = Mentor(
                    project_id=project.id,
                    full_name=data.mentor.full_name.strip(),
                    designation=data.mentor.designation.strip() if data.mentor.designation else None,
                    department=data.mentor.department.strip() if data.mentor.department else None,
                    email=data.mentor.email.strip().lower() if data.mentor.email else None,
                    phone=data.mentor.phone.strip() if data.mentor.phone else None,
                )
                project.mentor = mentor_entry

        project.updated_at = datetime.now(timezone.utc)
        db.commit()
        db.refresh(project)

        log_audit_event(
            db=db,
            user_id=user.id,
            action="PROJECT_UPDATED",
            target_table="projects",
            target_record_id=project.id,
            before_state=old_state,
            after_state={"title": project.title, "status": project.status},
            ip_address=client_ip,
        )

        return project

    # -----------------------------------------------------------------
    # Submission for Principal Review
    # -----------------------------------------------------------------
    @staticmethod
    def submit_project(
        db: Session,
        project_id: int,
        user: User,
        submission_notes: Optional[str] = None,
        client_ip: Optional[str] = None,
        base_url: str = "",
    ) -> Project:
        project = ProjectService.get_project_by_id(db, project_id, user)

        if user.role != RoleEnum.HOS.value:
            raise HTTPException(
                status_code=status.HTTP_403_FORBIDDEN,
                detail="Only the Head of Section can submit project proposals.",
            )

        if project.status not in [LifecycleStatusEnum.DRAFT.value, LifecycleStatusEnum.RETURNED_FOR_CORRECTION.value]:
            raise HTTPException(
                status_code=status.HTTP_400_BAD_REQUEST,
                detail=f"Cannot submit project in status '{project.status}'. Must be Draft or Returned for Correction.",
            )

        # Mandatory field validation
        for field, name in [
            (project.title, "Title"),
            (project.problem_statement, "Problem Statement"),
            (project.proposed_solution, "Proposed Solution"),
            (project.objectives, "Objectives"),
            (project.abstract, "Abstract"),
            (project.discipline, "Discipline"),
        ]:
            if not field or not field.strip():
                raise HTTPException(
                    status_code=status.HTTP_400_BAD_REQUEST,
                    detail=f"Mandatory field '{name}' must not be empty.",
                )

        # Team validation: strictly 3 to 5 students
        students = db.query(StudentMember).filter(StudentMember.project_id == project.id).all()
        if len(students) < 3 or len(students) > 5:
            raise HTTPException(
                status_code=status.HTTP_400_BAD_REQUEST,
                detail=f"Team must consist of between 3 and 5 students. Current roster: {len(students)}.",
            )

        mentor = db.query(Mentor).filter(Mentor.project_id == project.id).first()
        if not mentor:
            raise HTTPException(
                status_code=status.HTTP_400_BAD_REQUEST,
                detail="Project must have a designated faculty mentor.",
            )

        previous_status = project.status
        now = datetime.now(timezone.utc)
        project.submitted_at = now

        # -------------------------------------------------------------
        # Step 3: Capture Immutable Project Submission Version Snapshot
        # -------------------------------------------------------------
        existing_versions = (
            db.query(ProjectSubmissionVersion)
            .filter(ProjectSubmissionVersion.project_id == project.id)
            .order_by(ProjectSubmissionVersion.version_number.asc())
            .all()
        )
        new_version_num = len(existing_versions) + 1
        for old_ver in existing_versions:
            old_ver.is_current = False

        students_snapshot = [
            {
                "full_name": s.full_name,
                "enrollment_no": s.enrollment_no,
                "semester": s.semester,
                "sequence_order": s.sequence_order,
            }
            for s in sorted(students, key=lambda x: x.sequence_order)
        ]
        mentor_snapshot = {
            "full_name": mentor.full_name,
            "designation": mentor.designation,
            "department": mentor.department,
        } if mentor else None

        submission_ver = ProjectSubmissionVersion(
            project_id=project.id,
            version_number=new_version_num,
            submitted_by_user_id=user.id,
            submitted_at=now,
            title=project.title,
            problem_statement=project.problem_statement,
            proposed_solution=project.proposed_solution,
            objectives=project.objectives,
            abstract=project.abstract,
            discipline=project.discipline,
            students_snapshot=json.dumps(students_snapshot),
            mentor_snapshot=json.dumps(mentor_snapshot) if mentor_snapshot else None,
            submission_notes=submission_notes.strip() if submission_notes else None,
            is_current=True,
            created_at=now,
        )
        db.add(submission_ver)

        # Resubmission vs initial submission routing
        if previous_status == LifecycleStatusEnum.RETURNED_FOR_CORRECTION.value:
            # Check who returned the project
            if project.returned_by_stage == "VALIDATOR" and project.assigned_validator_id:
                # Routes directly back to the SAME assigned Validator!
                project.status = LifecycleStatusEnum.PENDING_VALIDATOR_REVIEW.value

                # Reset review lock on active assignment so validator can claim fresh review
                active_assignment = (
                    db.query(ProjectValidatorAssignment)
                    .filter(
                        ProjectValidatorAssignment.project_id == project.id,
                        ProjectValidatorAssignment.is_active == True,
                    )
                    .first()
                )
                if active_assignment:
                    active_assignment.claimed_by_validator_id = None
                    active_assignment.claimed_at = None
                    active_assignment.lock_expires_at = None

                db.commit()
                db.refresh(project)

                from app.services.notification_service import NotificationService
                NotificationService.dispatch_safely(
                    NotificationService.trigger_validator_resubmitted, db, project, base_url
                )
            else:
                # Returned by Principal (or fallback)
                if settings.REQUIRE_PRINCIPAL_APPROVAL:
                    project.status = LifecycleStatusEnum.UNDER_REVIEW.value
                else:
                    from app.services.validator_service import ValidatorService
                    ValidatorService.allocate_validator_for_project(db, project, base_url=base_url)

                db.commit()
                db.refresh(project)

                from app.services.notification_service import NotificationService
                NotificationService.dispatch_safely(
                    NotificationService.trigger_04_proposal_resubmitted, db, project, base_url
                )
        else:
            # Initial submission from DRAFT
            if settings.REQUIRE_PRINCIPAL_APPROVAL:
                project.status = LifecycleStatusEnum.UNDER_REVIEW.value
            else:
                # Direct approval without principal gate: generate ID & allocate validator
                permanent_id = IdentityService.generate_permanent_project_id(db, project)
                qr_url = IdentityService.generate_project_qr_code(permanent_id, base_url)
                project.permanent_project_id = permanent_id
                project.qr_code_url = qr_url

                from app.services.validator_service import ValidatorService
                ValidatorService.allocate_validator_for_project(db, project, base_url=base_url)

            db.commit()
            db.refresh(project)

            from app.services.notification_service import NotificationService
            NotificationService.dispatch_safely(
                NotificationService.trigger_01_proposal_submitted, db, project, base_url
            )

        log_audit_event(
            db=db,
            user_id=user.id,
            action="PROJECT_SUBMITTED",
            target_table="projects",
            target_record_id=project.id,
            before_state=None,
            after_state={
                "id": project.id,
                "status": project.status,
                "permanent_project_id": project.permanent_project_id,
            },
            ip_address=client_ip,
        )

        return project

    # -----------------------------------------------------------------
    # Principal Institutional Approval Gate (Decision DEC-01)
    # -----------------------------------------------------------------
    @staticmethod
    def principal_review(
        db: Session,
        project_id: int,
        principal_user: User,
        action: str,
        remarks: Optional[str] = None,
        client_ip: Optional[str] = None,
        base_url: str = "",
    ) -> Project:
        if principal_user.role != RoleEnum.PRINCIPAL.value:
            raise HTTPException(
                status_code=status.HTTP_403_FORBIDDEN,
                detail="Only the Principal can perform institutional reviews.",
            )

        project = db.query(Project).filter(Project.id == project_id).first()
        if not project:
            raise HTTPException(
                status_code=status.HTTP_404_NOT_FOUND,
                detail=f"Project ID {project_id} not found.",
            )

        # Multi-Tenant Institutional Boundary Enforcement
        if project.institution_id != principal_user.institution_id:
            raise HTTPException(
                status_code=status.HTTP_403_FORBIDDEN,
                detail="Access denied: project belongs to another polytechnic.",
            )

        act = action.strip().upper()
        if act == "REJECT":
            raise HTTPException(
                status_code=status.HTTP_403_FORBIDDEN,
                detail="Principals cannot reject project proposals. Rejection is an exclusive Validator authority under Directives A2 and A3.",
            )

        # Directive A5: Principal Review is strictly view-only when Directive A5 is enforced or decoupled policy is active
        if settings.ENFORCE_DIRECTIVE_A5 or not settings.REQUIRE_PRINCIPAL_APPROVAL:
            raise HTTPException(
                status_code=status.HTTP_403_FORBIDDEN,
                detail="Institutional Principal review is strictly view-only under Directive A5. State-changing review actions are disabled.",
            )

        # Allowed review states
        reviewable_states = [
            LifecycleStatusEnum.UNDER_REVIEW.value,
            LifecycleStatusEnum.SUBMITTED.value,
        ]
        if project.status not in reviewable_states:
            raise HTTPException(
                status_code=status.HTTP_400_BAD_REQUEST,
                detail=f"Project in status '{project.status}' cannot be reviewed by Principal.",
            )

        if act == "APPROVE":
            # Generate official permanent Project ID and QR code (DEC-01 timing preserved)
            if not project.permanent_project_id:
                permanent_id = IdentityService.generate_permanent_project_id(db, project)
                qr_url = IdentityService.generate_project_qr_code(permanent_id, base_url)
                project.permanent_project_id = permanent_id
                project.qr_code_url = qr_url

            project.principal_approved_at = datetime.now(timezone.utc)
            project.principal_remarks = remarks.strip() if remarks else None
            project.returned_by_stage = None

            # CRITICAL GATED WORKFLOW: Principal approval triggers Validator allocation.
            # Development is NOT authorized until Validator approval!
            from app.services.validator_service import ValidatorService
            assignment, alloc_status = ValidatorService.allocate_validator_for_project(
                db=db,
                project=project,
                base_url=base_url,
            )
            # project.status is updated to PENDING_VALIDATOR_REVIEW (or PENDING_VALIDATOR_ASSIGNMENT)

            action_name = "PROJECT_APPROVED_BY_PRINCIPAL"

        elif act == "RETURN_FOR_CORRECTION":
            if not remarks or not remarks.strip():
                raise HTTPException(
                    status_code=status.HTTP_400_BAD_REQUEST,
                    detail="Mandatory remarks/reason must be provided when returning a project for correction.",
                )

            project.status = LifecycleStatusEnum.RETURNED_FOR_CORRECTION.value
            project.returned_by_stage = "PRINCIPAL"
            project.principal_remarks = remarks.strip()
            action_name = "PROJECT_RETURNED_FOR_CORRECTION"

        else:
            raise HTTPException(
                status_code=status.HTTP_400_BAD_REQUEST,
                detail=f"Invalid review action '{action}'. Must be APPROVE or RETURN_FOR_CORRECTION.",
            )

        project.updated_at = datetime.now(timezone.utc)
        db.commit()
        db.refresh(project)

        # Notification Triggers (Non-blocking): TRIG-02 or TRIG-03
        if act == "APPROVE":
            NotificationService.dispatch_safely(
                NotificationService.trigger_02_principal_approved, db, project, base_url
            )
        elif act == "RETURN_FOR_CORRECTION":
            NotificationService.dispatch_safely(
                NotificationService.trigger_03_principal_returned, db, project, remarks or "", base_url
            )

        log_audit_event(
            db=db,
            user_id=principal_user.id,
            action=action_name,
            target_table="projects",
            target_record_id=project.id,
            before_state=None,
            after_state={
                "id": project.id,
                "action": act,
                "status": project.status,
                "permanent_project_id": project.permanent_project_id,
                "remarks": project.principal_remarks,
            },
            ip_address=client_ip,
        )

        return project

    # -----------------------------------------------------------------
    # Public Allowlist Project Verification (Privacy Filter)
    # -----------------------------------------------------------------
    @staticmethod
    def get_public_project(db: Session, permanent_project_id: str) -> PublicProjectResponse:
        project = (
            db.query(Project)
            .filter(Project.permanent_project_id == permanent_project_id.strip())
            .first()
        )
        if not project:
            raise HTTPException(
                status_code=status.HTTP_404_NOT_FOUND,
                detail=f"Project with permanent ID '{permanent_project_id}' not found.",
            )

        # STRICT PRIVACY & PUBLIC SHOWCASE GATE:
        # Never expose QR or public profiles for DRAFT, SUBMITTED, RETURNED_FOR_CORRECTION, or REJECTED projects.
        unapproved_statuses = {
            LifecycleStatusEnum.DRAFT.value,
            LifecycleStatusEnum.SUBMITTED.value,
            LifecycleStatusEnum.UNDER_REVIEW.value,
            LifecycleStatusEnum.RETURNED_FOR_CORRECTION.value,
            LifecycleStatusEnum.PENDING_VALIDATOR_ASSIGNMENT.value,
            LifecycleStatusEnum.PENDING_VALIDATOR_REVIEW.value,
            LifecycleStatusEnum.REJECTED_BY_VALIDATOR.value,
            LifecycleStatusEnum.WITHDRAWN.value,
            "Rejected",
            "Rejected by Principal",
        }
        if project.status in unapproved_statuses:
            raise HTTPException(
                status_code=status.HTTP_404_NOT_FOUND,
                detail="Public showcase profile is only available for officially approved projects.",
            )

        # STRICT PRIVACY INVARIANT:
        # Never expose student/mentor phone numbers, emails, draft notes, or internal remarks.
        student_names = [s.full_name for s in project.students]
        mentor_name = project.mentor.full_name if project.mentor else None
        mentor_desig = project.mentor.designation if project.mentor else None

        zone = ProjectService.get_project_zone(db, project)

        return PublicProjectResponse(
            permanent_project_id=project.permanent_project_id,
            title=project.title,
            abstract=project.abstract,
            discipline=project.discipline,
            status=project.status,
            institution_name=project.institution.name if project.institution else "Andhra Pradesh Polytechnic",
            department_name=project.department.name if project.department else "Engineering",
            zone_name=zone.name if zone else "Statewide",
            qr_code_url=project.qr_code_url,
            prototype_built_milestone=project.prototype_built_milestone,
            student_names=student_names,
            mentor_name=mentor_name,
            mentor_designation=mentor_desig,
        )

    # -----------------------------------------------------------------
    # Progress Tracking & Lifecycle Progression (Phase 6)
    # -----------------------------------------------------------------
    @staticmethod
    def compute_overdue_status(project: Project) -> Tuple[bool, Optional[int], Optional[datetime]]:
        """
        Determines if a project is overdue for weekly progress reporting.
        FRS § 7.2: Active development projects with no update within 7 days (168h) are flagged overdue.
        """
        if project.status not in ACTIVE_DEVELOPMENT_STATUSES:
            return False, None, None

        latest_update = project.progress_updates[0] if project.progress_updates else None

        ref_time = None
        if latest_update:
            ref_time = latest_update.created_at
        elif project.principal_approved_at:
            ref_time = project.principal_approved_at
        else:
            ref_time = project.created_at

        if ref_time.tzinfo is None:
            ref_time = ref_time.replace(tzinfo=timezone.utc)
        now = datetime.now(timezone.utc)

        diff_seconds = (now - ref_time).total_seconds()
        days_since = max(0, int(diff_seconds // 86400))
        is_overdue = days_since >= 7
        last_update_at = latest_update.created_at if latest_update else None

        return is_overdue, days_since, last_update_at

    @staticmethod
    def validate_lifecycle_transition(current_status: str, target_status: str, is_admin: bool = False):
        """
        Validates transition between 13 lifecycle statuses.
        Admins can override; regular users must follow strict progression.
        """
        if current_status == target_status:
            return  # reporting in the same stage is always valid

        if is_admin:
            return  # admin override

        allowed_targets = DEVELOPMENT_TRANSITIONS.get(current_status, [])
        if target_status not in allowed_targets:
            raise HTTPException(
                status_code=status.HTTP_400_BAD_REQUEST,
                detail=f"Invalid lifecycle transition from '{current_status}' to '{target_status}'. Allowed targets: {allowed_targets}",
            )

    @staticmethod
    def submit_progress_update(
        db: Session,
        project_id: int,
        user: User,
        data: ProgressUpdateCreate,
        file: Optional[UploadFile] = None,
        client_ip: Optional[str] = None,
    ) -> ProgressUpdate:
        project = ProjectService.get_project_by_id(db, project_id, user)

        # Role enforcement: only HoS owner or Super Admin
        if user.role == RoleEnum.HOS.value and project.hos_user_id != user.id:
            raise HTTPException(
                status_code=status.HTTP_403_FORBIDDEN,
                detail="You can only submit weekly progress reports for your own department projects.",
            )

        # State check: project must be in active development (Approved for Development or later)
        unallowed_stages = [
            LifecycleStatusEnum.DRAFT.value,
            LifecycleStatusEnum.UNDER_REVIEW.value,
            LifecycleStatusEnum.PENDING_VALIDATOR_ASSIGNMENT.value,
            LifecycleStatusEnum.PENDING_VALIDATOR_REVIEW.value,
            LifecycleStatusEnum.REJECTED_BY_VALIDATOR.value,
            LifecycleStatusEnum.SUBMITTED.value,
            LifecycleStatusEnum.RETURNED_FOR_CORRECTION.value,
            LifecycleStatusEnum.WITHDRAWN.value,
            LifecycleStatusEnum.COMPLETED.value,
        ]
        if project.status in unallowed_stages:
            raise HTTPException(
                status_code=status.HTTP_400_BAD_REQUEST,
                detail=f"Cannot submit progress update for project in '{project.status}' status. Project must be Approved for Development.",
            )

        # Validate lifecycle state transition
        is_admin = user.role in [RoleEnum.SUPER_ADMIN.value, RoleEnum.ADMIN.value]
        ProjectService.validate_lifecycle_transition(project.status, data.status_reported, is_admin=is_admin)

        old_status = project.status
        new_status = data.status_reported

        # Milestone Check: Functional Prototype Built
        milestone_triggered = False
        if data.status_reported == LifecycleStatusEnum.WITHDRAWN.value:
            project.prototype_built_milestone = False
            project.prototype_built_at = None
            for asg in project.validator_assignments:
                asg.is_active = False
        elif data.is_prototype_built or data.status_reported == LifecycleStatusEnum.FUNCTIONAL_PROTOTYPE_BUILT.value:
            if not project.prototype_built_milestone:
                project.prototype_built_milestone = True
                project.prototype_built_at = datetime.now(timezone.utc)
                milestone_triggered = True

            # If project was earlier in development, advance status to Functional Prototype Built
            if project.status in [
                LifecycleStatusEnum.APPROVED_FOR_DEVELOPMENT.value,
                LifecycleStatusEnum.UNDER_PROCESS.value,
                LifecycleStatusEnum.PROTOTYPE_IN_PROGRESS.value,
            ]:
                new_status = LifecycleStatusEnum.FUNCTIONAL_PROTOTYPE_BUILT.value

        # Handle optional private file attachment upload
        attachment_path = None
        if file and file.filename:
            # Validate extension
            _, ext = os.path.splitext(file.filename)
            ext_clean = ext.lower().strip()
            if ext_clean not in ALLOWED_ATTACHMENT_EXTENSIONS:
                raise HTTPException(
                    status_code=status.HTTP_400_BAD_REQUEST,
                    detail=f"Disallowed attachment file type '{ext_clean}'. Allowed: {sorted(list(ALLOWED_ATTACHMENT_EXTENSIONS))}",
                )

            # Read and validate file size
            file_bytes = file.file.read()
            max_bytes = settings.MAX_FILE_SIZE_MB * 1024 * 1024
            if len(file_bytes) > max_bytes:
                raise HTTPException(
                    status_code=status.HTTP_400_BAD_REQUEST,
                    detail=f"Attachment file exceeds maximum limit of {settings.MAX_FILE_SIZE_MB}MB ({len(file_bytes)} bytes).",
                )

            # Store in uploads/private/projects/{project_id}/
            private_dir = os.path.join(os.getcwd(), "uploads", "private", "projects", str(project.id))
            os.makedirs(private_dir, exist_ok=True)

            safe_name = re.sub(r"[^a-zA-Z0-9_\.-]", "_", file.filename)
            unique_filename = f"upd_{uuid.uuid4().hex[:8]}_{safe_name}"
            full_disk_path = os.path.join(private_dir, unique_filename)

            with open(full_disk_path, "wb") as f_out:
                f_out.write(file_bytes)

            attachment_path = f"uploads/private/projects/{project.id}/{unique_filename}"

        # Create progress update record
        update_record = ProgressUpdate(
            project_id=project.id,
            submitted_by_user_id=user.id,
            status_reported=new_status,
            progress_remarks=data.progress_remarks.strip(),
            achievements=data.achievements.strip() if data.achievements else None,
            challenges=data.challenges.strip() if data.challenges else None,
            attachment_path=attachment_path,
            created_at=datetime.now(timezone.utc),
        )
        db.add(update_record)

        # Update project status if changed
        if project.status != new_status:
            project.status = new_status
            log_audit_event(
                db=db,
                user_id=user.id,
                action="PROJECT_STATUS_TRANSITION",
                target_table="projects",
                target_record_id=project.id,
                before_state={"status": old_status},
                after_state={"status": new_status},
                ip_address=client_ip,
            )

        if milestone_triggered:
            log_audit_event(
                db=db,
                user_id=user.id,
                action="MILESTONE_PROTOTYPE_BUILT",
                target_table="projects",
                target_record_id=project.id,
                before_state={"prototype_built_milestone": False},
                after_state={
                    "prototype_built_milestone": True,
                    "prototype_built_at": project.prototype_built_at.isoformat() if project.prototype_built_at else None,
                },
                ip_address=client_ip,
            )

        project.updated_at = datetime.now(timezone.utc)
        db.commit()
        db.refresh(update_record)
        db.refresh(project)

        log_audit_event(
            db=db,
            user_id=user.id,
            action="PROGRESS_UPDATE_SUBMITTED",
            target_table="projects",
            target_record_id=project.id,
            before_state=None,
            after_state={
                "update_id": update_record.id,
                "project_id": project.id,
                "status_reported": update_record.status_reported,
                "has_attachment": bool(update_record.attachment_path),
            },
            ip_address=client_ip,
        )

        return update_record

    @staticmethod
    def get_progress_updates(db: Session, project_id: int, user: User) -> List[ProgressUpdate]:
        project = ProjectService.get_project_by_id(db, project_id, user)
        return (
            db.query(ProgressUpdate)
            .filter(ProgressUpdate.project_id == project.id)
            .order_by(ProgressUpdate.created_at.desc())
            .all()
        )

    @staticmethod
    def get_attachment_file(db: Session, project_id: int, update_id: int, user: User) -> Tuple[str, str]:
        project = ProjectService.get_project_by_id(db, project_id, user)
        update = (
            db.query(ProgressUpdate)
            .filter(
                ProgressUpdate.id == update_id,
                ProgressUpdate.project_id == project.id,
            )
            .first()
        )
        if not update or not update.attachment_path:
            raise HTTPException(
                status_code=status.HTTP_404_NOT_FOUND,
                detail="Attachment not found.",
            )

        disk_path = os.path.join(os.getcwd(), update.attachment_path.replace("/", os.sep))
        if not os.path.exists(disk_path):
            raise HTTPException(
                status_code=status.HTTP_404_NOT_FOUND,
                detail="Attachment file missing from storage.",
            )

        clean_filename = os.path.basename(disk_path)
        if clean_filename.startswith("upd_") and len(clean_filename) > 13:
            clean_filename = clean_filename[13:]

        return disk_path, clean_filename

    @staticmethod
    def get_dashboard_metrics(db: Session, user: User) -> DashboardMetricsResponse:
        projects = ProjectService.list_projects_for_user(db, user)

        total = len(projects)
        draft_count = 0
        under_review_count = 0
        approved_count = 0
        in_dev_count = 0
        prototype_built_count = 0
        ready_exhib_count = 0
        overdue_count = 0

        for p in projects:
            st = p.status
            if st == LifecycleStatusEnum.DRAFT.value:
                draft_count += 1
            elif st in [
                LifecycleStatusEnum.UNDER_REVIEW.value,
                LifecycleStatusEnum.SUBMITTED.value,
                LifecycleStatusEnum.PENDING_VALIDATOR_ASSIGNMENT.value,
                LifecycleStatusEnum.PENDING_VALIDATOR_REVIEW.value,
            ]:
                under_review_count += 1
            elif st == LifecycleStatusEnum.APPROVED_FOR_DEVELOPMENT.value:
                approved_count += 1
            elif st in [LifecycleStatusEnum.UNDER_PROCESS.value, LifecycleStatusEnum.PROTOTYPE_IN_PROGRESS.value]:
                in_dev_count += 1
            elif st == LifecycleStatusEnum.FUNCTIONAL_PROTOTYPE_BUILT.value:
                prototype_built_count += 1
            elif st == LifecycleStatusEnum.READY_FOR_EXHIBITION.value:
                ready_exhib_count += 1

            if (
                p.prototype_built_milestone
                and st != LifecycleStatusEnum.FUNCTIONAL_PROTOTYPE_BUILT.value
                and st not in [
                    LifecycleStatusEnum.WITHDRAWN.value,
                    LifecycleStatusEnum.REJECTED_BY_VALIDATOR.value,
                    LifecycleStatusEnum.DRAFT.value,
                ]
            ):
                prototype_built_count += 1

            if st != LifecycleStatusEnum.WITHDRAWN.value:
                is_overdue, _, _ = ProjectService.compute_overdue_status(p)
                if is_overdue:
                    overdue_count += 1

        scope_type = "STATE"
        scope_name = "Statewide"
        if user.role == RoleEnum.HOS.value and user.department:
            scope_type = "DEPARTMENT"
            scope_name = f"{user.institution.name} — {user.department.name}" if user.institution else user.department.name
        elif user.role == RoleEnum.PRINCIPAL.value and user.institution:
            scope_type = "INSTITUTION"
            scope_name = user.institution.name
        elif user.role == RoleEnum.ZONAL_PRINCIPAL.value and user.assigned_zone:
            scope_type = "ZONE"
            scope_name = user.assigned_zone.name
        elif user.role == RoleEnum.VALIDATOR.value:
            scope_type = "VALIDATOR"
            scope_name = "Assigned Projects"
        elif user.role in [RoleEnum.JURY.value, "JURY_MEMBER"]:
            scope_type = "JURY"
            scope_name = "Assigned Evaluations"

        return DashboardMetricsResponse(
            total_projects=total,
            draft_count=draft_count,
            under_review_count=under_review_count,
            approved_count=approved_count,
            in_development_count=in_dev_count,
            prototype_built_count=prototype_built_count,
            ready_exhibition_count=ready_exhib_count,
            overdue_count=overdue_count,
            user_role=user.role,
            scope_type=scope_type,
            scope_name=scope_name,
        )

    # -----------------------------------------------------------------
    # Step 5: Automated Overdue Progress Reminder Runner (Category D.3, FIND-005, DEC-013)
    # -----------------------------------------------------------------
    @staticmethod
    def dispatch_weekly_progress_overdue_reminders(
        db: Session,
        actor_user: User,
        base_url: str = "",
        client_ip: Optional[str] = None,
    ) -> dict:
        """
        Scans all projects in active development, computes overdue status (>7 days),
        and dispatches automated reminder notifications to HoS faculty (DEC-013).
        """
        if actor_user.role not in [RoleEnum.SUPER_ADMIN.value, RoleEnum.ADMIN.value, RoleEnum.STATE_DIRECTOR.value]:
            raise HTTPException(
                status_code=403,
                detail="Unauthorized: only Super Admin, Admin, or State Director can run overdue reminders.",
            )

        projects = (
            db.query(Project)
            .filter(Project.status.in_(ACTIVE_DEVELOPMENT_STATUSES))
            .all()
        )

        overdue_notified = []
        now_utc = datetime.now(timezone.utc)
        week_key = now_utc.strftime("%Y-W%W")

        for p in projects:
            is_overdue, days_since, _ = ProjectService.compute_overdue_status(p)
            hos = p.hos_user
            if is_overdue and hos and hos.email:
                subject = f"[PolyTechfest] ACTION REQUIRED: Weekly Progress Update Overdue for {p.permanent_project_id or f'PRJ-{p.id}'}"
                body = (
                    f"Dear {hos.full_name},\n\n"
                    f"Your project '{p.title}' ({p.permanent_project_id or f'PRJ-{p.id}'}) has had no progress update for {days_since} days, "
                    f"exceeding the 7-day reporting cadence required by Poly Techfest regulations.\n\n"
                    f"Please submit a progress log or milestone status promptly to maintain active competition standing.\n\n"
                    f"PolyTechfest 2026-27 Monitoring Directorate"
                )
                ref_id = f"project:{p.id}:overdue:{week_key}"
                NotificationService.create_and_send_notification(
                    db=db,
                    event_trigger="TRIG-04",
                    recipient_email=hos.email,
                    recipient_phone=None,
                    recipient_name=hos.full_name,
                    recipient_user_id=hos.id,
                    subject=subject,
                    body=body,
                    reference_id=ref_id,
                    edition_id=p.edition_id,
                    channel="EMAIL",
                )
                overdue_notified.append({
                    "project_id": p.id,
                    "permanent_project_id": p.permanent_project_id,
                    "title": p.title,
                    "days_since_last_update": days_since,
                    "hos_email": hos.email,
                })

        log_audit_event(
            db=db,
            user_id=actor_user.id,
            action="OVERDUE_PROGRESS_REMINDERS_DISPATCHED",
            target_table="projects",
            target_record_id=actor_user.id,
            before_state={"total_active_projects": len(projects)},
            after_state={"overdue_notified_count": len(overdue_notified)},
            ip_address=client_ip,
        )

        return {
            "total_active_scanned": len(projects),
            "overdue_reminded_count": len(overdue_notified),
            "reminded_projects": overdue_notified,
        }

    # -----------------------------------------------------------------
    # Step 5: Duplicate Project Detection Screening (FIND-020, DEC-021)
    # -----------------------------------------------------------------
    # Step 5: Duplicate Project Detection Screening Engine (FIND-020, DEC-021)
    # -----------------------------------------------------------------
    @staticmethod
    def detect_duplicate_projects(
        db: Session,
        project_id: int,
        similarity_threshold: float = 0.5,
    ) -> dict:
        """
        Screening engine checking student USN/enrollment_no collisions and title similarity against
        other projects in the same edition without automatic deletion (DEC-021).
        """
        target = db.query(Project).filter(Project.id == project_id).first()
        if not target:
            raise HTTPException(status_code=404, detail="Target project not found.")

        target_usns = {
            m.enrollment_no.strip().upper(): m.full_name
            for m in (target.students or [])
            if m.enrollment_no
        }

        # Check USN collisions across all other projects in same edition
        student_collisions = []
        other_members = (
            db.query(StudentMember)
            .join(Project, StudentMember.project_id == Project.id)
            .filter(
                Project.edition_id == target.edition_id,
                Project.id != target.id,
                Project.status != LifecycleStatusEnum.DRAFT.value,
            )
            .all()
        )
        for om in other_members:
            if om.enrollment_no and om.enrollment_no.strip().upper() in target_usns:
                student_collisions.append({
                    "conflicting_project_id": om.project_id,
                    "conflicting_project_title": om.project.title if om.project else None,
                    "conflicting_permanent_project_id": om.project.permanent_project_id if om.project else None,
                    "roll_number": om.enrollment_no.strip().upper(),
                    "enrollment_no": om.enrollment_no.strip().upper(),
                    "student_name": om.full_name,
                    "full_name": om.full_name,
                })

        # Token Jaccard similarity on project title
        target_tokens = set(re.findall(r"\w+", target.title.lower()))
        title_similarities = []

        other_projects = (
            db.query(Project)
            .filter(
                Project.edition_id == target.edition_id,
                Project.id != target.id,
                Project.status != LifecycleStatusEnum.DRAFT.value,
            )
            .all()
        )
        for op in other_projects:
            op_tokens = set(re.findall(r"\w+", op.title.lower()))
            if target_tokens and op_tokens:
                intersection = len(target_tokens & op_tokens)
                union = len(target_tokens | op_tokens)
                sim = round(intersection / union, 2)
                if sim >= similarity_threshold:
                    title_similarities.append({
                        "conflicting_project_id": op.id,
                        "conflicting_project_title": op.title,
                        "conflicting_permanent_project_id": op.permanent_project_id,
                        "similarity_score": sim,
                    })

        has_flag = len(student_collisions) > 0 or len(title_similarities) > 0
        return {
            "project_id": target.id,
            "project_title": target.title,
            "has_potential_duplicate": has_flag,
            "student_collisions": student_collisions,
            "title_similarities": title_similarities,
        }

    # -----------------------------------------------------------------
    # Step 5: Team Member Substitution Amendment Workflow (FIND-017, DEC-012)
    # -----------------------------------------------------------------
    @staticmethod
    def substitute_student_member(
        db: Session,
        project_id: int,
        old_student_id: int,
        new_name: str,
        new_roll_number: Optional[str],
        new_email: Optional[str],
        new_phone: Optional[str],
        new_semester: Optional[str],
        reason: str,
        actor_user: User,
        client_ip: Optional[str] = None,
    ) -> StudentMember:
        """
        Audited student member substitution workflow requiring formal justification (DEC-012).
        Preserves original membership audit trail in AuditLog.
        """
        if not reason or len(reason.strip()) < 5:
            raise HTTPException(
                status_code=400,
                detail="Mandatory justification reason (at least 5 characters) required for member substitution.",
            )

        project = db.query(Project).filter(Project.id == project_id).first()
        if not project:
            raise HTTPException(status_code=404, detail="Project not found.")

        # Permission gate: HoS of same institution, Admin, or Super Admin
        if actor_user.role == RoleEnum.HOS.value:
            if project.institution_id != actor_user.institution_id:
                raise HTTPException(status_code=403, detail="HoS cannot substitute members on other institutions' projects.")
        elif actor_user.role != RoleEnum.SUPER_ADMIN.value:
            raise HTTPException(status_code=403, detail="Unauthorized to perform student substitution.")

        member = (
            db.query(StudentMember)
            .filter(StudentMember.id == old_student_id, StudentMember.project_id == project.id)
            .first()
        )
        if not member:
            raise HTTPException(status_code=404, detail="Existing student member record not found on this project.")

        norm_roll = new_roll_number.strip().upper() if new_roll_number else None
        if norm_roll:
            existing_duplicate = (
                db.query(StudentMember)
                .filter(
                    StudentMember.project_id == project.id,
                    StudentMember.id != old_student_id,
                    StudentMember.enrollment_no == norm_roll,
                )
                .first()
            )
            if existing_duplicate:
                raise HTTPException(
                    status_code=400,
                    detail=f"Roll number {new_roll_number} already belongs to another member on this team.",
                )

        old_state = {
            "student_id": member.id,
            "full_name": member.full_name,
            "enrollment_no": member.enrollment_no,
            "email": member.email,
            "phone": member.phone,
            "semester": member.semester,
        }

        # Apply update
        member.full_name = new_name.strip()
        if norm_roll:
            member.enrollment_no = norm_roll
        if new_email:
            member.email = new_email.strip().lower()
        if new_phone:
            member.phone = new_phone.strip()
        if new_semester is not None:
            member.semester = str(new_semester)

        db.commit()
        db.refresh(member)

        log_audit_event(
            db=db,
            user_id=actor_user.id,
            action="STUDENT_MEMBER_SUBSTITUTED",
            target_table="student_members",
            target_record_id=member.id,
            before_state=old_state,
            after_state={
                "student_id": member.id,
                "full_name": member.full_name,
                "enrollment_no": member.enrollment_no,
                "email": member.email,
                "phone": member.phone,
                "semester": member.semester,
                "reason": reason.strip(),
            },
            ip_address=client_ip,
        )

        return member
