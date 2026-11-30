from typing import Optional
import logging
from datetime import datetime, timezone
from fastapi import APIRouter, Depends, Request
from fastapi.responses import HTMLResponse, RedirectResponse
from sqlalchemy.orm import Session

from app.core.database import get_db
from app.core.security import RoleEnum
from app.models.user import User
from app.models.project import Project, LifecycleStatusEnum
from app.models.edition import Edition
from app.models.institution import Institution
from app.models.geography import Zone
from app.models.validator import ValidatorZone
from app.models.event import Event, EventTypeEnum
from app.models.audit import AuditLog
from app.services.master_service import MasterService
from app.services.project_service import ProjectService
from app.services.validator_service import ValidatorService
from app.services.event_service import EventService
from app.services.evaluation_service import EvaluationService
from app.services.reporting_service import ReportingService
from app.views.deps import templates, get_optional_user

logger = logging.getLogger("polyfest")

router = APIRouter(tags=["Dashboard Views"])


@router.get("/dashboard", response_class=HTMLResponse)
def dashboard_page(
    request: Request,
    filter: Optional[str] = None,
    status_filter: Optional[str] = None,
    db: Session = Depends(get_db),
):
    """Main dashboard dispatcher rendering dedicated role views or the multi-role operational dashboard."""
    user = get_optional_user(request, db)
    if not user or not user.is_active:
        return RedirectResponse(url="/login", status_code=302)

    # Dedicated Validator Dashboard handling (Role: VALIDATOR)
    if user.role == RoleEnum.VALIDATOR.value:
        active_filter = (filter or status_filter or "all").lower().strip()
        assigned_projects = ValidatorService.list_assigned_projects_for_validator(db, user)
        assigned_zones = (
            db.query(Zone)
            .join(ValidatorZone, Zone.id == ValidatorZone.zone_id)
            .filter(ValidatorZone.user_id == user.id)
            .all()
        )

        total_assigned = len(assigned_projects)
        pending_review = sum(1 for p in assigned_projects if p.status == LifecycleStatusEnum.PENDING_VALIDATOR_REVIEW.value)
        resubmitted_count = sum(
            1 for p in assigned_projects
            if (p.returned_by_stage == "VALIDATOR" and p.status == LifecycleStatusEnum.PENDING_VALIDATOR_REVIEW.value)
            or p.status == LifecycleStatusEnum.RETURNED_FOR_CORRECTION.value
        )
        approved_count = sum(1 for p in assigned_projects if p.status == LifecycleStatusEnum.APPROVED_FOR_DEVELOPMENT.value)

        now = datetime.now(timezone.utc)
        projects_data = []
        fresh_count = 0
        attention_count = 0
        overdue_count = 0

        for p in assigned_projects:
            zone = ValidatorService.get_project_zone(p)
            active_assignment = next(
                (a for a in p.validator_assignments if a.is_active and a.validator_user_id == user.id),
                None
            )

            current_version_num = len(p.submission_versions) if p.submission_versions else 1
            review_cycle = len(p.validation_history) + 1 if p.validation_history else 1
            is_locked = active_assignment.is_locked(now) if active_assignment else False
            claimed_by_name = active_assignment.claimed_by_validator.full_name if (active_assignment and is_locked and active_assignment.claimed_by_validator) else None

            ref_time = p.submitted_at or (active_assignment.assigned_at if active_assignment else p.updated_at)
            if ref_time and ref_time.tzinfo is None:
                ref_time = ref_time.replace(tzinfo=timezone.utc)
            hours_in_queue = round((now - ref_time).total_seconds() / 3600.0, 1) if ref_time else 0.0

            sla_status = None
            if p.status == LifecycleStatusEnum.PENDING_VALIDATOR_REVIEW.value:
                if hours_in_queue < 24.0:
                    sla_status = "FRESH"
                    fresh_count += 1
                elif hours_in_queue <= 48.0:
                    sla_status = "ATTENTION"
                    attention_count += 1
                else:
                    sla_status = "OVERDUE"
                    overdue_count += 1

            projects_data.append({
                "id": p.id,
                "permanent_project_id": p.permanent_project_id,
                "title": p.title,
                "discipline": p.discipline,
                "status": p.status,
                "institution_name": p.institution.name if p.institution else "N/A",
                "zone_name": zone.name if zone else "Unassigned",
                "zone_code": zone.code if zone else "N/A",
                "assigned_at": active_assignment.assigned_at if active_assignment else p.updated_at,
                "is_resubmitted": (p.returned_by_stage == "VALIDATOR" and p.status == LifecycleStatusEnum.PENDING_VALIDATOR_REVIEW.value),
                "version_number": current_version_num,
                "review_cycle": review_cycle,
                "is_locked": is_locked,
                "claimed_by_name": claimed_by_name,
                "hours_in_queue": hours_in_queue,
                "sla_status": sla_status,
            })

        return templates.TemplateResponse(
            request=request,
            name="validators/dashboard.html",
            context={
                "user": user,
                "assigned_zones": assigned_zones,
                "projects": projects_data,
                "active_filter": active_filter,
                "metrics": {
                    "total_assigned": total_assigned,
                    "pending_review": pending_review,
                    "resubmitted_count": resubmitted_count,
                    "approved_count": approved_count,
                    "fresh_under_24h": fresh_count,
                    "attention_24_to_48h": attention_count,
                    "overdue_over_48h": overdue_count,
                },
            },
        )

    # Dedicated Apex Super Admin Dashboard (Role: SUPER_ADMIN)
    if user.role == RoleEnum.SUPER_ADMIN.value:
        all_editions = db.query(Edition).order_by(Edition.id.desc()).all()
        active_edition = MasterService.get_active_edition(db)
        admin_users = db.query(User).filter(User.role == RoleEnum.ADMIN.value).order_by(User.full_name.asc()).all()
        pending_corrections = EvaluationService.list_score_correction_requests(db, status="PENDING")
        recent_audit_logs = db.query(AuditLog).order_by(AuditLog.created_at.desc()).limit(20).all()
        all_zones = db.query(Zone).all()
        statewide_summary = ReportingService.get_statewide_report(db, user)

        governance_metrics = {
            "total_editions": len(all_editions),
            "total_admins": len(admin_users),
            "pending_corrections_count": len(pending_corrections),
            "total_audit_logs": db.query(AuditLog).count(),
            "total_institutions": db.query(Institution).count(),
            "total_projects": db.query(Project).count(),
        }

        return templates.TemplateResponse(
            request=request,
            name="admin/super_admin_dashboard.html",
            context={
                "user": user,
                "all_editions": all_editions,
                "active_edition": active_edition,
                "admin_users": admin_users,
                "pending_corrections": pending_corrections,
                "recent_audit_logs": recent_audit_logs,
                "all_zones": all_zones,
                "governance_metrics": governance_metrics,
                "statewide_summary": statewide_summary,
            },
        )

    # Dedicated Operational Admin Dashboard (Role: ADMIN)
    if user.role == RoleEnum.ADMIN.value:
        all_editions = MasterService.list_editions(db)
        viewing_edition_id = request.query_params.get("edition_id")
        viewing_edition = None
        if viewing_edition_id:
            try:
                viewing_edition = MasterService.get_edition(db, int(viewing_edition_id))
            except (ValueError, TypeError):
                viewing_edition = None
        if not viewing_edition:
            viewing_edition = MasterService.get_active_edition(db) or (all_editions[0] if all_editions else None)
        active_edition = MasterService.get_active_edition(db)
        validator_workloads = ValidatorService.get_admin_workload_overview(db)
        unassigned_projects = ValidatorService.get_unassigned_projects(db)
        sla_metrics = ValidatorService.get_queue_aging_and_sla_metrics(db)
        validators_list = db.query(User).filter(User.role == RoleEnum.VALIDATOR.value).order_by(User.full_name.asc()).all()
        jury_list = db.query(User).filter(User.role.in_([RoleEnum.JURY.value, "JURY_MEMBER"])).order_by(User.full_name.asc()).all()
        events_list = db.query(Event).order_by(Event.event_date.asc()).all()
        submitted_correction_requests = EvaluationService.list_score_correction_requests(db)
        all_zones = db.query(Zone).all()
        projects = ProjectService.list_projects_for_user(db, user)
        metrics = ProjectService.get_dashboard_metrics(db, user)
        statewide_summary = ReportingService.get_statewide_report(db, user)

        enriched_projects = []
        for p in projects:
            is_overdue, days_since, last_update_at = ProjectService.compute_overdue_status(p)
            enriched_projects.append({
                "project": p,
                "is_overdue": is_overdue,
                "days_since_last_update": days_since,
                "last_progress_update_at": last_update_at,
            })

        return templates.TemplateResponse(
            request=request,
            name="admin/admin_dashboard.html",
            context={
                "user": user,
                "active_edition": active_edition,
                "viewing_edition": viewing_edition,
                "all_editions": all_editions,
                "active_nav_id": "admin-dashboard",
                "validator_workloads": validator_workloads,
                "unassigned_projects": unassigned_projects,
                "sla_metrics": sla_metrics,
                "validators_list": validators_list,
                "jury_list": jury_list,
                "events_list": events_list,
                "submitted_correction_requests": submitted_correction_requests,
                "all_zones": all_zones,
                "projects": projects,
                "enriched_projects": enriched_projects,
                "metrics": metrics,
                "statewide_summary": statewide_summary,
            },
        )

    projects = []
    metrics = None
    if user.role in [
        RoleEnum.HOS.value,
        RoleEnum.PRINCIPAL.value,
        RoleEnum.ZONAL_PRINCIPAL.value,
        RoleEnum.SUPER_ADMIN.value,
        RoleEnum.ADMIN.value,
        RoleEnum.STATE_DIRECTOR.value,
        RoleEnum.JURY.value,
        "JURY_MEMBER",
    ]:
        try:
            projects = ProjectService.list_projects_for_user(db, user)
            metrics = ProjectService.get_dashboard_metrics(db, user)
        except Exception:
            projects = []

    # Enrich projects with overdue status
    enriched_projects = []
    for p in projects:
        is_overdue, days_since, last_update_at = ProjectService.compute_overdue_status(p)
        enriched_projects.append({
            "project": p,
            "is_overdue": is_overdue,
            "days_since_last_update": days_since,
            "last_progress_update_at": last_update_at,
        })

    # Phase 7 & 8: Fetch registrations, events, and jury assignments
    registrations = []
    zonal_events = []
    state_events = []
    all_events = []
    jury_assignments = []
    try:
        registrations = EventService.list_zonal_registrations(db, user)
        all_events = db.query(Event).all()
        state_events = [e for e in all_events if e.event_type == EventTypeEnum.STATE.value]
        if user.role == RoleEnum.ZONAL_PRINCIPAL.value and user.assigned_zone_id:
            zonal_events = [e for e in all_events if e.zone_id == user.assigned_zone_id]
        else:
            zonal_events = [e for e in all_events if e.event_type == EventTypeEnum.ZONAL.value]

        if user.role in [RoleEnum.JURY.value, "JURY_MEMBER", RoleEnum.SUPER_ADMIN.value, RoleEnum.ADMIN.value, RoleEnum.STATE_DIRECTOR.value]:
            jury_assignments = EvaluationService.list_jury_assignments(db, user=user)
    except Exception:
        registrations = []
        zonal_events = []
        state_events = []
        all_events = []
        jury_assignments = []

    pending_approvals = [
        p for p in projects
        if p.status in [LifecycleStatusEnum.UNDER_REVIEW.value, LifecycleStatusEnum.SUBMITTED.value]
    ]

    # Phase 10: Advanced Dashboard Scoped Metrics
    statewide_summary = None
    zonal_summary = None
    institutional_summary = None
    validator_workloads = []
    unassigned_projects = []
    try:
        if user.role in [RoleEnum.SUPER_ADMIN.value, RoleEnum.ADMIN.value, RoleEnum.STATE_DIRECTOR.value]:
            statewide_summary = ReportingService.get_statewide_report(db, user)
            validator_workloads = ValidatorService.get_admin_workload_overview(db)
            unassigned_projects = ValidatorService.get_unassigned_projects(db)
        if user.role == RoleEnum.ZONAL_PRINCIPAL.value and user.assigned_zone_id:
            zonal_summary = ReportingService.get_zonal_report(db, user, user.assigned_zone_id)
        if user.role == RoleEnum.PRINCIPAL.value and user.institution_id:
            institutional_summary = ReportingService.get_institutional_report(db, user, user.institution_id)
    except Exception as e:
        logger.exception(f"Error loading dashboard summaries: {e}")

    return templates.TemplateResponse(
        request=request,
        name="dashboard.html",
        context={
            "user": user,
            "projects": projects,
            "enriched_projects": enriched_projects,
            "metrics": metrics,
            "pending_approvals_count": len(pending_approvals),
            "registrations": registrations,
            "zonal_events": zonal_events,
            "state_events": state_events,
            "all_events": all_events,
            "jury_assignments": jury_assignments,
            "statewide_summary": statewide_summary,
            "zonal_summary": zonal_summary,
            "institutional_summary": institutional_summary,
            "validator_workloads": validator_workloads,
            "unassigned_projects": unassigned_projects,
        },
    )
