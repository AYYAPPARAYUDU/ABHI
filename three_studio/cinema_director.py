"""Code-Driven Three.js Cinema Director (Real Humans + AI Depth + WebGL2 Shaders + WordBoundary Sync)."""
import argparse
import asyncio
import functools
import http.server
import json
import os
import re
import shutil
import socketserver
import subprocess
import sys
import threading
import time
import urllib.request

THREE_STUDIO_DIR = os.path.dirname(os.path.abspath(__file__))
ABHI_ROOT = os.path.dirname(THREE_STUDIO_DIR)
BLENDER_ENGINE_DIR = os.path.join(ABHI_ROOT, "blender_engine")
if BLENDER_ENGINE_DIR not in sys.path:
    sys.path.insert(0, BLENDER_ENGINE_DIR)

from audio_studio import LANGUAGE_VOICES, ensure_ffmpeg_on_path, get_duration

ensure_ffmpeg_on_path()

from scene_generator import generate_photoreal_scenes, unload_cinema_pipe
from depth_generator import generate_depth_maps, unload_depth

OLLAMA_URL = os.getenv("OLLAMA_API_PATH", "http://localhost:11434/api/generate")
OLLAMA_MODEL = os.getenv("ABHI_STUDIO_MODEL", "qwen3:8b")
LIVE_MONITOR_FILE = os.path.join(ABHI_ROOT, "media", "videos", "live_monitor.json")
BGM_DIR = os.path.join(ABHI_ROOT, "media", "blender_assets", "bgm")

HERO_ANCHOR = "28yo Indian man, dark hair, stubble, charcoal jacket"

UNDERDOG_POWER_SCRIPT = {
    "title": "They Underestimated The Quiet One",
    "reveal_anchor_word": "second",
    "hook_text": (
        "Nobody notices the quietest man in the room. "
        "They mock his silence as weakness. "
        "Just wait until the tenth second."
    ),
    "payoff_text": (
        "One breath. One step forward. And the entire air pressure explodes. "
        "No bragging. No fake noise. Just years of silent discipline unleashed in a single moment. "
        "Every whispered insult shatters under thunder. "
        "Look at the rivals who laughed ten seconds ago. Frozen. Dead silent. Realizing they woke a storm. "
        "Real power never begs in dark alleys. It walks calmly into blinding light, and the whole street bends around it. "
        "Let them doubt your quiet chapter. Because when your storm arrives, nobody forgets your name."
    ),
    "shots": [
        {
            "weight": 0.075, "camera_motion": "dolly_in", "focus_depth": 0.65, "anamorphic": False, "impact": False,
            "prompt": f"wide full-body shot in rainy dusk courtyard, wet asphalt reflections, {HERO_ANCHOR} standing quietly alone in cool blue shadow, hands in pockets"
        },
        {
            "weight": 0.075, "camera_motion": "orbit_left", "focus_depth": 0.62, "anamorphic": False, "impact": False,
            "prompt": "medium shot of two cocky broad-shouldered bullies in leather jackets laughing and pointing mockingly in dim parking lot, cool cyan light"
        },
        {
            "weight": 0.065, "camera_motion": "whip_push", "focus_depth": 0.72, "anamorphic": False, "impact": False,
            "prompt": f"tight shadowed face close-up of {HERO_ANCHOR}, rain droplets on face, cool blue rim light, fearless eyes lifting toward camera"
        },
        {
            "weight": 0.095, "camera_motion": "low_hero_lock", "focus_depth": 0.68, "anamorphic": True, "impact": True,
            "prompt": f"dramatic low-angle full-body action shot, {HERO_ANCHOR} tossing open his jacket stepping into blazing golden sunset, water splash bursting across wet concrete"
        },
        {
            "weight": 0.11, "camera_motion": "orbit_right", "focus_depth": 0.66, "anamorphic": True, "impact": False,
            "prompt": f"dynamic medium waist-up action shot, athletic 28yo Indian man in fitted black t-shirt standing tall under storm clouds and golden amber sparks"
        },
        {
            "weight": 0.11, "camera_motion": "whip_push", "focus_depth": 0.64, "anamorphic": True, "impact": True,
            "prompt": f"wide action freeze-frame in industrial gym courtyard, 28yo Indian man slamming heavy black iron barbell onto concrete floor, exploding chalk dust cloud"
        },
        {
            "weight": 0.11, "camera_motion": "dolly_in", "focus_depth": 0.68, "anamorphic": False, "impact": False,
            "prompt": "medium group shot of shocked onlookers and bullies frozen in total disbelief, mouths wide open, warm amber streetlight reflection"
        },
        {
            "weight": 0.125, "camera_motion": "vertigo_zoom", "focus_depth": 0.64, "anamorphic": True, "impact": False,
            "prompt": f"wide ground-level tracking shot of {HERO_ANCHOR} walking calmly down center of twilight city crosswalk flanked by bright car headlights, amazed crowd"
        },
        {
            "weight": 0.115, "camera_motion": "crane_up", "focus_depth": 0.72, "anamorphic": True, "impact": False,
            "prompt": f"side-profile medium close-up of {HERO_ANCHOR} wearing black sunglasses, golden horizontal sunset rays flaring across sunglasses, fearless calm expression"
        },
        {
            "weight": 0.12, "camera_motion": "dolly_in", "focus_depth": 0.75, "anamorphic": False, "impact": False,
            "prompt": f"deep indigo blue night shadow portrait of {HERO_ANCHOR} locking eyes directly with camera, subtle warm amber rim light, intense aura"
        },
    ],
}


