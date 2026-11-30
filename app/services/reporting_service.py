from datetime import datetime, timezone
from typing import List, Optional, Dict, Any
from sqlalchemy.orm import Session, joinedload
from sqlalchemy import func, or_, and_, desc, text, case
from fastapi import HTTPException, status

from app.core.security import RoleEnum
from app.models.edition import Edition
from app.models.geography import Zone, District, DistrictZoneMapping
from app.models.institution import Institution, Department
from app.models.user import User
from app.models.project import Project, LifecycleStatusEnum, StudentMember
from app.models.event import Event, EventRegistration, EventTypeEnum
from app.models.evaluation import JuryAssignment, JuryEvaluation, EventAward, ScoreCorrectionRequest
from app.models.audit import AuditLog
from app.schemas.reporting import (
    StatewideReportResponse,
    ZonalReportResponse,
    InstitutionalReportResponse,
    ZoneMetricItem,
    InstitutionMetricItem,
    DepartmentMetricItem,
    ScoreBandItem,
    AwardMetricItem,
)

PROTOTYPE_READY_STATUSES = [
    LifecycleStatusEnum.FUNCTIONAL_PROTOTYPE_BUILT.value,
    LifecycleStatusEnum.READY_FOR_EXHIBITION.value,
    LifecycleStatusEnum.REGISTERED_FOR_ZONAL_EVENT.value,
    LifecycleStatusEnum.SELECTED_FOR_STATE_EVENT.value,
    LifecycleStatusEnum.REGISTERED_FOR_STATE_EVENT.value,
    LifecycleStatusEnum.COMPLETED.value,
]

APPROVED_STATUSES = [
    LifecycleStatusEnum.APPROVED_FOR_DEVELOPMENT.value,
    LifecycleStatusEnum.UNDER_PROCESS.value,
    LifecycleStatusEnum.PROTOTYPE_IN_PROGRESS.value,
    *PROTOTYPE_READY_STATUSES,
]


