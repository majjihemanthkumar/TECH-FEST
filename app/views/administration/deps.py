"""
POLYTECHFEST 2026–27 — ADMINISTRATION VIEW CONTROLLER DEPENDENCIES
Provides shared authentication, authorization, and edition context for administrative views.
"""
from typing import Tuple, Dict, Any, Optional
from fastapi import Request, HTTPException, status
from fastapi.responses import RedirectResponse
from sqlalchemy.orm import Session

from app.core.security import RoleEnum
from app.models.user import User
from app.views.deps import get_optional_user
from app.services.master_service import MasterService


def require_super_admin_context(
    request: Request,
    db: Session,
    active_nav_id: str,
) -> Tuple[Optional[User], Optional[Dict[str, Any] | RedirectResponse]]:
    """
    Enforces Super Admin authentication & authorization for HTML views.
    - If unauthenticated / inactive: returns (None, RedirectResponse to /login).
    - If authenticated but not SUPER_ADMIN: raises HTTP 403 Forbidden.
    - If valid SUPER_ADMIN: returns (user, context) containing active/viewing editions and active nav id.
    """
    user = get_optional_user(request, db)
    if not user or not user.is_active:
        return None, RedirectResponse(url="/login", status_code=302)

    if user.role != RoleEnum.SUPER_ADMIN.value:
        raise HTTPException(
            status_code=status.HTTP_403_FORBIDDEN,
            detail="Access denied: Super Admin governance only.",
        )

    all_editions = MasterService.list_editions(db)
    active_edition = MasterService.get_active_edition(db)

    # Resolve read-only viewing edition from query parameter ?edition_id=X
    viewing_edition_id = request.query_params.get("edition_id")
    viewing_edition = None
    if viewing_edition_id:
        try:
            viewing_edition = MasterService.get_edition(db, int(viewing_edition_id))
        except (ValueError, TypeError):
            viewing_edition = None

    if not viewing_edition:
        viewing_edition = active_edition or (all_editions[0] if all_editions else None)

    context = {
        "request": request,
        "user": user,
        "active_edition": active_edition,
        "viewing_edition": viewing_edition,
        "all_editions": all_editions,
        "active_nav_id": active_nav_id,
    }

    return user, context
