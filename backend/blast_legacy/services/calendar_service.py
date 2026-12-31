"""
Calendar Service — AI-powered content calendar generation & management.
Extracted from router for clean separation of concerns.
"""
import json
import datetime
import logging
from typing import Optional
from services.llm_service import LLMService
from services.prompt_library import PromptLibrary
from database import get_db_optional

logger = logging.getLogger("blast.calendar-service")


class CalendarService:

    @staticmethod
    async def generate_calendar(days: int, niche: str, upload_frequency: int, user_email: str = "anon") -> dict:
        """Generate an AI-optimized content calendar."""
        start_date = datetime.date.today().isoformat()
        prompt = PromptLibrary.get_calendar_generation_prompt(days, niche, upload_frequency, start_date)

        text = await LLMService.generate_content(prompt)
        calendar = CalendarService._parse_json(text)

        if calendar is None:
            return {"success": False, "message": "AI returned invalid calendar format"}

        # Persist to MongoDB
        db = get_db_optional()
        if db:
            await db.content_calendar.update_one(
                {"user_email": user_email},
                {"$set": {
                    "calendar": calendar,
                    "days": days,
                    "niche": niche,
                    "upload_frequency": upload_frequency,
                    "generated_at": datetime.datetime.utcnow(),
                    "updated_at": datetime.datetime.utcnow(),
                }},
                upsert=True
            )
            logger.info(f"Calendar saved for {user_email} — {len(calendar)} entries")

        return {"success": True, "data": calendar, "total_days": len(calendar)}

    @staticmethod
    async def get_current_calendar(user_email: str = "anon") -> dict:
        """Retrieve the saved calendar from MongoDB."""
        db = get_db_optional()
        if not db:
            return {"success": True, "data": [], "message": "No database connected"}

        cal = await db.content_calendar.find_one({"user_email": user_email})
        if cal:
            cal["_id"] = str(cal["_id"])
            return {"success": True, "data": cal.get("calendar", []), "generated_at": str(cal.get("generated_at", ""))}
        return {"success": True, "data": [], "message": "No calendar found. Generate one first!"}

    @staticmethod
    async def suggest_next_video() -> dict:
        """AI suggests the best next video to create."""
        prompt = f"""Based on current YouTube trends on {datetime.date.today()}, suggest the BEST next video for BLAST (@BLAST.5), an Indian tech channel.
Return ONLY JSON: {{"topic":"video topic","reason":"why it will perform well","estimated_views":15000,"optimal_time":"3 PM IST","keywords":["kw1","kw2"],"affiliate_products":["product1"]}}"""
        text = await LLMService.generate_content(prompt)
        suggestion = CalendarService._parse_json(text)
        if suggestion is None:
            return {"success": False, "message": "AI returned invalid suggestion"}
        return {"success": True, "data": suggestion}

    @staticmethod
    async def update_calendar_entry(date_str: str, updates: dict, user_email: str = "anon") -> dict:
        """Update a specific day in the calendar."""
        db = get_db_optional()
        if not db:
            return {"success": False, "message": "No database connected"}

        cal_doc = await db.content_calendar.find_one({"user_email": user_email})
        if not cal_doc or not cal_doc.get("calendar"):
            return {"success": False, "message": "No calendar found"}

        calendar = cal_doc["calendar"]
        updated = False
        for entry in calendar:
            if entry.get("date") == date_str:
                entry.update(updates)
                updated = True
                break

        if not updated:
            return {"success": False, "message": f"No entry found for date {date_str}"}

        await db.content_calendar.update_one(
            {"user_email": user_email},
            {"$set": {"calendar": calendar, "updated_at": datetime.datetime.utcnow()}}
        )
        return {"success": True, "message": f"Calendar entry for {date_str} updated"}

    @staticmethod
    def _parse_json(text: str) -> Optional[any]:
        """Clean and parse JSON from AI response."""
        try:
            if "```" in text:
                text = text.split("```")[1]
                if text.startswith("json"):
                    text = text[4:]
            return json.loads(text.strip())
        except (json.JSONDecodeError, IndexError):
            return None
