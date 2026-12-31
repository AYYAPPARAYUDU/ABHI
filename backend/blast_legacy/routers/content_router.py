"""
Content Router — Real YouTube Videos + AI Content Generation v3.1
Fixes:
- JSON parsing uses LLMService.strip_json_fences (BUG-2/BUG-9)
- Added new growth, monetization, thumbnail endpoints (FEAT-5)
- Topics endpoint now tries real YouTube trending API first
"""
import os
import json
import logging
import datetime
from fastapi import APIRouter, Depends, Request
from services.youtube_service import YouTubeService
from services.notification_service import NotificationService
from services.llm_service import LLMService
from services.prompt_library import PromptLibrary
from middleware.auth_middleware import get_current_user, get_optional_user
from middleware.rate_limiter import limiter, AI_GENERATION_LIMIT
from models.requests import GenerateScriptRequest, OptimizeSeoRequest
from database import get_db_optional

logger = logging.getLogger("blast.content")
router = APIRouter()

_TOPICS_CACHE: dict = {"ts": 0.0, "data": None, "source": "cache"}
TOPICS_CACHE_TTL = 1800  # 30 minutes


@router.get("/videos")
async def get_recent_videos(request: Request):
    """Real videos from BLAST channel uploads playlist."""
    try:
        videos = await YouTubeService.get_recent_videos(max_results=15)
        return {"success": True, "data": videos, "count": len(videos)}
    except Exception as e:
        logger.error(f"Error fetching videos: {e}")
        return {"success": False, "message": str(e), "data": []}


@router.get("/videos/{video_id}")
async def get_video_details(video_id: str, request: Request):
    """Real video details from YouTube API."""
    if not video_id or len(video_id) < 5:
        return {"success": False, "message": "Invalid video ID"}
    try:
        video = await YouTubeService.get_video_details(video_id)
        if not video:
            return {"success": False, "message": "Video not found"}
        return {"success": True, "data": video}
    except Exception as e:
        logger.error(f"Error fetching video {video_id}: {e}")
        return {"success": False, "message": str(e)}


@router.get("/topics")
@limiter.limit(AI_GENERATION_LIMIT)
async def get_trending_topics(request: Request, force: bool = False):
    """AI-powered trending topics with 30-min cache so UI loads in <5ms."""
    import time as _t
    now = _t.time()
    if not force and _TOPICS_CACHE["data"] and (now - _TOPICS_CACHE["ts"]) < TOPICS_CACHE_TTL:
        return {"success": True, "data": _TOPICS_CACHE["data"], "source": _TOPICS_CACHE["source"]}

    # Try real YouTube trending first
    try:
        real_trends = await YouTubeService.get_trending_topics()
        if real_trends:
            _TOPICS_CACHE.update({"ts": now, "data": real_trends, "source": "youtube_api"})
            return {"success": True, "data": real_trends, "source": "youtube_api"}
    except Exception as e:
        logger.warning(f"[Content] YouTube trending failed, using AI fallback: {e}")

    # AI fallback
    try:
        today = datetime.datetime.now().strftime("%Y-%m-%d")
        prompt = f"""Today is {today}. Analyze and return the top 6 trending YouTube topics
for a Telugu/Indian tech & AI channel called BLAST (@BLAST.5).
Focus on: AI tools, Python, automation, tech news, coding tutorials, YouTube growth.

Return ONLY a JSON array (no markdown, no code fences):
[
  {{
    "title": "specific trending video topic",
    "score": 0-100,
    "keywords": ["kw1", "kw2", "kw3"],
    "status": "hot|trending|new",
    "reason": "one line why this is trending now",
    "estimated_views": "50K-200K"
  }}
]"""
        text = await LLMService.generate_content(prompt)
        clean = LLMService.strip_json_fences(text)
        topics = json.loads(clean)
        _TOPICS_CACHE.update({"ts": now, "data": topics, "source": "ai_generated"})
        return {"success": True, "data": topics, "source": "ai_generated"}
    except json.JSONDecodeError as e:
        logger.warning(f"[Content] JSON parse error in topics: {e}")
        return {"success": False, "message": "AI returned invalid format", "data": []}
    except Exception as e:
        logger.error(f"[Content] Error getting topics: {e}")
        return {"success": False, "message": str(e), "data": []}


@router.post("/generate-script")
@limiter.limit(AI_GENERATION_LIMIT)
async def generate_video_script(
    body: GenerateScriptRequest,
    request: Request,
    user_email: str = Depends(get_optional_user),
):
    """Generate full video script using production prompt from PromptLibrary."""
    try:
        prompt = PromptLibrary.get_script_generation_prompt(
            topic=body.topic,
            channel_name="BLAST",
            duration_mins=body.duration_mins,
        )
        script = await LLMService.generate_content(prompt, user_email=user_email)
        word_count = len(script.split())

        # Save to DB if available
        db = get_db_optional()
        if db is not None:
            await db.scripts.insert_one({
                "topic": body.topic,
                "script_text": script,
                "word_count": word_count,
                "duration_mins": body.duration_mins,
                "user_email": user_email or "anonymous",
                "status": "generated",
                "created_at": datetime.datetime.utcnow(),
            })

        # Send notification (non-blocking)
        try:
            await NotificationService.notify_video_created(
                video_title=body.topic,
                video_details={"script_words": word_count, "duration": body.duration_mins},
            )
        except Exception:
            pass

        return {
            "success": True,
            "data": {
                "topic": body.topic,
                "script": script,
                "word_count": word_count,
                "estimated_duration_mins": round(word_count / 150, 1),
                "generated_at": datetime.datetime.now().isoformat(),
            },
        }
    except Exception as e:
        logger.error(f"[Content] Script generation error: {e}")
        return {"success": False, "message": str(e)}


