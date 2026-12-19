"""Math, spline, parallel-transport frame, and procedural bmesh builders."""

import math
import bpy
import bmesh
from mathutils import Vector, Matrix, Quaternion


def clamp(x, lo=0.0, hi=1.0):
    return lo if x < lo else (hi if x > hi else x)


def smoothstep(edge0, edge1, x):
    t = clamp((x - edge0) / (edge1 - edge0 + 1e-12))
    return t * t * (3.0 - 2.0 * t)


def lerp(a, b, t):
    return a + (b - a) * t


def lerp_vec(a, b, t):
    return a.lerp(b, t)


def catmull_rom(p0, p1, p2, p3, t):
    """Uniform Catmull-Rom interpolation between p1 and p2."""
    t2 = t * t
    t3 = t2 * t
    return 0.5 * (
        (2.0 * p1)
        + (-p0 + p2) * t
        + (2.0 * p0 - 5.0 * p1 + 4.0 * p2 - p3) * t2
        + (-p0 + 3.0 * p1 - 3.0 * p2 + p3) * t3
    )


def sample_polyline_spline(points, samples_per_seg=8):
    """Sample a smooth Catmull-Rom curve passing through all control points."""
    pts = [Vector(p) for p in points]
    n = len(pts)
    if n < 2:
        return pts
    # Extrapolate virtual endpoints for natural curvature
    ext = [pts[0] + (pts[0] - pts[1])] + pts + [pts[-1] + (pts[-1] - pts[-2])]
    out = []
    segs = n - 1
    for i in range(segs):
        p0, p1, p2, p3 = ext[i], ext[i + 1], ext[i + 2], ext[i + 3]
        steps = samples_per_seg if i < segs - 1 else samples_per_seg + 1
        for s in range(steps):
            t = s / samples_per_seg
            out.append(catmull_rom(p0, p1, p2, p3, t))
    return out


def eval_curve_and_params(control_pts, num_samples):
    """Resample a Catmull-Rom spline approximately uniformly by arc length."""
    dense = sample_polyline_spline(control_pts, samples_per_seg=16)
    cum = [0.0]
    for i in range(1, len(dense)):
        cum.append(cum[-1] + (dense[i] - dense[i - 1]).length)
    total = cum[-1]
    if total < 1e-8:
        return [dense[0].copy() for _ in range(num_samples)], [i / max(1, num_samples - 1) for i in range(num_samples)]

    out_pts = []
    out_t = []
    j = 0
    for k in range(num_samples):
        u = k / max(1, num_samples - 1)
        target = u * total
        while j < len(cum) - 2 and cum[j + 1] < target:
            j += 1
        seg_len = cum[j + 1] - cum[j]
        alpha = (target - cum[j]) / seg_len if seg_len > 1e-9 else 0.0
        out_pts.append(dense[j].lerp(dense[j + 1], alpha))
        out_t.append(u)
    return out_pts, out_t


def compute_frames(pts, up_hint=Vector((0.0, 0.0, 1.0))):
    """Compute twist-minimized parallel-transport (tangent, right, up) frames along pts."""
    n = len(pts)
    tangents = []
    for i in range(n):
        if i == 0:
            t = pts[1] - pts[0]
        elif i == n - 1:
            t = pts[-1] - pts[-2]
        else:
            t = pts[i + 1] - pts[i - 1]
        if t.length < 1e-8:
            t = Vector((0.0, 1.0, 0.0))
        tangents.append(t.normalized())

    frames = []
    t0 = tangents[0]
    up = up_hint.normalized()
    if abs(t0.dot(up)) > 0.94:
        up = Vector((1.0, 0.0, 0.0))
    right = t0.cross(up).normalized()
    up = right.cross(t0).normalized()
    frames.append((t0, right, up))

    for i in range(1, n):
        t_prev = tangents[i - 1]
        t_cur = tangents[i]
        rot = t_prev.rotation_difference(t_cur)
        r = (rot @ frames[-1][1])
        r = r - t_cur * r.dot(t_cur)
        if r.length < 1e-6:
            r = frames[-1][1]
        r.normalize()
        u = r.cross(t_cur).normalized()
        frames.append((t_cur, r, u))
    return frames


def compute_frames_up_locked(pts, up_hint=Vector((0.0, 0.0, 1.0)), blend=0.85):
    """Frames gently stabilized toward world up (great for torso, neck, head, jaw)."""
    base = compute_frames(pts, up_hint=up_hint)
    out = []
    for t, r, u in base:
        if abs(t.dot(up_hint)) < 0.92:
            r_world = t.cross(up_hint).normalized()
            u_world = r_world.cross(t).normalized()
            # Keep consistent hemisphere with parallel-transport frame
            if r_world.dot(r) < 0:
                r_world = -r_world
                u_world = -u_world
            u_mix = u.lerp(u_world, blend)
            u_mix = u_mix - t * u_mix.dot(t)
            if u_mix.length > 1e-6:
                u_mix.normalize()
                r_mix = t.cross(u_mix).normalized()
                if r_mix.dot(r) < 0:
                    r_mix = -r_mix
                out.append((t, r_mix, u_mix))
                continue
        out.append((t, r, u))
    return out


