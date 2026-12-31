"""
Drive Pipeline Router — API endpoints for Drive→YouTube upload automation.
Provides endpoints for:
- Google Drive video scanning
- Daily queue management (CRUD)
- Pipeline execution (manual + scheduled)
- Upload history & statistics
- OAuth authentication flows
- Schedule configuration
"""
import logging
from datetime import date, datetime
from fastapi import APIRouter, Depends, Request, Query
from fastapi.responses import RedirectResponse
from typing import Optional

from database import get_db_optional
from middleware.auth_middleware import get_optional_user
from middleware.rate_limiter import limiter

from services.drive_video_service import DriveVideoService
from services.youtube_upload_service import YouTubeUploadService
from services.schedule_service import ScheduleService
from services.drive_pipeline_service import DrivePipelineService

logger = logging.getLogger("blast.drive_router")
router = APIRouter()


# ─── OAuth Authentication ───────────────────────────────────────────────────

@router.get("/auth/status")
async def get_auth_status(request: Request):
    """Check Google Drive & YouTube OAuth authentication status."""
    status = DriveVideoService.get_auth_status()
    quota = YouTubeUploadService.get_quota_usage()
    return {
        "success": True,
        "data": {**status, "quota": quota},
    }


@router.post("/auth/connect")
async def initiate_auth(request: Request):
    """Start OAuth2 consent flow — returns URL user must visit."""
    try:
        auth_url = DriveVideoService.get_auth_url()
        return {
            "success": True,
            "auth_url": auth_url,
            "message": "Open this URL in your browser to authorize Google Drive & YouTube access",
        }
    except Exception as e:
        logger.error(f"[DriveRouter] Auth URL generation failed: {e}")
        return {"success": False, "error": str(e)}


@router.get("/auth/callback")
async def auth_callback(request: Request, code: str = Query(...)):
    """Handle OAuth2 callback from Google — exchange code for tokens."""
    try:
        result = DriveVideoService.handle_auth_callback(code)
        # Redirect to frontend after successful auth
        return RedirectResponse(
            url="http://localhost:4200/drive-videos?auth=success",
            status_code=302,
        )
    except Exception as e:
        logger.error(f"[DriveRouter] Auth callback error: {e}")
        return RedirectResponse(
            url=f"http://localhost:4200/drive-videos?auth=error&message={str(e)[:100]}",
            status_code=302,
        )


# ─── Drive Video Scanning ──────────────────────────────────────────────────

@router.get("/videos")
async def list_drive_videos(request: Request):
    """List all videos across configured Google Drive folders."""
    try:
        videos = await DriveVideoService.scan_all_folders()
        return {
            "success": True,
            "count": len(videos),
            "data": videos,
        }
    except Exception as e:
        logger.error(f"[DriveRouter] Video listing error: {e}")
        return {"success": False, "error": str(e), "data": []}


@router.get("/videos/unqueued")
async def list_unqueued_videos(request: Request):
    """List videos that haven't been uploaded yet."""
    db = get_db_optional()
    try:
        videos = await DriveVideoService.get_unqueued_videos(db)
        return {
            "success": True,
            "count": len(videos),
            "data": videos,
        }
    except Exception as e:
        return {"success": False, "error": str(e), "data": []}


# ─── Daily Queue Management ────────────────────────────────────────────────

@router.get("/queue")
async def get_daily_queue(
    request: Request,
    target_date: Optional[str] = Query(None, description="YYYY-MM-DD format"),
):
    """Get today's (or specified date's) upload queue."""
    db = get_db_optional()
    try:
        d = date.fromisoformat(target_date) if target_date else date.today()
        queue = await ScheduleService.get_daily_queue(db, d)
        return {
            "success": True,
            "date": d.isoformat(),
            "count": len(queue),
            "data": queue,
        }
    except Exception as e:
        return {"success": False, "error": str(e), "data": []}


@router.post("/queue/generate")
async def generate_daily_queue(request: Request):
    """Generate a new daily upload queue (selects videos + assigns times)."""
    db = get_db_optional()
    try:
        queue = await ScheduleService.create_daily_queue(db)
        return {
            "success": True,
            "message": f"Created queue: {len(queue)} videos scheduled",
            "data": queue,
        }
    except Exception as e:
        logger.error(f"[DriveRouter] Queue generation error: {e}")
        return {"success": False, "error": str(e)}


