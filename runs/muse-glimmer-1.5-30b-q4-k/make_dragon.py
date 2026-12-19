import bpy, math, os, random
from mathutils import Vector, Quaternion

OUT = os.path.dirname(os.path.abspath(__file__))
BLEND = os.path.join(OUT, "embermaw.blend")
HERO = os.path.join(OUT, "embermaw_hero.png")
random.seed(42)

# ---------- clean scene ----------
bpy.ops.wm.read_factory_settings(use_empty=True)
scene = bpy.context.scene

# ---------- materials ----------
def mat(name, base, rough=0.45, metallic=0.0, emission=None, emission_strength=0.0,
        alpha=1.0, noise=False, double=False):
    m = bpy.data.materials.new(name)
    m.use_nodes = True
    bsdf = m.node_tree.nodes.get("Principled BSDF")
    if noise:
        tree = m.node_tree
        nt = tree.nodes
        coord = nt.new("ShaderNodeTexCoord"); coord.location = (-700, 0)
        mapping = nt.new("ShaderNodeMapping"); mapping.location = (-520, 0)
        mapping.inputs["Scale"].default_value = (5.0, 5.0, 5.0)
        noise = nt.new("ShaderNodeTexNoise"); noise.location = (-320, 0)
        noise.inputs["Scale"].default_value = 5.0
        noise.inputs["Detail"].default_value = 5.0
        noise.inputs["Roughness"].default_value = 0.7
        ramp = nt.new("ShaderNodeValToRGB"); ramp.location = (-120, 0)
        ramp.color_ramp.elements[0].position, ramp.color_ramp.elements[0].color = 0.35, tuple(max(0.0, c*0.45) for c in base) + (1,)
        ramp.color_ramp.elements[1].position, ramp.color_ramp.elements[1].color = 0.65, tuple(min(1.0, c*1.15) for c in base) + (1,)
        tree.links.new(coord.outputs["Object"], mapping.inputs["Vector"])
        tree.links.new(mapping.outputs["Vector"], noise.inputs["Vector"])
        tree.links.new(noise.outputs["Fac"], ramp.inputs["Fac"])
        tree.links.new(ramp.outputs["Color"], bsdf.inputs["Base Color"])
    else:
        bsdf.inputs["Base Color"].default_value = tuple(base) + (1.0,)
    bsdf.inputs["Roughness"].default_value = rough
    bsdf.inputs["Metallic"].default_value = metallic
    if "Alpha" in bsdf.inputs:
        bsdf.inputs["Alpha"].default_value = alpha
    if emission is not None:
        key = "Emission Color" if "Emission Color" in bsdf.inputs else "Emission"
        bsdf.inputs[key].default_value = tuple(emission) + (1.0,)
        if "Emission Strength" in bsdf.inputs:
            bsdf.inputs["Emission Strength"].default_value = emission_strength
    try:
        m.use_backface_culling = False
    except Exception:
        pass
    return m

SCALE   = mat("EmeraldScales", (0.02, 0.22, 0.13), rough=0.32, metallic=0.25, noise=True)
SCALE_D = mat("DeepScales",    (0.01, 0.10, 0.07), rough=0.4,  metallic=0.2, noise=True)
BELLY   = mat("BellyCream",    (0.85, 0.72, 0.45), rough=0.55, metallic=0.0, noise=True)
HORN    = mat("BoneHorn",      (0.88, 0.80, 0.62), rough=0.38, metallic=0.0, noise=True)
CLAW    = mat("ClawIvory",     (0.92, 0.88, 0.74), rough=0.28, metallic=0.05)
MEMBRANE= mat("AmberMembrane",  (0.72, 0.26, 0.06), rough=0.55, metallic=0.0,
              emission=(0.85, 0.22, 0.02), emission_strength=0.22, alpha=0.82, noise=True)
MEMBRANE_IN = mat("MembraneInner", (0.95, 0.55, 0.12), rough=0.5, metallic=0.0,
              emission=(1.0, 0.45, 0.05), emission_strength=0.4, alpha=0.88, noise=True)
