"""
POLYTECHFEST 2026–27 — SUPER ADMIN VIEWS (LEGACY COMPATIBILITY ROUTER)
Phase 12: Converts legacy /admin/master to an authenticated 302 redirect to /admin/master-data.
"""
from fastapi import APIRouter, Depends, Request, HTTPException, status
from fastapi.responses import RedirectResponse
from sqlalchemy.orm import Session

from app.core.database import get_db
from app.core.security import RoleEnum
from app.views.deps import get_optional_user

router = APIRouter(tags=["Super Admin Views (Legacy Compatibility)"])


@router.get("/admin/master", response_class=RedirectResponse, status_code=status.HTTP_302_FOUND)
def admin_master_page(request: Request, db: Session = Depends(get_db)):
    """Legacy Master Configuration Console route.

    Preserves strict RBAC:
    - Unauthenticated: Redirects to /login (HTTP 302).
    - Non-Super Admin (Admin, HOS, etc.): Returns HTTP 403 Forbidden.
    - Super Admin: Redirects to /admin/master-data (HTTP 302) with query parameters preserved.
    """
    user = get_optional_user(request, db)
    if not user or not user.is_active:
        return RedirectResponse(url="/login", status_code=status.HTTP_302_FOUND)

    # Restrict to Super Admin governance (HTTP 403 for Admin and other roles)
    if user.role != RoleEnum.SUPER_ADMIN.value:
        raise HTTPException(
            status_code=status.HTTP_403_FORBIDDEN,
            detail="Access denied: Master Configuration Console is restricted to Super Admin governance.",
        )

    # Redirect authorized Super Admin to the new modular Master Data Console
    query_str = request.url.query
    destination = "/admin/master-data" + (f"?{query_str}" if query_str else "")
    return RedirectResponse(url=destination, status_code=status.HTTP_302_FOUND)
