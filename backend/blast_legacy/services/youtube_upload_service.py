"""
YouTube Upload Service — Resumable video uploads to YouTube via OAuth2.
Handles authenticated uploads with progress tracking, metadata setting,
and quota monitoring. Uses the same OAuth tokens as Drive service.

No external AI/LLM — all metadata is passed in by the caller.
"""
import os
import json
import logging
import time
import asyncio
from datetime import datetime
from typing import Optional, Dict, Any, Callable

from dotenv import load_dotenv

load_dotenv()

logger = logging.getLogger("blast.youtube_upload")

# ── Config ────────────────────────────────────────────────────────────────────
YOUTUBE_CATEGORY_ID = os.getenv("YOUTUBE_CATEGORY_ID", "22")  # 22 = People & Blogs
DEFAULT_PRIVACY = os.getenv("DRIVE_DEFAULT_PRIVACY", "public")
TOKEN_FILE = os.path.join(
    os.path.dirname(os.path.dirname(__file__)), "drive_tokens.json"
)

# YouTube API quota tracking (resets daily at midnight PT)
_quota_usage = {"date": None, "used": 0}

# Upload cost in quota units
UPLOAD_QUOTA_COST = 1600
METADATA_QUOTA_COST = 50


class YouTubeUploadService:
    """Handles YouTube video uploads using OAuth2 credentials."""

    _service = None

    @staticmethod
    def _get_credentials():
        """Load OAuth2 credentials from saved token file."""
        if not os.path.exists(TOKEN_FILE):
            return None

        try:
            from google.oauth2.credentials import Credentials

            with open(TOKEN_FILE, "r") as f:
                token_data = json.load(f)

            creds = Credentials(
                token=token_data.get("token"),
                refresh_token=token_data.get("refresh_token"),
                token_uri=token_data.get("token_uri", "https://oauth2.googleapis.com/token"),
                client_id=token_data.get("client_id"),
                client_secret=token_data.get("client_secret"),
                scopes=token_data.get("scopes", []),
            )

            if creds.expired and creds.refresh_token:
                from google.auth.transport.requests import Request
                creds.refresh(Request())
                token_data["token"] = creds.token
                if creds.expiry:
                    token_data["expiry"] = creds.expiry.isoformat()
                with open(TOKEN_FILE, "w") as f:
                    json.dump(token_data, f, indent=2)

            return creds
        except Exception as e:
            logger.error(f"[YouTubeUpload] Error loading credentials: {e}")
            return None

    @staticmethod
    def _get_youtube_service():
        """Get or create YouTube API service."""
        creds = YouTubeUploadService._get_credentials()
        if not creds:
            return None

        from googleapiclient.discovery import build
        return build("youtube", "v3", credentials=creds)

    @staticmethod
    async def upload_video(
        file_path: str,
        title: str,
        description: str = "",
        tags: list = None,
        privacy: str = None,
        category_id: str = None,
        scheduled_time: str = None,
        progress_callback: Callable = None,
    ) -> Dict[str, Any]:
        """
        Upload a video to YouTube using resumable upload.

        Args:
            file_path: Local path to video file
            title: Video title
            description: Video description
            tags: List of tags
            privacy: public/unlisted/private
            category_id: YouTube category ID
            scheduled_time: ISO datetime for scheduled publishing
            progress_callback: Async function called with (progress_pct, status_msg)

        Returns:
            Dict with upload result including YouTube video ID
        """
        service = YouTubeUploadService._get_youtube_service()
        if not service:
            return {
                "success": False,
                "error": "YouTube not authenticated. Please connect your Google account.",
            }

        if not os.path.exists(file_path):
            return {"success": False, "error": f"File not found: {file_path}"}

        privacy = privacy or DEFAULT_PRIVACY
        category_id = category_id or YOUTUBE_CATEGORY_ID
        tags = tags or []

        # Build video metadata body
        body = {
            "snippet": {
                "title": title[:100],  # YouTube max 100 chars
                "description": description[:5000],  # YouTube max 5000 chars
                "tags": tags[:500],  # YouTube max 500 tags
                "categoryId": category_id,
                "defaultLanguage": "en",
                "defaultAudioLanguage": "en",
            },
            "status": {
                "privacyStatus": privacy,
                "selfDeclaredMadeForKids": False,
                "embeddable": True,
                "publicStatsViewable": True,
            },
        }

        # If scheduled, set publish time
        if scheduled_time and privacy == "private":
            body["status"]["publishAt"] = scheduled_time

        start_time = time.time()

        try:
            from googleapiclient.http import MediaFileUpload

            # Get file size for progress tracking
            file_size = os.path.getsize(file_path)
            file_size_mb = round(file_size / (1024 * 1024), 2)

            logger.info(
                f"[YouTubeUpload] Starting upload: '{title}' ({file_size_mb} MB)"
            )

            if progress_callback:
                await progress_callback(0, f"Starting upload: {title} ({file_size_mb} MB)")

            # Create media upload with resumable=True
            media = MediaFileUpload(
                file_path,
                mimetype="video/*",
                resumable=True,
                chunksize=25 * 1024 * 1024,  # 25 MB chunks
            )

            # Start upload request
            insert_request = service.videos().insert(
                part="snippet,status",
                body=body,
                media_body=media,
            )

            # Execute upload with progress tracking
            response = None
            retry_count = 0
            max_retries = 5

            while response is None:
                try:
                    status, response = insert_request.next_chunk()
                    if status:
                        pct = int(status.progress() * 100)
                        logger.info(f"[YouTubeUpload] Upload progress: {pct}%")
                        if progress_callback:
                            await progress_callback(
                                pct, f"Uploading: {pct}% ({file_size_mb} MB)"
                            )
                except Exception as e:
                    error_str = str(e)
                    if "HttpError 5" in error_str or "HttpError 4" in error_str:
                        retry_count += 1
                        if retry_count > max_retries:
                            raise
                        wait = 2 ** retry_count
                        logger.warning(
                            f"[YouTubeUpload] Retry {retry_count}/{max_retries} in {wait}s: {e}"
                        )
                        await asyncio.sleep(wait)
                    else:
                        raise

            elapsed = round(time.time() - start_time, 1)
            video_id = response.get("id", "unknown")
            video_url = f"https://youtube.com/watch?v={video_id}"

            # Track quota
            _track_quota(UPLOAD_QUOTA_COST)

            logger.info(
                f"[YouTubeUpload] ✅ Upload complete: {video_url} ({elapsed}s)"
            )

            if progress_callback:
                await progress_callback(100, f"Upload complete! {video_url}")

            return {
                "success": True,
                "video_id": video_id,
                "video_url": video_url,
                "title": title,
                "privacy": privacy,
                "file_size_mb": file_size_mb,
                "upload_time_seconds": elapsed,
                "uploaded_at": datetime.utcnow().isoformat(),
            }

        except Exception as e:
            elapsed = round(time.time() - start_time, 1)
            logger.error(f"[YouTubeUpload] ❌ Upload failed after {elapsed}s: {e}")
            if progress_callback:
                await progress_callback(-1, f"Upload failed: {str(e)[:100]}")
            return {
                "success": False,
                "error": str(e),
                "upload_time_seconds": elapsed,
            }

    @staticmethod
    async def set_thumbnail(video_id: str, thumbnail_path: str) -> dict:
        """Upload a custom thumbnail for an uploaded video."""
        service = YouTubeUploadService._get_youtube_service()
        if not service:
            return {"success": False, "error": "Not authenticated"}

        try:
            from googleapiclient.http import MediaFileUpload

            media = MediaFileUpload(thumbnail_path, mimetype="image/jpeg")
            response = (
                service.thumbnails()
                .set(videoId=video_id, media_body=media)
                .execute()
            )
            _track_quota(METADATA_QUOTA_COST)
            return {"success": True, "response": response}
        except Exception as e:
            return {"success": False, "error": str(e)}

    @staticmethod
    def get_quota_usage() -> dict:
        """Get current daily API quota usage estimate."""
        today = datetime.utcnow().strftime("%Y-%m-%d")
        if _quota_usage["date"] != today:
            _quota_usage["date"] = today
            _quota_usage["used"] = 0

        return {
            "date": _quota_usage["date"],
            "used": _quota_usage["used"],
            "limit": 10000,
            "remaining": max(0, 10000 - _quota_usage["used"]),
            "uploads_remaining": max(
                0, (10000 - _quota_usage["used"]) // UPLOAD_QUOTA_COST
            ),
        }


def _track_quota(cost: int):
    """Track quota usage for the current day."""
    today = datetime.utcnow().strftime("%Y-%m-%d")
    if _quota_usage["date"] != today:
        _quota_usage["date"] = today
        _quota_usage["used"] = 0
    _quota_usage["used"] += cost
