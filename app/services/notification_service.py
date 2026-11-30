import logging
import smtplib
from abc import ABC, abstractmethod
from datetime import datetime, timezone
from email.mime.multipart import MIMEMultipart
from email.mime.text import MIMEText
from typing import List, Optional, Tuple, Dict, Any
from sqlalchemy.orm import Session
from sqlalchemy import or_, and_, desc

from app.core.config import settings
from app.core.security import RoleEnum
from app.models.notification import Notification
from app.models.user import User
from app.models.project import Project, StudentMember, Mentor
from app.models.event import Event, EventRegistration, EventTypeEnum
from app.models.evaluation import JuryAssignment, EventAward
from app.models.institution import Institution
from app.models.geography import Zone, District, DistrictZoneMapping

logger = logging.getLogger("polyfest.notifications")


# =============================================================================
# Provider Abstraction & Providers
# =============================================================================

class BaseNotificationProvider(ABC):
    @abstractmethod
    def send(self, recipient_contact: str, subject: str, body: str) -> Tuple[bool, Optional[str]]:
        """
        Sends the notification.
        Returns: (success: bool, error_message: Optional[str])
        """
        pass


class EmailNotificationProvider(BaseNotificationProvider):
    def __init__(self):
        self.host = settings.SMTP_HOST
        self.port = settings.SMTP_PORT
        self.user = settings.SMTP_USER
        self.password = settings.SMTP_PASSWORD
        self.from_addr = settings.SMTP_FROM
        self.use_tls = getattr(settings, "SMTP_USE_TLS", False)
        self.dev_mode = getattr(settings, "NOTIFICATION_DEV_MODE", True)

    def send(self, recipient_contact: str, subject: str, body: str) -> Tuple[bool, Optional[str]]:
        if not recipient_contact or "@" not in recipient_contact:
            return False, f"Invalid email address: {recipient_contact}"

        # If in DEV mode or no real SMTP credentials provided, log to console/file
        if self.dev_mode or not self.host or self.host == "localhost":
            logger.info(
                f"[NOTIFICATION EMAIL DISPATCH (DEV/LOG)] To: {recipient_contact} | "
                f"Subject: {subject} | Body: {body[:120]}..."
            )
            return True, None

        # Real SMTP delivery
        try:
            msg = MIMEMultipart("alternative")
            msg["Subject"] = subject
            msg["From"] = self.from_addr
            msg["To"] = recipient_contact

            text_part = MIMEText(body, "plain", "utf-8")
            msg.attach(text_part)

            server = smtplib.SMTP(self.host, self.port, timeout=10)
            if self.use_tls:
                server.starttls()
            if self.user and self.password:
                server.login(self.user, self.password)

            server.sendmail(self.from_addr, [recipient_contact], msg.as_string())
            server.quit()
            logger.info(f"[NOTIFICATION EMAIL SENT via SMTP] To: {recipient_contact} | Subject: {subject}")
            return True, None
        except Exception as e:
            err_msg = f"SMTP transmission error: {str(e)}"
            logger.warning(f"[NOTIFICATION EMAIL FAILED] To: {recipient_contact} | Error: {err_msg}")
            # Fallback to dev log if enabled
            if self.dev_mode:
                logger.info(f"[NOTIFICATION EMAIL FALLBACK LOGGED] To: {recipient_contact} | Subject: {subject}")
                return True, None
            return False, err_msg


class MockSmsNotificationProvider(BaseNotificationProvider):
    """
    Mock SMS Dispatcher implementing DEC-07 policy.
    Logs mock dispatches without sending real SMS messages.
    """
    def send(self, recipient_contact: str, subject: str, body: str) -> Tuple[bool, Optional[str]]:
        if not recipient_contact:
            return False, "Recipient phone number is missing."
        logger.info(
            f"[MOCK SMS GATEWAY - DEC-07] To: {recipient_contact} | "
            f"Message: {body[:100]}... | [MOCK DISPATCH ONLY - NO REAL SMS SENT]"
        )
        return True, "MOCK_SMS_LOGGED"


# =============================================================================
# Notification Service
# =============================================================================