def interp_profile(profile_keys, u):
    """Linearly/smoothly interpolate a list of (u, value) control pairs."""
    if u <= profile_keys[0][0]:
        return profile_keys[0][1]
    if u >= profile_keys[-1][0]:
        return profile_keys[-1][1]
    for i in range(len(profile_keys) - 1):
        u0, v0 = profile_keys[i]
        u1, v1 = profile_keys[i + 1]
        if u0 <= u <= u1:
            t = (u - u0) / (u1 - u0 + 1e-12)
            # Smooth interpolation
            s = t * t * (3.0 - 2.0 * t)
            return v0 + (v1 - v0) * s
    return profile_keys[-1][1]


def link_obj(name, mesh, collection=None, material=None):
    obj = bpy.data.objects.new(name, mesh)
    if collection is not None:
        collection.objects.link(obj)
    else:
        bpy.context.scene.collection.objects.link(obj)
    if material is not None:
        if len(obj.data.materials) == 0:
            obj.data.materials.append(material)
        else:
            obj.data.materials[0] = material
    return obj


def make_smooth(mesh):
    mesh.polygons.foreach_set("use_smooth", [True] * len(mesh.polygons))
    mesh.update()


def build_lofted_tube(
    name,
    pts,
    frames,
    radii_x,
    radii_y,
    segments=24,
    shape_fn=None,
    cap_start=True,
    cap_end=True,
    material=None,
    collection=None,
    uv_scale=(1.0, 1.0),
):
    """Create a lofted organic tube mesh with per-ring custom cross-section shaping and clean UVs."""
    bm = bmesh.new()
    uv_layer = bm.loops.layers.uv.new("UVMap")
    n_rings = len(pts)
    rings = []

    arc_len = [0.0]
    for i in range(1, n_rings):
        arc_len.append(arc_len[-1] + (pts[i] - pts[i - 1]).length)
    total_len = max(arc_len[-1], 1e-6)

    for i in range(n_rings):
        u = i / max(1, n_rings - 1)
        t_vec, r_vec, u_vec = frames[i]
        rx = radii_x[i]
        ry = radii_y[i]
        ring = []
        for s in range(segments):
            theta = (2.0 * math.pi * s) / segments
            cx = math.cos(theta)
            cy = math.sin(theta)
            if shape_fn is not None:
                px, py = shape_fn(theta, u, rx, ry)
            else:
                px, py = cx * rx, cy * ry
            pos = pts[i] + r_vec * px + u_vec * py
            ring.append(bm.verts.new(pos))
        rings.append(ring)

    bm.verts.ensure_lookup_table()
    for i in range(n_rings - 1):
        v0 = (arc_len[i] / total_len) * uv_scale[1]
        v1 = (arc_len[i + 1] / total_len) * uv_scale[1]
        for s in range(segments):
            sn = (s + 1) % segments
            u0 = (s / segments) * uv_scale[0]
            u1 = ((s + 1) / segments) * uv_scale[0]
            f = bm.faces.new((rings[i][s], rings[i][sn], rings[i + 1][sn], rings[i + 1][s]))
            f.smooth = True
            uvs = ((u0, v0), (u1, v0), (u1, v1), (u0, v1))
            for loop, uv in zip(f.loops, uvs):
                loop[uv_layer].uv = uv

    if cap_start and len(rings[0]) >= 3:
        c = bm.verts.new(pts[0] - frames[0][0] * (min(radii_x[0], radii_y[0]) * 0.25))
        for s in range(segments):
            sn = (s + 1) % segments
            f = bm.faces.new((c, rings[0][sn], rings[0][s]))
            f.smooth = True

    if cap_end and len(rings[-1]) >= 3:
        c = bm.verts.new(pts[-1] + frames[-1][0] * (min(radii_x[-1], radii_y[-1]) * 0.25))
        for s in range(segments):
            sn = (s + 1) % segments
            f = bm.faces.new((c, rings[-1][s], rings[-1][sn]))
            f.smooth = True

    bmesh.ops.recalc_face_normals(bm, faces=bm.faces)
    mesh = bpy.data.meshes.new(name)
    bm.to_mesh(mesh)
    bm.free()
    make_smooth(mesh)
    return link_obj(name, mesh, collection=collection, material=material)


