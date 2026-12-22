# ============================================================================
#  "VESPERION, THE EMBER WYRM"  —  procedural dragon, built from scratch
#  Runs headless:  blender -b -P make_dragon.py
#  All outputs are written next to this script (runs/qwen4-surgical-v0.4/)
# ============================================================================
import bpy, bmesh, math, random, os, sys
import addon_utils
from mathutils import Vector, Matrix, Quaternion, Euler

# start from a truly empty scene (no factory Cube/Camera/Light)
bpy.ops.wm.read_factory_settings(use_empty=True)
addon_utils.enable('cycles', default_set=True, persistent=True)

random.seed(11)
OUT = os.path.dirname(os.path.abspath(__file__))
BLEND_PATH = os.path.join(OUT, "vesperion_the_ember_wyrm.blend")
PNG_PATH   = os.path.join(OUT, "vesperion_hero.png")

# ----------------------------------------------------------------------------
#  small helpers
# ----------------------------------------------------------------------------
def link(obj):
    bpy.context.collection.objects.link(obj)
    return obj

def cr_point(p0, p1, p2, p3, t):
    """Catmull-Rom interpolation (uniform). Works for Vectors or floats."""
    t2 = t * t; t3 = t2 * t
    return 0.5 * ((2*p1) + (-p0 + p2)*t + (2*p0 - 5*p1 + 4*p2 - p3)*t2
                  + (-p0 + 3*p1 - 3*p2 + p3)*t3)

def cr_samples(vals, per_seg):
    """Dense Catmull-Rom samples through a list of Vectors (or floats)."""
    n = len(vals)
    out = []
    for i in range(n - 1):
        p0 = vals[max(i-1, 0)]; p1 = vals[i]
        p2 = vals[i+1];         p3 = vals[min(i+2, n-1)]
        for j in range(per_seg):
            out.append(cr_point(p0, p1, p2, p3, j / per_seg))
    out.append(vals[-1])
    return out

def quad_bezier(p0, p1, p2, n):
    out = []
    for i in range(n):
        t = i / (n - 1)
        out.append((1-t)**2 * p0 + 2*(1-t)*t * p1 + t*t * p2)
    return out

def poly_curve(name, pts, radii, bevel=1.0, res=8, smooth=True):
    cu = bpy.data.curves.new(name, 'CURVE')
    cu.dimensions = '3D'
    cu.bevel_depth = bevel
    cu.bevel_resolution = res
    cu.use_fill_caps = True
    sp = cu.splines.new('POLY')
    sp.points.add(len(pts) - 1)
    for i, (p, r) in enumerate(zip(pts, radii)):
        sp.points[i].co = (p[0], p[1], p[2], 1.0)
        sp.points[i].radius = r
    sp.use_smooth = smooth
    obj = bpy.data.objects.new(name, cu)
    return link(obj)

def bezier_curve(name, pts, radii, res=8, smooth=True):
    cu = bpy.data.curves.new(name, 'CURVE')
    cu.dimensions = '3D'
    cu.bevel_depth = 1.0
    cu.bevel_resolution = res
    cu.use_fill_caps = True
    sp = cu.splines.new('BEZIER')
    sp.bezier_points.add(len(pts) - 1)
    for i, (p, r) in enumerate(zip(pts, radii)):
        bp = sp.bezier_points[i]
        bp.co = (p[0], p[1], p[2])
        bp.handle_left_type = 'AUTO'
        bp.handle_right_type = 'AUTO'
        bp.radius = r
    sp.use_smooth = smooth
    obj = bpy.data.objects.new(name, cu)
    return link(obj)

def mesh_from(name, verts, faces, smooth=True):
    me = bpy.data.meshes.new(name)
    me.from_pydata([tuple(v) for v in verts], [], faces)
    me.update()
    bm = bmesh.new(); bm.from_mesh(me)
    bmesh.ops.recalc_face_normals(bm, faces=bm.faces)
    bm.to_mesh(me); bm.free()
    if smooth:
        for p in me.polygons: p.use_smooth = True
    obj = bpy.data.objects.new(name, me)
    return link(obj)

def basis_matrix(pos, xa, ya, za):
    m = Matrix.Identity(4)
    m[0][0], m[0][1], m[0][2] = xa.x, ya.x, za.x
    m[1][0], m[1][1], m[1][2] = xa.y, ya.y, za.y
    m[2][0], m[2][1], m[2][2] = xa.z, ya.z, za.z
    m[0][3], m[1][3], m[2][3] = pos.x, pos.y, pos.z
    return m

def trs(pos, quat, scale):
    return Matrix.Translation(pos) @ quat.to_matrix().to_4x4() @ \
           Matrix.Diagonal((scale[0], scale[1], scale[2], 1.0))

def quat_to(d):
    """rotation quaternion that maps +Z onto direction d"""
    return Vector((0, 0, 1)).rotation_difference(Vector(d).normalized())

# ----------------------------------------------------------------------------
#  shared primitive meshes (instanced everywhere)
# ----------------------------------------------------------------------------
def unit_icosphere(name, subdiv=2):
    bm = bmesh.new()
    bmesh.ops.create_icosphere(bm, subdivisions=subdiv, radius=1.0)
    me = bpy.data.meshes.new(name)
    bm.to_mesh(me); bm.free()
    for p in me.polygons: p.use_smooth = True
    return me

