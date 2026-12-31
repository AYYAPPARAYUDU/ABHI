"""
Schedule Service — Optimal upload timing engine for Indian YouTube audience.
Uses statistical models and configurable time slots, NOT external AI/LLM.

Timing is based on:
- Indian YouTube peak hours (research-based)
- Configurable via .env (DRIVE_UPLOAD_TIMES)
- Day-of-week adjustments (weekends shift)
- Random jitter to appear natural
- Performance-based refinement from historical data
"""
import os
import random
import logging
from datetime import datetime, timedelta, time as dtime, date
from typing import List, Dict, Any, Optional

from dotenv import load_dotenv

load_dotenv()

logger = logging.getLogger("blast.schedule")

# ── Config ────────────────────────────────────────────────────────────────────
DAILY_UPLOADS = int(os.getenv("DRIVE_DAILY_UPLOADS", "3"))
UPLOAD_TIMES_STR = os.getenv("DRIVE_UPLOAD_TIMES", "09:00,14:00,18:30")
DEFAULT_PRIVACY = os.getenv("DRIVE_DEFAULT_PRIVACY", "public")

# Parse configured times
BASE_TIMES: List[dtime] = []
for t in UPLOAD_TIMES_STR.split(","):
    t = t.strip()
    if t:
        parts = t.split(":")
        BASE_TIMES.append(dtime(int(parts[0]), int(parts[1])))

# Indian public holidays (static list — approximate for 2026)
INDIAN_HOLIDAYS = {
    (1, 26),   # Republic Day
    (3, 10),   # Holi (approximate)
    (4, 14),   # Ambedkar Jayanti
    (5, 1),    # May Day
    (8, 15),   # Independence Day
    (10, 2),   # Gandhi Jayanti
    (10, 12),  # Dussehra (approximate)
    (10, 31),  # Halloween / regional holiday
    (11, 1),   # Diwali (approximate)
    (12, 25),  # Christmas
}

# YouTube India peak engagement windows (IST)
PEAK_WINDOWS = {
    "morning": {"start": dtime(8, 30), "end": dtime(10, 30), "weight": 0.7},
    "afternoon": {"start": dtime(13, 0), "end": dtime(15, 0), "weight": 0.8},
    "evening": {"start": dtime(17, 30), "end": dtime(20, 30), "weight": 1.0},  # Highest engagement
}


