import bpy
import math
import random
import os
from mathutils import Vector
from bpy_extras.object_utils import world_to_camera_view

OUT = "/home/andrew/.t3/projects/the-dragon-test/runs/mistral-5-nano-q3"
random.seed(23)

# Start from a clean scene.
bpy.ops.object.select_all(action='SELECT')
bpy.ops.object.delete(use_global=False)
for datablocks in (bpy.data.meshes, bpy.data.curves, bpy.data.materials, bpy.data.cameras, bpy.data.lights):
    for block in list(datablocks):
        if block.users == 0:
            datablocks.remove(block)

scene = bpy.context.scene
scene.render.engine = 'CYCLES'
scene.cycles.device = 'CPU'
scene.cycles.samples = 64
scene.cycles.use_denoising = True
try:
    scene.cycles.denoiser = 'OPENIMAGEDENOISE'
except Exception:
    pass
scene.cycles.max_bounces = 8
scene.cycles.diffuse_bounces = 3
scene.cycles.glossy_bounces = 4
scene.cycles.transmission_bounces = 4
scene.render.resolution_x = 1600
scene.render.resolution_y = 900
scene.render.resolution_percentage = 100
scene.render.image_settings.file_format = 'PNG'
scene.render.image_settings.color_mode = 'RGB'
scene.render.image_settings.color_depth = '8'
scene.render.film_transparent = False
scene.render.filepath = os.path.join(OUT, 'veyra_emberwing_hero.png')
scene.render.threads_mode = 'AUTO'
try:
    scene.view_settings.look = 'AgX - Medium High Contrast'
except Exception:
    pass
scene.view_settings.exposure = 0.25

# Collections keep the hero asset separate from the set and lighting.
dragon_col = bpy.data.collections.new('VEYRA — dragon asset')
scene.collection.children.link(dragon_col)
set_col = bpy.data.collections.new('Basalt perch and atmosphere')
scene.collection.children.link(set_col)
rig_col = bpy.data.collections.new('Camera and lighting')
scene.collection.children.link(rig_col)


def move_to(obj, col):
    for c in list(obj.users_collection):
        c.objects.unlink(obj)
    col.objects.link(obj)
    return obj


def material(name, color, metallic=0.0, roughness=0.4, emission=None, noise=False, subsurface=0.0):
    mat = bpy.data.materials.new(name)
    mat.use_nodes = True
    nodes = mat.node_tree.nodes
    links = mat.node_tree.links
    bsdf = nodes.get('Principled BSDF')
    bsdf.inputs['Base Color'].default_value = (*color, 1)
    bsdf.inputs['Metallic'].default_value = metallic
    bsdf.inputs['Roughness'].default_value = roughness
    if 'Subsurface Weight' in bsdf.inputs:
        bsdf.inputs['Subsurface Weight'].default_value = subsurface
    if emission:
        bsdf.inputs['Emission Color'].default_value = (*emission[0], 1)
        bsdf.inputs['Emission Strength'].default_value = emission[1]
    if noise:
        tex = nodes.new('ShaderNodeTexNoise')
        tex.inputs['Scale'].default_value = 24
        tex.inputs['Detail'].default_value = 3
        tex.inputs['Roughness'].default_value = 0.7
        ramp = nodes.new('ShaderNodeValToRGB')
        ramp.color_ramp.elements[0].position = 0.18
        ramp.color_ramp.elements[0].color = (*[c * 0.55 for c in color], 1)
        ramp.color_ramp.elements[1].position = 0.82
        ramp.color_ramp.elements[1].color = (*[min(1, c * 1.45 + 0.015) for c in color], 1)
        links.new(tex.outputs['Fac'], ramp.inputs['Fac'])
        links.new(ramp.outputs['Color'], bsdf.inputs['Base Color'])
        bump = nodes.new('ShaderNodeBump')
        bump.inputs['Strength'].default_value = 0.28
        bump.inputs['Distance'].default_value = 0.075
        links.new(tex.outputs['Fac'], bump.inputs['Height'])
        links.new(bump.outputs['Normal'], bsdf.inputs['Normal'])
    return mat

