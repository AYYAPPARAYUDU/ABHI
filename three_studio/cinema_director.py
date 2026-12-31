"""Code-Driven Three.js Live-Action Cinema Director (AnimateDiff Moving Video Clips + Multi-Voice Character Dialogue)."""
import argparse
import asyncio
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
for _p in (ABHI_ROOT, BLENDER_ENGINE_DIR, THREE_STUDIO_DIR):
    if _p not in sys.path:
        sys.path.insert(0, _p)

from audio_studio import ensure_ffmpeg_on_path, get_duration
from video_clip_generator import generate_moving_video_clips, unload_animatediff

ensure_ffmpeg_on_path()

OLLAMA_URL = os.getenv("OLLAMA_API_PATH", "http://localhost:11434/api/generate")
OLLAMA_MODEL = os.getenv("ABHI_STUDIO_MODEL", "abhi:latest")
LIVE_MONITOR_FILE = os.path.join(ABHI_ROOT, "media", "videos", "live_monitor.json")
BGM_DIR = os.path.join(ABHI_ROOT, "media", "blender_assets", "bgm")

SPEAKER_VOICES = {
    "en": {
        "rival": {"voice": "en-US-ChristopherNeural", "rate": "+14%", "pitch": "+2Hz"},
        "crowd": {"voice": "en-US-AriaNeural", "rate": "+16%", "pitch": "+4Hz"},
        "hero": {"voice": "en-US-GuyNeural", "rate": "-3%", "pitch": "-7Hz"},
    },
    "te": {
        "rival": {"voice": "te-IN-MohanNeural", "rate": "+14%", "pitch": "+4Hz"},
        "crowd": {"voice": "te-IN-ShrutiNeural", "rate": "+12%", "pitch": "+2Hz"},
        "hero": {"voice": "te-IN-MohanNeural", "rate": "-2%", "pitch": "-6Hz"},
    },
    "hi": {
        "rival": {"voice": "hi-IN-MadhurNeural", "rate": "+14%", "pitch": "+4Hz"},
        "crowd": {"voice": "hi-IN-SwaraNeural", "rate": "+12%", "pitch": "+2Hz"},
        "hero": {"voice": "hi-IN-MadhurNeural", "rate": "-2%", "pitch": "-6Hz"},
    },
}

HERO_SHORT = "28yo Indian man, dark hair, light beard, black jacket"