class ScheduleService:
    """Intelligent scheduling engine for YouTube uploads."""

    @staticmethod
    def get_optimal_times(
        target_date: date = None, count: int = None
    ) -> List[Dict[str, Any]]:
        """
        Get optimal upload times for a specific date.
        Uses base times + adjustments for day-of-week and holidays.

        Returns list of dicts with:
          - time: ISO time string
          - slot_name: morning/afternoon/evening
          - reason: Why this time was chosen
          - confidence: 0-100 confidence score
        """
        target_date = target_date or date.today()
        count = count or DAILY_UPLOADS

        # Get base times (configured or default)
        times = list(BASE_TIMES)

        # Ensure we have enough times
        while len(times) < count:
            # Add extra slots in the evening peak
            extra_hour = 19 + len(times) - len(BASE_TIMES)
            if extra_hour < 22:
                times.append(dtime(extra_hour, 0))
            else:
                times.append(dtime(12, 0))

        # Limit to requested count
        times = times[:count]

        # Day-of-week adjustments
        day_of_week = target_date.weekday()  # 0=Mon, 6=Sun
        is_weekend = day_of_week >= 5
        is_holiday = (target_date.month, target_date.day) in INDIAN_HOLIDAYS

        results = []
        slot_names = ["morning", "afternoon", "evening", "late_evening", "night"]

        for i, t in enumerate(times):
            adjusted_time = t
            reason_parts = []
            confidence = 80

            slot_name = slot_names[i] if i < len(slot_names) else f"slot_{i+1}"

            # Weekend: shift morning 1 hour later (people sleep in)
            if is_weekend and i == 0 and t.hour < 11:
                adjusted_time = dtime(t.hour + 1, t.minute)
                reason_parts.append("Weekend shift (+1hr morning)")
                confidence += 5

            # Holiday: shift to prime entertainment hours
            if is_holiday:
                if i == 0:
                    adjusted_time = dtime(10, 30)
                    reason_parts.append("Holiday — shifted to leisure morning")
                elif i == 1:
                    adjusted_time = dtime(14, 30)
                    reason_parts.append("Holiday — afternoon leisure window")
                confidence += 5

            # Add random jitter (±15 minutes) to seem natural
            jitter_mins = random.randint(-15, 15)
            total_mins = adjusted_time.hour * 60 + adjusted_time.minute + jitter_mins
            total_mins = max(360, min(1380, total_mins))  # Clamp 6:00-23:00
            adjusted_time = dtime(total_mins // 60, total_mins % 60)

            if not reason_parts:
                # Determine which peak window this falls in
                for window_name, window in PEAK_WINDOWS.items():
                    if window["start"] <= adjusted_time <= window["end"]:
                        reason_parts.append(
                            f"Within {window_name} peak window (India)"
                        )
                        confidence = int(confidence * window["weight"])
                        break
                else:
                    reason_parts.append("Configured upload time (IST)")

            results.append(
                {
                    "time": adjusted_time.strftime("%H:%M"),
                    "datetime": datetime.combine(
                        target_date, adjusted_time
                    ).isoformat(),
                    "slot_name": slot_name,
                    "slot_index": i,
                    "reason": "; ".join(reason_parts) if reason_parts else "Scheduled slot",
                    "confidence": min(100, confidence),
                    "is_weekend": is_weekend,
                    "is_holiday": is_holiday,
                }
            )

        return results

    @staticmethod
    async def create_daily_queue(
        db, target_date: date = None, videos: list = None
    ) -> List[Dict[str, Any]]:
        """
        Create a daily upload queue: select videos + assign time slots.
        Saves queue entries to MongoDB.

        Args:
            db: MongoDB database instance
            target_date: Date for the queue (default: today)
            videos: Pre-selected videos (default: pick from unuploaded pool)
        """
        target_date = target_date or date.today()
        times = ScheduleService.get_optimal_times(target_date)

        if not videos:
            # Import here to avoid circular
            from services.drive_video_service import DriveVideoService
            videos = await DriveVideoService.get_unqueued_videos(db)

        if not videos:
            logger.warning("[Schedule] No videos available to queue!")
            return []

        # Select videos: take first N (ordered by creation time from Drive)
        selected = videos[: len(times)]

        queue_entries = []
        for i, (video, time_slot) in enumerate(zip(selected, times)):
            entry = {
                "drive_file_id": video["file_id"],
                "filename": video["name"],
                "title": video.get("generated_title", video["name"]),
                "description": video.get("generated_description", ""),
                "tags": video.get("generated_tags", []),
                "privacy": DEFAULT_PRIVACY,
                "scheduled_date": target_date.isoformat(),
                "scheduled_time": time_slot["time"],
                "scheduled_datetime": time_slot["datetime"],
                "slot_name": time_slot["slot_name"],
                "slot_index": i,
                "status": "queued",
                "size_mb": video.get("size_mb", 0),
                "thumbnail_link": video.get("thumbnail_link", ""),
                "created_at": datetime.utcnow(),
                "time_reason": time_slot["reason"],
                "confidence": time_slot["confidence"],
            }
            queue_entries.append(entry)

        # Save to MongoDB
        if db is not None and queue_entries:
            # Remove old queue for this date first
            await db.drive_queue.delete_many(
                {"scheduled_date": target_date.isoformat()}
            )
            result = await db.drive_queue.insert_many(queue_entries)
            for entry, oid in zip(queue_entries, result.inserted_ids):
                entry["_id"] = str(oid)

            logger.info(
                f"[Schedule] Created queue: {len(queue_entries)} videos for {target_date}"
            )

        return queue_entries

    @staticmethod
    async def get_daily_queue(db, target_date: date = None) -> List[dict]:
        """Get the upload queue for a specific date."""
        if db is None:
            return []

        target_date = target_date or date.today()
        cursor = (
            db.drive_queue.find({"scheduled_date": target_date.isoformat()})
            .sort("slot_index", 1)
        )
        queue = []
        async for doc in cursor:
            doc["_id"] = str(doc["_id"])
            queue.append(doc)
        return queue

    @staticmethod
    async def update_queue_item(db, item_id: str, updates: dict) -> bool:
        """Update a queue item (title, description, tags, time, privacy)."""
        if db is None:
            return False

        from bson import ObjectId

        allowed_fields = {
            "title", "description", "tags", "privacy",
            "scheduled_time", "scheduled_datetime",
        }
        filtered = {k: v for k, v in updates.items() if k in allowed_fields}
        if not filtered:
            return False

        filtered["updated_at"] = datetime.utcnow()
        result = await db.drive_queue.update_one(
            {"_id": ObjectId(item_id)},
            {"$set": filtered},
        )
        return result.modified_count > 0

    @staticmethod
    async def remove_queue_item(db, item_id: str) -> bool:
        """Remove a video from the queue."""
        if db is None:
            return False

        from bson import ObjectId

        result = await db.drive_queue.delete_one({"_id": ObjectId(item_id)})
        return result.deleted_count > 0

    @staticmethod
    def get_weekly_forecast(start_date: date = None) -> List[Dict[str, Any]]:
        """Generate a 7-day upload forecast."""
        start_date = start_date or date.today()
        forecast = []

        for day_offset in range(7):
            d = start_date + timedelta(days=day_offset)
            times = ScheduleService.get_optimal_times(d)
            forecast.append(
                {
                    "date": d.isoformat(),
                    "day_name": d.strftime("%A"),
                    "is_weekend": d.weekday() >= 5,
                    "is_holiday": (d.month, d.day) in INDIAN_HOLIDAYS,
                    "upload_count": len(times),
                    "slots": times,
                }
            )

        return forecast

    @staticmethod
    def get_schedule_config() -> dict:
        """Return current scheduling configuration."""
        return {
            "daily_uploads": DAILY_UPLOADS,
            "upload_times": [t.strftime("%H:%M") for t in BASE_TIMES],
            "default_privacy": DEFAULT_PRIVACY,
            "timezone": "Asia/Kolkata (IST)",
            "peak_windows": {
                name: {
                    "start": w["start"].strftime("%H:%M"),
                    "end": w["end"].strftime("%H:%M"),
                    "weight": w["weight"],
                }
                for name, w in PEAK_WINDOWS.items()
            },
            "adjustments": {
                "weekend_shift": "+1 hour for morning slot",
                "holiday_shift": "Shifted to leisure hours",
                "jitter": "±15 minutes random jitter",
            },
        }