DARK    = mat("DarkMouth",     (0.015, 0.005, 0.005), rough=0.7)
EYE     = mat("EyeEmber",      (1.0, 0.55, 0.05), rough=0.2, metallic=0.0,
              emission=(1.0, 0.5, 0.03), emission_strength=6.0)
GOLD    = mat("Gold",          (0.85, 0.6, 0.15), rough=0.25, metallic=1.0)
ROCK    = mat("Basalt",        (0.045, 0.045, 0.055), rough=0.95, metallic=0.0, noise=True)
ROCK_L  = mat("RockLight",     (0.085, 0.075, 0.08), rough=0.9, metallic=0.0, noise=True)
LAVA    = mat("Lava",          (1.0, 0.25, 0.02), rough=0.4,
              emission=(1.0, 0.28, 0.01), emission_strength=4.5)
FIRE_OUT= mat("FireOuter",     (1.0, 0.35, 0.03), rough=0.6,
              emission=(1.0, 0.3, 0.02), emission_strength=1.4, alpha=0.15)
FIRE_IN = mat("FireInner",     (1.0, 0.75, 0.15), rough=0.5,
              emission=(1.0, 0.7, 0.1), emission_strength=2.8, alpha=0.28)
EMBER   = mat("Ember",         (1.0, 0.45, 0.05), rough=0.4,
              emission=(1.0, 0.4, 0.02), emission_strength=5.0)
SMOKE   = mat("Smoke",         (0.25, 0.25, 0.28), rough=1.0, alpha=0.22)

# ---------- helpers ----------
def finish(obj, material=None, sublevel=0):
    if material:
        obj.data.materials.append(material)
    for p in obj.data.polygons:
        p.use_smooth = True
    if sublevel:
        mod = obj.modifiers.new("Smooth", "SUBSURF")
        mod.levels = sublevel
        mod.render_levels = sublevel + 1
        bpy.context.view_layer.objects.active = obj
        obj.select_set(True)
        try:
            bpy.ops.object.modifier_apply(modifier=mod.name)
        except Exception as e:
            print("subdiv apply failed", obj.name, e)
        obj.select_set(False)
    return obj

def sphere(name, loc, scale, material, sublevel=2):
    bpy.ops.mesh.primitive_uv_sphere_add(segments=32, ring_count=24, radius=1.0, location=loc)
    o = bpy.context.active_object; o.name = name
    o.scale = scale
    bpy.context.view_layer.objects.active = o
    bpy.ops.object.transform_apply(location=False, rotation=False, scale=True)
    return finish(o, material, sublevel)

def cone(name, loc, r1, r2, depth, material, direction=None, vertices=12, sublevel=0):
    bpy.ops.mesh.primitive_cone_add(vertices=vertices, radius1=r1, radius2=r2, depth=depth, location=loc)
    o = bpy.context.active_object; o.name = name
    if direction is not None:
        d = Vector(direction).normalized()
        o.rotation_mode = "QUATERNION"
        o.rotation_quaternion = Vector((0, 0, 1)).rotation_difference(d)
    return finish(o, material, sublevel)

def cylinder(name, loc, radius, depth, material, vertices=32, scale=(1, 1, 1)):
    bpy.ops.mesh.primitive_cylinder_add(vertices=vertices, radius=radius, depth=depth, location=loc)
    o = bpy.context.active_object; o.name = name
    o.scale = scale
    bpy.context.view_layer.objects.active = o
    bpy.ops.object.transform_apply(location=False, rotation=False, scale=True)
    return finish(o, material, 0)

