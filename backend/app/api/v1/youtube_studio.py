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
_gpu_cache: dict = {"ts": 0.0, "data": {"name": "RTX 5050", "util_pct": 0, "vram_used_mb": 0, "vram_total_mb": 8151, "temp_c": 0}}
_videos_cache: dict = {"ts": 0.0, "mtime": 0.0, "items": None}


class GenerateVideoRequest(BaseModel):
    topic: str
    style: str = "threejs"   # threejs | story | motion | blender
    lang: str = "en"         # en | te | hi
    genre: str = "motivation"
    aspect: str = "9:16"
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

    import time as _t
    now = _t.time()
    gpu = _gpu_cache["data"]
    if now - _gpu_cache["ts"] > 3.0:
        try:
            proc = await asyncio.create_subprocess_exec(
                "nvidia-smi",
                "--query-gpu=name,utilization.gpu,memory.used,memory.total,temperature.gpu",
                "--format=csv,noheader,nounits",
                stdout=asyncio.subprocess.PIPE, stderr=asyncio.subprocess.PIPE,
            )
            out, _ = await asyncio.wait_for(proc.communicate(), timeout=2)
            parts = [p.strip() for p in out.decode(errors="ignore").strip().splitlines()[0].split(",")]
            if len(parts) >= 5:
                gpu = {"name": parts[0], "util_pct": int(parts[1]), "vram_used_mb": int(parts[2]), "vram_total_mb": int(parts[3]), "temp_c": int(parts[4])}
                _gpu_cache.update({"ts": now, "data": gpu})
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
            if req.style == "threejs":
                script = os.path.join(ABHI_ROOT, "three_studio", "cinema_director.py")
                cmd = [py_exe, script, "--topic", req.topic, "--lang", req.lang, "--genre", req.genre, "--aspect", req.aspect, "--preset", "dynamic", "--model", req.model]
            elif req.style in ("story", "motion"):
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
    import time as _t
    if not os.path.isdir(VIDEOS_DIR):
        return {"success": True, "videos": []}
    now = _t.time()
    try:
        dir_mtime = os.path.getmtime(VIDEOS_DIR)
    except Exception:
        dir_mtime = 0.0
    if _videos_cache["items"] is not None and _videos_cache["mtime"] == dir_mtime and (now - _videos_cache["ts"]) < 10.0:
        return {"success": True, "videos": _videos_cache["items"]}

    items = []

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
    _videos_cache.update({"ts": now, "mtime": dir_mtime, "items": items})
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


@router.post("/seo-pack")
async def generate_seo_pack(body: dict):
    """Generate & lint Title, Hook, Description, Tags using Ollama + youtube-agent-skill."""
    import re
    import urllib.request

    topic = (body.get("topic") or "").strip()
    lang = body.get("lang", "en")
    if not topic:
        raise HTTPException(status_code=400, detail="Topic is required")

    prompt = (
        f'Generate a high-CTR YouTube package in "{lang}" for: "{topic}". '
        'Return ONLY valid JSON: {"title": "<under 55 chars>", "thumb_text": "<2-3 words>", '
        '"hook": "<0-3s hook>", "description": "<2 lines + 3 hashtags>", "tags": ["t1","t2","t3","t4","t5"]}'
    )
    payload = {"model": "qwen3:8b", "prompt": prompt, "stream": False, "keep_alive": 0}
    req = urllib.request.Request(
        "http://localhost:11434/api/generate",
        data=json.dumps(payload).encode("utf-8"),
        headers={"Content-Type": "application/json"},
        method="POST",
    )
    with urllib.request.urlopen(req, timeout=90) as resp:
        raw = json.loads(resp.read().decode("utf-8")).get("response", "")
    raw = re.sub(r"<think>.*?</think>", "", raw, flags=re.DOTALL).strip()
    data = json.loads(re.search(r"\{.*\}", raw, flags=re.DOTALL).group(0))

    # Score with youtube-agent-skill if available
    skill_dir = os.path.join(ABHI_ROOT, "youtube_agent_skill", "skills")
    for sub in ("yt-script", "yt-package"):
        p = os.path.join(skill_dir, sub)
        if p not in sys.path:
            sys.path.insert(0, p)
    try:
        import hookscore, title as title_lint
        _, h_score, h_formula, _ = hookscore.score(data.get("hook", ""))
        t_lint = title_lint.check(data.get("title", ""), thumb=data.get("thumb_text"))
        data["hook_score"] = h_score
        data["hook_formula"] = h_formula
        data["title_score"] = t_lint.get("score", 0)
    except Exception:
        pass
    return {"success": True, "seo": data}


@router.post("/repurpose")
async def repurpose_to_short(body: dict):
    """Clip a generated video into a punchy 25s highlight Short using FFmpeg."""
    job_id = os.path.basename(body.get("job_id") or "")
    start_sec = max(0, int(body.get("start_sec", 0)))
    duration_sec = min(58, max(10, int(body.get("duration_sec", 25))))

    src = None
    for cand in ("final_reel.mp4", "final_youtube.mp4"):
        p = os.path.join(VIDEOS_DIR, job_id, cand)
        if os.path.exists(p):
            src = p
            break
    if not src:
        raise HTTPException(status_code=404, detail="Source video not found")

    out_id = f"clip_{start_sec}s_{job_id[:28]}"
    out_dir = os.path.join(VIDEOS_DIR, out_id)
    os.makedirs(out_dir, exist_ok=True)
    out_mp4 = os.path.join(out_dir, "final_reel.mp4")

    sys.path.insert(0, os.path.join(ABHI_ROOT, "blender_engine"))
    from audio_studio import ensure_ffmpeg_on_path
    ensure_ffmpeg_on_path()

    proc = await asyncio.create_subprocess_exec(
        "ffmpeg", "-y", "-ss", str(start_sec), "-i", src, "-t", str(duration_sec),
        "-c:v", "h264_nvenc", "-preset", "p4", "-cq", "19", "-c:a", "aac", out_mp4,
        stdout=asyncio.subprocess.PIPE, stderr=asyncio.subprocess.PIPE,
    )
    await proc.communicate()
    if proc.returncode != 0:
        raise HTTPException(status_code=500, detail="FFmpeg repurpose failed")

    with open(os.path.join(out_dir, "manifest.json"), "w", encoding="utf-8") as f:
        json.dump({"id": out_id, "title": f"Highlight Clip ({duration_sec}s) · {job_id[:20]}", "style": "clip", "genre": "shorts", "lang": "en", "duration_sec": duration_sec}, f, indent=2)
    return {"success": True, "clip_id": out_id, "video_url": f"/api/v1/youtube-studio/videos/{out_id}/stream"}