scale_mat = material('Obsidian teal scales', (0.025, 0.16, 0.17), 0.38, 0.31, noise=True)
scale_light = material('Copper scale highlights', (0.24, 0.12, 0.055), 0.48, 0.3, noise=True)
belly_mat = material('Warm bronze belly plates', (0.38, 0.16, 0.065), 0.42, 0.36, noise=True)
membrane_mat = material('Smoke violet wing membrane', (0.16, 0.035, 0.19), 0.12, 0.43, noise=True, subsurface=0.08)
horn_mat = material('Antique gold horns', (0.62, 0.39, 0.16), 0.32, 0.27, noise=True)
claw_mat = material('Ivory claws and teeth', (0.82, 0.72, 0.52), 0.12, 0.25)
dark_mat = material('Deep mouth and nostrils', (0.008, 0.012, 0.018), 0.1, 0.5)
eye_mat = material('Cyan dragonfire eyes', (0.02, 0.65, 0.8), 0.15, 0.18, emission=((0.02, 0.8, 1.0), 5.0))
pupil_mat = material('Vertical slit pupils', (0.002, 0.004, 0.006), 0.0, 0.22)
rock_mat = material('Basalt', (0.055, 0.065, 0.075), 0.15, 0.72, noise=True)
ground_mat = material('Midnight ground', (0.018, 0.025, 0.04), 0.05, 0.82, noise=True)
ember_mat = material('Ember glow', (1.0, 0.16, 0.025), 0.0, 0.3, emission=((1.0, 0.12, 0.015), 4.0))


def smooth(obj):
    if obj.type == 'MESH':
        for p in obj.data.polygons:
            p.use_smooth = True
    return obj


def ellipsoid(name, loc, scale, mat, col=dragon_col, segments=48, rings=32, rotation=None):
    bpy.ops.mesh.primitive_uv_sphere_add(segments=segments, ring_count=rings, location=loc)
    obj = bpy.context.object
    obj.name = name
    obj.scale = scale
    if rotation:
        obj.rotation_euler = rotation
    obj.data.materials.append(mat)
    move_to(obj, col)
    smooth(obj)
    return obj


def tube(name, points, radii, mat, col=dragon_col, sides=16, subdiv=1):
    points = [Vector(p) for p in points]
    verts = []
    faces = []
    for i, p in enumerate(points):
        if i == 0:
            tangent = (points[1] - p).normalized()
        elif i == len(points) - 1:
            tangent = (p - points[i - 1]).normalized()
        else:
            tangent = (points[i + 1] - points[i - 1]).normalized()
        ref = Vector((0, 0, 1))
        if abs(tangent.dot(ref)) > 0.94:
            ref = Vector((0, 1, 0))
        u = tangent.cross(ref).normalized()
        v = tangent.cross(u).normalized()
        r = radii[i]
        for j in range(sides):
            a = 2 * math.pi * j / sides
            verts.append(tuple(p + r * (math.cos(a) * u + math.sin(a) * v)))
    for i in range(len(points) - 1):
        for j in range(sides):
            a = i * sides + j
            b = i * sides + (j + 1) % sides
            c = (i + 1) * sides + (j + 1) % sides
            d = (i + 1) * sides + j
            faces.append((a, b, c, d))
    faces.append(tuple(reversed(range(sides))))
    faces.append(tuple((len(points) - 1) * sides + j for j in range(sides)))
    mesh = bpy.data.meshes.new(name + ' mesh')
    mesh.from_pydata(verts, [], faces)
    mesh.update()
    obj = bpy.data.objects.new(name, mesh)
    col.objects.link(obj)
    obj.data.materials.append(mat)
    smooth(obj)
    if subdiv:
        mod = obj.modifiers.new('Organic surface', 'SUBSURF')
        mod.levels = subdiv
        mod.render_levels = subdiv
    return obj


def curve_tube(name, points, radii, base_radius, mat, col=dragon_col, bezier=True):
    curve = bpy.data.curves.new(name + ' curve', 'CURVE')
    curve.dimensions = '3D'
    curve.resolution_u = 16
    curve.bevel_depth = base_radius
    curve.bevel_resolution = 4
    curve.fill_mode = 'FULL'
    if bezier:
        spline = curve.splines.new('BEZIER')
        spline.bezier_points.add(len(points) - 1)
        for i, (p, r) in enumerate(zip(points, radii)):
            bp = spline.bezier_points[i]
            bp.co = p
            bp.handle_left_type = 'AUTO'
            bp.handle_right_type = 'AUTO'
            bp.radius = r
    else:
        spline = curve.splines.new('POLY')
        spline.points.add(len(points) - 1)
        for i, (p, r) in enumerate(zip(points, radii)):
            spline.points[i].co = (*p, 1)
            spline.points[i].radius = r
    obj = bpy.data.objects.new(name, curve)
    col.objects.link(obj)
    obj.data.materials.append(mat)
    return obj