class ReportingService:
    @staticmethod
    def _get_active_edition(db: Session, edition_id: Optional[int] = None) -> Edition:
        if edition_id:
            ed = db.query(Edition).filter(Edition.id == edition_id).first()
            if ed:
                return ed
        ed = db.query(Edition).filter(Edition.is_active == True).first()
        if not ed:
            ed = db.query(Edition).first()
        if not ed:
            raise HTTPException(status_code=404, detail="No active competition edition found.")
        return ed

    # -------------------------------------------------------------------------
    # 1. Statewide Analytical Report
    # -------------------------------------------------------------------------
    @staticmethod
    def get_statewide_report(
        db: Session,
        user: User,
        edition_id: Optional[int] = None,
        zone_id: Optional[int] = None,
        department_id: Optional[int] = None,
    ) -> StatewideReportResponse:
        # Authorization check: Super Admin, State Director, Admin
        if user.role not in [RoleEnum.SUPER_ADMIN.value, RoleEnum.STATE_DIRECTOR.value, RoleEnum.ADMIN.value]:
            raise HTTPException(
                status_code=status.HTTP_403_FORBIDDEN,
                detail="Access denied: Statewide reports are restricted to State Directorate and System Admins.",
            )

        edition = ReportingService._get_active_edition(db, edition_id)

        # Base query for projects in edition
        proj_q = db.query(Project).filter(Project.edition_id == edition.id)
        if zone_id:
            proj_q = proj_q.join(
                DistrictZoneMapping,
                (DistrictZoneMapping.edition_id == Project.edition_id)
                & (DistrictZoneMapping.district_id == Project.district_id),
            ).filter(DistrictZoneMapping.zone_id == zone_id)
        if department_id:
            proj_q = proj_q.filter(Project.department_id == department_id)

        all_projects = proj_q.distinct().all()

        total_proposed = len(all_projects)
        total_approved = sum(1 for p in all_projects if p.status in APPROVED_STATUSES)
        total_prototypes = sum(1 for p in all_projects if p.status in PROTOTYPE_READY_STATUSES)

        # Zonal registrations
        zonal_reg_q = (
            db.query(EventRegistration)
            .join(Event, EventRegistration.event_id == Event.id)
            .filter(Event.edition_id == edition.id, Event.event_type == EventTypeEnum.ZONAL.value)
        )
        if zone_id:
            zonal_reg_q = zonal_reg_q.filter(Event.zone_id == zone_id)
        total_zonal_reg = zonal_reg_q.count()

        # State finalists (projects qualified for state event via registration or status)
        qualified_project_ids = set(
            r[0] for r in db.query(EventRegistration.project_id)
            .join(Event, EventRegistration.event_id == Event.id)
            .filter(Event.edition_id == edition.id, EventRegistration.is_qualified_for_state == True)
            .all()
        )
        for p in all_projects:
            if p.status in [LifecycleStatusEnum.SELECTED_FOR_STATE_EVENT.value, LifecycleStatusEnum.REGISTERED_FOR_STATE_EVENT.value]:
                qualified_project_ids.add(p.id)

        state_finalists = len([p for p in all_projects if p.id in qualified_project_ids])

        # Awards conferred
        award_q = db.query(EventAward).join(Event, EventAward.event_id == Event.id).filter(Event.edition_id == edition.id)
        total_awards = award_q.count()

        # Participating institutions
        participating_inst_ids = set(p.institution_id for p in all_projects if p.institution_id)
        total_participating_institutions = len(participating_inst_ids)

        # Zone Breakdown using edition-scoped district mappings (ADR-02)
        zones = db.query(Zone).order_by(Zone.code.asc()).all()
        edition_mappings = (
            db.query(DistrictZoneMapping)
            .filter(DistrictZoneMapping.edition_id == edition.id)
            .all()
        )
        zone_to_districts: Dict[int, set] = {}
        district_to_zone_name: Dict[int, str] = {}
        for m in edition_mappings:
            zone_to_districts.setdefault(m.zone_id, set()).add(m.district_id)
            if m.zone:
                district_to_zone_name[m.district_id] = m.zone.name

        # Batch institution counts per district
        all_institutions = db.query(Institution).all()
        district_to_inst_count: Dict[int, int] = {}
        for inst in all_institutions:
            if inst.district_id:
                district_to_inst_count[inst.district_id] = district_to_inst_count.get(inst.district_id, 0) + 1

        # Batch zonal registrations per zone for requested edition
        zonal_reg_rows = (
            db.query(Event.zone_id, func.count(EventRegistration.id))
            .join(EventRegistration, EventRegistration.event_id == Event.id)
            .filter(Event.edition_id == edition.id, Event.event_type == EventTypeEnum.ZONAL.value)
            .group_by(Event.zone_id)
            .all()
        )
        zone_to_zonal_reg: Dict[int, int] = {r[0]: r[1] for r in zonal_reg_rows if r[0] is not None}

        zone_metrics = []
        for z in zones:
            z_district_ids = zone_to_districts.get(z.id, set())
            total_inst_count = sum(district_to_inst_count.get(did, 0) for did in z_district_ids)

            # Filter projects by project district snapshot in edition (with expand-phase fallback)
            z_projs = [
                p for p in all_projects
                if (p.district_id in z_district_ids if p.district_id is not None
                    else (p.institution.district_id in z_district_ids if p.institution else False))
            ]
            z_appr = sum(1 for p in z_projs if p.status in APPROVED_STATUSES)
            z_proto = sum(1 for p in z_projs if p.status in PROTOTYPE_READY_STATUSES)
            z_reg = zone_to_zonal_reg.get(z.id, 0)
            z_state = sum(1 for p in z_projs if p.id in qualified_project_ids)

            zone_metrics.append(
                ZoneMetricItem(
                    zone_id=z.id,
                    zone_code=z.code,
                    zone_name=z.name,
                    total_institutions=total_inst_count,
                    total_projects=len(z_projs),
                    approved_projects=z_appr,
                    prototype_completed=z_proto,
                    zonal_registered=z_reg,
                    state_qualified=z_state,
                )
            )

        # Institution Breakdown
        institutions = db.query(Institution).filter(Institution.id.in_(participating_inst_ids)).all() if participating_inst_ids else []
        # Batch institution awards strictly isolated to the requested edition
        inst_awards_rows = (
            db.query(Project.institution_id, func.count(EventAward.id))
            .join(EventAward, EventAward.project_id == Project.id)
            .join(Event, EventAward.event_id == Event.id)
            .filter(Event.edition_id == edition.id)
            .group_by(Project.institution_id)
            .all()
        )
        inst_to_awards: Dict[int, int] = {r[0]: r[1] for r in inst_awards_rows if r[0] is not None}

        inst_metrics = []
        for inst in institutions:
            i_projs = [p for p in all_projects if p.institution_id == inst.id]
            i_appr = sum(1 for p in i_projs if p.status in APPROVED_STATUSES)
            i_proto = sum(1 for p in i_projs if p.status in PROTOTYPE_READY_STATUSES)
            i_reg = sum(1 for p in i_projs if p.status in [LifecycleStatusEnum.REGISTERED_FOR_ZONAL_EVENT.value, *PROTOTYPE_READY_STATUSES[3:]])
            i_state = sum(1 for p in i_projs if p.id in qualified_project_ids)
            i_awards = inst_to_awards.get(inst.id, 0)

            inst_metrics.append(
                InstitutionMetricItem(
                    institution_id=inst.id,
                    institution_name=inst.name,
                    institution_code=inst.code,
                    zone_name=district_to_zone_name.get(inst.district_id, "N/A"),
                    total_projects=len(i_projs),
                    approved_projects=i_appr,
                    prototype_completed=i_proto,
                    zonal_registered=i_reg,
                    state_qualified=i_state,
                    awards_count=i_awards,
                )
            )

        # Department Breakdown
        departments = db.query(Department).all()
        dept_metrics = []
        for dept in departments:
            d_projs = [p for p in all_projects if p.department_id == dept.id]
            if not d_projs:
                continue
            d_appr = sum(1 for p in d_projs if p.status in APPROVED_STATUSES)
            d_proto = sum(1 for p in d_projs if p.status in PROTOTYPE_READY_STATUSES)
            d_reg = sum(1 for p in d_projs if p.status in [LifecycleStatusEnum.REGISTERED_FOR_ZONAL_EVENT.value, *PROTOTYPE_READY_STATUSES[3:]])
            d_state = sum(1 for p in d_projs if p.id in qualified_project_ids)

            dept_metrics.append(
                DepartmentMetricItem(
                    department_id=dept.id,
                    department_name=dept.name,
                    total_projects=len(d_projs),
                    approved_projects=d_appr,
                    prototype_completed=d_proto,
                    zonal_registered=d_reg,
                    state_qualified=d_state,
                )
            )

        # Award Distribution
        award_rows = (
            db.query(EventAward.award_name, EventAward.award_category, func.count(EventAward.id))
            .join(Event, EventAward.event_id == Event.id)
            .filter(Event.edition_id == edition.id)
            .group_by(EventAward.award_name, EventAward.award_category)
            .all()
        )
        award_distribution = [
            AwardMetricItem(award_name=r[0], award_category=r[1], count=r[2]) for r in award_rows
        ]

        return StatewideReportResponse(
            edition_id=edition.id,
            edition_name=edition.name,
            generated_at=datetime.now(timezone.utc).strftime("%Y-%m-%d %H:%M UTC"),
            total_proposed_projects=total_proposed,
            total_approved_projects=total_approved,
            total_prototypes_completed=total_prototypes,
            total_zonal_registrations=total_zonal_reg,
            total_state_finalists=state_finalists,
            total_awards_conferred=total_awards,
            total_institutions_participating=total_participating_institutions,
            zone_breakdown=zone_metrics,
            institution_breakdown=inst_metrics,
            department_breakdown=dept_metrics,
            award_distribution=award_distribution,
        )

    # -------------------------------------------------------------------------
    # 2. Zonal Analytical Report
    # -------------------------------------------------------------------------
    @staticmethod
    def get_zonal_report(
        db: Session,
        user: User,
        zone_id: int,
        edition_id: Optional[int] = None,
    ) -> ZonalReportResponse:
        # Authorization check: Zonal Principal must be assigned to this zone; Admins have access
        if user.role == RoleEnum.ZONAL_PRINCIPAL.value:
            if user.assigned_zone_id != zone_id:
                raise HTTPException(
                    status_code=status.HTTP_403_FORBIDDEN,
                    detail=f"Access denied: You are only authorized to access reports for Zone ID {user.assigned_zone_id}.",
                )
        elif user.role not in [RoleEnum.SUPER_ADMIN.value, RoleEnum.STATE_DIRECTOR.value, RoleEnum.ADMIN.value]:
            raise HTTPException(
                status_code=status.HTTP_403_FORBIDDEN,
                detail="Access denied: You do not have permissions to access Zonal Analytical Reports.",
            )

        zone = db.query(Zone).filter(Zone.id == zone_id).first()
        if not zone:
            raise HTTPException(status_code=404, detail=f"Zone ID {zone_id} not found.")

        edition = ReportingService._get_active_edition(db, edition_id)

        # Districts allocated to this zone in this edition (ADR-02)
        zone_mappings = (
            db.query(DistrictZoneMapping)
            .filter(
                DistrictZoneMapping.edition_id == edition.id,
                DistrictZoneMapping.zone_id == zone.id,
            )
            .all()
        )
        zone_district_ids = [m.district_id for m in zone_mappings]

        # Institutions in zone for this edition
        institutions = (
            db.query(Institution)
            .filter(Institution.district_id.in_(zone_district_ids))
            .all()
        ) if zone_district_ids else []
        inst_ids = [i.id for i in institutions]

        # Projects in zone using project.district_id snapshot in edition (with expand-phase fallback)
        projs = (
            db.query(Project)
            .outerjoin(Institution, Project.institution_id == Institution.id)
            .filter(
                Project.edition_id == edition.id,
                or_(
                    Project.district_id.in_(zone_district_ids),
                    and_(
                        Project.district_id.is_(None),
                        Institution.district_id.in_(zone_district_ids),
                    ),
                ),
            )
            .all()
        ) if zone_district_ids else []

        total_projs = len(projs)
        appr_projs = sum(1 for p in projs if p.status in APPROVED_STATUSES)
        proto_projs = sum(1 for p in projs if p.status in PROTOTYPE_READY_STATUSES)

        # Zonal registrations in this zone
        registrations = (
            db.query(EventRegistration)
            .join(Event, EventRegistration.event_id == Event.id)
            .filter(Event.zone_id == zone.id, Event.edition_id == edition.id)
            .all()
        )
        zonal_reg_count = len(registrations)
        checked_in_count = sum(1 for r in registrations if r.is_checked_in)
        qualified_count = sum(1 for r in registrations if r.is_qualified_for_state)

        # Jury Evaluation Progress
        event_ids = list(set(r.event_id for r in registrations))
        assignments = db.query(JuryAssignment).filter(JuryAssignment.event_id.in_(event_ids)).all() if event_ids else []
        total_assignments = len(assignments)

        evaluations = (
            db.query(JuryEvaluation)
            .join(JuryAssignment, JuryEvaluation.jury_assignment_id == JuryAssignment.id)
            .filter(JuryAssignment.event_id.in_(event_ids), JuryEvaluation.is_locked == True)
            .all()
        ) if event_ids else []
        completed_evals = len(evaluations)
        completion_rate = round((completed_evals / total_assignments * 100), 1) if total_assignments > 0 else 0.0

        # Scoring Distribution (110-point scale)
        scores = [float(r.final_aggregate_score) for r in registrations if r.final_aggregate_score is not None]
        total_scored = len(scores)

        band_exceptional = sum(1 for s in scores if s >= 90.0)
        band_distinction = sum(1 for s in scores if 75.0 <= s < 90.0)
        band_proficient = sum(1 for s in scores if 50.0 <= s < 75.0)
        band_developing = sum(1 for s in scores if s < 50.0)

        def pct(count: int) -> float:
            return round((count / total_scored * 100), 1) if total_scored > 0 else 0.0

        scoring_distribution = [
            ScoreBandItem(band_name="90 - 110 (Exceptional)", min_score=90.0, max_score=110.0, count=band_exceptional, percentage=pct(band_exceptional)),
            ScoreBandItem(band_name="75 - 89.9 (Distinction)", min_score=75.0, max_score=89.9, count=band_distinction, percentage=pct(band_distinction)),
            ScoreBandItem(band_name="50 - 74.9 (Pass / Proficient)", min_score=50.0, max_score=74.9, count=band_proficient, percentage=pct(band_proficient)),
            ScoreBandItem(band_name="< 50 (Developing)", min_score=0.0, max_score=49.9, count=band_developing, percentage=pct(band_developing)),
        ]

        # Institution Breakdown in Zone
        inst_metrics = []
        for inst in institutions:
            i_projs = [p for p in projs if p.institution_id == inst.id]
            i_appr = sum(1 for p in i_projs if p.status in APPROVED_STATUSES)
            i_proto = sum(1 for p in i_projs if p.status in PROTOTYPE_READY_STATUSES)
            i_regs = [r for r in registrations if r.project and r.project.institution_id == inst.id]
            i_qual = sum(1 for r in i_regs if r.is_qualified_for_state)
            i_awards = sum(1 for r in i_regs if r.award_title)

            inst_metrics.append(
                InstitutionMetricItem(
                    institution_id=inst.id,
                    institution_name=inst.name,
                    institution_code=inst.code,
                    zone_name=zone.name,
                    total_projects=len(i_projs),
                    approved_projects=i_appr,
                    prototype_completed=i_proto,
                    zonal_registered=len(i_regs),
                    state_qualified=i_qual,
                    awards_count=i_awards,
                )
            )

        # State Finalists (privacy-safe: no raw personal emails/phones)
        state_finalists = []
        for r in registrations:
            if r.is_qualified_for_state and r.project:
                state_finalists.append({
                    "rank": r.final_rank,
                    "permanent_project_id": r.project.permanent_project_id,
                    "title": r.project.title,
                    "institution": r.project.institution.name if r.project.institution else "N/A",
                    "department": r.project.department.name if r.project.department else "N/A",
                    "aggregate_score": float(r.final_aggregate_score) if r.final_aggregate_score else None,
                    "award": r.award_title,
                })

        return ZonalReportResponse(
            edition_id=edition.id,
            zone_id=zone.id,
            zone_name=zone.name,
            zone_code=zone.code,
            generated_at=datetime.now(timezone.utc).strftime("%Y-%m-%d %H:%M UTC"),
            total_institutions=len(institutions),
            total_projects=total_projs,
            approved_projects=appr_projs,
            prototypes_completed=proto_projs,
            zonal_registrations=zonal_reg_count,
            checked_in_participants=checked_in_count,
            state_qualified_count=qualified_count,
            total_jury_assignments=total_assignments,
            completed_evaluations=completed_evals,
            evaluation_completion_rate=completion_rate,
            scoring_distribution=scoring_distribution,
            institution_breakdown=inst_metrics,
            state_finalists=state_finalists,
        )

    # -------------------------------------------------------------------------
    # 3. Institutional Analytical Report
    # -------------------------------------------------------------------------
    @staticmethod
    def get_institutional_report(
        db: Session,
        user: User,
        institution_id: int,
        edition_id: Optional[int] = None,
    ) -> InstitutionalReportResponse:
        # Scope Enforcement: Principals can only view their own institution
        if user.role == RoleEnum.PRINCIPAL.value:
            if user.institution_id != institution_id:
                raise HTTPException(
                    status_code=status.HTTP_403_FORBIDDEN,
                    detail=f"Access denied: You can only access reports for your own institution (ID {user.institution_id}).",
                )
        elif user.role == RoleEnum.HOS.value:
            if user.institution_id != institution_id:
                raise HTTPException(
                    status_code=status.HTTP_403_FORBIDDEN,
                    detail="Access denied: You cannot view reports for another institution.",
                )
        elif user.role not in [RoleEnum.SUPER_ADMIN.value, RoleEnum.STATE_DIRECTOR.value, RoleEnum.ADMIN.value]:
            raise HTTPException(
                status_code=status.HTTP_403_FORBIDDEN,
                detail="Access denied: Role is not authorized to access institutional reports.",
            )

        inst = db.query(Institution).filter(Institution.id == institution_id).first()
        if not inst:
            raise HTTPException(status_code=404, detail=f"Institution ID {institution_id} not found.")

        edition = ReportingService._get_active_edition(db, edition_id)

        projs = (
            db.query(Project)
            .filter(Project.edition_id == edition.id, Project.institution_id == institution_id)
            .all()
        )

        total_projs = len(projs)
        appr_projs = sum(1 for p in projs if p.status in APPROVED_STATUSES)
        ret_projs = sum(1 for p in projs if p.status == LifecycleStatusEnum.RETURNED_FOR_CORRECTION.value)
        proto_projs = sum(1 for p in projs if p.status in PROTOTYPE_READY_STATUSES)
        zonal_reg = sum(1 for p in projs if p.status in [LifecycleStatusEnum.REGISTERED_FOR_ZONAL_EVENT.value, *PROTOTYPE_READY_STATUSES[3:]])

        # State qualified projects
        inst_proj_ids = [p.id for p in projs]
        qualified_inst_proj_ids = set(
            r[0] for r in db.query(EventRegistration.project_id)
            .filter(EventRegistration.project_id.in_(inst_proj_ids), EventRegistration.is_qualified_for_state == True)
            .all()
        ) if inst_proj_ids else set()
        for p in projs:
            if p.status in [LifecycleStatusEnum.SELECTED_FOR_STATE_EVENT.value, LifecycleStatusEnum.REGISTERED_FOR_STATE_EVENT.value]:
                qualified_inst_proj_ids.add(p.id)

        state_qual = len([p for p in projs if p.id in qualified_inst_proj_ids])

        awards_count = (
            db.query(EventAward)
            .join(Event, EventAward.event_id == Event.id)
            .join(Project, EventAward.project_id == Project.id)
            .filter(Project.institution_id == institution_id, Event.edition_id == edition.id)
            .count()
        )

        # Department Breakdown
        departments = db.query(Department).filter(Department.institution_id == institution_id).all()
        dept_metrics = []
        for d in departments:
            d_projs = [p for p in projs if p.department_id == d.id]
            d_appr = sum(1 for p in d_projs if p.status in APPROVED_STATUSES)
            d_proto = sum(1 for p in d_projs if p.status in PROTOTYPE_READY_STATUSES)
            d_zreg = sum(1 for p in d_projs if p.status in [LifecycleStatusEnum.REGISTERED_FOR_ZONAL_EVENT.value, *PROTOTYPE_READY_STATUSES[3:]])
            d_squal = sum(1 for p in d_projs if p.id in qualified_inst_proj_ids)

            dept_metrics.append(
                DepartmentMetricItem(
                    department_id=d.id,
                    department_name=d.name,
                    total_projects=len(d_projs),
                    approved_projects=d_appr,
                    prototype_completed=d_proto,
                    zonal_registered=d_zreg,
                    state_qualified=d_squal,
                )
            )

        # Milestone stage counts
        milestones = {}
        for s in LifecycleStatusEnum:
            milestones[s.value] = sum(1 for p in projs if p.status == s.value)

        # Qualification details
        qual_summary = {
            "total_registered_zonal": zonal_reg,
            "total_qualified_state": state_qual,
            "total_awards": awards_count,
        }

        inst_mapping = None
        if inst.district_id:
            inst_mapping = (
                db.query(DistrictZoneMapping)
                .filter(
                    DistrictZoneMapping.edition_id == edition.id,
                    DistrictZoneMapping.district_id == inst.district_id,
                )
                .first()
            )
        resolved_zone_name = inst_mapping.zone.name if inst_mapping and inst_mapping.zone else "N/A"

        return InstitutionalReportResponse(
            edition_id=edition.id,
            institution_id=inst.id,
            institution_name=inst.name,
            institution_code=inst.code,
            zone_name=resolved_zone_name,
            generated_at=datetime.now(timezone.utc).strftime("%Y-%m-%d %H:%M UTC"),
            total_projects_proposed=total_projs,
            total_approved_projects=appr_projs,
            total_returned_projects=ret_projs,
            total_prototypes_completed=proto_projs,
            total_zonal_registered=zonal_reg,
            total_state_qualified=state_qual,
            total_awards=awards_count,
            department_breakdown=dept_metrics,
            milestone_summary=milestones,
            qualification_summary=qual_summary,
        )

    # -------------------------------------------------------------------------
    # 4. Super Admin Overview Dashboard Aggregation (Tab 1)
    # -------------------------------------------------------------------------
    @staticmethod
    def get_super_admin_dashboard_metrics(
        db: Session,
        edition_id: Optional[int] = None,
        viewing_edition: Optional[Edition] = None,
        active_edition: Optional[Edition] = None,
    ) -> Dict[str, Any]:
        """
        Aggregates statewide metrics, edition participation, district breakdown,
        competition lifecycle progress, recent audit activity, and system indicators
        for the Super Admin Overview Dashboard (Tab 1).
        Optimized with grouped subqueries to guarantee zero N+1 database queries.
        """
        # 1. Resolve Edition Context (reusing pre-fetched instances if available)
        if not active_edition:
            active_edition = db.query(Edition).filter(Edition.is_active == True).first()

        if not viewing_edition:
            if edition_id:
                viewing_edition = db.query(Edition).filter(Edition.id == edition_id).first()
            if not viewing_edition:
                viewing_edition = active_edition or db.query(Edition).first()

        target_edition_id = viewing_edition.id if viewing_edition else None

        # 2. Statewide Totals (Global Network in 1 single consolidated SQL roundtrip)
        counts_row = db.query(
            db.query(func.count(District.id)).as_scalar(),
            db.query(func.count(Institution.id)).as_scalar(),
            db.query(func.count(Zone.id)).as_scalar(),
            db.query(func.count(Department.id)).as_scalar(),
            db.query(func.count(StudentMember.id)).as_scalar(),
            db.query(func.count(Project.id)).as_scalar(),
        ).first()

        total_districts = counts_row[0] or 0
        total_institutions = counts_row[1] or 0
        total_zones = counts_row[2] or 0
        total_departments = counts_row[3] or 0
        total_historical_students = counts_row[4] or 0
        total_historical_projects = counts_row[5] or 0

        # Edition-scoped students & projects (in 1 single grouped query)
        if target_edition_id:
            proj_stats = (
                db.query(
                    func.count(func.distinct(Project.id)),
                    func.count(func.distinct(Project.institution_id)),
                    func.count(func.distinct(Project.department_id)),
                    func.count(func.distinct(Institution.district_id)),
                    func.count(func.distinct(StudentMember.id)),
                )
                .outerjoin(Institution, Institution.id == Project.institution_id)
                .outerjoin(StudentMember, StudentMember.project_id == Project.id)
                .filter(Project.edition_id == target_edition_id)
                .first()
            )
            edition_projects_count = proj_stats[0] or 0
            participating_institutions_count = proj_stats[1] or 0
            participating_departments_count = proj_stats[2] or 0
            participating_districts_count = proj_stats[3] or 0
            edition_registered_students = proj_stats[4] or 0
        else:
            edition_registered_students = 0
            edition_projects_count = 0
            participating_institutions_count = 0
            participating_departments_count = 0
            participating_districts_count = 0

        statewide_overview = {
            "total_districts": total_districts,
            "total_institutions": total_institutions,
            "total_zones": total_zones,
            "total_departments": total_departments,
            "registered_students": edition_registered_students,
            "total_projects": edition_projects_count,
            "historical_students": total_historical_students,
            "historical_projects": total_historical_projects,
        }

        # 3. Edition Overview
        if viewing_edition:
            if viewing_edition.archived_at:
                status_label = "Archived"
            elif viewing_edition.is_active:
                status_label = "Active (Current Season)"
            else:
                status_label = "Inactive / Historical"

            edition_overview = {
                "id": viewing_edition.id,
                "code": viewing_edition.code,
                "name": viewing_edition.name,
                "is_active": viewing_edition.is_active,
                "archived_at": viewing_edition.archived_at,
                "status_label": status_label,
                "created_at": viewing_edition.created_at,
                "participating_institutions": participating_institutions_count,
                "participating_departments": participating_departments_count,
                "participating_districts": participating_districts_count,
                "registered_students": edition_registered_students,
                "total_projects": edition_projects_count,
            }
        else:
            edition_overview = {
                "id": None,
                "code": "N/A",
                "name": "No Competition Edition Configured",
                "is_active": False,
                "archived_at": None,
                "status_label": "No Records",
                "created_at": None,
                "participating_institutions": 0,
                "participating_departments": 0,
                "participating_districts": 0,
                "registered_students": 0,
                "total_projects": 0,
            }

        # 4. District Participation Breakdown (Batched in Single Query, Zero N+1)
        district_participation = []
        if target_edition_id:
            inst_subq = (
                db.query(
                    Institution.district_id.label("dist_id"),
                    func.count(Institution.id).label("total_insts"),
                )
                .group_by(Institution.district_id)
                .subquery()
            )
            proj_subq = (
                db.query(
                    Institution.district_id.label("dist_id"),
                    func.count(func.distinct(Institution.id)).label("active_insts"),
                    func.count(func.distinct(Project.id)).label("proj_count"),
                    func.count(func.distinct(StudentMember.id)).label("student_count"),
                )
                .join(Project, Project.institution_id == Institution.id)
                .outerjoin(StudentMember, StudentMember.project_id == Project.id)
                .filter(Project.edition_id == target_edition_id)
                .group_by(Institution.district_id)
                .subquery()
            )
            dist_rows = (
                db.query(
                    District.id,
                    District.name,
                    func.coalesce(inst_subq.c.total_insts, 0).label("total_insts"),
                    func.coalesce(proj_subq.c.active_insts, 0).label("active_insts"),
                    func.coalesce(proj_subq.c.proj_count, 0).label("proj_count"),
                    func.coalesce(proj_subq.c.student_count, 0).label("student_count"),
                )
                .outerjoin(inst_subq, District.id == inst_subq.c.dist_id)
                .outerjoin(proj_subq, District.id == proj_subq.c.dist_id)
                .order_by(desc("proj_count"), District.name.asc())
                .all()
            )
            for idx, r in enumerate(dist_rows, start=1):
                pct = round((r.active_insts / r.total_insts) * 100, 1) if r.total_insts > 0 else 0.0
                district_participation.append({
                    "rank": idx,
                    "district_id": r.id,
                    "district_name": r.name,
                    "total_institutions": r.total_insts,
                    "participating_institutions": r.active_insts,
                    "project_count": r.proj_count,
                    "student_count": r.student_count,
                    "institution_participation_pct": pct,
                })
        else:
            inst_counts = dict(
                db.query(Institution.district_id, func.count(Institution.id))
                .group_by(Institution.district_id)
                .all()
            )
            districts = db.query(District).order_by(District.name.asc()).all()
            for idx, d in enumerate(districts, start=1):
                district_participation.append({
                    "rank": idx,
                    "district_id": d.id,
                    "district_name": d.name,
                    "total_institutions": inst_counts.get(d.id, 0),
                    "participating_institutions": 0,
                    "project_count": 0,
                    "student_count": 0,
                    "institution_participation_pct": 0.0,
                })

        # 5. Competition Lifecycle Progress (Grouped Status Query, Zero N+1)
        if target_edition_id:
            status_rows = (
                db.query(Project.status, func.count(Project.id))
                .filter(Project.edition_id == target_edition_id)
                .group_by(Project.status)
                .all()
            )
            status_map = {row[0]: row[1] for row in status_rows}
        else:
            status_map = {}

        draft_count = status_map.get(LifecycleStatusEnum.DRAFT.value, 0)
        scrutiny_count = (
            status_map.get(LifecycleStatusEnum.SUBMITTED.value, 0)
            + status_map.get(LifecycleStatusEnum.UNDER_REVIEW.value, 0)
            + status_map.get(LifecycleStatusEnum.RETURNED_FOR_CORRECTION.value, 0)
            + status_map.get(LifecycleStatusEnum.PENDING_VALIDATOR_ASSIGNMENT.value, 0)
            + status_map.get(LifecycleStatusEnum.PENDING_VALIDATOR_REVIEW.value, 0)
        )
        approved_dev_count = (
            status_map.get(LifecycleStatusEnum.APPROVED_FOR_DEVELOPMENT.value, 0)
            + status_map.get(LifecycleStatusEnum.UNDER_PROCESS.value, 0)
            + status_map.get(LifecycleStatusEnum.PROTOTYPE_IN_PROGRESS.value, 0)
        )
        prototype_ready_count = (
            status_map.get(LifecycleStatusEnum.FUNCTIONAL_PROTOTYPE_BUILT.value, 0)
            + status_map.get(LifecycleStatusEnum.READY_FOR_EXHIBITION.value, 0)
        )
        zonal_stage_count = status_map.get(LifecycleStatusEnum.REGISTERED_FOR_ZONAL_EVENT.value, 0)
        state_stage_count = (
            status_map.get(LifecycleStatusEnum.SELECTED_FOR_STATE_EVENT.value, 0)
            + status_map.get(LifecycleStatusEnum.REGISTERED_FOR_STATE_EVENT.value, 0)
        )
        completed_count = status_map.get(LifecycleStatusEnum.COMPLETED.value, 0)
        rejected_withdrawn_count = (
            status_map.get(LifecycleStatusEnum.REJECTED_BY_VALIDATOR.value, 0)
            + status_map.get(LifecycleStatusEnum.WITHDRAWN.value, 0)
        )

        submitted_total = edition_projects_count - draft_count
        passed_scrutiny = (
            approved_dev_count
            + prototype_ready_count
            + zonal_stage_count
            + state_stage_count
            + completed_count
        )
        scrutiny_rate = round((passed_scrutiny / submitted_total) * 100, 1) if submitted_total > 0 else 0.0
        completion_rate = round((completed_count / edition_projects_count) * 100, 1) if edition_projects_count > 0 else 0.0

        competition_progress = {
            "draft_count": draft_count,
            "scrutiny_count": scrutiny_count,
            "approved_dev_count": approved_dev_count,
            "prototype_ready_count": prototype_ready_count,
            "zonal_stage_count": zonal_stage_count,
            "state_stage_count": state_stage_count,
            "completed_count": completed_count,
            "rejected_withdrawn_count": rejected_withdrawn_count,
            "total_submitted": submitted_total,
            "scrutiny_rate": scrutiny_rate,
            "completion_rate": completion_rate,
        }

        # 6. Recent Audit Activities (Eager loaded, Zero N+1)
        recent_logs_raw = (
            db.query(AuditLog)
            .options(joinedload(AuditLog.user))
            .order_by(AuditLog.created_at.desc())
            .limit(15)
            .all()
        )
        recent_activity = []
        for log in recent_logs_raw:
            actor_name = log.user.full_name if log.user else "System Process"
            actor_role = log.user.role if log.user else "SYSTEM"
            actor_email = log.user.email if log.user else "system@ap.gov.in"
            created_str = log.created_at.strftime("%d %b %Y, %I:%M %p") if log.created_at else "N/A"
            recent_activity.append({
                "id": log.id,
                "action": log.action,
                "target_table": log.target_table,
                "target_record_id": log.target_record_id,
                "actor_name": actor_name,
                "actor_role": actor_role,
                "actor_email": actor_email,
                "ip_address": log.ip_address or "Internal",
                "created_at_formatted": created_str,
                "before_state": log.before_state,
                "after_state": log.after_state,
            })

        # 7. System Indicators & Health
        db_connected = False
        try:
            db.execute(text("SELECT 1"))
            db_connected = True
        except Exception:
            db_connected = False

        dialect_name = db.bind.dialect.name if db.bind else "unknown"
        admin_stats = (
            db.query(
                func.count(User.id),
                func.count(case((User.is_active == True, User.id), else_=None)),
            )
            .filter(User.role == RoleEnum.ADMIN.value)
            .first()
        )
        total_admins_count = admin_stats[0] or 0
        active_admins_count = admin_stats[1] or 0
        pending_corrections_count = (
            db.query(func.count(ScoreCorrectionRequest.id))
            .filter(ScoreCorrectionRequest.status == "PENDING")
            .scalar() or 0
        )
        now_utc = datetime.now(timezone.utc)

        system_indicators = {
            "db_connected": db_connected,
            "db_dialect": dialect_name,
            "total_admins": total_admins_count,
            "active_admins": active_admins_count,
            "pending_corrections": pending_corrections_count,
            "server_time_utc": now_utc.strftime("%Y-%m-%d %H:%M:%S UTC"),
            "server_time_ist": now_utc.strftime("%d %b %Y, %I:%M:%S %p IST"),
            "active_edition_code": active_edition.code if active_edition else "None",
            "active_edition_name": active_edition.name if active_edition else "None",
            "is_viewing_active_edition": (viewing_edition.id == active_edition.id) if (viewing_edition and active_edition) else True,
        }

        return {
            "statewide_overview": statewide_overview,
            "edition_overview": edition_overview,
            "district_participation": district_participation,
            "competition_progress": competition_progress,
            "recent_activity": recent_activity,
            "system_indicators": system_indicators,
        }

