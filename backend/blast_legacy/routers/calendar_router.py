"""
Calendar Router — AI-powered 30-day content calendar.
"""
import logging
import json
import datetime
from fastapi import APIRouter, Depends, Request
from services.llm_service import LLMService
from middleware.auth_middleware import get_optional_user
from middleware.rate_limiter import limiter, AI_GENERATION_LIMIT
from models.requests import CalendarGenerateRequest
from database import get_db_optional

logger = logging.getLogger("blast.calendar")
router = APIRouter()


@router.post("/generate")
@limiter.limit(AI_GENERATION_LIMIT)
async def generate_calendar(body: CalendarGenerateRequest, request: Request, user_email: str = Depends(get_optional_user)):
    """Generate AI-optimized content calendar."""
    try:
        today = datetime.date.today()
        prompt = f"""Create an optimized {body.days}-day YouTube content calendar for BLAST channel (@BLAST.5).
Niche: {body.niche} | Upload frequency: {body.upload_frequency} videos/week | Start: {today}

For each upload day return JSON array:
[{{"date":"YYYY-MM-DD","day":"Monday","upload_time":"3:00 PM IST","video_title":"SEO title",
"topic":"subject","content_type":"tutorial|news|deep-dive|short","target_duration":12,
"predicted_views":8000,"keywords":["kw1","kw2"],"affiliate_products":["Product - ₹500"],
"trending_reason":"why this topic now"}}]

Return ONLY JSON array, no markdown."""
        text = await LLMService.generate_content(prompt)
        if "```" in text:
            text = text.split("```")[1]
            if text.startswith("json"):
                text = text[4:]
        calendar = json.loads(text.strip())
        db = get_db_optional()
        if db:
            await db.content_calendar.update_one(
                {"user_email": user_email or "anon"},
                {"$set": {"calendar": calendar, "days": body.days, "niche": body.niche, "updated_at": datetime.datetime.utcnow()}},
                upsert=True)
        return {"success": True, "data": calendar, "total_days": len(calendar)}
    except json.JSONDecodeError:
        return {"success": False, "message": "AI returned invalid calendar format"}
    except Exception as e:
        logger.error(f"Calendar error: {e}")
        return {"success": False, "message": str(e)}


@router.get("/current")
async def get_current_calendar(request: Request, user_email: str = Depends(get_optional_user)):
    """Get saved content calendar."""
    db = get_db_optional()
    if not db:
        return {"success": True, "data": [], "message": "No calendar saved yet"}
    cal = await db.content_calendar.find_one({"user_email": user_email or "anon"})
    if cal:
        cal["_id"] = str(cal["_id"])
        return {"success": True, "data": cal.get("calendar", [])}
    return {"success": True, "data": [], "message": "No calendar found. Generate one first!"}


@router.get("/suggest-next")
@limiter.limit(AI_GENERATION_LIMIT)
async def suggest_next_video(request: Request):
    """AI suggests the best next video to create."""
    try:
        prompt = f"""Based on current YouTube trends on {datetime.date.today()}, suggest the BEST next video for BLAST (@BLAST.5), an Indian tech channel.
Return ONLY JSON: {{"topic":"video topic","reason":"why it will perform well","estimated_views":15000,"optimal_time":"3 PM IST","keywords":["kw1","kw2"],"affiliate_products":["product1"]}}"""
        text = await LLMService.generate_content(prompt)
        if "```" in text:
            text = text.split("```")[1]
            if text.startswith("json"):
                text = text[4:]
        suggestion = json.loads(text.strip())
        return {"success": True, "data": suggestion}
    except Exception as e:
        return {"success": False, "message": str(e)}
