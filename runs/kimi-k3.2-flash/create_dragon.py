import bpy
import bmesh
import math
import random
import sys
import os
import argparse
from mathutils import Vector, Matrix, Euler

random.seed(42)

DRAGON_YAW_DEG = 48.0
DRAGON_PIVOT = Vector((0.0, 0.2, 0.0))
R_ROOT = Matrix.Translation(DRAGON_PIVOT) @ Matrix.Rotation(math.radians(DRAGON_YAW_DEG), 4, 'Z') @ Matrix.Translation(-DRAGON_PIVOT)
ROT3 = R_ROOT.to_3x3()
def to_world(p):
    return R_ROOT @ Vector(p)
WORLD_HEAD_ORIGIN = to_world(Vector((2.45, -4.55, 10.72)))
WORLD_HEAD_FWD = (ROT3 @ Vector((0.669, -0.743, -0.06))).normalized()

# -----------------------------------------------------------------------------
# CLI arguments
# -----------------------------------------------------------------------------
argv = sys.argv[sys.argv.index("--") + 1:] if "--" in sys.argv else []
parser = argparse.ArgumentParser()
parser.add_argument("--out-dir", default=os.path.dirname(os.path.abspath(__file__)))
parser.add_argument("--width", type=int, default=2560)
parser.add_argument("--height", type=int, default=1440)
parser.add_argument("--samples", type=int, default=256)
parser.add_argument("--filename", default="Vaelthor_Hero.png")
parser.add_argument("--blend-name", default="Vaelthor_Dragon.blend")
parser.add_argument("--no-render", action="store_true")
args = parser.parse_args(argv)

OUT_DIR = os.path.abspath(args.out_dir)
os.makedirs(OUT_DIR, exist_ok=True)

# -----------------------------------------------------------------------------
# Clean scene & collections
# -----------------------------------------------------------------------------
bpy.ops.wm.read_factory_settings(use_empty=True)
scene = bpy.context.scene

COLLS = {}
for name in ["Dragon_Body", "Dragon_Crest_Armor", "Dragon_Head_Details", "Dragon_Wings", "Environment", "Atmosphere_FX", "Lighting_Camera"]:
    c = bpy.data.collections.new(name)
    scene.collection.children.link(c)
    COLLS[name] = c

def link_obj(obj, coll_name):
    COLLS[coll_name].objects.link(obj)
    return obj

def make_mesh_obj(name, verts, faces, coll_name, mat=None, smooth=True, uvs=None):
    me = bpy.data.meshes.new(name + "_Mesh")
    me.from_pydata([tuple(v) for v in verts], [], [tuple(f) for f in faces])
    me.update()
    if uvs is not None:
        uv_layer = me.uv_layers.new(name="UVMap")
        # uvs is per-face-corner list of (u, v) or per-vertex; handle per-vertex list of (u,v)
        if len(uvs) == len(me.vertices):
            for loop in me.loops:
                uv_layer.data[loop.index].uv = uvs[loop.vertex_index]
        else:
            for i, uv in enumerate(uvs):
                uv_layer.data[i].uv = uv
    if smooth:
        me.polygons.foreach_set("use_smooth", [True] * len(me.polygons))
    obj = bpy.data.objects.new(name, me)
    link_obj(obj, coll_name)
    if mat is not None:
        me.materials.append(mat)
    return obj

# -----------------------------------------------------------------------------
# Math & Spline helpers
# -----------------------------------------------------------------------------
def catmull_rom_point(p0, p1, p2, p3, t, alpha=0.5):
    def tj(ti, pa, pb):
        d = (pb - pa).length
        return ti + max(d, 1e-4) ** alpha
    t0 = 0.0
    t1 = tj(t0, p0, p1)
    t2 = tj(t1, p1, p2)
    t3 = tj(t2, p2, p3)
    tt = t1 + (t2 - t1) * t
    A1 = (t1 - tt) / (t1 - t0) * p0 + (tt - t0) / (t1 - t0) * p1
    A2 = (t2 - tt) / (t2 - t1) * p1 + (tt - t1) / (t2 - t1) * p2
    A3 = (t3 - tt) / (t3 - t2) * p2 + (tt - t2) / (t3 - t2) * p3
    B1 = (t2 - tt) / (t2 - t0) * A1 + (tt - t0) / (t2 - t0) * A2
    B2 = (t3 - tt) / (t3 - t1) * A2 + (tt - t1) / (t3 - t1) * A3
    C = (t2 - tt) / (t2 - t1) * B1 + (tt - t1) / (t2 - t1) * B2
    return C

def sample_spline(ctrl, num_samples, alpha=0.5):
    pts = [Vector(p) for p in ctrl]
    n_seg = len(pts) - 1
    out = []
    for i in range(num_samples):
        u = (i / (num_samples - 1)) * n_seg
        seg = min(int(math.floor(u)), n_seg - 1)
        t = u - seg
        p0 = pts[max(seg - 1, 0)]
        p1 = pts[seg]
        p2 = pts[seg + 1]
        p3 = pts[min(seg + 2, len(pts) - 1)]
        out.append(catmull_rom_point(p0, p1, p2, p3, t, alpha))
    return out

def interp_values(values, n):
    # smooth Catmull-Rom interpolation of scalar list over n samples
    m = len(values)
    out = []
    for i in range(n):
        u = (i / max(n - 1, 1)) * (m - 1)
        idx = min(int(math.floor(u)), m - 2)
        t = u - idx
        t = t * t * (3.0 - 2.0 * t)
        out.append(values[idx] * (1 - t) + values[idx + 1] * t)
    return out

def spine_frames(pts, up_hint=Vector((0, 0, 1))):
    frames = []
    n = len(pts)
    for i in range(n):
        if i == 0:
            T = (pts[1] - pts[0]).normalized()
        elif i == n - 1:
            T = (pts[-1] - pts[-2]).normalized()
        else:
            T = (pts[i + 1] - pts[i - 1]).normalized()
        S = T.cross(up_hint)
        if S.length < 1e-4:
            S = T.cross(Vector((1, 0, 0)))
        S.normalize()
        U = S.cross(T).normalized()
        frames.append((T, S, U))
    return frames

def loft(pts, rxs, rzs, sides=32, up_hint=Vector((0, 0, 1)), cap_start=True, cap_end=True,
         squareness=2.0, bottom_flat=0.0, dorsal_boost=1.0, ring_fn=None, transform=None):
    n = len(pts)
    verts = []
    uvs = []
    faces = []
    frames = spine_frames(pts, up_hint)
    for i in range(n):
        u = i / (n - 1)
        T, S, U = frames[i]
        mult = ring_fn(u) if ring_fn else 1.0
        rx = rxs[i] * mult
        rz = rzs[i] * mult
        p_exp = 2.0 / squareness
        for j in range(sides):
            a = 2.0 * math.pi * j / sides
            sa, ca = math.sin(a), math.cos(a)
            ex = math.copysign(abs(sa) ** p_exp, sa)
            ez = math.copysign(abs(ca) ** p_exp, ca)
            # a=0 is dorsal (U), a=pi is ventral (-U)
            z_loc = rz * ez
            if ca < 0 and bottom_flat > 0:
                z_loc *= (1.0 - bottom_flat)
            if ca > 0 and dorsal_boost != 1.0:
                z_loc *= dorsal_boost
            v = Vector(pts[i]) + S * (rx * ex) + U * z_loc
            if transform is not None:
                v = transform @ v
            verts.append(v)
            uvs.append((u, j / sides))
    for i in range(n - 1):
        for j in range(sides):
            j2 = (j + 1) % sides
            a = i * sides + j
            b = i * sides + j2
            c = (i + 1) * sides + j2
            d = (i + 1) * sides + j
            faces.append((a, b, c, d))
    if cap_start:
        c_idx = len(verts)
        cp = Vector(pts[0])
        if transform is not None:
            cp = transform @ cp
        verts.append(cp)
        uvs.append((0.0, 0.5))
        for j in range(sides):
            faces.append((c_idx, (j + 1) % sides, j))
    if cap_end:
        c_idx = len(verts)
        cp = Vector(pts[-1])
        if transform is not None:
            cp = transform @ cp
        verts.append(cp)
        uvs.append((1.0, 0.5))
        base = (n - 1) * sides
        for j in range(sides):
            faces.append((c_idx, base + j, base + (j + 1) % sides))
    return verts, faces, uvs

def ellipsoid_geom(center, radii, rot=None, subdiv=3):
    bm = bmesh.new()
    bmesh.ops.create_icosphere(bm, subdivisions=subdiv, radius=1.0)
    verts, faces = [], []
    center = Vector(center)
    for v in bm.verts:
        p = Vector((v.co.x * radii[0], v.co.y * radii[1], v.co.z * radii[2]))
        if rot is not None:
            p = rot @ p
        verts.append(center + p)
    for f in bm.faces:
        faces.append(tuple(v.index for v in f.verts))
    bm.free()
    return verts, faces

def torus_geom(center, axis, major_r, minor_r, scale_xy=(1.0, 1.0), seg_major=32, seg_minor=12):
    axis = Vector(axis).normalized()
    ref = Vector((0, 0, 1)) if abs(axis.z) < 0.9 else Vector((1, 0, 0))
    e1 = axis.cross(ref).normalized()
    e2 = axis.cross(e1).normalized()
    center = Vector(center)
    verts, faces = [], []
    for i in range(seg_major):
        a = 2 * math.pi * i / seg_major
        radial = e1 * (math.cos(a) * scale_xy[0]) + e2 * (math.sin(a) * scale_xy[1])
        ring_c = center + radial * major_r
        for j in range(seg_minor):
            b = 2 * math.pi * j / seg_minor
            p = ring_c + radial * (minor_r * math.cos(b)) + axis * (minor_r * math.sin(b))
            verts.append(p)
    for i in range(seg_major):
        for j in range(seg_minor):
            a = i * seg_minor + j
            b = i * seg_minor + (j + 1) % seg_minor
            c = ((i + 1) % seg_major) * seg_minor + (j + 1) % seg_minor
            d = ((i + 1) % seg_major) * seg_minor + j
            faces.append((a, b, c, d))
    return verts, faces

class GeoBuilder:
    def __init__(self):
        self.verts = []
        self.faces = []
        self.uvs = []
    def add(self, v, f, uv=None, offset=Vector((0, 0, 0))):
        base = len(self.verts)
        self.verts.extend([Vector(p) + offset for p in v])
        self.faces.extend([tuple(idx + base for idx in face) for face in f])
        if uv is not None:
            self.uvs.extend(uv)
        else:
            self.uvs.extend([(0, 0)] * len(v))
    def add_transformed(self, v, f, mat, uv=None):
        base = len(self.verts)
        self.verts.extend([mat @ Vector(p) for p in v])
        self.faces.extend([tuple(idx + base for idx in face) for face in f])
        if uv is not None:
            self.uvs.extend(uv)
        else:
            self.uvs.extend([(0, 0)] * len(v))
    def build(self, name, coll, mat, smooth=True):
        return make_mesh_obj(name, self.verts, self.faces, coll, mat, smooth, self.uvs if self.uvs else None)

def curved_horn_geom(p_base, p_mid, p_tip, r_base, r_tip=0.006, sides=12, n_len=18,
                     ring_ridges=False, flatten=1.0, up_hint=Vector((0, 0, 1)), profile_power=0.85):
    pts = sample_spline([Vector(p_base), Vector(p_mid), Vector(p_tip)], n_len, alpha=0.5)
    L = sum((pts[i + 1] - pts[i]).length for i in range(len(pts) - 1))
    rxs, rzs = [], []
    for i in range(n_len):
        u = i / (n_len - 1)
        r = r_tip + (r_base - r_tip) * ((1.0 - u) ** profile_power)
        rxs.append(r)
        rzs.append(r * flatten)
    ring_fn = None
    if ring_ridges:
        n_rings = max(8, int(L * 16.0))
        def ring_fn(u):
            env = (1.0 - u) ** 1.6 * min(1.0, u * 10.0)
            return 1.0 + 0.065 * env * math.sin(u * n_rings * 2.0 * math.pi)
    return loft(pts, rxs, rzs, sides=sides, up_hint=up_hint, ring_fn=ring_fn)

# -----------------------------------------------------------------------------
# Shader helpers
# -----------------------------------------------------------------------------
def new_mat(name):
    mat = bpy.data.materials.new(name)
    mat.use_nodes = True
    nt = mat.node_tree
    nt.nodes.clear()
    out = nt.nodes.new("ShaderNodeOutputMaterial")
    out.location = (900, 0)
    return mat, nt, out

def n_link(nt, a, b):
    if isinstance(a, (tuple, int, float)):
        b.default_value = a
    else:
        nt.links.new(a, b)

def math_node(nt, op, a, b=None, clamp=False):
    n = nt.nodes.new("ShaderNodeMath")
    n.operation = op
    n.use_clamp = clamp
    if isinstance(a, (int, float)):
        n.inputs[0].default_value = a
    else:
        nt.links.new(a, n.inputs[0])
    if b is not None:
        if isinstance(b, (int, float)):
            n.inputs[1].default_value = b
        else:
            nt.links.new(b, n.inputs[1])
    return n.outputs[0]

def map_range(nt, val, fmin, fmax, tmin, tmax, interp='LINEAR', clamp=True):
    n = nt.nodes.new("ShaderNodeMapRange")
    n.interpolation_type = interp
    n.clamp = clamp
    nt.links.new(val, n.inputs[0])
    n.inputs[1].default_value = fmin
    n.inputs[2].default_value = fmax
    n.inputs[3].default_value = tmin
    n.inputs[4].default_value = tmax
    return n.outputs[0]

def mix_color(nt, fac, col_a, col_b, blend='MIX'):
    m = nt.nodes.new("ShaderNodeMix")
    m.data_type = 'RGBA'
    m.blend_type = blend
    if isinstance(fac, (int, float)):
        m.inputs[0].default_value = fac
    else:
        nt.links.new(fac, m.inputs[0])
    if isinstance(col_a, tuple):
        m.inputs[6].default_value = col_a
    else:
        nt.links.new(col_a, m.inputs[6])
    if isinstance(col_b, tuple):
        m.inputs[7].default_value = col_b
    else:
        nt.links.new(col_b, m.inputs[7])
    return m.outputs[2]

def mix_float(nt, fac, a, b):
    m = nt.nodes.new("ShaderNodeMix")
    m.data_type = 'FLOAT'
    if isinstance(fac, (int, float)):
        m.inputs[0].default_value = fac
    else:
        nt.links.new(fac, m.inputs[0])
    if isinstance(a, (int, float)):
        m.inputs[2].default_value = a
    else:
        nt.links.new(a, m.inputs[2])
    if isinstance(b, (int, float)):
        m.inputs[3].default_value = b
    else:
        nt.links.new(b, m.inputs[3])
    return m.outputs[0]