def spike(name, base, direction, length, radius, mat=horn_mat, col=dragon_col):
    base = Vector(base)
    direction = Vector(direction).normalized()
    return curve_tube(name, [base, base + direction * length * 0.48, base + direction * length],
                      [1.0, 0.62, 0.025], radius, mat, col)


# Continuous torso and neck, with a tapered tail.
body_points = [
    (0, 2.9, 2.75), (0, 2.0, 3.05), (0, 0.8, 3.35),
    (0, -0.35, 3.75), (0, -1.15, 4.25), (0, -1.75, 4.75),
    (0, -2.05, 5.05)
]
body_radii = [0.62, 0.92, 1.18, 1.12, 0.88, 0.68, 0.58]
tube('Torso and neck', body_points, body_radii, scale_mat, sides=24, subdiv=2)

# Tail curls around the perch rather than disappearing behind the body.
tail_points = [
    (0, 2.75, 2.75), (0, 3.8, 2.15), (0.65, 4.8, 1.45),
    (1.8, 5.35, 1.0), (3.0, 5.0, 0.85), (3.75, 4.0, 0.95),
    (3.85, 3.0, 1.25), (3.45, 2.35, 1.45)
]
tail_radii = [0.62, 0.52, 0.43, 0.34, 0.27, 0.21, 0.15, 0.08]
tube('Curled tail', tail_points, tail_radii, scale_mat, sides=20, subdiv=2)

# Belly armor: overlapping bronze plates follow the underside of the torso.
for i in range(9):
    y = -1.25 + i * 0.43
    z = 3.0 + 0.32 * math.sin(i * 0.42)
    xscale = 0.72 - i * 0.025
    ellipsoid('Bronze belly plate %02d' % i, (0, y, z),
              (xscale, 0.29, 0.105), belly_mat, segments=32, rings=16,
              rotation=(math.radians(8), 0, 0))

# Dorsal spines and smaller side rows.
for i in range(10):
    y = -1.45 + i * 0.47
    z = 4.95 - i * 0.16
    r = 0.19 - i * 0.009
    spike('Dorsal spine %02d' % i, (0, y, z), (0, 0.32, 1), 0.62 - i * 0.025, r, horn_mat)
for side in (-1, 1):
    for i in range(7):
        y = -0.9 + i * 0.48
        z = 4.25 - i * 0.13
        spike('Side scale ridge', (side * 0.72, y, z), (side * 0.35, 0.15, 0.8),
              0.32, 0.105, scale_light)

# Head, muzzle, jaw, and facial features.
ellipsoid('Skull', (0, -2.55, 5.25), (0.86, 1.0, 0.76), scale_mat,
          rotation=(math.radians(8), 0, 0))
ellipsoid('Muzzle', (0, -3.35, 5.02), (0.66, 0.88, 0.43), scale_mat,
          rotation=(math.radians(-5), 0, 0))
ellipsoid('Lower jaw', (0, -3.28, 4.72), (0.61, 0.82, 0.25), belly_mat,
          rotation=(math.radians(-8), 0, 0))
ellipsoid('Nose bridge', (0, -3.92, 5.12), (0.46, 0.38, 0.28), scale_mat)
for side in (-1, 1):
    ellipsoid('Nostril', (side * 0.25, -4.22, 5.13), (0.085, 0.055, 0.052), dark_mat,
              segments=24, rings=16)
    # Eye socket, glowing eye, and a vertical slit pupil.
    ellipsoid('Eye socket', (side * 0.69, -3.02, 5.48), (0.25, 0.19, 0.22), dark_mat,
              segments=32, rings=24)
    ellipsoid('Cyan eye', (side * 0.79, -3.12, 5.49), (0.13, 0.15, 0.135), eye_mat,
              segments=32, rings=24)
    ellipsoid('Slit pupil', (side * 0.895, -3.16, 5.49), (0.035, 0.065, 0.105), pupil_mat,
              segments=24, rings=16)
    curve_tube('Brow ridge', [(side * 0.42, -3.18, 5.72), (side * 0.72, -3.12, 5.78),
                              (side * 0.88, -2.92, 5.65)], [1, 0.85, 0.35], 0.105, scale_light)
    # Cheek horns sweep back from the jaw.
    curve_tube('Cheek horn', [(side * 0.62, -2.55, 5.05), (side * 0.95, -2.0, 5.18),
                              (side * 1.12, -1.45, 5.35)], [1, 0.72, 0.025], 0.16, horn_mat)
    # Small teeth along the visible mouth line.
    for j in range(5):
        y = -3.72 - j * 0.12
        x = side * (0.48 - j * 0.035)
        spike('Tooth', (x, y, 4.88), (0, -0.08, -1), 0.22 - j * 0.018, 0.055, claw_mat)

