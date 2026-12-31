"""
Repurposing Router — Convert videos into Shorts, Blog posts, Podcasts.
"""
import logging
import json
from fastapi import APIRouter, Depends, Request
from services.llm_service import LLMService
from services.youtube_service import YouTubeService
from middleware.auth_middleware import get_optional_user
from middleware.rate_limiter import limiter, AI_GENERATION_LIMIT
from database import get_db_optional
import datetime

logger = logging.getLogger("blast.repurpose")
router = APIRouter()


@router.post("/shorts/{video_id}")
@limiter.limit(AI_GENERATION_LIMIT)
async def generate_shorts(video_id: str, request: Request, user_email: str = Depends(get_optional_user)):
    """Extract the best 15-60 second clips for YouTube Shorts."""
    try:
        video = await YouTubeService.get_video_details(video_id)
        if not video:
            return {"success": False, "message": "Video not found"}
        prompt = f"""Analyze this video and identify 3-5 segments (15-60 seconds each) for viral YouTube Shorts.
Video: "{video['title']}"
Description: {video.get('description', '')[:300]}
Return JSON array: [{{"title":"Short title","hook":"opening hook","start_time":"0:30","end_time":"1:15","topic":"segment topic","viral_score":90,"hashtags":["#short1"]}}]
Return ONLY JSON."""
        text = await LLMService.generate_content(prompt)
        if "```" in text:
            text = text.split("```")[1]
            if text.startswith("json"):
                text = text[4:]
        shorts = json.loads(text.strip())
        return {"success": True, "video_id": video_id, "shorts": shorts, "count": len(shorts)}
    except Exception as e:
        logger.error(f"Shorts error: {e}")
        return {"success": False, "message": str(e)}


@router.post("/blog/{video_id}")
@limiter.limit(AI_GENERATION_LIMIT)
async def generate_blog(video_id: str, request: Request, user_email: str = Depends(get_optional_user)):
    """Convert video into an SEO-optimized blog post."""
    try:
        video = await YouTubeService.get_video_details(video_id)
        if not video:
            return {"success": False, "message": "Video not found"}
        prompt = f"""Convert this YouTube video into a 1500-word SEO blog post.
Title: "{video['title']}"
Description: {video.get('description', '')[:500]}
Create: Headline, meta description (160 chars), H2/H3 structure, introduction, key sections, conclusion with CTA, 5 SEO keywords.
Return markdown format."""
        blog = await LLMService.generate_content(prompt)
        return {"success": True, "video_id": video_id, "blog_post": blog, "word_count": len(blog.split())}
    except Exception as e:
        return {"success": False, "message": str(e)}


@router.post("/podcast/{video_id}")
@limiter.limit(AI_GENERATION_LIMIT)
async def generate_podcast(video_id: str, request: Request, user_email: str = Depends(get_optional_user)):
    """Convert video into a podcast episode script."""
    try:
        video = await YouTubeService.get_video_details(video_id)
        if not video:
            return {"success": False, "message": "Video not found"}
        prompt = f"""Convert this YouTube video into a podcast script.
Title: "{video['title']}"
Create: Engaging intro (30s), clear sections, natural pauses, podcast-friendly language (listeners not viewers), outro with CTA, timestamps."""
        script = await LLMService.generate_content(prompt)
        return {"success": True, "video_id": video_id, "podcast_script": script, "word_count": len(script.split())}
    except Exception as e:
        return {"success": False, "message": str(e)}