def tube(name, points, radii, material, radial=16, sublevel=2):
    pts = [Vector(p) for p in points]
    verts, faces = [], []
    for i, p in enumerate(pts):
        if i == 0: t = pts[1] - pts[0]
        elif i == len(pts) - 1: t = pts[-1] - pts[-2]
        else: t = pts[i+1] - pts[i-1]
        t.normalize()
        ref = Vector((0, 0, 1)) if abs(t.z) < 0.9 else Vector((0, 1, 0))
        n = ref.cross(t).normalized(); b = t.cross(n).normalized()
        for j in range(radial):
            a = 2 * math.pi * j / radial
            verts.append(tuple(p + (n * math.cos(a) + b * math.sin(a)) * radii[i]))
    for i in range(len(pts) - 1):
        for j in range(radial):
            k = (j + 1) % radial
            faces.append((i*radial+j, i*radial+k, (i+1)*radial+k, (i+1)*radial+j))
    # caps
    verts.append(tuple(pts[0])); verts.append(tuple(pts[-1]))
    for j in range(radial):
        faces.append((len(verts)-2, j, (j+1) % radial))
        faces.append((len(verts)-1, (len(pts)-1)*radial + (j+1) % radial, (len(pts)-1)*radial + j))
    mesh = bpy.data.meshes.new(name); mesh.from_pydata(verts, [], faces); mesh.update()
    o = bpy.data.objects.new(name, mesh); bpy.context.collection.objects.link(o)
    return finish(o, material, sublevel)

def loft(name, sections, material, radial=28, sublevel=2):
    """Elliptical rings: sections = (center, ry, rz)."""
    verts, faces = [], []
    for (c, ry, rz) in sections:
        for j in range(radial):
            a = 2 * math.pi * j / radial
            z = math.sin(a) * rz
            if z < 0: z *= 0.85   # slightly flattened belly underside
            verts.append((c[0], c[1] + math.cos(a) * ry, c[2] + z))
    for i in range(len(sections) - 1):
        for j in range(radial):
            k = (j + 1) % radial
            faces.append((i*radial+j, i*radial+k, (i+1)*radial+k, (i+1)*radial+j))
    verts.append(tuple(sections[0][0])); verts.append(tuple(sections[-1][0]))
    for j in range(radial):
        faces.append((len(verts)-2, (j+1) % radial, j))
        faces.append((len(verts)-1, (len(sections)-1)*radial + j, (len(sections)-1)*radial + (j+1) % radial))
    mesh = bpy.data.meshes.new(name); mesh.from_pydata(verts, [], faces); mesh.update()
    o = bpy.data.objects.new(name, mesh); bpy.context.collection.objects.link(o)
    return finish(o, material, sublevel)

def fan(name, outline, material):
    """Centroid fan membrane; flip winding so normal points +Z-ish."""
    pts = [Vector(p) for p in outline]
    cen = sum(pts, Vector()) / len(pts)
    verts = [tuple(cen)] + [tuple(p) for p in pts]
    faces = [(0, i, i+1) for i in range(1, len(pts))]
    faces.append((0, len(pts), 1))
    # Newell normal check
    n = Vector((0, 0, 0))
    for i, p in enumerate(pts):
        q = pts[(i+1) % len(pts)]
        n.x += (p.y - q.y) * (p.z + q.z); n.y += (p.z - q.z) * (p.x + q.x); n.z += (p.x - q.x) * (p.y + q.y)
    if n.z < 0:
        faces = [(a, c, b) for (a, b, c) in faces]
    mesh = bpy.data.meshes.new(name); mesh.from_pydata(verts, [], faces); mesh.update()
    o = bpy.data.objects.new(name, mesh); bpy.context.collection.objects.link(o)
    return finish(o, material, 0)

def look_at(obj, target):
    d = Vector(target) - obj.location
    obj.rotation_mode = "QUATERNION"
    obj.rotation_quaternion = d.to_track_quat("-Z", "Y")

def light(name, typ, loc, energy, color=(1, 1, 1), size=4.0, target=None):
    d = bpy.data.lights.new(name, typ); d.energy = energy; d.color = color
    if typ == "AREA": d.shape = "DISK"; d.size = size
    if typ == "POINT": d.shadow_soft_size = 0.4
    o = bpy.data.objects.new(name, d); bpy.context.collection.objects.link(o); o.location = loc
    if target: look_at(o, target)
    return o