curve_tube('Mouth line', [(-0.55, -3.72, 4.86), (0, -4.12, 4.82), (0.55, -3.72, 4.86)],
           [0.7, 1, 0.7], 0.035, dark_mat)

# Large swept horns and a central crest.
for side in (-1, 1):
    curve_tube('Main swept horn', [(side * 0.43, -2.05, 5.78), (side * 0.68, -1.45, 6.28),
                                   (side * 0.88, -0.72, 6.52), (side * 0.82, 0.02, 6.35)],
               [1, 0.82, 0.48, 0.025], 0.23, horn_mat)
curve_tube('Forehead crest', [(0, -2.35, 5.88), (0, -1.85, 6.35), (0, -1.25, 6.55)],
           [1, 0.65, 0.025], 0.16, horn_mat)

# Legs, feet, toes, and claws.
for side in (-1, 1):
    tube('Front leg', [(side * 0.72, -0.72, 3.55), (side * 1.0, -1.0, 2.75),
                       (side * 1.08, -1.42, 1.75), (side * 1.0, -1.82, 1.0)],
         [0.43, 0.38, 0.28, 0.22], scale_mat, sides=16, subdiv=2)
    ellipsoid('Front foot', (side * 1.0, -2.0, 0.88), (0.36, 0.52, 0.22), scale_mat,
              segments=32, rings=20)
    for toe in (-1, 0, 1):
        x = side * 1.0 + toe * 0.18
        tube('Front toe', [(x, -2.12, 0.86), (x, -2.48, 0.76), (x, -2.72, 0.72)],
             [0.12, 0.1, 0.075], scale_mat, sides=12, subdiv=1)
        spike('Front claw', (x, -2.68, 0.74), (0, -1, -0.18), 0.32, 0.09, claw_mat)
    tube('Hind leg', [(side * 0.72, 1.45, 2.85), (side * 1.12, 1.75, 1.85),
                      (side * 1.25, 1.25, 1.05), (side * 1.18, 0.72, 0.82)],
         [0.5, 0.42, 0.3, 0.22], scale_mat, sides=16, subdiv=2)
    ellipsoid('Hind foot', (side * 1.18, 0.48, 0.78), (0.38, 0.52, 0.22), scale_mat,
              segments=32, rings=20)
    for toe in (-1, 0, 1):
        x = side * 1.18 + toe * 0.18
        tube('Hind toe', [(x, 0.35, 0.78), (x, -0.02, 0.7), (x, -0.25, 0.68)],
             [0.12, 0.1, 0.075], scale_mat, sides=12, subdiv=1)
        spike('Hind claw', (x, -0.22, 0.7), (0, -1, -0.18), 0.32, 0.09, claw_mat)

# Wing membranes are grids with a scalloped trailing edge and a slight billow.
def wing_point(side, u, v):
    root = Vector((side * 0.72, 0.0, 4.05))
    tip = Vector((side * 6.35, 0.55, 7.0))
    root_low = Vector((side * 1.0, 0.82, 3.25))
    lead = root.lerp(tip, u) + Vector((0, 0, 0.32 * math.sin(math.pi * u)))
    trail = root_low.lerp(tip, u) + Vector((side * 0.42 * math.sin(math.pi * u),
                                            0.28 * math.sin(math.pi * u),
                                            -0.95 * math.sin(math.pi * u)))
    if u > 0.999:
        trail += Vector((side * 0.06, 0, -0.06))
    p = lead.lerp(trail, v)
    p.y += 0.24 * math.sin(math.pi * u) * math.sin(math.pi * v)
    p.z += 0.1 * math.sin(math.pi * u) * math.sin(math.pi * v)
    return p


