from typing import Optional
from fastapi import APIRouter, Depends, Request
from fastapi.responses import HTMLResponse
from sqlalchemy.orm import Session

from app.core.database import get_db
from app.core.security import RoleEnum
from app.models.user import User
from app.models.edition import Edition
from app.views.deps import templates
from app.views.administration.deps import require_super_admin_context

router = APIRouter()


@router.get("/admins", response_class=HTMLResponse)
def super_admin_admins_view(
    request: Request,
    search: Optional[str] = None,
    status: Optional[str] = None,
    edition_id: Optional[int] = None,
    db: Session = Depends(get_db),
):
    """
    Super Admin Section 4: Operational Admin Account Governance.
    Exclusively manages operational Administrator accounts (RoleEnum.ADMIN).
    Super Admin accounts are strictly protected and excluded from modification.
    """
    user, context_or_redirect = require_super_admin_context(
        request=request,
        db=db,
        active_nav_id="admins",
    )
    if not user:
        return context_or_redirect

    viewing_edition = context_or_redirect.get("viewing_edition")

    # Base query: strictly limited to RoleEnum.ADMIN accounts
    query = db.query(User).filter(User.role == RoleEnum.ADMIN.value)

    if edition_id is not None:
        query = query.filter(User.edition_id == edition_id)

    if status and status.lower() in ["active", "inactive"]:
        is_active_filter = status.lower() == "active"
        query = query.filter(User.is_active == is_active_filter)

    if search:
        search_term = f"%{search.strip().lower()}%"
        query = query.filter(
            (User.full_name.ilike(search_term)) | (User.email.ilike(search_term))
        )

    admins = query.order_by(User.full_name.asc()).all()

    # Calculate statistics across all operational Admins
    all_admins = db.query(User).filter(User.role == RoleEnum.ADMIN.value).all()
    total_admins = len(all_admins)
    active_admins = sum(1 for a in all_admins if a.is_active)
    inactive_admins = sum(1 for a in all_admins if not a.is_active)
    active_edition_admins = sum(
        1 for a in all_admins if viewing_edition and a.edition_id == viewing_edition.id
    )

    # Fetch available editions for the create admin modal
    all_editions = db.query(Edition).order_by(Edition.created_at.desc()).all()

    context_or_redirect.update({
        "admins": admins,
        "total_admins": total_admins,
        "active_admins": active_admins,
        "inactive_admins": inactive_admins,
        "active_edition_admins": active_edition_admins,
        "all_editions": all_editions,
        "search_query": search or "",
        "status_filter": status or "all",
    })

    return templates.TemplateResponse(
        request=request,
        name="administration/super_admin/admin_management.html",
        context=context_or_redirect,
    )
