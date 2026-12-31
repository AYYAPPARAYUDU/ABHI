"""
Drive Pipeline Service — Full daily pipeline orchestrator.
Coordinates: Drive scan → Video selection → Download → Upload → Email notify.

Runs as a background scheduled task via APScheduler, but can also be
triggered manually from the API. No external AI/LLM calls.
"""
import os
import logging
import asyncio
from datetime import datetime, date, timedelta
from typing import Dict, Any, Optional, List

from dotenv import load_dotenv

load_dotenv()

logger = logging.getLogger("blast.drive_pipeline")

# ── Config ────────────────────────────────────────────────────────────────────
AUTO_PIPELINE = os.getenv("DRIVE_AUTO_PIPELINE", "true").lower() == "true"
PIPELINE_START_HOUR = int(os.getenv("DRIVE_PIPELINE_START_HOUR", "7"))

# Pipeline state (in-memory, also persisted to MongoDB)
_pipeline_state = {
    "status": "idle",              # idle | running | completed | failed
    "last_run": None,
    "current_step": None,
    "progress": 0,
    "message": "",
    "today_queue": [],
    "upload_results": [],
    "steps": [
        {"name": "Drive Scan",        "status": "pending", "message": "Awaiting start"},
        {"name": "Video Selection",    "status": "pending", "message": "Awaiting scan"},
        {"name": "Queue Generation",   "status": "pending", "message": "Awaiting selection"},
        {"name": "Video Download",     "status": "pending", "message": "Awaiting queue"},
        {"name": "YouTube Upload #1",  "status": "pending", "message": "Awaiting download"},
        {"name": "YouTube Upload #2",  "status": "pending", "message": "Awaiting upload #1"},
        {"name": "YouTube Upload #3",  "status": "pending", "message": "Awaiting upload #2"},
        {"name": "Email Report",       "status": "pending", "message": "Awaiting uploads"},
        {"name": "Cleanup",            "status": "pending", "message": "Awaiting report"},
    ],
}

_pipeline_lock = asyncio.Lock()


def _reset_pipeline():
    """Reset pipeline state to idle."""
    _pipeline_state["status"] = "idle"
    _pipeline_state["progress"] = 0
    _pipeline_state["current_step"] = None
    _pipeline_state["message"] = ""
    _pipeline_state["upload_results"] = []
    for step in _pipeline_state["steps"]:
        step["status"] = "pending"
        step["message"] = "Queued"