def _write_live(payload: dict):
    os.makedirs(os.path.dirname(LIVE_MONITOR_FILE), exist_ok=True)
    cur = {}
    if os.path.exists(LIVE_MONITOR_FILE):
        try:
            with open(LIVE_MONITOR_FILE, "r", encoding="utf-8") as f:
                cur = json.load(f)
        except Exception:
            pass
    cur.update(payload)
    cur["updated_at"] = time.time()
    with open(LIVE_MONITOR_FILE, "w", encoding="utf-8") as f:
        json.dump(cur, f, indent=2)


def _ollama_plan(topic: str, genre: str, lang: str, model: str) -> dict:
    prompt = f"""You are a live-action short-film director (like top viral cinema Reels).
Create a gripping ~50-second ({genre}) screenplay about: "{topic}".
Structure it around an underestimated quiet real-human hero whose true power reveals right around the 10-second mark, mesmerizing everyone.
Narration language: {lang}. Target total length: 115-135 spoken words split into:
- hook_text (~26-32 words ending dramatically right at 10s, e.g., ending with "tenth second.")
- payoff_text (~88-102 words showing the shockwave power reveal, stunned crowd, and unforgettable finale)
Also write 10 PHOTOREALISTIC LIVE-ACTION film still prompts (in English, NOT 3D/anime/cartoon!) keeping the SAME hero description: "{HERO_ANCHOR}".
Return ONLY valid JSON:
{{
  "title": "Short punchy title under 50 chars",
  "hook_text": "...",
  "payoff_text": "...",
  "shots": [
    {{"prompt": "...", "camera_motion": "dolly_in", "focus_depth": 0.65, "anamorphic": false, "impact": false}}
  ]
}}"""
    payload = {
        "model": model,
        "prompt": prompt,
        "stream": False,
        "keep_alive": 0,
        "options": {"temperature": 0.72, "num_ctx": 8192},
    }
    req = urllib.request.Request(
        OLLAMA_URL,
        data=json.dumps(payload).encode("utf-8"),
        headers={"Content-Type": "application/json"},
        method="POST",
    )
    with urllib.request.urlopen(req, timeout=180) as resp:
        data = json.loads(resp.read().decode("utf-8"))
        raw = re.sub(r"<think>.*?</think>", "", data.get("response", ""), flags=re.DOTALL).strip()
        return json.loads(re.search(r"\{.*\}", raw, flags=re.DOTALL).group(0))


