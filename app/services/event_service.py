import os
import re
import uuid
from datetime import datetime, date, timezone, timedelta
from typing import List, Optional, Tuple
from sqlalchemy.orm import Session
from fastapi import HTTPException, UploadFile, status

from app.core.config import settings
from app.core.security import RoleEnum
from app.core.audit import log_audit_event
from app.models.event import Event, EventRegistration, EventTypeEnum
from app.models.geography import Zone, District, DistrictZoneMapping
from app.models.institution import Institution
from app.models.edition import Edition
from app.models.user import User
from app.models.project import Project, LifecycleStatusEnum
from app.schemas.master import (
    EventCreateAdmin,
    EventUpdateAdmin,
    EventEligibilityCheck,
    EventRegistrationCreate,
    EventRegistrationResponse,
    CheckInUpdateRequest,
)
from app.services.identity_service import IdentityService
from app.services.notification_service import NotificationService

IST = timezone(timedelta(hours=5, minutes=30), name="IST")
ALLOWED_REGISTRATION_EXTENSIONS = {".pdf", ".pptx", ".ppt", ".zip", ".docx"}


class EventService:
    @staticmethod
    def get_ist_now() -> datetime:
        """Returns current time in IST (Asia/Kolkata)."""
        return datetime.now(timezone.utc).astimezone(IST)

    @staticmethod
    def calculate_7_day_window_open(event_date: date) -> datetime:
        """
        Calculates registration opening exactly 7 calendar days before event start date at 00:00:00 IST.
        """
        open_date = event_date - timedelta(days=7)
        return datetime(open_date.year, open_date.month, open_date.day, 0, 0, 0, tzinfo=IST)

    @staticmethod
    def list_events(
        db: Session,
        edition_id: Optional[int] = None,
        zone_id: Optional[int] = None,
        event_type: Optional[str] = None,
    ) -> List[Event]:
        query = db.query(Event)
        if edition_id is not None:
            query = query.filter(Event.edition_id == edition_id)
        if zone_id is not None:
            query = query.filter(Event.zone_id == zone_id)
        if event_type:
            query = query.filter(Event.event_type == event_type.strip().upper())
        return query.order_by(Event.event_date.asc()).all()

    @staticmethod
    def get_event(db: Session, event_id: int) -> Optional[Event]:
        return db.query(Event).filter(Event.id == event_id).first()

    @staticmethod
    def create_event(
        db: Session,
        data: EventCreateAdmin,
        actor_user: User,
        client_ip: Optional[str] = None,
    ) -> Event:
        edition = db.query(Edition).filter(Edition.id == data.edition_id).first()
        if not edition:
            raise HTTPException(
                status_code=status.HTTP_404_NOT_FOUND,
                detail=f"Edition ID {data.edition_id} not found.",
            )

        if edition.archived_at is not None:
            raise HTTPException(
                status_code=status.HTTP_400_BAD_REQUEST,
                detail="Archived editions are immutable. Cannot schedule new events.",
            )

        event_type_str = data.event_type.strip().upper()
        if event_type_str not in [e.value for e in EventTypeEnum]:
            raise HTTPException(
                status_code=status.HTTP_400_BAD_REQUEST,
                detail=f"Invalid event type '{data.event_type}'. Must be ZONAL or STATE.",
            )

        if event_type_str == EventTypeEnum.ZONAL.value and not data.zone_id:
            raise HTTPException(
                status_code=status.HTTP_400_BAD_REQUEST,
                detail="Zonal events require a designated zone_id.",
            )

        if data.zone_id:
            zone = db.query(Zone).filter(Zone.id == data.zone_id).first()
            if not zone:
                raise HTTPException(
                    status_code=status.HTTP_404_NOT_FOUND,
                    detail=f"Zone ID {data.zone_id} not found.",
                )

        # IST Registration Window Validation
        if data.registration_opens_at >= data.registration_closes_at:
            raise HTTPException(
                status_code=status.HTTP_400_BAD_REQUEST,
                detail="Registration opening time must be strictly before registration closing time.",
            )

        # Enforce exact 7 calendar days opening for Zonal Events per FRS §9.2
        if event_type_str == EventTypeEnum.ZONAL.value:
            req_opens = data.registration_opens_at
            if req_opens.tzinfo is None:
                req_opens = req_opens.replace(tzinfo=IST)
            else:
                req_opens = req_opens.astimezone(IST)

            # Check that registration opening date aligns with 7 calendar days before event date
            expected_open_date = data.event_date - timedelta(days=7)
            if req_opens.date() != expected_open_date:
                raise HTTPException(
                    status_code=status.HTTP_400_BAD_REQUEST,
                    detail=(
                        f"Per FRS §9.2, Zonal registration window must open exactly 7 calendar days "
                        f"before event start date ({expected_open_date.strftime('%Y-%m-%d')}). Provided: {req_opens.date()}"
                    ),
                )
        else:
            # For State Grand Finale events, ensure closing deadline is on or before event date
            if data.registration_closes_at.date() > data.event_date:
                raise HTTPException(
                    status_code=status.HTTP_400_BAD_REQUEST,
                    detail="State event registration deadline cannot be after the event date.",
                )


        event = Event(
            edition_id=data.edition_id,
            zone_id=data.zone_id if event_type_str == EventTypeEnum.ZONAL.value else None,
            event_type=event_type_str,
            name=data.name.strip(),
            event_date=data.event_date,
            registration_opens_at=data.registration_opens_at,
            registration_closes_at=data.registration_closes_at,
            required_jury_count=data.required_jury_count,
            is_results_published=False,
        )
        db.add(event)
        db.commit()
        db.refresh(event)

        log_audit_event(
            db=db,
            user_id=actor_user.id,
            action="EVENT_CREATED",
            target_entity="Event",
            target_id=event.id,
            before_state=None,
            after_state={
                "id": event.id,
                "name": event.name,
                "event_type": event.event_type,
                "zone_id": event.zone_id,
                "event_date": str(event.event_date),
                "registration_opens_at": event.registration_opens_at.isoformat(),
                "registration_closes_at": event.registration_closes_at.isoformat(),
                "required_jury_count": event.required_jury_count,
            },
            ip_address=client_ip,
        )

        return event

    @staticmethod
    def update_event(
        db: Session,
        event_id: int,
        data: EventUpdateAdmin,
        actor_user: User,
        client_ip: Optional[str] = None,
    ) -> Event:
        event = db.query(Event).filter(Event.id == event_id).first()
        if not event:
            raise HTTPException(
                status_code=status.HTTP_404_NOT_FOUND,
                detail=f"Event ID {event_id} not found.",
            )

        edition = db.query(Edition).filter(Edition.id == event.edition_id).first()
        if edition and edition.archived_at is not None:
            raise HTTPException(
                status_code=status.HTTP_400_BAD_REQUEST,
                detail="Archived editions are immutable. Events cannot be modified.",
            )

        if event.is_results_published:
            raise HTTPException(
                status_code=status.HTTP_400_BAD_REQUEST,
                detail="Cannot edit event details after results have been officially published.",
            )

        before_state = {
            "id": event.id,
            "name": event.name,
            "event_type": event.event_type,
            "zone_id": event.zone_id,
            "event_date": str(event.event_date),
            "registration_opens_at": event.registration_opens_at.isoformat() if event.registration_opens_at else None,
            "registration_closes_at": event.registration_closes_at.isoformat() if event.registration_closes_at else None,
            "required_jury_count": event.required_jury_count,
        }

        new_date = data.event_date if data.event_date is not None else event.event_date
        new_opens = data.registration_opens_at if data.registration_opens_at is not None else event.registration_opens_at
        new_closes = data.registration_closes_at if data.registration_closes_at is not None else event.registration_closes_at

        if new_opens and new_closes:
            if new_opens >= new_closes:
                raise HTTPException(
                    status_code=status.HTTP_400_BAD_REQUEST,
                    detail="Registration opening time must be strictly before registration closing time.",
                )

        if event.event_type == EventTypeEnum.ZONAL.value:
            if data.event_date is not None or data.registration_opens_at is not None:
                req_opens = new_opens
                if req_opens.tzinfo is None:
                    req_opens = req_opens.replace(tzinfo=IST)
                else:
                    req_opens = req_opens.astimezone(IST)
                expected_open_date = new_date - timedelta(days=7)
                if req_opens.date() != expected_open_date:
                    raise HTTPException(
                        status_code=status.HTTP_400_BAD_REQUEST,
                        detail=(
                            f"Per FRS §9.2, Zonal registration window must open exactly 7 calendar days "
                            f"before event start date ({expected_open_date.strftime('%Y-%m-%d')}). Provided: {req_opens.date()}"
                        ),
                    )
        else:
            if new_closes and new_date and new_closes.date() > new_date:
                raise HTTPException(
                    status_code=status.HTTP_400_BAD_REQUEST,
                    detail="State event registration deadline cannot be after the event date.",
                )

        if data.name is not None and data.name.strip():
            event.name = data.name.strip()
        if data.event_date is not None:
            event.event_date = data.event_date
        if data.registration_opens_at is not None:
            event.registration_opens_at = data.registration_opens_at
        if data.registration_closes_at is not None:
            event.registration_closes_at = data.registration_closes_at
        if data.required_jury_count is not None:
            event.required_jury_count = data.required_jury_count

        db.commit()
        db.refresh(event)

        log_audit_event(
            db=db,
            user_id=actor_user.id,
            action="EVENT_UPDATED",
            target_entity="Event",
            target_id=event.id,
            before_state=before_state,
            after_state={
                "id": event.id,
                "name": event.name,
                "event_type": event.event_type,
                "zone_id": event.zone_id,
                "event_date": str(event.event_date),
                "registration_opens_at": event.registration_opens_at.isoformat() if event.registration_opens_at else None,
                "registration_closes_at": event.registration_closes_at.isoformat() if event.registration_closes_at else None,
                "required_jury_count": event.required_jury_count,
            },
            ip_address=client_ip,
        )

        return event

    # -------------------------------------------------------------
    # Phase 7: Eligibility Engine
    # -------------------------------------------------------------
    @staticmethod
    def check_zonal_eligibility(
        db: Session,
        project_id: int,
        user: User,
        target_event_id: Optional[int] = None,
    ) -> EventEligibilityCheck:
        """
        Evaluates the 7 mandatory FRS §9.2 eligibility conditions:
        1. Project submitted and not withdrawn
        2. Functional Prototype Built milestone recorded
        3. Mandatory project information and required attachments complete
        4. Configured institutional/principal approval complete
        5. Zonal event registration window is open in IST
        6. Project not already registered for this event (duplicate prevention)
        7. Project institution maps to the zone hosting this event
        """
        project = db.query(Project).filter(Project.id == project_id).first()
        if not project:
            raise HTTPException(
                status_code=status.HTTP_404_NOT_FOUND,
                detail=f"Project ID {project_id} not found.",
            )

        # Derive project zone using Project.edition_id and Project.district_id snapshot (ADR-02)
        inst = project.institution
        district_id = project.district_id or (inst.district_id if inst else None)
        mapping = None
        if district_id and project.edition_id:
            mapping = (
                db.query(DistrictZoneMapping)
                .filter(
                    DistrictZoneMapping.edition_id == project.edition_id,
                    DistrictZoneMapping.district_id == district_id,
                )
                .first()
            )
        project_zone = mapping.zone if mapping else None
        zone_code = project_zone.code if project_zone else None
        zone_name = project_zone.name if project_zone else None

        # Scope enforcement: only in-scope users can check eligibility
        if user.role == RoleEnum.HOS.value:
            if project.institution_id != user.institution_id or project.department_id != user.department_id:
                raise HTTPException(
                    status_code=status.HTTP_403_FORBIDDEN,
                    detail="Access denied: project does not belong to your department.",
                )
        elif user.role == RoleEnum.PRINCIPAL.value:
            if project.institution_id != user.institution_id:
                raise HTTPException(
                    status_code=status.HTTP_403_FORBIDDEN,
                    detail="Access denied: project does not belong to your institution.",
                )
        elif user.role == RoleEnum.ZONAL_PRINCIPAL.value:
            if user.assigned_zone_id and (not project_zone or project_zone.id != user.assigned_zone_id):
                raise HTTPException(
                    status_code=status.HTTP_403_FORBIDDEN,
                    detail="Access denied: project is outside your assigned competition zone.",
                )
        elif user.role in [RoleEnum.SUPER_ADMIN.value, RoleEnum.ADMIN.value, RoleEnum.STATE_DIRECTOR.value]:
            pass
        else:
            raise HTTPException(
                status_code=status.HTTP_403_FORBIDDEN,
                detail=f"Role '{user.role}' is not authorized to check project event eligibility.",
            )


        # Resolve target zonal event for this zone
        event: Optional[Event] = None
        if target_event_id:
            event = db.query(Event).filter(Event.id == target_event_id).first()
        elif project_zone:
            event = (
                db.query(Event)
                .filter(
                    Event.edition_id == project.edition_id,
                    Event.zone_id == project_zone.id,
                    Event.event_type == EventTypeEnum.ZONAL.value,
                )
                .first()
            )

        reasons: List[str] = []

        # Check Edition Active Status
        if event:
            event_ed = event.edition or db.query(Edition).filter(Edition.id == event.edition_id).first()
            if event_ed and not event_ed.is_active:
                reasons.append("Competition edition is concluded and frozen. Registrations are disabled.")

        # Check 1: Submission and Not Withdrawn
        if project.status == LifecycleStatusEnum.WITHDRAWN.value:
            reasons.append("Project has been withdrawn and is ineligible for competition.")
        if project.status == LifecycleStatusEnum.DRAFT.value:
            reasons.append("Project is still in Draft status and has not been officially submitted.")

        # Check 2: Prototype Built Milestone
        if not project.prototype_built_milestone:
            reasons.append("Functional Prototype Built milestone has not been recorded.")

        # Check 3: Mandatory project information
        if not project.title or not project.problem_statement or not project.proposed_solution or not project.abstract:
            reasons.append("Mandatory project fields are incomplete.")
        if len(project.students) < 3 or len(project.students) > 5:
            reasons.append(f"Team composition requires 3 to 5 students (current: {len(project.students)}).")
        if not project.mentor:
            reasons.append("A designated faculty mentor is mandatory.")

        # Check 4: Institutional approval complete
        if settings.REQUIRE_PRINCIPAL_APPROVAL:
            if project.status in [LifecycleStatusEnum.DRAFT.value, LifecycleStatusEnum.SUBMITTED.value, LifecycleStatusEnum.UNDER_REVIEW.value]:
                reasons.append("Institutional Principal approval is pending.")
            elif project.status == LifecycleStatusEnum.RETURNED_FOR_CORRECTION.value:
                reasons.append("Project was returned for correction and has not been approved.")

        # Validator approval verification (Step 1 Gated Invariant)
        if project.status in [
            LifecycleStatusEnum.PENDING_VALIDATOR_ASSIGNMENT.value,
            LifecycleStatusEnum.PENDING_VALIDATOR_REVIEW.value,
        ]:
            reasons.append("Technical Validator review and approval is pending.")
        elif project.status == LifecycleStatusEnum.REJECTED_BY_VALIDATOR.value:
            reasons.append("Project was rejected by the technical Validator and is ineligible for competition.")

        # Check 7: Zone matching
        if not event:
            reasons.append(f"No active Zonal Event is scheduled for zone '{zone_name or 'Unassigned'}'.")
        elif project_zone and event.zone_id != project_zone.id:
            reasons.append(
                f"Project institution zone '{project_zone.name}' does not match event zone '{event.zone.name if event.zone else 'Unassigned'}'."
            )

        # Check 6: Duplicate Prevention
        if event:
            existing_reg = (
                db.query(EventRegistration)
                .filter(
                    EventRegistration.event_id == event.id,
                    EventRegistration.project_id == project.id,
                )
                .first()
            )
            if existing_reg:
                reasons.append(f"Project is already registered for this event (Registration ID #{existing_reg.id}).")

        # Check 5: Registration Window (in IST)
        now_ist = EventService.get_ist_now()
        window_open = False
        window_status_message = "No event scheduled"

        if event:
            open_ist = event.registration_opens_at
            if open_ist.tzinfo is None:
                open_ist = open_ist.replace(tzinfo=IST)
            else:
                open_ist = open_ist.astimezone(IST)

            close_ist = event.registration_closes_at
            if close_ist.tzinfo is None:
                close_ist = close_ist.replace(tzinfo=IST)
            else:
                close_ist = close_ist.astimezone(IST)

            if now_ist < open_ist:
                diff = open_ist - now_ist
                days = diff.days
                window_status_message = f"Registration window opens on {open_ist.strftime('%d %b %Y %H:%M')} IST (in {days} days)."
                reasons.append(f"Registration window has not opened yet. {window_status_message}")
            elif now_ist > close_ist:
                window_status_message = f"Registration window closed on {close_ist.strftime('%d %b %Y %H:%M')} IST."
                reasons.append(f"Registration window has closed. Late registrations are blocked.")
            else:
                window_open = True
                window_status_message = f"Registration window is OPEN until {close_ist.strftime('%d %b %Y %H:%M')} IST."

        is_eligible = len(reasons) == 0

        return EventEligibilityCheck(
            is_eligible=is_eligible,
            reasons=reasons,
            zone_code=zone_code,
            zone_name=zone_name,
            event_id=event.id if event else None,
            event_name=event.name if event else None,
            event_date=event.event_date if event else None,
            registration_opens_at=event.registration_opens_at if event else None,
            registration_closes_at=event.registration_closes_at if event else None,
            window_open=window_open,
            window_status_message=window_status_message,
        )

    # -------------------------------------------------------------
    # Phase 7: Zonal Event Registration
    # -------------------------------------------------------------
    @staticmethod
    def register_for_zonal_event(
        db: Session,
        project_id: int,
        event_id: int,
        user: User,
        declaration_confirmed: bool,
        special_equipment_requirements: Optional[str] = None,
        space_setup_requirements: Optional[str] = None,
        presentation_deck: Optional[UploadFile] = None,
        nomination_doc: Optional[UploadFile] = None,
        client_ip: Optional[str] = None,
    ) -> EventRegistration:
        """
        Executes registration with full FRS §9.2 gating, file uploads,
        duplicate prevention, status transition, and immutable audit logging.
        """
        if user.role != RoleEnum.HOS.value and user.role != RoleEnum.SUPER_ADMIN.value:
            raise HTTPException(
                status_code=status.HTTP_403_FORBIDDEN,
                detail="Only Head of Section (HoS) or Super Admin can register projects for Zonal events.",
            )

        if not declaration_confirmed:
            raise HTTPException(
                status_code=status.HTTP_400_BAD_REQUEST,
                detail="Submission declaration must be explicitly accepted to register.",
            )

        # Run strict eligibility check
        eligibility = EventService.check_zonal_eligibility(
            db=db, project_id=project_id, user=user, target_event_id=event_id
        )
        if not eligibility.is_eligible:
            raise HTTPException(
                status_code=status.HTTP_400_BAD_REQUEST,
                detail=f"Project is ineligible for registration: {'; '.join(eligibility.reasons)}",
            )

        project = db.query(Project).filter(Project.id == project_id).first()
        event = db.query(Event).filter(Event.id == event_id).first()

        # Handle presentation deck attachment
        deck_path: Optional[str] = None
        if presentation_deck and presentation_deck.filename:
            deck_bytes = presentation_deck.file.read()
            ext = os.path.splitext(presentation_deck.filename)[1].lower()
            if ext not in ALLOWED_REGISTRATION_EXTENSIONS:
                raise HTTPException(
                    status_code=status.HTTP_400_BAD_REQUEST,
                    detail=f"Invalid presentation deck format '{ext}'. Allowed: {list(ALLOWED_REGISTRATION_EXTENSIONS)}",
                )
            if len(deck_bytes) > settings.MAX_FILE_SIZE_MB * 1024 * 1024:
                raise HTTPException(
                    status_code=status.HTTP_400_BAD_REQUEST,
                    detail=f"Presentation deck exceeds maximum allowed size of {settings.MAX_FILE_SIZE_MB}MB.",
                )

            private_dir = os.path.join(os.getcwd(), "uploads", "private", "registrations", str(project.id))
            os.makedirs(private_dir, exist_ok=True)
            safe_name = re.sub(r"[^a-zA-Z0-9_\.-]", "_", presentation_deck.filename)
            unique_filename = f"deck_{uuid.uuid4().hex[:8]}_{safe_name}"
            full_path = os.path.join(private_dir, unique_filename)
            with open(full_path, "wb") as f_out:
                f_out.write(deck_bytes)
            deck_path = f"uploads/private/registrations/{project.id}/{unique_filename}"

        # Handle nomination / authorization document attachment
        nomination_path: Optional[str] = None
        if nomination_doc and nomination_doc.filename:
            nom_bytes = nomination_doc.file.read()
            ext = os.path.splitext(nomination_doc.filename)[1].lower()
            if ext not in ALLOWED_REGISTRATION_EXTENSIONS:
                raise HTTPException(
                    status_code=status.HTTP_400_BAD_REQUEST,
                    detail=f"Invalid nomination document format '{ext}'. Allowed: {list(ALLOWED_REGISTRATION_EXTENSIONS)}",
                )
            if len(nom_bytes) > settings.MAX_FILE_SIZE_MB * 1024 * 1024:
                raise HTTPException(
                    status_code=status.HTTP_400_BAD_REQUEST,
                    detail=f"Nomination document exceeds maximum allowed size of {settings.MAX_FILE_SIZE_MB}MB.",
                )

            private_dir = os.path.join(os.getcwd(), "uploads", "private", "registrations", str(project.id))
            os.makedirs(private_dir, exist_ok=True)
            safe_name = re.sub(r"[^a-zA-Z0-9_\.-]", "_", nomination_doc.filename)
            unique_filename = f"nom_{uuid.uuid4().hex[:8]}_{safe_name}"
            full_path = os.path.join(private_dir, unique_filename)
            with open(full_path, "wb") as f_out:
                f_out.write(nom_bytes)
            nomination_path = f"uploads/private/registrations/{project.id}/{unique_filename}"

        # Create EventRegistration Record
        registration = EventRegistration(
            event_id=event.id,
            project_id=project.id,
            registered_by_user_id=user.id,
            registered_at=datetime.now(timezone.utc),
            presentation_deck_path=deck_path,
            nomination_doc_path=nomination_path,
            special_equipment_requirements=special_equipment_requirements.strip() if special_equipment_requirements else None,
            space_setup_requirements=space_setup_requirements.strip() if space_setup_requirements else None,
            declaration_confirmed=declaration_confirmed,
            registration_status="REGISTERED",
            is_checked_in=False,
        )
        db.add(registration)

        # Transition Project Lifecycle Status to "Registered for Zonal Event"
        old_status = project.status
        project.status = LifecycleStatusEnum.REGISTERED_FOR_ZONAL_EVENT.value
        project.updated_at = datetime.now(timezone.utc)

        db.commit()
        db.refresh(registration)
        db.refresh(project)

        # Audit Logging: Status Transition and Registration
        log_audit_event(
            db=db,
            user_id=user.id,
            action="PROJECT_STATUS_TRANSITION",
            target_table="projects",
            target_record_id=project.id,
            before_state={"status": old_status},
            after_state={"status": project.status},
            ip_address=client_ip,
        )

        log_audit_event(
            db=db,
            user_id=user.id,
            action="ZONAL_EVENT_REGISTRATION",
            target_table="event_registrations",
            target_record_id=registration.id,
            before_state=None,
            after_state={
                "registration_id": registration.id,
                "event_id": event.id,
                "event_name": event.name,
                "project_id": project.id,
                "permanent_project_id": project.permanent_project_id,
                "registered_by": user.email,
                "registered_at": registration.registered_at.isoformat(),
                "has_presentation_deck": bool(deck_path),
                "has_nomination_doc": bool(nomination_path),
            },
            ip_address=client_ip,
        )

        # Phase 10 Notification Trigger (Non-blocking): TRIG-06
        NotificationService.dispatch_safely(
            NotificationService.trigger_06_zonal_registered, db, registration, ""
        )

        return registration

    # -------------------------------------------------------------
    # Phase 7: Participant Management & Hosting Principal Ops
    # -------------------------------------------------------------
    @staticmethod
    def list_zonal_registrations(
        db: Session,
        user: User,
        event_id: Optional[int] = None,
        zone_id: Optional[int] = None,
        status_filter: Optional[str] = None,
        search: Optional[str] = None,
    ) -> List[EventRegistration]:
        """
        Lists registered projects strictly scoped by user role:
        - ZONAL_PRINCIPAL: strictly restricted to assigned_zone_id.
        - PRINCIPAL: strictly restricted to own institution.
        - HOS: strictly restricted to own department.
        - ADMIN / SUPER_ADMIN: statewide access.
        """
        query = db.query(EventRegistration).join(Event, EventRegistration.event_id == Event.id).join(Project, EventRegistration.project_id == Project.id)

        if user.role == RoleEnum.ZONAL_PRINCIPAL.value:
            if not user.assigned_zone_id:
                return []
            query = query.filter(Event.zone_id == user.assigned_zone_id)
        elif user.role == RoleEnum.PRINCIPAL.value:
            query = query.filter(Project.institution_id == user.institution_id)
        elif user.role == RoleEnum.HOS.value:
            query = query.filter(
                Project.institution_id == user.institution_id,
                Project.department_id == user.department_id,
            )
        elif user.role in [RoleEnum.SUPER_ADMIN.value, RoleEnum.ADMIN.value, RoleEnum.STATE_DIRECTOR.value]:
            if zone_id:
                query = query.filter(Event.zone_id == zone_id)
        else:
            raise HTTPException(
                status_code=status.HTTP_403_FORBIDDEN,
                detail=f"Role '{user.role}' is not authorized to list event registrations.",
            )

        if event_id:
            query = query.filter(EventRegistration.event_id == event_id)
        if status_filter:
            query = query.filter(EventRegistration.registration_status == status_filter.strip())
        if search:
            query = query.filter(
                (Project.title.ilike(f"%{search.strip()}%"))
                | (Project.permanent_project_id.ilike(f"%{search.strip()}%"))
            )

        return query.order_by(EventRegistration.registered_at.desc()).all()

    @staticmethod
    def get_registration_by_id(
        db: Session,
        registration_id: int,
        user: User,
    ) -> EventRegistration:
        reg = db.query(EventRegistration).filter(EventRegistration.id == registration_id).first()
        if not reg:
            raise HTTPException(
                status_code=status.HTTP_404_NOT_FOUND,
                detail=f"Registration ID {registration_id} not found.",
            )

        # Scoping check
        if user.role == RoleEnum.ZONAL_PRINCIPAL.value:
            if reg.event.zone_id != user.assigned_zone_id:
                raise HTTPException(
                    status_code=status.HTTP_403_FORBIDDEN,
                    detail="Access denied: registration belongs to another zone.",
                )
        elif user.role == RoleEnum.PRINCIPAL.value:
            if reg.project.institution_id != user.institution_id:
                raise HTTPException(
                    status_code=status.HTTP_403_FORBIDDEN,
                    detail="Access denied: project does not belong to your institution.",
                )
        elif user.role == RoleEnum.HOS.value:
            if reg.project.institution_id != user.institution_id or reg.project.department_id != user.department_id:
                raise HTTPException(
                    status_code=status.HTTP_403_FORBIDDEN,
                    detail="Access denied: project does not belong to your department.",
                )
        elif user.role in [RoleEnum.SUPER_ADMIN.value, RoleEnum.ADMIN.value, RoleEnum.STATE_DIRECTOR.value]:
            pass  # Global/statewide scope
        else:
            raise HTTPException(
                status_code=status.HTTP_403_FORBIDDEN,
                detail=f"Role '{user.role}' is not authorized to access event registrations.",
            )

        return reg

    @staticmethod
    def update_check_in_status(
        db: Session,
        registration_id: int,
        data: CheckInUpdateRequest,
        user: User,
        client_ip: Optional[str] = None,
    ) -> EventRegistration:
        """
        Zonal Hosting Principal or Admin operation: Check-in participant team and assign stall number.
        """
        reg = EventService.get_registration_by_id(db, registration_id, user)

        if user.role not in [RoleEnum.ZONAL_PRINCIPAL.value, RoleEnum.ADMIN.value, RoleEnum.SUPER_ADMIN.value]:
            raise HTTPException(
                status_code=status.HTTP_403_FORBIDDEN,
                detail="Only Zonal Hosting Principal or Admin can update check-in status and stall allocation.",
            )

        before_state = {
            "is_checked_in": reg.is_checked_in,
            "checked_in_at": reg.checked_in_at.isoformat() if reg.checked_in_at else None,
            "stall_number": reg.stall_number,
        }

        reg.is_checked_in = data.is_checked_in
        if data.is_checked_in and not reg.checked_in_at:
            reg.checked_in_at = datetime.now(timezone.utc)
        elif not data.is_checked_in:
            reg.checked_in_at = None

        if data.stall_number is not None:
            reg.stall_number = data.stall_number.strip() if data.stall_number else None

        db.commit()
        db.refresh(reg)

        log_audit_event(
            db=db,
            user_id=user.id,
            action="ZONAL_CHECKIN_UPDATE",
            target_table="event_registrations",
            target_record_id=reg.id,
            before_state=before_state,
            after_state={
                "is_checked_in": reg.is_checked_in,
                "checked_in_at": reg.checked_in_at.isoformat() if reg.checked_in_at else None,
                "stall_number": reg.stall_number,
            },
            ip_address=client_ip,
        )

        return reg

    @staticmethod
    def get_registration_attachment_file(
        db: Session,
        registration_id: int,
        attachment_type: str,
        user: User,
    ) -> Tuple[str, str]:
        """
        Secure attachment download for registration decks or nomination docs.
        """
        reg = EventService.get_registration_by_id(db, registration_id, user)

        rel_path = reg.presentation_deck_path if attachment_type == "deck" else reg.nomination_doc_path
        if not rel_path:
            raise HTTPException(
                status_code=status.HTTP_404_NOT_FOUND,
                detail=f"Registration attachment ({attachment_type}) not found.",
            )

        disk_path = os.path.join(os.getcwd(), rel_path.replace("/", os.sep))
        if not os.path.exists(disk_path):
            raise HTTPException(
                status_code=status.HTTP_404_NOT_FOUND,
                detail="Attachment file missing from storage.",
            )

        clean_filename = os.path.basename(disk_path)
        if clean_filename.startswith("deck_") or clean_filename.startswith("nom_"):
            parts = clean_filename.split("_", 2)
            if len(parts) >= 3:
                clean_filename = parts[2]

        return disk_path, clean_filename
