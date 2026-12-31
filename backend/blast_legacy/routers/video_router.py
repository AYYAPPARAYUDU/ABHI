"""
Video Router — Real video data from BLAST channel
"""
from fastapi import APIRouter, HTTPException
from services.youtube_service import YouTubeService

router = APIRouter()


@router.get("/")
async def get_all_videos(max_results: int = 20):
    """Get all recent videos from BLAST channel."""
    videos = await YouTubeService.get_recent_videos(max_results=max_results)
    return {"success": True, "data": videos, "count": len(videos)}


@router.get("/{video_id}")
async def get_video_details(video_id: str):
    """Get full details for a specific video."""
    video = await YouTubeService.get_video_details(video_id)
    if not video:
        raise HTTPException(status_code=404, detail="Video not found")
    return {"success": True, "data": video}
