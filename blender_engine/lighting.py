"""Cinematic 3-point lighting, real-world Poly Haven HDRI skies, and volumetric fog."""
import os
import bpy
from mathutils import Vector


def setup_cinematic_world(
    bg_color=(0.012, 0.016, 0.028, 1.0),
    bg_strength=0.65,
    fog_density=0.008,
    hdri_path=None,
):
    """Configure a real-world HDRI environment (or dark filmic world) with subtle atmosphere."""
    world = bpy.data.worlds.get("CinematicWorld") or bpy.data.worlds.new("CinematicWorld")
    bpy.context.scene.world = world
    world.use_nodes = True

    nodes = world.node_tree.nodes
    links = world.node_tree.links
    nodes.clear()

    out = nodes.new("ShaderNodeOutputWorld")
    out.location = (500, 0)

    bg = nodes.new("ShaderNodeBackground")
    bg.location = (220, 100)
    bg.inputs["Strength"].default_value = bg_strength
    links.new(bg.outputs["Background"], out.inputs["Surface"])

    if hdri_path and os.path.exists(hdri_path):
        tex_coord = nodes.new("ShaderNodeTexCoord")
        tex_coord.location = (-380, 100)
        mapping = nodes.new("ShaderNodeMapping")
        mapping.location = (-180, 100)
        env_tex = nodes.new("ShaderNodeTexEnvironment")
        env_tex.location = (20, 100)
        env_tex.image = bpy.data.images.load(hdri_path)
        links.new(tex_coord.outputs["Generated"], mapping.inputs["Vector"])
        links.new(mapping.outputs["Vector"], env_tex.inputs["Vector"])
        links.new(env_tex.outputs["Color"], bg.inputs["Color"])
    else:
        bg.inputs["Color"].default_value = bg_color

    if fog_density > 0:
        vol = nodes.new("ShaderNodeVolumeScatter")
        vol.location = (220, -120)
        vol.inputs["Color"].default_value = (0.75, 0.85, 1.0, 1.0)
        vol.inputs["Density"].default_value = fog_density
        vol.inputs["Anisotropy"].default_value = 0.55
        links.new(vol.outputs["Volume"], out.inputs["Volume"])

    return world


def _add_area_light(name, location, target_location, energy, color, size=2.5):
    light_data = bpy.data.lights.new(name=name, type="AREA")
    light_data.energy = energy
    light_data.color = color
    light_data.shape = "RECTANGLE"
    light_data.size = size
    light_data.size_y = size * 0.7

    light_obj = bpy.data.objects.new(name=name, object_data=light_data)
    bpy.context.collection.objects.link(light_obj)
    light_obj.location = Vector(location)

    direction = Vector(target_location) - light_obj.location
    light_obj.rotation_euler = direction.to_track_quat("-Z", "Y").to_euler()
    return light_obj


def setup_three_point_lighting(target=(0.0, 0.0, 1.2), preset="sci_fi"):
    """Create Key, Fill, and Rim lights aimed at target."""
    if preset == "warm_drama":
        key_col, fill_col, rim_col = (1.0, 0.86, 0.72), (0.55, 0.72, 1.0), (1.0, 0.72, 0.45)
    else:
        key_col, fill_col, rim_col = (0.88, 0.94, 1.0), (0.35, 0.55, 0.95), (0.25, 0.92, 0.95)

    key = _add_area_light("KeyLight", (3.8, -3.8, 3.6), target, energy=320.0, color=key_col, size=2.8)
    fill = _add_area_light("FillLight", (-4.2, -2.5, 2.0), target, energy=95.0, color=fill_col, size=4.0)
    rim = _add_area_light("RimLight", (0.0, 4.5, 3.2), target, energy=420.0, color=rim_col, size=2.0)
    return key, fill, rim
