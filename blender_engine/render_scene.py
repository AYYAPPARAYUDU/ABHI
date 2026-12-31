"""Blender 5.x Multi-Scene, Multi-Character Cinematic Renderer.

Renders a sequence of distinct 3D scenes (each with its own character, animation action,
environment, 3D floating label, and camera motion) into a single seamless frame sequence,
plus a Cycles OptiX thumbnail and live_monitor.json telemetry.
"""
import argparse
import json
import os
import shutil
import sys
import time

import bpy

ENGINE_DIR = os.path.dirname(os.path.abspath(__file__))
if ENGINE_DIR not in sys.path:
    sys.path.insert(0, ENGINE_DIR)

from camera_rig import LENS_PRESETS, animate_camera_shot, create_cinematic_camera
from human_rig import add_3d_label, build_environment, get_hdri_for_env, spawn_character
from lighting import setup_cinematic_world, setup_three_point_lighting


def clear_scene():
    bpy.ops.wm.read_factory_settings(use_empty=True)


def configure_eevee(width=1080, height=1920, fps=24, samples=8, frames_dir=""):
    scene = bpy.context.scene
    scene.render.fps = fps
    scene.render.resolution_x = width
    scene.render.resolution_y = height
    scene.render.resolution_percentage = 100

    try:
        scene.view_settings.view_transform = "AgX"
        scene.view_settings.look = "AgX - Medium High Contrast"
    except Exception:
        scene.view_settings.view_transform = "Filmic"

    available = {e.identifier for e in bpy.types.RenderSettings.bl_rna.properties["engine"].enum_items}
    scene.render.engine = "BLENDER_EEVEE_NEXT" if "BLENDER_EEVEE_NEXT" in available else "BLENDER_EEVEE"
    scene.render.use_motion_blur = True
    if hasattr(scene, "eevee"):
        if hasattr(scene.eevee, "taa_render_samples"):
            scene.eevee.taa_render_samples = samples
        if hasattr(scene.eevee, "use_raytracing"):
            scene.eevee.use_raytracing = True

    scene.render.image_settings.file_format = "PNG"
    scene.render.filepath = os.path.join(frames_dir, "frame_")


def attach_live_monitor(live_file: str, frames_dir: str, total_frames: int, t0: float):
    if not live_file:
        return
    preview_path = os.path.join(os.path.dirname(live_file), "latest_preview.png")

    def _on_frame(scene, depsgraph=None):
        cur = scene.frame_current
        if cur % 4 != 0 and cur != total_frames:
            return
        frame_png = os.path.join(frames_dir, f"frame_{cur:04d}.png")
        if os.path.exists(frame_png):
            try:
                shutil.copyfile(frame_png, preview_path)
            except Exception:
                pass
        elapsed = round(time.perf_counter() - t0, 1)
        pct = round((cur / max(1, total_frames)) * 100, 1)
        eta = round((elapsed / max(1, cur)) * max(0, total_frames - cur), 1)
        try:
            data = {}
            if os.path.exists(live_file):
                with open(live_file, "r", encoding="utf-8") as f:
                    data = json.load(f)
            data.update({
                "stage": "Blender 3D Multi-Scene Render",
                "current_frame": cur,
                "total_frames": total_frames,
                "render_pct": pct,
                "elapsed_sec": elapsed,
                "eta_sec": eta,
                "preview_path": preview_path,
                "updated_at": time.time(),
            })
            with open(live_file, "w", encoding="utf-8") as f:
                json.dump(data, f, indent=2)
        except Exception:
            pass

    bpy.app.handlers.render_post.clear()
    bpy.app.handlers.render_post.append(_on_frame)