def color_ramp(nt, fac, stops):
    cr = nt.nodes.new("ShaderNodeValToRGB")
    nt.links.new(fac, cr.inputs['Factor'])
    els = cr.color_ramp.elements
    while len(els) > len(stops):
        els.remove(els[-1])
    while len(els) < len(stops):
        els.new(0.5)
    for i, (pos, col) in enumerate(stops):
        els[i].position = pos
        els[i].color = col if len(col) == 4 else (col[0], col[1], col[2], 1.0)
    return cr.outputs['Color']

def vmath(nt, op, a, b=None, scale=None):
    n = nt.nodes.new("ShaderNodeVectorMath")
    n.operation = op
    if isinstance(a, tuple):
        n.inputs[0].default_value = a
    elif a is not None:
        nt.links.new(a, n.inputs[0])
    if b is not None:
        if isinstance(b, tuple):
            n.inputs[1].default_value = b
        else:
            nt.links.new(b, n.inputs[1])
    if scale is not None:
        if isinstance(scale, (int, float)):
            n.inputs[3].default_value = scale
        else:
            nt.links.new(scale, n.inputs[3])
    return n.outputs['Value'] if op in ('LENGTH', 'DISTANCE', 'DOT_PRODUCT') else n.outputs['Vector']

def make_scale_material():
    mat, nt, out = new_mat("Dragon_Obsidian_Scales")
    bsdf = nt.nodes.new("ShaderNodeBsdfPrincipled")
    bsdf.location = (620, 0)
    n_link(nt, bsdf.outputs['BSDF'], out.inputs['Surface'])

    tc = nt.nodes.new("ShaderNodeTexCoord")
    geo = nt.nodes.new("ShaderNodeNewGeometry")

    # organic domain distortion so scale rows aren't a uniform grid
    noise_big = nt.nodes.new("ShaderNodeTexNoise")
    noise_big.inputs['Scale'].default_value = 1.6
    noise_big.inputs['Detail'].default_value = 4.0
    n_link(nt, tc.outputs['Object'], noise_big.inputs['Vector'])
    distort = vmath(nt, 'SCALE', vmath(nt, 'SUBTRACT', noise_big.outputs['Color'], (0.5, 0.5, 0.5)), scale=0.22)
    pos_d = vmath(nt, 'ADD', tc.outputs['Object'], distort)

    vor_f1 = nt.nodes.new("ShaderNodeTexVoronoi")
    vor_f1.feature = 'F1'
    vor_f1.inputs['Scale'].default_value = 4.2
    vor_f1.inputs['Randomness'].default_value = 0.82
    n_link(nt, pos_d, vor_f1.inputs['Vector'])

    vor_edge = nt.nodes.new("ShaderNodeTexVoronoi")
    vor_edge.feature = 'DISTANCE_TO_EDGE'
    vor_edge.inputs['Scale'].default_value = 4.2
    vor_edge.inputs['Randomness'].default_value = 0.85
    n_link(nt, pos_d, vor_edge.inputs['Vector'])

    # scale dome height + edge groove
    dome = map_range(nt, vor_f1.outputs['Distance'], 0.12, 0.78, 1.0, 0.0, 'SMOOTHSTEP')
    groove = map_range(nt, vor_edge.outputs['Distance'], 0.0, 0.085, 0.0, 1.0, 'SMOOTHSTEP')

    # per-scale color variation
    cell_col = color_ramp(nt, vor_f1.outputs['Color'], [
        (0.0, (0.012, 0.012, 0.016)),
        (0.35, (0.028, 0.022, 0.03)),
        (0.65, (0.075, 0.032, 0.02)),
        (1.0, (0.12, 0.055, 0.022)),
    ])
    # Note: Color socket into Factor uses luminance; use Separate Color for better variation
    sep = nt.nodes.new("ShaderNodeSeparateColor")
    n_link(nt, vor_f1.outputs['Color'], sep.inputs['Color'])
    cell_col = color_ramp(nt, sep.outputs['Red'], [
        (0.0, (0.004, 0.005, 0.009)),
        (0.4, (0.009, 0.009, 0.015)),
        (0.75, (0.018, 0.012, 0.014)),
        (1.0, (0.028, 0.016, 0.013)),
    ])
    # darken grooves between scales
    base_col = mix_color(nt, groove, (0.003, 0.003, 0.005, 1), cell_col)
    point_hi = map_range(nt, geo.outputs['Pointiness'], 0.50, 0.60, 0.0, 0.28)
    base_col2 = mix_color(nt, point_hi, base_col, (0.12, 0.055, 0.025, 1))
    n_link(nt, base_col2, bsdf.inputs['Base Color'])

    metal = map_range(nt, sep.outputs['Green'], 0.0, 1.0, 0.08, 0.22)
    n_link(nt, metal, bsdf.inputs['Metallic'])
    rough = map_range(nt, sep.outputs['Blue'], 0.0, 1.0, 0.27, 0.37)
    n_link(nt, rough, bsdf.inputs['Roughness'])
    bsdf.inputs['Coat Weight'].default_value = 0.5
    bsdf.inputs['Coat Roughness'].default_value = 0.22

    # Magma fissures: narrow crack network masked by broad noise so they cluster organically
    lava_noise = nt.nodes.new("ShaderNodeTexNoise")
    lava_noise.inputs['Scale'].default_value = 1.15
    lava_noise.inputs['Detail'].default_value = 5.0
    lava_noise.inputs['Roughness'].default_value = 0.6
    lava_noise.inputs['Distortion'].default_value = 0.6
    n_link(nt, tc.outputs['Object'], lava_noise.inputs['Vector'])
    zone_mask = map_range(nt, lava_noise.outputs['Factor'], 0.50, 0.67, 0.0, 1.0, 'SMOOTHSTEP')
    # spatial falloff: keep face & lower paws clean obsidian; veins concentrate on neck/chest/upper flanks
    p_sep = nt.nodes.new("ShaderNodeSeparateXYZ")
    n_link(nt, geo.outputs['Position'], p_sep.inputs['Vector'])
    z_fade = map_range(nt, p_sep.outputs['Z'], 4.2, 6.2, 0.0, 1.0, 'SMOOTHSTEP')
    d_head = vmath(nt, 'DISTANCE', tc.outputs['Object'], tuple(WORLD_HEAD_ORIGIN))
    head_fade = map_range(nt, d_head, 2.6, 4.6, 0.0, 1.0, 'SMOOTHSTEP')
    zone_mask = math_node(nt, 'MULTIPLY', zone_mask, math_node(nt, 'MULTIPLY', z_fade, head_fade))

    crack_line = map_range(nt, vor_edge.outputs['Distance'], 0.0, 0.016, 1.0, 0.0, 'SMOOTHSTEP')
    # secondary finer cracks
    vor_micro = nt.nodes.new("ShaderNodeTexVoronoi")
    vor_micro.feature = 'DISTANCE_TO_EDGE'
    vor_micro.inputs['Scale'].default_value = 22.0
    n_link(nt, pos_d, vor_micro.inputs['Vector'])
    micro_mask = map_range(nt, lava_noise.outputs['Factor'], 0.62, 0.78, 0.0, 1.0)
    micro_crack = math_node(nt, 'MULTIPLY', map_range(nt, vor_micro.outputs['Distance'], 0.0, 0.02, 1.0, 0.0), micro_mask)

    main_crack = math_node(nt, 'MULTIPLY', crack_line, zone_mask)
    all_cracks = math_node(nt, 'MAXIMUM', main_crack, math_node(nt, 'MULTIPLY', micro_crack, 0.7))
    # extra crevice glow via inverse pointiness
    crevice = map_range(nt, geo.outputs['Pointiness'], 0.48, 0.40, 0.0, 1.0)
    glow_fac = all_cracks

    em_col = color_ramp(nt, glow_fac, [
        (0.0, (0.4, 0.02, 0.0)),
        (0.35, (1.0, 0.12, 0.01)),
        (0.75, (1.0, 0.42, 0.04)),
        (1.0, (1.0, 0.78, 0.25)),
    ])
    n_link(nt, em_col, bsdf.inputs['Emission Color'])
    n_link(nt, math_node(nt, 'MULTIPLY', glow_fac, 14.0), bsdf.inputs['Emission Strength'])

    # bump: scale domes minus grooves + fine skin grain
    grain = nt.nodes.new("ShaderNodeTexNoise")
    grain.inputs['Scale'].default_value = 65.0
    grain.inputs['Detail'].default_value = 3.0
    n_link(nt, tc.outputs['Object'], grain.inputs['Vector'])
    h1 = math_node(nt, 'MULTIPLY', dome, groove)
    h2 = math_node(nt, 'ADD', h1, math_node(nt, 'MULTIPLY', grain.outputs['Factor'], 0.035))
    bump = nt.nodes.new("ShaderNodeBump")
    bump.inputs['Strength'].default_value = 0.9
    bump.inputs['Distance'].default_value = 0.065
    n_link(nt, h2, bump.inputs['Height'])
    n_link(nt, bump.outputs['Normal'], bsdf.inputs['Normal'])
    return mat

def make_belly_mat():
    mat, nt, out = new_mat("Dragon_Bronze_Belly_Scutes")
    bsdf = nt.nodes.new("ShaderNodeBsdfPrincipled")
    n_link(nt, bsdf.outputs['BSDF'], out.inputs['Surface'])
    tc = nt.nodes.new("ShaderNodeTexCoord")
    noise = nt.nodes.new("ShaderNodeTexNoise")
    noise.inputs['Scale'].default_value = 6.0
    noise.inputs['Detail'].default_value = 5.0
    n_link(nt, tc.outputs['Object'], noise.inputs['Vector'])
    col = color_ramp(nt, noise.outputs['Factor'], [
        (0.2, (0.010, 0.008, 0.008)),
        (0.5, (0.028, 0.016, 0.009)),
        (0.8, (0.065, 0.034, 0.016)),
    ])
    n_link(nt, col, bsdf.inputs['Base Color'])
    bsdf.inputs['Metallic'].default_value = 0.38
    bsdf.inputs['Roughness'].default_value = 0.42
    bsdf.inputs['Coat Weight'].default_value = 0.35
    bump = nt.nodes.new("ShaderNodeBump")
    bump.inputs['Strength'].default_value = 0.35
    bump.inputs['Distance'].default_value = 0.02
    n_link(nt, noise.outputs['Factor'], bump.inputs['Height'])
    n_link(nt, bump.outputs['Normal'], bsdf.inputs['Normal'])
    return mat

def make_horn_mat(name="Dragon_Ridged_Horn", tip_col=(0.30, 0.18, 0.09, 1), mid_col=(0.075, 0.035, 0.016, 1), base_col=(0.014, 0.013, 0.018, 1), ember_tip=False):
    mat, nt, out = new_mat(name)
    bsdf = nt.nodes.new("ShaderNodeBsdfPrincipled")
    n_link(nt, bsdf.outputs['BSDF'], out.inputs['Surface'])
    tc = nt.nodes.new("ShaderNodeTexCoord")
    sep = nt.nodes.new("ShaderNodeSeparateXYZ")
    n_link(nt, tc.outputs['UV'], sep.inputs['Vector'])
    col = color_ramp(nt, sep.outputs['X'], [
        (0.0, base_col),
        (0.45, mid_col),
        (1.0, tip_col),
    ])
    n_link(nt, col, bsdf.inputs['Base Color'])
    bsdf.inputs['Roughness'].default_value = 0.28 if not ember_tip else 0.38
    bsdf.inputs['Metallic'].default_value = 0.32 if not ember_tip else 0.15
    bsdf.inputs['Coat Weight'].default_value = 0.45 if not ember_tip else 0.12
    bsdf.inputs['Coat Roughness'].default_value = 0.18

    wave = nt.nodes.new("ShaderNodeTexWave")
    wave.wave_type = 'BANDS'
    wave.bands_direction = 'X'
    wave.inputs['Scale'].default_value = 28.0
    wave.inputs['Distortion'].default_value = 2.5
    wave.inputs['Detail'].default_value = 3.0
    n_link(nt, tc.outputs['UV'], wave.inputs['Vector'])
    bump = nt.nodes.new("ShaderNodeBump")
    bump.inputs['Strength'].default_value = 0.3
    bump.inputs['Distance'].default_value = 0.015
    n_link(nt, wave.outputs['Factor'], bump.inputs['Height'])
    n_link(nt, bump.outputs['Normal'], bsdf.inputs['Normal'])
    if ember_tip:
        tip_m = map_range(nt, sep.outputs['X'], 0.55, 1.0, 0.0, 1.0)
        n_link(nt, (1.0, 0.25, 0.02, 1), bsdf.inputs['Emission Color'])
        n_link(nt, math_node(nt, 'MULTIPLY', tip_m, 2.5), bsdf.inputs['Emission Strength'])
    return mat

def make_tooth_mat():
    mat, nt, out = new_mat("Dragon_Fang_Ivory")
    bsdf = nt.nodes.new("ShaderNodeBsdfPrincipled")
    n_link(nt, bsdf.outputs['BSDF'], out.inputs['Surface'])
    tc = nt.nodes.new("ShaderNodeTexCoord")
    sep = nt.nodes.new("ShaderNodeSeparateXYZ")
    n_link(nt, tc.outputs['UV'], sep.inputs['Vector'])
    col = color_ramp(nt, sep.outputs['X'], [
        (0.0, (0.16, 0.09, 0.04, 1)),
        (0.22, (0.58, 0.45, 0.28, 1)),
        (0.6, (0.88, 0.8, 0.62, 1)),
        (1.0, (0.95, 0.9, 0.75, 1)),
    ])
    n_link(nt, col, bsdf.inputs['Base Color'])
    bsdf.inputs['Roughness'].default_value = 0.16
    bsdf.inputs['Subsurface Weight'].default_value = 0.25
    bsdf.inputs['Subsurface Scale'].default_value = 0.05
    bsdf.inputs['Coat Weight'].default_value = 0.5
    return mat

def make_claw_mat():
    mat, nt, out = new_mat("Dragon_Obsidian_Claws")
    bsdf = nt.nodes.new("ShaderNodeBsdfPrincipled")
    n_link(nt, bsdf.outputs['BSDF'], out.inputs['Surface'])
    bsdf.inputs['Base Color'].default_value = (0.015, 0.012, 0.015, 1)
    bsdf.inputs['Metallic'].default_value = 0.35
    bsdf.inputs['Roughness'].default_value = 0.18
    bsdf.inputs['Coat Weight'].default_value = 1.0
    bsdf.inputs['Coat Roughness'].default_value = 0.08
    return mat

