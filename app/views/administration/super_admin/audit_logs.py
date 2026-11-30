import json
import math
from datetime import datetime, timezone, timedelta
from typing import Any, Dict, List, Optional

from fastapi import APIRouter, Depends, Request
from fastapi.responses import HTMLResponse
from sqlalchemy import desc, distinct, func, or_
from sqlalchemy.orm import Session, joinedload

from app.core.database import get_db
from app.models.audit import AuditLog
from app.models.user import User
from app.views.administration.deps import require_super_admin_context
from app.views.deps import templates

router = APIRouter()

IST_TZ = timezone(timedelta(hours=5, minutes=30), name="IST")
SENSITIVE_KEYS = {"password", "password_hash", "token", "secret", "secret_key", "api_key", "access_token"}


def sanitize_state(state: Optional[Dict[str, Any]]) -> Optional[Dict[str, Any]]:
    """Recursively mask sensitive values in state dictionaries."""
    if not state or not isinstance(state, dict):
        return state
    sanitized = {}
    for k, v in state.items():
        if any(sk in k.lower() for sk in SENSITIVE_KEYS):
            sanitized[k] = "[REDACTED]"
        elif isinstance(v, dict):
            sanitized[k] = sanitize_state(v)
        elif isinstance(v, list):
            sanitized[k] = [sanitize_state(item) if isinstance(item, dict) else item for item in v]
        else:
            sanitized[k] = v
    return sanitized


def format_ist(dt: Optional[datetime]) -> str:
    """Format UTC datetime into Indian Standard Time string."""
    if not dt:
        return "—"
    try:
        if dt.tzinfo is None:
            dt = dt.replace(tzinfo=timezone.utc)
        dt_ist = dt.astimezone(IST_TZ)
        return dt_ist.strftime("%d %b %Y, %I:%M:%S %p IST")
    except Exception:
        return dt.strftime("%Y-%m-%d %H:%M:%S")


def format_relative_ist(dt: Optional[datetime]) -> str:
    """Format datetime into a friendly short IST string."""
    if not dt:
        return ""
    try:
        if dt.tzinfo is None:
            dt = dt.replace(tzinfo=timezone.utc)
        dt_ist = dt.astimezone(IST_TZ)
        now_ist = datetime.now(IST_TZ)
        if dt_ist.date() == now_ist.date():
            return f"Today, {dt_ist.strftime('%I:%M %p')}"
        diff_days = (now_ist.date() - dt_ist.date()).days
        if diff_days == 1:
            return f"Yesterday, {dt_ist.strftime('%I:%M %p')}"
        return dt_ist.strftime("%d %b %Y")
    except Exception:
        return dt.strftime("%Y-%m-%d")


def get_actor_initials(name: Optional[str]) -> str:
    """Generate 2-letter uppercase avatar initials."""
    if not name:
        return "SY"
    parts = name.strip().split()
    if len(parts) == 1:
        return parts[0][:2].upper()
    return (parts[0][0] + parts[-1][0]).upper()


