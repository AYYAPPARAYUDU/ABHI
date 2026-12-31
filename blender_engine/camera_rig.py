"""Cinematic camera rig helpers for Blender 5.x (bpy).

Supports smooth Bezier-interpolated camera paths (dolly_in, orbit, crane_up,
static_breathing), Track-To target Empties, focal length presets, and Depth of Field.
"""
import math
import bpy
from mathutils import Vector


LENS_PRESETS = {
    "wide": 24.0,
    "standard": 50.0,
    "portrait": 85.0,
    "macro": 100.0,
}


def _set_bezier_easing(action):
    """Ensure all f-curves in an action use smooth Bezier interpolation."""
    if not action:
        return
    # Blender 5.x layered actions vs legacy fcurves
    fcurves = getattr(action, "fcurves", None)
    if fcurves is None and hasattr(action, "layers"):
        for layer in action.layers:
            for strip in getattr(layer, "strips", []):
                for bag in getattr(strip, "channelbags", []):
                    for fc in getattr(bag, "fcurves", []):
                        for kp in fc.keyframe_points:
                            kp.interpolation = "BEZIER"
                            kp.handle_left_type = "AUTO_CLAMPED"
                            kp.handle_right_type = "AUTO_CLAMPED"
        return
    for fc in fcurves or []:
        for kp in fc.keyframe_points:
            kp.interpolation = "BEZIER"
            kp.handle_left_type = "AUTO_CLAMPED"
            kp.handle_right_type = "AUTO_CLAMPED"


def create_cinematic_camera(
    name="CinematicCam",
    target_location=(0.0, 0.0, 1.0),
    lens_mm=50.0,
    fstop=2.8,
    use_dof=True,
):
    """Create a camera locked onto a Track-To Empty with cinematic DoF."""
    target_empty = bpy.data.objects.new(f"{name}_Target", None)
    target_empty.empty_display_type = "PLAIN_AXES"
    target_empty.location = Vector(target_location)
    bpy.context.collection.objects.link(target_empty)

    cam_data = bpy.data.cameras.new(name=name)
    cam_data.lens = lens_mm
    cam_data.sensor_width = 36.0
    cam_data.dof.use_dof = use_dof
    cam_data.dof.focus_object = target_empty
    cam_data.dof.aperture_fstop = fstop

    cam_obj = bpy.data.objects.new(name, cam_data)
    bpy.context.collection.objects.link(cam_obj)

    track = cam_obj.constraints.new(type="TRACK_TO")
    track.target = target_empty
    track.track_axis = "TRACK_NEGATIVE_Z"
    track.up_axis = "UP_Y"

    bpy.context.scene.camera = cam_obj
    return cam_obj, target_empty


def animate_camera_shot(
    cam_obj,
    target_empty,
    shot_type="orbit_dolly",
    frame_start=1,
    frame_end=150,
    radius_start=6.5,
    radius_end=3.8,
    height_start=2.0,
    height_end=1.4,
    angle_deg_start=-35.0,
    angle_deg_end=35.0,
):
    """Keyframe a smooth cinematic camera move between frame_start and frame_end."""
    target = target_empty.location

    if shot_type == "dolly_in":
        angle_deg_end = angle_deg_start
    elif shot_type == "crane_up":
        radius_end = radius_start * 1.15
        height_start = 0.6
        height_end = 4.2
        angle_deg_end = angle_deg_start + 15.0
    elif shot_type == "static_breathing":
        radius_end = radius_start * 0.96
        height_end = height_start + 0.08
        angle_deg_end = angle_deg_start + 3.0

    steps = max(4, (frame_end - frame_start) // 15)
    for i in range(steps + 1):
        t = i / steps
        frame = int(round(frame_start + t * (frame_end - frame_start)))
        # Smoothstep easing for natural cinema inertia
        ease = t * t * (3.0 - 2.0 * t)

        r = radius_start + (radius_end - radius_start) * ease
        z = height_start + (height_end - height_start) * ease
        ang = math.radians(angle_deg_start + (angle_deg_end - angle_deg_start) * ease)

        x = target.x + r * math.sin(ang)
        y = target.y - r * math.cos(ang)

        cam_obj.location = (x, y, z)
        cam_obj.keyframe_insert(data_path="location", frame=frame)

    _set_bezier_easing(cam_obj.animation_data.action if cam_obj.animation_data else None)
