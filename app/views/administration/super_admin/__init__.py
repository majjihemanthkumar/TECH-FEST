"""
POLYTECHFEST 2026–27 — SUPER ADMIN SUB-ROUTER
Aggregates all eight authoritative Super Admin page controllers under /admin prefix.
"""
from fastapi import APIRouter
from fastapi.responses import RedirectResponse

from app.views.administration.super_admin.dashboard import router as dashboard_router
from app.views.administration.super_admin.editions import router as editions_router
from app.views.administration.super_admin.master_data import router as master_data_router
from app.views.administration.super_admin.admin_management import router as admin_management_router
from app.views.administration.super_admin.event_evaluation import router as event_evaluation_router
from app.views.administration.super_admin.system_security import router as system_security_router
from app.views.administration.super_admin.audit_logs import router as audit_logs_router
from app.views.administration.super_admin.governance import router as governance_router

router = APIRouter(prefix="/admin", tags=["Super Admin"])

# Mount all 8 authoritative section controllers
router.include_router(dashboard_router)
router.include_router(editions_router)
router.include_router(master_data_router)
router.include_router(admin_management_router)
router.include_router(event_evaluation_router)
router.include_router(system_security_router)
router.include_router(audit_logs_router)
router.include_router(governance_router)


@router.get("", include_in_schema=False)
@router.get("/", include_in_schema=False)
def super_admin_root_redirect():
    """Redirect /admin or /admin/ to /admin/dashboard."""
    return RedirectResponse(url="/admin/dashboard", status_code=302)