def unit_cone(name, verts=10):
    bm = bmesh.new()
    bmesh.ops.create_cone(bm, cap_ends=True, cap_tris=False, segments=verts,
                          radius1=1.0, radius2=0.0, depth=1.0)
    # move so base sits at z=0, apex at z=1
    bmesh.ops.translate(bm, verts=bm.verts, vec=(0, 0, 0.5))
    me = bpy.data.meshes.new(name)
    bm.to_mesh(me); bm.free()
    for p in me.polygons: p.use_smooth = True
    return me

def unit_cube(name):
    bm = bmesh.new()
    bmesh.ops.create_cube(bm, size=1.0)
    me = bpy.data.meshes.new(name)
    bm.to_mesh(me); bm.free()
    return me

SPH  = unit_icosphere("sph", 2)
SPH1 = unit_icosphere("sph1", 1)
CONE = unit_cone("cone", 10)
CUBE = unit_cube("cube")

def set_obj_mat(obj, mat):
    """object-linked material slot (mesh data may be shared between objects)"""
    if len(obj.material_slots) == 0:
        obj.data.materials.append(None)
    obj.material_slots[0].link = 'OBJECT'
    obj.material_slots[0].material = mat

def sphere(name, me, matrix, mat):
    obj = bpy.data.objects.new(name, me)
    obj.matrix_world = matrix
    set_obj_mat(obj, mat)
    link(obj)
    return obj

def cone_at(name, matrix, mat, verts=10):
    me = CONE if verts == 10 else unit_cone(name + "_m", verts)
    obj = bpy.data.objects.new(name, me)
    obj.matrix_world = matrix
    set_obj_mat(obj, mat)
    link(obj)
    return obj

# ----------------------------------------------------------------------------
#  materials
# ----------------------------------------------------------------------------
def new_mat(name):
    m = bpy.data.materials.new(name)
    nt = m.node_tree
    for n in list(nt.nodes):
        if n.type != 'OUTPUT_MATERIAL':
            nt.nodes.remove(n)
    out = nt.nodes['Material Output']
    return m, nt, out

def principled(nt, out, **kw):
    p = nt.nodes.new('ShaderNodeBsdfPrincipled')
    for k, v in kw.items():
        if k in p.inputs:
            p.inputs[k].default_value = v
    nt.links.new(p.outputs['BSDF'], out.inputs['Surface'])
    return p

def emission_mat(name, color, strength):
    m, nt, out = new_mat(name)
    e = nt.nodes.new('ShaderNodeEmission')
    e.inputs['Color'].default_value = (*color, 1)
    e.inputs['Strength'].default_value = strength
    nt.links.new(e.outputs['Emission'], out.inputs['Surface'])
    return m

# --- dragon scales: deep blue-teal, iridescent facing sheen, voronoi bump ---
mat_scales, nt, out = new_mat("DragonScales")
p = principled(nt, out)
p.inputs['Metallic'].default_value = 0.35
p.inputs['Roughness'].default_value = 0.30
p.inputs['Coat Weight'].default_value = 0.5
p.inputs['Coat Roughness'].default_value = 0.12
tc = nt.nodes.new('ShaderNodeTexCoord')
noise = nt.nodes.new('ShaderNodeTexNoise')
noise.inputs['Scale'].default_value = 2.2
noise.inputs['Detail'].default_value = 6
ramp = nt.nodes.new('ShaderNodeValToRGB')
ramp.color_ramp.elements[0].position = 0.35
ramp.color_ramp.elements[0].color = (0.010, 0.022, 0.038, 1)   # abyss blue
ramp.color_ramp.elements[1].position = 0.75
ramp.color_ramp.elements[1].color = (0.030, 0.016, 0.055, 1)   # violet-black
nt.links.new(tc.outputs['Object'], noise.inputs['Vector'])
nt.links.new(noise.outputs['Fac'], ramp.inputs['Fac'])
nt.links.new(ramp.outputs['Color'], p.inputs['Base Color'])
# iridescent rim via layer weight facing
lw = nt.nodes.new('ShaderNodeLayerWeight')
lw.inputs['Blend'].default_value = 0.35
iramp = nt.nodes.new('ShaderNodeValToRGB')
iramp.color_ramp.elements[0].position = 0.4
iramp.color_ramp.elements[0].color = (0, 0, 0, 1)
iramp.color_ramp.elements[1].position = 1.0
iramp.color_ramp.elements[1].color = (0.05, 0.10, 0.16, 1)
mixc = nt.nodes.new('ShaderNodeMix')
mixc.data_type = 'RGBA'
mixc.blend_type = 'ADD'
mixc.inputs['Factor'].default_value = 1.0
nt.links.new(lw.outputs['Facing'], iramp.inputs['Fac'])
nt.links.new(ramp.outputs['Color'], mixc.inputs['A'])
nt.links.new(iramp.outputs['Color'], mixc.inputs['B'])
nt.links.new(mixc.outputs['Result'], p.inputs['Base Color'])
# scale bump: voronoi distance-to-edge
vor = nt.nodes.new('ShaderNodeTexVoronoi')
vor.feature = 'DISTANCE_TO_EDGE'
vor.inputs['Scale'].default_value = 85.0
vramp = nt.nodes.new('ShaderNodeValToRGB')
vramp.color_ramp.elements[0].position = 0.0
vramp.color_ramp.elements[1].position = 0.12
bump = nt.nodes.new('ShaderNodeBump')
bump.inputs['Strength'].default_value = 0.28
nt.links.new(tc.outputs['Object'], vor.inputs['Vector'])
nt.links.new(vor.outputs['Distance'], vramp.inputs['Fac'])
nt.links.new(vramp.outputs['Color'], bump.inputs['Height'])
nt.links.new(bump.outputs['Normal'], p.inputs['Normal'])

