"""
Channel Router — Real BLAST channel data from YouTube API
"""
from fastapi import APIRouter
from services.youtube_service import YouTubeService

router = APIRouter()


@router.get("/")
async def get_channels():
    """Real BLAST channel data from YouTube Data API."""
    stats = await YouTubeService.get_channel_stats()
    return {
        "success": True,
        "source": stats.get("source", "youtube_api"),
        "data": [stats]
    }


@router.get("/{channel_id}")
async def get_channel_details(channel_id: str):
    """Get specific channel details."""
    stats = await YouTubeService.get_channel_stats()
    return {"success": True, "data": stats}