@router.get("/audit-logs", response_class=HTMLResponse)
def super_admin_audit_logs_view(request: Request, db: Session = Depends(get_db)):
    """Super Admin Section 7: Platform Audit Logs Inspector."""
    user, context_or_redirect = require_super_admin_context(
        request=request,
        db=db,
        active_nav_id="audit-logs",
    )
    if not user:
        return context_or_redirect

    # 1. Parse & Clamp Pagination Parameters
    try:
        page = max(1, int(request.query_params.get("page", 1)))
    except (ValueError, TypeError):
        page = 1

    try:
        raw_size = int(request.query_params.get("page_size", 25))
        page_size = min(max(1, raw_size), 100)
    except (ValueError, TypeError):
        page_size = 25

    # 2. Parse Filter Parameters
    q = request.query_params.get("q", "").strip()
    filter_action = request.query_params.get("action", "").strip().upper()
    filter_table = request.query_params.get("target_table", "").strip().lower()
    filter_role = request.query_params.get("role", "").strip().upper()
    raw_start_date = request.query_params.get("start_date", "").strip()
    raw_end_date = request.query_params.get("end_date", "").strip()

    date_validation_error: Optional[str] = None
    parsed_start_utc: Optional[datetime] = None
    parsed_end_utc: Optional[datetime] = None

    if raw_start_date:
        try:
            # Interpret YYYY-MM-DD as starting at 00:00:00 IST
            dt_start = datetime.strptime(raw_start_date, "%Y-%m-%d").replace(tzinfo=IST_TZ)
            parsed_start_utc = dt_start.astimezone(timezone.utc)
        except ValueError:
            date_validation_error = "Invalid start date format. Expected YYYY-MM-DD."

    if raw_end_date:
        try:
            # Interpret YYYY-MM-DD as ending at 23:59:59.999999 IST
            dt_end = datetime.strptime(raw_end_date, "%Y-%m-%d").replace(
                hour=23, minute=59, second=59, microsecond=999999, tzinfo=IST_TZ
            )
            parsed_end_utc = dt_end.astimezone(timezone.utc)
        except ValueError:
            date_validation_error = "Invalid end date format. Expected YYYY-MM-DD."

    if parsed_start_utc and parsed_end_utc and parsed_start_utc > parsed_end_utc:
        date_validation_error = "Start date cannot be after end date."
        parsed_start_utc = None
        parsed_end_utc = None

    # 3. Overall System Telemetry (Actual DB metrics)
    total_audit_records = db.query(func.count(AuditLog.id)).scalar() or 0

    now_ist = datetime.now(IST_TZ)
    start_today_ist = now_ist.replace(hour=0, minute=0, second=0, microsecond=0)
    start_today_utc = start_today_ist.astimezone(timezone.utc)
    today_audit_records = (
        db.query(func.count(AuditLog.id)).filter(AuditLog.created_at >= start_today_utc).scalar() or 0
    )

    distinct_actions_count = db.query(func.count(distinct(AuditLog.action))).scalar() or 0
    distinct_actors_count = (
        db.query(func.count(distinct(AuditLog.user_id))).filter(AuditLog.user_id.isnot(None)).scalar() or 0
    )

    # Distinct Action List & Target Tables for Filter Dropdowns
    available_actions = [
        r[0]
        for r in db.query(AuditLog.action).distinct().order_by(AuditLog.action).all()
        if r[0]
    ]
    available_tables = [
        r[0]
        for r in db.query(AuditLog.target_table)
        .filter(AuditLog.target_table.isnot(None))
        .distinct()
        .order_by(AuditLog.target_table)
        .all()
        if r[0]
    ]
    available_roles = ["SUPER_ADMIN", "ADMIN", "STATE_DIRECTOR", "HOS", "PRINCIPAL", "VALIDATOR", "JURY", "STUDENT"]

    # Top 5 actions by frequency
    top_actions_raw = (
        db.query(AuditLog.action, func.count(AuditLog.id).label("cnt"))
        .group_by(AuditLog.action)
        .order_by(desc("cnt"))
        .limit(5)
        .all()
    )
    top_actions = [{"action": r[0], "count": r[1]} for r in top_actions_raw]

    # 4. Construct Filtered Query with Eager Loading (prevent N+1 queries)
    query = db.query(AuditLog).options(joinedload(AuditLog.user))

    # Apply Action Filter
    if filter_action:
        query = query.filter(AuditLog.action == filter_action)

    # Apply Target Table Filter
    if filter_table:
        query = query.filter(AuditLog.target_table == filter_table)

    # Apply Role Filter
    needs_user_join = bool(filter_role or q)
    if filter_role:
        query = query.join(User, AuditLog.user_id == User.id, isouter=True).filter(User.role == filter_role)

    # Apply Free-Text Search Filter
    if q:
        term = f"%{q}%"
        if not filter_role:
            query = query.join(User, AuditLog.user_id == User.id, isouter=True)
        query = query.filter(
            or_(
                AuditLog.action.ilike(term),
                AuditLog.target_table.ilike(term),
                AuditLog.ip_address.ilike(term),
                User.email.ilike(term),
                User.full_name.ilike(term),
            )
        )

    # Apply Date Range Filter
    if parsed_start_utc:
        query = query.filter(AuditLog.created_at >= parsed_start_utc)
    if parsed_end_utc:
        query = query.filter(AuditLog.created_at <= parsed_end_utc)

    # 5. Execute Count & Calculate Pagination Bounds
    total_filtered = query.count()
    total_pages = max(1, math.ceil(total_filtered / page_size))
    if page > total_pages:
        page = total_pages

    offset = (page - 1) * page_size
    has_prev = page > 1
    has_next = page < total_pages
    prev_page = page - 1 if has_prev else None
    next_page = page + 1 if has_next else None
    start_record = offset + 1 if total_filtered > 0 else 0
    end_record = min(offset + page_size, total_filtered)

    # Page Records (ordered stably by created_at DESC, id DESC)
    logs_raw = (
        query.order_by(AuditLog.created_at.desc(), AuditLog.id.desc())
        .offset(offset)
        .limit(page_size)
        .all()
    )

    # 6. Format Items for Safe Rendering
    formatted_logs = []
    for log in logs_raw:
        sanitized_before = sanitize_state(log.before_state)
        sanitized_after = sanitize_state(log.after_state)
        actor_name = log.user.full_name if log.user else ("System" if not log.user_id else f"User #{log.user_id}")
        actor_email = log.user.email if log.user else ("system@polytechfest.in" if not log.user_id else "—")
        actor_role = log.user.role if log.user else ("SYSTEM" if not log.user_id else "UNKNOWN")

        # Classification color for UI badge
        action_color = "primary"
        if "LOGIN" in log.action:
            action_color = "success" if "SUCCESS" in log.action else "danger"
        elif "EMERGENCY" in log.action or "DELETE" in log.action or "TAMPER" in log.action:
            action_color = "danger"
        elif "CORRECTION" in log.action or "UPDATE" in log.action or "RESET" in log.action:
            action_color = "warning"
        elif "CREATED" in log.action or "APPROVED" in log.action:
            action_color = "success"

        formatted_logs.append(
            {
                "id": log.id,
                "timestamp_ist": format_ist(log.created_at),
                "timestamp_relative": format_relative_ist(log.created_at),
                "created_at_iso": log.created_at.isoformat() if log.created_at else "",
                "actor_name": actor_name,
                "actor_email": actor_email,
                "actor_role": actor_role,
                "actor_initials": get_actor_initials(actor_name),
                "action": log.action,
                "action_color": action_color,
                "target_table": log.target_table,
                "target_record_id": log.target_record_id,
                "ip_address": log.ip_address or "Local",
                "before_state": sanitized_before,
                "after_state": sanitized_after,
                "has_diff": bool(sanitized_before or sanitized_after),
                "raw_json": json.dumps(
                    {
                        "id": log.id,
                        "action": log.action,
                        "actor_name": actor_name,
                        "actor_email": actor_email,
                        "actor_role": actor_role,
                        "timestamp_ist": format_ist(log.created_at),
                        "target_table": log.target_table,
                        "target_record_id": log.target_record_id,
                        "ip_address": log.ip_address or "Local",
                        "before_state": sanitized_before,
                        "after_state": sanitized_after,
                    }
                ),
            }
        )

    # 7. Merge view context
    context_or_redirect.update(
        {
            "total_audit_records": total_audit_records,
            "today_audit_records": today_audit_records,
            "distinct_actions_count": distinct_actions_count,
            "distinct_actors_count": distinct_actors_count,
            "top_actions": top_actions,
            "available_actions": available_actions,
            "available_tables": available_tables,
            "available_roles": available_roles,
            "audit_logs": formatted_logs,
            "total_filtered": total_filtered,
            "page": page,
            "page_size": page_size,
            "total_pages": total_pages,
            "has_prev": has_prev,
            "has_next": has_next,
            "prev_page": prev_page,
            "next_page": next_page,
            "start_record": start_record,
            "end_record": end_record,
            "filter_q": q,
            "filter_action": filter_action,
            "filter_target_table": filter_table,
            "filter_role": filter_role,
            "filter_start_date": raw_start_date,
            "filter_end_date": raw_end_date,
            "date_validation_error": date_validation_error,
        }
    )

    return templates.TemplateResponse(
        request=request,
        name="administration/super_admin/audit_logs.html",
        context=context_or_redirect,
    )