def make_eye_mat():
    mat, nt, out = new_mat("Dragon_Molten_Eyes")
    bsdf = nt.nodes.new("ShaderNodeBsdfPrincipled")
    n_link(nt, bsdf.outputs['BSDF'], out.inputs['Surface'])
    tc = nt.nodes.new("ShaderNodeTexCoord")
    sep = nt.nodes.new("ShaderNodeSeparateXYZ")
    n_link(nt, tc.outputs['Object'], sep.inputs['Vector'])
    # slit pupil in local X/Z plane (Y forward)
    x = math_node(nt, 'ABSOLUTE', sep.outputs['X'])
    z = math_node(nt, 'ABSOLUTE', sep.outputs['Z'])
    z_norm = math_node(nt, 'DIVIDE', z, 0.125)
    # lens-shaped pupil: width tapers toward top & bottom
    width_profile = math_node(nt, 'POWER', math_node(nt, 'MAXIMUM', math_node(nt, 'SUBTRACT', 1.0, math_node(nt, 'MULTIPLY', z_norm, z_norm)), 0.0), 0.7)
    pupil_half_w = math_node(nt, 'MULTIPLY', width_profile, 0.030)
    in_x = math_node(nt, 'LESS_THAN', x, pupil_half_w)
    in_z = math_node(nt, 'LESS_THAN', z, 0.125)
    pupil = math_node(nt, 'MULTIPLY', in_x, in_z)

    # iris striations
    wave = nt.nodes.new("ShaderNodeTexWave")
    wave.wave_type = 'RINGS'
    wave.inputs['Scale'].default_value = 14.0
    wave.inputs['Distortion'].default_value = 6.0
    n_link(nt, tc.outputs['Object'], wave.inputs['Vector'])
    iris_col = color_ramp(nt, wave.outputs['Factor'], [
        (0.0, (1.0, 0.28, 0.02, 1)),
        (0.5, (1.0, 0.62, 0.08, 1)),
        (1.0, (1.0, 0.85, 0.3, 1)),
    ])
    final_col = mix_color(nt, pupil, iris_col, (0.0, 0.0, 0.0, 1))
    n_link(nt, final_col, bsdf.inputs['Base Color'])
    n_link(nt, final_col, bsdf.inputs['Emission Color'])
    n_link(nt, math_node(nt, 'MULTIPLY', math_node(nt, 'SUBTRACT', 1.0, pupil), 7.0), bsdf.inputs['Emission Strength'])
    bsdf.inputs['Roughness'].default_value = 0.05
    bsdf.inputs['Coat Weight'].default_value = 1.0
    bsdf.inputs['Coat Roughness'].default_value = 0.02
    return mat

def make_flesh_mat(name, base=(0.28, 0.02, 0.03, 1), rough=0.25):
    mat, nt, out = new_mat(name)
    bsdf = nt.nodes.new("ShaderNodeBsdfPrincipled")
    n_link(nt, bsdf.outputs['BSDF'], out.inputs['Surface'])
    bsdf.inputs['Base Color'].default_value = base
    bsdf.inputs['Roughness'].default_value = rough
    bsdf.inputs['Subsurface Weight'].default_value = 0.55
    bsdf.inputs['Subsurface Radius'].default_value = (1.0, 0.25, 0.2)
    bsdf.inputs['Subsurface Scale'].default_value = 0.12
    bsdf.inputs['Coat Weight'].default_value = 0.6
    bsdf.inputs['Coat Roughness'].default_value = 0.1
    return mat

def make_glow_mat(name, color=(1.0, 0.3, 0.03, 1), strength=20.0):
    mat, nt, out = new_mat(name)
    em = nt.nodes.new("ShaderNodeEmission")
    em.inputs['Color'].default_value = color
    em.inputs['Strength'].default_value = strength
    n_link(nt, em.outputs['Emission'], out.inputs['Surface'])
    return mat

def make_wing_membrane_mat():
    mat, nt, out = new_mat("Dragon_Leathery_Wing_Membrane")
    bsdf = nt.nodes.new("ShaderNodeBsdfPrincipled")
    bsdf.location = (400, 150)
    trans = nt.nodes.new("ShaderNodeBsdfTranslucent")
    trans.location = (400, -180)
    mix_s = nt.nodes.new("ShaderNodeMixShader")
    mix_s.inputs[0].default_value = 0.36
    n_link(nt, bsdf.outputs['BSDF'], mix_s.inputs[1])
    n_link(nt, trans.outputs['BSDF'], mix_s.inputs[2])
    n_link(nt, mix_s.outputs['Shader'], out.inputs['Surface'])

    tc = nt.nodes.new("ShaderNodeTexCoord")
    noise = nt.nodes.new("ShaderNodeTexNoise")
    noise.inputs['Scale'].default_value = 1.35
    noise.inputs['Detail'].default_value = 6.0
    noise.inputs['Roughness'].default_value = 0.68
    n_link(nt, tc.outputs['Object'], noise.inputs['Vector'])

    skin_col = color_ramp(nt, noise.outputs['Factor'], [
        (0.25, (0.012, 0.002, 0.003, 1)),
        (0.5, (0.04, 0.005, 0.007, 1)),
        (0.75, (0.095, 0.012, 0.009, 1)),
        (0.95, (0.17, 0.028, 0.011, 1)),
    ])
    trans_col = color_ramp(nt, noise.outputs['Factor'], [
        (0.25, (0.08, 0.008, 0.004, 1)),
        (0.55, (0.26, 0.03, 0.008, 1)),
        (0.85, (0.50, 0.09, 0.02, 1)),
    ])
    n_link(nt, trans_col, trans.inputs['Color'])
    mix_s.inputs[0].default_value = 0.36

    # dark leathery branching vein network across membrane
    cap_v = nt.nodes.new("ShaderNodeTexVoronoi")
    cap_v.feature = 'DISTANCE_TO_EDGE'
    cap_v.inputs['Scale'].default_value = 3.8
    warp = nt.nodes.new("ShaderNodeTexNoise")
    warp.inputs['Scale'].default_value = 3.0
    warp.inputs['Detail'].default_value = 4.0
    n_link(nt, tc.outputs['Object'], warp.inputs['Vector'])
    vec_w = vmath(nt, 'ADD', tc.outputs['Object'], vmath(nt, 'SCALE', vmath(nt, 'SUBTRACT', warp.outputs['Color'], (0.5, 0.5, 0.5)), scale=0.85))
    n_link(nt, vec_w, cap_v.inputs['Vector'])
    cap_mask = map_range(nt, cap_v.outputs['Distance'], 0.0, 0.028, 0.78, 0.0, 'SMOOTHSTEP')
    dark_vein_col = mix_color(nt, cap_mask, skin_col, (0.012, 0.002, 0.003, 1))
    n_link(nt, dark_vein_col, bsdf.inputs['Base Color'])
    n_link(nt, dark_vein_col, trans.inputs['Color'])

    # normalized UV (x = span from wrist 0..1, y = across panel 0..1)
    sep_uv = nt.nodes.new("ShaderNodeSeparateXYZ")
    n_link(nt, tc.outputs['UV'], sep_uv.inputs['Vector'])
    root_fade = map_range(nt, sep_uv.outputs['X'], 0.05, 0.92, 1.0, 0.0, 'SMOOTHSTEP')
    # darker membrane near finger spars and outer trailing lobe edges
    v_inv = math_node(nt, 'SUBTRACT', 1.0, sep_uv.outputs['Y'])
    edge_dist = math_node(nt, 'MINIMUM', sep_uv.outputs['Y'], v_inv)
    lobe_shade = map_range(nt, edge_dist, 0.0, 0.22, 0.38, 1.0, 'SMOOTHSTEP')
    dark_vein_col2 = mix_color(nt, math_node(nt, 'SUBTRACT', 1.0, lobe_shade), dark_vein_col, (0.008, 0.001, 0.002, 1))
    n_link(nt, dark_vein_col2, bsdf.inputs['Base Color'])
    n_link(nt, dark_vein_col2, trans.inputs['Color'])
    # also multiply vein glow slightly toward lobe center
    root_fade = math_node(nt, 'MULTIPLY', root_fade, lobe_shade)

    v1 = nt.nodes.new("ShaderNodeTexVoronoi")
    v1.feature = 'DISTANCE_TO_EDGE'
    v1.inputs['Scale'].default_value = 2.3
    n_link(nt, vec_w, v1.inputs['Vector'])
    vein1 = map_range(nt, v1.outputs['Distance'], 0.0, 0.011, 1.0, 0.0, 'SMOOTHSTEP')

    veins = vein1
    veins_m = math_node(nt, 'MULTIPLY', veins, root_fade)

    em_col = color_ramp(nt, veins_m, [
        (0.0, (0.5, 0.02, 0.0)),
        (0.6, (1.0, 0.18, 0.01)),
        (1.0, (1.0, 0.45, 0.06)),
    ])
    n_link(nt, em_col, bsdf.inputs['Emission Color'])
    n_link(nt, math_node(nt, 'MULTIPLY', veins_m, 3.6), bsdf.inputs['Emission Strength'])

    bsdf.inputs['Roughness'].default_value = 0.54
    bsdf.inputs['Subsurface Weight'].default_value = 0.25
    bsdf.inputs['Subsurface Scale'].default_value = 0.15
    bsdf.inputs['Subsurface Radius'].default_value = (1.0, 0.3, 0.15)
    bsdf.inputs['Coat Weight'].default_value = 0.05

    # leather bump from vein network + fine grain
    leather_b = map_range(nt, v1.outputs['Distance'], 0.0, 0.05, 0.3, 1.0)
    h = math_node(nt, 'MULTIPLY', leather_b, math_node(nt, 'ADD', noise.outputs['Factor'], 0.4))
    bump = nt.nodes.new("ShaderNodeBump")
    bump.inputs['Strength'].default_value = 0.45
    bump.inputs['Distance'].default_value = 0.03
    n_link(nt, h, bump.inputs['Height'])
    n_link(nt, bump.outputs['Normal'], bsdf.inputs['Normal'])
    n_link(nt, bump.outputs['Normal'], trans.inputs['Normal'])
    return mat

def make_wing_bone_mat():
    mat, nt, out = new_mat("Dragon_Wing_Bones")
    bsdf = nt.nodes.new("ShaderNodeBsdfPrincipled")
    n_link(nt, bsdf.outputs['BSDF'], out.inputs['Surface'])
    tc = nt.nodes.new("ShaderNodeTexCoord")
    noise = nt.nodes.new("ShaderNodeTexNoise")
    noise.inputs['Scale'].default_value = 14.0
    noise.inputs['Detail'].default_value = 4.0
    n_link(nt, tc.outputs['Object'], noise.inputs['Vector'])
    col = color_ramp(nt, noise.outputs['Factor'], [
        (0.2, (0.015, 0.008, 0.008, 1)),
        (0.7, (0.06, 0.02, 0.014, 1)),
    ])
    n_link(nt, col, bsdf.inputs['Base Color'])
    bsdf.inputs['Roughness'].default_value = 0.52
    bsdf.inputs['Metallic'].default_value = 0.1
    bsdf.inputs['Coat Weight'].default_value = 0.06
    bump = nt.nodes.new("ShaderNodeBump")
    bump.inputs['Strength'].default_value = 0.3
    bump.inputs['Distance'].default_value = 0.02
    n_link(nt, noise.outputs['Factor'], bump.inputs['Height'])
    n_link(nt, bump.outputs['Normal'], bsdf.inputs['Normal'])
    return mat

def make_tail_blade_mat():
    return make_horn_mat("Tail_Blade_Obsidian", tip_col=(0.05, 0.03, 0.02, 1), mid_col=(0.015, 0.012, 0.015, 1), base_col=(0.008, 0.008, 0.01, 1), ember_tip=False)

def make_rock_mat():
    mat, nt, out = new_mat("Volcanic_Basalt_Rock")
    bsdf = nt.nodes.new("ShaderNodeBsdfPrincipled")
    n_link(nt, bsdf.outputs['BSDF'], out.inputs['Surface'])
    tc = nt.nodes.new("ShaderNodeTexCoord")
    geo = nt.nodes.new("ShaderNodeNewGeometry")

    noise = nt.nodes.new("ShaderNodeTexNoise")
    noise.inputs['Scale'].default_value = 2.2
    noise.inputs['Detail'].default_value = 8.0
    noise.inputs['Roughness'].default_value = 0.72
    n_link(nt, tc.outputs['Object'], noise.inputs['Vector'])
    vor = nt.nodes.new("ShaderNodeTexVoronoi")
    vor.feature = 'DISTANCE_TO_EDGE'
    vor.inputs['Scale'].default_value = 1.6
    n_link(nt, tc.outputs['Object'], vor.inputs['Vector'])

    col = color_ramp(nt, noise.outputs['Factor'], [
        (0.2, (0.004, 0.004, 0.006, 1)),
        (0.6, (0.011, 0.011, 0.014, 1)),
        (0.9, (0.026, 0.024, 0.026, 1)),
    ])
    n_link(nt, col, bsdf.inputs['Base Color'])
    bsdf.inputs['Roughness'].default_value = 0.84
    bsdf.inputs['Metallic'].default_value = 0.05
    bsdf.inputs['Coat Weight'].default_value = 0.06
    bsdf.inputs['Coat Roughness'].default_value = 0.5

    # glowing lava veins in rock fissures (stronger lower down near lava lake)
    sep = nt.nodes.new("ShaderNodeSeparateXYZ")
    n_link(nt, geo.outputs['Position'], sep.inputs['Vector'])
    height_mask = map_range(nt, sep.outputs['Z'], 1.8, -0.2, 0.05, 1.0, 'SMOOTHSTEP')
    n_mask = map_range(nt, noise.outputs['Factor'], 0.60, 0.78, 0.0, 1.0)
    crack = map_range(nt, vor.outputs['Distance'], 0.0, 0.010, 1.0, 0.0)
    glow = math_node(nt, 'MULTIPLY', crack, math_node(nt, 'MULTIPLY', height_mask, n_mask))
    n_link(nt, (1.0, 0.16, 0.01, 1), bsdf.inputs['Emission Color'])
    n_link(nt, math_node(nt, 'MULTIPLY', glow, 5.0), bsdf.inputs['Emission Strength'])

    fine_n = nt.nodes.new("ShaderNodeTexNoise")
    fine_n.inputs['Scale'].default_value = 18.0
    fine_n.inputs['Detail'].default_value = 8.0
    fine_n.inputs['Roughness'].default_value = 0.75
    n_link(nt, tc.outputs['Object'], fine_n.inputs['Vector'])
    bump = nt.nodes.new("ShaderNodeBump")
    bump.inputs['Strength'].default_value = 1.1
    bump.inputs['Distance'].default_value = 0.09
    h = math_node(nt, 'SUBTRACT', math_node(nt, 'ADD', math_node(nt, 'MULTIPLY', noise.outputs['Factor'], 0.7), math_node(nt, 'MULTIPLY', fine_n.outputs['Factor'], 0.3)), math_node(nt, 'MULTIPLY', crack, 0.35))
    n_link(nt, h, bump.inputs['Height'])
    n_link(nt, bump.outputs['Normal'], bsdf.inputs['Normal'])
    return mat

