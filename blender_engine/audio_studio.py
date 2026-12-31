"""Multi-Language (English, Telugu, Hindi) Voiceover + Real Mood BGM + 1-2 Word Viral Pop Captions."""
import os
import re
import shutil
import subprocess
import sys


def ensure_ffmpeg_on_path():
    if shutil.which("ffmpeg") and shutil.which("ffprobe"):
        return
    winget_dir = os.path.join(os.environ.get("LOCALAPPDATA", ""), "Microsoft", "WinGet", "Packages")
    if os.path.isdir(winget_dir):
        for root, _, files in os.walk(winget_dir):
            if "ffmpeg.exe" in files and "ffprobe.exe" in files:
                os.environ["PATH"] = root + os.pathsep + os.environ.get("PATH", "")
                return


ensure_ffmpeg_on_path()

ABHI_ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
ABHI_VENV_PYTHON = os.path.join(ABHI_ROOT, ".venv", "Scripts", "python.exe")
BGM_DIR = os.path.join(ABHI_ROOT, "media", "blender_assets", "bgm")

LANGUAGE_VOICES = {
    "en": {"voice": "en-US-GuyNeural", "rate": "+12%"},
    "te": {"voice": "te-IN-MohanNeural", "rate": "+8%"},
    "hi": {"voice": "hi-IN-MadhurNeural", "rate": "+10%"},
    "en_female": {"voice": "en-US-AriaNeural", "rate": "+12%"},
    "te_female": {"voice": "te-IN-ShrutiNeural", "rate": "+8%"},
    "hi_female": {"voice": "hi-IN-SwaraNeural", "rate": "+10%"},
}


def _parse_srt_time(ts: str) -> float:
    h, m, rest = ts.strip().split(":")
    s, ms = rest.replace(",", ".").split(".")
    return int(h) * 3600 + int(m) * 60 + int(s) + int(ms) / 1000.0


def _fmt_srt_time(sec: float) -> str:
    sec = max(0.0, sec)
    h = int(sec // 3600)
    m = int((sec % 3600) // 60)
    s = int(sec % 60)
    ms = int(round((sec - int(sec)) * 1000))
    if ms >= 1000:
        s += 1
        ms -= 1000
    return f"{h:02d}:{m:02d}:{s:02d},{ms:03d}"


def convert_srt_to_viral_pop(srt_path: str, words_per_pop: int = 2):
    """Split SRT blocks into punchy 1-2 word pop-up captions (like top Instagram Reels)."""
    if not os.path.exists(srt_path):
        return
    with open(srt_path, "r", encoding="utf-8") as f:
        raw = f.read()

    blocks = re.split(r"\n\s*\n", raw.strip())
    pop_blocks = []
    idx = 1
    for b in blocks:
        lines = b.splitlines()
        if len(lines) < 3 or "-->" not in lines[1]:
            continue
        t_start_s, t_end_s = lines[1].split("-->")
        t0, t1 = _parse_srt_time(t_start_s), _parse_srt_time(t_end_s)
        words = " ".join(lines[2:]).strip().split()
        if not words:
            continue
        chunks = [words[i : i + words_per_pop] for i in range(0, len(words), words_per_pop)]
        total_chars = max(1, sum(len(" ".join(c)) for c in chunks))
        cur_t = t0
        span = max(0.2, t1 - t0)
        for c in chunks:
            txt = " ".join(c)
            dur_c = span * (len(txt) / total_chars)
            nxt_t = min(t1, cur_t + max(0.18, dur_c))
            pop_blocks.append(f"{idx}\n{_fmt_srt_time(cur_t)} --> {_fmt_srt_time(nxt_t)}\n{txt}")
            cur_t = nxt_t
            idx += 1

    if pop_blocks:
        with open(srt_path, "w", encoding="utf-8") as f:
            f.write("\n\n".join(pop_blocks) + "\n")


def generate_expressive_voice(narration: str, out_voice_mp3: str, out_srt: str, lang: str = "en"):
    """Generate energetic neural voiceover + 1-2 word viral pop captions."""
    py_exe = ABHI_VENV_PYTHON if os.path.exists(ABHI_VENV_PYTHON) else sys.executable
    cfg = LANGUAGE_VOICES.get(lang, LANGUAGE_VOICES["en"])
    cmd = [
        py_exe, "-m", "edge_tts",
        "--voice", cfg["voice"],
        "--rate", cfg["rate"],
        "--text", narration,
        "--write-media", out_voice_mp3,
        "--write-subtitles", out_srt,
    ]
    subprocess.run(cmd, check=True)
    convert_srt_to_viral_pop(out_srt, words_per_pop=2)


def get_duration(media_path: str) -> float:
    out = subprocess.check_output(
        ["ffprobe", "-v", "error", "-show_entries", "format=duration", "-of", "default=noprint_wrappers=1:nokey=1", media_path],
        text=True,
    ).strip()
    return float(out)


def _pick_bgm_track(mood: str = "mass_action") -> str:
    """Return path to real Telugu/Hindi mood BGM track if downloaded."""
    cand = os.path.join(BGM_DIR, f"{mood}.mp3")
    if os.path.exists(cand) and os.path.getsize(cand) > 10000:
        return cand
    if os.path.isdir(BGM_DIR):
        for fn in os.listdir(BGM_DIR):
            if fn.endswith(".mp3"):
                return os.path.join(BGM_DIR, fn)
    return ""


def mix_voice_with_cinematic_bgm(voice_mp3: str, out_mixed_mp3: str, mood: str = "mass_action") -> float:
    """Mix voiceover with real Telugu/Hindi mood BGM (or synth fallback) ducked cleanly."""
    dur = get_duration(voice_mp3)
    fade_out_start = max(0.5, dur - 1.5)
    bgm_file = _pick_bgm_track(mood)

    if bgm_file:
        filter_complex = (
            f"[1:a]aloop=loop=-1:size=2e+09,atrim=0:{dur:.2f},volume=0.14,"
            f"afade=t=in:st=0:d=0.8,afade=t=out:st={fade_out_start:.2f}:d=1.5[bgm];"
            f"[0:a]acompressor=threshold=-16dB:ratio=3:attack=8:release=100,volume=1.15[vox];"
            f"[vox][bgm]amix=inputs=2:duration=first:dropout_transition=2[out]"
        )
        cmd = ["ffmpeg", "-y", "-i", voice_mp3, "-i", bgm_file, "-filter_complex", filter_complex, "-map", "[out]", "-c:a", "libmp3lame", "-b:a", "192k", out_mixed_mp3]
    else:
        bgm_expr = "0.35*sin(2*PI*73.42*t)+0.25*sin(2*PI*110.0*t)+0.20*sin(2*PI*174.61*t)"
        filter_complex = (
            f"aevalsrc='{bgm_expr}':d={dur:.2f}:s=44100[bgm];"
            f"[bgm]lowpass=f=420,volume=0.075,afade=t=in:st=0:d=1.0,afade=t=out:st={fade_out_start:.2f}:d=1.5[pad];"
            f"[0:a]acompressor=threshold=-18dB:ratio=3:attack=10:release=120[vox];"
            f"[vox][pad]amix=inputs=2:duration=first:dropout_transition=2[out]"
        )
        cmd = ["ffmpeg", "-y", "-i", voice_mp3, "-filter_complex", filter_complex, "-map", "[out]", "-c:a", "libmp3lame", "-b:a", "192k", out_mixed_mp3]

    subprocess.run(cmd, check=True, stdout=subprocess.DEVNULL, stderr=subprocess.DEVNULL)
    return dur
