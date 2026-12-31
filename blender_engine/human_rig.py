"""Multi-Character, Multi-Action & Multi-Environment 3D Scene Builder for Blender 5.x.

Supports:
  - Characters: Xbot.glb, Soldier.glb, RobotExpressive.glb, Michelle.glb
  - Action matching: idle, walk, run, agree, headShake, Wave, ThumbsUp, Yes
  - Environments: news_studio, cyber_city, ai_lab, hero_stage
  - 3D Floating Hologram Text & Data Towers
  - Clean matte-satin floor (no blinding area-light glare)
"""
import math
import os
import random
import bpy
from mathutils import Vector

ABHI_ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
CHAR_ASSETS_DIR = os.path.join(ABHI_ROOT, "media", "blender_assets", "characters")
HDRI_ASSETS_DIR = os.path.join(ABHI_ROOT, "media", "blender_assets", "hdri")
PROPS_ASSETS_DIR = os.path.join(ABHI_ROOT, "media", "blender_assets", "props")


def get_hdri_for_env(env_type="news_studio"):
    if not os.path.isdir(HDRI_ASSETS_DIR):
        return None
    preferred = "modern_buildings_2_2k.hdr" if env_type == "cyber_city" else "studio_small_09_2k.hdr"
    cand = os.path.join(HDRI_ASSETS_DIR, preferred)
    if os.path.exists(cand):
        return cand
    for fn in os.listdir(HDRI_ASSETS_DIR):
        if fn.lower().endswith((".hdr", ".exr")):
            return os.path.join(HDRI_ASSETS_DIR, fn)
    return None


def _mat(name, color, metallic=0.2, roughness=0.45, emission=None, emission_strength=0.0):
    m = bpy.data.materials.new(name)
    if hasattr(m, "node_tree") and m.node_tree is None:
        m.use_nodes = True
    bsdf = m.node_tree.nodes.get("Principled BSDF")
    bsdf.inputs["Base Color"].default_value = color
    bsdf.inputs["Metallic"].default_value = metallic
    bsdf.inputs["Roughness"].default_value = roughness
    if emission and "Emission Color" in bsdf.inputs:
        bsdf.inputs["Emission Color"].default_value = emission
        bsdf.inputs["Emission Strength"].default_value = emission_strength
    return m


def _pick_action(requested_action: str):
    """Find the best matching Blender action from imported GLB actions."""
    if not bpy.data.actions:
        return None
    req = (requested_action or "idle").lower()
    # Exact or case-insensitive match
    for a in bpy.data.actions:
        if a.name.lower() == req:
            return a
    # Partial match
    for a in bpy.data.actions:
        if req in a.name.lower():
            return a
    # Safe fallback: Idle/idle/Standing (never TPose or Dance unless asked)
    for fallback in ("idle", "walking", "walk", "wave", "agree", "standing"):
        for a in bpy.data.actions:
            if fallback in a.name.lower():
                return a
    return max(bpy.data.actions, key=lambda a: (a.frame_range[1] - a.frame_range[0]))


def _loop_armature_animation(arm_obj, frame_start, frame_end, action_name="idle"):
    if not arm_obj:
        return
    if not arm_obj.animation_data:
        arm_obj.animation_data_create()
    action = _pick_action(action_name)
    if not action:
        return
    a_start, a_end = action.frame_range
    dur = max(1.0, a_end - a_start)
    repeats = max(1.0, (frame_end - frame_start + 1) / dur)
    track = arm_obj.animation_data.nla_tracks.new()
    strip = track.strips.new(action.name, int(frame_start), action)
    strip.repeat = repeats
    arm_obj.animation_data.action = None


def spawn_character(
    character_name="Xbot.glb",
    action_name="idle",
    frame_start=1,
    frame_end=120,
    location=(0.0, 0.0, 0.0),
    rotation_z_deg=0.0,
    target_height=1.72,
):
    """Import a real GLB character, scale to target_height, and loop the requested action."""
    path = os.path.join(CHAR_ASSETS_DIR, character_name)
    if not os.path.exists(path):
        # Fallback to first available GLB
        for fn in sorted(os.listdir(CHAR_ASSETS_DIR)):
            if fn.lower().endswith(".glb"):
                path = os.path.join(CHAR_ASSETS_DIR, fn)
                break

    before_objs = set(bpy.data.objects)
    before_actions = set(bpy.data.actions)

    bpy.ops.import_scene.gltf(filepath=path)
    new_objs = [o for o in bpy.data.objects if o not in before_objs]
    new_actions = [a for a in bpy.data.actions if a not in before_actions]

    armatures = [o for o in new_objs if o.type == "ARMATURE"]
    roots = [o for o in new_objs if o.parent is None]
    root = armatures[0] if armatures else (roots[0] if roots else None)

    bpy.context.view_layer.update()
    meshes = [o for o in new_objs if o.type == "MESH"]
    if meshes and root:
        all_z = [
            (m.matrix_world @ Vector(corner)).z
            for m in meshes
            for corner in m.bound_box
        ]
        min_z, max_z = min(all_z), max(all_z)
        h = max(0.01, max_z - min_z)
        sf = target_height / h
        root.scale = (root.scale.x * sf, root.scale.y * sf, root.scale.z * sf)
        bpy.context.view_layer.update()
        root.location = Vector((location[0], location[1], location[2] - min_z * sf))
        # Soldier.glb faces +Y by default while camera is at -Y; rotate 180 deg to face camera
        base_rot = 180.0 if "soldier" in character_name.lower() else 0.0
        root.rotation_euler = (0.0, 0.0, math.radians(base_rot + rotation_z_deg))

    # Pick action only from this character's newly imported actions if available
    for arm in armatures:
        if not arm.animation_data:
            arm.animation_data_create()
        req = (action_name or "idle").lower()
        chosen = None
        for a in new_actions:
            if a.name.lower() == req:
                chosen = a
                break
        if not chosen:
            for a in new_actions:
                if req in a.name.lower():
                    chosen = a
                    break
        if not chosen:
            for fb in ("idle", "agree", "wave", "walk", "thumbsup"):
                for a in new_actions:
                    if fb in a.name.lower():
                        chosen = a
                        break
                if chosen:
                    break
        if not chosen and new_actions:
            chosen = max(new_actions, key=lambda a: (a.frame_range[1] - a.frame_range[0]))
        if chosen:
            dur = max(1.0, chosen.frame_range[1] - chosen.frame_range[0])
            repeats = max(1.0, (frame_end - frame_start + 1) / dur)
            track = arm.animation_data.nla_tracks.new()
            strip = track.strips.new(chosen.name, int(frame_start), chosen)
            strip.repeat = repeats
            arm.animation_data.action = None

    return root, Vector((location[0], location[1], location[2] + target_height * 0.74))


