"""Neural 16-bit/8-bit Depth Map Generator on RTX 5050 (Depth-Anything-V2-Small) with OpenCV Fallback."""
import os
from PIL import Image, ImageFilter

_DEPTH_PIPE = None


def _get_depth_pipe():
    global _DEPTH_PIPE
    if _DEPTH_PIPE is not None:
        return _DEPTH_PIPE
    import torch
    from transformers import pipeline

    device = 0 if torch.cuda.is_available() else -1
    _DEPTH_PIPE = pipeline(
        task="depth-estimation",
        model="depth-anything/Depth-Anything-V2-Small-hf",
        device=device,
    )
    return _DEPTH_PIPE


def generate_depth_maps(image_paths: list, out_dir: str) -> list:
    """Create smooth anti-tear depth maps matching each photorealistic scene image."""
    os.makedirs(out_dir, exist_ok=True)
    pipe = None
    try:
        pipe = _get_depth_pipe()
    except Exception:
        pipe = None

    depth_paths = []
    for idx, img_p in enumerate(image_paths):
        out_p = os.path.join(out_dir, f"depth_{idx+1:02d}.png")
        img = Image.open(img_p).convert("RGB")
        if pipe is not None:
            res = pipe(img)
            depth_img = res["depth"].convert("L").resize(img.size, Image.Resampling.BICUBIC)
            # Mild Gaussian smoothing prevents sharp mesh tearing at silhouette edges
            depth_img = depth_img.filter(ImageFilter.GaussianBlur(radius=4))
        else:
            import cv2
            import numpy as np

            arr = np.array(img)
            gray = cv2.cvtColor(arr, cv2.COLOR_RGB2GRAY)
            # Center-weighted smooth heuristic depth fallback
            h, w = gray.shape
            yy, xx = np.mgrid[0:h, 0:w]
            radial = 1.0 - np.clip(np.hypot((xx - w * 0.5) / (w * 0.6), (yy - h * 0.45) / (h * 0.6)), 0, 1)
            blur = cv2.bilateralFilter(gray, 15, 65, 65).astype(np.float32) / 255.0
            comb = np.clip(0.55 * radial + 0.45 * blur, 0.0, 1.0)
            depth_img = Image.fromarray((comb * 255).astype(np.uint8), mode="L").filter(ImageFilter.GaussianBlur(radius=6))
        depth_img.save(out_p)
        depth_paths.append(out_p)

    return depth_paths


def unload_depth():
    global _DEPTH_PIPE
    if _DEPTH_PIPE is not None:
        del _DEPTH_PIPE
        _DEPTH_PIPE = None
        try:
            import gc, torch
            gc.collect()
            if torch.cuda.is_available():
                torch.cuda.empty_cache()
        except Exception:
            pass