# --- molten gold belly ---
mat_gold, nt, out = new_mat("BellyGold")
p = principled(nt, out)
p.inputs['Base Color'].default_value = (0.72, 0.42, 0.10, 1)
p.inputs['Metallic'].default_value = 0.9
p.inputs['Roughness'].default_value = 0.26
p.inputs['Emission Color'].default_value = (1.0, 0.38, 0.06, 1)
p.inputs['Emission Strength'].default_value = 0.15

# --- dark keratin (horns / claws / brow) ---
mat_horn, nt, out = new_mat("HornKeratin")
p = principled(nt, out)
p.inputs['Base Color'].default_value = (0.018, 0.015, 0.028, 1)
p.inputs['Metallic'].default_value = 0.45
p.inputs['Roughness'].default_value = 0.28
p.inputs['Coat Weight'].default_value = 0.4

# --- bone (teeth) ---
mat_bone, nt, out = new_mat("Bone")
p = principled(nt, out)
p.inputs['Base Color'].default_value = (0.68, 0.62, 0.50, 1)
p.inputs['Roughness'].default_value = 0.35

# --- eyes / mouth / embers ---
mat_eye   = emission_mat("EyeGlow",   (1.0, 0.42, 0.05), 40.0)
mat_mouth = emission_mat("MouthGlow", (1.0, 0.30, 0.04), 14.0)
mat_ember = emission_mat("Ember",     (1.0, 0.40, 0.08), 25.0)
mat_ember2= emission_mat("EmberDim",  (1.0, 0.25, 0.03), 9.0)

# --- wing membrane: translucent ember red (translucent mix for backlit glow) ---
mat_membrane, nt, out = new_mat("WingMembrane")
p = principled(nt, out)
p.inputs['Base Color'].default_value = (0.30, 0.030, 0.016, 1)
p.inputs['Roughness'].default_value = 0.5
if 'Specular IOR Level' in p.inputs:
    p.inputs['Specular IOR Level'].default_value = 0.3
tr = nt.nodes.new('ShaderNodeBsdfTranslucent')
tr.inputs['Color'].default_value = (0.62, 0.10, 0.035, 1)
mix = nt.nodes.new('ShaderNodeMixShader')
mix.inputs['Fac'].default_value = 0.55
nt.links.new(p.outputs['BSDF'], mix.inputs[1])
nt.links.new(tr.outputs['BSDF'], mix.inputs[2])
nt.links.new(mix.outputs['Shader'], out.inputs['Surface'])
tc = nt.nodes.new('ShaderNodeTexCoord')
noise = nt.nodes.new('ShaderNodeTexNoise')
noise.inputs['Scale'].default_value = 18.0
bump = nt.nodes.new('ShaderNodeBump')
bump.inputs['Strength'].default_value = 0.12
nt.links.new(tc.outputs['Object'], noise.inputs['Vector'])
nt.links.new(noise.outputs['Fac'], bump.inputs['Height'])
nt.links.new(bump.outputs['Normal'], p.inputs['Normal'])
nt.links.new(bump.outputs['Normal'], tr.inputs['Normal'])

# --- ground / rock ---
mat_ground, nt, out = new_mat("Ground")
p = principled(nt, out)
p.inputs['Base Color'].default_value = (0.010, 0.012, 0.020, 1)
p.inputs['Roughness'].default_value = 0.55
tc = nt.nodes.new('ShaderNodeTexCoord')
noise = nt.nodes.new('ShaderNodeTexNoise')
noise.inputs['Scale'].default_value = 6.0
noise.inputs['Detail'].default_value = 8
bump = nt.nodes.new('ShaderNodeBump')
bump.inputs['Strength'].default_value = 0.5
nt.links.new(tc.outputs['Object'], noise.inputs['Vector'])
nt.links.new(noise.outputs['Fac'], bump.inputs['Height'])
nt.links.new(bump.outputs['Normal'], p.inputs['Normal'])

mat_rock, nt, out = new_mat("Rock")
p = principled(nt, out)
p.inputs['Base Color'].default_value = (0.016, 0.016, 0.024, 1)
p.inputs['Roughness'].default_value = 0.75
tc = nt.nodes.new('ShaderNodeTexCoord')
noise = nt.nodes.new('ShaderNodeTexNoise')
noise.inputs['Scale'].default_value = 9.0
bump = nt.nodes.new('ShaderNodeBump')
bump.inputs['Strength'].default_value = 0.6
nt.links.new(tc.outputs['Object'], noise.inputs['Vector'])
nt.links.new(noise.outputs['Fac'], bump.inputs['Height'])
nt.links.new(bump.outputs['Normal'], p.inputs['Normal'])