# ---------- world ----------
world = bpy.data.worlds.new("VolcanicDusk"); scene.world = world
world.use_nodes = True
bg = world.node_tree.nodes["Background"]
bg.inputs["Color"].default_value = (0.012, 0.03, 0.038, 1.0)
bg.inputs["Strength"].default_value = 0.22

# ---------- ground & pedestal ----------
ground = cylinder("Ground", (0, 0, -0.25), 6.5, 0.5, ROCK, vertices=64)
for v in ground.data.vertices:
    if v.co.z > 0.2:
        v.co.z += 0.10 * math.sin(v.co.x * 1.3 + 1.0) * math.cos(v.co.y * 1.1 - 0.5) + 0.05 * math.sin(v.co.x * 3.1) * math.sin(v.co.y * 2.7)
ped = cylinder("Pedestal", (0, 0, 0.275), 2.7, 0.55, ROCK_L, vertices=48)
for v in ped.data.vertices:
    if abs(v.co.z) > 0.2 and (v.co.x ** 2 + v.co.y ** 2) > 4.0:
        v.co.z += 0.06 * math.sin(v.co.x * 4.0) * math.cos(v.co.y * 3.6)
ped.data.update()
# lava ring on pedestal rim + cracks on ground
bpy.ops.mesh.primitive_torus_add(major_radius=2.55, minor_radius=0.04, major_segments=64, minor_segments=8, location=(0, 0, 0.56))
finish(bpy.context.active_object, LAVA, 0)
for k in range(6):
    ang = k * 1.05 + 0.3; r = 4.2 + 0.5 * math.sin(k * 2.3)
    bpy.ops.mesh.primitive_cube_add(size=1.0, location=(math.cos(ang) * r, math.sin(ang) * r, 0.04))
    o = bpy.context.active_object; o.name = f"LavaCrack{k}"
    o.scale = (0.75 + 0.25 * k % 2, 0.055, 0.04); o.rotation_euler = (0, 0, ang + math.pi / 2)
    bpy.context.view_layer.objects.active = o
    bpy.ops.object.transform_apply(location=False, rotation=True, scale=True)
    finish(o, LAVA, 0)

# scattered rocks & spires
for k in range(9):
    ang = k * 0.75 + 0.5; r = 4.4 + (k % 3) * 0.9
    x, y = math.cos(ang) * r, math.sin(ang) * r
    if abs(x) < 2.2 and abs(y) < 2.2: continue
    bpy.ops.mesh.primitive_ico_sphere_add(subdivisions=2, radius=1.0, location=(x, y, 0.15))
    o = bpy.context.active_object; o.name = f"Rock{k}"
    s = 0.35 + 0.22 * (k % 3)
    o.scale = (s * (1 + 0.4 * (k % 2)), s * 0.8, s * 0.55)
    bpy.context.view_layer.objects.active = o
    bpy.ops.object.transform_apply(location=False, rotation=False, scale=True)
    for v in o.data.vertices:
        v.co.x += 0.12 * math.sin(v.co.y * 5 + k); v.co.z += 0.10 * math.cos(v.co.x * 4 + k * 2)
    o.data.update(); finish(o, ROCK, 1)
for (x, y, h, r) in [(-5.2, -3.8, 4.6, 1.3), (-4.2, 4.4, 3.4, 1.0), (5.4, 4.2, 3.8, 1.1)]:
    cone(f"Spire{x}", (x, y, h / 2 - 0.2), r, 0.08, h, ROCK, direction=(0.1, 0, 1), vertices=9, sublevel=1)

# gold treasure near hind feet
for k, (x, y) in enumerate([(-1.9, 1.35), (-1.6, 1.55), (-2.2, 1.15), (-1.75, 1.2), (-2.0, 1.45)]):
    sphere(f"GoldCoin{k}", (x, y, 0.62), (0.13, 0.13, 0.04), GOLD, sublevel=1)