def make_lava_lake_mat():
    mat, nt, out = new_mat("Molten_Lava_Lake")
    nt.nodes.clear()
    out_n = nt.nodes.new("ShaderNodeOutputMaterial")
    em = nt.nodes.new("ShaderNodeEmission")
    bsdf = nt.nodes.new("ShaderNodeBsdfPrincipled")
    n_link(nt, bsdf.outputs['BSDF'], out_n.inputs['Surface'])

    tc = nt.nodes.new("ShaderNodeTexCoord")
    noise = nt.nodes.new("ShaderNodeTexNoise")
    noise.inputs['Scale'].default_value = 0.35
    noise.inputs['Detail'].default_value = 6.0
    noise.inputs['Distortion'].default_value = 1.4
    n_link(nt, tc.outputs['Object'], noise.inputs['Vector'])
    pos_w = vmath(nt, 'ADD', tc.outputs['Object'], vmath(nt, 'SCALE', vmath(nt, 'SUBTRACT', noise.outputs['Color'], (0.5, 0.5, 0.5)), scale=3.5))
    vor = nt.nodes.new("ShaderNodeTexVoronoi")
    vor.feature = 'DISTANCE_TO_EDGE'
    vor.inputs['Scale'].default_value = 0.16
    n_link(nt, pos_w, vor.inputs['Vector'])
    chan = map_range(nt, vor.outputs['Distance'], 0.0, 0.055, 1.0, 0.0, 'SMOOTHSTEP')
    hot = map_range(nt, noise.outputs['Factor'], 0.45, 0.80, 0.18, 1.0, 'SMOOTHSTEP')
    lava_fac = math_node(nt, 'MULTIPLY', chan, hot)
    col = color_ramp(nt, lava_fac, [
        (0.0, (0.003, 0.002, 0.002)),
        (0.25, (0.14, 0.01, 0.0)),
        (0.6, (0.55, 0.05, 0.002)),
        (0.85, (0.95, 0.2, 0.015)),
        (1.0, (1.0, 0.45, 0.07)),
    ])
    n_link(nt, col, bsdf.inputs['Base Color'])
    n_link(nt, col, bsdf.inputs['Emission Color'])
    n_link(nt, math_node(nt, 'MULTIPLY', lava_fac, 2.2), bsdf.inputs['Emission Strength'])
    bsdf.inputs['Roughness'].default_value = 0.92
    bsdf.inputs['Specular IOR Level'].default_value = 0.12
    return mat


# =============================================================================
# Materials instances
# =============================================================================
MAT_SCALE = make_scale_material()
MAT_BELLY = make_belly_mat()
MAT_BLADE = make_tail_blade_mat()
MAT_HORN = make_horn_mat()
MAT_HORN_EMBER = make_horn_mat("Dragon_Ember_Spikes", tip_col=(0.08, 0.035, 0.015, 1), mid_col=(0.022, 0.016, 0.02, 1), base_col=(0.01, 0.01, 0.014, 1), ember_tip=True)
MAT_CLAW = make_claw_mat()
MAT_TOOTH = make_tooth_mat()
MAT_EYE = make_eye_mat()
MAT_FLESH = make_flesh_mat("Dragon_Mouth_Flesh")
MAT_TONGUE = make_flesh_mat("Dragon_Tongue", (0.42, 0.06, 0.07, 1), 0.2)
MAT_GLOW = make_glow_mat("Magma_Core_Glow", (1.0, 0.24, 0.02, 1), 18.0)
MAT_EMBER = make_glow_mat("Floating_Ember_Glow", (1.0, 0.24, 0.025, 1), 14.0)
MAT_MEMBRANE = make_wing_membrane_mat()
MAT_WINGBONE = make_wing_bone_mat()
MAT_ROCK = make_rock_mat()
MAT_LAVA = make_lava_lake_mat()
MAT_BASALT_DARK = MAT_ROCK.copy()
MAT_BASALT_DARK.name = "Dark_Basalt_NoEmission"
for _n in MAT_BASALT_DARK.node_tree.nodes:
    if _n.type == 'BSDF_PRINCIPLED':
        for _l in list(_n.inputs['Emission Strength'].links):
            MAT_BASALT_DARK.node_tree.links.remove(_l)
        _n.inputs['Emission Strength'].default_value = 0.0

from mathutils import noise as mnoise

# =============================================================================
# Volcanic Crag & Lava Environment (built first for foot raycasting)
# =============================================================================
def make_rock_column(name, cx, cy, z_bottom, z_top, r_bottom, r_top, seed=1, flute_count=7, flute_amp=0.18,
                     n_theta=96, n_z=42, jag_top=0.35, mat=MAT_ROCK, coll="Environment"):
    verts, faces = [], []
    top_offsets = []
    for j in range(n_theta):
        th = 2 * math.pi * j / n_theta
        top_offsets.append(jag_top * (0.5 * math.sin(3 * th + seed) + 0.35 * math.sin(7 * th + seed * 2.1) + 0.25 * mnoise.noise(Vector((math.cos(th) * 3, math.sin(th) * 3, seed)))))
    for i in range(n_z):
        v = i / (n_z - 1)
        z_base = z_bottom + (z_top - z_bottom) * v
        r_base = r_bottom + (r_top - r_bottom) * (v ** 0.85)
        for j in range(n_theta):
            th = 2 * math.pi * j / n_theta
            # sharp craggy flutes using folded absolute noise + ridged terms (non-sinusoidal)
            fl = math.cos(flute_count * th + seed * 1.7 + 0.6 * math.sin(3 * th + seed))
            sharp_flute = (abs(fl) ** 1.6 - 0.55) * flute_amp * 1.4
            n1 = mnoise.noise(Vector((math.cos(th) * 6.5 + seed, math.sin(th) * 6.5, z_base * 1.1))) * 0.26
            n2 = mnoise.noise(Vector((math.cos(th) * 15.0 + seed, math.sin(th) * 15.0, z_base * 2.4))) * 0.09
            r = r_base * (1.0 + sharp_flute + n1 + n2)
            z = z_base + (top_offsets[j] * (v ** 4) if v > 0.5 else 0.0)
            verts.append((cx + r * math.cos(th), cy + r * math.sin(th), z))
    for i in range(n_z - 1):
        for j in range(n_theta):
            j2 = (j + 1) % n_theta
            a = i * n_theta + j
            b = i * n_theta + j2
            c = (i + 1) * n_theta + j2
            d = (i + 1) * n_theta + j
            faces.append((a, b, c, d))
    # cap top with slightly uneven fan (center pushed slightly up for dome/peak feel)
    ci = len(verts)
    verts.append((cx, cy, z_top + jag_top * 0.4 + 0.15))
    for j in range(n_theta):
        faces.append((ci, (n_z - 1) * n_theta + j, (n_z - 1) * n_theta + (j + 1) % n_theta))
    robj = make_mesh_obj(name, verts, faces, coll, mat, smooth=True)
    if "FarPeak" not in name:
        rsub = robj.modifiers.new("Subsurf", 'SUBSURF')
        rsub.levels = 1
        rsub.render_levels = 1
    return robj

perch_rocks = []
rock_objs = []

FORE_FOOT_L = to_world(Vector((2.55, -2.65, 0.0)))
FORE_FOOT_R = to_world(Vector((-2.5, -2.55, 0.0)))

crag_main = make_rock_column("Crag_Main", 0.0, 0.2, -1.8, 1.35, 11.5, 4.6, seed=3, flute_count=11, flute_amp=0.2, n_theta=160, n_z=80, jag_top=0.32, mat=MAT_BASALT_DARK)
perch_rocks.append(crag_main)
rock_objs.append(crag_main)

pin_l = make_rock_column("Crag_Pinnacle_L", FORE_FOOT_L.x, FORE_FOOT_L.y, -1.5, 2.45, 3.2, 2.1, seed=7, flute_count=7, flute_amp=0.12, n_theta=96, n_z=40, jag_top=0.05, mat=MAT_BASALT_DARK)
pin_r = make_rock_column("Crag_Pinnacle_R", FORE_FOOT_R.x, FORE_FOOT_R.y, -1.5, 1.85, 3.2, 2.15, seed=17, flute_count=7, flute_amp=0.12, n_theta=96, n_z=40, jag_top=0.05, mat=MAT_BASALT_DARK)
perch_rocks.extend([pin_l, pin_r])
rock_objs.extend([pin_l, pin_r])

def make_hex_column(name, base_center, top_center, radius, mat, seed=0):
    b = Vector(base_center)
    t = Vector(top_center)
    up = (t - b).normalized()
    e1 = up.cross(Vector((0, 1, 0))).normalized()
    e2 = up.cross(e1).normalized()
    verts, faces = [], []
    mid_c = b.lerp(t, 0.55) + Vector((0.12 * math.sin(seed), 0.12 * math.cos(seed * 1.3), 0))
    for frac in (0.0, 0.55, 1.0):
        center = b.lerp(t, frac) if frac != 0.55 else mid_c
        for k in range(6):
            a = 2 * math.pi * k / 6.0 + 0.25 + 0.05 * math.sin(seed)
            rr = radius * (0.86 + 0.24 * abs(math.sin(k * 2.3 + seed * 0.7 + frac * 3.0)))
            verts.append(center + (e1 * math.cos(a) + e2 * math.sin(a)) * rr)
    for r in range(2):
        for k in range(6):
            k2 = (k + 1) % 6
            faces.append((r * 6 + k, r * 6 + k2, (r + 1) * 6 + k2, (r + 1) * 6 + k))
    ci = len(verts)
    verts.append(t + Vector((0, 0, 0.08)))
    for k in range(6):
        faces.append((ci, 12 + k, 12 + (k + 1) % 6))
    ob = make_mesh_obj(name, verts, faces, "Environment", mat, smooth=False)
    return ob

TAIL_APPROX_XY = [(-5.2, 2.6), (-7.8, -0.2), (-8.2, -4.5), (-6.6, -7.8), (-4.9, -8.8)]
def clear_of_tail(x, y, r=2.2):
    for tx, ty in TAIL_APPROX_XY:
        if (x - tx) ** 2 + (y - ty) ** 2 < r * r:
            return False
    return True

front_dir = Vector((11.5, -23.5)).normalized()
# Basalt columns kept on lower outer flanks & distant lava, clear of feet and foreground legs
for hk in range(0):
    ha = hk * 2.39996 + 0.4
    hr = 6.8 + (hk % 7) * 1.15
    hx, hy = math.cos(ha) * hr, math.sin(ha) * hr + 0.2
    if not clear_of_tail(hx, hy, 2.4):
        continue
    if Vector((hx - FORE_FOOT_L.x, hy - FORE_FOOT_L.y)).length < 4.5 or Vector((hx - FORE_FOOT_R.x, hy - FORE_FOOT_R.y)).length < 4.5:
        continue
    rel = Vector((hx, hy - 0.2)).normalized()
    toward_cam = rel.dot(front_dir)
    if toward_cam > -0.2:
        continue  # keep columns to back/sides only; clean craggy rock & paws in front
    top_z = max(0.2, (2.2 - (hr - 6.8) * 0.22) + 0.6 * math.sin(hk * 3.3))
    tilt = Vector((math.cos(ha) * (0.9 + hr * 0.09), math.sin(ha) * (0.9 + hr * 0.09), 0))
    make_hex_column(f"BasaltColumn_{hk}", (hx - tilt.x * 0.4, hy - tilt.y * 0.4, -2.5), (hx + tilt.x * 0.5, hy + tilt.y * 0.5, top_z), 0.65 + 0.3 * abs(math.sin(hk * 1.7)), MAT_BASALT_DARK, seed=hk)

# Mid-ground sea stacks rising from lava (kept out of foreground sightline)
mid_stacks = [
    (-24, 16, 10.5, 3.0), (26, 18, 12.0, 3.4), (36, -2, 8.5, 2.6), (-32, -2, 7.5, 2.4),
    (8, 32, 14.5, 4.0), (-10, 34, 13.0, 3.6), (34, 28, 17.0, 4.2), (-32, 28, 15.0, 3.8),
    (-26, -16, 5.0, 1.8), (36, -14, 6.0, 2.0),
]
for k, (mx, my, mh, mr) in enumerate(mid_stacks):
    rock_objs.append(make_rock_column(f"SeaStack_{k}", mx, my, -2.0, mh, mr * 1.7, mr * 0.18, seed=30 + k, flute_count=7, flute_amp=0.24, n_theta=48, n_z=24, jag_top=mh * 0.18, mat=MAT_BASALT_DARK, coll="Environment"))

# Distant jagged volcanic mountain ring
for k in range(26):
    ang = 2 * math.pi * k / 26.0 + 0.1
    dist = 76.0 + 18.0 * math.sin(k * 2.7)
    mx, my = math.cos(ang) * dist, math.sin(ang) * dist
    mh = 16.0 + 14.0 * abs(math.sin(k * 1.9 + 1.0))
    mr = 15.0 + 6.0 * abs(math.cos(k * 3.1))
    rock_objs.append(make_rock_column(f"FarPeak_{k}", mx, my, -4.0, mh, mr, mr * 0.05, seed=80 + k, flute_count=6, flute_amp=0.22, n_theta=36, n_z=16, jag_top=mh * 0.2, mat=MAT_BASALT_DARK, coll="Environment"))

# Lava lake
bpy.ops.mesh.primitive_plane_add(size=320, location=(0, 0, -1.1))
lava_plane = bpy.context.active_object
lava_plane.name = "Lava_Lake"
for c in list(lava_plane.users_collection):
    c.objects.unlink(lava_plane)
COLLS["Environment"].objects.link(lava_plane)
lava_plane.data.materials.append(MAT_LAVA)

bpy.context.view_layer.update()

def ground_height(x, y):
    best = -10.0
    for ro in perch_rocks:
        hit, loc, norm, idx = ro.ray_cast(Vector((x, y, 60.0)), Vector((0, 0, -1)))
        if hit and loc.z > best:
            best = loc.z
    return best

# =============================================================================
# Main Body Spine (tail tip -> head-neck junction)
# =============================================================================
spine_ctrl = [
    # Tail defined in world coordinates: arcs around left flank and curls its spade tip up at far-left
    ((-3.7, -8.8, 6.4), 0.042, 0.042),
    ((-4.9, -8.8, 5.2), 0.068, 0.068),
    ((-6.6, -7.8, 3.6), 0.125, 0.125),
    ((-8.2, -4.5, 2.5), 0.20, 0.20),
    ((-7.8, -0.2, 2.7), 0.30, 0.30),
    ((-5.2, 2.6, 3.9), 0.43, 0.43),
    (to_world(Vector((-0.4, 3.8, 4.2))), 0.62, 0.64),
    (to_world(Vector((0.0, 2.6, 4.85))), 0.92, 0.94),
    (to_world(Vector((0.0, 1.4, 5.05))), 1.24, 1.24),   # pelvis
    (to_world(Vector((0.0, 0.25, 5.55))), 1.36, 1.34),
    (to_world(Vector((0.0, -0.95, 6.3))), 1.58, 1.66),  # massive barrel chest
    (to_world(Vector((0.05, -2.15, 7.05))), 1.32, 1.34),
    (to_world(Vector((0.12, -3.05, 7.95))), 1.08, 1.12),
    (to_world(Vector((0.38, -3.55, 8.85))), 0.88, 0.94),
    (to_world(Vector((0.92, -3.55, 9.65))), 0.74, 0.80),
    (to_world(Vector((1.62, -4.05, 10.32))), 0.68, 0.72),
    (WORLD_HEAD_ORIGIN, 0.66, 0.70),
]
N_SPINE = 560
spine_pts = sample_spline([c[0] for c in spine_ctrl], N_SPINE)
spine_rx = interp_values([c[1] for c in spine_ctrl], N_SPINE)
spine_rz = interp_values([c[2] for c in spine_ctrl], N_SPINE)
spine_frames_list = spine_frames(spine_pts)