# ----------------------------------------------------------------------------
#  THE SPINE  (y = forward, z = up, x = 0 — rearing pose, head thrown back)
# ----------------------------------------------------------------------------
SPINE = [  # (y, z, radius)
    (-4.30, 0.10, 0.015),
    (-3.60, 0.14, 0.050),
    (-2.90, 0.22, 0.100),
    (-2.20, 0.38, 0.170),
    (-1.50, 0.62, 0.260),
    (-0.90, 0.85, 0.360),
    (-0.30, 1.05, 0.480),
    ( 0.25, 1.45, 0.560),
    ( 0.65, 2.15, 0.460),
    ( 0.85, 2.90, 0.330),
    ( 1.00, 3.55, 0.280),
    ( 1.30, 4.10, 0.280),
]
ctrl  = [Vector((0, y, z)) for (y, z, r) in SPINE]
radii = [r for (y, z, r) in SPINE]
PER = 22
spine_pos = cr_samples(ctrl, PER)
# radii with the same CR parameterisation as the positions
spine_rad = []
n = len(ctrl)
for i in range(n - 1):
    r0 = radii[max(i-1,0)]; r1 = radii[i]; r2 = radii[i+1]; r3 = radii[min(i+2,n-1)]
    for j in range(PER):
        spine_rad.append(cr_point(r0, r1, r2, r3, j / PER))
spine_rad.append(radii[-1])

body = poly_curve("Body", spine_pos, spine_rad, bevel=1.0, res=10)
body.data.materials.append(mat_scales)

# spine frames (tangent + dorsal normal) for feature placement
frames = []
for i in range(len(spine_pos)):
    a = spine_pos[max(i-1, 0)]; b = spine_pos[min(i+1, len(spine_pos)-1)]
    T = (b - a).normalized()
    N = Vector((0, -T.z, T.y)).normalized()   # dorsal direction (in YZ plane)
    frames.append((spine_pos[i], T, N, spine_rad[i]))

# ----------------------------------------------------------------------------
#  dorsal spikes  (row of cones along the spine ridge)
# ----------------------------------------------------------------------------
spike_mats = mat_scales
i = 0
while i < len(frames):
    pos, T, N, r = frames[i]
    if r > 0.055 and pos.y < 1.05:
        h = 0.42 * r + 0.07
        base = pos + N * (r * 0.72)
        q = quat_to(N)
        m = trs(base, q, (0.42 * h, 0.42 * h, h))
        cone_at(f"Spike_{i}", m, spike_mats, verts=8)
    i += 4 if r > 0.2 else 2

# ----------------------------------------------------------------------------
#  belly plates (molten gold scutes along the ventral side)
# ----------------------------------------------------------------------------
for i in range(0, len(frames), 3):
    pos, T, N, r = frames[i]
    if -3.55 < pos.y < 0.95 and r > 0.09:
        vent = -N
        xa = Vector((1, 0, 0))
        za = vent
        ya = T
        # orthonormalise
        xa = (xa - ya * xa.dot(ya)).normalized()
        za = (za - ya * za.dot(ya) - xa * za.dot(xa)).normalized()
        m = basis_matrix(pos + vent * (r * 0.70), xa, ya, za)
        m = m @ Matrix.Diagonal((1.05 * r, 0.42, 0.11, 1.0))
        sphere(f"Belly_{i}", SPH, m, mat_gold)

# ----------------------------------------------------------------------------
#  tail fin (spade, membrane material)
# ----------------------------------------------------------------------------
fin_verts = []; fin_faces = []
NF = 14
for i in range(NF):
    t = i / (NF - 1)
    y = -4.95 + t * 0.85
    h = 0.34 * math.sin(math.pi * min(t / 0.72, 1.0)) ** 0.9 if t < 0.72 else 0.34 * math.sin(math.pi * (1 - (t - 0.72) / 0.28 * 0.5)) * 0.4
    h = max(h, 0.004)
    fin_verts.append((0, y, 0.10 + h)); fin_verts.append((0, y, 0.10 - h))
for i in range(NF - 1):
    a = 2 * i
    fin_faces.append((a, a + 1, a + 3, a + 2))
fin = mesh_from("TailFin", fin_verts, fin_faces)
fin.data.materials.append(mat_membrane)
sol = fin.modifiers.new("sol", 'SOLIDIFY'); sol.thickness = 0.03

# ----------------------------------------------------------------------------
#  HEAD  (built in local space: +Y = snout, then pitched & placed)
# ----------------------------------------------------------------------------
HEAD_POS   = Vector((0, 1.30, 4.12))
HEAD_PITCH = math.radians(52)
head_M = Matrix.Translation(HEAD_POS) @ Matrix.Rotation(HEAD_PITCH, 4, 'X')
JAW_PIVOT = Vector((0, -0.10, -0.12))
JAW_OPEN  = math.radians(-30)
jaw_M = head_M @ Matrix.Translation(JAW_PIVOT) @ Matrix.Rotation(JAW_OPEN, 4, 'X') @ Matrix.Translation(-JAW_PIVOT)

