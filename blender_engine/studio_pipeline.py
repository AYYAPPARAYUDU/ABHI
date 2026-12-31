"""ABHI 3D YouTube Studio Pipeline v4:
- Story-Driven Viral Scripts (modeled on top Instagram Reels & YouTube Shorts)
- Mood-Matched Telugu / Hindi / English BGM (mass_action, emotional_drama, thriller_suspense)
- 8-Scene Fast-Cut Multi-Character Engine (Xbot, Soldier, RobotExpressive, CesiumMan)
- 1-2 Word Bold Viral Pop Captions + GPU h264_nvenc + Live Monitor
"""
import argparse
import json
import math
import os
import re
import shutil
import subprocess
import sys
import time
import urllib.request

ENGINE_DIR = os.path.dirname(os.path.abspath(__file__))
if ENGINE_DIR not in sys.path:
    sys.path.insert(0, ENGINE_DIR)

from audio_studio import ensure_ffmpeg_on_path, generate_expressive_voice, mix_voice_with_cinematic_bgm

ensure_ffmpeg_on_path()

ABHI_ROOT = os.path.dirname(ENGINE_DIR)
YT_SKILL_DIR = os.path.join(ABHI_ROOT, "youtube_agent_skill", "skills")
sys.path.insert(0, os.path.join(YT_SKILL_DIR, "yt-script"))
sys.path.insert(0, os.path.join(YT_SKILL_DIR, "yt-package"))
try:
    import hookscore as yt_hookscore
    import title as yt_title_lint
except Exception:
    yt_hookscore = None
    yt_title_lint = None
BLENDER_EXE = os.getenv("BLENDER_EXE", r"C:\Program Files\Blender Foundation\Blender 5.3\blender.exe")
OLLAMA_URL = os.getenv("OLLAMA_API_PATH", "http://localhost:11434/api/generate")
OLLAMA_MODEL = os.getenv("ABHI_STUDIO_MODEL", "qwen3:8b")
RENDER_SCRIPT = os.path.join(ENGINE_DIR, "render_scene.py")
LIVE_MONITOR_FILE = os.path.join(ABHI_ROOT, "media", "videos", "live_monitor.json")

LANG_INSTRUCTIONS = {
    "en": "Write narration, title, and pinned_comment in gripping, fast-paced conversational English.",
    "te": "Write narration, title, and pinned_comment in gripping, punchy spoken Telugu (తెలుగు script, like GT Explains / top Telugu Shorts).",
    "hi": "Write narration, title, and pinned_comment in gripping, punchy spoken Hindi (हिन्दी Devanagari script, like top Hindi story Shorts).",
}


def _write_live(payload: dict):
    os.makedirs(os.path.dirname(LIVE_MONITOR_FILE), exist_ok=True)
    current = {}
    if os.path.exists(LIVE_MONITOR_FILE):
        try:
            with open(LIVE_MONITOR_FILE, "r", encoding="utf-8") as f:
                current = json.load(f)
        except Exception:
            pass
    current.update(payload)
    current["updated_at"] = time.time()
    with open(LIVE_MONITOR_FILE, "w", encoding="utf-8") as f:
        json.dump(current, f, indent=2)


def _call_ollama(prompt: str, model: str = OLLAMA_MODEL, unload: bool = True) -> str:
    payload = {
        "model": model,
        "prompt": prompt,
        "stream": False,
        "keep_alive": 0 if unload else "5m",
        "options": {"temperature": 0.75, "num_ctx": 8192},
    }
    req = urllib.request.Request(
        OLLAMA_URL,
        data=json.dumps(payload).encode("utf-8"),
        headers={"Content-Type": "application/json"},
        method="POST",
    )
    with urllib.request.urlopen(req, timeout=180) as resp:
        data = json.loads(resp.read().decode("utf-8"))
        text = data.get("response", "")
        return re.sub(r"<think>.*?</think>", "", text, flags=re.DOTALL).strip()


