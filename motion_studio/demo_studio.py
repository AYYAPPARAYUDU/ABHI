"""Unified Demo-Grade Video Studio v2 (All Genres + Telugu/Hindi/English + Live Monitor).

Styles:
  - story  : Local SDXL-Turbo scene-by-scene AI visuals + Ken Burns motion + 1-2 word captions
  - motion : Dark maroon/gold Motion-Graphics UI cards + lip-synced presenter + gold pill captions
  - blender: Multi-character 3D Blender EEVEE Next + Cycles OptiX thumbnail

Genres: comedy, story, horror, mythology, motivation, finance, tech
"""
import argparse
import json
import os
import re
import sys
import time
import urllib.request

STUDIO_DIR = os.path.dirname(os.path.abspath(__file__))
ABHI_ROOT = os.path.dirname(STUDIO_DIR)
BLENDER_ENGINE_DIR = os.path.join(ABHI_ROOT, "blender_engine")
for p in (STUDIO_DIR, BLENDER_ENGINE_DIR):
    if p not in sys.path:
        sys.path.insert(0, p)

from audio_studio import generate_expressive_voice, get_duration, mix_voice_with_cinematic_bgm
from motion_reel import generate_word_timings, render_motion_reel
from story_reel import generate_scene_images, render_story_reel, unload_sdxl

OLLAMA_URL = os.getenv("OLLAMA_API_PATH", "http://localhost:11434/api/generate")
OLLAMA_MODEL = os.getenv("ABHI_STUDIO_MODEL", "qwen3:8b")
LIVE_MONITOR_FILE = os.path.join(ABHI_ROOT, "media", "videos", "live_monitor.json")

LANG_NOTES = {
    "en": "Write narration and title in punchy, expressive conversational English.",
    "te": "Write narration and title in natural spoken Telugu (తెలుగు script, like GT Explains / top Telugu story Reels).",
    "hi": "Write narration and title in natural spoken Hindi (हिन्दी Devanagari script, engaging storyteller style).",
}

GENRE_VISUAL_STYLES = {
    "comedy": "Pixar 3D cartoon animation style, funny expressive character faces, bright colorful real-world setting, exaggerated comedy pose, crisp 8k",
    "horror": "dark moody cinematic 3D horror film still, volumetric mist, eerie moonlight shadows, realistic environment, dramatic rim lighting, 8k",
    "story": "cel-shaded anime cinema style like Studio Ghibli and modern 2D film, golden hour sunlight, rich real-world streets and characters, 8k",
    "mythology": "epic Indian mythological cinematic 3D art, glowing golden temple architecture, divine volumetric light rays, dramatic atmosphere, 8k",
    "motivation": "anime action cinema style, dramatic low-angle hero framing, intense energy, sunset sky, crisp detailed characters, 8k",
    "finance": "sleek modern 3D editorial illustration, realistic luxury city and office setting, warm golden & emerald lighting, 8k",
    "tech": "cinematic sci-fi 3D film still, futuristic glowing interfaces, realistic human characters, neon cyan and amber lighting, 8k",
}