async def _synth_word_timings_async(text: str, out_mp3: str, voice: str, rate: str) -> list:
    import edge_tts

    comm = edge_tts.Communicate(text, voice=voice, rate=rate, boundary="WordBoundary")
    word_timings = []
    audio_chunks = []
    async for chunk in comm.stream():
        ctype = chunk.get("type")
        if ctype == "audio":
            audio_chunks.append(chunk["data"])
        elif ctype == "WordBoundary":
            start = chunk["offset"] / 10_000_000.0
            dur = chunk["duration"] / 10_000_000.0
            word_timings.append({
                "word": chunk["text"],
                "start": round(start, 3),
                "end": round(start + max(0.12, dur), 3),
            })

    with open(out_mp3, "wb") as f:
        for c in audio_chunks:
            f.write(c)
    return word_timings


def synth_two_act_voice(hook_text: str, payoff_text: str, out_voice: str, lang: str = "en"):
    """Synthesize Act 1 (spaced/retimed to hit ~9.6s) + dramatic pause + Act 2 (~39s) -> ~50s total."""
    cfg = LANGUAGE_VOICES.get(lang, LANGUAGE_VOICES["en"])
    voice, rate = cfg["voice"], "+4%"
    work = os.path.dirname(out_voice)
    p1 = os.path.join(work, "act1_raw.mp3")
    p2 = os.path.join(work, "act2_raw.mp3")

    w1 = asyncio.run(_synth_word_timings_async(hook_text, p1, voice, rate))
    w2 = asyncio.run(_synth_word_timings_async(payoff_text, p2, voice, "+8%"))

    d1_raw = get_duration(p1)
    d2_raw = get_duration(p2)

    # Fit Act 1 cleanly right up to ~9.75s so reveal boom hits right at 10.0s!
    target_d1 = 9.75
    tempo1 = min(1.35, max(0.75, d1_raw / target_d1))
    p1_fit = os.path.join(work, "act1_fit.mp3")
    subprocess.run(
        ["ffmpeg", "-y", "-i", p1, "-filter:a", f"atempo={tempo1:.4f}", p1_fit],
        check=True, stdout=subprocess.DEVNULL, stderr=subprocess.DEVNULL,
    )
    d1_fit = get_duration(p1_fit)

    # Pad small breath gap so reveal begins cleanly at 10.00s, and target ~48.5-50.5s total
    gap_sec = max(0.25, 10.0 - d1_fit)
    target_d2 = max(36.0, min(40.0, 50.0 - (d1_fit + gap_sec) - 1.4))
    tempo2 = min(1.22, max(0.84, d2_raw / target_d2))
    p2_fit = os.path.join(work, "act2_fit.mp3")
    subprocess.run(
        ["ffmpeg", "-y", "-i", p2, "-filter:a", f"atempo={tempo2:.4f}", p2_fit],
        check=True, stdout=subprocess.DEVNULL, stderr=subprocess.DEVNULL,
    )
    d2_fit = get_duration(p2_fit)

    # Rescale word timings accurately to match fitted audio
    reveal_sec = round(d1_fit + gap_sec * 0.55, 3)
    act2_offset = d1_fit + gap_sec
    timings = []
    for w in w1:
        timings.append({
            "word": w["word"],
            "start": round(w["start"] / tempo1, 3),
            "end": round(w["end"] / tempo1, 3),
        })
    for w in w2:
        timings.append({
            "word": w["word"],
            "start": round(act2_offset + w["start"] / tempo2, 3),
            "end": round(act2_offset + w["end"] / tempo2, 3),
        })

    # Concatenate Act 1 + silence + Act 2 + 1.5s tail hold
    gap_ms = int(round(gap_sec * 1000))
    tail_sec = max(1.2, 50.0 - (d1_fit + gap_sec + d2_fit))
    subprocess.run(
        [
            "ffmpeg", "-y", "-i", p1_fit, "-i", p2_fit,
            "-filter_complex",
            f"[0:a]aresample=44100,aformat=channel_layouts=stereo,apad=pad_dur={gap_sec:.3f}[a1];[1:a]aresample=44100,aformat=channel_layouts=stereo,apad=pad_dur={tail_sec:.3f}[a2];[a1][a2]concat=n=2:v=0:a=1[outa]",
            "-map", "[outa]", "-c:a", "libmp3lame", "-q:a", "2", out_voice,
        ],
        check=True, stdout=subprocess.DEVNULL, stderr=subprocess.DEVNULL,
    )

    total_dur = get_duration(out_voice)
    return timings, round(reveal_sec, 3), round(total_dur, 3)