# Body loft (dorsal boost & flattened belly for anatomy)
body_v, body_f, body_uv = loft(spine_pts, spine_rx, spine_rz, sides=64, dorsal_boost=1.08, bottom_flat=0.10)

body_gb = GeoBuilder()
body_gb.add(body_v, body_f, body_uv)

# Muscle bulges fused into body
muscle_blobs = [
    # pectorals & shoulder masses
    ((0.76, -2.05, 5.95), (0.78, 0.95, 0.88), (0.2, 0.15, 0.25)),
    ((-0.76, -2.05, 5.95), (0.78, 0.95, 0.88), (0.2, -0.15, -0.25)),
    ((1.22, -1.05, 7.0), (0.78, 1.02, 0.92), (0.1, 0.2, 0.2)),
    ((-1.22, -1.05, 7.0), (0.78, 1.02, 0.92), (0.1, -0.2, -0.2)),
    # haunch masses
    ((1.02, 1.85, 5.05), (0.92, 1.15, 1.05), (0.0, 0.35, 0.2)),
    ((-1.02, 1.85, 5.05), (0.92, 1.15, 1.05), (0.0, 0.35, -0.2)),
]
for center, radii, rot in muscle_blobs:
    v, f = ellipsoid_geom(to_world(center), radii, ROT3 @ Euler(rot).to_matrix(), subdiv=3)
    body_gb.add(v, f)

# Neck side tendon bulges along neck curve
for i in range(int(N_SPINE * 0.70), int(N_SPINE * 0.94), 8):
    T, S, U = spine_frames_list[i]
    for sgn in (-1, 1):
        c = spine_pts[i] + S * (sgn * spine_rx[i] * 0.58) - U * (spine_rz[i] * 0.32)
        rot = T.to_track_quat('Y', 'Z').to_matrix()
        v, f = ellipsoid_geom(c, (0.30, 0.72, 0.34), rot, subdiv=2)
        body_gb.add(v, f)

# Build foot claws (after limbs add to claw_gb)
# =============================================================================
# Grounded Limbs (positions derived from raycast rock heights)
# =============================================================================
limb_lofts = []
claw_gb = GeoBuilder()
toe_gb = GeoBuilder()

def add_clawed_foot(foot_pos, forward_dir, side_dir, spread=0.26, scale_len=0.78, n_toes=4):
    foot_pos = Vector(foot_pos)
    fwd = Vector(forward_dir).normalized()
    sd = Vector(side_dir).normalized()
    gb_palm_v, gb_palm_f = ellipsoid_geom(foot_pos, (0.36, 0.42, 0.25), fwd.to_track_quat('Y', 'Z').to_matrix(), subdiv=3)
    body_gb.add(gb_palm_v, gb_palm_f)
    for k in range(n_toes):
        frac = (k - (n_toes - 1) / 2.0) / max((n_toes - 1) / 2.0, 1)
        tdir = (fwd + sd * frac * spread * 2.6).normalized()
        tlen = scale_len * (1.0 - 0.16 * abs(frac))
        base = foot_pos + sd * frac * 0.28 + Vector((0, 0, 0.04))
        mid = base + tdir * (tlen * 0.55) + Vector((0, 0, -0.02))
        tip = base + tdir * tlen + Vector((0, 0, -0.08))
        tv, tf, tuv = loft(sample_spline([base, mid, tip], 12), interp_values([0.16, 0.14, 0.10], 12), interp_values([0.15, 0.13, 0.09], 12), sides=14)
        body_gb.add(tv, tf, tuv)
        c_base = tip - tdir * 0.02 + Vector((0, 0, 0.06))
        c_mid = tip + tdir * 0.28 + Vector((0, 0, 0.08))
        c_tip = tip + tdir * 0.56 + Vector((0, 0, -0.12))
        cv, cf, cuv = curved_horn_geom(c_base, c_mid, c_tip, 0.088, 0.006, sides=12, n_len=14, profile_power=0.95)
        claw_gb.add(cv, cf, cuv)
    h_base = foot_pos - fwd * 0.26 + Vector((0, 0, 0.06))
    h_tip = foot_pos - fwd * 0.75 + Vector((0, 0, 0.28))
    cv, cf, cuv = curved_horn_geom(h_base, (h_base + h_tip) * 0.5 + Vector((0, 0, 0.1)), h_tip, 0.10, 0.006, sides=10, n_len=12)
    claw_gb.add(cv, cf, cuv)

def limb_tube(points, radii, up_hint=Vector((0, 0, 1)), sides=24):
    n = len(points)
    v, f, uv = loft(points, interp_values(radii, n), interp_values([r * 0.92 for r in radii], n), sides=sides, up_hint=up_hint)
    body_gb.add(v, f, uv)

def off3(x, y, z):
    return ROT3 @ Vector((x, y, z))

# Forelimbs: feet raycast directly onto world rock pinnacles
for sgn, fwp in [(1, FORE_FOOT_L), (-1, FORE_FOOT_R)]:
    fx, fy = fwp.x, fwp.y
    gz = ground_height(fx, fy)
    foot = Vector((fx, fy, gz + 0.27))
    wrist = foot + off3(sgn * 0.06, 0.22, 0.56)
    elbow = to_world(Vector((sgn * 2.35, -0.85, (gz + 1.95 if sgn < 0 else gz + 1.5)))) if False else foot + off3(sgn * 0.35, 1.35, 1.35 if sgn > 0 else 1.6)
    shoulder = to_world(Vector((sgn * 1.28, -1.35, 6.65)))
    ua_mid = shoulder.lerp(elbow, 0.5) + off3(sgn * 0.28, 0.05, 0.05)
    fa_mid = elbow.lerp(wrist, 0.5) + off3(sgn * 0.12, -0.14, 0.0)
    limb_tube(sample_spline([shoulder, ua_mid, elbow], 24), [0.74, 0.78, 0.50], ROT3 @ Vector((0, -1, 0)))
    limb_tube(sample_spline([elbow, fa_mid, wrist], 22), [0.50, 0.52, 0.34], ROT3 @ Vector((0, -1, 0)))
    limb_tube(sample_spline([wrist, wrist.lerp(foot, 0.5), foot + off3(0, -0.05, 0.05)], 14), [0.34, 0.30, 0.28], ROT3 @ Vector((0, -1, 0)))
    add_clawed_foot(foot, off3(0.10 * sgn, -1, 0), off3(1, 0, 0), scale_len=0.80)

# Hindlimbs: digitigrade with strong thigh, forward knee, back hock (world grounded)
for sgn in (1, -1):
    lfoot = Vector((sgn * 2.35, 1.45, 0.0))
    fw = to_world(lfoot)
    hx, hy = fw.x, fw.y
    gz = ground_height(hx, hy)
    foot = Vector((hx, hy, gz + 0.27))
    ankle = foot + off3(sgn * 0.05, 0.12, 0.78)
    hock = foot + off3(sgn * 0.22, 1.1, 1.28)
    knee = foot + off3(0.0, -0.83, 2.03)
    hip = to_world(Vector((sgn * 1.12, 1.85, 5.05)))
    thigh_mid = hip.lerp(knee, 0.5) + off3(sgn * 0.34, -0.12, 0.0)
    shin_mid = knee.lerp(hock, 0.5)
    limb_tube(sample_spline([hip, thigh_mid, knee], 26), [1.0, 1.02, 0.58], ROT3 @ Vector((0, -1, 0)))
    limb_tube(sample_spline([knee, shin_mid, hock], 22), [0.56, 0.54, 0.40], ROT3 @ Vector((0, -1, 0)))
    limb_tube(sample_spline([hock, hock.lerp(ankle, 0.5), ankle], 16), [0.38, 0.34, 0.31], ROT3 @ Vector((0, -1, 0)))
    limb_tube(sample_spline([ankle, ankle.lerp(foot, 0.5), foot + off3(0, -0.05, 0.05)], 14), [0.31, 0.29, 0.28], ROT3 @ Vector((0, -1, 0)))
    add_clawed_foot(foot, off3(0.14 * sgn, -1, 0), off3(1, 0, 0), scale_len=0.86)
    v, f = ellipsoid_geom(hock, (0.40, 0.40, 0.40), None, subdiv=2)
    body_gb.add(v, f)

claw_gb.build("Dragon_Foot_Claws", "Dragon_Crest_Armor", MAT_CLAW)

# =============================================================================
# Head Skull (fused to neck via remesh)
# =============================================================================
HEAD_SCALE = 1.22
head_origin = WORLD_HEAD_ORIGIN.copy()
hfwd = WORLD_HEAD_FWD.copy()
hup = (Vector((0, 0, 1)) - hfwd * hfwd.z).normalized()
hx_axis = hfwd.cross(hup).normalized()
hz_axis = hx_axis.cross(hfwd).normalized()
head_rot = Matrix((hx_axis, hfwd, hz_axis)).transposed()
head_world_mat = Matrix.Translation(head_origin) @ head_rot.to_4x4() @ Matrix.Scale(HEAD_SCALE, 4)

skull_ctrl = [
    # y, rx, rz, zc (shorter, deeper, more powerful reptilian skull)
    (-0.42, 0.46, 0.44, 0.02),
    (-0.10, 0.69, 0.54, 0.05),
    (0.22, 0.79, 0.58, 0.07),
    (0.58, 0.74, 0.56, 0.07),
    (0.95, 0.61, 0.49, 0.05),
    (1.42, 0.52, 0.44, 0.01),
    (1.92, 0.48, 0.39, -0.03),
    (2.28, 0.44, 0.33, -0.07),
    (2.52, 0.32, 0.26, -0.10),
    (2.64, 0.13, 0.14, -0.12),
]
# Build skull along local Y (need loft along +Y points with up_hint=+Z)
skull_ys = [c[0] for c in skull_ctrl]
skull_pts_local = [Vector((0, c[0], c[3])) for c in skull_ctrl]
SK_N = 120
skull_pts_l = sample_spline(skull_pts_local, SK_N)
sk_rx = interp_values([c[1] for c in skull_ctrl], SK_N)
sk_rz = interp_values([c[2] for c in skull_ctrl], SK_N)
# Note: loft with up_hint=Z for points along +Y gives T=(0,1,0), S=T×Z=(1,0,0) (+X), U=S×T=(0,0,1). Correct!
sk_v, sk_f, sk_uv = loft(skull_pts_l, sk_rx, sk_rz, sides=48, up_hint=Vector((0, 0, 1)), squareness=2.35, bottom_flat=0.28, dorsal_boost=1.04)
body_gb.add_transformed(sk_v, sk_f, head_world_mat, sk_uv)

# Skull ridge & muscle add-ons (local coords -> head_world_mat)
def head_local_point_to_snout(y):
    # interpolate rx, rz, zc at head-local y
    for i in range(len(skull_ys) - 1):
        if skull_ys[i] <= y <= skull_ys[i + 1]:
            t = (y - skull_ys[i]) / (skull_ys[i + 1] - skull_ys[i])
            return (skull_ctrl[i][1] * (1 - t) + skull_ctrl[i + 1][1] * t,
                    skull_ctrl[i][2] * (1 - t) + skull_ctrl[i + 1][2] * t,
                    skull_ctrl[i][3] * (1 - t) + skull_ctrl[i + 1][3] * t)
    return (skull_ctrl[-1][1], skull_ctrl[-1][2], skull_ctrl[-1][3])

# Brow ridges (fierce angry brow)
for sx in (-1, 1):
    bv, bf, buv = curved_horn_geom((sx * 0.30, 0.22, 0.44), (sx * 0.63, 0.76, 0.60), (sx * 0.40, 1.34, 0.33), 0.19, 0.06, sides=18, n_len=24, profile_power=0.55)
    body_gb.add_transformed(bv, bf, head_world_mat, buv)
    # Cheek / jaw muscle boss
    cv, cf = ellipsoid_geom((sx * 0.62, 0.26, -0.06), (0.24, 0.46, 0.30), Euler((0, sx * -0.15, sx * 0.2)).to_matrix(), subdiv=3)
    body_gb.add_transformed(cv, cf, head_world_mat)
    # Nostril boss bump
    nv, nf = ellipsoid_geom((sx * 0.27, 2.18, 0.14), (0.13, 0.22, 0.11), None, subdiv=2)
    body_gb.add_transformed(nv, nf, head_world_mat)

# Nasal dorsal crest ridge
nb_pts_l = [Vector((0, 0.72, 0.52)), Vector((0, 1.55, 0.43)), Vector((0, 2.50, 0.27))]
nb_pts = sample_spline(nb_pts_l, 30)
nb_v, nb_f, nb_uv = loft(nb_pts, interp_values([0.16, 0.14, 0.09], 30), interp_values([0.15, 0.12, 0.08], 30), sides=20, up_hint=Vector((0, 1, 0)))
body_gb.add_transformed(nb_v, nb_f, head_world_mat, nb_uv)

# Fuse all body parts via Voxel Remesh
print("Building body mesh & applying Voxel Remesh...")
body_obj = body_gb.build("Dragon_Body", "Dragon_Body", MAT_SCALE)
rem = body_obj.modifiers.new("VoxelFuse", 'REMESH')
rem.mode = 'VOXEL'
rem.voxel_size = 0.026
rem.use_smooth_shade = True

sm = body_obj.modifiers.new("OrganicSmooth", 'SMOOTH')
sm.factor = 0.55
sm.iterations = 4

bpy.context.view_layer.update()
deps = bpy.context.evaluated_depsgraph_get()
ev = body_obj.evaluated_get(deps)
new_me = bpy.data.meshes.new_from_object(ev)
new_me.name = "Dragon_Body_Fused_Mesh"
old_me = body_obj.data
body_obj.modifiers.clear()
body_obj.data = new_me
bpy.data.meshes.remove(old_me)
new_me.materials.clear()
new_me.materials.append(MAT_SCALE)
new_me.polygons.foreach_set("use_smooth", [True] * len(new_me.polygons))

sub = body_obj.modifiers.new("Subsurf", 'SUBSURF')
sub.levels = 1
sub.render_levels = 1
print("Fused body polygons:", len(new_me.polygons))

# Lower jaw kept separate for crisp open mouth
jaw_angle = math.radians(-27.0)
hinge_local = Vector((0, 0.42, -0.24))
jaw_local_mat = Matrix.Translation(hinge_local) @ Matrix.Rotation(jaw_angle, 4, 'X')
jaw_world_mat = head_world_mat @ jaw_local_mat

