from datetime import datetime, timezone, timedelta
from typing import Optional, List, Dict, Any

from fastapi import APIRouter, Depends, Request
from fastapi.responses import HTMLResponse
from sqlalchemy.orm import Session, joinedload

from app.core.database import get_db
from app.models.audit import AuditLog
from app.models.evaluation import ScoreCorrectionRequest, CriterionScore, JuryEvaluation, JuryAssignment
from app.models.project import Project, LifecycleStatusEnum
from app.views.deps import templates
from app.views.administration.deps import require_super_admin_context

router = APIRouter()

IST_TZ = timezone(timedelta(hours=5, minutes=30), name="IST")


def _format_ist(dt: Optional[datetime]) -> str:
    if not dt:
        return "—"
    if dt.tzinfo is None:
        dt = dt.replace(tzinfo=timezone.utc)
    return dt.astimezone(IST_TZ).strftime("%Y-%m-%d %I:%M %p IST")


@router.get("/governance", response_class=HTMLResponse)
def super_admin_governance_view(request: Request, db: Session = Depends(get_db)):
    """
    Super Admin Section 8: Governance Approvals & Emergency Overrides.
    - DEC-017 Two-Person Score Correction Review Desk.
    - Audited Emergency Project State Override Desk.
    """
    user, context_or_redirect = require_super_admin_context(
        request=request,
        db=db,
        active_nav_id="governance",
    )
    if not user:
        return context_or_redirect

    # 1. Fetch Pending Score Correction Requests (Eagerly loaded)
    pending_raw = (
        db.query(ScoreCorrectionRequest)
        .options(
            joinedload(ScoreCorrectionRequest.criterion_score),
            joinedload(ScoreCorrectionRequest.requested_by_user),
            joinedload(ScoreCorrectionRequest.jury_evaluation)
            .joinedload(JuryEvaluation.jury_assignment)
            .joinedload(JuryAssignment.project),
        )
        .filter(ScoreCorrectionRequest.status == "PENDING")
        .order_by(ScoreCorrectionRequest.created_at.desc())
        .all()
    )

    pending_requests = []
    for req in pending_raw:
        old_val = float(req.old_score)
        new_val = float(req.new_score)
        diff = round(new_val - old_val, 2)
        diff_str = f"+{diff:.2f}" if diff > 0 else f"{diff:.2f}"

        project_title = "Unknown Project"
        project_id = None
        permanent_id = None
        if req.jury_evaluation and req.jury_evaluation.jury_assignment and req.jury_evaluation.jury_assignment.project:
            proj = req.jury_evaluation.jury_assignment.project
            project_title = proj.title
            project_id = proj.id
            permanent_id = proj.permanent_project_id

        crit_name = "Unknown Criterion"
        max_score = 0.0
        crit_index = None
        if req.criterion_score:
            crit_name = req.criterion_score.criterion_name
            max_score = float(req.criterion_score.max_score)
            crit_index = req.criterion_score.criterion_index

        requester_name = req.requested_by_user.full_name if req.requested_by_user else "Unknown User"
        requester_email = req.requested_by_user.email if req.requested_by_user else ""
        requester_role = req.requested_by_user.role if req.requested_by_user else ""
        is_own = (req.requested_by_user_id == user.id)

        pending_requests.append({
            "id": req.id,
            "project_id": project_id,
            "permanent_project_id": permanent_id,
            "project_title": project_title,
            "criterion_name": crit_name,
            "criterion_index": crit_index,
            "max_score": max_score,
            "old_score": old_val,
            "new_score": new_val,
            "diff": diff,
            "diff_str": diff_str,
            "reason": req.reason,
            "status": req.status,
            "created_at": _format_ist(req.created_at),
            "requester_id": req.requested_by_user_id,
            "requester_name": requester_name,
            "requester_email": requester_email,
            "requester_role": requester_role,
            "is_own_request": is_own,
        })

    # 2. Fetch Resolved Corrections History (Approved or Rejected)
    resolved_raw = (
        db.query(ScoreCorrectionRequest)
        .options(
            joinedload(ScoreCorrectionRequest.criterion_score),
            joinedload(ScoreCorrectionRequest.requested_by_user),
            joinedload(ScoreCorrectionRequest.reviewed_by_user),
            joinedload(ScoreCorrectionRequest.jury_evaluation)
            .joinedload(JuryEvaluation.jury_assignment)
            .joinedload(JuryAssignment.project),
        )
        .filter(ScoreCorrectionRequest.status.in_(["APPROVED", "REJECTED"]))
        .order_by(ScoreCorrectionRequest.resolved_at.desc().nullslast(), ScoreCorrectionRequest.created_at.desc())
        .limit(50)
        .all()
    )

    resolved_requests = []
    for req in resolved_raw:
        old_val = float(req.old_score)
        new_val = float(req.new_score)
        diff = round(new_val - old_val, 2)
        diff_str = f"+{diff:.2f}" if diff > 0 else f"{diff:.2f}"

        project_title = "Unknown Project"
        project_id = None
        if req.jury_evaluation and req.jury_evaluation.jury_assignment and req.jury_evaluation.jury_assignment.project:
            proj = req.jury_evaluation.jury_assignment.project
            project_title = proj.title
            project_id = proj.id

        crit_name = req.criterion_score.criterion_name if req.criterion_score else "Unknown Criterion"
        req_name = req.requested_by_user.full_name if req.requested_by_user else "Unknown"
        req_role = req.requested_by_user.role if req.requested_by_user else ""
        rev_name = req.reviewed_by_user.full_name if req.reviewed_by_user else (req.reviewed_by_user.email if req.reviewed_by_user else "Authorized Reviewer")
        rev_role = req.reviewed_by_user.role if req.reviewed_by_user else ""

        resolved_requests.append({
            "id": req.id,
            "project_id": project_id,
            "project_title": project_title,
            "criterion_name": crit_name,
            "old_score": old_val,
            "new_score": new_val,
            "diff_str": diff_str,
            "status": req.status,
            "requester_name": req_name,
            "requester_role": req_role,
            "reviewer_name": rev_name,
            "reviewer_role": rev_role,
            "created_at": _format_ist(req.created_at),
            "resolved_at": _format_ist(req.resolved_at),
            "reason": req.reason,
            "rejection_reason": req.rejection_reason,
        })

    # 3. Fetch All Projects for Emergency Override Selector
    all_projects = (
        db.query(Project.id, Project.title, Project.permanent_project_id, Project.status)
        .order_by(Project.id.asc())
        .all()
    )
    project_map = {p.id: (p.title, p.permanent_project_id) for p in all_projects}

    # 4. Fetch Emergency Override History from AuditLog
    emergency_raw = (
        db.query(AuditLog)
        .options(joinedload(AuditLog.user))
        .filter(AuditLog.action == "EMERGENCY_STATE_OVERRIDE")
        .order_by(AuditLog.created_at.desc())
        .limit(50)
        .all()
    )

    emergency_overrides = []
    for log in emergency_raw:
        proj_title, perm_id = project_map.get(log.target_record_id, (f"Project #{log.target_record_id}", None))
        before_status = log.before_state.get("status", "N/A") if isinstance(log.before_state, dict) else "N/A"
        after_status = log.after_state.get("status", "N/A") if isinstance(log.after_state, dict) else "N/A"
        justification = log.after_state.get("reason", "N/A") if isinstance(log.after_state, dict) else "N/A"
        actor_name = log.user.full_name if log.user else (log.user.email if log.user else "Super Admin")

        emergency_overrides.append({
            "id": log.id,
            "timestamp": _format_ist(log.created_at),
            "project_id": log.target_record_id,
            "project_title": proj_title,
            "permanent_project_id": perm_id,
            "old_status": before_status,
            "new_status": after_status,
            "justification": justification,
            "actor_name": actor_name,
            "actor_email": log.user.email if log.user else "",
            "ip_address": log.ip_address or "—",
        })

    # 5. Aggregate KPI Metrics
    pending_count = len(pending_requests)
    approved_count = db.query(ScoreCorrectionRequest).filter(ScoreCorrectionRequest.status == "APPROVED").count()
    rejected_count = db.query(ScoreCorrectionRequest).filter(ScoreCorrectionRequest.status == "REJECTED").count()
    total_corrections_count = db.query(ScoreCorrectionRequest).count()
    emergency_count = db.query(AuditLog).filter(AuditLog.action == "EMERGENCY_STATE_OVERRIDE").count()

    valid_statuses = [s.value for s in LifecycleStatusEnum]

    context_or_redirect.update({
        "pending_requests": pending_requests,
        "resolved_requests": resolved_requests,
        "emergency_overrides": emergency_overrides,
        "projects": [
            {
                "id": p.id,
                "title": p.title,
                "permanent_project_id": p.permanent_project_id,
                "status": p.status,
            }
            for p in all_projects
        ],
        "valid_statuses": valid_statuses,
        "pending_count": pending_count,
        "approved_count": approved_count,
        "rejected_count": rejected_count,
        "total_corrections_count": total_corrections_count,
        "emergency_count": emergency_count,
        "current_user_id": user.id,
    })

    return templates.TemplateResponse(
        request=request,
        name="administration/super_admin/governance.html",
        context=context_or_redirect,
    )