def build_cinematic_soundtrack(voice_mp3: str, out_mp3: str, reveal_sec: float, total_dur: float):
    """Layer Voice + Tense Act-1 BGM + 10s Synthesized Sub-Bass Shockwave + Epic Act-2 BGM."""
    calm_bgm = os.path.join(BGM_DIR, "thriller_suspense.mp3")
    epic_bgm = os.path.join(BGM_DIR, "mass_action.mp3")
    if not os.path.exists(calm_bgm):
        calm_bgm = os.path.join(BGM_DIR, "emotional_drama.mp3")
    if not os.path.exists(epic_bgm):
        epic_bgm = calm_bgm

    # Synthesize 1.8s sub-bass power drop + shockwave transient right at reveal_sec
    sfx_wav = os.path.join(os.path.dirname(out_mp3), "impact_drop.wav")
    subprocess.run(
        [
            "ffmpeg", "-y", "-f", "lavfi", "-i",
            "aevalsrc=0.75*sin(2*PI*(95*exp(-2.8*t)+28)*t)*exp(-1.9*t)+0.25*(random(0)-0.5)*exp(-5.5*t):s=44100:d=2.2",
            sfx_wav,
        ],
        check=True, stdout=subprocess.DEVNULL, stderr=subprocess.DEVNULL,
    )

    delay_ms = max(0, int(round((reveal_sec - 0.05) * 1000)))
    fade_out_t = max(0.5, total_dur - 1.6)

    if os.path.exists(calm_bgm) and os.path.exists(epic_bgm):
        fc = (
            f"[1:a]atrim=0:{reveal_sec + 0.6:.3f},afade=t=in:st=0:d=0.6,afade=t=out:st={reveal_sec:.3f}:d=0.6,volume=0.16[b1];"
            f"[2:a]atrim=12:{12 + (total_dur - reveal_sec) + 1.0:.3f},asetpts=PTS-STARTPTS,"
            f"afade=t=in:st=0:d=0.35,afade=t=out:st={max(0.5, total_dur - reveal_sec - 1.5):.3f}:d=1.4,"
            f"adelay={int(reveal_sec*1000)}|{int(reveal_sec*1000)},volume=0.22[b2];"
            f"[3:a]adelay={delay_ms}|{delay_ms},volume=0.55[sfx];"
            f"[0:a]volume=1.18[v];"
            f"[v][b1][b2][sfx]amix=inputs=4:duration=first:normalize=0,afade=t=out:st={fade_out_t:.3f}:d=1.5[mix]"
        )
        subprocess.run(
            [
                "ffmpeg", "-y",
                "-i", voice_mp3, "-stream_loop", "-1", "-i", calm_bgm, "-stream_loop", "-1", "-i", epic_bgm, "-i", sfx_wav,
                "-filter_complex", fc, "-map", "[mix]", "-c:a", "libmp3lame", "-q:a", "2", out_mp3,
            ],
            check=True, stdout=subprocess.DEVNULL, stderr=subprocess.DEVNULL,
        )
    else:
        shutil.copyfile(voice_mp3, out_mp3)


class _QuietHandler(http.server.SimpleHTTPRequestHandler):
    def log_message(self, format, *args):
        pass