jaw_ctrl = [
    (-0.15, 0.40, 0.19, -0.24),
    (0.20, 0.47, 0.22, -0.24),
    (0.75, 0.42, 0.20, -0.22),
    (1.28, 0.36, 0.175, -0.20),
    (1.80, 0.29, 0.145, -0.18),
    (2.06, 0.19, 0.11, -0.17),
    (2.15, 0.08, 0.065, -0.165),
]
jaw_pts_l = sample_spline([Vector((0, c[0], c[3])) for c in jaw_ctrl], 80)
j_rx = interp_values([c[1] for c in jaw_ctrl], 80)
j_rz = interp_values([c[2] for c in jaw_ctrl], 80)
jv, jf, juv = loft(jaw_pts_l, j_rx, j_rz, sides=36, up_hint=Vector((0, 0, 1)), squareness=2.3)
jaw_obj = make_mesh_obj("Dragon_Lower_Jaw", [jaw_world_mat @ Vector(p) for p in jv], jf, "Dragon_Body", MAT_SCALE, True, juv)
jsub = jaw_obj.modifiers.new("Subsurf", 'SUBSURF')
jsub.levels = 1
jsub.render_levels = 2

def jaw_rx_at(y):
    for i in range(len(jaw_ctrl) - 1):
        if jaw_ctrl[i][0] <= y <= jaw_ctrl[i + 1][0]:
            t = (y - jaw_ctrl[i][0]) / (jaw_ctrl[i + 1][0] - jaw_ctrl[i][0])
            return tuple(jaw_ctrl[i][k] * (1 - t) + jaw_ctrl[i + 1][k] * t for k in (1, 2, 3))
    return (jaw_ctrl[-1][1], jaw_ctrl[-1][2], jaw_ctrl[-1][3])

# =============================================================================
# Post-remesh crisp details: Teeth, Gums, Tongue, Palate, Mouth Web, Throat Glow
# =============================================================================
tooth_gb = GeoBuilder()
gum_gb = GeoBuilder()

# Upper teeth & gum ridge
for sx in (-1, 1):
    # gum tube along upper tooth line
    gum_pts = []
    for k in range(40):
        yy = 0.42 + (2.50 - 0.42) * k / 39
        rx, rz, zc = head_local_point_to_snout(yy)
        gum_pts.append(Vector((sx * rx * 0.84, yy, zc - rz * 0.68)))
    gv, gf, guv = loft(gum_pts, [0.048] * len(gum_pts), [0.042] * len(gum_pts), sides=10)
    gum_gb.add_transformed(gv, gf, head_world_mat, guv)

    n_ut = 14
    for i in range(n_ut):
        yy = 0.58 + (2.46 - 0.58) * i / (n_ut - 1)
        rx, rz, zc = head_local_point_to_snout(yy)
        root = Vector((sx * rx * 0.85, yy, zc - rz * 0.68))
        is_canine = (i == 1 or i == 10)
        L = (0.45 if i == 1 else 0.36) if is_canine else random.uniform(0.19, 0.27)
        rb = 0.072 if is_canine else random.uniform(0.034, 0.048)
        tip = root + Vector((-sx * 0.10, 0.02, -L))
        mid = root.lerp(tip, 0.5) + Vector((-sx * 0.025, 0.015, 0))
        tv, tf, tuv = curved_horn_geom(root, mid, tip, rb, 0.004, sides=10, n_len=12, profile_power=1.15)
        tooth_gb.add_transformed(tv, tf, head_world_mat, tuv)

# Lower teeth & gums in jaw local
for sx in (-1, 1):
    gum_pts = []
    for k in range(36):
        yy = 0.35 + (2.04 - 0.35) * k / 35
        rx, rz, zc = jaw_rx_at(yy)
        gum_pts.append(Vector((sx * rx * 0.83, yy, zc + rz * 0.68)))
    gv, gf, guv = loft(gum_pts, [0.042] * len(gum_pts), [0.036] * len(gum_pts), sides=10)
    gum_gb.add_transformed(gv, gf, jaw_world_mat, guv)
    n_lt = 13
    for i in range(n_lt):
        yy = 0.55 + (2.02 - 0.55) * i / (n_lt - 1)
        rx, rz, zc = jaw_rx_at(yy)
        root = Vector((sx * rx * 0.84, yy, zc + rz * 0.70))
        is_canine = (i == 1 or i == 9)
        L = (0.33 if i == 1 else 0.26) if is_canine else random.uniform(0.15, 0.22)
        rb = 0.062 if is_canine else random.uniform(0.030, 0.042)
        tip = root + Vector((-sx * 0.09, 0.02, L))
        mid = root.lerp(tip, 0.5) + Vector((-sx * 0.02, 0.015, 0))
        tv, tf, tuv = curved_horn_geom(root, mid, tip, rb, 0.004, sides=10, n_len=12, profile_power=1.15)
        tooth_gb.add_transformed(tv, tf, jaw_world_mat, tuv)

tooth_gb.build("Dragon_Fangs_Teeth", "Dragon_Head_Details", MAT_TOOTH)
gum_gb.build("Dragon_Gums", "Dragon_Head_Details", MAT_FLESH)

# Upper palate roof
pal_v, pal_f = [], []
PU, PV = 30, 14
for i in range(PU):
    yy = 0.22 + (2.50 - 0.22) * i / (PU - 1)
    rx, rz, zc = head_local_point_to_snout(yy)
    for j in range(PV):
        v = j / (PV - 1)
        x = (v * 2 - 1) * rx * 0.82
        # slightly arched palate
        z = zc - rz * 0.66 + 0.06 * (1 - (v * 2 - 1) ** 2)
        pal_v.append(head_world_mat @ Vector((x, yy, z)))
for i in range(PU - 1):
    for j in range(PV - 1):
        a = i * PV + j
        pal_f.append((a, a + 1, a + PV + 1, a + PV))
pal_obj = make_mesh_obj("Dragon_Palate", pal_v, pal_f, "Dragon_Head_Details", MAT_FLESH, True)
psol = pal_obj.modifiers.new("Sol", 'SOLIDIFY')
psol.thickness = 0.03

# Tongue on lower jaw floor
tg_pts = [Vector((0, 0.15, -0.05)), Vector((0, 0.75, -0.04)), Vector((0, 1.35, -0.035)), Vector((0, 1.78, -0.045))]
tg_s = sample_spline(tg_pts, 40)
tg_v, tg_f, tg_uv = loft(tg_s, interp_values([0.16, 0.23, 0.19, 0.05], 40), interp_values([0.04, 0.055, 0.045, 0.015], 40), sides=20)
tg_obj = make_mesh_obj("Dragon_Tongue", [jaw_world_mat @ Vector(p) for p in tg_v], tg_f, "Dragon_Head_Details", MAT_TONGUE, True, tg_uv)
tsub = tg_obj.modifiers.new("Subsurf", 'SUBSURF')
tsub.levels = 1
tsub.render_levels = 1

# Mouth corner webs (commissure) so mouth isn't see-through at back
web_gb = GeoBuilder()
for sx in (-1, 1):
    wv, wf = [], []
    WU, WV = 18, 8
    for i in range(WU):
        t_u = i / (WU - 1)
        yy = 0.18 + (1.30 - 0.18) * t_u
        rx, rz, zc = head_local_point_to_snout(yy)
        yy_u = 0.18 + (1.15 - 0.18) * t_u
        rx, rz, zc = head_local_point_to_snout(yy_u)
        top_p = Vector((sx * rx * 0.88, yy_u, zc - rz * 0.66))
        y_rel = yy_u - hinge_local.y
        jrx, jrz, jzc = jaw_rx_at(max(y_rel / 1.0, 0.2)) if 0.2 < y_rel < 2.3 else (0.4, 0.17, -0.22)
        bot_j = Vector((sx * jrx * 0.9, y_rel, jzc + jrz * 0.7))
        bot_p = jaw_local_mat @ bot_j
        for j in range(WV):
            v = j / (WV - 1)
            p = top_p.lerp(bot_p, v)
            p.x -= sx * (0.055 * math.sin(math.pi * v))  # slight inward curve
            wv.append(head_world_mat @ p)
    for i in range(WU - 1):
        for j in range(WV - 1):
            a = i * WV + j
            if sx > 0:
                wf.append((a, a + WV, a + WV + 1, a + 1))
            else:
                wf.append((a, a + 1, a + WV + 1, a + WV))
    web_gb.add(wv, wf)
web_obj = web_gb.build("Dragon_Mouth_Webs", "Dragon_Head_Details", MAT_FLESH)
wsub = web_obj.modifiers.new("Subsurf", 'SUBSURF')
wsub.levels = 1
wsub.render_levels = 1

# Glowing throat core inside mouth
throat_local = Vector((0, 1.15, -0.22))
throat_pos = head_world_mat @ throat_local
bm = bmesh.new()
bmesh.ops.create_uvsphere(bm, u_segments=24, v_segments=16, radius=0.30 * HEAD_SCALE)
throat_me = bpy.data.meshes.new("ThroatGlowMesh")
bm.to_mesh(throat_me)
bm.free()
throat_obj = bpy.data.objects.new("Throat_Fire_Glow", throat_me)
link_obj(throat_obj, "Dragon_Head_Details")
throat_obj.location = throat_pos
throat_obj.scale = (1.0, 1.4, 0.7)
throat_obj.rotation_euler = head_rot.to_euler()
throat_me.materials.append(MAT_GLOW)

# =============================================================================
# Eyes & Eyelids & Nostrils
# =============================================================================
eye_mat_objs = []
for sx in (-1, 1):
    eye_local = Vector((sx * 0.50, 0.86, 0.24))
    eye_world = head_world_mat @ eye_local
    n_local = Vector((sx * 0.80, 0.57, 0.14)).normalized()
    n_world = (head_rot.to_3x3() @ n_local).normalized()
    up_w = (head_rot.to_3x3() @ Vector((0, 0, 1))).normalized()
    ey = n_world
    ex = ey.cross(up_w).normalized()
    ez = ex.cross(ey).normalized()
    erot = Matrix((ex, ey, ez)).transposed()

    ev, ef = ellipsoid_geom((0, 0, 0), (0.158, 0.145, 0.158), None, subdiv=4)
    e_obj = make_mesh_obj(f"Dragon_Eye_{'L' if sx > 0 else 'R'}", ev, ef, "Dragon_Head_Details", MAT_EYE, True)
    e_obj.matrix_world = Matrix.Translation(eye_world) @ erot.to_4x4() @ Matrix.Scale(HEAD_SCALE, 4)

    # Eyelid rim torus (tilted slightly for fierce slant)
    tv, tf = torus_geom(eye_local, n_local, 0.168, 0.045, scale_xy=(1.06, 0.86), seg_major=36, seg_minor=12)
    # rotate eyelid around local X slightly? use ellipse scale already; add upper heavy brow fold via another partial torus
    make_mesh_obj(f"Dragon_Eyelid_{'L' if sx > 0 else 'R'}", [head_world_mat @ Vector(p) for p in tv], tf, "Dragon_Head_Details", MAT_WINGBONE, True)

# Nostrils
for sx in (-1, 1):
    n_local_pos = Vector((sx * 0.28, 2.20, 0.17))
    n_axis = Vector((sx * 0.6, -0.2, 1.0)).normalized()
    tv, tf = torus_geom(n_local_pos, n_axis, 0.085, 0.035, scale_xy=(1.25, 0.85), seg_major=24, seg_minor=10)
    make_mesh_obj(f"Nostril_Rim_{sx}", [head_world_mat @ Vector(p) for p in tv], tf, "Dragon_Head_Details", MAT_HORN, True)
    cv, cf = ellipsoid_geom(n_local_pos, (0.075, 0.075, 0.06), None, subdiv=2)
    make_mesh_obj(f"Nostril_Dark_{sx}", [head_world_mat @ Vector(p) for p in cv], cf, "Dragon_Head_Details", MAT_CLAW, True)
    gv, gf = ellipsoid_geom((0, 0, 0), (0.026, 0.026, 0.026), None, subdiv=1)
    gobj = make_mesh_obj(f"Nostril_Ember_{sx}", gv, gf, "Dragon_Head_Details", MAT_EMBER, True)
    gobj.location = head_world_mat @ (n_local_pos - Vector((0, 0, 0.035)))

# =============================================================================
# Crown Horns, Spikes, Nasal & Chin Horns
# =============================================================================
def spline_horn(ctrl_pts, r_base, r_tip, n_len=40, sides=16, ridges=True, flatten=0.92, power=0.85, mat=MAT_HORN, name="Horn", coll="Dragon_Head_Details", world_mat=None):
    pts = sample_spline(ctrl_pts, n_len)
    rxs = [r_tip + (r_base - r_tip) * ((1 - i / (n_len - 1)) ** power) for i in range(n_len)]
    rzs = [r * flatten for r in rxs]
    ring_fn = None
    if ridges:
        L = sum((pts[i + 1] - pts[i]).length for i in range(len(pts) - 1))
        nr = max(8, int(L * 15.0))
        def ring_fn(u):
            env = ((1 - u) ** 1.5) * min(1.0, u * 9.0)
            return 1.0 + 0.065 * env * math.sin(u * nr * 2 * math.pi)
    v, f, uv = loft(pts, rxs, rzs, sides=sides, ring_fn=ring_fn)
    if world_mat is not None:
        v = [world_mat @ Vector(p) for p in v]
    return make_mesh_obj(name, v, f, coll, mat, True, uv)

horn_gb = GeoBuilder()
horn_uv_scale = []

def add_horn_to_gb(gb, ctrl, r_base, r_tip, n_len=36, sides=14, ridges=True, flatten=0.92, power=0.85, wm=None):
    pts = sample_spline(ctrl, n_len)
    rxs = [r_tip + (r_base - r_tip) * ((1 - i / (n_len - 1)) ** power) for i in range(n_len)]
    rzs = [r * flatten for r in rxs]
    ring_fn = None
    if ridges:
        L = sum((pts[i + 1] - pts[i]).length for i in range(len(pts) - 1))
        nr = max(8, int(L * 15.0))
        def ring_fn(u):
            env = ((1 - u) ** 1.5) * min(1.0, u * 9.0)
            return 1.0 + 0.065 * env * math.sin(u * nr * 2 * math.pi)
    v, f, uv = loft(pts, rxs, rzs, sides=sides, ring_fn=ring_fn)
    if wm is not None:
        gb.add_transformed(v, f, wm, uv)
    else:
        gb.add(v, f, uv)