def _fetch_quick_yt_refs(topic: str, limit: int = 5) -> list:
    py_exe = os.path.join(ABHI_ROOT, ".venv", "Scripts", "python.exe")
    if not os.path.exists(py_exe):
        py_exe = sys.executable
    try:
        out = subprocess.check_output(
            [py_exe, "-m", "yt_dlp", f"ytsearch{limit}:{topic} shorts", "--dump-json", "--flat-playlist", "--no-warnings", "--skip-download"],
            text=True, timeout=25, stderr=subprocess.DEVNULL,
        )
        items = []
        for line in out.splitlines():
            if line.strip():
                d = json.loads(line)
                items.append((d.get("view_count") or 0, d.get("title", "")))
        items.sort(reverse=True)
        return [t for _, t in items if t][:limit]
    except Exception:
        return []


def _default_8_scenes() -> list:
    return [
        {"character": "Soldier.glb", "action": "Walk", "env_type": "cyber_city", "lighting_preset": "sci_fi", "shot_type": "dolly_in", "lens": "wide", "label_3d": "THE SHIFT", "start_pct": 0.0, "end_pct": 0.125},
        {"character": "Xbot.glb", "action": "agree", "partner_character": "RobotExpressive.glb", "partner_action": "Wave", "env_type": "news_studio", "lighting_preset": "sci_fi", "shot_type": "orbit_dolly", "lens": "standard", "label_3d": "WAKE UP", "start_pct": 0.125, "end_pct": 0.25},
        {"character": "RobotExpressive.glb", "action": "Yes", "env_type": "ai_lab", "lighting_preset": "warm_drama", "shot_type": "crane_up", "lens": "wide", "label_3d": "REALITY CHECK", "start_pct": 0.25, "end_pct": 0.375},
        {"character": "CesiumMan.glb", "action": "walk", "env_type": "cyber_city", "lighting_preset": "sci_fi", "shot_type": "orbit_dolly", "lens": "wide", "label_3d": "NO EXCUSES", "start_pct": 0.375, "end_pct": 0.50},
        {"character": "Xbot.glb", "action": "run", "env_type": "ai_lab", "lighting_preset": "sci_fi", "shot_type": "dolly_in", "lens": "standard", "label_3d": "MOVE FAST", "start_pct": 0.50, "end_pct": 0.625},
        {"character": "Soldier.glb", "action": "Run", "partner_character": "RobotExpressive.glb", "partner_action": "Running", "env_type": "cyber_city", "lighting_preset": "warm_drama", "shot_type": "crane_up", "lens": "wide", "label_3d": "TAKE CONTROL", "start_pct": 0.625, "end_pct": 0.75},
        {"character": "RobotExpressive.glb", "action": "Wave", "partner_character": "Xbot.glb", "partner_action": "idle", "env_type": "news_studio", "lighting_preset": "sci_fi", "shot_type": "orbit_dolly", "lens": "standard", "label_3d": "YOUR TURN", "start_pct": 0.75, "end_pct": 0.875},
        {"character": "RobotExpressive.glb", "action": "ThumbsUp", "env_type": "news_studio", "lighting_preset": "warm_drama", "shot_type": "dolly_in", "lens": "standard", "label_3d": "SUBSCRIBE NOW", "start_pct": 0.875, "end_pct": 1.0},
    ]