class _StudioHttpServer:
    def __init__(self, routes: dict):
        self.routes = routes
        handler = self._make_handler()
        self.httpd = socketserver.ThreadingTCPServer(("127.0.0.1", 0), handler)
        self.port = self.httpd.server_address[1]
        self.thread = threading.Thread(target=self.httpd.serve_forever, daemon=True)

    def _make_handler(self):
        routes = self.routes

        class RouterHandler(http.server.BaseHTTPRequestHandler):
            def log_message(self, format, *args):
                pass

            def do_GET(self):
                path = self.path.split("?")[0]
                for prefix, directory in routes.items():
                    if path == prefix or path.startswith(prefix + "/") or (prefix == "/" and path.startswith("/")):
                        rel = path[len(prefix):].lstrip("/") if prefix != "/" else path.lstrip("/")
                        fp = os.path.normpath(os.path.join(directory, rel))
                        if not fp.startswith(os.path.normpath(directory)) or not os.path.isfile(fp):
                            continue
                        ext = os.path.splitext(fp)[1].lower()
                        ctype = {
                            ".html": "text/html",
                            ".js": "application/javascript",
                            ".mjs": "application/javascript",
                            ".png": "image/png",
                            ".jpg": "image/jpeg",
                            ".json": "application/json",
                        }.get(ext, "application/octet-stream")
                        with open(fp, "rb") as f:
                            data = f.read()
                        self.send_response(200)
                        self.send_header("Content-Type", ctype)
                        self.send_header("Content-Length", str(len(data)))
                        self.end_headers()
                        self.wfile.write(data)
                        return
                self.send_error(404)

        return RouterHandler

    def __enter__(self):
        self.thread.start()
        return self

    def __exit__(self, *args):
        self.httpd.shutdown()
        self.httpd.server_close()


def render_threejs_cinema(
    manifest: dict,
    audio_mp3: str,
    out_mp4: str,
    job_dir: str,
    fps: int = 30,
):
    """Render every frame deterministically in Three.js WebGL2 Chromium and pipe directly into NVENC."""
    from playwright.sync_api import sync_playwright

    W, H = manifest["width"], manifest["height"]
    total_dur = manifest["duration"]
    total_frames = int(round(total_dur * fps))
    raw_video = os.path.join(job_dir, "three_raw.mp4")

    routes = {
        "/three": os.path.join(ABHI_ROOT, "frontend", "node_modules", "three", "build"),
        "/job": job_dir,
        "/": THREE_STUDIO_DIR,
    }

    with _StudioHttpServer(routes) as srv:
        url = f"http://127.0.0.1:{srv.port}/renderer.html"
        ffmpeg_cmd = [
            "ffmpeg", "-y",
            "-f", "image2pipe", "-vcodec", "mjpeg", "-r", str(fps), "-i", "-",
            "-c:v", "h264_nvenc", "-preset", "p4", "-cq", "22", "-pix_fmt", "yuv420p",
            raw_video,
        ]
        ff = subprocess.Popen(ffmpeg_cmd, stdin=subprocess.PIPE, stdout=subprocess.DEVNULL, stderr=subprocess.DEVNULL)
        try:
            with sync_playwright() as p:
                browser = p.chromium.launch(
                    headless=True,
                    args=["--enable-webgl", "--use-gl=angle", "--use-angle=d3d11", "--ignore-gpu-blocklist"],
                )
                page = browser.new_page(viewport={"width": W, "height": H})
                page.goto(url, wait_until="networkidle")
                page.evaluate("(m) => window.initCinema(m)", manifest)

                preview_dst = os.path.join(ABHI_ROOT, "media", "videos", "latest_preview.png")
                t0_wall = time.time()

                for f_idx in range(total_frames):
                    t_sec = f_idx / float(fps)
                    page.evaluate("(t) => window.renderAt(t)", t_sec)
                    jpg_bytes = page.screenshot(type="jpeg", quality=93)
                    ff.stdin.write(jpg_bytes)

                    if f_idx % 30 == 0 or f_idx == total_frames - 1:
                        pct = 55 + int(40 * (f_idx + 1) / max(1, total_frames))
                        elapsed = max(0.1, time.time() - t0_wall)
                        rate_fps = (f_idx + 1) / elapsed
                        eta = int((total_frames - f_idx - 1) / max(0.2, rate_fps))
                        if f_idx % 60 == 0:
                            try:
                                page.screenshot(path=preview_dst)
                            except Exception:
                                pass
                        _write_live({
                            "stage": f"4/4 Rendering Three.js Cinema ({f_idx+1}/{total_frames})",
                            "current_frame": f_idx + 1,
                            "total_frames": total_frames,
                            "render_pct": pct,
                            "eta_sec": eta,
                        })

                browser.close()
        finally:
            if ff.stdin:
                ff.stdin.close()
            ff.wait()

    subprocess.run(
        [
            "ffmpeg", "-y", "-i", raw_video, "-i", audio_mp3,
            "-c:v", "copy", "-c:a", "aac", "-b:a", "192k", "-shortest", out_mp4,
        ],
        check=True, stdout=subprocess.DEVNULL, stderr=subprocess.DEVNULL,
    )