head_horn_gb = GeoBuilder()
for sx in (-1, 1):
    # Primary massive crown horns
    add_horn_to_gb(head_horn_gb, [
        (sx * 0.46, -0.06, 0.45),
        (sx * 1.14, -0.95, 1.0),
        (sx * 1.60, -2.05, 1.62),
        (sx * 1.24, -3.15, 2.65),
    ], 0.38, 0.012, n_len=56, sides=22, ridges=True, flatten=0.86, power=0.88, wm=head_world_mat)
    # Secondary outer temporal horns
    add_horn_to_gb(head_horn_gb, [
        (sx * 0.70, -0.12, 0.15),
        (sx * 1.38, -0.98, 0.36),
        (sx * 1.82, -1.95, 0.72),
    ], 0.21, 0.008, n_len=34, sides=16, ridges=True, wm=head_world_mat)
    # Cheek / jugal spikes
    for (bx, by, bz), ln in [((0.68, 0.28, -0.04), 0.95), ((0.62, 0.54, -0.10), 0.78), ((0.52, 0.02, -0.22), 0.72)]:
        p0 = Vector((sx * bx, by, bz))
        p1 = p0 + Vector((sx * ln * 0.72, -ln * 0.68, ln * 0.12))
        p2 = p0 + Vector((sx * ln * 1.05, -ln * 1.05, ln * 0.28))
        add_horn_to_gb(head_horn_gb, [p0, p1, p2], 0.085 * (ln / 0.9), 0.005, n_len=22, sides=12, ridges=False, wm=head_world_mat)
    # Small snout side spikes
    add_horn_to_gb(head_horn_gb, [(sx * 0.38, 2.18, 0.08), (sx * 0.55, 2.02, 0.20), (sx * 0.64, 1.80, 0.30)], 0.06, 0.005, n_len=16, sides=10, ridges=False, wm=head_world_mat)

# Nasal horn & brow/crown midline spikes
add_horn_to_gb(head_horn_gb, [(0, 2.22, 0.22), (0, 2.44, 0.54), (0, 2.34, 0.90)], 0.125, 0.008, n_len=26, sides=14, ridges=True, wm=head_world_mat)
for k in range(6):
    yy = 0.35 - k * 0.14
    rx, rz, zc = head_local_point_to_snout(max(yy, -0.35)) if yy >= -0.35 else (0.5, 0.45, 0.02)
    p0 = Vector((0, yy, zc + rz * 0.98))
    ln = 0.55 + 0.05 * k
    add_horn_to_gb(head_horn_gb, [p0, p0 + Vector((0, -ln * 0.45, ln * 0.72)), p0 + Vector((0, -ln * 0.9, ln * 0.95))], 0.075, 0.006, n_len=16, sides=10, ridges=False, wm=head_world_mat)

head_horn_gb.build("Dragon_Crown_Horns", "Dragon_Head_Details", MAT_HORN)

# Chin spike (attached to lower jaw)
chin_gb = GeoBuilder()
add_horn_to_gb(chin_gb, [(0, 1.92, -0.27), (0, 2.12, -0.47), (0, 1.98, -0.68)], 0.085, 0.006, n_len=20, sides=12, ridges=False, wm=jaw_world_mat)
chin_gb.build("Dragon_Chin_Spike", "Dragon_Head_Details", MAT_HORN)

# =============================================================================
# Dorsal Spines & Lateral Osteoderms along Spine
# =============================================================================
spine_horn_gb = GeoBuilder()
lat_horn_gb = GeoBuilder()

# arc length table
arc = [0.0]
for i in range(1, N_SPINE):
    arc.append(arc[-1] + (spine_pts[i] - spine_pts[i - 1]).length)

def idx_at_arc(s):
    import bisect
    j = bisect.bisect_left(arc, s)
    j = max(1, min(j, N_SPINE - 1))
    return j

# Walk dorsal spines from neck-head (98%) down to tail (6%)
s_total = arc[-1]
s_cur = arc[-1] * 0.975
while s_cur > arc[int(N_SPINE * 0.055)]:
    i = idx_at_arc(s_cur)
    P = spine_pts[i]
    T, S, U = spine_frames_list[i]
    rx, rz = spine_rx[i], spine_rz[i]
    is_neck = (P.z > 7.6)
    L = (0.24 + rz * 0.58) * (1.38 if is_neck else 1.0)
    base = P + U * (rz * 1.03)
    mid = base + U * (L * 0.50) - T * (L * 0.32)
    tip = base + U * (L * 0.78) - T * (L * 0.95)
    rb = L * 0.21
    add_horn_to_gb(spine_horn_gb, [base, mid, tip], rb, 0.004, n_len=16, sides=10, ridges=False, wm=None)
    # lateral smaller spines every other dorsal
    if int(s_cur * 10) % 2 == 0 and P.z > 3.5:
        for sgn in (-1, 1):
            ldir = (U * 0.78 + S * (sgn * 0.62)).normalized()
            lb = P + S * (sgn * rx * 0.86) + U * (rz * 0.62)
            ll = L * 0.52
            lmid = lb + ldir * (ll * 0.6) - T * (ll * 0.15)
            ltip = lb + ldir * ll - T * (ll * 0.65)
            add_horn_to_gb(lat_horn_gb, [lb, lmid, ltip], rb * 0.62, 0.004, n_len=10, sides=8, ridges=False)
    step = 0.27 if is_neck else (0.34 if rz > 0.6 else 0.24)
    s_cur -= step

spine_horn_gb.build("Dragon_Dorsal_Spines", "Dragon_Crest_Armor", MAT_HORN_EMBER)
lat_horn_gb.build("Dragon_Lateral_Spines", "Dragon_Crest_Armor", MAT_HORN)

# =============================================================================
# Ventral Overlapping Belly Scutes (throat -> tail tip)
# =============================================================================
scute_v, scute_f = [], []
s_pos = arc[int(N_SPINE * 0.07)]
s_end = arc[int(N_SPINE * 0.955)]
while s_pos < s_end:
    i = idx_at_arc(s_pos)
    P = spine_pts[i]
    T, S, U = spine_frames_list[i]
    rx, rz = spine_rx[i], spine_rz[i]
    step = 0.16 + rx * 0.16
    half_l = step * 0.62
    NA, NL = 17, 7
    base_idx = len(scute_v)
    for jl in range(NL):
        tj = jl / (NL - 1)  # 0 front (toward head +T), 1 rear (toward tail -T)
        along = (0.5 - tj) * 2.0 * half_l
        for ja in range(NA):
            alpha = -0.76 + 1.52 * ja / (NA - 1)
            sx = math.sin(alpha) * rx * 1.035
            sz = -math.cos(alpha) * rz * 1.05
            lift = 0.065 * (tj ** 2.4)
            chevron = -math.cos(alpha) * (0.24 * step)
            outward = (S * (sx / max(rx, 0.05)) + U * (sz / max(rz, 0.05))).normalized()
            p = P + T * (along + chevron) + S * sx + U * sz + outward * lift
            scute_v.append(p)
    for jl in range(NL - 1):
        for ja in range(NA - 1):
            a = base_idx + jl * NA + ja
            scute_f.append((a, a + 1, a + NA + 1, a + NA))
    s_pos += step

scute_obj = make_mesh_obj("Dragon_Ventral_Scutes", scute_v, scute_f, "Dragon_Crest_Armor", MAT_BELLY, True)
ssol = scute_obj.modifiers.new("Solidify", 'SOLIDIFY')
ssol.thickness = 0.042
ssol.offset = 0.0
ssub = scute_obj.modifiers.new("Subsurf", 'SUBSURF')
ssub.levels = 1
ssub.render_levels = 1

# Tail flame blade & barbs at tail tip
tip_dir = (spine_pts[0] - spine_pts[10]).normalized()
tip_base = spine_pts[4]
tb_up = Vector((0, 0, 1)) - tip_dir * tip_dir.z
if tb_up.length < 0.1:
    tb_up = Vector((1, 0, 0))
tb_up.normalize()
tb_v, tb_f, tb_uv = loft(
    sample_spline([tip_base - tip_dir * 0.35, tip_base + tip_dir * 0.65, tip_base + tip_dir * 1.85], 30),
    interp_values([0.13, 0.44, 0.01], 30),
    interp_values([0.075, 0.055, 0.008], 30),
    sides=20, up_hint=tb_up, squareness=2.6
)
make_mesh_obj("Tail_Spade_Blade", tb_v, tb_f, "Dragon_Crest_Armor", MAT_BLADE, True, tb_uv)
tail_barb_gb = GeoBuilder()
tb_side = tip_dir.cross(tb_up).normalized()
for sgn in (-1, 1):
    add_horn_to_gb(tail_barb_gb, [tip_base + Vector((0, 0, 0.05)), tip_base + tip_dir * 0.45 + tb_side * (sgn * 0.45), tip_base + tip_dir * 0.95 + tb_side * (sgn * 0.55)], 0.075, 0.005, n_len=18, sides=10, ridges=False)
tail_barb_gb.build("Tail_Spade_Barbs", "Dragon_Crest_Armor", MAT_HORN)


# =============================================================================
# Wings: Skeletal Spars + Scalloped Billowing Membranes
# =============================================================================
def build_wing(side, tag, R, E, W, f_mid_tips, B_flank):
    # R, E, W and finger mids/tips are Vector in dragon local coords
    s = side
    # Curves for 4 fingers: index 0 = F1 (leading), 3 = F4 (innermost)
    N_F = 72
    finger_curves = []
    for (mid, tip) in f_mid_tips:
        finger_curves.append(sample_spline([Vector(W), Vector(mid), Vector(tip)], N_F))

    # Wing plane upward normal (roughly perpendicular to spread of fingers)
    span_dir1 = (finger_curves[0][-1] - Vector(W)).normalized()
    span_dir2 = (finger_curves[3][-1] - Vector(W)).normalized()
    w_normal = span_dir2.cross(span_dir1).normalized()
    # ensure w_normal points generally upward/back (+Z or +Y)
    if w_normal.z < 0:
        w_normal = -w_normal

    # Build bones & knuckles
    bone_gb = GeoBuilder()
    claw_gb_w = GeoBuilder()

    # Humerus & forearm (arm spar)
    arm_pts = sample_spline([Vector(R), Vector(E), Vector(W)], 40)
    arm_r = interp_values([0.48, 0.34, 0.25], 40)
    av, af, auv = loft(arm_pts, arm_r, [r * 0.92 for r in arm_r], sides=24, up_hint=w_normal)
    bone_gb.add(av, af, auv)
    # elbow & wrist knuckles
    for jp, jr in [(Vector(E), 0.35), (Vector(W), 0.29)]:
        kv, kf = ellipsoid_geom(jp, (jr, jr, jr), None, subdiv=3)
        bone_gb.add(kv, kf)

    # Finger spars with phalanx knuckle swellings
    for fi, fc in enumerate(finger_curves):
        r_start = 0.22 - fi * 0.015
        r_end = 0.055
        fr = [r_end + (r_start - r_end) * ((1 - i / (N_F - 1)) ** 0.9) for i in range(N_F)]
        def knuckle(u):
            k = 1.0
            for uk in (0.28, 0.55, 0.78):
                k += 0.17 * math.exp(-((u - uk) / 0.022) ** 2)
            return k
        fv, ff, fuv = loft(fc, fr, fr, sides=16, up_hint=w_normal, ring_fn=knuckle)
        bone_gb.add(fv, ff, fuv)

    # Thumb claw at wrist (hooked forward & down)
    th_dir = (Vector(W) - Vector(E)).normalized()
    fwd_dir = Vector((s * 0.25, -1.0, 0.3)).normalized()
    th_b = Vector(W) + Vector((0, -0.1, 0.15))
    th_m = th_b + fwd_dir * 0.65 + Vector((0, 0, 0.35))
    th_t = th_b + fwd_dir * 1.25 + Vector((0, 0, -0.15))
    cv, cf, cuv = curved_horn_geom(th_b, th_m, th_t, 0.13, 0.008, sides=14, n_len=22, profile_power=1.0)
    claw_gb_w.add(cv, cf, cuv)

    bone_gb.build(f"Wing_Bones_{tag}", "Dragon_Wings", MAT_WINGBONE)
    claw_gb_w.build(f"Wing_ThumbClaw_{tag}", "Dragon_Wings", MAT_CLAW)

    # Membranes
    mv, mf, muv = [], [], []
    NU, NV = 44, 28

    # Panels between fingers 0-1, 1-2, 2-3
    panel_specs = [(0, 1, 0.31, 0.38), (1, 2, 0.34, 0.62), (2, 3, 0.28, 0.45)]
    for ia, ib, scallop, notch_v in panel_specs:
        ca, cb = finger_curves[ia], finger_curves[ib]
        base_idx = len(mv)
        for iu in range(NU):
            u = iu / (NU - 1)
            for iv in range(NV):
                v = iv / (NV - 1)
                lobe = 4.0 * v * (1.0 - v)
                nick = 0.05 * math.exp(-((v - notch_v) / 0.024) ** 2)
                u_eff = u - (scallop * lobe + nick * lobe) * (u ** 1.2)
                u_eff = max(0.0, min(1.0, u_eff))
                idx_a = u_eff * (N_F - 1)
                i0 = min(int(idx_a), N_F - 2)
                ft = idx_a - i0
                pa = ca[i0].lerp(ca[i0 + 1], ft)
                pb = cb[i0].lerp(cb[i0 + 1], ft)
                p = pa.lerp(pb, v)
                # billow camber sag + very subtle skin tension ripples
                billow = -0.58 * math.sin(math.pi * u_eff) * (lobe ** 0.7)
                pleat = 0.013 * math.sin(v * math.pi * 11.0) * math.sin(math.pi * u_eff) * u_eff
                p = p + w_normal * (billow + pleat)
                mv.append(p)
                muv.append((u_eff, v))
        for iu in range(NU - 1):
            for iv in range(NV - 1):
                a = base_idx + iu * NV + iv
                if s > 0:
                    mf.append((a, a + NV, a + NV + 1, a + 1))
                else:
                    mf.append((a, a + 1, a + NV + 1, a + NV))

    # Panel D: body membrane (Coons patch) bounded by finger 4, flank, shoulder-armpit, arm underside
    # Corners: C00=W (wrist), C10=F4_tip, C11=B_flank, C01=R_inner (armpit)
    C00 = Vector(W)
    C10 = finger_curves[3][-1]
    C11 = Vector(B_flank)
    C01 = Vector(R) + Vector((s * 0.15, 0.35, -0.35))  # armpit

    # Boundary curves
    e_top = finger_curves[3]  # W -> F4_tip (parameter u 0..1)

    # Trailing lobe from F4_tip (v=0) to B_flank (v=1), concave pulled inward
    e_right = []
    ctrl_r = [C10, C10.lerp(C11, 0.5).lerp(Vector(W), 0.30), C11]
    e_right = sample_spline(ctrl_r, NU)

    # Bottom body flank line from C01 (armpit) to C11 (flank hip) following torso contour
    e_bot = []
    flank_mid = C01.lerp(C11, 0.5) + Vector((s * 0.35, -0.1, 0.25))
    e_bot_s = sample_spline([C01, flank_mid, C11], NU)

    # Left inner edge from W (v=0) through elbow underside to C01 (armpit)
    e_left = sample_spline([C00, Vector(E) + Vector((s * -0.1, 0.35, -0.45)), C01], NV)

    base_idx = len(mv)
    NUC, NVC = 40, 24
    for iu in range(NUC):
        u = iu / (NUC - 1)
        fu = u * (NU - 1)
        iu0 = min(int(fu), NU - 2)
        ft = fu - iu0
        et = e_top[int(round(u * (N_F - 1)))]
        eb = e_bot_s[iu0].lerp(e_bot_s[iu0 + 1], ft)
        for iv in range(NVC):
            v = iv / (NVC - 1)
            fv = v * (NU - 1)
            iv0 = min(int(fv), NU - 2)
            vt = fv - iv0
            er = e_right[iv0].lerp(e_right[iv0 + 1], vt)
            el = e_left[min(int(round(v * (NV - 1))), NV - 1)]
            p = (1 - v) * et + v * eb + (1 - u) * el + u * er - (
                (1 - u) * (1 - v) * C00 + u * (1 - v) * C10 + (1 - u) * v * C01 + u * v * C11
            )
            billow = -0.42 * math.sin(math.pi * u) * math.sin(math.pi * v)
            p = p + w_normal * billow
            mv.append(p)
            # encode Panel D with UV.x in 0.68..1.0 so it has minimal ember vein glow (deep leathery crimson)
            muv.append((0.68 + 0.32 * u, v))
    for iu in range(NUC - 1):
        for iv in range(NVC - 1):
            a = base_idx + iu * NVC + iv
            if s > 0:
                mf.append((a, a + NVC, a + NVC + 1, a + 1))
            else:
                mf.append((a, a + 1, a + NVC + 1, a + NVC))

    # Clean UV assignment (we appended per-vertex uvs in vertex order, good)
    m_obj = make_mesh_obj(f"Wing_Membranes_{tag}", mv, mf, "Dragon_Wings", MAT_MEMBRANE, True, muv)
    sol = m_obj.modifiers.new("Thickness", 'SOLIDIFY')
    sol.thickness = 0.024
    sol.offset = 0.0
    sub = m_obj.modifiers.new("Subsurf", 'SUBSURF')
    sub.levels = 1
    sub.render_levels = 2

