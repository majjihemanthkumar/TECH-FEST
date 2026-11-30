import os
import logging
from contextlib import asynccontextmanager
from fastapi import FastAPI, Request
from fastapi.staticfiles import StaticFiles

from app.core.config import settings
from app.core.database import Base, engine
from app.core.background_worker import BackgroundWorker

# API Routers
from app.api.auth import router as auth_router
from app.api.health import router as health_router
from app.api.admin_master import router as admin_router
from app.api.projects import router as project_router, public_router
from app.api.events import router as events_router
from app.api.evaluations import router as evaluations_router
from app.api.certificates import router as certificates_router, public_showcase_router
from app.api.notifications import router as notifications_router
from app.api.reports import router as reports_router
from app.api.validators import router as validators_router

# HTML View Routers & Shared Dependencies
from app.views import register_view_routers
from app.views.deps import templates, get_optional_user

logger = logging.getLogger("polyfest")


@asynccontextmanager
async def lifespan(app: FastAPI):
    """Application lifespan manager: creates database schemas and ensures storage directories."""
    Base.metadata.create_all(bind=engine)
    os.makedirs(os.path.join(os.getcwd(), "uploads", "public", "qr_codes"), exist_ok=True)
    os.makedirs(os.path.join(os.getcwd(), "uploads", "public", "qr_codes", "certificates"), exist_ok=True)
    os.makedirs(os.path.join(os.getcwd(), "uploads", "private", "registrations"), exist_ok=True)
    yield
    BackgroundWorker.shutdown(wait=False)


app = FastAPI(
    title=settings.APP_TITLE,
    description="Poly Techfest 2026-27 Web Application Platform",
    version="1.0.0",
    lifespan=lifespan,
)


@app.middleware("http")
async def add_security_headers(request: Request, call_next):
    """Production Security Headers Middleware: enforces CSP, anti-sniffing, and frame control."""
    response = await call_next(request)
    response.headers["X-Content-Type-Options"] = "nosniff"
    response.headers["X-Frame-Options"] = "SAMEORIGIN"
    response.headers["X-XSS-Protection"] = "1; mode=block"
    response.headers["Referrer-Policy"] = "strict-origin-when-cross-origin"
    response.headers["Permissions-Policy"] = "camera=(), microphone=(), geolocation=()"
    response.headers["Content-Security-Policy"] = (
        "default-src 'self'; "
        "img-src 'self' data: https: blob:; "
        "style-src 'self' 'unsafe-inline' https://fonts.googleapis.com; "
        "font-src 'self' https://fonts.gstatic.com data:; "
        "script-src 'self' 'unsafe-inline'; "
        "connect-src 'self'; "
        "frame-ancestors 'self';"
    )
    if settings.SESSION_COOKIE_SECURE or settings.APP_ENV == "production":
        response.headers["Strict-Transport-Security"] = "max-age=31536000; includeSubDomains"
    return response


# Mount static assets
static_path = os.path.join(os.path.dirname(__file__), "static")
if os.path.exists(static_path):
    app.mount("/static", StaticFiles(directory=static_path), name="static")

# Mount public uploads for QR codes (Private attachments served via authenticated endpoints)
public_uploads_path = os.path.join(os.getcwd(), "uploads", "public")
os.makedirs(os.path.join(public_uploads_path, "qr_codes"), exist_ok=True)
os.makedirs(os.path.join(os.getcwd(), "uploads", "private"), exist_ok=True)
os.makedirs(os.path.join(os.getcwd(), "uploads", "private", "registrations"), exist_ok=True)
app.mount("/uploads/public", StaticFiles(directory=public_uploads_path), name="public_uploads")

# Register REST API Routers
app.include_router(auth_router, prefix="/api")
app.include_router(admin_router, prefix="/api")
app.include_router(project_router, prefix="/api")
app.include_router(events_router, prefix="/api")
app.include_router(evaluations_router, prefix="/api")
app.include_router(certificates_router)
app.include_router(public_showcase_router)
app.include_router(notifications_router)
app.include_router(reports_router)
app.include_router(validators_router)
app.include_router(public_router, prefix="/api")
app.include_router(health_router)

# Register HTML View Routers (Clean separation per FOLDERSTRUCTURE.md)
register_view_routers(app)