def run_three_cinema(
    topic: str = "Underestimated Quiet Man True Power Reveal",
    lang: str = "en",
    genre: str = "motivation",
    aspect: str = "9:16",
    preset: str = "underdog",
    model: str = OLLAMA_MODEL,
    fps: int = 30,
) -> dict:
    ts = int(time.time())
    slug = re.sub(r"[^a-zA-Z0-9]+", "_", topic.lower()).strip("_")[:26] or "cinema"
    job_dir = os.path.join(ABHI_ROOT, "media", "videos", f"three_{genre}_{ts}_{lang}_{slug}")
    os.makedirs(job_dir, exist_ok=True)

    W, H = (1080, 1920) if aspect == "9:16" else (1920, 1080)

    _write_live({
        "status": "running", "topic": topic, "lang": lang, "style": "threejs", "genre": genre,
        "stage": "1/4 Choreographing 50s Two-Act Screenplay", "render_pct": 5, "job_dir": job_dir,
    })

    if preset == "underdog" and lang == "en":
        plan = UNDERDOG_POWER_SCRIPT
    else:
        try:
            plan = _ollama_plan(topic, genre, lang, model)
        except Exception:
            plan = UNDERDOG_POWER_SCRIPT

    hook_text = re.sub(r"\*\*|__|`|#", "", plan["hook_text"]).strip()
    payoff_text = re.sub(r"\*\*|__|`|#", "", plan["payoff_text"]).strip()
    full_narration = f"{hook_text} {payoff_text}"

    _write_live({"stage": "2/4 Neural Voice + WordBoundary + Sub-Bass Drop", "render_pct": 15})
    voice_raw = os.path.join(job_dir, "voice_two_act.mp3")
    mixed_mp3 = os.path.join(job_dir, "cinema_audio.mp3")
    words, reveal_sec, total_dur = synth_two_act_voice(hook_text, payoff_text, voice_raw, lang=lang)
    build_cinematic_soundtrack(voice_raw, mixed_mp3, reveal_sec, total_dur)

    shots_cfg = plan.get("shots", UNDERDOG_POWER_SCRIPT["shots"])
    prompts = [s["prompt"] for s in shots_cfg]

    _write_live({"stage": f"3/4 Generating {len(prompts)} Real-Human Scenes on RTX 5050", "render_pct": 28})
    scenes_dir = os.path.join(job_dir, "scenes")
    img_paths = generate_photoreal_scenes(
        prompts, scenes_dir, width=W, height=H,
        progress_cb=lambda i, n, p: _write_live({
            "stage": f"3/4 Synthesizing Real-Human Scene {i}/{n}",
            "render_pct": 28 + int(16 * i / max(1, n)),
        }),
    )
    unload_cinema_pipe()

    _write_live({"stage": "3.5/4 Extracting AI Depth Maps (Depth-Anything-V2)", "render_pct": 48})
    depths_dir = os.path.join(job_dir, "depths")
    depth_paths = generate_depth_maps(img_paths, depths_dir)
    unload_depth()

    # Align shot timeline cleanly around reveal_sec (~10.0s): first 3 shots occupy Act 1 (0 -> reveal_sec), remaining occupy Act 2
    act1_n = min(3, max(1, len(shots_cfg) // 3))
    act2_n = max(1, len(shots_cfg) - act1_n)
    built_shots = []
    cur_t = 0.0
    for i, sc in enumerate(shots_cfg):
        if i < act1_n:
            seg_d = reveal_sec / float(act1_n)
        else:
            seg_d = (total_dur - reveal_sec) / float(act2_n)
        end_t = total_dur if i == len(shots_cfg) - 1 else round(cur_t + seg_d, 3)
        built_shots.append({
            "start": round(cur_t, 3),
            "end": end_t,
            "image_url": f"/job/scenes/{os.path.basename(img_paths[i])}",
            "depth_url": f"/job/depths/{os.path.basename(depth_paths[i])}",
            "camera_motion": sc.get("camera_motion", "dolly_in"),
            "focus_depth": sc.get("focus_depth", 0.65),
            "anamorphic": bool(sc.get("anamorphic", i >= act1_n)),
            "impact": bool(sc.get("impact", i == act1_n)),
            "is_last": i == len(shots_cfg) - 1,
        })
        cur_t = end_t

    three_manifest = {
        "width": W,
        "height": H,
        "duration": total_dur,
        "reveal_sec": reveal_sec,
        "words": words,
        "shots": built_shots,
    }
    with open(os.path.join(job_dir, "three_manifest.json"), "w", encoding="utf-8") as f:
        json.dump(three_manifest, f, indent=2)

    out_mp4 = os.path.join(job_dir, "final_reel.mp4")
    render_threejs_cinema(three_manifest, mixed_mp3, out_mp4, job_dir, fps=fps)

    # Set hero reveal frame (shot 4 / index 3) as striking thumbnail
    thumb_src = img_paths[min(3, len(img_paths) - 1)]
    thumb_dst = os.path.join(job_dir, "thumbnail.png")
    shutil.copyfile(thumb_src, thumb_dst)

    dur = round(get_duration(out_mp4), 2)
    result = {
        "id": os.path.basename(job_dir),
        "job_dir": job_dir,
        "video_path": out_mp4,
        "thumbnail_path": thumb_dst,
        "title": plan.get("title", topic),
        "narration": full_narration,
        "lang": lang,
        "style": "threejs",
        "genre": genre,
        "aspect": aspect,
        "reveal_sec": reveal_sec,
        "duration_sec": dur,
        "created_at": time.time(),
    }
    with open(os.path.join(job_dir, "manifest.json"), "w", encoding="utf-8") as f:
        json.dump(result, f, indent=2, ensure_ascii=False)

    _write_live({"status": "completed", "stage": "Completed", "render_pct": 100, "video_path": out_mp4, "thumbnail_path": thumb_dst})
    return result


if __name__ == "__main__":
    ap = argparse.ArgumentParser()
    ap.add_argument("--topic", default="Underestimated Quiet Man True Power Reveal")
    ap.add_argument("--lang", default="en", choices=["en", "te", "hi"])
    ap.add_argument("--genre", default="motivation")
    ap.add_argument("--aspect", default="9:16", choices=["9:16", "16:9"])
    ap.add_argument("--preset", default="underdog")
    ap.add_argument("--model", default=OLLAMA_MODEL)
    ap.add_argument("--fps", type=int, default=30)
    args = ap.parse_args()
    res = run_three_cinema(
        topic=args.topic, lang=args.lang, genre=args.genre,
        aspect=args.aspect, preset=args.preset, model=args.model, fps=args.fps,
    )
    print("THREE_CINEMA_DONE:", json.dumps(res, indent=2, ensure_ascii=False))