# Wings art-directed directly in world space (pixel-verified composition)
build_wing(
    1, "ScreenLeft",
    R=to_world(Vector((-1.15, -0.85, 7.2))),
    E=Vector((-2.161, -4.574, 10.912)),
    W=Vector((-6.816, -4.619, 13.946)),
    f_mid_tips=[
        (Vector((-9.692, -4.85, 14.683)), Vector((-12.067, -4.843, 15.138))),
        (Vector((-9.813, -4.247, 12.423)), Vector((-10.465, -3.926, 11.051))),
        (Vector((-7.781, -4.321, 10.149)), Vector((-7.018, -3.319, 7.849))),
        (Vector((-4.493, -4.398, 8.242)), Vector((-2.753, -3.489, 5.631))),
    ],
    B_flank=Vector((-2.371, 0.182, 4.75)),
)

build_wing(
    -1, "ScreenRight",
    R=to_world(Vector((1.15, -0.85, 7.2))),
    E=Vector((5.356, 0.943, 12.133)),
    W=Vector((9.595, 4.921, 14.722)),
    f_mid_tips=[
        (Vector((11.623, 6.881, 15.758)), Vector((13.16, 8.109, 15.987))),
        (Vector((11.582, 6.972, 13.474)), Vector((12.497, 8.007, 11.905))),
        (Vector((9.716, 5.708, 10.871)), Vector((10.335, 6.648, 8.525))),
        (Vector((7.22, 3.599, 8.58)), Vector((7.509, 3.836, 6.346))),
    ],
    B_flank=Vector((-0.23, 2.56, 4.75)),
)

# =============================================================================
# Floating Embers & Fire Sparks
# =============================================================================
ember_v, ember_f = [], []
rng = random.Random(123)
for k in range(170):
    for attempt in range(20):
        # cluster rising embers in lower & mid zones with a few high sparks
        ex = rng.gauss(0.0, 11.0)
        ey = rng.gauss(-2.0, 10.0)
        ez = (rng.random() ** 1.8) * 19.0 + 0.2
        if (Vector((ex, ey, ez - 6)).length > 4.5):
            break
    r = rng.uniform(0.010, 0.034) * (1.8 if rng.random() < 0.06 else 1.0)
    bm = bmesh.new()
    bmesh.ops.create_icosphere(bm, subdivisions=1, radius=r)
    bbase = len(ember_v)
    for v in bm.verts:
        ember_v.append(Vector((ex, ey, ez)) + v.co * Vector((1, 1, rng.uniform(1.0, 2.2))))
    for f in bm.faces:
        ember_f.append(tuple(v.index + bbase for v in f.verts))
    bm.free()
# Sparks streaming from open jaws
mouth_tip_w = head_world_mat @ Vector((0, 2.2, -0.45))
snout_fwd_w = (head_rot.to_3x3() @ Vector((0, 1, 0))).normalized()
for k in range(38):
    t_s = rng.uniform(0.1, 3.4)
    spread = 0.12 + t_s * 0.22
    sp = mouth_tip_w + snout_fwd_w * (t_s * 0.55) + Vector((rng.gauss(0, spread * 0.6), rng.gauss(0, spread * 0.5), rng.gauss(0.2 * t_s, spread * 0.7)))
    sr = rng.uniform(0.012, 0.032)
    bm = bmesh.new()
    bmesh.ops.create_icosphere(bm, subdivisions=1, radius=sr)
    bbase = len(ember_v)
    for v in bm.verts:
        ember_v.append(sp + v.co)
    for f in bm.faces:
        ember_f.append(tuple(v.index + bbase for v in f.verts))
    bm.free()

make_mesh_obj("Floating_Embers", ember_v, ember_f, "Atmosphere_FX", MAT_EMBER, True)

# =============================================================================
# Atmosphere Volume, World, Lighting & Camera
# =============================================================================
# Volume haze cube
bpy.ops.mesh.primitive_cube_add(size=1.0, location=(0, 8, 26))
vol_box = bpy.context.active_object
vol_box.name = "Atmosphere_Haze"
vol_box.scale = (210, 210, 78)
for c in list(vol_box.users_collection):
    c.objects.unlink(vol_box)
COLLS["Atmosphere_FX"].objects.link(vol_box)

vmat = bpy.data.materials.new("Volcanic_Haze_Volume")
vmat.use_nodes = True
vnt = vmat.node_tree
vnt.nodes.clear()
vout = vnt.nodes.new("ShaderNodeOutputMaterial")
vp = vnt.nodes.new("ShaderNodeVolumePrincipled")
vp.inputs['Color'].default_value = (0.42, 0.46, 0.56, 1)
vp.inputs['Density'].default_value = 0.00055
vp.inputs['Anisotropy'].default_value = 0.45
vnt.links.new(vp.outputs['Volume'], vout.inputs['Volume'])
vol_box.data.materials.append(vmat)
vol_box.display_type = 'WIRE'

# World
world = bpy.data.worlds.new("Volcanic_Night_World")
scene.world = world
world.use_nodes = True
wnt = world.node_tree
wbg = wnt.nodes.get("Background")
wbg.inputs['Color'].default_value = (0.0012, 0.0022, 0.0055, 1)
wbg.inputs['Strength'].default_value = 0.5

def aim_light(obj, target):
    direction = Vector(target) - obj.location
    obj.rotation_euler = direction.to_track_quat('-Z', 'Y').to_euler()

def add_area_light(name, pos, target, energy, color, size, shape='DISK'):
    ld = bpy.data.lights.new(name, 'AREA')
    ld.energy = energy
    ld.color = color
    ld.shape = shape
    ld.size = size
    lo = bpy.data.objects.new(name, ld)
    link_obj(lo, "Lighting_Camera")
    lo.location = pos
    lo.visible_camera = False
    aim_light(lo, target)
    return lo

# Cool moonlight rims from behind (kept low behind wings so fog scatter stays behind dragon)
add_area_light("Moon_Rim_Left", (-22, 22, 15), (0, 0, 8), 17000, (0.32, 0.54, 1.0), 8.0)
add_area_light("Moon_Rim_Right", (24, 20, 16), (0, 0, 9), 15000, (0.25, 0.6, 1.0), 8.0)
# Warm frontal key for head and scale detail
add_area_light("Key_Face_Warm", (16, -22, 19), (2.4, -3.8, 11.2), 5200, (1.0, 0.84, 0.68), 9.0)
add_area_light("Fill_Soft_Left", (-14, -20, 13), (0, -1, 7), 1600, (0.72, 0.8, 1.0), 12.0)
add_area_light("Cool_Detail_Rim_Front", (-7, -16, 9), (1.5, -2.0, 4.2), 2400, (0.62, 0.75, 1.0), 8.0)
# Lava uplights
add_area_light("Lava_Uplight_Front", (5, -11, 0.0), (0, -1.5, 6.5), 6200, (1.0, 0.24, 0.02), 8.0)
add_area_light("Lava_Uplight_Side", (-10, -5, 0.0), (-1, 0, 6.0), 5200, (1.0, 0.27, 0.03), 9.0)
add_area_light("Lava_Under_Belly", (0, 2, 1.0), (0, 0, 6), 3600, (1.0, 0.22, 0.02), 8.0)
# Eye/cornea specular glint
add_area_light("Cornea_Glint", (16, -26, 15), tuple(head_world_mat @ Vector((0, 0.9, 0.2))), 500, (1.0, 0.92, 0.8), 3.0)
# Volcanic horizon glow into distant smoke haze
add_area_light("Horizon_Eruption_Glow", (-14, 58, 14), (-5, 10, 14), 95000, (1.0, 0.16, 0.03), 28.0)
add_area_light("Horizon_Eruption_Glow_R", (28, 62, 12), (10, 10, 12), 60000, (1.0, 0.22, 0.04), 24.0)

# Point lights in mouth and lava pool
def add_point_light(name, pos, energy, color, radius):
    ld = bpy.data.lights.new(name, 'POINT')
    ld.energy = energy
    ld.color = color
    ld.shadow_soft_size = radius
    lo = bpy.data.objects.new(name, ld)
    link_obj(lo, "Lighting_Camera")
    lo.location = pos
    return lo

add_point_light("Mouth_Fire_Light", head_world_mat @ Vector((0, 1.55, -0.30)), 420, (1.0, 0.3, 0.04), 0.25)
add_point_light("Mouth_Outer_Glow", head_world_mat @ Vector((0, 2.1, -0.5)), 95, (1.0, 0.36, 0.06), 0.3)
add_point_light("Lava_Pool_Glow_L", (-11, -10, 0.6), 650, (1.0, 0.25, 0.03), 2.5)
add_point_light("Lava_Pool_Glow_R", (12, -9, 0.6), 650, (1.0, 0.25, 0.03), 2.5)
add_point_light("Lava_Pool_Glow_Back", (0, 13, 1.0), 1100, (1.0, 0.3, 0.04), 3.0)

# Camera
cam_data = bpy.data.cameras.new("Hero_Camera")
cam_data.lens = 31.0
cam_data.sensor_width = 36.0
cam = bpy.data.objects.new("Hero_Camera", cam_data)
link_obj(cam, "Lighting_Camera")
cam.location = (11.5, -23.5, 7.3)
cam_target = Vector((1.2, -0.6, 8.4))
# shift focus slightly closer to eye
cam_data.clip_start = 0.1
aim_light(cam, cam_target)
scene.camera = cam

focus_empty = bpy.data.objects.new("Camera_Focus_Target", None)
link_obj(focus_empty, "Lighting_Camera")
focus_empty.location = head_world_mat @ Vector((0, 1.1, 0.1))
cam_data.dof.use_dof = True
cam_data.dof.focus_object = focus_empty
cam_data.dof.aperture_fstop = 2.2
cam_data.dof.aperture_blades = 7

# =============================================================================
# Render Settings, Color Management & Compositor
# =============================================================================
scene.render.engine = 'CYCLES'
scene.cycles.device = 'GPU'
prefs = bpy.context.preferences.addons['cycles'].preferences
prefs.compute_device_type = 'OPTIX'
prefs.refresh_devices()
for d in prefs.devices:
    d.use = (d.type == 'OPTIX')

scene.cycles.samples = args.samples
scene.cycles.use_adaptive_sampling = True
scene.cycles.adaptive_threshold = 0.015
scene.cycles.use_denoising = True
scene.cycles.denoiser = 'OPENIMAGEDENOISE'
scene.cycles.max_bounces = 9
scene.cycles.diffuse_bounces = 3
scene.cycles.glossy_bounces = 4
scene.cycles.transmission_bounces = 6
scene.cycles.volume_bounces = 1
scene.cycles.transparent_max_bounces = 8
scene.cycles.sample_clamp_indirect = 8.0
scene.cycles.volume_step_rate = 1.2
scene.cycles.volume_max_steps = 256

scene.render.resolution_x = args.width
scene.render.resolution_y = args.height
scene.render.resolution_percentage = 100
scene.render.image_settings.file_format = 'PNG'
scene.render.image_settings.color_mode = 'RGB'
scene.render.image_settings.color_depth = '8'

scene.view_settings.view_transform = 'AgX'
scene.view_settings.look = 'AgX - High Contrast'
scene.view_settings.exposure = -0.2

# Compositor (Blender 5.x node group API)
ng = bpy.data.node_groups.new("Dragon_Compositor", "CompositorNodeTree")
scene.compositing_node_group = ng
ng.interface.new_socket(name="Image", in_out='OUTPUT', socket_type='NodeSocketColor')
rl = ng.nodes.new("CompositorNodeRLayers")
rl.location = (-500, 0)

glare1 = ng.nodes.new("CompositorNodeGlare")
glare1.location = (-220, 0)
glare1.inputs['Type'].default_value = 'Fog Glow'
glare1.inputs['Quality'].default_value = 'High'
glare1.inputs['Threshold'].default_value = 2.5
glare1.inputs['Strength'].default_value = 0.20
glare1.inputs['Size'].default_value = 0.5

glare2 = ng.nodes.new("CompositorNodeGlare")
glare2.location = (40, 0)
glare2.inputs['Type'].default_value = 'Bloom'
glare2.inputs['Quality'].default_value = 'High'
glare2.inputs['Threshold'].default_value = 5.0
glare2.inputs['Strength'].default_value = 0.08
glare2.inputs['Size'].default_value = 0.4

outn = ng.nodes.new("NodeGroupOutput")
outn.location = (320, 0)
ng.links.new(rl.outputs['Image'], glare1.inputs['Image'])
ng.links.new(glare1.outputs['Image'], glare2.inputs['Image'])
ng.links.new(glare2.outputs['Image'], outn.inputs['Image'])

scene.render.filepath = os.path.join(OUT_DIR, args.filename)
blend_path = os.path.join(OUT_DIR, args.blend_name)
bpy.ops.wm.save_as_mainfile(filepath=blend_path)
print("Saved blend:", blend_path)

if not args.no_render:
    bpy.ops.render.render(write_still=True)
    print("Rendered image:", scene.render.filepath)