UNDERDOG_DIALOGUE_SCRIPT = {
    "title": "They Mocked Him Until Second Ten",
    "reveal_beat_index": 3,  # Beat 0,1,2 form Act 1 (0 -> ~10.0s); Beat 3 erupts AT 10.0s!
    "beats": [
        {
            "speaker": "rival",
            "text": "Hold on—he wants the two hundred kilo bar? Haha! Go carry groceries first, kid!",
            "camera_motion": "orbit_left", "anamorphic": False, "impact": False,
            "prompt": f"two muscular cocky guys in leather jackets laughing and pointing mockingly at camera, dark gym courtyard, camera shaking"
        },
        {
            "speaker": "rival",
            "text": "Leave right now before you snap your spine in front of everyone!",
            "camera_motion": "dolly_in", "anamorphic": False, "impact": False,
            "prompt": f"wide shot {HERO_SHORT} walking slowly forward into shadowy gym courtyard, raindrops falling, bystanders smirking"
        },
        {
            "speaker": "hero",
            "text": "Step back.",
            "camera_motion": "whip_push", "anamorphic": False, "impact": False,
            "prompt": f"close up shadowed face of {HERO_SHORT}, eyes slowly opening and locking straight at lens, intense calm focus"
        },
        {
            "speaker": "hero",
            "text": "You called my silence weakness. Now feel the floor shake!",
            "camera_motion": "low_hero_lock", "anamorphic": True, "impact": True,
            "prompt": f"low angle dramatic hero ripping open dark jacket in golden sunset backlight, water splashing explosively from boots"
        },
        {
            "speaker": "rival",
            "text": "Wait—what the?! He moved two hundred kilos like it weighs nothing! Not even shaking!",
            "camera_motion": "whip_push", "anamorphic": True, "impact": True,
            "prompt": f"muscular Indian man in black t-shirt slamming heavy iron barbell violently onto concrete, chalk smoke billowing upward"
        },
        {
            "speaker": "crowd",
            "text": "Did you hear the concrete crack?! Who is this guy?! No chalk, no spotter, zero sweat!",
            "camera_motion": "orbit_right", "anamorphic": False, "impact": False,
            "prompt": f"crowd of shocked bystanders stepping back with jaws dropped and eyes wide open, golden amber light, slow motion"
        },
        {
            "speaker": "hero",
            "text": "Ten seconds ago, none of you could stop laughing. Why is it suddenly dead quiet?",
            "camera_motion": "dolly_in", "anamorphic": True, "impact": False,
            "prompt": f"wide tracking shot of {HERO_SHORT} walking confidently forward down twilight crosswalk between glowing car headlights"
        },
        {
            "speaker": "rival",
            "text": "We... we picked the wrong guy. Respect.",
            "camera_motion": "crane_up", "anamorphic": True, "impact": False,
            "prompt": f"side profile close-up of {HERO_SHORT} putting on dark sunglasses as blazing golden sunset flares across his face"
        },
        {
            "speaker": "hero",
            "text": "Next time... bring something actually heavy.",
            "camera_motion": "dolly_in", "anamorphic": False, "impact": False,
            "prompt": f"deep indigo night shadow portrait of {HERO_SHORT} turning head slowly toward camera with calm confident smirk"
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


def _ollama_rag_dialogue_plan(topic: str, genre: str, lang: str, model: str) -> dict:
    """Query RAG + evolved `abhi:latest` for a live-action character-dialogue script (ZERO essay explanation)."""
    rag_notes = ""
    try:
        from backend.app.services.rag.vector_store import vector_store
        hits = vector_store.search(f"{genre} {topic} dialogue viral", top_k=3)
        rag_notes = "\n".join(f"- {h.source}: {h.text[:160]}" for h in hits)
    except Exception:
        pass

    prompt = (
        f"VIRAL REEL RAG EXAMPLES:\n{rag_notes}\n\n"
        f"Write a 50-second LIVE-ACTION CHARACTER DIALOGUE reel script in language '{lang}' for topic: '{topic}' ({genre}).\n"
        "STRICT RULES:\n"
        "- Exactly 9 beats. Beats 0,1,2 are Act 1 BEFORE the 10-second twist/reveal (~24 words total).\n"
        "- Beat 3..8 are Act 2 AFTER the 10s twist (~90 words total).\n"
        "- EVERY line MUST be spoken CHARACTER DIALOGUE ('rival', 'hero', 'crowd')—ZERO documentary essay explaining!\n"
        "- Every 'prompt' MUST be <26 words describing CONTINUOUS HUMAN MOTION + camera shot in English.\n"
        "Return ONLY JSON:\n"
        '{"title":"...", "reveal_beat_index":3, "beats":[{"speaker":"rival|hero|crowd","text":"...","prompt":"...","camera_motion":"dolly_in","anamorphic":false,"impact":false}]}'
    )
    payload = {
        "model": model,
        "prompt": prompt,
        "stream": False,
        "format": "json",
        "keep_alive": 0,
        "options": {"temperature": 0.74, "num_ctx": 8192},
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
        plan = json.loads(re.search(r"\{.*\}", raw, flags=re.DOTALL).group(0))
        if len(plan.get("beats", [])) >= 6:
            return plan
    return UNDERDOG_DIALOGUE_SCRIPT


async def _synth_beat_async(text: str, out_mp3: str, voice: str, rate: str, pitch: str) -> list:
    import edge_tts

    comm = edge_tts.Communicate(text, voice=voice, rate=rate, pitch=pitch, boundary="WordBoundary")
    words = []
    chunks = []
    async for ch in comm.stream():
        if ch.get("type") == "audio":
            chunks.append(ch["data"])
        elif ch.get("type") == "WordBoundary":
            st = ch["offset"] / 10_000_000.0
            du = ch["duration"] / 10_000_000.0
            words.append({"word": ch["text"], "start": round(st, 3), "end": round(st + max(0.12, du), 3)})
    with open(out_mp3, "wb") as f:
        for c in chunks:
            f.write(c)
    return words


def build_multi_character_audio(beats: list, reveal_idx: int, work_dir: str, lang: str = "en"):
    """Synthesize distinct character voices + pace Act 1 cleanly to 10.0s + Act 2 to ~50.0s + impact SFX."""
    vmap = SPEAKER_VOICES.get(lang, SPEAKER_VOICES["en"])
    raw_beats = []

    for i, b in enumerate(beats):
        spk = b.get("speaker", "hero")
        cfg = vmap.get(spk, vmap["hero"])
        mp3_raw = os.path.join(work_dir, f"beat_{i+1:02d}_raw.mp3")
        words = asyncio.run(_synth_beat_async(b["text"], mp3_raw, cfg["voice"], cfg["rate"], cfg["pitch"]))
        dur = get_duration(mp3_raw)
        raw_beats.append({"idx": i, "speaker": spk, "mp3": mp3_raw, "words": words, "dur": dur, "pause_after": 0.45 if i == reveal_idx - 1 else 0.32})

    # Compute Act 1 natural sum & stretch cleanly to hit reveal at ~10.0s
    act1 = raw_beats[:reveal_idx]
    act2 = raw_beats[reveal_idx:]
    act1_speech = sum(x["dur"] for x in act1)
    act1_pauses = sum(x["pause_after"] for x in act1)
    target_act1_speech = max(4.5, 10.0 - act1_pauses)
    tempo1 = min(1.22, max(0.80, act1_speech / target_act1_speech))

    # Pace Act 2 cleanly to land total duration right around ~50.0s
    act2_speech = sum(x["dur"] for x in act2)
    act2_pauses = sum(x["pause_after"] for x in act2) + 1.2
    target_act2_speech = max(24.0, 50.0 - 10.0 - act2_pauses)
    tempo2 = min(1.18, max(0.82, act2_speech / target_act2_speech))

    timeline_beats = []
    all_words = []
    padded_files = []
    cur_t = 0.0
    reveal_sec = 10.0

    for item in raw_beats:
        is_act1 = item["idx"] < reveal_idx
        tp = tempo1 if is_act1 else tempo2
        fit_wav = os.path.join(work_dir, f"beat_{item['idx']+1:02d}_fit.wav")
        pad = item["pause_after"] + (1.2 if item["idx"] == len(raw_beats) - 1 else 0.0)
        subprocess.run(
            [
                "ffmpeg", "-y", "-i", item["mp3"],
                "-filter:a", f"atempo={tp:.4f},aresample=44100,aformat=channel_layouts=stereo,apad=pad_dur={pad:.3f}",
                fit_wav,
            ],
            check=True, stdout=subprocess.DEVNULL, stderr=subprocess.DEVNULL,
        )
        seg_dur = get_duration(fit_wav)
        for w in item["words"]:
            all_words.append({
                "word": w["word"],
                "speaker": item["speaker"],
                "start": round(cur_t + w["start"] / tp, 3),
                "end": round(cur_t + w["end"] / tp, 3),
            })
        timeline_beats.append({"start": round(cur_t, 3), "end": round(cur_t + seg_dur, 3), "dur": seg_dur})
        if item["idx"] == reveal_idx:
            reveal_sec = round(cur_t, 3)
        cur_t += seg_dur
        padded_files.append(fit_wav)

    concat_txt = os.path.join(work_dir, "dialogue_concat.txt")
    with open(concat_txt, "w", encoding="utf-8") as f:
        for pf in padded_files:
            f.write(f"file '{pf}'\n")

    voice_master = os.path.join(work_dir, "dialogue_master.mp3")
    subprocess.run(
        ["ffmpeg", "-y", "-f", "concat", "-safe", "0", "-i", concat_txt, "-c:a", "libmp3lame", "-q:a", "2", voice_master],
        check=True, stdout=subprocess.DEVNULL, stderr=subprocess.DEVNULL,
    )

    total_dur = round(get_duration(voice_master), 3)

    # Mix dialogue + Tense Act-1 BGM + 10s Impact Thunder/Bass Drop + Epic Act-2 BGM
    calm_bgm = os.path.join(BGM_DIR, "thriller_suspense.mp3")
    epic_bgm = os.path.join(BGM_DIR, "mass_action.mp3")
    if not os.path.exists(calm_bgm):
        calm_bgm = os.path.join(BGM_DIR, "emotional_drama.mp3")
    if not os.path.exists(epic_bgm):
        epic_bgm = calm_bgm

    sfx_wav = os.path.join(work_dir, "impact_drop.wav")
    subprocess.run(
        [
            "ffmpeg", "-y", "-f", "lavfi", "-i",
            "aevalsrc=0.8*sin(2*PI*(110*exp(-3.0*t)+30)*t)*exp(-1.8*t)+0.3*(random(0)-0.5)*exp(-5.0*t):s=44100:d=2.2",
            sfx_wav,
        ],
        check=True, stdout=subprocess.DEVNULL, stderr=subprocess.DEVNULL,
    )

    mixed_mp3 = os.path.join(work_dir, "cinema_audio.mp3")
    delay_ms = max(0, int(round((reveal_sec - 0.05) * 1000)))
    fade_out_t = max(0.5, total_dur - 1.4)

    if os.path.exists(calm_bgm) and os.path.exists(epic_bgm):
        fc = (
            f"[1:a]atrim=0:{reveal_sec + 0.5:.3f},afade=t=in:st=0:d=0.5,afade=t=out:st={reveal_sec:.3f}:d=0.5,volume=0.14[b1];"
            f"[2:a]atrim=12:{12 + (total_dur - reveal_sec) + 1.0:.3f},asetpts=PTS-STARTPTS,"
            f"afade=t=in:st=0:d=0.35,afade=t=out:st={max(0.5, total_dur - reveal_sec - 1.4):.3f}:d=1.3,"
            f"adelay={int(reveal_sec*1000)}|{int(reveal_sec*1000)},volume=0.20[b2];"
            f"[3:a]adelay={delay_ms}|{delay_ms},volume=0.58[sfx];"
            f"[0:a]volume=1.25[v];"
            f"[v][b1][b2][sfx]amix=inputs=4:duration=first:normalize=0,afade=t=out:st={fade_out_t:.3f}:d=1.3[mix]"
        )
        subprocess.run(
            [
                "ffmpeg", "-y",
                "-i", voice_master, "-stream_loop", "-1", "-i", calm_bgm, "-stream_loop", "-1", "-i", epic_bgm, "-i", sfx_wav,
                "-filter_complex", fc, "-map", "[mix]", "-c:a", "libmp3lame", "-q:a", "2", mixed_mp3,
            ],
            check=True, stdout=subprocess.DEVNULL, stderr=subprocess.DEVNULL,
        )
    else:
        shutil.copyfile(voice_master, mixed_mp3)

    return timeline_beats, all_words, mixed_mp3, reveal_sec, total_dur


class _StudioHttpServer:
    """Supports HTTP 206 Byte-Range requests so Chromium <video> seeking works reliably."""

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
                            ".mp4": "video/mp4",
                            ".png": "image/png",
                            ".jpg": "image/jpeg",
                            ".json": "application/json",
                        }.get(ext, "application/octet-stream")
                        size = os.path.getsize(fp)
                        rng = self.headers.get("Range")
                        if rng and rng.startswith("bytes="):
                            parts = rng.replace("bytes=", "").split("-")
                            start = int(parts[0]) if parts[0] else 0
                            end = int(parts[1]) if len(parts) > 1 and parts[1] else size - 1
                            end = min(end, size - 1)
                            length = max(0, end - start + 1)
                            with open(fp, "rb") as f:
                                f.seek(start)
                                data = f.read(length)
                            self.send_response(206)
                            self.send_header("Content-Type", ctype)
                            self.send_header("Accept-Ranges", "bytes")
                            self.send_header("Content-Range", f"bytes {start}-{end}/{size}")
                            self.send_header("Content-Length", str(len(data)))
                            self.end_headers()
                            self.wfile.write(data)
                            return

                        with open(fp, "rb") as f:
                            data = f.read()
                        self.send_response(200)
                        self.send_header("Content-Type", ctype)
                        self.send_header("Accept-Ranges", "bytes")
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


def render_threejs_video_cinema(manifest: dict, audio_mp3: str, out_mp4: str, job_dir: str, fps: int = 30):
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
                page.evaluate("async (m) => await window.initCinema(m)", manifest)

                preview_dst = os.path.join(ABHI_ROOT, "media", "videos", "latest_preview.png")
                t0_wall = time.time()

                for f_idx in range(total_frames):
                    t_sec = f_idx / float(fps)
                    page.evaluate("async (t) => await window.renderAt(t)", t_sec)
                    jpg_bytes = page.screenshot(type="jpeg", quality=92)
                    ff.stdin.write(jpg_bytes)

                    if f_idx % 30 == 0 or f_idx == total_frames - 1:
                        pct = 62 + int(34 * (f_idx + 1) / max(1, total_frames))
                        elapsed = max(0.1, time.time() - t0_wall)
                        rate_fps = (f_idx + 1) / elapsed
                        eta = int((total_frames - f_idx - 1) / max(0.2, rate_fps))
                        if f_idx % 60 == 0:
                            try:
                                page.screenshot(path=preview_dst)
                            except Exception:
                                pass
                        _write_live({
                            "stage": f"4/4 Rendering Three.js VideoFX ({f_idx+1}/{total_frames})",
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
        ["ffmpeg", "-y", "-i", raw_video, "-i", audio_mp3, "-c:v", "copy", "-c:a", "aac", "-b:a", "192k", "-shortest", out_mp4],
        check=True, stdout=subprocess.DEVNULL, stderr=subprocess.DEVNULL,
    )


def run_three_cinema(
    topic: str = "Underestimated Quiet Man 10s Power Reveal",
    lang: str = "en",
    genre: str = "motivation",
    aspect: str = "9:16",
    preset: str = "underdog",
    model: str = OLLAMA_MODEL,
    fps: int = 30,
) -> dict:
    ts = int(time.time())
    slug = re.sub(r"[^a-zA-Z0-9]+", "_", topic.lower()).strip("_")[:24] or "cinema"
    job_dir = os.path.join(ABHI_ROOT, "media", "videos", f"three_vid_{genre}_{ts}_{lang}_{slug}")
    os.makedirs(job_dir, exist_ok=True)
    W, H = (1080, 1920) if aspect == "9:16" else (1920, 1080)

    _write_live({
        "status": "running", "topic": topic, "lang": lang, "style": "threejs", "genre": genre,
        "stage": "1/4 Drafting Multi-Character Dialogue Screenplay (RAG + abhi:latest)", "render_pct": 5, "job_dir": job_dir,
    })

    if preset == "underdog" and lang == "en":
        plan = UNDERDOG_DIALOGUE_SCRIPT
    else:
        try:
            plan = _ollama_rag_dialogue_plan(topic, genre, lang, model)
        except Exception:
            plan = UNDERDOG_DIALOGUE_SCRIPT

    beats = plan.get("beats", UNDERDOG_DIALOGUE_SCRIPT["beats"])
    reveal_idx = min(len(beats) - 1, max(1, int(plan.get("reveal_beat_index", 3))))
    full_dialogue = "\n".join(f"[{b['speaker'].upper()}]: {b['text']}" for b in beats)

    _write_live({"stage": "2/4 Synthesizing Multi-Character Voices + 10s Drop SFX", "render_pct": 16})
    timeline_beats, all_words, mixed_mp3, reveal_sec, total_dur = build_multi_character_audio(beats, reveal_idx, job_dir, lang=lang)

    _write_live({"stage": f"3/4 Generating {len(beats)} Moving Real-Human AI Video Clips (AnimateDiff)", "render_pct": 26})
    clips_dir = os.path.join(job_dir, "clips")
    shot_specs = [
        {"prompt": b["prompt"], "duration": timeline_beats[i]["dur"]}
        for i, b in enumerate(beats)
    ]
    clip_paths = generate_moving_video_clips(
        shot_specs, clips_dir, width=W, height=H,
        progress_cb=lambda i, n, p: _write_live({
            "stage": f"3/4 Synthesizing Moving Video Clip {i}/{n} (RTX 5050)",
            "render_pct": 26 + int(34 * i / max(1, n)),
        }),
    )
    unload_animatediff()

    built_shots = []
    for i, b in enumerate(beats):
        tb = timeline_beats[i]
        built_shots.append({
            "start": tb["start"],
            "end": total_dur if i == len(beats) - 1 else tb["end"],
            "video_url": f"/job/clips/{os.path.basename(clip_paths[i])}",
            "camera_motion": b.get("camera_motion", "dolly_in"),
            "anamorphic": bool(b.get("anamorphic", i >= reveal_idx)),
            "impact": bool(b.get("impact", i == reveal_idx)),
            "is_last": i == len(beats) - 1,
        })

    three_manifest = {
        "width": W,
        "height": H,
        "duration": total_dur,
        "reveal_sec": reveal_sec,
        "words": all_words,
        "shots": built_shots,
    }
    with open(os.path.join(job_dir, "three_manifest.json"), "w", encoding="utf-8") as f:
        json.dump(three_manifest, f, indent=2)

    out_mp4 = os.path.join(job_dir, "final_reel.mp4")
    render_threejs_video_cinema(three_manifest, mixed_mp3, out_mp4, job_dir, fps=fps)

    # Extract striking thumbnail directly from hero reveal clip
    thumb_dst = os.path.join(job_dir, "thumbnail.png")
    reveal_clip = clip_paths[min(reveal_idx, len(clip_paths) - 1)]
    subprocess.run(
        ["ffmpeg", "-y", "-ss", "0.5", "-i", reveal_clip, "-frames:v", "1", thumb_dst],
        check=False, stdout=subprocess.DEVNULL, stderr=subprocess.DEVNULL,
    )

    dur = round(get_duration(out_mp4), 2)
    result = {
        "id": os.path.basename(job_dir),
        "job_dir": job_dir,
        "video_path": out_mp4,
        "thumbnail_path": thumb_dst,
        "title": plan.get("title", topic),
        "narration": full_dialogue,
        "lang": lang,
        "style": "threejs",
        "genre": genre,
        "aspect": aspect,
        "reveal_sec": reveal_sec,
        "duration_sec": dur,
        "clips_count": len(clip_paths),
        "created_at": time.time(),
    }
    with open(os.path.join(job_dir, "manifest.json"), "w", encoding="utf-8") as f:
        json.dump(result, f, indent=2, ensure_ascii=False)

    _write_live({"status": "completed", "stage": "Completed", "render_pct": 100, "video_path": out_mp4, "thumbnail_path": thumb_dst})
    return result


if __name__ == "__main__":
    ap = argparse.ArgumentParser()
    ap.add_argument("--topic", default="Underestimated Quiet Man 10s Power Reveal")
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