class NotificationService:
    @staticmethod
    def get_email_provider() -> BaseNotificationProvider:
        return EmailNotificationProvider()

    @staticmethod
    def get_sms_provider() -> BaseNotificationProvider:
        return MockSmsNotificationProvider()

    @staticmethod
    def should_send_sms() -> bool:
        channels = [c.strip().lower() for c in settings.NOTIFICATION_CHANNELS.split(",")]
        return "sms" in channels or getattr(settings, "ENABLE_SMS_MOCK", False)

    # -------------------------------------------------------------------------
    # Core Dispatch & Duplicate Prevention
    # -------------------------------------------------------------------------
    @staticmethod
    def create_and_send_notification(
        db: Session,
        event_trigger: str,
        recipient_email: Optional[str],
        recipient_phone: Optional[str],
        recipient_name: Optional[str],
        recipient_user_id: Optional[int],
        subject: str,
        body: str,
        reference_id: Optional[str] = None,
        edition_id: Optional[int] = None,
        channel: str = "EMAIL",
    ) -> Notification:
        """
        Creates notification record, verifies duplicate suppression,
        and dispatches via appropriate provider.
        """
        # Duplicate Prevention Check:
        # If an identical notification was already SENT for this trigger, recipient and reference, skip
        existing = (
            db.query(Notification)
            .filter(
                Notification.event_trigger == event_trigger,
                Notification.reference_id == reference_id,
                Notification.channel == channel,
                or_(
                    and_(Notification.recipient_email.isnot(None), Notification.recipient_email == recipient_email),
                    and_(Notification.recipient_user_id.isnot(None), Notification.recipient_user_id == recipient_user_id),
                ),
                Notification.status == "SENT",
            )
            .first()
        )
        if existing:
            logger.info(
                f"[NOTIFICATION DUPLICATE SUPPRESSED] Trigger: {event_trigger} | "
                f"Recipient: {recipient_email or recipient_user_id} | Reference: {reference_id}"
            )
            return existing

        notif = Notification(
            event_trigger=event_trigger,
            recipient_user_id=recipient_user_id,
            recipient_name=recipient_name,
            recipient_email=recipient_email,
            recipient_phone=recipient_phone,
            channel=channel,
            subject=subject,
            body=body,
            status="PENDING",
            retry_count=0,
            max_retries=3,
            reference_id=reference_id,
            edition_id=edition_id,
        )
        db.add(notif)
        db.flush()

        # Dispatch via provider
        success = False
        error_msg = None
        if channel == "EMAIL":
            provider = NotificationService.get_email_provider()
            success, error_msg = provider.send(recipient_email or "", subject, body)
        elif channel == "SMS":
            provider = NotificationService.get_sms_provider()
            success, error_msg = provider.send(recipient_phone or "", subject, body)
        else:
            success = False
            error_msg = f"Unsupported channel: {channel}"

        if success:
            notif.status = "SENT"
            notif.sent_at = datetime.now(timezone.utc)
            notif.error_message = None
        else:
            notif.status = "FAILED"
            notif.retry_count = 1
            notif.error_message = error_msg

        db.commit()
        db.refresh(notif)
        return notif

    @staticmethod
    def dispatch_safely(func, *args, **kwargs):
        """
        Non-blocking execution wrapper.
        Ensures notification delivery failures NEVER roll back business transactions.
        """
        try:
            return func(*args, **kwargs)
        except Exception as e:
            logger.error(f"[NOTIFICATION NON-BLOCKING ERROR] Failed to dispatch notification: {str(e)}", exc_info=True)
            return None

    # -------------------------------------------------------------------------
    # Retry Handling
    # -------------------------------------------------------------------------
    @staticmethod
    def retry_notification(db: Session, notification_id: int) -> bool:
        """
        Retries a failed or retry-eligible notification.
        """
        notif = db.query(Notification).filter(Notification.id == notification_id).first()
        if not notif:
            return False

        if notif.status == "SENT":
            return True

        if notif.retry_count >= notif.max_retries:
            logger.warning(f"Notification #{notif.id} has reached maximum retry count ({notif.max_retries}).")
            notif.status = "FAILED"
            db.commit()
            return False

        notif.retry_count += 1
        notif.status = "RETRY"

        # Dispatch
        if notif.channel == "EMAIL":
            provider = NotificationService.get_email_provider()
            success, err = provider.send(notif.recipient_email or "", notif.subject, notif.body)
        elif notif.channel == "SMS":
            provider = NotificationService.get_sms_provider()
            success, err = provider.send(notif.recipient_phone or "", notif.subject, notif.body)
        else:
            success, err = False, f"Unknown channel {notif.channel}"

        if success:
            notif.status = "SENT"
            notif.sent_at = datetime.now(timezone.utc)
            notif.error_message = None
        else:
            if notif.retry_count >= notif.max_retries:
                notif.status = "FAILED"
            else:
                notif.status = "RETRY"
            notif.error_message = err

        db.commit()
        db.refresh(notif)
        return success

    @staticmethod
    def process_pending_retries(db: Session, max_items: int = 50, enforce_backoff: bool = True) -> int:
        """
        Processes batch retries for notifications in 'RETRY' or 'FAILED' state
        incorporating exponential backoff to handle transient network outages (FIND-022, DEC-007).
        """
        now = datetime.now(timezone.utc)
        candidates = (
            db.query(Notification)
            .filter(
                Notification.status.in_(["RETRY", "FAILED"]),
                Notification.retry_count < Notification.max_retries,
            )
            .order_by(Notification.created_at.asc())
            .limit(max_items * 2)
            .all()
        )
        retried = 0
        for n in candidates:
            if retried >= max_items:
                break
            if enforce_backoff and n.retry_count > 0 and n.created_at:
                created_dt = n.created_at if n.created_at.tzinfo else n.created_at.replace(tzinfo=timezone.utc)
                # Exponential backoff formula: 2 ** retry_count minutes
                backoff_seconds = (2 ** n.retry_count) * 60
                if (now - created_dt).total_seconds() < backoff_seconds:
                    continue

            if NotificationService.retry_notification(db, n.id):
                retried += 1
        return retried

    # -------------------------------------------------------------------------
    # The 10 FRS Notification Triggers (TRIG-01 to TRIG-10)
    # -------------------------------------------------------------------------

    # TRIG-01: HoS project proposal submitted -> Recipient: Principal
    @staticmethod
    def trigger_01_proposal_submitted(db: Session, project: Project, base_url: str = "") -> List[Notification]:
        notifications = []
        principal = (
            db.query(User)
            .filter(User.institution_id == project.institution_id, User.role == RoleEnum.PRINCIPAL.value)
            .first()
        )
        if not principal or not principal.email:
            logger.warning(f"TRIG-01: No Principal found for institution {project.institution_id}")
            return notifications

        subject = f"[PolyTechfest] New Project Proposal Submitted for Review: {project.title}"
        body = (
            f"Dear Principal,\n\n"
            f"A new project proposal titled '{project.title}' has been submitted by HoS for institutional review.\n"
            f"Department: {project.department.name if project.department else 'N/A'}\n"
            f"Please log in to the institutional dashboard to review and approve or return the proposal.\n\n"
            f"PolyTechfest 2026-27 Directorate Portal"
        )
        ref = f"project:{project.id}:trig01"
        notif = NotificationService.create_and_send_notification(
            db=db,
            event_trigger="TRIG-01",
            recipient_email=principal.email,
            recipient_phone=None,
            recipient_name=principal.full_name,
            recipient_user_id=principal.id,
            subject=subject,
            body=body,
            reference_id=ref,
            edition_id=project.edition_id,
            channel="EMAIL",
        )
        notifications.append(notif)
        return notifications

    # TRIG-02: Principal approves project -> Recipients: HoS and team (students + mentor)
    @staticmethod
    def trigger_02_principal_approved(db: Session, project: Project, base_url: str = "") -> List[Notification]:
        notifications = []
        ref = f"project:{project.id}:trig02"
        pid = project.permanent_project_id or f"PID-{project.id}"

        # 1. HoS
        if project.hos_user and project.hos_user.email:
            subject = f"[PolyTechfest] Project Approved by Principal: {project.title} ({pid})"
            body = (
                f"Dear {project.hos_user.full_name},\n\n"
                f"Your project proposal titled '{project.title}' has been officially approved by the Principal.\n"
                f"Permanent Project ID: {pid}\n"
                f"Lifecycle Status: Approved for Development.\n"
                f"The team may now proceed with prototype development and progress milestone reporting.\n\n"
                f"PolyTechfest 2026-27 Directorate Portal"
            )
            n = NotificationService.create_and_send_notification(
                db=db,
                event_trigger="TRIG-02",
                recipient_email=project.hos_user.email,
                recipient_phone=None,
                recipient_name=project.hos_user.full_name,
                recipient_user_id=project.hos_user.id,
                subject=subject,
                body=body,
                reference_id=f"{ref}:hos:{project.hos_user.id}",
                edition_id=project.edition_id,
                channel="EMAIL",
            )
            notifications.append(n)

        # 2. Mentor
        mentor = db.query(Mentor).filter(Mentor.project_id == project.id).first()
        if mentor and mentor.email:
            subject = f"[PolyTechfest] Project Approved: {project.title} ({pid})"
            body = (
                f"Dear {mentor.full_name},\n\n"
                f"Project '{project.title}' (ID: {pid}) has been approved by the Principal.\n"
                f"As faculty mentor, please guide the student team in achieving development milestones.\n\n"
                f"PolyTechfest 2026-27 Directorate Portal"
            )
            n = NotificationService.create_and_send_notification(
                db=db,
                event_trigger="TRIG-02",
                recipient_email=mentor.email,
                recipient_phone=mentor.phone,
                recipient_name=mentor.full_name,
                recipient_user_id=None,
                subject=subject,
                body=body,
                reference_id=f"{ref}:mentor:{mentor.id}",
                edition_id=project.edition_id,
                channel="EMAIL",
            )
            notifications.append(n)

        # 3. Students
        students = db.query(StudentMember).filter(StudentMember.project_id == project.id).all()
        for s in students:
            if s.email:
                subject = f"[PolyTechfest] Project Approved: {project.title} ({pid})"
                body = (
                    f"Dear {s.full_name},\n\n"
                    f"Congratulations! Your project '{project.title}' (ID: {pid}) has been approved for development.\n"
                    f"Work closely with your mentor to build your prototype and submit updates.\n\n"
                    f"PolyTechfest 2026-27 Directorate Portal"
                )
                n = NotificationService.create_and_send_notification(
                    db=db,
                    event_trigger="TRIG-02",
                    recipient_email=s.email,
                    recipient_phone=s.phone,
                    recipient_name=s.full_name,
                    recipient_user_id=None,
                    subject=subject,
                    body=body,
                    reference_id=f"{ref}:student:{s.id}",
                    edition_id=project.edition_id,
                    channel="EMAIL",
                )
                notifications.append(n)

                if NotificationService.should_send_sms() and s.phone:
                    sms_body = f"PolyTechfest: Project '{pid}' approved by Principal. Proceed with development."
                    n_sms = NotificationService.create_and_send_notification(
                        db=db,
                        event_trigger="TRIG-02",
                        recipient_email=None,
                        recipient_phone=s.phone,
                        recipient_name=s.full_name,
                        recipient_user_id=None,
                        subject="Project Approved",
                        body=sms_body,
                        reference_id=f"{ref}:student_sms:{s.id}",
                        edition_id=project.edition_id,
                        channel="SMS",
                    )
                    notifications.append(n_sms)

        return notifications

    # TRIG-03: Principal returns project -> Recipient: HoS
    @staticmethod
    def trigger_03_principal_returned(db: Session, project: Project, remarks: str = "", base_url: str = "") -> List[Notification]:
        notifications = []
        if not project.hos_user or not project.hos_user.email:
            return notifications

        subject = f"[PolyTechfest] Project Returned for Correction: {project.title}"
        body = (
            f"Dear {project.hos_user.full_name},\n\n"
            f"Your project proposal titled '{project.title}' has been returned by the Principal for correction.\n"
            f"Principal Remarks:\n{remarks}\n\n"
            f"Please update the proposal details and resubmit for institutional approval.\n\n"
            f"PolyTechfest 2026-27 Directorate Portal"
        )
        ref = f"project:{project.id}:trig03:{datetime.now(timezone.utc).strftime('%Y%m%d%H%M')}"
        n = NotificationService.create_and_send_notification(
            db=db,
            event_trigger="TRIG-03",
            recipient_email=project.hos_user.email,
            recipient_phone=None,
            recipient_name=project.hos_user.full_name,
            recipient_user_id=project.hos_user.id,
            subject=subject,
            body=body,
            reference_id=ref,
            edition_id=project.edition_id,
            channel="EMAIL",
        )
        notifications.append(n)
        return notifications

    # TRIG-04: HoS resubmits corrected project -> Recipient: Principal
    @staticmethod
    def trigger_04_proposal_resubmitted(db: Session, project: Project, base_url: str = "") -> List[Notification]:
        notifications = []
        principal = (
            db.query(User)
            .filter(User.institution_id == project.institution_id, User.role == RoleEnum.PRINCIPAL.value)
            .first()
        )
        if not principal or not principal.email:
            return notifications

        subject = f"[PolyTechfest] Corrected Project Proposal Resubmitted: {project.title}"
        body = (
            f"Dear Principal,\n\n"
            f"The corrected project proposal '{project.title}' has been resubmitted by HoS for your review.\n"
            f"Please log in to the portal to review and take action.\n\n"
            f"PolyTechfest 2026-27 Directorate Portal"
        )
        ref = f"project:{project.id}:trig04:{datetime.now(timezone.utc).strftime('%Y%m%d%H%M')}"
        n = NotificationService.create_and_send_notification(
            db=db,
            event_trigger="TRIG-04",
            recipient_email=principal.email,
            recipient_phone=None,
            recipient_name=principal.full_name,
            recipient_user_id=principal.id,
            subject=subject,
            body=body,
            reference_id=ref,
            edition_id=project.edition_id,
            channel="EMAIL",
        )
        notifications.append(n)
        return notifications

    # TRIG-05: Zonal registration window opens -> Recipients: Eligible HoSs in the Zone
    @staticmethod
    def trigger_05_zonal_window_opened(db: Session, event: Event, base_url: str = "") -> List[Notification]:
        notifications = []
        if not event.zone_id:
            return notifications

        # Find all HoSs in institutions within this zone for this event edition (ADR-02)
        hoses = (
            db.query(User)
            .join(Institution, User.institution_id == Institution.id)
            .join(
                DistrictZoneMapping,
                (DistrictZoneMapping.district_id == Institution.district_id)
                & (DistrictZoneMapping.edition_id == event.edition_id),
            )
            .filter(DistrictZoneMapping.zone_id == event.zone_id, User.role == RoleEnum.HOS.value)
            .all()
        )

        for hos in hoses:
            if not hos.email:
                continue
            subject = f"[PolyTechfest] Zonal Event Registration Window OPEN: {event.name}"
            body = (
                f"Dear {hos.full_name},\n\n"
                f"The registration window for the Zonal Event '{event.name}' is now officially OPEN.\n"
                f"Event Date: {event.event_date}\n"
                f"Registration Closes: {event.registration_closes_at.strftime('%Y-%m-%d %H:%M')}\n\n"
                f"Please ensure all projects with 'Functional Prototype Built' milestones are registered on time.\n\n"
                f"PolyTechfest 2026-27 Directorate Portal"
            )
            ref = f"event:{event.id}:trig05:hos:{hos.id}"
            n = NotificationService.create_and_send_notification(
                db=db,
                event_trigger="TRIG-05",
                recipient_email=hos.email,
                recipient_phone=None,
                recipient_name=hos.full_name,
                recipient_user_id=hos.id,
                subject=subject,
                body=body,
                reference_id=ref,
                edition_id=event.edition_id,
                channel="EMAIL",
            )
            notifications.append(n)
        return notifications

    # TRIG-06: Zonal registration submitted -> Recipient: Zonal Hosting Principal
    @staticmethod
    def trigger_06_zonal_registered(db: Session, registration: EventRegistration, base_url: str = "") -> List[Notification]:
        notifications = []
        event = registration.event
        if not event:
            return notifications

        # Zonal Hosting Principal is either user with ZONAL_PRINCIPAL for the zone or principal of hosting college
        zonal_principal = (
            db.query(User)
            .filter(User.role == RoleEnum.ZONAL_PRINCIPAL.value, User.assigned_zone_id == event.zone_id)
            .first()
        )
        hosting_inst_id = getattr(event, "hosting_institution_id", None)
        if not zonal_principal and hosting_inst_id:
            zonal_principal = (
                db.query(User)
                .filter(User.institution_id == hosting_inst_id, User.role == RoleEnum.PRINCIPAL.value)
                .first()
            )

        if not zonal_principal or not zonal_principal.email:
            logger.warning(f"TRIG-06: No Zonal Principal found for event {event.id} (Zone {event.zone_id})")
            return notifications

        project = registration.project
        subject = f"[PolyTechfest] New Zonal Registration Received: {project.title if project else 'Project'}"
        body = (
            f"Dear Zonal Hosting Principal,\n\n"
            f"A project has successfully registered for the upcoming Zonal Event '{event.name}'.\n"
            f"Project: {project.title if project else 'N/A'} ({project.permanent_project_id if project else 'N/A'})\n"
            f"Institution: {project.institution.name if project and project.institution else 'N/A'}\n"
            f"Registration ID: #{registration.id}\n\n"
            f"PolyTechfest 2026-27 Directorate Portal"
        )
        ref = f"reg:{registration.id}:trig06"
        n = NotificationService.create_and_send_notification(
            db=db,
            event_trigger="TRIG-06",
            recipient_email=zonal_principal.email,
            recipient_phone=None,
            recipient_name=zonal_principal.full_name,
            recipient_user_id=zonal_principal.id,
            subject=subject,
            body=body,
            reference_id=ref,
            edition_id=event.edition_id,
            channel="EMAIL",
        )
        notifications.append(n)
        return notifications

    # TRIG-07: Jury assigned to project -> Recipient: Assigned Juror
    @staticmethod
    def trigger_07_jury_assigned(db: Session, assignment: JuryAssignment, base_url: str = "") -> List[Notification]:
        notifications = []
        juror = assignment.jury_user
        if not juror or not juror.email:
            return notifications

        project = assignment.project
        event = assignment.event
        subject = f"[PolyTechfest] Jury Evaluation Assignment: {project.title if project else 'Project'}"
        body = (
            f"Dear Juror {juror.full_name},\n\n"
            f"You have been assigned to evaluate the following project at '{event.name if event else 'the event'}':\n"
            f"Project: {project.title if project else 'N/A'} ({project.permanent_project_id if project else 'N/A'})\n"
            f"Discipline: {project.discipline if project else 'N/A'}\n\n"
            f"Please log in to your Jury Scoring Pad to evaluate the project according to the 110-mark rubric.\n\n"
            f"PolyTechfest 2026-27 Directorate Portal"
        )
        ref = f"assign:{assignment.id}:trig07"
        n = NotificationService.create_and_send_notification(
            db=db,
            event_trigger="TRIG-07",
            recipient_email=juror.email,
            recipient_phone=None,
            recipient_name=juror.full_name,
            recipient_user_id=juror.id,
            subject=subject,
            body=body,
            reference_id=ref,
            edition_id=event.edition_id if event else None,
            channel="EMAIL",
        )
        notifications.append(n)
        return notifications

    # TRIG-08: Project qualifies for state event -> Recipients: HoS, Principal, Team
    @staticmethod
    def trigger_08_state_qualified(db: Session, registration: EventRegistration, base_url: str = "") -> List[Notification]:
        notifications = []
        project = registration.project
        if not project:
            return notifications
        ref = f"reg:{registration.id}:trig08"

        # 1. Principal
        principal = (
            db.query(User)
            .filter(User.institution_id == project.institution_id, User.role == RoleEnum.PRINCIPAL.value)
            .first()
        )
        if principal and principal.email:
            subject = f"[PolyTechfest] Project Qualified for State Grand Finale: {project.title}"
            body = (
                f"Dear Principal,\n\n"
                f"We are proud to inform you that '{project.title}' ({project.permanent_project_id}) "
                f"from your institution has officially qualified for the State Grand Finale 2026-27.\n\n"
                f"PolyTechfest 2026-27 Directorate Portal"
            )
            n = NotificationService.create_and_send_notification(
                db=db,
                event_trigger="TRIG-08",
                recipient_email=principal.email,
                recipient_phone=None,
                recipient_name=principal.full_name,
                recipient_user_id=principal.id,
                subject=subject,
                body=body,
                reference_id=f"{ref}:principal:{principal.id}",
                edition_id=project.edition_id,
                channel="EMAIL",
            )
            notifications.append(n)

        # 2. HoS
        if project.hos_user and project.hos_user.email:
            subject = f"[PolyTechfest] Project Qualified for State Grand Finale: {project.title}"
            body = (
                f"Dear {project.hos_user.full_name},\n\n"
                f"Congratulations! Project '{project.title}' ({project.permanent_project_id}) "
                f"has qualified for the State Grand Finale.\n"
                f"Please ensure state event registration is completed during the open window.\n\n"
                f"PolyTechfest 2026-27 Directorate Portal"
            )
            n = NotificationService.create_and_send_notification(
                db=db,
                event_trigger="TRIG-08",
                recipient_email=project.hos_user.email,
                recipient_phone=None,
                recipient_name=project.hos_user.full_name,
                recipient_user_id=project.hos_user.id,
                subject=subject,
                body=body,
                reference_id=f"{ref}:hos:{project.hos_user.id}",
                edition_id=project.edition_id,
                channel="EMAIL",
            )
            notifications.append(n)

        # 3. Mentor & Students
        mentor = db.query(Mentor).filter(Mentor.project_id == project.id).first()
        if mentor and mentor.email:
            subject = f"[PolyTechfest] Qualified for State Grand Finale: {project.title}"
            body = (
                f"Dear {mentor.full_name},\n\n"
                f"Your guided project '{project.title}' has qualified for the State Grand Finale!\n\n"
                f"PolyTechfest 2026-27 Directorate Portal"
            )
            n = NotificationService.create_and_send_notification(
                db=db,
                event_trigger="TRIG-08",
                recipient_email=mentor.email,
                recipient_phone=mentor.phone,
                recipient_name=mentor.full_name,
                recipient_user_id=None,
                subject=subject,
                body=body,
                reference_id=f"{ref}:mentor:{mentor.id}",
                edition_id=project.edition_id,
                channel="EMAIL",
            )
            notifications.append(n)

        students = db.query(StudentMember).filter(StudentMember.project_id == project.id).all()
        for s in students:
            if s.email:
                subject = f"[PolyTechfest] You Qualified for State Grand Finale: {project.title}"
                body = (
                    f"Dear {s.full_name},\n\n"
                    f"Congratulations! Your team project '{project.title}' has qualified for the State Grand Finale!\n\n"
                    f"PolyTechfest 2026-27 Directorate Portal"
                )
                n = NotificationService.create_and_send_notification(
                    db=db,
                    event_trigger="TRIG-08",
                    recipient_email=s.email,
                    recipient_phone=s.phone,
                    recipient_name=s.full_name,
                    recipient_user_id=None,
                    subject=subject,
                    body=body,
                    reference_id=f"{ref}:student:{s.id}",
                    edition_id=project.edition_id,
                    channel="EMAIL",
                )
                notifications.append(n)

        return notifications

    # TRIG-09: State registration confirmed -> Recipients: Team and mentor
    @staticmethod
    def trigger_09_state_registered(db: Session, registration: EventRegistration, base_url: str = "") -> List[Notification]:
        notifications = []
        project = registration.project
        event = registration.event
        if not project:
            return notifications
        ref = f"reg:{registration.id}:trig09"

        # Mentor
        mentor = db.query(Mentor).filter(Mentor.project_id == project.id).first()
        if mentor and mentor.email:
            subject = f"[PolyTechfest] State Grand Finale Registration Confirmed: {project.title}"
            body = (
                f"Dear {mentor.full_name},\n\n"
                f"Your team's registration for the State Grand Finale '{event.name if event else ''}' is confirmed.\n"
                f"Project: {project.title} ({project.permanent_project_id})\n\n"
                f"PolyTechfest 2026-27 Directorate Portal"
            )
            n = NotificationService.create_and_send_notification(
                db=db,
                event_trigger="TRIG-09",
                recipient_email=mentor.email,
                recipient_phone=mentor.phone,
                recipient_name=mentor.full_name,
                recipient_user_id=None,
                subject=subject,
                body=body,
                reference_id=f"{ref}:mentor:{mentor.id}",
                edition_id=project.edition_id,
                channel="EMAIL",
            )
            notifications.append(n)

        # Students
        students = db.query(StudentMember).filter(StudentMember.project_id == project.id).all()
        for s in students:
            if s.email:
                subject = f"[PolyTechfest] State Registration Confirmed: {project.title}"
                body = (
                    f"Dear {s.full_name},\n\n"
                    f"Your registration for the State Grand Finale has been confirmed!\n"
                    f"Project: {project.title} ({project.permanent_project_id})\n\n"
                    f"PolyTechfest 2026-27 Directorate Portal"
                )
                n = NotificationService.create_and_send_notification(
                    db=db,
                    event_trigger="TRIG-09",
                    recipient_email=s.email,
                    recipient_phone=s.phone,
                    recipient_name=s.full_name,
                    recipient_user_id=None,
                    subject=subject,
                    body=body,
                    reference_id=f"{ref}:student:{s.id}",
                    edition_id=project.edition_id,
                    channel="EMAIL",
                )
                notifications.append(n)

        return notifications

    # TRIG-10: Official awards and certificates published -> Recipients: Awardees, mentors, Principals
    @staticmethod
    def trigger_10_awards_published(db: Session, event: Event, base_url: str = "") -> List[Notification]:
        notifications = []
        awards = db.query(EventAward).filter(EventAward.event_id == event.id).all()
        for award in awards:
            project = award.project
            if not project:
                continue
            ref = f"event:{event.id}:award:{award.id}:trig10"

            # 1. Principal
            principal = (
                db.query(User)
                .filter(User.institution_id == project.institution_id, User.role == RoleEnum.PRINCIPAL.value)
                .first()
            )
            if principal and principal.email:
                subject = f"[PolyTechfest] Official Award Announcement: {award.award_name} - {project.title}"
                body = (
                    f"Dear Principal,\n\n"
                    f"Official competition results and awards have been published for '{event.name}'.\n"
                    f"Project '{project.title}' from your institution has won: {award.award_name}!\n"
                    f"Digital certificates are now available for download.\n\n"
                    f"PolyTechfest 2026-27 Directorate Portal"
                )
                n = NotificationService.create_and_send_notification(
                    db=db,
                    event_trigger="TRIG-10",
                    recipient_email=principal.email,
                    recipient_phone=None,
                    recipient_name=principal.full_name,
                    recipient_user_id=principal.id,
                    subject=subject,
                    body=body,
                    reference_id=f"{ref}:principal:{principal.id}",
                    edition_id=project.edition_id,
                    channel="EMAIL",
                )
                notifications.append(n)

            # 2. Mentor
            mentor = db.query(Mentor).filter(Mentor.project_id == project.id).first()
            if mentor and mentor.email:
                subject = f"[PolyTechfest] Official Award Announcement: {award.award_name}"
                body = (
                    f"Dear {mentor.full_name},\n\n"
                    f"Congratulations! Your guided project '{project.title}' has won: {award.award_name}!\n"
                    f"Official certificates are now available for download from the portal.\n\n"
                    f"PolyTechfest 2026-27 Directorate Portal"
                )
                n = NotificationService.create_and_send_notification(
                    db=db,
                    event_trigger="TRIG-10",
                    recipient_email=mentor.email,
                    recipient_phone=mentor.phone,
                    recipient_name=mentor.full_name,
                    recipient_user_id=None,
                    subject=subject,
                    body=body,
                    reference_id=f"{ref}:mentor:{mentor.id}",
                    edition_id=project.edition_id,
                    channel="EMAIL",
                )
                notifications.append(n)

            # 3. Students
            students = db.query(StudentMember).filter(StudentMember.project_id == project.id).all()
            for s in students:
                if s.email:
                    subject = f"[PolyTechfest] Award & Certificate Published: {award.award_name}"
                    body = (
                        f"Dear {s.full_name},\n\n"
                        f"Hearty congratulations! Your team project '{project.title}' has been awarded: {award.award_name}!\n"
                        f"Your digital certificate of merit/winner is now available on the PolyTechfest portal.\n\n"
                        f"PolyTechfest 2026-27 Directorate Portal"
                    )
                    n = NotificationService.create_and_send_notification(
                        db=db,
                        event_trigger="TRIG-10",
                        recipient_email=s.email,
                        recipient_phone=s.phone,
                        recipient_name=s.full_name,
                        recipient_user_id=None,
                        subject=subject,
                        body=body,
                        reference_id=f"{ref}:student:{s.id}",
                        edition_id=project.edition_id,
                        channel="EMAIL",
                    )
                    notifications.append(n)

        return notifications

    # -------------------------------------------------------------------------
    # Validator Role & Workflow Notification Triggers (Step 1)
    # -------------------------------------------------------------------------

    # TRIG-VAL-01: Validator assigned to project -> Recipient: Validator
    @staticmethod
    def trigger_validator_assigned(db: Session, assignment, base_url: str = "") -> List[Notification]:
        notifications = []
        validator = assignment.validator_user
        if not validator or not validator.email:
            return notifications

        project = assignment.project
        pid = project.permanent_project_id or f"PID-{project.id}" if project else "Project"
        subject = f"[PolyTechfest] Project Assigned for Technical Validation: {project.title if project else ''} ({pid})"
        body = (
            f"Dear {validator.full_name},\n\n"
            f"A project has been assigned to you for technical validation review:\n"
            f"Project: {project.title if project else 'N/A'} ({pid})\n"
            f"Institution: {project.institution.name if project and project.institution else 'N/A'}\n"
            f"Discipline: {project.discipline if project else 'N/A'}\n\n"
            f"Please log in to your Validator Dashboard to review project details and record your decision.\n\n"
            f"PolyTechfest 2026-27 Directorate Portal"
        )
        ref = f"assign:{assignment.id}:trigval01"
        n = NotificationService.create_and_send_notification(
            db=db,
            event_trigger="TRIG-VAL-ASSIGN",
            recipient_email=validator.email,
            recipient_phone=None,
            recipient_name=validator.full_name,
            recipient_user_id=validator.id,
            subject=subject,
            body=body,
            reference_id=ref,
            edition_id=project.edition_id if project else None,
            channel="EMAIL",
        )
        notifications.append(n)
        return notifications

    # TRIG-VAL-02: Validator returns project for correction -> Recipient: HoS
    @staticmethod
    def trigger_validator_returned(db: Session, project: Project, remarks: str, base_url: str = "") -> List[Notification]:
        notifications = []
        if not project.hos_user or not project.hos_user.email:
            return notifications

        pid = project.permanent_project_id or f"PID-{project.id}"
        subject = f"[PolyTechfest] Project Returned by Technical Validator: {project.title} ({pid})"
        body = (
            f"Dear {project.hos_user.full_name},\n\n"
            f"Your project '{project.title}' ({pid}) has been reviewed by the technical Validator and returned for correction.\n\n"
            f"Validator Remarks:\n{remarks}\n\n"
            f"Please revise the project details as requested and resubmit. Your resubmission will route directly back to the assigned Validator.\n\n"
            f"PolyTechfest 2026-27 Directorate Portal"
        )
        ref = f"project:{project.id}:trigvalret:{datetime.now(timezone.utc).strftime('%Y%m%d%H%M')}"
        n = NotificationService.create_and_send_notification(
            db=db,
            event_trigger="TRIG-VAL-RETURN",
            recipient_email=project.hos_user.email,
            recipient_phone=None,
            recipient_name=project.hos_user.full_name,
            recipient_user_id=project.hos_user.id,
            subject=subject,
            body=body,
            reference_id=ref,
            edition_id=project.edition_id,
            channel="EMAIL",
        )
        notifications.append(n)
        return notifications

    # TRIG-VAL-03: HoS resubmits project for validation -> Recipient: Assigned Validator
    @staticmethod
    def trigger_validator_resubmitted(db: Session, project: Project, base_url: str = "") -> List[Notification]:
        notifications = []
        if not project.assigned_validator_id:
            return notifications

        validator = db.query(User).filter(User.id == project.assigned_validator_id).first()
        if not validator or not validator.email:
            return notifications

        pid = project.permanent_project_id or f"PID-{project.id}"
        subject = f"[PolyTechfest] Corrected Project Resubmitted for Validation: {project.title} ({pid})"
        body = (
            f"Dear {validator.full_name},\n\n"
            f"The corrected project proposal '{project.title}' ({pid}) has been resubmitted by HoS for your re-review.\n\n"
            f"Please log in to your Validator Dashboard to review the updated details.\n\n"
            f"PolyTechfest 2026-27 Directorate Portal"
        )
        ref = f"project:{project.id}:trigvalresub:{datetime.now(timezone.utc).strftime('%Y%m%d%H%M')}"
        n = NotificationService.create_and_send_notification(
            db=db,
            event_trigger="TRIG-VAL-RESUBMIT",
            recipient_email=validator.email,
            recipient_phone=None,
            recipient_name=validator.full_name,
            recipient_user_id=validator.id,
            subject=subject,
            body=body,
            reference_id=ref,
            edition_id=project.edition_id,
            channel="EMAIL",
        )
        notifications.append(n)
        return notifications

    # TRIG-VAL-04: Validator approves project -> Recipients: HoS, Mentor, Students
    @staticmethod
    def trigger_validator_approved(db: Session, project: Project, base_url: str = "") -> List[Notification]:
        notifications = []
        pid = project.permanent_project_id or f"PID-{project.id}"
        ref = f"project:{project.id}:trigvalappr"

        # 1. HoS
        if project.hos_user and project.hos_user.email:
            subject = f"[PolyTechfest] Project Approved for Development: {project.title} ({pid})"
            body = (
                f"Dear {project.hos_user.full_name},\n\n"
                f"Great news! Your project proposal '{project.title}' ({pid}) has been officially APPROVED by the technical Validator.\n\n"
                f"Status: Approved for Development.\n"
                f"The team is now cleared to construct the prototype and submit weekly progress milestones.\n\n"
                f"PolyTechfest 2026-27 Directorate Portal"
            )
            n = NotificationService.create_and_send_notification(
                db=db,
                event_trigger="TRIG-VAL-APPROVE",
                recipient_email=project.hos_user.email,
                recipient_phone=None,
                recipient_name=project.hos_user.full_name,
                recipient_user_id=project.hos_user.id,
                subject=subject,
                body=body,
                reference_id=f"{ref}:hos:{project.hos_user.id}",
                edition_id=project.edition_id,
                channel="EMAIL",
            )
            notifications.append(n)

        # 2. Mentor
        mentor = db.query(Mentor).filter(Mentor.project_id == project.id).first()
        if mentor and mentor.email:
            subject = f"[PolyTechfest] Project Approved for Development: {project.title} ({pid})"
            body = (
                f"Dear {mentor.full_name},\n\n"
                f"Project '{project.title}' ({pid}) has passed institutional and technical validation approval.\n"
                f"Development is now officially authorized.\n\n"
                f"PolyTechfest 2026-27 Directorate Portal"
            )
            n = NotificationService.create_and_send_notification(
                db=db,
                event_trigger="TRIG-VAL-APPROVE",
                recipient_email=mentor.email,
                recipient_phone=mentor.phone,
                recipient_name=mentor.full_name,
                recipient_user_id=None,
                subject=subject,
                body=body,
                reference_id=f"{ref}:mentor:{mentor.id}",
                edition_id=project.edition_id,
                channel="EMAIL",
            )
            notifications.append(n)

        return notifications

    # TRIG-VAL-05: Validator rejects project -> Recipients: HoS, Principal
    @staticmethod
    def trigger_validator_rejected(db: Session, project: Project, remarks: str, base_url: str = "") -> List[Notification]:
        notifications = []
        pid = project.permanent_project_id or f"PID-{project.id}"
        ref = f"project:{project.id}:trigvalrej"

        # 1. HoS
        if project.hos_user and project.hos_user.email:
            subject = f"[PolyTechfest] Project Proposal Rejected by Validator: {project.title} ({pid})"
            body = (
                f"Dear {project.hos_user.full_name},\n\n"
                f"Your project proposal '{project.title}' ({pid}) has been REJECTED by the technical Validator.\n\n"
                f"Rejection Reason:\n{remarks}\n\n"
                f"Status: Rejected by Validator (Terminal).\n\n"
                f"PolyTechfest 2026-27 Directorate Portal"
            )
            n = NotificationService.create_and_send_notification(
                db=db,
                event_trigger="TRIG-VAL-REJECT",
                recipient_email=project.hos_user.email,
                recipient_phone=None,
                recipient_name=project.hos_user.full_name,
                recipient_user_id=project.hos_user.id,
                subject=subject,
                body=body,
                reference_id=f"{ref}:hos:{project.hos_user.id}",
                edition_id=project.edition_id,
                channel="EMAIL",
            )
            notifications.append(n)

        # 2. Principal
        principal = (
            db.query(User)
            .filter(User.institution_id == project.institution_id, User.role == RoleEnum.PRINCIPAL.value)
            .first()
        )
        if principal and principal.email:
            subject = f"[PolyTechfest] Project Rejected by Validator: {project.title} ({pid})"
            body = (
                f"Dear Principal,\n\n"
                f"Project '{project.title}' ({pid}) from your institution was rejected by the technical Validator.\n"
                f"Reason: {remarks}\n\n"
                f"PolyTechfest 2026-27 Directorate Portal"
            )
            n = NotificationService.create_and_send_notification(
                db=db,
                event_trigger="TRIG-VAL-REJECT",
                recipient_email=principal.email,
                recipient_phone=None,
                recipient_name=principal.full_name,
                recipient_user_id=principal.id,
                subject=subject,
                body=body,
                reference_id=f"{ref}:principal:{principal.id}",
                edition_id=project.edition_id,
                channel="EMAIL",
            )
            notifications.append(n)

        return notifications

    # TRIG-VAL-06: Allocation failure alert -> Recipient: Admins
    @staticmethod
    def trigger_validator_allocation_failed(db: Session, project: Project, base_url: str = "") -> List[Notification]:
        notifications = []
        admins = db.query(User).filter(User.role.in_([RoleEnum.SUPER_ADMIN.value, RoleEnum.ADMIN.value]), User.is_active == True).all()
        pid = project.permanent_project_id or f"PID-{project.id}"
        ref = f"project:{project.id}:trigvalallocfail"

        for admin in admins:
            if not admin.email:
                continue
            subject = f"[PolyTechfest ALERT] Validator Allocation Required for Project {pid}"
            body = (
                f"Dear Admin,\n\n"
                f"Project '{project.title}' ({pid}) has been approved by the Principal, but no eligible Validator "
                f"was available in the project's zone for automatic allocation.\n\n"
                f"Status: Pending Validator Assignment.\n"
                f"Please log in to the Admin Dashboard to assign a Validator manually.\n\n"
                f"PolyTechfest 2026-27 Directorate Portal"
            )
            n = NotificationService.create_and_send_notification(
                db=db,
                event_trigger="TRIG-VAL-ALLOC-FAIL",
                recipient_email=admin.email,
                recipient_phone=None,
                recipient_name=admin.full_name,
                recipient_user_id=admin.id,
                subject=subject,
                body=body,
                reference_id=f"{ref}:admin:{admin.id}",
                edition_id=project.edition_id,
                channel="EMAIL",
            )
            notifications.append(n)
        return notifications

    # -------------------------------------------------------------------------
    # Notification Listing with Role-based Scoping
    # -------------------------------------------------------------------------
    @staticmethod
    def list_notifications(
        db: Session,
        user: User,
        trigger_filter: Optional[str] = None,
        status_filter: Optional[str] = None,
        limit: int = 100,
        offset: int = 0,
    ) -> List[Notification]:
        query = db.query(Notification)

        # Scope enforcement
        if user.role in [RoleEnum.SUPER_ADMIN.value, RoleEnum.ADMIN.value, RoleEnum.STATE_DIRECTOR.value]:
            pass  # Statewide
        elif user.role == RoleEnum.PRINCIPAL.value:
            # Notifications targeting principal, or students/mentors belonging to principal's institution
            query = query.filter(
                or_(
                    Notification.recipient_user_id == user.id,
                    Notification.recipient_email == user.email,
                    Notification.recipient_user_id.in_(
                        db.query(User.id).filter(User.institution_id == user.institution_id).subquery()
                    ),
                )
            )
        elif user.role == RoleEnum.ZONAL_PRINCIPAL.value:
            # Notifications targeting this zonal principal or in their zone
            query = query.filter(
                or_(
                    Notification.recipient_user_id == user.id,
                    Notification.recipient_email == user.email,
                )
            )
        else:
            # Regular user (HoS, Mentor, Student, Juror) only sees notifications sent to them
            query = query.filter(
                or_(
                    Notification.recipient_user_id == user.id,
                    Notification.recipient_email == user.email,
                )
            )

        if trigger_filter:
            query = query.filter(Notification.event_trigger == trigger_filter.strip().upper())
        if status_filter:
            query = query.filter(Notification.status == status_filter.strip().upper())

        return query.order_by(desc(Notification.created_at)).offset(offset).limit(limit).all()