class DrivePipelineService:
    """Orchestrates the full daily Drive → YouTube upload pipeline."""

    @staticmethod
    def get_status() -> dict:
        """Get current pipeline execution state."""
        return {
            **_pipeline_state,
            "timestamp": datetime.utcnow().isoformat(),
        }

    @staticmethod
    async def run_daily_pipeline(db=None, ws_broadcast=None) -> dict:
        """
        Execute the full daily pipeline:
        1. Scan Drive folders
        2. Select videos
        3. Generate queue with optimal times
        4. Download videos from Drive
        5-7. Upload each to YouTube
        8. Send email report
        9. Clean up temp files
        """
        if _pipeline_lock.locked():
            return {
                "success": False,
                "message": "Pipeline is already running",
                "data": DrivePipelineService.get_status(),
            }

        async with _pipeline_lock:
            _reset_pipeline()
            _pipeline_state["status"] = "running"
            _pipeline_state["last_run"] = datetime.utcnow().isoformat()
            steps = _pipeline_state["steps"]

            async def _broadcast(step_idx: int):
                if ws_broadcast:
                    try:
                        await ws_broadcast(
                            step_name=steps[step_idx]["name"],
                            status=steps[step_idx]["status"],
                            message=steps[step_idx]["message"],
                            progress=_pipeline_state["progress"],
                        )
                    except Exception:
                        pass

            # Save run to MongoDB
            run_id = None
            if db is not None:
                result = await db.drive_pipeline_runs.insert_one({
                    "status": "running",
                    "started_at": datetime.utcnow(),
                    "steps": steps,
                })
                run_id = str(result.inserted_id)

            try:
                # ── STEP 1: Drive Scan ────────────────────────────────────
                steps[0]["status"] = "running"
                steps[0]["message"] = "Scanning Google Drive folders..."
                _pipeline_state["progress"] = 5
                await _broadcast(0)

                from services.drive_video_service import DriveVideoService

                all_videos = await DriveVideoService.scan_all_folders()
                steps[0]["status"] = "completed"
                steps[0]["message"] = f"Found {len(all_videos)} total videos"
                _pipeline_state["progress"] = 12
                await _broadcast(0)

                # ── STEP 2: Video Selection ───────────────────────────────
                steps[1]["status"] = "running"
                steps[1]["message"] = "Finding unuploaded videos..."
                await _broadcast(1)

                unqueued = await DriveVideoService.get_unqueued_videos(db)
                steps[1]["status"] = "completed"
                steps[1]["message"] = f"{len(unqueued)} videos available for upload"
                _pipeline_state["progress"] = 20
                await _broadcast(1)

                if not unqueued:
                    steps[1]["message"] = "No new videos found — all videos already uploaded!"
                    _pipeline_state["status"] = "completed"
                    _pipeline_state["progress"] = 100
                    _pipeline_state["message"] = "All videos already uploaded"
                    await _update_run(db, run_id, "completed")
                    return {
                        "success": True,
                        "message": "No new videos to upload",
                        "data": DrivePipelineService.get_status(),
                    }

                # ── STEP 3: Queue Generation ──────────────────────────────
                steps[2]["status"] = "running"
                steps[2]["message"] = "Generating optimal upload schedule..."
                await _broadcast(2)

                from services.schedule_service import ScheduleService

                queue = await ScheduleService.create_daily_queue(
                    db, date.today(), unqueued
                )
                _pipeline_state["today_queue"] = queue
                steps[2]["status"] = "completed"
                steps[2]["message"] = f"Queued {len(queue)} videos with optimal times"
                _pipeline_state["progress"] = 30
                await _broadcast(2)

                # ── STEP 4: Video Download ────────────────────────────────
                steps[3]["status"] = "running"
                steps[3]["message"] = f"Downloading {len(queue)} videos from Drive..."
                await _broadcast(3)

                download_paths = []
                for i, entry in enumerate(queue):
                    path = await DriveVideoService.download_video(
                        entry["drive_file_id"],
                        entry["filename"],
                    )
                    if path:
                        download_paths.append(path)
                        steps[3]["message"] = (
                            f"Downloaded {i + 1}/{len(queue)}: {entry['filename']}"
                        )
                    else:
                        download_paths.append(None)
                        steps[3]["message"] = (
                            f"Failed to download: {entry['filename']}"
                        )
                    await _broadcast(3)

                steps[3]["status"] = "completed"
                downloaded_count = sum(1 for p in download_paths if p)
                steps[3]["message"] = f"Downloaded {downloaded_count}/{len(queue)} videos"
                _pipeline_state["progress"] = 40
                await _broadcast(3)

                # ── STEPS 5-7: YouTube Uploads ────────────────────────────
                from services.youtube_upload_service import YouTubeUploadService

                upload_results = []
                for i, (entry, local_path) in enumerate(
                    zip(queue, download_paths)
                ):
                    step_idx = 4 + i  # steps 4, 5, 6
                    if step_idx >= len(steps):
                        break

                    steps[step_idx]["status"] = "running"

                    if not local_path:
                        steps[step_idx]["status"] = "failed"
                        steps[step_idx]["message"] = (
                            f"Skipped — download failed for {entry['filename']}"
                        )
                        upload_results.append({
                            "success": False,
                            "filename": entry["filename"],
                            "error": "Download failed",
                        })
                        await _broadcast(step_idx)
                        continue

                    steps[step_idx]["message"] = (
                        f"Uploading: {entry['title']} ({entry.get('size_mb', '?')} MB)"
                    )
                    await _broadcast(step_idx)

                    async def _progress_cb(pct, msg):
                        steps[step_idx]["message"] = msg
                        base_progress = 40 + (i * 17)
                        _pipeline_state["progress"] = min(
                            90, base_progress + int(pct * 0.17)
                        )

                    result = await YouTubeUploadService.upload_video(
                        file_path=local_path,
                        title=entry.get("title", entry["filename"]),
                        description=entry.get("description", ""),
                        tags=entry.get("tags", []),
                        privacy=entry.get("privacy", "public"),
                        progress_callback=_progress_cb,
                    )

                    upload_results.append({
                        **result,
                        "filename": entry["filename"],
                        "scheduled_time": entry.get("scheduled_time", ""),
                        "drive_file_id": entry["drive_file_id"],
                    })

                    if result.get("success"):
                        steps[step_idx]["status"] = "completed"
                        steps[step_idx]["message"] = (
                            f"✅ Uploaded: {result.get('video_url', 'N/A')}"
                        )
                        # Mark as uploaded in MongoDB
                        await DriveVideoService.mark_video_uploaded(
                            db,
                            entry["drive_file_id"],
                            result.get("video_id", ""),
                            {
                                "title": entry.get("title"),
                                "video_url": result.get("video_url"),
                                "upload_time": result.get("upload_time_seconds"),
                                "file_size_mb": result.get("file_size_mb"),
                            },
                        )
                        # Update queue status
                        if db is not None:
                            from bson import ObjectId
                            if "_id" in entry:
                                await db.drive_queue.update_one(
                                    {"_id": ObjectId(entry["_id"])},
                                    {"$set": {
                                        "status": "uploaded",
                                        "youtube_video_id": result.get("video_id"),
                                        "youtube_url": result.get("video_url"),
                                        "uploaded_at": datetime.utcnow(),
                                    }},
                                )
                    else:
                        steps[step_idx]["status"] = "failed"
                        steps[step_idx]["message"] = (
                            f"❌ Failed: {result.get('error', 'Unknown error')[:80]}"
                        )
                        if db is not None and "_id" in entry:
                            from bson import ObjectId
                            await db.drive_queue.update_one(
                                {"_id": ObjectId(entry["_id"])},
                                {"$set": {"status": "failed", "error": result.get("error")}},
                            )

                    await _broadcast(step_idx)

                _pipeline_state["upload_results"] = upload_results

                # ── STEP 8: Email Report ──────────────────────────────────
                report_step = min(7, len(steps) - 2)
                steps[report_step]["status"] = "running"
                steps[report_step]["message"] = "Sending email report..."
                _pipeline_state["progress"] = 92
                await _broadcast(report_step)

                try:
                    from services.notification_service import NotificationService

                    success_count = sum(1 for r in upload_results if r.get("success"))
                    fail_count = len(upload_results) - success_count

                    await NotificationService.notify_drive_upload(
                        upload_results=upload_results,
                        total_queued=len(queue),
                        remaining=len(unqueued) - len(queue),
                    )
                    steps[report_step]["status"] = "completed"
                    steps[report_step]["message"] = (
                        f"Email sent: {success_count} success, {fail_count} failed"
                    )
                except Exception as e:
                    logger.warning(f"[Pipeline] Email notification error: {e}")
                    steps[report_step]["status"] = "completed"
                    steps[report_step]["message"] = f"Email failed: {str(e)[:60]}"

                _pipeline_state["progress"] = 96
                await _broadcast(report_step)

                # ── STEP 9: Cleanup ───────────────────────────────────────
                cleanup_step = min(8, len(steps) - 1)
                steps[cleanup_step]["status"] = "running"
                steps[cleanup_step]["message"] = "Cleaning up temp files..."
                await _broadcast(cleanup_step)

                DriveVideoService.cleanup_temp_files()

                steps[cleanup_step]["status"] = "completed"
                steps[cleanup_step]["message"] = "Temp files cleaned up"
                _pipeline_state["progress"] = 100
                _pipeline_state["status"] = "completed"
                _pipeline_state["message"] = (
                    f"Pipeline complete: {success_count}/{len(queue)} uploaded"
                )
                await _broadcast(cleanup_step)

                # Update run in MongoDB
                await _update_run(db, run_id, "completed", upload_results)

                return {
                    "success": True,
                    "message": _pipeline_state["message"],
                    "data": DrivePipelineService.get_status(),
                }

            except Exception as e:
                _pipeline_state["status"] = "failed"
                _pipeline_state["message"] = f"Pipeline error: {str(e)[:150]}"
                for step in steps:
                    if step["status"] == "running":
                        step["status"] = "failed"
                        step["message"] = f"Error: {str(e)[:100]}"

                await _update_run(db, run_id, "failed")
                logger.error(f"[Pipeline] Fatal error: {e}", exc_info=True)

                return {
                    "success": False,
                    "message": str(e),
                    "data": DrivePipelineService.get_status(),
                }

    @staticmethod
    async def run_single_upload(
        db, file_id: str, title: str = None, description: str = None,
        tags: list = None, privacy: str = None,
    ) -> dict:
        """Upload a single specific video from Drive."""
        from services.drive_video_service import DriveVideoService
        from services.youtube_upload_service import YouTubeUploadService

        # Get file info
        service = DriveVideoService._get_drive_service()
        if not service:
            return {"success": False, "error": "Drive not authenticated"}

        try:
            file_meta = service.files().get(
                fileId=file_id, fields="name,size"
            ).execute()
        except Exception as e:
            return {"success": False, "error": f"Cannot access file: {e}"}

        filename = file_meta.get("name", f"{file_id}.mp4")

        # Generate metadata if not provided
        meta = DriveVideoService._generate_metadata(filename)
        title = title or meta["generated_title"]
        description = description or meta["generated_description"]
        tags = tags or meta["generated_tags"]
        privacy = privacy or DEFAULT_PRIVACY

        # Download
        local_path = await DriveVideoService.download_video(file_id, filename)
        if not local_path:
            return {"success": False, "error": "Download failed"}

        # Upload
        result = await YouTubeUploadService.upload_video(
            file_path=local_path,
            title=title,
            description=description,
            tags=tags,
            privacy=privacy,
        )

        if result.get("success"):
            await DriveVideoService.mark_video_uploaded(
                db, file_id, result.get("video_id", ""), {
                    "title": title,
                    "video_url": result.get("video_url"),
                }
            )

        # Cleanup
        try:
            if local_path and os.path.exists(local_path):
                os.remove(local_path)
        except Exception:
            pass

        return result

    @staticmethod
    def reset():
        """Force reset pipeline state."""
        _reset_pipeline()

    @staticmethod
    async def get_pipeline_history(db, limit: int = 20) -> list:
        """Get past pipeline run history."""
        if db is None:
            return []

        cursor = (
            db.drive_pipeline_runs.find()
            .sort("started_at", -1)
            .limit(limit)
        )
        runs = []
        async for doc in cursor:
            doc["_id"] = str(doc["_id"])
            runs.append(doc)
        return runs


async def _update_run(db, run_id: str, status: str, results: list = None):
    """Update a pipeline run in MongoDB."""
    if db is None or not run_id:
        return
    from bson import ObjectId

    update = {
        "status": status,
        "completed_at": datetime.utcnow(),
        "steps": _pipeline_state["steps"],
    }
    if results:
        update["upload_results"] = results

    await db.drive_pipeline_runs.update_one(
        {"_id": ObjectId(run_id)},
        {"$set": update},
    )
