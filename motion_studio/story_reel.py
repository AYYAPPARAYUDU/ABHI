"""Mode 2: Story-Matched Local AI Visual Engine (matches DgJXf-TObrL / DgFDj8dBv98 / DhF25QENA-Z).

Generates 1 custom scene image per spoken beat using local SDXL-Turbo on RTX 5050 (CUDA fp16),
animates each scene with smooth Ken Burns zoom/pan, mixes Telugu/Hindi mood BGM,
and burns 1-2 word bold viral pop captions. Zero paid API tokens.
"""
import math
import os
import shutil
import subprocess
import sys

ABHI_ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
BLENDER_ENGINE_DIR = os.path.join(ABHI_ROOT, "blender_engine")
if BLENDER_ENGINE_DIR not in sys.path:
    sys.path.insert(0, BLENDER_ENGINE_DIR)

from audio_studio import ensure_ffmpeg_on_path, get_duration

ensure_ffmpeg_on_path()

_SDXL_PIPE = None


def _get_sdxl_pipe():
    global _SDXL_PIPE
    if _SDXL_PIPE is not None:
        return _SDXL_PIPE
    import torch
    from diffusers import AutoPipelineForText2Image

    pipe = AutoPipelineForText2Image.from_pretrained(
        "stabilityai/sdxl-turbo",
        torch_dtype=torch.float16,
        variant="fp16",
    )
    pipe.to("cuda")
    try:
        pipe.enable_attention_slicing()
    except Exception:
        pass
    _SDXL_PIPE = pipe
    return _SDXL_PIPE


def generate_scene_images(scene_prompts: list, out_dir: str, style_prefix: str = "cinematic stylized 3D anime illustration, dramatic lighting, vibrant colors, crisp detail, 8k"):
    """Generate 1 vertical (576x1024 -> upscaled 1080x1920) image per beat on RTX 5050."""
    os.makedirs(out_dir, exist_ok=True)
    pipe = _get_sdxl_pipe()
    paths = []
    for idx, p in enumerate(scene_prompts):
        full_prompt = f"{style_prefix}, {p}"
        img = pipe(
            prompt=full_prompt,
            num_inference_steps=4,
            guidance_scale=0.0,
            width=576,
            height=1024,
        ).images[0]
        img_up = img.resize((1080, 1920))
        out_p = os.path.join(out_dir, f"scene_{idx+1:02d}.png")
        img_up.save(out_p)
        paths.append(out_p)
    return paths


def unload_sdxl():
    global _SDXL_PIPE
    if _SDXL_PIPE is not None:
        del _SDXL_PIPE
        _SDXL_PIPE = None
        try:
            import gc, torch
            gc.collect()
            torch.cuda.empty_cache()
        except Exception:
            pass


def render_story_reel(scene_images: list, audio_path: str, srt_path: str, out_mp4: str, fps: int = 30):
    """Animate scene images with alternating Ken Burns zoom-in / pan + viral captions + NVENC."""
    dur = get_duration(audio_path)
    n = max(1, len(scene_images))
    seg_dur = dur / n
    seg_frames = max(24, int(math.ceil(seg_dur * fps)))

    tmp_dir = os.path.join(os.path.dirname(out_mp4), "_story_segs")
    os.makedirs(tmp_dir, exist_ok=True)
    concat_list = os.path.join(tmp_dir, "concat.txt")
    seg_paths = []

    for i, img_p in enumerate(scene_images):
        seg_mp4 = os.path.join(tmp_dir, f"seg_{i+1:02d}.mp4")
        # Alternate smooth zoom-in and zoom-out / pan for dynamic movie motion
        if i % 2 == 0:
            zp = f"zoompan=z='min(zoom+0.0018,1.22)':d={seg_frames}:x='iw/2-(iw/zoom/2)':y='ih/2-(ih/zoom/2)':s=1080x1920:fps={fps}"
        else:
            zp = f"zoompan=z='if(lte(zoom,1.0),1.18,max(1.001,zoom-0.0015))':d={seg_frames}:x='iw/2-(iw/zoom/2)+on*0.4':y='ih/2-(ih/zoom/2)':s=1080x1920:fps={fps}"

        subprocess.run(
            [
                "ffmpeg", "-y", "-loop", "1", "-i", img_p,
                "-vf", zp, "-t", f"{seg_dur:.3f}",
                "-c:v", "h264_nvenc", "-preset", "p4", "-cq", "19", "-pix_fmt", "yuv420p",
                seg_mp4,
            ],
            check=True, stdout=subprocess.DEVNULL, stderr=subprocess.DEVNULL,
        )
        seg_paths.append(seg_mp4)

    with open(concat_list, "w", encoding="utf-8") as f:
        for sp in seg_paths:
            f.write(f"file '{sp}'\n")

    raw_concat = os.path.join(tmp_dir, "raw_concat.mp4")
    subprocess.run(
        ["ffmpeg", "-y", "-f", "concat", "-safe", "0", "-i", concat_list, "-c", "copy", raw_concat],
        check=True, stdout=subprocess.DEVNULL, stderr=subprocess.DEVNULL,
    )

    srt_esc = srt_path.replace("\\", "/").replace(":", "\\:")
    vf = (
        f"subtitles='{srt_esc}':force_style='FontName=Segoe UI,Bold=1,FontSize=24,"
        "PrimaryColour=&H00FFFFFF,OutlineColour=&H00000000,BorderStyle=1,Outline=3,Shadow=2,Alignment=2,MarginV=120'"
    )
    subprocess.run(
        [
            "ffmpeg", "-y", "-i", raw_concat, "-i", audio_path,
            "-vf", vf,
            "-c:v", "h264_nvenc", "-preset", "p4", "-cq", "19", "-pix_fmt", "yuv420p",
            "-c:a", "aac", "-b:a", "192k", "-shortest", out_mp4,
        ],
        check=True, stdout=subprocess.DEVNULL, stderr=subprocess.DEVNULL,
    )
    shutil.rmtree(tmp_dir, ignore_errors=True)