def make_wing(side):
    nu, nv = 28, 12
    verts = []
    faces = []
    for i in range(nu + 1):
        u = i / nu
        for j in range(nv + 1):
            verts.append(tuple(wing_point(side, u, j / nv)))
    for i in range(nu):
        for j in range(nv):
            a = i * (nv + 1) + j
            b = a + 1
            c = (i + 1) * (nv + 1) + j + 1
            d = (i + 1) * (nv + 1) + j
            faces.append((a, b, c, d))
    mesh = bpy.data.meshes.new('Wing membrane mesh')
    mesh.from_pydata(verts, [], faces)
    mesh.update()
    obj = bpy.data.objects.new('Wing membrane', mesh)
    dragon_col.objects.link(obj)
    obj.data.materials.append(membrane_mat)
    smooth(obj)
    sub = obj.modifiers.new('Soft membrane', 'SUBSURF')
    sub.levels = 1
    sub.render_levels = 1
    solid = obj.modifiers.new('Membrane thickness', 'SOLIDIFY')
    solid.thickness = 0.035
    solid.offset = 0
    # Leading-edge bone.
    root = Vector((side * 0.72, 0.0, 4.05))
    tip = Vector((side * 6.35, 0.55, 7.0))
    curve_tube('Wing leading bone', [root, root.lerp(tip, 0.35) + Vector((0, 0, 0.25)),
                                     root.lerp(tip, 0.7) + Vector((0, 0, 0.25)), tip],
               [1, 0.9, 0.62, 0.12], 0.14, scale_light)
    # Radiating finger bones and fine veins.
    for k, u in enumerate((0.28, 0.46, 0.64, 0.8, 0.92)):
        end = wing_point(side, u, 1.0)
        start = Vector((side * 0.82, 0.02, 4.0))
        mid = start.lerp(end, 0.52) + Vector((0, -0.04, 0.12))
        curve_tube('Wing finger bone', [start, mid, end], [1, 0.72, 0.12], 0.095, scale_light)
        curve_tube('Fine membrane vein', [start + Vector((0, -0.045, 0)),
                                          mid + Vector((0, -0.045, 0)),
                                          end + Vector((0, -0.045, 0))],
                   [0.7, 0.55, 0.08], 0.025, horn_mat)
    spike('Wing tip claw', tip, (side * 0.4, -0.1, 0.35), 0.42, 0.12, horn_mat)

make_wing(-1)
make_wing(1)

# A few raised scale plates catch the key light along the visible flank.
for side in (-1, 1):
    for row in range(4):
        for j in range(7):
            y = -0.65 + j * 0.43 + row * 0.08
            z = 3.65 - row * 0.22 + 0.12 * math.sin(j)
            x = side * (0.88 - row * 0.07)
            ellipsoid('Raised flank scale', (x, y, z), (0.105, 0.16, 0.055),
                      scale_light, segments=20, rings=12,
                      rotation=(0, math.radians(side * 18), 0))

# Tail spines and a spade at the tip.
for i in range(7):
    p = Vector(tail_points[min(i + 1, len(tail_points) - 1)])
    spike('Tail spine', p + Vector((0, 0, 0.25)), (0, 0.25, 1), 0.38 - i * 0.025,
          0.12 - i * 0.008, horn_mat)
spade_verts = [(3.45, 2.35, 1.45), (3.1, 1.85, 1.5), (3.45, 1.55, 1.45),
               (3.8, 1.85, 1.5), (3.45, 1.85, 1.65)]
spade_faces = [(0, 1, 4), (1, 2, 4), (2, 3, 4), (3, 0, 4), (0, 3, 2, 1)]
mesh = bpy.data.meshes.new('Tail spade mesh')
mesh.from_pydata(spade_verts, [], spade_faces)
mesh.update()
spade = bpy.data.objects.new('Tail spade', mesh)
dragon_col.objects.link(spade)
spade.data.materials.append(membrane_mat)
solid = spade.modifiers.new('Spade thickness', 'SOLIDIFY')
solid.thickness = 0.08

# Basalt perch and ground.
bpy.ops.mesh.primitive_ico_sphere_add(subdivisions=3, radius=1, location=(0, 1.0, -0.15))
rock = bpy.context.object
rock.name = 'Jagged basalt perch'
for v in rock.data.vertices:
    v.co *= random.uniform(0.86, 1.14)
rock.scale = (4.1, 4.4, 0.85)
rock.data.materials.append(rock_mat)
move_to(rock, set_col)
smooth(rock)
for i, (loc, scale) in enumerate([((-3.4, 2.0, -0.1), (1.2, 1.5, 0.65)),
                                  ((3.5, 2.8, -0.15), (1.4, 1.1, 0.7)),
                                  ((-1.8, 4.0, -0.2), (1.0, 1.3, 0.55))]):
    bpy.ops.mesh.primitive_ico_sphere_add(subdivisions=2, radius=1, location=loc)
    obj = bpy.context.object
    obj.name = 'Basalt fragment'
    obj.scale = scale
    obj.data.materials.append(rock_mat)
    move_to(obj, set_col)
    smooth(obj)
