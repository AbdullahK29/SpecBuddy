import json
import math
from pathlib import Path

import bpy
from mathutils import Vector

OUTPUT_DIR = Path(__file__).resolve().parents[1] / "web" / "robot"
BLEND_PATH = Path(__file__).resolve().parent / "robot_buddy.blend"
RESOLUTION = 512
ORTHO_SCALE = 3.7
CAMERA_TARGET_Z = 0.1

BODY_HEX = "#0E2A22"
TRIM_HEX = "#E9B949"
SCREEN_HEX = "#050F0C"
BULB_HEX = "#D8DCDA"


def srgb_to_linear(channel):
    return channel / 12.92 if channel <= 0.04045 else ((channel + 0.055) / 1.055) ** 2.4


def hex_to_linear(hex_code):
    hex_code = hex_code.lstrip("#")
    return tuple(srgb_to_linear(int(hex_code[i:i + 2], 16) / 255) for i in (0, 2, 4)) + (1.0,)


def reset_scene():
    bpy.ops.wm.read_factory_settings(use_empty=True)
    scene = bpy.context.scene
    scene.render.engine = "CYCLES"
    scene.cycles.samples = 64
    scene.cycles.use_denoising = True
    scene.render.resolution_x = RESOLUTION
    scene.render.resolution_y = RESOLUTION
    scene.render.resolution_percentage = 100
    scene.view_settings.view_transform = "Standard"
    scene.view_settings.look = "None"
    return scene


def make_material(name, hex_code, roughness, metallic=0.0, clearcoat=0.0):
    material = bpy.data.materials.new(name)
    material.use_nodes = True
    shader = material.node_tree.nodes["Principled BSDF"]
    shader.inputs["Base Color"].default_value = hex_to_linear(hex_code)
    shader.inputs["Roughness"].default_value = roughness
    shader.inputs["Metallic"].default_value = metallic
    shader.inputs["Coat Weight"].default_value = clearcoat
    return material


def rounded_box(name, size, location, bevel, material, segments=8):
    bpy.ops.mesh.primitive_cube_add(size=1, location=location)
    part = bpy.context.active_object
    part.name = name
    part.scale = size
    bpy.ops.object.transform_apply(scale=True)
    modifier = part.modifiers.new("rounding", "BEVEL")
    modifier.width = bevel
    modifier.segments = segments
    modifier.limit_method = "NONE"
    part.data.materials.append(material)
    bpy.ops.object.shade_smooth()
    return part


def cylinder(name, radius, depth, location, rotation, material, bevel=0.0):
    bpy.ops.mesh.primitive_cylinder_add(vertices=48, radius=radius, depth=depth, location=location, rotation=rotation)
    part = bpy.context.active_object
    part.name = name
    if bevel:
        modifier = part.modifiers.new("rounding", "BEVEL")
        modifier.width = bevel
        modifier.segments = 4
        modifier.limit_method = "ANGLE"
    part.data.materials.append(material)
    bpy.ops.object.shade_smooth()
    return part


def sphere(name, radius, location, material):
    bpy.ops.mesh.primitive_uv_sphere_add(segments=48, ring_count=24, radius=radius, location=location)
    part = bpy.context.active_object
    part.name = name
    part.data.materials.append(material)
    bpy.ops.object.shade_smooth()
    return part


def build_robot():
    body = make_material("body", BODY_HEX, 0.5, clearcoat=0.12)
    trim = make_material("trim", TRIM_HEX, 0.32, metallic=0.85)
    screen = make_material("screen", SCREEN_HEX, 0.18, clearcoat=0.6)
    bulb = make_material("bulb", BULB_HEX, 0.35)

    rounded_box("head", (2.0, 1.5, 1.62), (0, 0, 0.35), 0.38, body, segments=10)
    rounded_box("screen_frame", (1.6, 0.1, 1.08), (0, -0.74, 0.33), 0.14, trim)
    face_screen = rounded_box("face_screen", (1.46, 0.1, 0.94), (0, -0.79, 0.33), 0.12, screen)

    for side in (-1, 1):
        cylinder(f"ear_panel_{side}", 0.27, 0.16, (side * 1.04, 0, 0.33), (0, math.radians(90), 0), trim, bevel=0.03)
        cylinder(f"ear_cap_{side}", 0.17, 0.08, (side * 1.14, 0, 0.33), (0, math.radians(90), 0), body, bevel=0.02)

    cylinder("antenna_base", 0.13, 0.08, (0, 0, 1.18), (0, 0, 0), trim, bevel=0.02)
    cylinder("antenna_stem", 0.035, 0.36, (0, 0, 1.38), (0, 0, 0), trim)
    antenna_bulb = sphere("antenna_bulb", 0.13, (0, 0, 1.62), bulb)

    cylinder("neck", 0.3, 0.26, (0, 0, -0.55), (0, 0, 0), body)
    cylinder("neck_collar", 0.36, 0.07, (0, 0, -0.66), (0, 0, 0), trim, bevel=0.02)
    rounded_box("shoulders", (2.5, 1.2, 0.8), (0, 0, -1.1), 0.34, body, segments=10)
    rounded_box("chest_trim", (1.1, 0.06, 0.08), (0, -0.61, -0.95), 0.03, trim)
    return face_screen, antenna_bulb


