"""
Repurposing Service — Convert long-form videos into Shorts, Blog Posts, and Podcasts.
Extracted from router for clean separation of concerns.
"""
import json
import logging
import datetime
from typing import Optional
from services.llm_service import LLMService
from services.prompt_library import PromptLibrary
from services.youtube_service import YouTubeService
from database import get_db_optional

logger = logging.getLogger("blast.repurposing-service")


class RepurposingService:

    @staticmethod
    async def generate_shorts(video_id: str) -> dict:
        """Extract viral YouTube Shorts segments from a video."""
        video = await YouTubeService.get_video_details(video_id)
        if not video:
            return {"success": False, "message": "Video not found"}

        prompt = PromptLibrary.get_repurpose_shorts_prompt(
            video.get("title", ""),
            video.get("description", "")[:500]
        )
        text = await LLMService.generate_content(prompt)
        shorts = RepurposingService._parse_json(text)

        if shorts is None:
            return {"success": False, "message": "AI returned invalid shorts data"}

        # Persist
        db = get_db_optional()
        if db:
            await db.repurposed_content.update_one(
                {"video_id": video_id, "type": "shorts"},
                {"$set": {"shorts": shorts, "created_at": datetime.datetime.utcnow()}},
                upsert=True
            )

        return {"success": True, "video_id": video_id, "shorts": shorts, "count": len(shorts)}

    @staticmethod
    async def generate_blog(video_id: str) -> dict:
        """Convert a video into an SEO-optimized blog post."""
        video = await YouTubeService.get_video_details(video_id)
        if not video:
            return {"success": False, "message": "Video not found"}

        prompt = PromptLibrary.get_repurpose_blog_prompt(
            video.get("title", ""),
            video.get("description", "")[:500]
        )
        blog = await LLMService.generate_content(prompt)
        word_count = len(blog.split())

        db = get_db_optional()
        if db:
            await db.repurposed_content.update_one(
                {"video_id": video_id, "type": "blog"},
                {"$set": {"blog_post": blog, "word_count": word_count, "created_at": datetime.datetime.utcnow()}},
                upsert=True
            )

        return {"success": True, "video_id": video_id, "blog_post": blog, "word_count": word_count}

    @staticmethod
    async def generate_podcast(video_id: str) -> dict:
        """Convert a video into a podcast episode script."""
        video = await YouTubeService.get_video_details(video_id)
        if not video:
            return {"success": False, "message": "Video not found"}

        prompt = f"""Convert this YouTube video into a podcast episode script.
Title: "{video.get('title', '')}"
Description: {video.get('description', '')[:400]}
Create: Engaging intro (30s), clear sections, natural pauses, podcast-friendly language (listeners not viewers),
outro with CTA, timestamps. Keep it conversational and insightful for Indian tech audience."""
        script = await LLMService.generate_content(prompt)
        word_count = len(script.split())

        db = get_db_optional()
        if db:
            await db.repurposed_content.update_one(
                {"video_id": video_id, "type": "podcast"},
                {"$set": {"podcast_script": script, "word_count": word_count, "created_at": datetime.datetime.utcnow()}},
                upsert=True
            )

        return {"success": True, "video_id": video_id, "podcast_script": script, "word_count": word_count}

    @staticmethod
    async def get_repurposed_content(video_id: str) -> dict:
        """Retrieve all repurposed content for a video."""
        db = get_db_optional()
        if not db:
            return {"success": False, "message": "No database connected"}

        results = {}
        async for doc in db.repurposed_content.find({"video_id": video_id}):
            doc["_id"] = str(doc["_id"])
            results[doc["type"]] = doc

        return {"success": True, "video_id": video_id, "content": results}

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
