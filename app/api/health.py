from datetime import datetime, timezone
import zoneinfo
from fastapi import APIRouter, Depends
from sqlalchemy import text
from sqlalchemy.orm import Session

from app.api.deps import get_db
from app.core.config import settings

router = APIRouter(tags=["Health"])


def get_ist_timezone():
    try:
        return zoneinfo.ZoneInfo(settings.TIMEZONE)
    except Exception:
        # Fallback to fixed IST offset (+05:30) if system lacks tzdata
        from datetime import timezone, timedelta
        return timezone(timedelta(hours=5, minutes=30), name="IST")


@router.get("/health")
@router.get("/api/health")
def health_check(db: Session = Depends(get_db)):
    """System health check endpoint verifying database connectivity and IST time."""
    db_ok = False
    try:
        db.execute(text("SELECT 1"))
        db_ok = True
    except Exception:
        db_ok = False

    ist_tz = get_ist_timezone()
    current_ist = datetime.now(timezone.utc).astimezone(ist_tz)

    return {
        "status": "healthy" if db_ok else "unhealthy",
        "app_title": settings.APP_TITLE,
        "environment": settings.APP_ENV,
        "database_connected": db_ok,
        "server_time_utc": datetime.now(timezone.utc).isoformat(),
        "time_ist": current_ist.strftime("%Y-%m-%d %H:%M:%S %Z"),
    }

