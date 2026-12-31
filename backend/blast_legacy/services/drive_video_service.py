"""
Drive Video Service — Google Drive video scanning, downloading, and metadata extraction.
Scans configured Drive folders for video files, downloads them locally,
and manages the unuploaded video pool with MongoDB persistence.

No external AI/LLM calls — all metadata is generated from filenames and file properties.
"""
import os
import io
import re
import json
import time
import logging
import hashlib
from pathlib import Path
from datetime import datetime, timezone
from typing import List, Optional, Dict, Any

from dotenv import load_dotenv

load_dotenv()

logger = logging.getLogger("blast.drive_video")

# ── Config ────────────────────────────────────────────────────────────────────
DRIVE_FOLDER_IDS = [
    fid.strip()
    for fid in os.getenv("DRIVE_FOLDER_IDS", "").split(",")
    if fid.strip()
]
GOOGLE_CLIENT_ID = os.getenv("GOOGLE_CLIENT_ID", "")
GOOGLE_CLIENT_SECRET = os.getenv("GOOGLE_CLIENT_SECRET", "")
DRIVE_OAUTH_REDIRECT_URI = os.getenv(
    "DRIVE_OAUTH_REDIRECT_URI",
    "http://localhost:8000/api/drive-pipeline/auth/callback",
)
DRIVE_TEMP_DIR = os.getenv("DRIVE_TEMP_DIR", "temp_videos")

# Supported video MIME types
VIDEO_MIME_TYPES = [
    "video/mp4",
    "video/x-matroska",
    "video/avi",
    "video/quicktime",
    "video/webm",
    "video/x-msvideo",
    "video/x-ms-wmv",
    "video/3gpp",
    "video/x-flv",
]

# Token file location
TOKEN_FILE = os.path.join(
    os.path.dirname(os.path.dirname(__file__)), "drive_tokens.json"
)


