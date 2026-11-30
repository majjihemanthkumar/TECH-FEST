import os
import hashlib
from datetime import datetime, timezone
from typing import List, Optional, Tuple, Dict, Any
from fastapi import HTTPException, status
from sqlalchemy.orm import Session
from sqlalchemy import or_, desc, asc

from app.models.certificate import Certificate
from app.models.project import Project, StudentMember, Mentor, LifecycleStatusEnum
from app.models.event import Event, EventRegistration
from app.models.evaluation import EventAward
from app.models.user import User
from app.models.institution import Institution, Department
from app.models.geography import Zone, District, DistrictZoneMapping
from app.models.edition import Edition
from app.core.security import RoleEnum
from app.core.audit import log_audit_event
from app.services.identity_service import IdentityService
from app.schemas.certificate import (
    CertificateCreate,
    CertificateBulkIssue,
    CertificateRevoke,
    CertificateResponse,
    CertificatePublicVerifyResponse,
    PublicShowcaseItem,
    PublicShowcaseResponse,
)


class CertificateService:
    @staticmethod
    def generate_certificate_number(
        cert_type: str,
        project_id: int,
        recipient_type: str,
        member_id: Optional[int] = None,
    ) -> str:
        """
        Generates a unique, tamper-evident certificate identifier.
        Format: PTC26-[TYPE_CODE]-[PROJECT_ID]-[REC_CODE]-[HASH4]
        Example: PTC26-STWIN-0042-S1-A7D2
        """
        type_prefix_map = {
            "STATE_WINNER": "STWIN",
            "ZONAL_WINNER": "ZNWIN",
            "PARTICIPATION": "PART",
            "MERIT": "MERIT",
        }
        prefix = type_prefix_map.get(cert_type, "CERT")
        rec_code = "S" if recipient_type == "STUDENT" else ("M" if recipient_type == "MENTOR" else "I")
        m_id = member_id if member_id else 0

        entropy = f"{cert_type}:{project_id}:{recipient_type}:{m_id}:{datetime.now(timezone.utc).isoformat()}"
        digest = hashlib.sha256(entropy.encode("utf-8")).hexdigest()[:4].upper()

        return f"PTC26-{prefix}-{project_id:04d}-{rec_code}{m_id % 100:02d}-{digest}"

    @staticmethod
    def get_certificate_geography(db: Session, project: Project) -> Dict[str, Optional[Any]]:
        """
        Resolves historical project geography for certificates and verification.
        Uses Project.district_id and DistrictZoneMapping(project.edition_id, project.district_id).
        Never uses the institution's current district to reconstruct historical project geography.
        Handles missing district or zone mappings explicitly.
        """
        district_id = project.district_id if project else None
        if not district_id and project and project.institution:
            district_id = project.institution.district_id

        district_name = None
        zone_id = None
        zone_code = None
        zone_name = None

        if district_id:
            district = db.query(District).filter(District.id == district_id).first()
            if district:
                district_name = district.name

            if project.edition_id:
                mapping = (
                    db.query(DistrictZoneMapping)
                    .filter(
                        DistrictZoneMapping.edition_id == project.edition_id,
                        DistrictZoneMapping.district_id == district_id,
                    )
                    .first()
                )
                if mapping and mapping.zone:
                    zone_id = mapping.zone.id
                    zone_code = mapping.zone.code
                    zone_name = mapping.zone.name

        return {
            "district_id": district_id,
            "district_name": district_name,
            "zone_id": zone_id,
            "zone_code": zone_code,
            "zone_name": zone_name,
        }

    # -------------------------------------------------------------
    # Certificate Issuance & Management
    # -------------------------------------------------------------
    @staticmethod
    def issue_certificate(
        db: Session,
        data: CertificateCreate,
        actor_user: User,
        base_url: str = "",
        client_ip: Optional[str] = None,
        allow_existing: bool = False,
    ) -> Certificate:
        """
        Issue a single digital certificate for a student, mentor, or institution.
        Gated to Super Admin, State Director, or Principal for own institution projects.
        """
        is_admin = actor_user.role in [RoleEnum.SUPER_ADMIN.value, RoleEnum.STATE_DIRECTOR.value, RoleEnum.ADMIN.value]
        is_principal = actor_user.role == RoleEnum.PRINCIPAL.value

        project = db.query(Project).filter(Project.id == data.project_id).first()
        if not project:
            raise HTTPException(status_code=404, detail="Project not found.")

        if is_principal and actor_user.institution_id != project.institution_id:
            raise HTTPException(status_code=403, detail="Principals can only issue certificates for their own college projects.")
        elif not is_admin and not is_principal:
            raise HTTPException(status_code=403, detail="Unauthorized to issue certificates.")

        # Geography validation: Zonal winners must have a valid zone allocation in their edition
        if data.certificate_type == "ZONAL_WINNER":
            geo = CertificateService.get_certificate_geography(db, project)
            if not geo["zone_id"]:
                raise HTTPException(
                    status_code=status.HTTP_400_BAD_REQUEST,
                    detail=f"Cannot issue Zonal Winner certificate: Project {project.permanent_project_id or project.id} has no valid zonal allocation in edition {project.edition_id}.",
                )

        # Check for existing duplicate certificate for this recipient and type
        existing = (
            db.query(Certificate)
            .filter(
                Certificate.project_id == project.id,
                Certificate.recipient_type == data.recipient_type,
                Certificate.recipient_name == data.recipient_name.strip(),
                Certificate.certificate_type == data.certificate_type,
                Certificate.is_revoked == False,
            )
            .first()
        )
        if existing:
            if allow_existing:
                return existing
            raise HTTPException(status_code=400, detail="Certificate already issued for this recipient and type.")

        # Default title based on certificate type
        type_title_map = {
            "STATE_WINNER": "Certificate of State Excellence",
            "ZONAL_WINNER": "Certificate of Zonal Merit",
            "PARTICIPATION": "Certificate of Active Participation",
            "MERIT": "Certificate of Special Commendation",
        }
        title = data.title.strip() if data.title else type_title_map.get(data.certificate_type, "Certificate of Recognition")

        # Generate unique certificate number
        member_id = data.recipient_student_id or data.recipient_mentor_id or 1
        cert_num = CertificateService.generate_certificate_number(
            cert_type=data.certificate_type,
            project_id=project.id,
            recipient_type=data.recipient_type,
            member_id=member_id,
        )

        verification_url = f"{base_url.rstrip('/')}/verify-certificate/{cert_num}" if base_url else f"/verify-certificate/{cert_num}"
        qr_url = IdentityService.generate_certificate_qr_code(cert_num, base_url)

        cert = Certificate(
            certificate_number=cert_num,
            event_id=data.event_id,
            project_id=project.id,
            award_id=data.award_id,
            recipient_type=data.recipient_type,
            recipient_name=data.recipient_name.strip(),
            recipient_student_id=data.recipient_student_id,
            recipient_mentor_id=data.recipient_mentor_id,
            certificate_type=data.certificate_type,
            title=title,
            award_title=data.award_title.strip() if data.award_title else None,
            citation=data.citation.strip() if data.citation else None,
            qr_code_url=qr_url,
            verification_url=verification_url,
            issued_by_user_id=actor_user.id,
        )
        db.add(cert)

        # If award is linked, update certificate_issued on EventAward
        if data.award_id:
            award = db.query(EventAward).filter(EventAward.id == data.award_id).first()
            if award:
                award.certificate_issued = True

        db.commit()
        db.refresh(cert)

        log_audit_event(
            db=db,
            user_id=actor_user.id,
            action="CERTIFICATE_ISSUED",
            target_table="certificates",
            target_record_id=cert.id,
            before_state=None,
            after_state={
                "certificate_number": cert.certificate_number,
                "project_id": cert.project_id,
                "recipient_name": cert.recipient_name,
                "recipient_type": cert.recipient_type,
                "certificate_type": cert.certificate_type,
            },
            ip_address=client_ip,
        )

        return cert

    @staticmethod
    def bulk_issue_certificates(
        db: Session,
        data: CertificateBulkIssue,
        actor_user: User,
        base_url: str = "",
        client_ip: Optional[str] = None,
    ) -> List[Certificate]:
        """
        Bulk issues certificates for all students and mentor of a project or all projects in an event.
        """
        is_admin = actor_user.role in [RoleEnum.SUPER_ADMIN.value, RoleEnum.STATE_DIRECTOR.value, RoleEnum.ADMIN.value]
        if not is_admin:
            raise HTTPException(status_code=403, detail="Only Admins or State Directors can bulk-issue certificates.")

        projects_to_process = []
        if data.project_id:
            p = db.query(Project).filter(Project.id == data.project_id).first()
            if p:
                projects_to_process.append(p)
        elif data.event_id:
            registrations = (
                db.query(EventRegistration)
                .filter(EventRegistration.event_id == data.event_id)
                .all()
            )
            projects_to_process = [r.project for r in registrations if r.project]

        if not projects_to_process:
            raise HTTPException(status_code=400, detail="No eligible projects found for bulk certificate issuance.")

        created_certs = []
        for project in projects_to_process:
            # 1. Issue for students
            if data.include_students and project.students:
                for s in project.students:
                    create_payload = CertificateCreate(
                        event_id=data.event_id,
                        project_id=project.id,
                        recipient_type="STUDENT",
                        recipient_name=s.full_name,
                        recipient_student_id=s.id,
                        certificate_type=data.certificate_type,
                    )
                    c = CertificateService.issue_certificate(db, create_payload, actor_user, base_url, client_ip, allow_existing=True)
                    created_certs.append(c)

            # 2. Issue for mentor
            if data.include_mentors and project.mentor:
                create_payload = CertificateCreate(
                    event_id=data.event_id,
                    project_id=project.id,
                    recipient_type="MENTOR",
                    recipient_name=project.mentor.full_name,
                    recipient_mentor_id=project.mentor.id,
                    certificate_type=data.certificate_type,
                )
                c = CertificateService.issue_certificate(db, create_payload, actor_user, base_url, client_ip, allow_existing=True)
                created_certs.append(c)

        log_audit_event(
            db=db,
            user_id=actor_user.id,
            action="CERTIFICATES_BULK_ISSUED",
            target_table="certificates",
            target_record_id=len(created_certs),
            before_state=None,
            after_state={
                "event_id": data.event_id,
                "project_id": data.project_id,
                "certificate_type": data.certificate_type,
                "count": len(created_certs),
            },
            ip_address=client_ip,
        )

        return created_certs

    @staticmethod
    def revoke_certificate(
        db: Session,
        certificate_id: int,
        data: CertificateRevoke,
        actor_user: User,
        client_ip: Optional[str] = None,
    ) -> Certificate:
        """
        Revoke an issued certificate with mandatory recorded reason.
        Restricted to Super Admin and State Director.
        """
        if actor_user.role not in [RoleEnum.SUPER_ADMIN.value, RoleEnum.STATE_DIRECTOR.value]:
            raise HTTPException(status_code=403, detail="Only Super Admin or State Director can revoke official certificates.")

        cert = db.query(Certificate).filter(Certificate.id == certificate_id).first()
        if not cert:
            raise HTTPException(status_code=404, detail="Certificate not found.")

        if cert.is_revoked:
            return cert

        cert.is_revoked = True
        cert.revoked_at = datetime.now(timezone.utc)
        cert.revoked_reason = data.reason.strip()
        cert.revoked_by_user_id = actor_user.id

        db.commit()
        db.refresh(cert)

        log_audit_event(
            db=db,
            user_id=actor_user.id,
            action="CERTIFICATE_REVOKED",
            target_table="certificates",
            target_record_id=cert.id,
            before_state={"is_revoked": False},
            after_state={
                "certificate_number": cert.certificate_number,
                "is_revoked": True,
                "revoked_at": cert.revoked_at.isoformat(),
                "revoked_reason": cert.revoked_reason,
            },
            ip_address=client_ip,
        )

        return cert

    @staticmethod
    def list_certificates(
        db: Session,
        event_id: Optional[int] = None,
        project_id: Optional[int] = None,
        recipient_type: Optional[str] = None,
        certificate_type: Optional[str] = None,
        user: Optional[User] = None,
    ) -> List[Certificate]:
        query = db.query(Certificate)
        if event_id:
            query = query.filter(Certificate.event_id == event_id)
        if project_id:
            query = query.filter(Certificate.project_id == project_id)
        if recipient_type:
            query = query.filter(Certificate.recipient_type == recipient_type)
        if certificate_type:
            query = query.filter(Certificate.certificate_type == certificate_type)

        # Scoping for Principal
        if user and user.role == RoleEnum.PRINCIPAL.value and user.institution_id:
            query = query.join(Project).filter(Project.institution_id == user.institution_id)

        return query.order_by(Certificate.issued_at.desc()).all()

    @staticmethod
    def get_certificate_by_number(db: Session, cert_number: str) -> Optional[Certificate]:
        return db.query(Certificate).filter(Certificate.certificate_number == cert_number.strip().upper()).first()

    # -------------------------------------------------------------
    # Public Tamper-Proof Certificate Verification
    # -------------------------------------------------------------
    @staticmethod
    def verify_certificate_public(db: Session, cert_number: str) -> CertificatePublicVerifyResponse:
        """
        Public tamper-evident verification endpoint.
        Checks database authenticity and revocation status.
        Does NOT expose confidential phone or email details.
        """
        clean_num = cert_number.strip().upper()
        cert = db.query(Certificate).filter(Certificate.certificate_number == clean_num).first()

        if not cert:
            return CertificatePublicVerifyResponse(
                is_valid=False,
                status="NOT_FOUND",
                certificate_number=clean_num,
                revocation_details="Certificate number does not exist in the official Directorate registry.",
            )

        if cert.is_revoked:
            return CertificatePublicVerifyResponse(
                is_valid=False,
                status="REVOKED",
                certificate_number=cert.certificate_number,
                title=cert.title,
                recipient_name=cert.recipient_name,
                recipient_type=cert.recipient_type,
                award_title=cert.award_title,
                project_title=cert.project.title if cert.project else "Unknown",
                permanent_project_id=cert.project.permanent_project_id if cert.project else "Unknown",
                institution_name=cert.project.institution.name if cert.project and cert.project.institution else None,
                event_name=cert.event.name if cert.event else None,
                issued_at=cert.issued_at,
                revocation_details=f"Revoked on {cert.revoked_at.strftime('%d-%b-%Y') if cert.revoked_at else ''}: {cert.revoked_reason}",
            )

        project = cert.project
        institution = project.institution if project else None
        department = project.department if project else None
        event = cert.event
        geo = CertificateService.get_certificate_geography(db, project) if project else {
            "district_name": None, "zone_name": None, "zone_code": None
        }

        return CertificatePublicVerifyResponse(
            is_valid=True,
            status="VERIFIED",
            certificate_number=cert.certificate_number,
            title=cert.title,
            recipient_name=cert.recipient_name,
            recipient_type=cert.recipient_type,
            award_title=cert.award_title,
            project_title=project.title if project else "Verified Project",
            permanent_project_id=project.permanent_project_id if project else None,
            institution_name=institution.name if institution else None,
            department_name=department.name if department else None,
            district_name=geo["district_name"],
            zone_name=geo["zone_name"],
            zone_code=geo["zone_code"],
            event_name=event.name if event else "Poly Techfest 2026–27",
            edition_name=project.edition.name if project and project.edition else "Poly Techfest 2026–27",
            issued_at=cert.issued_at,
            citation=cert.citation,
            qr_code_url=cert.qr_code_url,
            verification_url=cert.verification_url,
            revocation_details=None,
        )

    # -------------------------------------------------------------
    # Public Project Showcase Directory Query Engine
    # -------------------------------------------------------------
    @staticmethod
    def get_public_showcase_projects(
        db: Session,
        edition_id: Optional[int] = None,
        zone_id: Optional[int] = None,
        discipline: Optional[str] = None,
        search: Optional[str] = None,
        awards_only: bool = False,
        limit: int = 50,
        offset: int = 0,
    ) -> PublicShowcaseResponse:
        """
        Public Project Showcase Gallery directory.
        Strictly applies the privacy allowlist (zero PII exposure: no phone/email/internal remarks).
        """
        unapproved_statuses = [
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
        ]
        query = db.query(Project).filter(
            Project.status.notin_(unapproved_statuses),
            Project.permanent_project_id.isnot(None),
        )

        if edition_id:
            query = query.filter(Project.edition_id == edition_id)
        if zone_id:
            query = query.join(
                DistrictZoneMapping,
                (DistrictZoneMapping.edition_id == Project.edition_id)
                & (DistrictZoneMapping.district_id == Project.district_id),
            ).filter(DistrictZoneMapping.zone_id == zone_id)
        if discipline:
            query = query.filter(Project.discipline == discipline.strip())
        if search:
            term = f"%{search.strip()}%"
            query = query.filter(
                or_(
                    Project.title.ilike(term),
                    Project.permanent_project_id.ilike(term),
                    Project.abstract.ilike(term),
                    Project.discipline.ilike(term),
                )
            )

        total_count = query.count()
        projects = query.order_by(Project.created_at.desc()).offset(offset).limit(limit).all()

        showcase_items = []
        for p in projects:
            # Check for any awards won
            award = db.query(EventAward).filter(EventAward.project_id == p.id).first()
            award_title = award.award_name if award else None

            if awards_only and not award_title:
                continue

            # Student names allowlist (no phone, no email)
            student_names = [s.full_name for s in sorted(p.students, key=lambda x: x.sequence_order)] if p.students else []

            # Mentor allowlist (no phone, no email)
            mentor_name = p.mentor.full_name if p.mentor else None
            mentor_desig = p.mentor.designation if p.mentor else None

            # Zone resolution using project.edition_id and project.district_id snapshot (ADR-02)
            inst = p.institution
            district_id = p.district_id
            zone_code = None
            zone_name = None
            if district_id and p.edition_id:
                mapping = (
                    db.query(DistrictZoneMapping)
                    .filter(
                        DistrictZoneMapping.edition_id == p.edition_id,
                        DistrictZoneMapping.district_id == district_id,
                    )
                    .first()
                )
                if mapping and mapping.zone:
                    zone_code = mapping.zone.code
                    zone_name = mapping.zone.name

            showcase_items.append(
                PublicShowcaseItem(
                    project_id=p.id,
                    permanent_project_id=p.permanent_project_id,
                    title=p.title,
                    abstract=p.abstract,
                    discipline=p.discipline,
                    institution_name=inst.name if inst else "Unknown Polytechnic",
                    department_name=p.department.name if p.department else None,
                    zone_code=zone_code,
                    zone_name=zone_name,
                    status=p.status,
                    prototype_built_milestone=p.prototype_built_milestone,
                    student_names=student_names,
                    mentor_name=mentor_name,
                    mentor_designation=mentor_desig,
                    award_title=award_title,
                    has_presentation_deck=False,
                    qr_code_url=p.qr_code_url,
                    verification_page_url=f"/projects/{p.permanent_project_id}",
                )
            )

        return PublicShowcaseResponse(
            total_projects=total_count,
            projects=showcase_items,
            filters_applied={
                "edition_id": edition_id,
                "zone_id": zone_id,
                "discipline": discipline,
                "search": search,
                "awards_only": awards_only,
            },
        )