def build_ridge_horn(
    bm,
    control_pts,
    r_base,
    r_tip,
    samples=24,
    segments=14,
    ridge_amp=0.14,
    ridge_freq=22.0,
    flatten_y=1.0,
    uv_layer=None,
    tip_sharpness=1.45,
):
    """Append a sculpted corrugated tapering horn/claw/spike into an existing bmesh."""
    pts, ts = eval_curve_and_params(control_pts, samples)
    frames = compute_frames(pts)
    rings = []

    for i, (pt, u) in enumerate(zip(pts, ts)):
        t_vec, r_vec, u_vec = frames[i]
        # Smooth organic taper with sharp tip
        r = lerp(r_base, r_tip, u ** tip_sharpness)
        # Corrugated keratin growth rings fade near root & needle tip
        ridge_env = math.sin(clamp(u) * math.pi) ** 0.7
        ridge = 1.0 + ridge_amp * ridge_env * math.sin(u * ridge_freq * math.pi * 2.0)
        # Subtle longitudinal fluting on larger horns
        ring = []
        for s in range(segments):
            theta = (2.0 * math.pi * s) / segments
            flute = 1.0 + 0.045 * ridge_env * math.cos(theta * 4.0 + u * 2.2)
            px = math.cos(theta) * r * ridge * flute
            py = math.sin(theta) * r * ridge * flute * flatten_y
            ring.append(bm.verts.new(pt + r_vec * px + u_vec * py))
        rings.append(ring)

    for i in range(len(rings) - 1):
        v0 = ts[i]
        v1 = ts[i + 1]
        for s in range(segments):
            sn = (s + 1) % segments
            f = bm.faces.new((rings[i][s], rings[i][sn], rings[i + 1][sn], rings[i + 1][s]))
            f.smooth = True
            if uv_layer is not None:
                for loop, uv in zip(f.loops, ((s / segments, v0), ((s + 1) / segments, v0), ((s + 1) / segments, v1), (s / segments, v1))):
                    loop[uv_layer].uv = uv

    # Cap tip to a sharp point with matching UV=1.0 so obsidian tip stays dark!
    tip_dir = frames[-1][0]
    tip_v = bm.verts.new(pts[-1] + tip_dir * max(r_tip * 2.0, r_base * 0.08))
    for s in range(segments):
        sn = (s + 1) % segments
        f = bm.faces.new((tip_v, rings[-1][s], rings[-1][sn]))
        f.smooth = True
        if uv_layer is not None:
            for loop, uv in zip(f.loops, ((0.5, 1.0), (s / segments, 1.0), ((s + 1) / segments, 1.0))):
                loop[uv_layer].uv = uv

    # Cap base cleanly with matching UV=0.0
    base_c = bm.verts.new(pts[0] - frames[0][0] * r_base * 0.15)
    for s in range(segments):
        sn = (s + 1) % segments
        f = bm.faces.new((base_c, rings[0][sn], rings[0][s]))
        f.smooth = True
        if uv_layer is not None:
            for loop, uv in zip(f.loops, ((0.5, 0.0), ((s + 1) / segments, 0.0), (s / segments, 0.0))):
                loop[uv_layer].uv = uv


def build_curved_blade_spine(bm, base_pos, forward_dir, up_dir, right_dir, height, length, thickness, sweep=0.65, curve_pts=7):
    """Append a sharp swept-back dorsal fin/blade spine into an existing bmesh."""
    f = forward_dir.normalized()
    u = up_dir.normalized()
    r = right_dir.normalized()

    spine_profiles = []
    for i in range(curve_pts):
        t = i / (curve_pts - 1)
        # Curved back along -forward and up along +up
        center = (
            base_pos
            + u * (height * (t ** 0.85))
            - f * (length * sweep * (t ** 1.55))
        )
        # Taper front-to-back chord and lateral thickness
        chord = length * (1.0 - t ** 1.25) * 0.55 + 0.008
        thick = thickness * (1.0 - t ** 1.1) * 0.5 + 0.004
        # Diamond-teardrop blade cross section: sharp front edge, slightly thicker mid, razor rear edge
        v_front = bm.verts.new(center + f * (chord * 0.95))
        v_rf = bm.verts.new(center + f * (chord * 0.18) + r * thick)
        v_rb = bm.verts.new(center - f * (chord * 0.45) + r * (thick * 0.55))
        v_back = bm.verts.new(center - f * (chord * 1.15))
        v_lb = bm.verts.new(center - f * (chord * 0.45) - r * (thick * 0.55))
        v_lf = bm.verts.new(center + f * (chord * 0.18) - r * thick)
        spine_profiles.append([v_front, v_rf, v_rb, v_back, v_lb, v_lf])

    n_seg = 6
    for i in range(curve_pts - 1):
        for s in range(n_seg):
            sn = (s + 1) % n_seg
            face = bm.faces.new((
                spine_profiles[i][s],
                spine_profiles[i][sn],
                spine_profiles[i + 1][sn],
                spine_profiles[i + 1][s],
            ))
            face.smooth = True

    tip = bm.verts.new(
        base_pos
        + u * (height * 1.07)
        - f * (length * sweep * 1.16)
    )
    for s in range(n_seg):
        sn = (s + 1) % n_seg
        face = bm.faces.new((tip, spine_profiles[-1][s], spine_profiles[-1][sn]))
        face.smooth = True