# ---------- DRAGON : body ----------
loft("Torso", [
    ((-2.0, 0, 1.52), 0.40, 0.40),
    ((-1.3, 0, 1.50), 0.58, 0.52),
    ((-0.4, 0, 1.58), 0.64, 0.58),
    (( 0.5, 0, 1.68), 0.66, 0.60),
    (( 1.3, 0, 1.90), 0.54, 0.48),
    (( 1.95, 0, 2.32), 0.36, 0.32),
], SCALE)
tube("Neck", [(1.45, 0, 1.98), (1.85, 0, 2.32), (2.25, 0, 2.68)],
     [0.44, 0.36, 0.30], SCALE, radial=20, sublevel=2)

tube("Tail", [(-1.7, 0, 1.52), (-2.5, -0.35, 1.45), (-3.45, -0.75, 1.25),
              (-4.35, -0.95, 1.38), (-5.0, -0.9, 1.72)],
     [0.48, 0.33, 0.22, 0.12, 0.045], SCALE)
# tail fin (spade)
fan("TailFin", [(-4.35, -0.95, 1.55), (-5.15, -1.05, 2.05), (-5.45, -0.85, 1.55),
                (-5.0, -0.8, 1.22), (-4.45, -0.85, 1.32)], MEMBRANE)

# belly plates
for k, (x, z) in enumerate([(-1.15, 1.08), (-0.55, 1.14), (0.05, 1.24), (0.6, 1.38), (1.1, 1.58)]):
    s = sphere(f"BellyPlate{k}", (x, 0, z), (0.32, 0.32, 0.09), BELLY, sublevel=2)
    s.rotation_euler = (0, -0.18, 0)

# dorsal spikes
for k, (x, y, z, d) in enumerate([
        (-1.55, 0, 2.00, (-0.4, 0, 1)), (-0.85, 0, 2.18, (-0.4, 0, 1)),
        (-0.1, 0, 2.24, (-0.4, 0, 1)), (0.6, 0, 2.34, (-0.45, 0, 1)),
        (1.15, 0, 2.52, (-0.5, 0, 1)), (1.6, 0, 2.74, (-0.55, 0, 1)),
        (2.05, 0, 2.98, (-0.6, 0, 1))]):
    cone(f"BackSpike{k}", (x, y, z), 0.12, 0.015, 0.5, HORN, direction=d, vertices=8)
for k, (x, y, z) in enumerate([(-2.6, -0.3, 1.62), (-3.4, -0.68, 1.42), (-4.3, -0.92, 1.55)]):
    cone(f"TailSpike{k}", (x, y, z), 0.09, 0.012, 0.38, HORN, direction=(-0.35, -0.25, 1), vertices=8)

# ---------- head ----------
sphere("Skull", (2.25, 0, 2.75), (0.55, 0.42, 0.38), SCALE)
loft("Snout", [
    ((2.10, 0, 2.82), 0.33, 0.26), ((2.55, 0, 2.78), 0.26, 0.20),
    ((2.95, 0, 2.72), 0.17, 0.12), ((3.30, 0, 2.68), 0.07, 0.06),
], SCALE)
loft("Jaw", [
    ((2.10, 0, 2.48), 0.28, 0.12), ((2.60, 0, 2.42), 0.20, 0.09),
    ((3.10, 0, 2.38), 0.09, 0.05),
], BELLY)
tube("MouthLine", [(2.1, 0, 2.58), (2.65, 0, 2.54), (3.25, 0, 2.52)], [0.032, 0.028, 0.018], DARK, radial=8, sublevel=1)
sphere("Tongue", (2.65, 0, 2.48), (0.40, 0.12, 0.035), mat("Tongue", (0.85, 0.15, 0.2), rough=0.4), sublevel=1)

