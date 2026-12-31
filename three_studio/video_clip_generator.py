"""Local Real-Human AI Video Clip Generator (AnimateDiff + epiCRealism on RTX 5050).

Generates genuine moving 16-frame 8fps video clips of real humans in motion and smoothly interpolates
each clip via FFmpeg optical motion interpolation (`minterpolate` -> 30fps, 1080x1920) for Three.js.
"""
import gc
import os
import subprocess

_ANIM_PIPE = None

VIDEO_STYLE_SUFFIX = "RAW live-action film footage, realistic human actor in motion, 35mm cinema, sharp focus"
VIDEO_NEGATIVE = (
    "3d render, blender, cgi, cartoon, anime, plastic skin, doll, static image, blurry, deformed face, "
    "extra limbs, watermark, text, logo"
)


def _get_animatediff_pipe():
    global _ANIM_PIPE
    if _ANIM_PIPE is not None:
        return _ANIM_PIPE

    import torch
    from diffusers import AnimateDiffPipeline, EulerDiscreteScheduler, MotionAdapter

    adapter = MotionAdapter.from_pretrained(
        "guoyww/animatediff-motion-adapter-v1-5-3",
        torch_dtype=torch.float16,
        variant="fp16",
    )
    pipe = AnimateDiffPipeline.from_pretrained(
        "emilianJR/epiCRealism",
        motion_adapter=adapter,
        torch_dtype=torch.float16,
    )
    pipe.scheduler = EulerDiscreteScheduler.from_config(
        pipe.scheduler.config,
        beta_schedule="linear",
        timestep_spacing="trailing",
    )
    pipe.enable_model_cpu_offload()
    try:
        pipe.enable_vae_slicing()
        pipe.enable_vae_tiling()
        pipe.enable_attention_slicing()
    except Exception:
        pass
    _ANIM_PIPE = pipe
    return _ANIM_PIPE


def generate_moving_video_clips(
    shot_specs: list,
    out_dir: str,
    width: int = 1080,
    height: int = 1920,
    base_seed: int = 84921,
    progress_cb=None,
) -> list:
    """Generate real moving MP4 video clips (with smooth 30fps interpolation) for every storyboard beat."""
    import imageio
    import numpy as np
    import torch

    os.makedirs(out_dir, exist_ok=True)
    pipe = _get_animatediff_pipe()

    # 384x672 (9:16) or 672x384 (16:9) fits easily inside 8GB RTX 5050 VRAM at fast speed
    gen_w, gen_h = (384, 672) if height > width else (672, 384)
    clip_paths = []

    for idx, spec in enumerate(shot_specs):
        prompt = f"{spec['prompt']}, {VIDEO_STYLE_SUFFIX}"
        raw_mp4 = os.path.join(out_dir, f"clip_{idx+1:02d}_raw.mp4")
        final_mp4 = os.path.join(out_dir, f"clip_{idx+1:02d}.mp4")

        gen = torch.Generator(device="cuda").manual_seed(base_seed + idx)
        out = pipe(
            prompt=prompt,
            negative_prompt=VIDEO_NEGATIVE,
            num_frames=16,
            guidance_scale=6.5,
            num_inference_steps=12,
            width=gen_w,
            height=gen_h,
            generator=gen,
        )
        frames = [np.array(f.convert("RGB")) for f in out.frames[0]]
        imageio.mimsave(raw_mp4, frames, fps=8, codec="libx264", quality=8)
        try:
            from PIL import Image
            preview_dst = os.path.join(os.path.dirname(os.path.dirname(out_dir)), "latest_preview.png")
            Image.fromarray(frames[8]).save(preview_dst)
        except Exception:
            pass
        gc.collect()
        if torch.cuda.is_available():
            torch.cuda.empty_cache()

        # Motion-interpolate 16 frames @ 8fps -> smooth 30fps & sharp scale to target resolution
        target_dur = max(2.2, float(spec.get("duration", 4.5)))
        pts_stretch = max(1.0, target_dur / 2.0)
        vf = (
            f"setpts={pts_stretch:.3f}*PTS,"
            f"minterpolate=fps=30:mi_mode=mci:mc_mode=aobmc:me_mode=bidir:vsbmc=1,"
            f"scale={width}:{height}:flags=lanczos"
        )
        subprocess.run(
            [
                "ffmpeg", "-y", "-i", raw_mp4,
                "-vf", vf,
                "-t", f"{target_dur:.3f}",
                "-an", "-c:v", "h264_nvenc", "-preset", "p4", "-cq", "21", "-pix_fmt", "yuv420p",
                final_mp4,
            ],
            check=True, stdout=subprocess.DEVNULL, stderr=subprocess.DEVNULL,
        )
        clip_paths.append(final_mp4)
        if progress_cb:
            progress_cb(idx + 1, len(shot_specs), final_mp4)

    return clip_paths


def unload_animatediff():
    global _ANIM_PIPE
    if _ANIM_PIPE is not None:
        del _ANIM_PIPE
        _ANIM_PIPE = None
        gc.collect()
        try:
            import torch
            if torch.cuda.is_available():
                torch.cuda.empty_cache()
        except Exception:
            pass
