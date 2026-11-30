from fastapi import FastAPI

from app.views.auth import router as auth_router
from app.views.dashboard import router as dashboard_router
from app.views.super_admin import router as super_admin_router
from app.views.admin import router as admin_router
from app.views.hos import router as hos_router
from app.views.principal import router as principal_router
from app.views.validator import router as validator_router
from app.views.jury import router as jury_router
from app.views.reports import router as reports_router
from app.views.public import router as public_router
from app.views.administration import router as administration_router

view_routers = [
    auth_router,
    dashboard_router,
    super_admin_router,
    administration_router,
    admin_router,
    hos_router,
    principal_router,
    validator_router,
    jury_router,
    reports_router,
    public_router,
]


def register_view_routers(app: FastAPI) -> None:
    """Mounts all HTML view controllers to the main application instance."""
    for router in view_routers:
        app.include_router(router)