bpy.ops.mesh.primitive_plane_add(size=200, location=(0, 0, -0.65))
ground = bpy.context.object
ground.name = 'Midnight ground'
ground.data.materials.append(ground_mat)
move_to(ground, set_col)

# Sparse embers add depth without obscuring the silhouette.
for i in range(18):
    x = random.uniform(-5.5, 5.5)
    y = random.uniform(-1.5, 4.5)
    z = random.uniform(1.0, 7.5)
    ellipsoid('Floating ember', (x, y, z), (0.025, 0.025, 0.025), ember_mat,
              col=set_col, segments=12, rings=8)

# World and cinematic lighting.
world = bpy.data.worlds.new('Midnight blue world')
scene.world = world
world.use_nodes = True
world.node_tree.nodes['Background'].inputs['Color'].default_value = (0.018, 0.035, 0.075, 1)
world.node_tree.nodes['Background'].inputs['Strength'].default_value = 0.32


def area_light(name, loc, energy, color, size, target):
    data = bpy.data.lights.new(name, 'AREA')
    data.energy = energy
    data.color = color
    data.shape = 'DISK'
    data.size = size
    obj = bpy.data.objects.new(name, data)
    rig_col.objects.link(obj)
    obj.location = loc
    obj.rotation_euler = (Vector(target) - obj.location).to_track_quat('-Z', 'Y').to_euler()
    return obj

area_light('Warm key', (4, -7, 11), 1900, (1.0, 0.72, 0.46), 7, (0, -1, 3.5))
area_light('Cool fill', (-6, -4, 7), 1250, (0.32, 0.65, 1.0), 6, (0, 0, 3.5))
area_light('Cyan rim', (2, 6, 10), 2300, (0.35, 0.8, 1.0), 5, (0, 1, 4))
area_light('Copper rim', (-4, 3, 6), 1100, (1.0, 0.32, 0.12), 4, (0, 1, 3))

# Camera: a three-quarter front view keeps the face and both wings readable.
cam_data = bpy.data.cameras.new('Hero camera')
cam = bpy.data.objects.new('Hero camera', cam_data)
rig_col.objects.link(cam)
scene.camera = cam
target = Vector((0, 0.45, 3.75))
direction = Vector((10, -20, 7.5)).normalized()
cam.location = target + direction * 25
cam.rotation_euler = (target - cam.location).to_track_quat('-Z', 'Y').to_euler()
cam_data.lens = 50
cam_data.sensor_width = 36
cam_data.clip_end = 300

# Automatically fit every dragon component with a safe margin.
bpy.context.view_layer.update()
for attempt in range(12):
    bpy.context.view_layer.update()
    coords = []
    for obj in dragon_col.objects:
        if obj.type not in {'MESH', 'CURVE'}:
            continue
        for corner in obj.bound_box:
            coords.append(obj.matrix_world @ Vector(corner))
    projected = [world_to_camera_view(scene, cam, p) for p in coords]
    min_x = min(p.x for p in projected)
    max_x = max(p.x for p in projected)
    min_y = min(p.y for p in projected)
    max_y = max(p.y for p in projected)
    print('FRAMING attempt=%d x=[%.3f, %.3f] y=[%.3f, %.3f]' %
          (attempt, min_x, max_x, min_y, max_y), flush=True)
    if min_x >= 0.055 and max_x <= 0.945 and min_y >= 0.06 and max_y <= 0.94:
        break
    cam.location = target + direction * (25 * (1.12 ** (attempt + 1)))
    cam.rotation_euler = (target - cam.location).to_track_quat('-Z', 'Y').to_euler()

# Store useful metadata in the .blend file.
scene['asset_name'] = 'Veyra, the Emberwing'
scene['description'] = 'A dark-teal dragon with copper scales, cyan eyes, and smoke-violet wings on a basalt perch.'
scene['hero_render'] = scene.render.filepath

# Save before rendering so the editable scene is preserved even if rendering is interrupted.
bpy.ops.wm.save_as_mainfile(filepath=os.path.join(OUT, 'veyra_emberwing.blend'))
print('SCENE_CHECK objects=%d dragon_objects=%d camera=%s' %
      (len(scene.objects), len(dragon_col.objects), cam.name), flush=True)
print('RENDER_START ' + scene.render.filepath, flush=True)
bpy.ops.render.render(write_still=True)
print('RENDER_DONE ' + scene.render.filepath, flush=True)