@router.post("/optimize-seo")
@limiter.limit(AI_GENERATION_LIMIT)
async def optimize_video_seo(
    body: OptimizeSeoRequest,
    request: Request,
    user_email: str = Depends(get_optional_user),
):
    """AI SEO optimization for title, tags, and description."""
    try:
        prompt = PromptLibrary.get_seo_optimization_prompt(body.title, getattr(body, "description", ""))
        text = await LLMService.generate_content(prompt, user_email=user_email)
        clean = LLMService.strip_json_fences(text)
        data = json.loads(clean)
        return {"success": True, "data": data}
    except json.JSONDecodeError:
        return {"success": False, "message": "AI returned invalid JSON format. Try again."}
    except Exception as e:
        logger.error(f"[Content] SEO optimization error: {e}")
        return {"success": False, "message": str(e)}


@router.post("/viral-strategies")
@limiter.limit(AI_GENERATION_LIMIT)
async def get_viral_strategies(
    request: Request,
    user_email: str = Depends(get_optional_user),
):
    """AI-powered viral growth strategies for BLAST channel."""
    try:
        # Get current subscriber count from YouTube API
        stats = await YouTubeService.get_channel_stats()
        current_subs = stats.get("subscriberCount", 85400)
        target_subs = current_subs + 10000

        prompt = PromptLibrary.get_viral_growth_prompt("BLAST", current_subs, target_subs)
        text = await LLMService.generate_content(prompt, user_email=user_email)
        clean = LLMService.strip_json_fences(text)
        data = json.loads(clean)
        return {
            "success": True,
            "data": data,
            "channel": {"current_subs": current_subs, "target_subs": target_subs},
        }
    except json.JSONDecodeError:
        return {"success": False, "message": "AI format error. Try again."}
    except Exception as e:
        logger.error(f"[Content] Viral strategies error: {e}")
        return {"success": False, "message": str(e)}


@router.post("/monetization-plan")
@limiter.limit(AI_GENERATION_LIMIT)
async def get_monetization_plan(
    request: Request,
    user_email: str = Depends(get_optional_user),
):
    """AI-powered monetization strategy for BLAST channel."""
    try:
        stats = await YouTubeService.get_channel_stats()
        monthly_views = stats.get("viewCount", 1254300) // 12

        prompt = PromptLibrary.get_monetization_prompt("BLAST", monthly_views, "AI & Tech (Indian)")
        text = await LLMService.generate_content(prompt, user_email=user_email)
        clean = LLMService.strip_json_fences(text)
        data = json.loads(clean)
        return {
            "success": True,
            "data": data,
            "estimated_monthly_views": monthly_views,
        }
    except json.JSONDecodeError:
        return {"success": False, "message": "AI format error. Try again."}
    except Exception as e:
        logger.error(f"[Content] Monetization plan error: {e}")
        return {"success": False, "message": str(e)}


@router.post("/thumbnail-ideas")
@limiter.limit(AI_GENERATION_LIMIT)
async def get_thumbnail_ideas(
    request: Request,
    user_email: str = Depends(get_optional_user),
):
    """Generate 3 thumbnail concepts for a video topic."""
    try:
        body = await request.json()
        title = body.get("title", "AI Tools in 2026")
        topic = body.get("topic", title)

        prompt = PromptLibrary.get_thumbnail_prompt(title, topic, "BLAST")
        text = await LLMService.generate_content(prompt, user_email=user_email)
        clean = LLMService.strip_json_fences(text)
        data = json.loads(clean)
        return {"success": True, "data": data}
    except json.JSONDecodeError:
        return {"success": False, "message": "AI format error. Try again."}
    except Exception as e:
        logger.error(f"[Content] Thumbnail ideas error: {e}")
        return {"success": False, "message": str(e)}


@router.get("/scripts")
async def list_scripts(
    request: Request,
    user_email: str = Depends(get_optional_user),
):
    """List previously generated scripts from DB."""
    db = get_db_optional()
    if db is None:
        return {"success": True, "data": [], "message": "No database connected"}
    try:
        scripts = await db.scripts.find(
            {"user_email": user_email or "anonymous"},
            {"script_text": 0},  # Exclude heavy script_text field from list
        ).sort("created_at", -1).limit(20).to_list(20)
        for s in scripts:
            s["_id"] = str(s["_id"])
        return {"success": True, "data": scripts, "count": len(scripts)}
    except Exception as e:
        logger.error(f"[Content] List scripts error: {e}")
        return {"success": False, "message": str(e), "data": []}
