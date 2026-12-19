"""Orchestrator script for Vaelthor, the Obsidian Sun — builds scene, lighting, cameras, saves .blend, and renders."""

import os
import sys
import math
import bpy
from mathutils import Vector

OUT_DIR = "/home/andrew/.t3/projects/the-dragon-test/runs/gemini-helium"
if OUT_DIR not in sys.path:
    sys.path.insert(0, OUT_DIR)

from materials import build_all_materials
from dragon_anatomy import build_dragon
from environment import build_volcanic_environment


def clear_scene():
    bpy.ops.wm.read_factory_settings(use_empty=True)


def point_at(obj, target):
    direction = Vector(target) - obj.location
    obj.rotation_mode = "QUATERNION"
    obj.rotation_quaternion = direction.to_track_quat("-Z", "Y")


def setup_world():
    """Epic cinematic volcanic sunset sky: luminous amber-crimson horizon band right behind the wings fading up into moody dusk indigo-violet!"""
    scene = bpy.context.scene
    world = bpy.data.worlds.new("World_ObsidianSun")
    scene.world = world
    nt = world.node_tree
    nt.nodes.clear()

    out = nt.nodes.new("ShaderNodeOutputWorld")
    out.location = (700, 0)
    bg = nt.nodes.new("ShaderNodeBackground")
    bg.location = (450, 0)
    bg.inputs["Strength"].default_value = 0.85
    nt.links.new(bg.outputs["Background"], out.inputs["Surface"])

    tex_coord = nt.nodes.new("ShaderNodeTexCoord")
    tex_coord.location = (-600, 0)
    sep = nt.nodes.new("ShaderNodeSeparateXYZ")
    sep.location = (-380, 0)
    nt.links.new(tex_coord.outputs["Generated"], sep.inputs["Vector"])

    # Generated ray Z near horizon is 0.0 -> 0.25! Put blazing golden-crimson glow squarely behind the silhouette!
    mr = nt.nodes.new("ShaderNodeMapRange")
    mr.location = (-230, 80)
    mr.inputs["From Min"].default_value = -0.04
    mr.inputs["From Max"].default_value = 0.42
    mr.inputs["To Min"].default_value = 0.0
    mr.inputs["To Max"].default_value = 1.0
    nt.links.new(sep.outputs["Z"], mr.inputs["Value"])

    ramp = nt.nodes.new("ShaderNodeValToRGB")
    ramp.location = (-40, 80)
    # Set endpoints FIRST before inserting middle stops so Blender doesn't re-index elements[1]!
    ramp.color_ramp.elements[0].position = 0.00
    ramp.color_ramp.elements[0].color = (0.90, 0.24, 0.032, 1.0)    # Blazing molten-amber horizon behind mountains & wings!
    ramp.color_ramp.elements[1].position = 1.00
    ramp.color_ramp.elements[1].color = (0.010, 0.020, 0.058, 1.0)  # Deep night sapphire zenith
    em1 = ramp.color_ramp.elements.new(0.22)
    em1.color = (0.42, 0.088, 0.038, 1.0)                           # Glowing crimson-copper sunset band
    em2 = ramp.color_ramp.elements.new(0.50)
    em2.color = (0.068, 0.038, 0.088, 1.0)                          # Moody twilight violet-plum

    nt.links.new(mr.outputs["Result"], ramp.inputs["Fac"])
    nt.links.new(ramp.outputs["Color"], bg.inputs["Color"])


def _add_area_light(name, location, target, energy, color, size, spread=math.radians(95.0), col=None):
    data = bpy.data.lights.new(name=name, type="AREA")
    data.energy = energy
    data.color = color
    data.size = size
    if hasattr(data, "spread"):
        data.spread = spread
    obj = bpy.data.objects.new(name, data)
    obj.location = Vector(location)
    point_at(obj, target)
    col.objects.link(obj)
    return obj