def loft_head(name, rings, M, mat, ring_pts=16):
    verts = []; faces = []
    for (y, w, h, cz) in rings:
        for i in range(ring_pts):
            t = 2 * math.pi * i / ring_pts
            verts.append((w * math.cos(t), y, h * math.sin(t) + cz))
    nr = len(rings)
    for r in range(nr - 1):
        for i in range(ring_pts):
            a = r * ring_pts + i;            b = r * ring_pts + (i+1) % ring_pts
            c = (r+1) * ring_pts + (i+1) % ring_pts; d = (r+1) * ring_pts + i
            faces.append((a, b, c, d))
    ci = len(verts); verts.append((0, rings[0][0], rings[0][3]))
    for i in range(ring_pts):
        faces.append((ci, (i+1) % ring_pts, i))
    ci = len(verts); verts.append((0, rings[-1][0], rings[-1][3]))
    base = (nr - 1) * ring_pts
    for i in range(ring_pts):
        faces.append((ci, base + i, base + (i+1) % ring_pts))
    obj = mesh_from(name, verts, faces)
    obj.matrix_world = M
    obj.data.materials.append(mat)
    sub = obj.modifiers.new("sub", 'SUBSURF'); sub.levels = 2; sub.render_levels = 2
    return obj

# upper skull + snout
UPPER_RINGS = [
    (-0.30, 0.11, 0.11, 0.02),
    (-0.16, 0.23, 0.23, 0.04),
    ( 0.00, 0.30, 0.28, 0.06),
    ( 0.16, 0.30, 0.26, 0.08),
    ( 0.33, 0.235, 0.20, 0.06),
    ( 0.52, 0.165, 0.150, 0.03),
    ( 0.70, 0.115, 0.105, 0.01),
    ( 0.86, 0.082, 0.072, 0.00),
    ( 0.99, 0.045, 0.040, 0.00),
]
loft_head("HeadUpper", UPPER_RINGS, head_M, mat_scales)

# lower jaw (rotated open)
JAW_RINGS = [
    (-0.24, 0.09, 0.06, -0.10),
    (-0.06, 0.20, 0.075, -0.12),
    ( 0.16, 0.21, 0.07, -0.13),
    ( 0.42, 0.16, 0.06, -0.12),
    ( 0.66, 0.11, 0.045, -0.10),
    ( 0.86, 0.055, 0.03, -0.08),
    ( 0.96, 0.025, 0.015, -0.07),
]
loft_head("HeadJaw", JAW_RINGS, jaw_M, mat_scales)

# glowing mouth interior
MOUTH_RINGS = [
    (-0.20, 0.06, 0.05, -0.17),
    ( 0.05, 0.13, 0.06, -0.17),
    ( 0.35, 0.12, 0.055, -0.16),
    ( 0.62, 0.08, 0.045, -0.14),
    ( 0.80, 0.04, 0.03, -0.12),
]
loft_head("MouthGlow", MOUTH_RINGS, head_M, mat_mouth, ring_pts=12)

# brow ridges
for s in (1, -1):
    m = head_M @ Matrix.Translation((s * 0.165, 0.27, 0.235)) @ \
        Matrix.Rotation(s * math.radians(18), 4, 'Y') @ \
        Matrix.Rotation(math.radians(-12), 4, 'X') @ \
        Matrix.Diagonal((0.085, 0.17, 0.06, 1.0))
    sphere(f"Brow_{s}", SPH, m, mat_horn)

# eyes
for s in (1, -1):
    m = head_M @ Matrix.Translation((s * 0.195, 0.30, 0.155)) @ \
        Matrix.Diagonal((0.062, 0.062, 0.062, 1.0))
    sphere(f"Eye_{s}", SPH, m, mat_eye)

# nostrils
for s in (1, -1):
    m = head_M @ Matrix.Translation((s * 0.042, 0.945, 0.052)) @ \
        Matrix.Diagonal((0.020, 0.026, 0.018, 1.0))
    sphere(f"Nostril_{s}", SPH, m, mat_horn)

# teeth
def add_teeth(prefix, M, ys, sizes, down):
    for s in (1, -1):
        for (y, ln) in zip(ys, sizes):
            # find approximate surface half-width/height at this y (linear interp of rings)
            w = 0.20; h = 0.18
            for k in range(len(UPPER_RINGS) - 1):
                y0, w0, h0, _ = UPPER_RINGS[k]; y1, w1, h1, _ = UPPER_RINGS[k+1]
                if y0 <= y <= y1:
                    f = (y - y0) / (y1 - y0) if y1 > y0 else 0
                    w = w0 + (w1 - w0) * f; h = h0 + (h1 - h0) * f
                    break
            z = -h * 0.82 if down else h * 0.82
            d = Vector((s * 0.12, 0.05, -1.0 if down else 1.0)).normalized()
            q = quat_to(d)
            m = M @ Matrix.Translation((s * w * 0.72, y, z)) @ \
                q.to_matrix().to_4x4() @ Matrix.Diagonal((0.024, 0.024, ln, 1.0))
            cone_at(f"{prefix}_{s}_{y}", m, mat_bone, verts=8)

