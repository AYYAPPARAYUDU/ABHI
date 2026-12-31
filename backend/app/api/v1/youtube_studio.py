"""Merged YouTube Studio & Video Gallery API inside ABHI Backend (/api/v1/youtube-studio)."""
import asyncio
import json
import os
import shutil
import sys
import xml.etree.ElementTree as ET
from typing import Optional
from fastapi import APIRouter, HTTPException
from fastapi.responses import FileResponse, Response
from pydantic import BaseModel

router = APIRouter(prefix="/youtube-studio", tags=["YouTube Studio"])

ABHI_ROOT = os.path.abspath(os.path.join(os.path.dirname(__file__), "..", "..", "..", ".."))
VIDEOS_DIR = os.path.join(ABHI_ROOT, "media", "videos")
LIVE_MONITOR_FILE = os.path.join(VIDEOS_DIR, "live_monitor.json")
YT_PROJECT_TOKENS = r"C:\Users\AYYAPPA RAYUDU\OneDrive\Desktop\AYYAPPARAYUDU\project_youtube\backend_python\drive_tokens.json"

GENRE_QUERIES = {
    "comedy": "telugu hindi comedy animated story shorts",
    "horror": "scary horror story animated shorts",
    "story": "moral life story animated shorts",
    "mythology": "indian mythology story animated shorts",
    "motivation": "powerful motivational story shorts",
    "finance": "money business psychology story shorts",
    "tech": "AI agents future tech shorts",
}

_studio_lock = asyncio.Lock()


class GenerateVideoRequest(BaseModel):
    topic: str
    style: str = "story"     # story | motion | blender
    lang: str = "en"         # en | te | hi
    genre: str = "comedy"    # comedy | horror | story | mythology | motivation | finance | tech
    model: str = "qwen3:8b"
    auto_upload: bool = False


@router.get("/monitor")
async def get_studio_monitor():
    monitor = {"status": "idle", "stage": "Ready", "current_frame": 0, "total_frames": 0, "render_pct": 0, "eta_sec": 0}
    if os.path.exists(LIVE_MONITOR_FILE):
        try:
            with open(LIVE_MONITOR_FILE, "r", encoding="utf-8") as f:
                monitor.update(json.load(f))
        except Exception:
            pass

    gpu = {"name": "RTX 5050", "util_pct": 0, "vram_used_mb": 0, "vram_total_mb": 8151, "temp_c": 0}
    try:
        proc = await asyncio.create_subprocess_exec(
            "nvidia-smi",
            "--query-gpu=name,utilization.gpu,memory.used,memory.total,temperature.gpu",
            "--format=csv,noheader,nounits",
            stdout=asyncio.subprocess.PIPE, stderr=asyncio.subprocess.PIPE,
        )
        out, _ = await asyncio.wait_for(proc.communicate(), timeout=3)
        parts = [p.strip() for p in out.decode(errors="ignore").strip().splitlines()[0].split(",")]
        if len(parts) >= 5:
            gpu = {"name": parts[0], "util_pct": int(parts[1]), "vram_used_mb": int(parts[2]), "vram_total_mb": int(parts[3]), "temp_c": int(parts[4])}
    except Exception:
        pass

    has_preview = os.path.exists(os.path.join(VIDEOS_DIR, "latest_preview.png"))
    return {"success": True, "monitor": monitor, "gpu": gpu, "has_preview": has_preview, "is_running": _studio_lock.locked()}


@router.get("/monitor/preview")
async def get_studio_preview():
    p = os.path.join(VIDEOS_DIR, "latest_preview.png")
    if os.path.exists(p):
        return FileResponse(p, media_type="image/png", headers={"Cache-Control": "no-store"})
    return Response(status_code=204)


@router.get("/references")
async def get_genre_references(genre: str = "comedy", query: Optional[str] = None):
    q = query.strip() if query else GENRE_QUERIES.get(genre, GENRE_QUERIES["story"])
    py_exe = os.path.join(ABHI_ROOT, ".venv", "Scripts", "python.exe")
    if not os.path.exists(py_exe):
        py_exe = sys.executable

    yt_refs = []
    try:
        proc = await asyncio.create_subprocess_exec(
            py_exe, "-m", "yt_dlp", f"ytsearch6:{q}", "--dump-json", "--flat-playlist", "--no-warnings", "--skip-download",
            stdout=asyncio.subprocess.PIPE, stderr=asyncio.subprocess.PIPE,
        )
        stdout, _ = await asyncio.wait_for(proc.communicate(), timeout=25)
        for line in stdout.decode(errors="ignore").splitlines():
            if line.strip():
                d = json.loads(line)
                yt_refs.append({
                    "title": d.get("title", ""),
                    "views": d.get("view_count") or 0,
                    "channel": d.get("channel") or d.get("uploader") or "",
                    "url": d.get("url") or f"https://youtube.com/watch?v={d.get('id', '')}",
                })
        yt_refs.sort(key=lambda x: x["views"], reverse=True)
    except Exception:
        pass

    return {"success": True, "genre": genre, "query": q, "youtube_references": yt_refs}


@router.post("/generate")
async def generate_studio_video(req: GenerateVideoRequest):
    if _studio_lock.locked():
        return {"success": False, "message": "A video generation job is already running."}

    async def _run():
        async with _studio_lock:
            py_exe = os.path.join(ABHI_ROOT, ".venv", "Scripts", "python.exe")
            if not os.path.exists(py_exe):
                py_exe = sys.executable
            if req.style in ("story", "motion"):
                script = os.path.join(ABHI_ROOT, "motion_studio", "demo_studio.py")
                cmd = [py_exe, script, "--topic", req.topic, "--style", req.style, "--lang", req.lang, "--genre", req.genre, "--model", req.model]
            else:
                script = os.path.join(ABHI_ROOT, "blender_engine", "studio_pipeline.py")
                cmd = [py_exe, script, "--topic", req.topic, "--shorts", "--lang", req.lang, "--model", req.model]

            proc = await asyncio.create_subprocess_exec(*cmd, stdout=asyncio.subprocess.PIPE, stderr=asyncio.subprocess.PIPE)
            await proc.communicate()

    asyncio.create_task(_run())
    return {"success": True, "message": f"Started {req.style.upper()} ({req.genre}/{req.lang}) generation for '{req.topic}'"}


