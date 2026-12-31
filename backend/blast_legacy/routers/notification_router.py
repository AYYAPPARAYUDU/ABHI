"""
Notification Router — Email + SMS endpoints
POST /api/notify/video-ready  → Send alert when video is created
POST /api/notify/test         → Test notification config
POST /api/notify/message      → General message notification
GET  /api/notify/config       → Check notification config status
"""
from fastapi import APIRouter
from pydantic import BaseModel
from typing import Optional
from services.notification_service import NotificationService
import os

router = APIRouter()


class VideoReadyPayload(BaseModel):
    video_title: str
    url: Optional[str] = None
    views: Optional[int] = None
    seo_score: Optional[int] = None
    ctr_score: Optional[int] = None


class MessagePayload(BaseModel):
    message: str
    type: Optional[str] = "info"


@router.post("/video-ready")
async def notify_video_ready(payload: VideoReadyPayload):
    """Trigger email + SMS notification when video creation is complete."""
    result = await NotificationService.notify_video_created(
        video_title=payload.video_title,
        video_details={
            "url": payload.url or "",
            "views": payload.views or 0,
            "seo_score": payload.seo_score or 0,
            "ctr_score": payload.ctr_score or 0,
        }
    )
    return {"success": True, "data": result}


@router.post("/test")
async def send_test_notification():
    """Send test notification to verify email + SMS config."""
    result = await NotificationService.send_test_notification()
    return {"success": True, "data": result}


@router.post("/message")
async def send_message_notification(payload: MessagePayload):
    """Send a custom message via email + SMS."""
    email_result = await NotificationService.send_email(
        subject=f"[Blast AI] {payload.type.upper()} Alert",
        body_html=f"<h2>{payload.message}</h2>",
        body_text=payload.message
    )
    sms_result = await NotificationService.send_sms(payload.message)
    return {"success": True, "data": {"email": email_result, "sms": sms_result}}


@router.get("/config")
async def get_notification_config():
    """Check notification configuration status."""
    gmail_configured = bool(os.getenv("GMAIL_APP_PASSWORD", "")) and \
                       os.getenv("GMAIL_APP_PASSWORD") != "your_gmail_app_password_here"
    sms_configured = bool(os.getenv("FAST2SMS_API_KEY", "")) and \
                     os.getenv("FAST2SMS_API_KEY") != "your_fast2sms_api_key_here"

    return {
        "success": True,
        "data": {
            "email": {
                "configured": gmail_configured,
                "to": os.getenv("NOTIFY_EMAIL", "ayyapparayudu.ravuvari@gmail.com"),
                "from": os.getenv("GMAIL_SENDER", ""),
                "provider": "Gmail SMTP (TLS 465)"
            },
            "sms": {
                "configured": sms_configured,
                "to": os.getenv("NOTIFY_PHONE", "9390598938"),
                "provider": "Fast2SMS (India)"
            },
            "setup_instructions": {
                "email": "Generate Gmail App Password at https://myaccount.google.com/apppasswords and set GMAIL_APP_PASSWORD in .env",
                "sms": "Get free API key from https://www.fast2sms.com and set FAST2SMS_API_KEY in .env"
            }
        }
    }