add_teeth("ToothU", head_M, [0.30, 0.44, 0.58, 0.70, 0.80, 0.88],
          [0.075, 0.115, 0.135, 0.10, 0.07, 0.05], True)
add_teeth("ToothL", jaw_M,  [0.28, 0.42, 0.56, 0.68, 0.78, 0.86],
          [0.065, 0.10, 0.12, 0.09, 0.06, 0.045], False)

# horns (quadratic bezier sampled -> poly tube)
def horn(name, p0, p1, p2, r0, r1, M, n=22):
    pts = quad_bezier(Vector(p0), Vector(p1), Vector(p2), n)
    rr = [r0 + (r1 - r0) * (i / (n - 1)) ** 0.85 for i in range(n)]
    obj = poly_curve(name, pts, rr, bevel=1.0, res=8)
    obj.matrix_world = M
    obj.data.materials.append(mat_horn)
    return obj

for s in (1, -1):
    horn(f"HornMain_{s}", (s*0.17, -0.02, 0.22), (s*0.62, -0.30, 1.00),
         (s*0.78, -0.80, 1.50), 0.11, 0.005, head_M)
    horn(f"HornCheek_{s}", (s*0.23, 0.10, -0.02), (s*0.46, -0.12, -0.10),
         (s*0.54, -0.46, -0.20), 0.038, 0.003, head_M)
    # cheek frill spikes
    for k, (dy, dz, ln) in enumerate([(0.02, -0.06, 0.30), (-0.10, -0.10, 0.24)]):
        d = Vector((s * 0.55, -0.75, dz * 3)).normalized()
        q = quat_to(d)
        m = head_M @ Matrix.Translation((s * 0.22, 0.05 + dy, dz)) @ \
            q.to_matrix().to_4x4() @ Matrix.Diagonal((0.035, 0.035, ln, 1.0))
        cone_at(f"Frill_{s}_{k}", m, mat_horn, verts=8)

# ----------------------------------------------------------------------------
#  WINGS
# ----------------------------------------------------------------------------
def wing(side):
    s = side
    WS = Vector((s*0.30,  0.10, 2.30))
    WE = Vector((s*1.15, -0.20, 3.30))
    WW = Vector((s*1.95, -0.40, 4.10))
    WF = [Vector((s*2.90, -0.10, 4.55)), Vector((s*2.60, -0.90, 3.55)),
          Vector((s*2.00, -1.45, 2.75)), Vector((s*1.15, -1.60, 2.10))]

    # bones
    arm = bezier_curve(f"WingArm_{s}", [WS, WE, WW], [0.075, 0.05, 0.032], res=8)
    arm.data.materials.append(mat_horn)
    for k, tip in enumerate(WF):
        pts = [WW.lerp(tip, i / 8) for i in range(9)]
        rr = [0.030 + (0.008 - 0.030) * (i / 8) for i in range(9)]
        ray = poly_curve(f"WingFinger_{s}_{k}", pts, rr, bevel=1.0, res=6)
        ray.data.materials.append(mat_horn)
    # wing claw on leading finger
    d = (WF[0] - WW).normalized()
    q = quat_to(d)
    m = Matrix.Translation(WF[0]) @ q.to_matrix().to_4x4() @ \
        Matrix.Diagonal((0.030, 0.030, 0.20, 1.0))
    cone_at(f"WingClaw_{s}", m, mat_horn, verts=8)

    # ---- membrane panels ----
    verts = []; faces = []
    def add_strip(A, B, droop=0.0):
        base = len(verts)
        n = len(A)
        for i in range(n):
            u = i / (n - 1)
            dz = -droop * math.sin(math.pi * u)
            verts.append((A[i].x, A[i].y, A[i].z + dz))
            verts.append((B[i].x, B[i].y, B[i].z + dz))
        for i in range(n - 1):
            a = base + 2 * i
            faces.append((a, a + 1, a + 3, a + 2))
    def add_fan(center, loop):
        base = len(verts)
        verts.append(tuple(center))
        for p in loop:
            verts.append(tuple(p))
        for i in range(len(loop)):
            faces.append((base, base + 1 + i, base + 1 + (i + 1) % len(loop)))

    # panel A: body flank -> arm bones
    body_line = quad_bezier(Vector((s*0.34, 0.55, 1.90)), Vector((s*0.52, -0.10, 1.85)),
                            Vector((s*0.32, -0.80, 1.50)), 12)
    arm_line = [WS.lerp(WE, i / 5) for i in range(6)] + [WE.lerp(WW, i / 6) for i in range(1, 7)]
    add_strip(body_line, arm_line, droop=0.07)

    # panel B: finger fans with scalloped trailing edges
    for k in range(3):
        F1, F2 = WF[k], WF[k + 1]
        loop = []
        for i in range(1, 7):
            loop.append(WW.lerp(F1, i / 6))
        scal = quad_bezier(F1, (F1 + F2) / 2 + Vector((0, -0.10, -0.24)), F2, 7)
        loop.extend(scal[1:-1])
        for i in range(5, -1, -1):
            loop.append(WW.lerp(F2, i / 6))
        add_fan(WW, loop)

    # panel C: trailing finger -> hip
    ray = [WW.lerp(WF[3], i / 8) for i in range(9)]
    hip = quad_bezier(Vector((s*0.32, -1.05, 1.35)), Vector((s*0.40, -0.75, 1.55)),
                      Vector((s*0.34, -0.45, 1.75)), 9)
    add_strip(ray, hip, droop=0.05)

    mem = mesh_from(f"WingMembrane_{s}", verts, faces)
    mem.data.materials.append(mat_membrane)
    sol = mem.modifiers.new("sol", 'SOLIDIFY'); sol.thickness = 0.014