for side in (1, -1):
    sphere(f"Brow{side}", (2.45, side * 0.38, 2.97), (0.16, 0.12, 0.10), SCALE_D)
    sphere(f"Eye{side}", (2.45, side * 0.37, 2.85), (0.085, 0.06, 0.08), EYE, sublevel=1)
    sphere(f"Pupil{side}", (2.53, side * 0.43, 2.86), (0.04, 0.02, 0.04), DARK, sublevel=0)
    sphere(f"Nostril{side}", (3.22, side * 0.07, 2.68), (0.032, 0.032, 0.032), DARK, sublevel=0)
    cone(f"FangUp{side}", (2.90, side * 0.13, 2.56), 0.045, 0.005, 0.22, CLAW, direction=(0, 0, -1), vertices=8)
    cone(f"FangLow{side}", (2.80, side * 0.11, 2.46), 0.038, 0.005, 0.17, CLAW, direction=(0, 0, 1), vertices=8)
    tube(f"HornBack{side}", [(2.00, side * 0.20, 3.05), (1.65, side * 0.40, 3.35), (1.35, side * 0.50, 3.55)],
         [0.085, 0.05, 0.014], HORN, radial=12, sublevel=2)
    tube(f"HornFront{side}", [(2.40, side * 0.27, 2.98), (2.75, side * 0.44, 3.15), (3.10, side * 0.48, 3.20)],
         [0.065, 0.038, 0.012], HORN, radial=12, sublevel=2)
# neck crest spines
for k, (x, z) in enumerate([(1.85, 2.42), (1.55, 2.12), (1.22, 1.90)]):
    cone(f"NeckCrest{k}", (x, 0, z), 0.11, 0.012, 0.42, HORN, direction=(-0.5, 0, 1), vertices=8)
# throat plates
for k, (x, z) in enumerate([(1.62, 1.82), (1.95, 2.12), (2.22, 2.44)]):
    sphere(f"ThroatPlate{k}", (x, 0, z), (0.24, 0.30, 0.07), BELLY, sublevel=1)

# ---------- legs ----------
def leg(prefix, pts, radii, mat):
    tube(prefix, pts, radii, mat, radial=18, sublevel=2)

for side in (1, -1):
    leg(f"HindLeg{side}",
        [(-1.00, side * 0.60, 1.50), (-1.55, side * 0.95, 1.02), (-1.25, side * 1.05, 0.62)],
        [0.36, 0.26, 0.15], SCALE)
    leg(f"FrontLeg{side}",
        [(1.12, side * 0.50, 1.75), (1.50, side * 0.88, 1.12), (1.40, side * 0.95, 0.62)],
        [0.26, 0.19, 0.12], SCALE)
    for tag, fx, fy in (("Hind", -1.25, side * 1.05), ("Front", 1.40, side * 0.95)):
        sphere(f"{tag}Foot{side}", (fx, fy, 0.58), (0.34, 0.20, 0.08), SCALE_D, sublevel=1)
        sphere(f"{tag}Toe{side}", (fx + 0.30, fy, 0.57), (0.26, 0.12, 0.055), SCALE_D, sublevel=1)
        for k, dy in enumerate((-0.13, 0.0, 0.13)):
            cone(f"{tag}Claw{side}_{k}", (fx + 0.52, fy + dy, 0.57), 0.05, 0.005, 0.30, CLAW,
                 direction=(1, dy * 0.8, 0), vertices=8)

# ---------- wings ----------
def wing(side):
    y = side
    shoulder = (1.05, y * 0.60, 2.05)
    elbow    = (1.35, y * 1.45, 2.22)
    wrist    = (1.90, y * 2.30, 2.55)
    tips = [(2.35, y * 3.85, 2.80), (1.15, y * 4.00, 2.40), (-0.35, y * 3.85, 2.00), (-1.45, y * 3.15, 1.60)]
    outline = [shoulder, elbow, wrist] + tips + [(-1.35, y * 0.52, 1.35), (-0.15, y * 0.58, 1.60)]
    fan(f"WingMembrane{side}", outline, MEMBRANE)
    tube(f"WingArm{side}", [shoulder, elbow, wrist], [0.11, 0.085, 0.055], HORN, radial=12, sublevel=2)
    for k, tip in enumerate(tips):
        tube(f"WingFinger{side}_{k}", [wrist, tip], [0.05, 0.015], HORN, radial=8, sublevel=1)

wing(1); wing(-1)