def render_single_scene_block(
    scene_cfg: dict,
    frame_start: int,
    frame_end: int,
    width: int,
    height: int,
    fps: int,
    samples: int,
    frames_dir: str,
    live_file: str,
    total_frames: int,
    t0: float,
    thumb_out: str = None,
):
    clear_scene()
    env_type = scene_cfg.get("env_type", "news_studio")
    accent = tuple(scene_cfg.get("accent_rgb", [0.1, 0.78, 1.0]))
    hdri = get_hdri_for_env(env_type)

    setup_cinematic_world(fog_density=0.004, hdri_path=hdri, bg_strength=0.75 if hdri else 0.4)
    build_environment(env_type=env_type, accent_rgb=accent, frame_start=frame_start, frame_end=frame_end)

    # Primary character
    char1 = scene_cfg.get("character", "Xbot.glb")
    act1 = scene_cfg.get("action", "idle")
    has_partner = bool(scene_cfg.get("partner_character"))
    loc1 = (-0.42, 0.0, 0.0) if has_partner else (0.0, 0.0, 0.0)
    _, focus = spawn_character(
        character_name=char1,
        action_name=act1,
        frame_start=frame_start,
        frame_end=frame_end,
        location=loc1,
        rotation_z_deg=15.0 if has_partner else 0.0,
    )

    # Optional second character interacting in the same shot
    if has_partner:
        spawn_character(
            character_name=scene_cfg["partner_character"],
            action_name=scene_cfg.get("partner_action", "Wave"),
            frame_start=frame_start,
            frame_end=frame_end,
            location=(0.50, 0.15, 0.0),
            rotation_z_deg=-20.0,
            target_height=1.45 if "Robot" in scene_cfg["partner_character"] else 1.72,
        )
        focus = (0.0, 0.05, 1.25)

    # Optional 3D floating label
    if scene_cfg.get("label_3d"):
        add_3d_label(scene_cfg["label_3d"], location=(0.0, 0.75, 2.08), accent_rgb=accent)

    setup_three_point_lighting(target=focus, preset=scene_cfg.get("lighting_preset", "sci_fi"))

    lens_mm = LENS_PRESETS.get(scene_cfg.get("lens", "standard"), 38.0)
    if height > width:  # 9:16 vertical Shorts need wider lens so full body + 3D label fit
        lens_mm = min(lens_mm, 36.0)
    cam, target = create_cinematic_camera(target_location=focus, lens_mm=lens_mm, fstop=2.8)
    animate_camera_shot(
        cam, target,
        shot_type=scene_cfg.get("shot_type", "orbit_dolly"),
        frame_start=frame_start,
        frame_end=frame_end,
        radius_start=scene_cfg.get("radius_start", 3.6),
        radius_end=scene_cfg.get("radius_end", 2.9),
        height_start=1.55,
        height_end=1.40,
    )

    configure_eevee(width=width, height=height, fps=fps, samples=samples, frames_dir=frames_dir)
    bpy.context.scene.frame_start = frame_start
    bpy.context.scene.frame_end = frame_end
    attach_live_monitor(live_file, frames_dir, total_frames, t0)

    bpy.ops.render.render(animation=True)

    # Render Cycles OptiX hero thumbnail on first scene midpoint
    if thumb_out:
        sc = bpy.context.scene
        sc.frame_set((frame_start + frame_end) // 2)
        sc.render.engine = "CYCLES"
        sc.cycles.device = "GPU"
        sc.cycles.samples = 32
        sc.cycles.use_denoising = True
        prefs = bpy.context.preferences.addons["cycles"].preferences
        prefs.compute_device_type = "OPTIX"
        prefs.get_devices()
        for d in prefs.devices:
            d.use = d.type in {"OPTIX", "CUDA"}
        sc.render.resolution_x = 1280
        sc.render.resolution_y = 720
        sc.render.filepath = os.path.abspath(thumb_out)
        bpy.ops.render.render(write_still=True)


def main():
    argv = sys.argv[sys.argv.index("--") + 1 :] if "--" in sys.argv else []
    parser = argparse.ArgumentParser()
    parser.add_argument("--test", action="store_true")
    parser.add_argument("--spec", type=str, default=None)
    parser.add_argument("--out", type=str, default="test_render.mp4")
    parser.add_argument("--thumbnail", type=str, default=None)
    parser.add_argument("--live-file", type=str, default=None)
    parser.add_argument("--shorts", action="store_true")
    args = parser.parse_args(argv)

    spec = {}
    if args.spec and os.path.exists(args.spec):
        with open(args.spec, "r", encoding="utf-8-sig") as f:
            spec = json.load(f)

    width = 1080 if args.shorts else spec.get("width", 1920)
    height = 1920 if args.shorts else spec.get("height", 1080)
    fps = spec.get("fps", 24)
    total_frames = spec.get("frames", 72 if args.test else 240)
    samples = spec.get("samples", 8)

    out_dir = os.path.dirname(os.path.abspath(args.out))
    os.makedirs(out_dir, exist_ok=True)
    frames_dir = os.path.join(out_dir, "_frames")
    os.makedirs(frames_dir, exist_ok=True)

    scenes = spec.get("scenes") or [
        {"character": "Xbot.glb", "action": "agree", "partner_character": "RobotExpressive.glb", "partner_action": "Wave", "env_type": "news_studio", "shot_type": "orbit_dolly", "lens": "standard", "start_pct": 0.0, "end_pct": 1.0}
    ]

    t0 = time.perf_counter()
    for idx, sc_cfg in enumerate(scenes):
        s_f = max(1, int(round(1 + sc_cfg.get("start_pct", 0.0) * (total_frames - 1))))
        e_f = min(total_frames, int(round(1 + sc_cfg.get("end_pct", 1.0) * (total_frames - 1))))
        if idx > 0 and s_f <= prev_end:
            s_f = prev_end + 1
        prev_end = e_f
        if e_f < s_f:
            continue
        render_single_scene_block(
            scene_cfg=sc_cfg,
            frame_start=s_f,
            frame_end=e_f,
            width=width,
            height=height,
            fps=fps,
            samples=samples,
            frames_dir=frames_dir,
            live_file=args.live_file,
            total_frames=total_frames,
            t0=t0,
            thumb_out=args.thumbnail if idx == 0 else None,
        )

    elapsed = round(time.perf_counter() - t0, 2)
    print(f"BLENDER_RENDER_DONE frames={total_frames} elapsed_sec={elapsed} frames_dir={frames_dir}")


if __name__ == "__main__":
    main()