wing(1); wing(-1)

# ----------------------------------------------------------------------------
#  LEGS
# ----------------------------------------------------------------------------
def hind_leg(s):
    H = Vector((s*0.42, -0.70, 0.95))
    K = Vector((s*0.70, -0.12, 0.50))
    A = Vector((s*0.58, -0.95, 0.16))
    leg = bezier_curve(f"HindLeg_{s}", [H, K, A], [0.26, 0.13, 0.075], res=8)
    leg.data.materials.append(mat_scales)
    # thigh muscle
    m = Matrix.Translation((s*0.46, -0.62, 0.82)) @ \
        Matrix.Rotation(s * math.radians(-15), 4, 'Z') @ \
        Matrix.Diagonal((0.24, 0.34, 0.42, 1.0))
    sphere(f"Thigh_{s}", SPH, m, mat_scales)
    # foot + toes
    ankle = Vector((s*0.58, -0.92, 0.13))
    toe_tips = [Vector((s*0.40, -0.42, 0.045)), Vector((s*0.58, -0.34, 0.045)),
                Vector((s*0.76, -0.48, 0.045))]
    for k, tip in enumerate(toe_tips):
        pts = [ankle.lerp(tip, i / 6) for i in range(7)]
        rr = [0.055 + (0.030 - 0.055) * (i / 6) for i in range(7)]
        toe = poly_curve(f"Toe_{s}_{k}", pts, rr, bevel=1.0, res=6)
        toe.data.materials.append(mat_scales)
        d = (tip - ankle).normalized()
        q = quat_to(d)
        cm = Matrix.Translation(tip + d * 0.02) @ q.to_matrix().to_4x4() @ \
            Matrix.Diagonal((0.030, 0.030, 0.17, 1.0))
        cone_at(f"Claw_{s}_{k}", cm, mat_horn, verts=8)

def fore_limb(s):
    SH = Vector((s*0.40, 0.40, 1.95))
    EL = Vector((s*0.64, 0.66, 1.28))
    WR = Vector((s*0.56, 1.02, 1.92))
    arm = bezier_curve(f"ForeArm_{s}", [SH, EL, WR], [0.185, 0.105, 0.062], res=8)
    arm.data.materials.append(mat_scales)
    # shoulder muscle
    m = Matrix.Translation((s*0.40, 0.38, 1.92)) @ \
        Matrix.Diagonal((0.20, 0.24, 0.28, 1.0))
    sphere(f"Shoulder_{s}", SPH, m, mat_scales)
    # palm + three raised claws
    m = Matrix.Translation(WR) @ Matrix.Diagonal((0.085, 0.085, 0.085, 1.0))
    sphere(f"Palm_{s}", SPH, m, mat_scales)
    dirs = [Vector((s*0.10, 0.75, 0.65)), Vector((s*0.30, 0.70, 0.42)),
            Vector((s*0.50, 0.55, 0.20))]
    lens = [0.34, 0.28, 0.22]
    for k, (d, ln) in enumerate(zip(dirs, lens)):
        q = quat_to(d)
        m = Matrix.Translation(WR + d * 0.05) @ q.to_matrix().to_4x4() @ \
            Matrix.Diagonal((0.030, 0.030, ln, 1.0))
        cone_at(f"FClaw_{s}_{k}", m, mat_horn, verts=8)

hind_leg(1); hind_leg(-1)
fore_limb(1); fore_limb(-1)

# ----------------------------------------------------------------------------
#  ENVIRONMENT
# ----------------------------------------------------------------------------
# ground
bpy.ops.mesh.primitive_plane_add(size=90, location=(0, 0, 0))
ground = bpy.context.active_object
ground.name = "Ground"
ground.data.materials.append(mat_ground)

# rocks
for i in range(18):
    ang = random.uniform(0, 2 * math.pi)
    rad = random.uniform(1.4, 8.5)
    pos = Vector((math.cos(ang) * rad, math.sin(ang) * rad * 0.9 - 0.5, 0))
    sc = random.uniform(0.07, 0.42)
    m = Matrix.Translation(pos + Vector((0, 0, sc * 0.35))) @ \
        Euler((random.uniform(0, 0.4), random.uniform(0, 0.4),
               random.uniform(0, 6.28))).to_matrix().to_4x4() @ \
        Matrix.Diagonal((sc, sc * random.uniform(0.7, 1.3), sc * 0.75, 1.0))
    sphere(f"Rock_{i}", SPH1, m, mat_rock)

