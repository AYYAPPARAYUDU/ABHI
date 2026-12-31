"""Mode 1: Motion-Graphics Reel Engine (matches @kshetra_kathalu_ screenshot style).

Features:
  - Dark maroon/gold (or obsidian/cyan) radial grid backdrop
  - Animated macOS-style UI cards (typing command, progress bar, feature cards)
  - Audio-amplitude lip-synced illustrated presenter (blinking + mouth movement + waving hand)
  - Gold-pill active word highlight captions synced to edge-tts word timestamps
  - GPU h264_nvenc encoding (~25s total render for a 45s 1080x1920 30fps Short!)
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
import numpy as np
from PIL import Image, ImageDraw, ImageFont

ABHI_ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
BLENDER_ENGINE_DIR = os.path.join(ABHI_ROOT, "blender_engine")
if BLENDER_ENGINE_DIR not in sys.path:
    sys.path.insert(0, BLENDER_ENGINE_DIR)

from audio_studio import ensure_ffmpeg_on_path, get_duration, mix_voice_with_cinematic_bgm

ensure_ffmpeg_on_path()
ABHI_VENV_PYTHON = os.path.join(ABHI_ROOT, ".venv", "Scripts", "python.exe")

FONT_BOLD = r"C:\Windows\Fonts\segoeuib.ttf"
FONT_REG = r"C:\Windows\Fonts\segoeui.ttf"
FONT_MONO = r"C:\Windows\Fonts\consolab.ttf"


def _font(path, size):
    return ImageFont.truetype(path, size) if os.path.exists(path) else ImageFont.load_default()


def generate_word_timings(narration: str, out_mp3: str, lang: str = "en") -> list:
    """Generate voiceover MP3 and exact word-level timings [(word, start_s, end_s), ...]."""
    from audio_studio import LANGUAGE_VOICES
    cfg = LANGUAGE_VOICES.get(lang, LANGUAGE_VOICES["en"])
    srt_tmp = out_mp3.replace(".mp3", ".raw.srt")
    subprocess.run(
        [
            ABHI_VENV_PYTHON, "-m", "edge_tts",
            "--voice", cfg["voice"],
            "--rate", cfg["rate"],
            "--text", narration,
            "--write-media", out_mp3,
            "--write-subtitles", srt_tmp,
        ],
        check=True,
    )
    # Parse SRT blocks into word-level timings
    with open(srt_tmp, "r", encoding="utf-8") as f:
        raw = f.read()

    def _p(ts):
        h, m, rest = ts.strip().split(":")
        s, ms = rest.replace(",", ".").split(".")
        return int(h) * 3600 + int(m) * 60 + int(s) + int(ms) / 1000.0

    timings = []
    for b in re.split(r"\n\s*\n", raw.strip()):
        lines = b.splitlines()
        if len(lines) >= 3 and "-->" in lines[1]:
            t0, t1 = [_p(x) for x in lines[1].split("-->")]
            words = " ".join(lines[2:]).strip().split()
            if not words:
                continue
            span = max(0.15, t1 - t0)
            total_c = max(1, sum(len(w) for w in words))
            cur = t0
            for w in words:
                dur = span * (len(w) / total_c)
                timings.append((w, cur, min(t1, cur + dur)))
                cur += dur
    return timings


def compute_audio_envelope(audio_path: str, fps: int, total_frames: int) -> list:
    """Compute normalized per-frame speech amplitude [0..1] for lip-sync."""
    raw_pcm = audio_path + ".pcm"
    subprocess.run(
        ["ffmpeg", "-y", "-i", audio_path, "-ac", "1", "-ar", "8000", "-f", "s16le", raw_pcm],
        check=True, stdout=subprocess.DEVNULL, stderr=subprocess.DEVNULL,
    )
    samples = np.fromfile(raw_pcm, dtype=np.int16).astype(np.float32) / 32768.0
    try:
        os.remove(raw_pcm)
    except Exception:
        pass
    spf = max(1, int(8000 / fps))
    env = []
    for f in range(total_frames):
        chunk = samples[f * spf : (f + 1) * spf]
        rms = float(np.sqrt(np.mean(chunk ** 2))) if len(chunk) else 0.0
        env.append(min(1.0, rms * 5.5))
    return env


def draw_backdrop(W=1080, H=1920):
    """Create dark maroon-gold radial grid background matching reference screenshot."""
    img = Image.new("RGB", (W, H), (22, 8, 12))
    draw = ImageDraw.Draw(img)
    # Subtle grid
    for x in range(0, W, 72):
        draw.line([(x, 0), (x, H)], fill=(38, 16, 22), width=1)
    for y in range(0, H, 72):
        draw.line([(0, y), (W, y)], fill=(38, 16, 22), width=1)
    # Subtle concentric radar rings
    cx, cy = W // 2, 680
    for r in (220, 360, 500, 650):
        draw.ellipse((cx - r, cy - r, cx + r, cy + r), outline=(58, 28, 24), width=2)
    return img


def draw_presenter(draw, cx, base_y, mouth_open: float, blink: bool, wave_phase: float):
    """Draw clean stylized presenter with lip-sync mouth, blinking eyes & waving hand."""
    # Torso (white/cream kurta/jacket + gold sash)
    draw.rounded_rectangle((cx - 145, base_y - 240, cx + 145, base_y + 40), radius=65, fill=(242, 238, 232))
    draw.polygon([(cx - 125, base_y - 235), (cx - 45, base_y - 235), (cx - 95, base_y + 40), (cx - 150, base_y + 40)], fill=(235, 148, 36))
    draw.rounded_rectangle((cx - 42, base_y - 260, cx + 42, base_y - 220), radius=14, fill=(212, 165, 65))
    # Neck
    draw.rectangle((cx - 32, base_y - 310, cx + 32, base_y - 235), fill=(212, 158, 118))
    # Head
    hx, hy = cx, base_y - 395
    draw.ellipse((hx - 88, hy - 108, hx + 88, hy + 108), fill=(224, 170, 130))
    # Hair & Beard
    draw.chord((hx - 92, hy - 118, hx + 92, hy - 10), start=180, end=360, fill=(38, 24, 18))
    draw.arc((hx - 84, hy - 30, hx + 84, hy + 108), start=15, end=165, fill=(38, 24, 18), width=14)
    # Tilak / accent
    draw.rounded_rectangle((hx - 4, hy - 68, hx + 4, hy - 42), radius=3, fill=(220, 60, 40))
    # Eyes
    for ex in (hx - 34, hx + 34):
        if blink:
            draw.line([(ex - 14, hy - 14), (ex + 14, hy - 14)], fill=(30, 20, 15), width=4)
        else:
            draw.ellipse((ex - 14, hy - 22, ex + 14, hy - 4), fill=(255, 255, 255))
            draw.ellipse((ex - 7, hy - 19, ex + 7, hy - 7), fill=(25, 18, 15))
    # Lip-synced mouth
    mh = int(4 + mouth_open * 22)
    draw.ellipse((hx - 18, hy + 42 - mh // 2, hx + 18, hy + 42 + mh), fill=(95, 28, 28), outline=(45, 18, 15), width=3)
    # Animated waving hand on right
    wx = cx + 175 + int(16 * math.sin(wave_phase))
    wy = base_y - 160 + int(12 * math.cos(wave_phase))
    draw.line([(cx + 125, base_y - 170), (wx, wy + 25)], fill=(242, 238, 232), width=34)
    draw.ellipse((wx - 28, wy - 32, wx + 28, wy + 28), fill=(224, 170, 130))


def render_motion_reel(topic: str, cards: list, word_timings: list, audio_path: str, out_mp4: str, brand: str = "@BLAST.5"):
    """Render 1080x1920 30fps motion-graphics Short with GPU NVENC."""
    W, H, fps = 1080, 1920, 30
    dur = get_duration(audio_path)
    total_frames = max(60, int(math.ceil(dur * fps)))

    env = compute_audio_envelope(audio_path, fps, total_frames)
    bg_base = draw_backdrop(W, H)

    f_top = _font(FONT_MONO, 30)
    f_pill = _font(FONT_BOLD, 34)
    f_card_h = _font(FONT_BOLD, 42)
    f_card_b = _font(FONT_MONO, 30)
    f_cap = _font(FONT_BOLD, 58)

    frames_dir = os.path.join(os.path.dirname(out_mp4), "_mg_frames")
    os.makedirs(frames_dir, exist_ok=True)

    num_cards = max(1, len(cards))
    for f_idx in range(total_frames):
        t = f_idx / fps
        frame = bg_base.copy()
        draw = ImageDraw.Draw(frame)

        # Top HUD bar
        draw.text((48, 56), f"// {f_idx // 30 + 1:02d}  ·  AI STUDIO", fill=(245, 185, 75), font=f_top)
        draw.text((W - 260, 56), brand, fill=(180, 145, 120), font=f_top)

        # Active card based on timestamp
        c_idx = min(num_cards - 1, int((t / max(0.1, dur)) * num_cards))
        card = cards[c_idx]
        c_local_t = (t - (c_idx * dur / num_cards)) / max(0.1, dur / num_cards)

        # Gold top badge pill
        badge = card.get("badge", "1 link · zero tokens")
        bw = draw.textbbox((0, 0), badge, font=f_pill)[2] + 56
        draw.rounded_rectangle(((W - bw) // 2, 195, (W + bw) // 2, 260), radius=30, fill=(225, 165, 55))
        draw.text(((W - bw) // 2 + 28, 206), badge, fill=(22, 10, 8), font=f_pill)

        # Animated macOS-style UI window card
        cx1, cy1, cx2, cy2 = 75, 290, W - 75, 860
        draw.rounded_rectangle((cx1, cy1, cx2, cy2), radius=26, fill=(28, 12, 12), outline=(215, 155, 55), width=3)
        for idx_d, col in enumerate([(239, 68, 68), (245, 158, 11), (34, 197, 94)]):
            draw.ellipse((cx1 + 28 + idx_d * 30, cy1 + 24, cx1 + 46 + idx_d * 30, cy1 + 42), fill=col)
        draw.text((cx1 + 135, cy1 + 16), card.get("window_title", "ABHI 3D Studio"), fill=(195, 165, 130), font=f_top)

        # Card headline & typewriter command box
        head_txt = card.get("headline", topic[:34])
        hw = draw.textbbox((0, 0), head_txt, font=f_card_h)[2]
        draw.text(((W - hw) // 2, cy1 + 120), head_txt, fill=(248, 240, 230), font=f_card_h)

        cmd_txt = card.get("code_line", "github.com/Jakeschincariol/youtube-agent-skill")
        typed_len = max(1, int(min(1.0, c_local_t * 1.8) * len(cmd_txt)))
        draw.rounded_rectangle((cx1 + 44, cy1 + 215, cx2 - 44, cy1 + 315), radius=16, fill=(42, 18, 18), outline=(145, 95, 45), width=2)
        draw.text((cx1 + 68, cy1 + 245), cmd_txt[:typed_len], fill=(245, 195, 95), font=f_card_b)

        # Animated Gold Progress Bar
        prog = min(1.0, c_local_t * 1.25)
        draw.text((cx1 + 48, cy1 + 365), card.get("status_line", "Processing..."), fill=(220, 200, 185), font=f_card_b)
        draw.rounded_rectangle((cx1 + 48, cy1 + 420, cx2 - 48, cy1 + 442), radius=11, fill=(58, 28, 24))
        bar_w = max(24, int((cx2 - cx1 - 96) * prog))
        draw.rounded_rectangle((cx1 + 48, cy1 + 420, cx1 + 48 + bar_w, cy1 + 442), radius=11, fill=(235, 175, 55))

        # Gold-Pill Highlighted Captions (2-word pairs with active word inside gold pill)
        active_idx = 0
        for wi, (_, s_t, e_t) in enumerate(word_timings):
            if s_t <= t <= e_t or t >= s_t:
                active_idx = wi
        pair_start = (active_idx // 2) * 2
        pair = word_timings[pair_start : pair_start + 2]
        if pair:
            total_w = 0
            parts = []
            for p_i, (w_txt, _, _) in enumerate(pair):
                bb = draw.textbbox((0, 0), w_txt, font=f_cap)
                pw = bb[2] - bb[0]
                parts.append((w_txt, pw, (pair_start + p_i) == active_idx))
                total_w += pw + 46
            px = (W - total_w) // 2
            py = 1040
            for w_txt, pw, is_act in parts:
                if is_act:
                    draw.rounded_rectangle((px - 16, py - 10, px + pw + 16, py + 76), radius=16, fill=(230, 175, 60))
                    draw.text((px, py), w_txt, fill=(18, 10, 8), font=f_cap)
                else:
                    draw.text((px, py), w_txt, fill=(248, 245, 240), font=f_cap)
                px += pw + 46

        # Lip-synced Presenter at bottom
        blink = (f_idx % 95) in (0, 1, 2)
        draw_presenter(draw, W // 2, H - 95, mouth_open=env[f_idx], blink=blink, wave_phase=t * 4.5)

        frame.save(os.path.join(frames_dir, f"frame_{f_idx+1:04d}.png"), compress_level=1)

    subprocess.run(
        [
            "ffmpeg", "-y", "-framerate", str(fps),
            "-i", os.path.join(frames_dir, "frame_%04d.png"),
            "-i", audio_path,
            "-c:v", "h264_nvenc", "-preset", "p4", "-cq", "19", "-pix_fmt", "yuv420p",
            "-c:a", "aac", "-b:a", "192k", "-shortest", out_mp4,
        ],
        check=True,
    )
    shutil.rmtree(frames_dir, ignore_errors=True)
