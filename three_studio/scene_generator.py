"""Photorealistic Real-Human Cinema Scene Generator on RTX 5050 (RealVisXL_V4.0_Lightning -> sdxl-turbo fallback)."""
import gc
import os

_PIPE = None
_ACTIVE_MODEL_ID = None

# Keep style suffix short so action/environment tokens never get truncated by CLIP's 77-token limit
PHOTOREAL_SUFFIX = "RAW 35mm movie still, live-action real human, ARRI Alexa, dramatic cinema lighting"

PHOTOREAL_NEGATIVE = (
    "3d render, blender, cgi, unreal engine, plastic skin, wax, doll, mannequin, cartoon, anime, "
    "illustration, painting, sketch, watermark, text, logo, blurry, deformed hands, extra fingers"
)


def _get_cinema_pipe():
    global _PIPE, _ACTIVE_MODEL_ID
    if _PIPE is not None:
        return _PIPE, _ACTIVE_MODEL_ID

    import torch
    from diffusers import AutoPipelineForText2Image, EulerDiscreteScheduler

    try:
        pipe = AutoPipelineForText2Image.from_pretrained(
            "SG161222/RealVisXL_V4.0_Lightning",
            torch_dtype=torch.float16,
            variant="fp16",
            use_safetensors=True,
        )
        pipe.scheduler = EulerDiscreteScheduler.from_config(pipe.scheduler.config, timestep_spacing="trailing")
        _ACTIVE_MODEL_ID = "realvisxl_lightning"
    except Exception:
        try:
            pipe = AutoPipelineForText2Image.from_pretrained(
                "SG161222/RealVisXL_V4.0_Lightning",
                torch_dtype=torch.float16,
                use_safetensors=True,
            )
            pipe.scheduler = EulerDiscreteScheduler.from_config(pipe.scheduler.config, timestep_spacing="trailing")
            _ACTIVE_MODEL_ID = "realvisxl_lightning"
        except Exception:
            pipe = AutoPipelineForText2Image.from_pretrained(
                "stabilityai/sdxl-turbo",
                torch_dtype=torch.float16,
                variant="fp16",
            )
            _ACTIVE_MODEL_ID = "sdxl_turbo"

    pipe.to("cuda")
    try:
        pipe.enable_vae_tiling()
        pipe.enable_attention_slicing()
    except Exception:
        pass
    _PIPE = pipe
    return _PIPE, _ACTIVE_MODEL_ID


def generate_photoreal_scenes(
    scene_prompts: list,
    out_dir: str,
    width: int = 1080,
    height: int = 1920,
    base_seed: int = 74281,
    progress_cb=None,
) -> list:
    """Render photorealistic real-human scenes sized cleanly for Three.js WebGL2 textures."""
    import torch
    from PIL import Image

    os.makedirs(out_dir, exist_ok=True)
    pipe, model_id = _get_cinema_pipe()

    # 576x1024 keeps 8GB VRAM from spilling to host RAM while giving crisp 9:16 framing
    gen_w, gen_h = (576, 1024) if height > width else (1024, 576)
    paths = []

    for idx, raw_prompt in enumerate(scene_prompts):
        # Put action + camera shot + environment FIRST before style suffix so CLIP reads all details
        full_prompt = f"{raw_prompt}, {PHOTOREAL_SUFFIX}"
        gen = torch.Generator(device="cuda").manual_seed(base_seed + idx)
        if model_id == "realvisxl_lightning":
            img = pipe(
                prompt=full_prompt,
                negative_prompt=PHOTOREAL_NEGATIVE,
                num_inference_steps=6,
                guidance_scale=1.8,
                width=gen_w,
                height=gen_h,
                generator=gen,
            ).images[0]
        else:
            img = pipe(
                prompt=full_prompt,
                num_inference_steps=4,
                guidance_scale=0.0,
                width=gen_w,
                height=gen_h,
                generator=gen,
            ).images[0]

        out_img = img.resize((width, height), Image.Resampling.LANCZOS)
        out_p = os.path.join(out_dir, f"scene_{idx+1:02d}.png")
        out_img.save(out_p)
        paths.append(out_p)
        if progress_cb:
            progress_cb(idx + 1, len(scene_prompts), out_p)

    return paths


def unload_cinema_pipe():
    global _PIPE
    if _PIPE is not None:
        del _PIPE
        _PIPE = None
        gc.collect()
        try:
            import torch
            if torch.cuda.is_available():
                torch.cuda.empty_cache()
        except Exception:
            pass