@router.get("/videos")
async def list_generated_videos():
    items = []
    if not os.path.isdir(VIDEOS_DIR):
        return {"success": True, "videos": items}

    for entry in sorted(os.listdir(VIDEOS_DIR), reverse=True):
        full_dir = os.path.join(VIDEOS_DIR, entry)
        if not os.path.isdir(full_dir):
            continue
        vid_file = None
        for cand in ("final_reel.mp4", "final_youtube.mp4"):
            p = os.path.join(full_dir, cand)
            if os.path.exists(p):
                vid_file = p
                break
        if not vid_file:
            continue

        meta = {}
        manifest_p = os.path.join(full_dir, "manifest.json")
        if os.path.exists(manifest_p):
            try:
                with open(manifest_p, "r", encoding="utf-8") as f:
                    meta = json.load(f)
            except Exception:
                pass

        thumb_exists = os.path.exists(os.path.join(full_dir, "thumbnail.png")) or os.path.exists(os.path.join(full_dir, "scenes", "scene_01.png"))
        size_mb = round(os.path.getsize(vid_file) / (1024 * 1024), 2)
        items.append({
            "id": entry,
            "title": meta.get("title", entry),
            "style": meta.get("style", "blender" if "job_" in entry else "story"),
            "genre": meta.get("genre", "tech"),
            "lang": meta.get("lang", "en"),
            "duration_sec": meta.get("duration_sec", 0),
            "size_mb": size_mb,
            "narration": meta.get("narration", ""),
            "created_at": os.path.getmtime(vid_file),
            "video_url": f"/api/v1/youtube-studio/videos/{entry}/stream",
            "thumb_url": f"/api/v1/youtube-studio/videos/{entry}/thumb" if thumb_exists else None,
        })
    return {"success": True, "videos": items}


@router.get("/videos/{job_id}/stream")
async def stream_generated_video(job_id: str):
    safe_id = os.path.basename(job_id)
    for cand in ("final_reel.mp4", "final_youtube.mp4"):
        p = os.path.join(VIDEOS_DIR, safe_id, cand)
        if os.path.exists(p):
            return FileResponse(p, media_type="video/mp4")
    raise HTTPException(status_code=404, detail="Video not found")


@router.get("/videos/{job_id}/thumb")
async def get_generated_thumb(job_id: str):
    safe_id = os.path.basename(job_id)
    for cand in ("thumbnail.png", os.path.join("scenes", "scene_01.png")):
        p = os.path.join(VIDEOS_DIR, safe_id, cand)
        if os.path.exists(p):
            return FileResponse(p, media_type="image/png")
    raise HTTPException(status_code=404, detail="Thumbnail not found")


@router.delete("/videos/{job_id}")
async def delete_generated_video(job_id: str):
    safe_id = os.path.basename(job_id)
    target = os.path.join(VIDEOS_DIR, safe_id)
    if not os.path.isdir(target):
        raise HTTPException(status_code=404, detail="Video folder not found")
    shutil.rmtree(target, ignore_errors=True)
    return {"success": True, "deleted": safe_id}


@router.get("/analytics")
async def get_studio_analytics():
    vids = (await list_generated_videos())["videos"]
    by_genre, by_lang, by_style = {}, {}, {}
    for v in vids:
        by_genre[v["genre"]] = by_genre.get(v["genre"], 0) + 1
        by_lang[v["lang"]] = by_lang.get(v["lang"], 0) + 1
        by_style[v["style"]] = by_style.get(v["style"], 0) + 1
    return {
        "success": True,
        "total_videos": len(vids),
        "total_size_mb": round(sum(v["size_mb"] for v in vids), 2),
        "by_genre": by_genre,
        "by_lang": by_lang,
        "by_style": by_style,
        "oauth_connected": os.path.exists(YT_PROJECT_TOKENS),
    }


SCHEDULE_FILE = os.path.join(VIDEOS_DIR, "daily_schedule.json")


@router.get("/schedule")
async def get_daily_schedule():
    if os.path.exists(SCHEDULE_FILE):
        try:
            with open(SCHEDULE_FILE, "r", encoding="utf-8") as f:
                return {"success": True, "slots": json.load(f)}
        except Exception:
            pass
    return {
        "success": True,
        "slots": [
            {"slot": 1, "label": "Slot 1 · Morning", "time_ist": "09:00", "genre": "comedy", "lang": "te", "enabled": True, "window_note": "Morning commute & early viewers"},
            {"slot": 2, "label": "Slot 2 · Evening", "time_ist": "17:30", "genre": "story", "lang": "te", "enabled": True, "window_note": "Peak India after-work/college traffic"},
            {"slot": 3, "label": "Slot 3 · Night Prime", "time_ist": "21:00", "genre": "horror", "lang": "en", "enabled": True, "window_note": "India night + Global daytime prime"},
        ],
    }


@router.post("/schedule")
async def save_daily_schedule(body: dict):
    os.makedirs(VIDEOS_DIR, exist_ok=True)
    slots = body.get("slots", [])
    with open(SCHEDULE_FILE, "w", encoding="utf-8") as f:
        json.dump(slots, f, indent=2)
    return {"success": True, "slots": slots}