def _add_sun(name, direction_from, energy, color, angle_deg=3.5, col=None):
    data = bpy.data.lights.new(name=name, type="SUN")
    data.energy = energy
    data.color = color
    data.angle = math.radians(angle_deg)
    obj = bpy.data.objects.new(name, data)
    obj.location = Vector(direction_from)
    point_at(obj, (0.0, 0.0, 4.0))
    col.objects.link(obj)
    return obj


def setup_lighting(col):
    """High-contrast chiaroscuro warm-vs-cool dragon lighting rig with fiery backlit wings."""
    # 1. Focused warm sunset Backlight carving glowing crimson-amber through translucent wing leather & rim-lighting horns!
    _add_sun(
        "Light_BackSun",
        direction_from=(-8.5, -14.0, 7.2),
        energy=4.2,
        color=(1.0, 0.48, 0.16),
        angle_deg=3.2,
        col=col,
    )
    _add_area_light(
        "Light_WingBacklight",
        location=(-5.2, -9.2, 6.0),
        target=(0.0, 0.2, 5.2),
        energy=3200.0,
        color=(1.0, 0.34, 0.08),
        size=10.5,
        spread=math.radians(74.0),
        col=col,
    )
    # 2. Softer dramatic 3/4 warm Key light sculpting the snarling face, eye brow, chest keel, and gripping talons without harsh white hotspots
    _add_area_light(
        "Light_Key",
        location=(9.8, 11.2, 8.6),
        target=(0.45, 2.2, 5.2),
        energy=1080.0,
        color=(1.0, 0.74, 0.46),
        size=6.8,
        spread=math.radians(74.0),
        col=col,
    )
    # 3. Moody cool sapphire Fill light on shadow flank so obsidian scales retain gleaming detail without flattening shadows
    _add_area_light(
        "Light_CoolFill",
        location=(-11.2, 8.5, 7.8),
        target=(0.0, 0.5, 4.2),
        energy=680.0,
        color=(0.30, 0.54, 1.0),
        size=9.5,
        spread=math.radians(102.0),
        col=col,
    )
    # 4. Crisp Rim/Kicker tracing the skull crest, crown horns, and dorsal mane
    _add_area_light(
        "Light_RimHead",
        location=(4.6, -2.8, 9.8),
        target=(0.68, 3.15, 6.45),
        energy=980.0,
        color=(1.0, 0.68, 0.34),
        size=2.8,
        spread=math.radians(58.0),
        col=col,
    )
    # 5. Restrained warm magma under-bounce lifting the jaw, belly bronze plates, and cliff underside
    _add_area_light(
        "Light_MagmaBounce",
        location=(1.8, 3.8, -2.0),
        target=(0.0, 1.0, 4.2),
        energy=620.0,
        color=(1.0, 0.22, 0.03),
        size=8.5,
        spread=math.radians(108.0),
        col=col,
    )


def create_camera(name, location, target, lens=42.0, fstop=4.0, use_dof=True, col=None):
    data = bpy.data.cameras.new(name)
    data.lens = lens
    data.clip_start = 0.1
    data.clip_end = 250.0
    if use_dof:
        data.dof.use_dof = True
        data.dof.focus_distance = (Vector(location) - Vector(target)).length
        data.dof.aperture_fstop = fstop
    obj = bpy.data.objects.new(name, data)
    obj.location = Vector(location)
    point_at(obj, target)
    col.objects.link(obj)
    return obj


def setup_render(samples=64, res_x=1920, res_y=1080):
    scene = bpy.context.scene
    scene.render.engine = "CYCLES"
    scene.cycles.device = "GPU"
    prefs = bpy.context.preferences.addons["cycles"].preferences
    prefs.compute_device_type = "OPTIX"
    prefs.get_devices()
    for d in prefs.devices:
        d.use = (d.type in ("OPTIX", "CUDA"))

    scene.cycles.samples = samples
    scene.cycles.use_adaptive_sampling = True
    scene.cycles.adaptive_threshold = 0.018
    scene.cycles.use_denoising = True
    scene.cycles.denoiser = "OPTIX"
    scene.cycles.max_bounces = 8
    scene.cycles.diffuse_bounces = 4
    scene.cycles.glossy_bounces = 4
    scene.cycles.transmission_bounces = 6
    scene.cycles.transparent_max_bounces = 6
    scene.cycles.sample_clamp_indirect = 8.0

    scene.render.resolution_x = res_x
    scene.render.resolution_y = res_y
    scene.render.resolution_percentage = 100
    scene.render.image_settings.file_format = "PNG"
    scene.render.image_settings.color_mode = "RGBA"

    # AgX Filmic Color Management — moody high-contrast exposure!
    scene.view_settings.view_transform = "AgX"
    scene.view_settings.look = "AgX - Punchy"
    scene.view_settings.exposure = -0.35


