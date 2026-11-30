from typing import List, Optional
from fastapi import APIRouter, Depends, HTTPException, Query, status
from sqlalchemy.orm import Session

from app.core.database import get_db
from app.api.deps import get_current_user, require_roles
from app.core.security import RoleEnum
from app.models.user import User
from app.models.notification import Notification
from app.schemas.notification import NotificationResponse, NotificationRetryResponse
from app.services.notification_service import NotificationService

router = APIRouter(prefix="/api/notifications", tags=["Notifications"])


@router.get("", response_model=List[NotificationResponse])
def get_notifications(
    trigger: Optional[str] = Query(None, description="Filter by event trigger (e.g. TRIG-01)"),
    status: Optional[str] = Query(None, description="Filter by status (PENDING, SENT, FAILED, RETRY)"),
    limit: int = Query(50, ge=1, le=200),
    offset: int = Query(0, ge=0),
    db: Session = Depends(get_db),
    current_user: User = Depends(get_current_user),
):
    """
    Returns notification history with strict server-side role scoping:
    - Super Admin / Admin: Statewide access
    - Principal: Institution-scoped access
    - Zonal Principal: Zone-scoped access
    - Others: Only notifications addressed directly to the user
    """
    notifications = NotificationService.list_notifications(
        db=db,
        user=current_user,
        trigger_filter=trigger,
        status_filter=status,
        limit=limit,
        offset=offset,
    )
    return notifications


@router.post("/{notification_id}/retry", response_model=NotificationResponse)
def retry_single_notification(
    notification_id: int,
    db: Session = Depends(get_db),
    current_user: User = Depends(require_roles(RoleEnum.SUPER_ADMIN, RoleEnum.ADMIN, RoleEnum.STATE_DIRECTOR)),
):
    """
    Manually retries a failed notification (Admin / Super Admin / State Director only).
    """
    notif = db.query(Notification).filter(Notification.id == notification_id).first()
    if not notif:
        raise HTTPException(
            status_code=status.HTTP_404_NOT_FOUND,
            detail=f"Notification #{notification_id} not found.",
        )

    NotificationService.retry_notification(db, notification_id)
    db.refresh(notif)
    return notif


@router.post("/retry-batch", response_model=NotificationRetryResponse)
def retry_batch_notifications(
    max_items: int = Query(20, ge=1, le=100),
    db: Session = Depends(get_db),
    current_user: User = Depends(require_roles(RoleEnum.SUPER_ADMIN, RoleEnum.ADMIN, RoleEnum.STATE_DIRECTOR)),
):
    """
    Batch retries pending failed or retry notifications (Admin / Super Admin / State Director only).
    """
    count = NotificationService.process_pending_retries(db, max_items=max_items)
    return NotificationRetryResponse(
        success=True,
        retried_count=count,
        message=f"Successfully processed {count} pending notification retries.",
    )