def generate_director_plan(topic: str, shorts: bool = True, lang: str = "en", model: str = OLLAMA_MODEL, references: list = None) -> dict:
    """Generate gripping story-driven script (not boring listicle) + 8 fast-cut scenes + mood BGM."""
    refs = references or _fetch_quick_yt_refs(topic)
    ref_block = "\nTop viral titles to match energy:\n" + "\n".join(f"- {r}" for r in refs) if refs else ""

    duration_hint = "45-55 seconds (115-135 spoken words, MUST be over 40 seconds)" if shorts else "90-120 seconds (220-260 words)"
    lang_note = LANG_INSTRUCTIONS.get(lang, LANG_INSTRUCTIONS["en"])

    prompt = f"""You are a viral Telugu/Hindi/English Short-Film & Reels Director (like GT Explains & top 3D storytellers).
Write a GRIPPING, STORY-DRIVEN, HIGH-RETENTION {"Short" if shorts else "video"} about: "{topic}"{ref_block}
DO NOT write a boring generic listicle. Use a real story arc: Shocking Hook (0-3s) -> Conflict/Problem -> Turning Point -> Epic Payoff + CTA.

LANGUAGE REQUIREMENT: {lang_note}

Return ONLY valid JSON (no markdown) with this exact structure:
{{
  "title": "Catchy SEO title under 55 chars",
  "hook": "0-3 second scroll-stopping hook",
  "mood": "choose one of: mass_action, emotional_drama, thriller_suspense",
  "narration": "Pure spoken story script, {duration_hint}. Short dramatic sentences. No markdown, no labels.",
  "description": "2-sentence keyword-rich description + 3 hashtags",
  "tags": ["tag1", "tag2", "tag3", "tag4", "tag5"],
  "pinned_comment": "Engaging question for viewers",
  "scenes": [
    {{"character": "Soldier.glb", "action": "Walk", "env_type": "cyber_city", "lighting_preset": "sci_fi", "shot_type": "dolly_in", "lens": "wide", "label_3d": "<2-word hook>", "start_pct": 0.0, "end_pct": 0.125}},
    {{"character": "Xbot.glb", "action": "agree", "partner_character": "RobotExpressive.glb", "partner_action": "Wave", "env_type": "news_studio", "lighting_preset": "sci_fi", "shot_type": "orbit_dolly", "lens": "standard", "label_3d": "<2-word beat>", "start_pct": 0.125, "end_pct": 0.25}},
    {{"character": "RobotExpressive.glb", "action": "Yes", "env_type": "ai_lab", "lighting_preset": "warm_drama", "shot_type": "crane_up", "lens": "wide", "label_3d": "<2-word beat>", "start_pct": 0.25, "end_pct": 0.375}},
    {{"character": "CesiumMan.glb", "action": "walk", "env_type": "cyber_city", "lighting_preset": "sci_fi", "shot_type": "orbit_dolly", "lens": "wide", "label_3d": "<2-word beat>", "start_pct": 0.375, "end_pct": 0.50}},
    {{"character": "Xbot.glb", "action": "run", "env_type": "ai_lab", "lighting_preset": "sci_fi", "shot_type": "dolly_in", "lens": "standard", "label_3d": "<2-word beat>", "start_pct": 0.50, "end_pct": 0.625}},
    {{"character": "Soldier.glb", "action": "Run", "partner_character": "RobotExpressive.glb", "partner_action": "Running", "env_type": "cyber_city", "lighting_preset": "warm_drama", "shot_type": "crane_up", "lens": "wide", "label_3d": "<2-word beat>", "start_pct": 0.625, "end_pct": 0.75}},
    {{"character": "RobotExpressive.glb", "action": "Wave", "partner_character": "Xbot.glb", "partner_action": "idle", "env_type": "news_studio", "lighting_preset": "sci_fi", "shot_type": "orbit_dolly", "lens": "standard", "label_3d": "<2-word beat>", "start_pct": 0.75, "end_pct": 0.875}},
    {{"character": "RobotExpressive.glb", "action": "ThumbsUp", "env_type": "news_studio", "lighting_preset": "warm_drama", "shot_type": "dolly_in", "lens": "standard", "label_3d": "SUBSCRIBE NOW", "start_pct": 0.875, "end_pct": 1.0}}
  ]
}}
Rules:
- Characters ONLY: Xbot.glb, Soldier.glb, RobotExpressive.glb, CesiumMan.glb
- Actions ONLY: idle, walk, run, agree, Wave, Yes, ThumbsUp, Running
- Replace every <...> in label_3d with real topic-specific English uppercase words (2 words max)."""

    raw = _call_ollama(prompt, model=model, unload=False)
    m = re.search(r"\{.*\}", raw, flags=re.DOTALL)
    if not m:
        raise RuntimeError(f"Ollama did not return JSON: {raw[:300]}")
    plan = json.loads(m.group(0))

    words = len((plan.get("narration") or "").split())
    if shorts and words < 105:
        expand_prompt = (
            f"Expand this spoken story narration to 120-135 words so it lasts 45-50 seconds. "
            f"{lang_note} Return ONLY pure spoken sentences (no markdown, no labels):\n\n{plan.get('narration', '')}"
        )
        plan["narration"] = _call_ollama(expand_prompt, model=model, unload=True)
    else:
        try:
            _call_ollama("ok", model=model, unload=True)
        except Exception:
            pass

    nar = plan.get("narration") or ""
    nar = re.sub(r"\*\*|__|`|#", "", nar)
    nar = re.sub(r"\b(pinned_comment|narration|title|hook|description|mood)\s*:\s*", "", nar, flags=re.IGNORECASE)
    plan["narration"] = re.sub(r"\s+", " ", nar).strip()

    # Lint & score hook + title/thumbnail pairing using youtube-agent-skill
    if yt_hookscore and plan.get("hook"):
        try:
            _, total_hs, formula_name, _ = yt_hookscore.score(plan["hook"])
            plan["hook_score"] = total_hs
            plan["hook_formula"] = formula_name
        except Exception:
            pass
    if yt_title_lint and plan.get("title"):
        try:
            thumb_txt = (plan.get("scenes") or [{}])[0].get("label_3d", "")
            tl = yt_title_lint.check(plan["title"], thumb=thumb_txt or None)
            plan["title_lint_score"] = tl.get("score", 0)
            plan["title_lint_issues"] = [i[1] for i in tl.get("issues", [])]
        except Exception:
            pass

    if not isinstance(plan.get("scenes"), list) or len(plan["scenes"]) < 6:
        plan["scenes"] = _default_8_scenes()
    return plan


