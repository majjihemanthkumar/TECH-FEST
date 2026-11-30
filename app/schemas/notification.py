from datetime import datetime
from typing import Optional, List
from pydantic import BaseModel, ConfigDict


class NotificationResponse(BaseModel):
    id: int
    event_trigger: str
    recipient_user_id: Optional[int] = None
    recipient_name: Optional[str] = None
    recipient_email: Optional[str] = None
    recipient_phone: Optional[str] = None
    channel: str
    subject: str
    body: str
    status: str
    retry_count: int
    max_retries: int
    error_message: Optional[str] = None
    reference_id: Optional[str] = None
    sent_at: Optional[datetime] = None
    created_at: datetime

    model_config = ConfigDict(from_attributes=True)


class NotificationRetryResponse(BaseModel):
    success: bool
    retried_count: int
    message: str
