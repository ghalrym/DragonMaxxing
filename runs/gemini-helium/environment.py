"""Procedural volcanic basalt spire, craggy jagged mountain horizon, cooled magma rivers, and delicate drifting sparks."""

import math
import random
import bpy
import bmesh
from mathutils import Vector, Matrix

from math_utils import link_obj, make_smooth
from dragon_anatomy import FOOT_ANCHORS


def _add_hex_basalt_column(bm, center_xy, top_z, bottom_z, radius, sides=6, tilt_xy=(0.0, 0.0), jitter=0.14, bevel_top=True, rng=None):
    """Add a fractured hexagonal volcanic basalt column with slightly beveled top shelf."""
    if rng is None:
        rng = random.Random(42)

    n_rings = 6 if bevel_top else 5
    rings = []
    rot0 = rng.uniform(0.0, math.pi * 2.0)
    cx, cy = center_xy
    tx, ty = tilt_xy

    for r_i in range(n_rings):
        if bevel_top and r_i == n_rings - 1:
            t = 1.0
            scale_r = 0.78
        elif bevel_top and r_i == n_rings - 2:
            t = 0.96
            scale_r = 0.93
        else:
            t = r_i / max(1, n_rings - 2) if bevel_top else r_i / (n_rings - 1)
            scale_r = 1.0 + 0.14 * (1.0 - t)
        z = bottom_z + (top_z - bottom_z) * t
        ring = []
        for s in range(sides):
            ang = rot0 + (2.0 * math.pi * s) / sides + rng.uniform(-0.08, 0.08)
            rad = radius * scale_r * (1.0 + rng.uniform(-jitter, jitter))
            px = cx + tx * (z - bottom_z) + math.cos(ang) * rad
            py = cy + ty * (z - bottom_z) + math.sin(ang) * rad
            pz = z
            if r_i >= n_rings - 2:
                pz += math.cos(ang + rot0) * radius * 0.06
            ring.append(bm.verts.new(Vector((px, py, pz))))
        rings.append(ring)

    for r_i in range(n_rings - 1):
        for s in range(sides):
            sn = (s + 1) % sides
            f = bm.faces.new((rings[r_i][s], rings[r_i][sn], rings[r_i + 1][sn], rings[r_i + 1][s]))
            f.smooth = False

    top_center = bm.verts.new(Vector((
        cx + tx * (top_z - bottom_z),
        cy + ty * (top_z - bottom_z),
        top_z + rng.uniform(-0.03, 0.07),
    )))
    for s in range(sides):
        sn = (s + 1) % sides
        f = bm.faces.new((top_center, rings[-1][s], rings[-1][sn]))
        f.smooth = False


def _add_jagged_mountain_peak(bm, cx, cy, base_z, height, base_r, rng):
    """Build a natural multi-ridged craggy volcanic massif receding into the horizon (never sharp equilateral pyramids!)."""
    segs = 20
    levels = 7
    rings = []
    rot0 = rng.uniform(0.0, math.pi * 2.0)
    lean_x = rng.uniform(-2.5, 2.5)
    lean_y = rng.uniform(-2.5, 2.5)

    for lv in range(levels):
        t = lv / (levels - 1)
        z = base_z + height * (t ** 0.92)
        # Concave volcanic slope tapering into broad jagged saddle ridge
        r_lv = base_r * ((1.0 - t * 0.86) ** 1.35)
        ring = []
        for s in range(segs):
            ang = rot0 + (2.0 * math.pi * s) / segs
            ridge = 1.0 + 0.34 * math.sin(s * 2.0 + rot0) + 0.18 * math.cos(s * 5.0 - rot0) + rng.uniform(-0.14, 0.14)
            px = cx + lean_x * t + math.cos(ang) * r_lv * ridge * 1.25
            py = cy + lean_y * t + math.sin(ang) * r_lv * ridge * 0.90
            pz = z + (0.0 if lv == 0 else math.sin(s * 3.0 + rot0) * height * 0.045 * t)
            ring.append(bm.verts.new(Vector((px, py, pz))))
        rings.append(ring)

    for lv in range(levels - 1):
        for s in range(segs):
            sn = (s + 1) % segs
            f = bm.faces.new((rings[lv][s], rings[lv][sn], rings[lv + 1][sn], rings[lv + 1][s]))
            f.smooth = True

    apex = bm.verts.new(Vector((cx + lean_x, cy + lean_y, base_z + height * 1.06)))
    for s in range(segs):
        sn = (s + 1) % segs
        f = bm.faces.new((apex, rings[-1][s], rings[-1][sn]))
        f.smooth = True