# embers
for i in range(110):
    pos = Vector((random.uniform(-5.5, 5.5), random.uniform(-5.0, 6.5),
                  random.uniform(0.15, 6.8)))
    sc = random.uniform(0.006, 0.030)
    m = Matrix.Translation(pos) @ Matrix.Diagonal((sc, sc, sc, 1.0))
    mat = mat_ember if random.random() < 0.6 else mat_ember2
    sphere(f"Ember_{i}", SPH1, m, mat)

# volumetric haze
bpy.ops.mesh.primitive_cube_add(size=1, location=(0, 0, 3.2))
haze = bpy.context.active_object
haze.name = "Haze"
haze.scale = (20, 20, 9)
mh, nth, outh = new_mat("HazeVolume")
pv = nth.nodes.new('ShaderNodeVolumePrincipled')
pv.inputs['Color'].default_value = (0.55, 0.65, 0.9, 1)
pv.inputs['Density'].default_value = 0.004
pv.inputs['Anisotropy'].default_value = 0.35
nth.links.new(pv.outputs['Volume'], outh.inputs['Volume'])
haze.data.materials.append(mh)
haze.visible_shadow = False

# ----------------------------------------------------------------------------
#  LIGHTS / WORLD / CAMERA
# ----------------------------------------------------------------------------
def area_light(name, loc, target, power, color, size, size_y=None):
    ld = bpy.data.lights.new(name, 'AREA')
    ld.energy = power
    ld.color = color
    ld.size = size
    if size_y:
        ld.shape = 'RECTANGLE'; ld.size_y = size_y
    obj = bpy.data.objects.new(name, ld)
    obj.location = loc
    d = (Vector(target) - Vector(loc)).normalized()
    obj.rotation_euler = d.to_track_quat('-Z', 'Y').to_euler()
    return link(obj)

area_light("Key",  (-4.6, 4.6, 5.6), (0, 0.4, 2.2), 900, (1.0, 0.80, 0.58), 3.5)
area_light("Rim",  (0.6, -6.8, 4.6), (0, 0.2, 2.6), 2600, (0.42, 0.62, 1.0), 2.5, 5.0)
area_light("Fill", (5.8, 3.2, 2.0),  (0, 0.4, 2.2), 150,  (0.55, 0.68, 0.95), 4.0)
area_light("Under",(0.0, 1.6, 0.25), (0, 1.2, 3.0), 40,   (1.0, 0.45, 0.15), 2.0)

world = bpy.data.worlds.new("World")
bpy.context.scene.world = world
world.use_nodes = True
bg = world.node_tree.nodes['Background']
bg.inputs['Color'].default_value = (0.003, 0.005, 0.012, 1)
bg.inputs['Strength'].default_value = 1.0

cam_data = bpy.data.cameras.new("Cam")
cam_data.lens = 34
cam_data.sensor_width = 36
cam = bpy.data.objects.new("Cam", cam_data)
cam.location = (6.6, 8.4, 1.85)
link(cam)
bpy.context.scene.camera = cam

tgt = bpy.data.objects.new("CamTarget", None)
tgt.location = (0, 0.1, 2.5)
link(tgt)
con = cam.constraints.new('TRACK_TO')
con.target = tgt
con.track_axis = 'TRACK_NEGATIVE_Z'
con.up_axis = 'UP_Y'

focus = bpy.data.objects.new("Focus", None)
focus.location = (0, 1.35, 4.15)
link(focus)
cam_data.dof.use_dof = True
cam_data.dof.focus_object = focus
cam_data.dof.aperture_fstop = 2.8

# ----------------------------------------------------------------------------
#  RENDER SETTINGS
# ----------------------------------------------------------------------------
sc = bpy.context.scene
sc.render.engine = 'CYCLES'
sc.cycles.device = 'GPU'
prefs = bpy.context.preferences.addons['cycles'].preferences
prefs.compute_device_type = 'OPTIX'
prefs.get_devices()
for d in prefs.devices:
    d.use = (d.type in ('OPTIX', 'CUDA'))
sc.cycles.samples = 320
sc.cycles.use_adaptive_sampling = True
sc.cycles.adaptive_threshold = 0.01
sc.cycles.use_denoising = True
try:
    sc.cycles.denoiser = 'OPTIX'
except Exception:
    sc.cycles.denoiser = 'OPENIMAGEDENOISE'
sc.cycles.max_bounces = 12
sc.cycles.volume_bounces = 2
sc.render.resolution_x = 1920
sc.render.resolution_y = 1080
sc.render.resolution_percentage = 100
sc.render.image_settings.file_format = 'PNG'
sc.render.image_settings.color_mode = 'RGB'
sc.render.filepath = PNG_PATH
try:
    sc.view_settings.view_transform = 'AgX'
    sc.view_settings.look = 'AgX - Punchy'
except Exception:
    pass

# ----------------------------------------------------------------------------
#  SAVE + RENDER
# ----------------------------------------------------------------------------
bpy.ops.wm.save_as_mainfile(filepath=BLEND_PATH)
print("SAVED_BLEND:", BLEND_PATH)
bpy.ops.render.render(write_still=True)
print("SAVED_PNG:", PNG_PATH)