def overlay_ctr_text_on_thumbnail(thumb_path: str, label_text: str):
    """Add bold high-contrast YouTube CTR text onto the Cycles OptiX thumbnail."""
    if not label_text or not os.path.exists(thumb_path):
        return
    try:
        from PIL import Image, ImageDraw, ImageFont
        img = Image.open(thumb_path).convert("RGBA")
        draw = ImageDraw.Draw(img)
        font_path = r"C:\Windows\Fonts\segoeuib.ttf"
        font = ImageFont.truetype(font_path, 76) if os.path.exists(font_path) else ImageFont.load_default()
        txt = label_text.upper()[:22]
        bbox = draw.textbbox((0, 0), txt, font=font)
        tw, th = bbox[2] - bbox[0], bbox[3] - bbox[1]
        x = (img.width - tw) // 2
        y = img.height - th - 54
        # Gold pill background + bold dark/white text
        draw.rounded_rectangle((x - 28, y - 16, x + tw + 28, y + th + 20), radius=18, fill=(245, 158, 11, 240))
        draw.text((x, y), txt, fill=(15, 23, 42, 255), font=font)
        img.convert("RGB").save(thumb_path)
    except Exception:
        pass


def run_studio_job(topic: str, shorts: bool = True, lang: str = "en", model: str = OLLAMA_MODEL, references: list = None) -> dict:
    ts = int(time.time())
    slug = re.sub(r"[^a-zA-Z0-9]+", "_", topic.lower()).strip("_")[:28] or "video"
    job_dir = os.path.join(ABHI_ROOT, "media", "videos", f"job_{ts}_{lang}_{slug}")
    os.makedirs(job_dir, exist_ok=True)

    _write_live({"status": "running", "topic": topic, "lang": lang, "stage": "1/4 AI Story Director", "current_frame": 0, "total_frames": 0, "render_pct": 0, "job_dir": job_dir})

    plan = generate_director_plan(topic, shorts=shorts, lang=lang, model=model, references=references)
    with open(os.path.join(job_dir, "director_plan.json"), "w", encoding="utf-8") as f:
        json.dump(plan, f, indent=2, ensure_ascii=False)

    mood = plan.get("mood", "mass_action")
    _write_live({"stage": f"2/4 Voice ({lang.upper()}) + {mood} BGM"})
    narration = plan.get("narration") or f"{plan.get('hook', '')} {topic}"
    raw_vox = os.path.join(job_dir, "voice_raw.mp3")
    mixed_audio = os.path.join(job_dir, "voiceover_bgm.mp3")
    srt_path = os.path.join(job_dir, "captions.srt")
    generate_expressive_voice(narration, raw_vox, srt_path, lang=lang)
    duration_sec = mix_voice_with_cinematic_bgm(raw_vox, mixed_audio, mood=mood)

    fps = 24
    total_frames = max(72, int(math.ceil(duration_sec * fps)))
    _write_live({"stage": "3/4 Blender 8-Scene Fast-Cut Render", "total_frames": total_frames})

    spec_path = os.path.join(job_dir, "shot_spec.json")
    spec = {"width": 1080 if shorts else 1920, "height": 1920 if shorts else 1080, "fps": fps, "frames": total_frames, "samples": 8, "scenes": plan["scenes"]}
    with open(spec_path, "w", encoding="utf-8") as f:
        json.dump(spec, f, indent=2)

    raw_video = os.path.join(job_dir, "raw_3d.mp4")
    thumb_path = os.path.join(job_dir, "thumbnail.png")
    blender_cmd = [BLENDER_EXE, "--background", "--python", RENDER_SCRIPT, "--", "--spec", spec_path, "--out", raw_video, "--thumbnail", thumb_path, "--live-file", LIVE_MONITOR_FILE]
    if shorts:
        blender_cmd.append("--shorts")
    subprocess.run(blender_cmd, check=True)

    # Add high-CTR bold pill text onto Cycles OptiX thumbnail
    thumb_label = (plan.get("scenes") or [{}])[0].get("label_3d", "")
    overlay_ctr_text_on_thumbnail(thumb_path, thumb_label)

    _write_live({"stage": "4/4 FFmpeg NVENC + 1-2 Word Pop Captions", "render_pct": 98})
    final_mp4 = os.path.join(job_dir, "final_youtube.mp4")
    frames_pattern = os.path.join(job_dir, "_frames", "frame_%04d.png")
    srt_escaped = srt_path.replace("\\", "/").replace(":", "\\:")
    vf = (
        f"subtitles='{srt_escaped}':force_style='FontName=Segoe UI,Bold=1,FontSize=22,"
        "PrimaryColour=&H00FFFFFF,OutlineColour=&H00000000,BorderStyle=1,Outline=3,Shadow=1,Alignment=2,MarginV=85'"
    )
    ffmpeg_cmd = [
        "ffmpeg", "-y", "-framerate", str(fps), "-i", frames_pattern, "-i", mixed_audio,
        "-vf", vf, "-c:v", "h264_nvenc", "-preset", "p4", "-cq", "19", "-pix_fmt", "yuv420p",
        "-c:a", "aac", "-b:a", "192k", "-shortest", final_mp4,
    ]
    subprocess.run(ffmpeg_cmd, check=True)
    shutil.rmtree(os.path.join(job_dir, "_frames"), ignore_errors=True)

    manifest = {
        "job_dir": job_dir, "video_path": final_mp4, "thumbnail_path": thumb_path,
        "audio_path": mixed_audio, "srt_path": srt_path, "lang": lang, "mood": mood,
        "duration_sec": round(duration_sec, 2), "title": plan.get("title", topic[:55]),
        "description": plan.get("description", topic), "tags": plan.get("tags", []),
        "pinned_comment": plan.get("pinned_comment", ""),
    }
    with open(os.path.join(job_dir, "manifest.json"), "w", encoding="utf-8") as f:
        json.dump(manifest, f, indent=2, ensure_ascii=False)

    _write_live({"status": "completed", "stage": "Completed", "render_pct": 100, "video_path": final_mp4, "thumbnail_path": thumb_path})
    return manifest


if __name__ == "__main__":
    parser = argparse.ArgumentParser()
    parser.add_argument("--topic", required=True)
    parser.add_argument("--shorts", action="store_true")
    parser.add_argument("--lang", default="en", choices=["en", "te", "hi"])
    parser.add_argument("--model", default=OLLAMA_MODEL)
    parser.add_argument("--refs", default=None)
    args = parser.parse_args()
    refs = json.loads(args.refs) if args.refs else None
    res = run_studio_job(args.topic, shorts=args.shorts, lang=args.lang, model=args.model, references=refs)
    print("STUDIO_JOB_DONE:", json.dumps(res, indent=2, ensure_ascii=False))