GENRE_MOOD_BGM = {
    "comedy": "mass_action",
    "motivation": "mass_action",
    "tech": "mass_action",
    "story": "emotional_drama",
    "mythology": "emotional_drama",
    "finance": "emotional_drama",
    "horror": "thriller_suspense",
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


def _ollama(prompt: str, model: str = OLLAMA_MODEL, unload: bool = True) -> str:
    payload = {
        "model": model,
        "prompt": prompt,
        "stream": False,
        "keep_alive": 0 if unload else "5m",
        "options": {"temperature": 0.78, "num_ctx": 8192},
    }
    req = urllib.request.Request(
        OLLAMA_URL,
        data=json.dumps(payload).encode("utf-8"),
        headers={"Content-Type": "application/json"},
        method="POST",
    )
    with urllib.request.urlopen(req, timeout=180) as resp:
        data = json.loads(resp.read().decode("utf-8"))
        return re.sub(r"<think>.*?</think>", "", data.get("response", ""), flags=re.DOTALL).strip()


def run_demo_studio(
    topic: str,
    style: str = "story",
    lang: str = "en",
    genre: str = "story",
    model: str = OLLAMA_MODEL,
) -> dict:
    ts = int(time.time())
    slug = re.sub(r"[^a-zA-Z0-9]+", "_", topic.lower()).strip("_")[:26] or "reel"
    job_dir = os.path.join(ABHI_ROOT, "media", "videos", f"demo_{style}_{genre}_{ts}_{lang}_{slug}")
    os.makedirs(job_dir, exist_ok=True)

    _write_live({
        "status": "running",
        "topic": topic,
        "lang": lang,
        "style": style,
        "genre": genre,
        "stage": f"1/4 Writing {genre.upper()} Script ({lang.upper()})",
        "current_frame": 0,
        "total_frames": 10,
        "render_pct": 10,
        "job_dir": job_dir,
    })

    lang_note = LANG_NOTES.get(lang, LANG_NOTES["en"])
    mood = GENRE_MOOD_BGM.get(genre, "emotional_drama")

    if style == "motion":
        prompt = f"""You are a viral {genre} Reels creator (like @kshetra_kathalu_).
Create a 42-50 second (110-130 words) {genre} Reel script about: "{topic}".
{lang_note}
Return ONLY valid JSON:
{{
  "title": "Short catchy title under 50 chars",
  "narration": "Pure spoken script (110-130 words). Punchy, funny/dramatic, zero markdown.",
  "cards": [
    {{"badge": "Part 1 · Hook", "window_title": "{genre.title()} Studio", "headline": "Wait For The Twist", "code_line": "{topic[:42]}", "status_line": "Loading story..."}},
    {{"badge": "Part 2 · Setup", "window_title": "Scene 2", "headline": "What Happened Next", "code_line": "Real-time AI + Motion", "status_line": "Building tension..."}},
    {{"badge": "Part 3 · Climax", "window_title": "Scene 3", "headline": "Unbelievable Ending", "code_line": "Zero boring filler", "status_line": "Rendering climax..."}},
    {{"badge": "Follow For More", "window_title": "BLAST AI", "headline": "Subscribe Now", "code_line": "New {genre} Reel Daily", "status_line": "Ready to Publish!"}}
  ]
}}"""
        raw = _ollama(prompt, model=model, unload=True)
        plan = json.loads(re.search(r"\{.*\}", raw, flags=re.DOTALL).group(0))
        narration = re.sub(r"\*\*|__|`|#", "", plan["narration"]).strip()

        _write_live({"stage": f"2/4 Voice ({lang.upper()}) + {mood} BGM", "render_pct": 35})
        raw_vox = os.path.join(job_dir, "voice_raw.mp3")
        mixed = os.path.join(job_dir, "voiceover_bgm.mp3")
        word_timings = generate_word_timings(narration, raw_vox, lang=lang)
        mix_voice_with_cinematic_bgm(raw_vox, mixed, mood=mood)

        _write_live({"stage": "3/4 Rendering Motion UI + Gold Captions", "render_pct": 70})
        out_mp4 = os.path.join(job_dir, "final_reel.mp4")
        render_motion_reel(topic, plan.get("cards", []), word_timings, mixed, out_mp4)
        thumb_path = ""
    else:
        prompt = f"""You are a master {genre} short-film storyteller (like top viral Instagram Reels & YouTube Shorts).
Write a GRIPPING, ENTERTAINING 42-50 second (110-130 words) {genre} story about: "{topic}".
Use a real story arc: Instant Hook -> Funny/Shocking Conflict -> Escalation -> Twist/Payoff.
{lang_note}
Also write 10 vivid visual scene prompts (in English, 12-18 words each) describing the EXACT characters, facial expressions, environment, colors, and camera angle matching each spoken beat.
Return ONLY valid JSON:
{{
  "title": "Short catchy title under 50 chars",
  "narration": "Pure spoken story script (110-130 words). Zero markdown, no stage directions.",
  "scene_prompts": [
    "wide shot of bustling colorful Indian street market at sunset with expressive characters",
    "..."
  ]
}}"""
        raw = _ollama(prompt, model=model, unload=True)
        plan = json.loads(re.search(r"\{.*\}", raw, flags=re.DOTALL).group(0))
        narration = re.sub(r"\*\*|__|`|#", "", plan["narration"]).strip()

        _write_live({"stage": f"2/4 Voice ({lang.upper()}) + {mood} BGM", "render_pct": 25})
        raw_vox = os.path.join(job_dir, "voice_raw.mp3")
        mixed = os.path.join(job_dir, "voiceover_bgm.mp3")
        srt_path = os.path.join(job_dir, "captions.srt")
        generate_expressive_voice(narration, raw_vox, srt_path, lang=lang)
        mix_voice_with_cinematic_bgm(raw_vox, mixed, mood=mood)

        prompts = (plan.get("scene_prompts") or [])[:10]
        if not prompts:
            prompts = [f"dramatic {genre} scene about {topic}"] * 8

        style_prefix = GENRE_VISUAL_STYLES.get(genre, GENRE_VISUAL_STYLES["story"])
        _write_live({"stage": f"3/4 Generating {len(prompts)} AI Story Scenes (RTX 5050)", "total_frames": len(prompts), "render_pct": 45})
        imgs = generate_scene_images(prompts, os.path.join(job_dir, "scenes"), style_prefix=style_prefix)
        if imgs:
            preview_dst = os.path.join(ABHI_ROOT, "media", "videos", "latest_preview.png")
            try:
                import shutil
                shutil.copyfile(imgs[-1], preview_dst)
            except Exception:
                pass
        unload_sdxl()

        _write_live({"stage": "4/4 Ken Burns Motion + Captions + NVENC", "render_pct": 85})
        out_mp4 = os.path.join(job_dir, "final_reel.mp4")
        render_story_reel(imgs, mixed, srt_path, out_mp4)
        thumb_path = imgs[0] if imgs else ""

    dur = round(get_duration(out_mp4), 2)
    manifest = {
        "id": os.path.basename(job_dir),
        "job_dir": job_dir,
        "video_path": out_mp4,
        "thumbnail_path": thumb_path,
        "title": plan.get("title", topic),
        "narration": narration,
        "lang": lang,
        "style": style,
        "genre": genre,
        "mood": mood,
        "duration_sec": dur,
        "created_at": time.time(),
    }
    with open(os.path.join(job_dir, "manifest.json"), "w", encoding="utf-8") as f:
        json.dump(manifest, f, indent=2, ensure_ascii=False)

    _write_live({"status": "completed", "stage": "Completed", "render_pct": 100, "video_path": out_mp4, "thumbnail_path": thumb_path})
    return manifest


if __name__ == "__main__":
    ap = argparse.ArgumentParser()
    ap.add_argument("--topic", required=True)
    ap.add_argument("--style", default="story", choices=["motion", "story"])
    ap.add_argument("--lang", default="en", choices=["en", "te", "hi"])
    ap.add_argument("--genre", default="story")
    ap.add_argument("--model", default=OLLAMA_MODEL)
    args = ap.parse_args()
    res = run_demo_studio(args.topic, style=args.style, lang=args.lang, genre=args.genre, model=args.model)
    print("DEMO_STUDIO_DONE:", json.dumps(res, indent=2, ensure_ascii=False))