def build_scene():
    clear_scene()
    col_dragon = bpy.data.collections.new("Dragon")
    col_env = bpy.data.collections.new("Environment")
    col_rig = bpy.data.collections.new("LightingAndCameras")
    for c in (col_dragon, col_env, col_rig):
        bpy.context.scene.collection.children.link(c)

    mats = build_all_materials()
    anchors = build_dragon(mats, col_dragon)
    build_volcanic_environment(mats, col_env)
    setup_world()
    setup_lighting(col_rig)

    # Wider heroic low-angle 3/4 view framing FULL wingspan (both wingtips!) + tail blade + basalt spire + fierce head!
    head_target = anchors["skull_base"] + Vector((0.36, 0.56, 0.02))
    cam_hero = create_camera(
        "Cam_Hero",
        location=(15.4, 21.8, 5.1),
        target=(0.35, -0.35, 5.05),
        lens=35.0,
        fstop=5.6,
        use_dof=True,
        col=col_rig,
    )
    cam_head = create_camera(
        "Cam_HeadCloseup",
        location=(4.2, 6.2, 6.65),
        target=head_target,
        lens=58.0,
        fstop=4.0,
        use_dof=True,
        col=col_rig,
    )
    cam_side = create_camera(
        "Cam_SideProfile",
        location=(18.5, 0.2, 5.2),
        target=(0.0, -0.3, 4.6),
        lens=38.0,
        fstop=8.0,
        use_dof=False,
        col=col_rig,
    )
    cam_feet = create_camera(
        "Cam_FeetCheck",
        location=(5.2, 5.0, 2.2),
        target=(0.0, 0.2, 1.9),
        lens=40.0,
        fstop=8.0,
        use_dof=False,
        col=col_rig,
    )
    bpy.context.scene.camera = cam_hero
    return cam_hero, cam_head, cam_side, cam_feet


def main():
    mode = "draft"
    if "--" in sys.argv:
        args = sys.argv[sys.argv.index("--") + 1:]
        if args:
            mode = args[0]

    cam_hero, cam_head, cam_side, cam_feet = build_scene()

    blend_path = os.path.join(OUT_DIR, "vaelthor_dragon.blend")
    if mode == "final":
        setup_render(samples=160, res_x=1920, res_y=1080)
        bpy.context.scene.camera = cam_hero
        bpy.ops.wm.save_as_mainfile(filepath=blend_path)
        bpy.context.scene.render.filepath = os.path.join(OUT_DIR, "hero_render.png")
        bpy.ops.render.render(write_still=True)
        # Also render a crisp high-res head portrait close-up
        setup_render(samples=128, res_x=1920, res_y=1080)
        bpy.context.scene.camera = cam_head
        bpy.context.scene.render.filepath = os.path.join(OUT_DIR, "detail_head.png")
        bpy.ops.render.render(write_still=True)
    else:
        setup_render(samples=48, res_x=1280, res_y=720)
        bpy.ops.wm.save_as_mainfile(filepath=blend_path)
        for cam, fname in [
            (cam_hero, "draft_hero.png"),
            (cam_head, "draft_head.png"),
            (cam_side, "draft_side.png"),
            (cam_feet, "draft_feet.png"),
        ]:
            bpy.context.scene.camera = cam
            bpy.context.scene.render.filepath = os.path.join(OUT_DIR, fname)
            bpy.ops.render.render(write_still=True)


if __name__ == "__main__":
    main()