def add_3d_label(text_str, location=(0.0, 0.8, 2.05), accent_rgb=(0.1, 0.85, 1.0), size=0.16):
    """Add glowing 3D floating text into the scene for visual storytelling."""
    if not text_str:
        return None
    bpy.ops.object.text_add(location=location)
    txt = bpy.context.active_object
    txt.data.body = text_str[:28]
    txt.data.align_x = "CENTER"
    txt.data.extrude = 0.025
    txt.data.size = size
    txt.rotation_euler = (math.radians(90), 0.0, 0.0)
    em = (*accent_rgb, 1.0)
    txt.data.materials.append(_mat("HoloTextMat", em, metallic=0.1, roughness=0.2, emission=em, emission_strength=3.5))
    return txt


def build_environment(env_type="news_studio", accent_rgb=(0.1, 0.75, 1.0), frame_start=1, frame_end=120):
    """Build matte-satin floor + rich 3D environment without harsh floor glare."""
    floor_mat = _mat("StageFloorMat", (0.03, 0.035, 0.048, 1.0), metallic=0.25, roughness=0.52)
    bpy.ops.mesh.primitive_plane_add(size=60.0, location=(0, 0, 0))
    bpy.context.active_object.data.materials.append(floor_mat)

    em = (*accent_rgb, 1.0)
    glow_mat = _mat("EnvGlowMat", em, metallic=0.2, roughness=0.15, emission=em, emission_strength=3.0)
    dark_metal = _mat("DarkMetal", (0.07, 0.085, 0.12, 1.0), metallic=0.75, roughness=0.30)

    if env_type == "cyber_city":
        rng = random.Random(42)
        for i in range(-5, 6):
            for j in [3, 5, 7]:
                if abs(i) < 2 and j == 3:
                    continue
                h = rng.uniform(3.5, 10.5)
                bpy.ops.mesh.primitive_cube_add(size=1.2, location=(i * 1.9, j * 1.6, h * 0.5))
                b = bpy.context.active_object
                b.scale = (1.0, 1.0, h / 1.2)
                b.data.materials.append(dark_metal)
                bpy.ops.mesh.primitive_cube_add(size=0.12, location=(i * 1.9, j * 1.6 - 0.65, h * 0.6))
                s = bpy.context.active_object
                s.scale = (0.35, 0.1, h * 2.2)
                s.data.materials.append(glow_mat)
        return

    if env_type == "ai_lab":
        # Import real Poly Haven furniture/props if available + rising glowing data pillars
        armchair = os.path.join(PROPS_ASSETS_DIR, "ArmChair.glb")
        if os.path.exists(armchair):
            try:
                bpy.ops.import_scene.gltf(filepath=armchair)
                for o in bpy.context.selected_objects:
                    if o.parent is None:
                        o.location = (1.15, 0.85, 0.0)
                        o.rotation_euler = (0, 0, math.radians(-35))
            except Exception:
                pass
        for i in range(-3, 4):
            x, y = i * 0.85, 2.6 + abs(i) * 0.25
            h = 1.2 + (i + 3) * 0.35
            bpy.ops.mesh.primitive_cube_add(size=0.45, location=(x, y, h * 0.5))
            c = bpy.context.active_object
            c.scale = (0.9, 0.9, 0.25)
            c.keyframe_insert(data_path="scale", index=2, frame=frame_start)
            c.scale = (0.9, 0.9, h)
            c.keyframe_insert(data_path="scale", index=2, frame=frame_end)
            c.data.materials.append(glow_mat if i % 2 == 0 else dark_metal)
        return

    # news_studio / hero_stage: sleek studio columns + holographic ring behind presenter
    for i in range(-3, 4):
        ang = i * 0.32
        x, y = 3.6 * math.sin(ang), 3.2 * math.cos(ang)
        bpy.ops.mesh.primitive_cube_add(size=0.42, location=(x, y, 2.0))
        p = bpy.context.active_object
        p.scale = (0.8, 0.25, 8.5)
        p.rotation_euler = (0, 0, -ang)
        p.data.materials.append(dark_metal)
        if i % 2 == 0:
            bpy.ops.mesh.primitive_cube_add(size=0.07, location=(x * 0.94, y * 0.94, 1.8))
            st = bpy.context.active_object
            st.scale = (0.22, 0.1, 20.0)
            st.rotation_euler = (0, 0, -ang)
            st.data.materials.append(glow_mat)

    bpy.ops.mesh.primitive_torus_add(major_radius=1.35, minor_radius=0.03, major_segments=64, location=(0, 1.4, 1.35))
    halo = bpy.context.active_object
    halo.rotation_euler = (math.radians(90), 0, 0)
    halo.data.materials.append(glow_mat)