def build_volcanic_environment(mats, col):
    """Build sculpted columnar basalt spire, distant jagged volcanic mountain ring, cooled magma river floor, and subtle rising ember sparks."""
    rng = random.Random(1337)
    bm_spire = bmesh.new()

    # 1. Exact hero footing pillars directly beneath every paw
    foot_pillars = [
        ("front_right", 0.72, 0.04),
        ("front_left",  0.74, 0.04),
        ("hind_right",  0.86, 0.05),
        ("hind_left",   0.88, 0.05),
    ]
    for key, rad, drop in foot_pillars:
        pos = FOOT_ANCHORS[key]
        _add_hex_basalt_column(
            bm_spire, (pos.x, pos.y), top_z=pos.z - drop, bottom_z=-4.8,
            radius=rad, sides=6, jitter=0.10, rng=rng
        )
        for _ in range(3):
            ang = rng.uniform(0.0, math.pi * 2.0)
            dist = rad * rng.uniform(0.75, 1.15)
            h_off = rng.uniform(-0.68, -0.20)
            _add_hex_basalt_column(
                bm_spire,
                (pos.x + math.cos(ang) * dist, pos.y + math.sin(ang) * dist),
                top_z=pos.z + h_off,
                bottom_z=-4.8,
                radius=rad * rng.uniform(0.42, 0.68),
                sides=rng.choice((5, 6, 7)),
                jitter=0.14,
                rng=rng,
            )

    # 2. Central cliff core linking all 4 ledges and supporting sweeping tail
    for cx, cy, tz, rad in [
        (0.0, 0.25, 1.72, 1.25),
        (0.05, 1.15, 2.02, 0.92),
        (-0.08, -0.55, 1.48, 1.22),
        (-0.85, -2.05, 0.88, 0.95),
        (-1.95, -2.35, 0.68, 0.92),
        (-3.25, -1.65, 0.55, 0.88),
    ]:
        _add_hex_basalt_column(bm_spire, (cx, cy), top_z=tz, bottom_z=-5.0, radius=rad, sides=6, jitter=0.12, rng=rng)

    # 3. Ring of stepped outer basalt pillars sloping downward into chasm
    for k in range(44):
        ang = (2.0 * math.pi * k) / 44.0 + rng.uniform(-0.12, 0.12)
        dist = rng.uniform(1.85, 5.8)
        cx = math.cos(ang) * dist - 0.3
        cy = math.sin(ang) * dist - 0.35
        max_h = max(-2.2, 1.85 - (dist - 1.5) * 0.92 + rng.uniform(-0.55, 0.40))
        if cx > 1.8 and cy > 1.8:
            max_h -= 1.25
        _add_hex_basalt_column(
            bm_spire, (cx, cy), top_z=max_h, bottom_z=-5.4,
            radius=rng.uniform(0.42, 1.05),
            sides=rng.choice((5, 6, 6, 7)),
            tilt_xy=(rng.uniform(-0.03, 0.03), rng.uniform(-0.03, 0.03)),
            jitter=0.15,
            rng=rng,
        )

    bmesh.ops.recalc_face_normals(bm_spire, faces=bm_spire.faces)
    mesh_s = bpy.data.meshes.new("Env_BasaltSpire")
    bm_spire.to_mesh(mesh_s)
    bm_spire.free()
    mesh_s.polygons.foreach_set("use_smooth", [False] * len(mesh_s.polygons))
    mesh_s.update()
    link_obj("Env_BasaltSpire", mesh_s, collection=col, material=mats["basalt"])

    # 4. Distant jagged volcanic mountain silhouettes (natural ridged peaks framing twilight horizon!)
    bm_mtn = bmesh.new()
    for k in range(16):
        ang = math.radians(155.0 + k * 12.0) + rng.uniform(-0.05, 0.05)
        dist = rng.uniform(34.0, 56.0)
        cx = math.cos(ang) * dist
        cy = math.sin(ang) * dist
        # Keep slightly lower behind the dragon's head so glowing horizon sky frames horns & wings!
        height = rng.uniform(9.5, 19.5)
        if 200.0 <= math.degrees(ang) <= 250.0:
            height *= 0.62
        _add_jagged_mountain_peak(bm_mtn, cx, cy, base_z=-5.5, height=height, base_r=rng.uniform(7.5, 14.0), rng=rng)

    bmesh.ops.recalc_face_normals(bm_mtn, faces=bm_mtn.faces)
    mesh_m = bpy.data.meshes.new("Env_VolcanicPeaks")
    bm_mtn.to_mesh(mesh_m)
    bm_mtn.free()
    mesh_m.polygons.foreach_set("use_smooth", [False] * len(mesh_m.polygons))
    mesh_m.update()
    link_obj("Env_VolcanicPeaks", mesh_m, collection=col, material=mats["basalt"])

    # 5. Mostly cooled black crust chasm floor with smoldering lava rivers far below
    bpy.ops.mesh.primitive_plane_add(size=160.0, location=(0.0, 0.0, -3.6))
    lava = bpy.context.active_object
    lava.name = "Env_LavaFloor"
    lava.data.materials.append(mats["lava"])
    for c in list(lava.users_collection):
        c.objects.unlink(lava)
    col.objects.link(lava)

    # 6. Delicate drifting amber sparks (tiny, softly elongated, kept mostly clear of face!)
    bm_sparks = bmesh.new()
    for _ in range(95):
        sx = rng.uniform(-10.0, 8.5)
        sy = rng.uniform(-7.0, 6.5)
        sz = rng.uniform(-0.8, 11.2)
        if (Vector((sx, sy, sz)) - Vector((0.8, 2.8, 6.2))).length < 2.2:
            continue
        r = rng.uniform(0.009, 0.022)
        m = Matrix.Translation((sx, sy, sz)) @ Matrix.Diagonal((r, r, r * rng.uniform(1.6, 3.2), 1.0))
        bmesh.ops.create_icosphere(bm_sparks, subdivisions=1, radius=1.0, matrix=m)
    mesh_sp = bpy.data.meshes.new("Env_EmberSparks")
    bm_sparks.to_mesh(mesh_sp)
    bm_sparks.free()
    make_smooth(mesh_sp)
    link_obj("Env_EmberSparks", mesh_sp, collection=col, material=mats["spark"])
