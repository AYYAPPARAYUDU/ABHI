"""Notification log data model."""
from pydantic import BaseModel, Field
from typing import Optional
from datetime import datetime


class NotificationLog(BaseModel):
    user_email: str
    type: str = "video_ready"  # video_ready, pipeline_complete, affiliate_earning, system
    channel: str = "email"  # email, sms, push, in_app
    subject: str = ""
    message: str = ""
    status: str = "sent"  # sent, failed, pending
    error: Optional[str] = None
    metadata: dict = {}
    created_at: datetime = Field(default_factory=datetime.utcnow)