# ---------- fire breath ----------
cone("FireCore", (3.62, 0, 2.66), 0.11, 0.03, 0.55, FIRE_IN, direction=(1, 0, -0.04), vertices=20)
for k in range(6):
    t = k / 5.0
    sphere(f"Flame{k}", (3.38 + t * 1.25, 0.13 * math.sin(k * 2.3), 2.67 - t * 0.07),
           (0.28 - t * 0.13, 0.11 - t * 0.04, 0.10 - t * 0.04), FIRE_IN if k % 2 == 0 else FIRE_OUT, sublevel=1)
for k in range(3):  # faint smoke beyond the jet
    sphere(f"Smoke{k}", (5.4 + k * 0.5, 0.3 * math.sin(k), 2.7 + k * 0.1),
           (0.45 + k * 0.1, 0.4 + k * 0.08, 0.35), SMOKE, sublevel=1)

# embers in the air
for k in range(26):
    ang = random.uniform(0, math.tau); r = random.uniform(1.0, 5.5)
    sphere(f"Ember{k}", (math.cos(ang) * r, math.sin(ang) * r, random.uniform(0.7, 3.6)),
           (0.026, 0.026, 0.026), EMBER, sublevel=0)

# ---------- lights & camera ----------
light("KeySun", "SUN", (6, -4, 9), 1.9, color=(1.0, 0.85, 0.65))
light("KeyArea", "AREA", (5.5, -5.5, 6.5), 420, color=(1.0, 0.8, 0.55), size=5, target=(0, 0, 1.5))
light("RimArea", "AREA", (-6.5, 3.5, 5.0), 550, color=(0.35, 0.6, 1.0), size=6, target=(0, 0, 1.6))
light("FillArea", "AREA", (-2.0, -6.5, 2.5), 130, color=(0.7, 0.85, 1.0), size=4, target=(1.0, 0, 1.8))
light("FireLight", "POINT", (3.8, 0, 2.65), 90, color=(1.0, 0.45, 0.08))

cam_data = bpy.data.cameras.new("HeroCam"); cam_data.lens = 45; cam_data.clip_start = 0.1; cam_data.clip_end = 100
cam = bpy.data.objects.new("HeroCam", cam_data); bpy.context.collection.objects.link(cam)
cam.location = (7.7, -8.7, 3.85); look_at(cam, (-0.3, 0, 1.5))
scene.camera = cam

# ---------- render settings ----------
scene.render.engine = "CYCLES"
try:
    scene.cycles.device = "CPU"
except Exception:
    pass
scene.cycles.samples = 160
scene.cycles.use_denoising = True
try:
    scene.cycles.denoiser = "OPENIMAGEDENOISE"
except Exception:
    pass
scene.render.resolution_x, scene.render.resolution_y = 1920, 1080
scene.render.resolution_percentage = 100
scene.render.image_settings.file_format = "PNG"
scene.render.image_settings.color_mode = "RGB"
scene.render.filepath = HERO
scene.view_settings.view_transform = "Filmic"
scene.view_settings.look = "Medium High Contrast"
scene.view_settings.exposure = 0.95

bpy.ops.wm.save_as_mainfile(filepath=BLEND)
print("DRAGON objects:", len(bpy.data.objects))
# programmatic bbox check
mn = Vector((1e9,)*3); mx = Vector((-1e9,)*3)
for o in bpy.data.objects:
    if o.type == "MESH":
        for c in o.bound_box:
            w = o.matrix_world @ Vector(c); mn = Vector(map(min, mn, w)); mx = Vector(map(max, mx, w))
print("SCENE_BBOX_MIN", tuple(round(v, 2) for v in mn))
print("SCENE_BBOX_MAX", tuple(round(v, 2) for v in mx))
print("SCENE_BBOX_DIM", tuple(round(v, 2) for v in (mx - mn)))
print("CAMERA", tuple(cam.location), "lens", cam_data.lens)
print("RENDERING", HERO)
bpy.ops.render.render(write_still=True)
bpy.ops.wm.save_as_mainfile(filepath=BLEND)
print("DONE", BLEND, HERO, os.path.getsize(HERO))