@router.put("/queue/{item_id}")
async def update_queue_item(
    request: Request,
    item_id: str,
):
    """Update a queued video's metadata (title, description, tags, time, privacy)."""
    db = get_db_optional()
    try:
        body = await request.json()
        success = await ScheduleService.update_queue_item(db, item_id, body)
        return {
            "success": success,
            "message": "Queue item updated" if success else "Update failed",
        }
    except Exception as e:
        return {"success": False, "error": str(e)}


@router.delete("/queue/{item_id}")
async def remove_queue_item(request: Request, item_id: str):
    """Remove a video from today's queue."""
    db = get_db_optional()
    try:
        success = await ScheduleService.remove_queue_item(db, item_id)
        return {
            "success": success,
            "message": "Removed from queue" if success else "Item not found",
        }
    except Exception as e:
        return {"success": False, "error": str(e)}


# ─── Pipeline Execution ────────────────────────────────────────────────────

@router.get("/status")
async def get_pipeline_status(request: Request):
    """Get current pipeline execution status."""
    return {
        "success": True,
        "data": DrivePipelineService.get_status(),
    }


@router.post("/run")
async def run_pipeline(request: Request):
    """Manually trigger the full daily pipeline (scan → download → upload → email)."""
    db = get_db_optional()

    # Get WebSocket broadcast function if available
    ws_broadcast = None
    try:
        from main import broadcast_pipeline_update
        ws_broadcast = broadcast_pipeline_update
    except Exception:
        pass

    import asyncio
    asyncio.create_task(
        DrivePipelineService.run_daily_pipeline(db, ws_broadcast)
    )

    return {
        "success": True,
        "message": "Drive pipeline started! Scanning folders and scheduling uploads...",
        "data": DrivePipelineService.get_status(),
    }


@router.post("/upload/{file_id}")
async def upload_single_video(
    request: Request,
    file_id: str,
):
    """Upload a single specific video from Drive immediately."""
    db = get_db_optional()
    try:
        body = {}
        try:
            body = await request.json()
        except Exception:
            pass

        result = await DrivePipelineService.run_single_upload(
            db,
            file_id,
            title=body.get("title"),
            description=body.get("description"),
            tags=body.get("tags"),
            privacy=body.get("privacy"),
        )
        return {"success": result.get("success", False), "data": result}
    except Exception as e:
        return {"success": False, "error": str(e)}


@router.post("/reset")
async def reset_pipeline(request: Request):
    """Force-reset pipeline to idle state."""
    DrivePipelineService.reset()
    return {"success": True, "message": "Pipeline reset to idle"}


# ─── History & Statistics ──────────────────────────────────────────────────

@router.get("/history")
async def get_upload_history(request: Request):
    """Get upload history (all past uploads with YouTube links)."""
    db = get_db_optional()
    try:
        history = await DriveVideoService.get_upload_history(db)
        return {
            "success": True,
            "count": len(history),
            "data": history,
        }
    except Exception as e:
        return {"success": False, "error": str(e), "data": []}


@router.get("/pipeline-history")
async def get_pipeline_history(request: Request):
    """Get pipeline run history (all past pipeline executions)."""
    db = get_db_optional()
    try:
        history = await DrivePipelineService.get_pipeline_history(db)
        return {
            "success": True,
            "count": len(history),
            "data": history,
        }
    except Exception as e:
        return {"success": False, "error": str(e), "data": []}


@router.get("/stats")
async def get_stats(request: Request):
    """Get drive pipeline statistics for dashboard."""
    db = get_db_optional()
    try:
        stats = await DriveVideoService.get_stats(db)
        quota = YouTubeUploadService.get_quota_usage()
        schedule = ScheduleService.get_schedule_config()
        return {
            "success": True,
            "data": {
                **stats,
                "quota": quota,
                "schedule": schedule,
            },
        }
    except Exception as e:
        return {"success": False, "error": str(e)}


# ─── Schedule Configuration ───────────────────────────────────────────────

@router.get("/schedule")
async def get_schedule(request: Request):
    """Get scheduling configuration and 7-day forecast."""
    try:
        config = ScheduleService.get_schedule_config()
        forecast = ScheduleService.get_weekly_forecast()
        return {
            "success": True,
            "data": {
                "config": config,
                "forecast": forecast,
            },
        }
    except Exception as e:
        return {"success": False, "error": str(e)}


@router.get("/schedule/today")
async def get_today_times(request: Request):
    """Get optimal upload times for today."""
    times = ScheduleService.get_optimal_times()
    return {
        "success": True,
        "date": date.today().isoformat(),
        "data": times,
    }