class DriveVideoService:
    """Handles Google Drive video scanning and downloading."""

    _credentials = None
    _service = None

    # ── OAuth2 Flow ──────────────────────────────────────────────────────────

    @staticmethod
    def get_auth_url() -> str:
        """Return the URL for the main Google OAuth consent screen."""
        scopes = "openid email profile https://www.googleapis.com/auth/youtube.readonly https://www.googleapis.com/auth/drive.readonly https://www.googleapis.com/auth/youtube.upload https://www.googleapis.com/auth/youtube"
        auth_url = (
            f"https://accounts.google.com/o/oauth2/v2/auth?"
            f"client_id={GOOGLE_CLIENT_ID}"
            f"&redirect_uri=http://localhost:8000/api/auth/google/callback"
            f"&response_type=code"
            f"&scope={scopes}"
            f"&access_type=offline"
            f"&prompt=consent"
        )
        return auth_url

    @staticmethod
    def handle_auth_callback(code: str) -> dict:
        """Exchange authorization code for tokens and save them."""
        from google_auth_oauthlib.flow import Flow

        flow = Flow.from_client_config(
            {
                "web": {
                    "client_id": GOOGLE_CLIENT_ID,
                    "client_secret": GOOGLE_CLIENT_SECRET,
                    "auth_uri": "https://accounts.google.com/o/oauth2/auth",
                    "token_uri": "https://oauth2.googleapis.com/token",
                    "redirect_uris": [DRIVE_OAUTH_REDIRECT_URI],
                }
            },
            scopes=[
                "https://www.googleapis.com/auth/drive.readonly",
                "https://www.googleapis.com/auth/youtube.upload",
                "https://www.googleapis.com/auth/youtube",
            ],
        )
        flow.redirect_uri = DRIVE_OAUTH_REDIRECT_URI
        flow.fetch_token(code=code)

        creds = flow.credentials
        DriveVideoService._credentials = creds
        DriveVideoService._service = None  # Force rebuild

        # Save tokens to file for persistence
        token_data = {
            "token": creds.token,
            "refresh_token": creds.refresh_token,
            "token_uri": creds.token_uri,
            "client_id": creds.client_id,
            "client_secret": creds.client_secret,
            "scopes": list(creds.scopes) if creds.scopes else [],
            "expiry": creds.expiry.isoformat() if creds.expiry else None,
        }
        with open(TOKEN_FILE, "w") as f:
            json.dump(token_data, f, indent=2)

        logger.info("[DriveVideo] OAuth tokens saved successfully")
        return {"success": True, "message": "Google Drive & YouTube authorized"}

    @staticmethod
    def _load_credentials():
        """Load credentials from saved token file or return None."""
        if DriveVideoService._credentials and DriveVideoService._credentials.valid:
            return DriveVideoService._credentials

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
                client_id=token_data.get("client_id", GOOGLE_CLIENT_ID),
                client_secret=token_data.get("client_secret", GOOGLE_CLIENT_SECRET),
                scopes=token_data.get("scopes", []),
            )

            # Refresh if expired
            if creds.expired and creds.refresh_token:
                from google.auth.transport.requests import Request
                creds.refresh(Request())
                # Update saved token
                token_data["token"] = creds.token
                if creds.expiry:
                    token_data["expiry"] = creds.expiry.isoformat()
                with open(TOKEN_FILE, "w") as f:
                    json.dump(token_data, f, indent=2)

            DriveVideoService._credentials = creds
            return creds
        except Exception as e:
            logger.error(f"[DriveVideo] Error loading credentials: {e}")
            return None

    @staticmethod
    def _get_drive_service():
        """Get or create the Google Drive API service."""
        if DriveVideoService._service:
            return DriveVideoService._service

        creds = DriveVideoService._load_credentials()
        if not creds:
            return None

        from googleapiclient.discovery import build
        service = build("drive", "v3", credentials=creds)
        DriveVideoService._service = service
        return service

    @staticmethod
    def get_auth_status() -> dict:
        """Check current OAuth authentication status."""
        creds = DriveVideoService._load_credentials()
        if not creds:
            return {
                "authenticated": False,
                "drive_connected": False,
                "youtube_connected": False,
                "message": "Not authenticated. Please connect Google account.",
            }

        scopes = list(creds.scopes) if creds.scopes else []
        drive_ok = any("drive" in s for s in scopes)
        youtube_ok = any("youtube" in s for s in scopes)

        return {
            "authenticated": True,
            "drive_connected": drive_ok,
            "youtube_connected": youtube_ok,
            "token_valid": creds.valid,
            "has_refresh_token": bool(creds.refresh_token),
            "scopes": scopes,
            "message": "Connected" if (drive_ok and youtube_ok) else "Partial — re-authorize for full access",
        }

    # ── Drive Scanning ───────────────────────────────────────────────────────

    @staticmethod
    async def list_drive_videos(folder_id: str) -> List[Dict[str, Any]]:
        """List all video files in a Google Drive folder."""
        service = DriveVideoService._get_drive_service()
        if not service:
            logger.warning("[DriveVideo] Not authenticated — cannot list Drive videos")
            return []

        try:
            # Build query for video files in the specified folder
            mime_query = " or ".join(
                f"mimeType='{mt}'" for mt in VIDEO_MIME_TYPES
            )
            query = f"'{folder_id}' in parents and ({mime_query}) and trashed=false"

            videos = []
            page_token = None

            while True:
                results = (
                    service.files()
                    .list(
                        q=query,
                        spaces="drive",
                        fields="nextPageToken, files(id, name, mimeType, size, createdTime, modifiedTime, thumbnailLink, webViewLink, videoMediaMetadata)",
                        pageSize=100,
                        pageToken=page_token,
                        orderBy="createdTime desc",
                    )
                    .execute()
                )

                for f in results.get("files", []):
                    video_meta = f.get("videoMediaMetadata", {})
                    size_bytes = int(f.get("size", 0))
                    videos.append(
                        {
                            "file_id": f["id"],
                            "name": f["name"],
                            "mime_type": f.get("mimeType", "video/mp4"),
                            "size_bytes": size_bytes,
                            "size_mb": round(size_bytes / (1024 * 1024), 2),
                            "created_time": f.get("createdTime", ""),
                            "modified_time": f.get("modifiedTime", ""),
                            "thumbnail_link": f.get("thumbnailLink", ""),
                            "web_view_link": f.get("webViewLink", ""),
                            "duration_ms": video_meta.get("durationMillis"),
                            "width": video_meta.get("width"),
                            "height": video_meta.get("height"),
                            "folder_id": folder_id,
                            # Generate metadata from filename
                            **DriveVideoService._generate_metadata(f["name"]),
                        }
                    )

                page_token = results.get("nextPageToken")
                if not page_token:
                    break

            logger.info(
                f"[DriveVideo] Found {len(videos)} videos in folder {folder_id}"
            )
            return videos

        except Exception as e:
            logger.error(f"[DriveVideo] Error listing folder {folder_id}: {e}")
            return []

    @staticmethod
    async def scan_all_folders() -> List[Dict[str, Any]]:
        """Scan all configured Drive folders and return combined video list."""
        all_videos = []
        for folder_id in DRIVE_FOLDER_IDS:
            folder_videos = await DriveVideoService.list_drive_videos(folder_id)
            all_videos.extend(folder_videos)

        # Deduplicate by file_id
        seen = set()
        unique = []
        for v in all_videos:
            if v["file_id"] not in seen:
                seen.add(v["file_id"])
                unique.append(v)

        logger.info(
            f"[DriveVideo] Total unique videos across {len(DRIVE_FOLDER_IDS)} folders: {len(unique)}"
        )
        return unique

    @staticmethod
    async def download_video(file_id: str, filename: str = None) -> Optional[str]:
        """Download a video file from Google Drive to local temp storage."""
        service = DriveVideoService._get_drive_service()
        if not service:
            return None

        try:
            # Ensure temp directory exists
            os.makedirs(DRIVE_TEMP_DIR, exist_ok=True)

            if not filename:
                # Get filename from Drive
                file_meta = (
                    service.files().get(fileId=file_id, fields="name").execute()
                )
                filename = file_meta.get("name", f"{file_id}.mp4")

            dest_path = os.path.join(DRIVE_TEMP_DIR, filename)

            # Skip if already downloaded
            if os.path.exists(dest_path):
                logger.info(f"[DriveVideo] Already downloaded: {dest_path}")
                return dest_path

            from googleapiclient.http import MediaIoBaseDownload

            request = service.files().get_media(fileId=file_id)
            fh = io.FileIO(dest_path, "wb")
            downloader = MediaIoBaseDownload(fh, request, chunksize=50 * 1024 * 1024)

            done = False
            while not done:
                status, done = downloader.next_chunk()
                if status:
                    pct = int(status.progress() * 100)
                    logger.info(f"[DriveVideo] Download {filename}: {pct}%")

            fh.close()
            logger.info(f"[DriveVideo] Downloaded: {dest_path}")
            return dest_path

        except Exception as e:
            logger.error(f"[DriveVideo] Download error for {file_id}: {e}")
            return None

    @staticmethod
    async def get_unqueued_videos(db) -> List[Dict[str, Any]]:
        """Get videos from Drive that haven't been uploaded yet."""
        all_videos = await DriveVideoService.scan_all_folders()

        if db is None:
            return all_videos

        # Get list of already-uploaded file IDs from MongoDB
        uploaded_cursor = db.drive_uploads.find(
            {"status": {"$in": ["uploaded", "scheduled", "queued"]}},
            {"drive_file_id": 1},
        )
        uploaded_ids = set()
        async for doc in uploaded_cursor:
            uploaded_ids.add(doc.get("drive_file_id", ""))

        unqueued = [v for v in all_videos if v["file_id"] not in uploaded_ids]
        logger.info(
            f"[DriveVideo] {len(unqueued)} unqueued videos (of {len(all_videos)} total)"
        )
        return unqueued

    @staticmethod
    async def mark_video_uploaded(
        db, file_id: str, youtube_video_id: str, metadata: dict = None
    ):
        """Record a video as uploaded in MongoDB."""
        if db is None:
            return

        doc = {
            "drive_file_id": file_id,
            "youtube_video_id": youtube_video_id,
            "status": "uploaded",
            "uploaded_at": datetime.utcnow(),
            "metadata": metadata or {},
        }
        await db.drive_uploads.update_one(
            {"drive_file_id": file_id},
            {"$set": doc},
            upsert=True,
        )
        logger.info(f"[DriveVideo] Marked {file_id} as uploaded → {youtube_video_id}")

    @staticmethod
    async def get_upload_history(db, limit: int = 50) -> List[dict]:
        """Fetch upload history from MongoDB."""
        if db is None:
            return []

        cursor = (
            db.drive_uploads.find()
            .sort("uploaded_at", -1)
            .limit(limit)
        )
        history = []
        async for doc in cursor:
            doc["_id"] = str(doc["_id"])
            history.append(doc)
        return history

    @staticmethod
    async def get_stats(db) -> dict:
        """Get drive pipeline statistics."""
        if db is None:
            return {
                "total_uploaded": 0,
                "success_count": 0,
                "failed_count": 0,
                "success_rate": 0,
                "total_drive_videos": 0,
                "remaining_videos": 0,
                "last_upload": None,
            }

        total = await db.drive_uploads.count_documents({})
        success = await db.drive_uploads.count_documents({"status": "uploaded"})
        failed = await db.drive_uploads.count_documents({"status": "failed"})

        last_upload_cursor = (
            db.drive_uploads.find({"status": "uploaded"})
            .sort("uploaded_at", -1)
            .limit(1)
        )
        last_upload = None
        async for doc in last_upload_cursor:
            last_upload = doc.get("uploaded_at", "").isoformat() if doc.get("uploaded_at") else None

        # Count drive videos
        try:
            all_videos = await DriveVideoService.scan_all_folders()
            total_drive = len(all_videos)
        except Exception:
            total_drive = 0

        return {
            "total_uploaded": total,
            "success_count": success,
            "failed_count": failed,
            "success_rate": round((success / total * 100) if total > 0 else 0, 1),
            "total_drive_videos": total_drive,
            "remaining_videos": max(0, total_drive - success),
            "last_upload": last_upload,
        }

    # ── Metadata Generation (No AI — Pure Rule-Based) ────────────────────────

    @staticmethod
    def _generate_metadata(filename: str) -> dict:
        """Generate video metadata from filename without any AI/LLM."""
        # Strip extension
        name_no_ext = Path(filename).stem

        # Clean up filename → title
        title = name_no_ext
        # Replace separators with spaces
        title = re.sub(r"[_\-\.]+", " ", title)
        # Remove leading numbers/dates like "001", "2026-05-23"
        title = re.sub(r"^\d{1,4}[\s\-_\.]*", "", title)
        # Title case
        title = title.strip().title()
        # Limit length
        if len(title) > 100:
            title = title[:97] + "..."

        # Generate description
        description = (
            f"{title}\n\n"
            f"Welcome to BLAST channel! In this video, we cover: {title}.\n\n"
            f"🔔 Subscribe for more: https://youtube.com/@BLAST.5\n"
            f"👍 Like & Share if you found this helpful!\n\n"
            f"#BLAST #YouTube #Content"
        )

        # Generate tags from filename words
        words = re.findall(r"[a-zA-Z]{3,}", name_no_ext)
        tags = list(set(w.lower() for w in words))[:15]
        tags.extend(["BLAST", "YouTube", "content"])
        tags = list(set(tags))[:20]

        return {
            "generated_title": title if title else filename,
            "generated_description": description,
            "generated_tags": tags,
        }

    @staticmethod
    def cleanup_temp_files():
        """Remove downloaded temp video files."""
        if os.path.exists(DRIVE_TEMP_DIR):
            for f in os.listdir(DRIVE_TEMP_DIR):
                fp = os.path.join(DRIVE_TEMP_DIR, f)
                try:
                    if os.path.isfile(fp):
                        os.remove(fp)
                        logger.info(f"[DriveVideo] Cleaned up: {fp}")
                except Exception as e:
                    logger.warning(f"[DriveVideo] Cleanup error: {e}")