def add_area_light(name, location, energy, size, color=(1.0, 1.0, 1.0)):
    bpy.ops.object.light_add(type="AREA", location=location)
    light = bpy.context.active_object
    light.name = name
    light.data.energy = energy
    light.data.size = size
    light.data.color = color
    direction = Vector((0, 0, 0.2)) - light.location
    light.rotation_euler = direction.to_track_quat("-Z", "Y").to_euler()
    return light


def build_studio(scene):
    world = bpy.data.worlds.new("studio")
    world.use_nodes = True
    world.node_tree.nodes["Background"].inputs["Color"].default_value = (0.05, 0.06, 0.06, 1.0)
    world.node_tree.nodes["Background"].inputs["Strength"].default_value = 0.6
    scene.world = world
    add_area_light("key_light", (-3.2, -4.5, 3.6), 900, 4.5)
    add_area_light("fill_light", (3.6, -4.0, 1.2), 380, 5.0, (0.92, 1.0, 0.96))
    add_area_light("rim_light", (0.0, 4.0, 3.5), 520, 3.5)

    bpy.ops.object.camera_add(location=(0, -12, CAMERA_TARGET_Z), rotation=(math.radians(90), 0, 0))
    camera = bpy.context.active_object
    camera.data.type = "ORTHO"
    camera.data.ortho_scale = ORTHO_SCALE
    scene.camera = camera
    return camera


def render_body(scene, path):
    scene.render.film_transparent = True
    settings = scene.render.image_settings
    settings.file_format = "WEBP"
    settings.color_mode = "RGBA"
    settings.quality = 82
    scene.render.filepath = str(path)
    bpy.ops.render.render(write_still=True)


def render_screen_mask(scene, face_screen, path):
    for obj in scene.objects:
        if obj.type == "MESH" and obj != face_screen:
            obj.hide_render = True
    mask = bpy.data.materials.new("mask")
    mask.use_nodes = True
    nodes = mask.node_tree.nodes
    nodes.clear()
    emission = nodes.new("ShaderNodeEmission")
    emission.inputs["Color"].default_value = (1, 1, 1, 1)
    output = nodes.new("ShaderNodeOutputMaterial")
    mask.node_tree.links.new(emission.outputs["Emission"], output.inputs["Surface"])
    face_screen.data.materials[0] = mask
    scene.world.node_tree.nodes["Background"].inputs["Strength"].default_value = 0.0
    scene.render.film_transparent = False
    scene.cycles.samples = 8
    scene.cycles.use_denoising = False
    settings = scene.render.image_settings
    settings.file_format = "PNG"
    settings.color_mode = "BW"
    settings.compression = 100
    scene.render.filepath = str(path)
    bpy.ops.render.render(write_still=True)


def mask_bounds(path):
    image = bpy.data.images.load(str(path))
    width, height = image.size
    pixels = image.pixels[:]
    channels = image.channels
    xs, ys = [], []
    for y in range(height):
        row = y * width
        for x in range(width):
            if pixels[(row + x) * channels] > 0.5:
                xs.append(x)
                ys.append(y)
    left, right = min(xs), max(xs) + 1
    top_from_bottom, bottom_from_bottom = max(ys) + 1, min(ys)
    return {
        "left": round(left / width * 100, 2),
        "top": round((height - top_from_bottom) / height * 100, 2),
        "width": round((right - left) / width * 100, 2),
        "height": round((top_from_bottom - bottom_from_bottom) / height * 100, 2),
    }


def bulb_bounds(antenna_bulb):
    radius = antenna_bulb.dimensions.x / 2
    half = ORTHO_SCALE / 2
    center_x = (antenna_bulb.location.x + half) / ORTHO_SCALE
    center_y = (half - (antenna_bulb.location.z - CAMERA_TARGET_Z)) / ORTHO_SCALE
    diameter = radius * 2 / ORTHO_SCALE
    return {
        "left": round((center_x - diameter / 2) * 100, 2),
        "top": round((center_y - diameter / 2) * 100, 2),
        "width": round(diameter * 100, 2),
        "height": round(diameter * 100, 2),
    }


def main():
    OUTPUT_DIR.mkdir(parents=True, exist_ok=True)
    scene = reset_scene()
    face_screen, antenna_bulb = build_robot()
    build_studio(scene)
    bpy.context.view_layer.update()
    body_path = OUTPUT_DIR / "robot_body.webp"
    mask_path = OUTPUT_DIR / "robot_screen_mask.png"
    render_body(scene, body_path)
    bpy.ops.wm.save_as_mainfile(filepath=str(BLEND_PATH), compress=True)
    layout_bulb = bulb_bounds(antenna_bulb)
    render_screen_mask(scene, face_screen, mask_path)
    layout = {
        "image": {"width": RESOLUTION, "height": RESOLUTION},
        "screen": mask_bounds(mask_path),
        "bulb": layout_bulb,
    }
    (OUTPUT_DIR / "robot_layout.json").write_text(json.dumps(layout, indent=2))


main()
