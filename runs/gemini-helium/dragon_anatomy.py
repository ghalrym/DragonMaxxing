"""Procedural anatomical dragon builder for Vaelthor, the Obsidian Sun."""

import math
import bpy
import bmesh
from mathutils import Vector, Matrix

from math_utils import (
    clamp,
    lerp,
    lerp_vec,
    eval_curve_and_params,
    compute_frames,
    compute_frames_up_locked,
    interp_profile,
    build_lofted_tube,
    build_ridge_horn,
    build_curved_blade_spine,
    link_obj,
    make_smooth,
)


# Exact perched foot anchor coordinates (shared with environment.py so basalt pillars hug every claw!)
FOOT_ANCHORS = {
    "front_right": Vector((1.10, 1.62, 2.52)),
    "front_left": Vector((-1.18, 1.12, 2.22)),
    "hind_right": Vector((1.22, -0.82, 1.62)),
    "hind_left": Vector((-1.26, -0.98, 1.48)),
}


def _make_bmesh_obj(name, bm, material, collection, add_uv=False):
    bmesh.ops.recalc_face_normals(bm, faces=bm.faces)
    mesh = bpy.data.meshes.new(name)
    bm.to_mesh(mesh)
    bm.free()
    make_smooth(mesh)
    return link_obj(name, mesh, collection=collection, material=material)


def _body_spine_controls():
    """Continuous spine from tail tip -> pelvis -> waist -> chest -> predatory forward-arched neck -> skull base."""
    return [
        # Long dramatic serpentine tail sweeping outward toward dragon's left (-X) so spade tip shows clearly in hero frame!
        Vector((-4.95, 0.35, 1.92)),   # Tail tip lifted fiercely into view!
        Vector((-4.55, -1.05, 1.18)),
        Vector((-3.25, -2.35, 0.92)),
        Vector((-1.55, -2.85, 1.24)),
        Vector((-0.42, -2.38, 1.82)),
        # Pelvis / hips
        Vector((0.00, -1.45, 2.38)),
        # Narrow lumbar waist
        Vector((0.00, -0.42, 2.86)),
        # Deep ribcage / chest
        Vector((0.02, 0.56, 3.55)),
        # Broad hunched muscular shoulders
        Vector((0.06, 1.28, 4.30)),
        # Menacing predatory S-curve neck: lunging forward, dipping gently, then sweeping up to a commanding strike!
        Vector((0.18, 2.15, 4.78)),
        Vector((0.36, 2.75, 5.38)),
        Vector((0.50, 2.98, 6.08)),
        # Skull base / atlanto-occipital joint
        Vector((0.64, 3.22, 6.42)),
    ]


def build_body_and_armor(mats, col):
    """Build unified tail+torso+neck, ventral bronze belly scutes, dorsal spine crest, throat embers, and tail spade."""
    ctrl = _body_spine_controls()
    n_samples = 112
    pts, ts = eval_curve_and_params(ctrl, n_samples)
    frames = compute_frames_up_locked(pts, blend=0.88)

    # Locate key normalized u milestones along arc length cleanly
    # Control indices: 0=tip, 5=pelvis, 6=waist, 7=chest, 8=shoulder, 12=skull_base
    raw_len = [0.0]
    for i in range(1, len(ctrl)):
        raw_len.append(raw_len[-1] + (ctrl[i] - ctrl[i - 1]).length)
    u_ctrl = [l / raw_len[-1] for l in raw_len]
    u_pelvis = u_ctrl[5]
    u_waist = u_ctrl[6]
    u_chest = u_ctrl[7]
    u_shld = u_ctrl[8]
    u_neck_mid = u_ctrl[10]
    u_skull = u_ctrl[12]

    # Lateral width (radii_x) profile
    rx_keys = [
        (0.00, 0.038),
        (0.08, 0.095),
        (0.22, 0.19),
        (0.38, 0.34),
        (u_pelvis - 0.03, 0.56),
        (u_pelvis + 0.02, 0.68),
        (u_waist, 0.54),
        (u_chest, 0.84),
        (u_shld, 0.78),
        (u_shld + 0.05, 0.54),
        (u_neck_mid, 0.39),
        (u_skull - 0.04, 0.33),
        (u_skull, 0.35),
    ]
    # Vertical height (radii_y) profile
    ry_keys = [
        (0.00, 0.048),
        (0.08, 0.115),
        (0.22, 0.22),
        (0.38, 0.38),
        (u_pelvis - 0.03, 0.58),
        (u_pelvis + 0.02, 0.72),
        (u_waist, 0.60),
        (u_chest, 0.96),
        (u_shld, 0.88),
        (u_shld + 0.05, 0.60),
        (u_neck_mid, 0.45),
        (u_skull - 0.04, 0.36),
        (u_skull, 0.36),
    ]

    radii_x = [interp_profile(rx_keys, u) for u in ts]
    radii_y = [interp_profile(ry_keys, u) for u in ts]

    def body_shape(theta, u, rx, ry):
        cx = math.cos(theta)
        cy = math.sin(theta)
        # Subtle dorsal spine ridge along top (+sin theta)
        dorsal = max(0.0, cy) ** 7.0
        # Sternum keel along chest/neck underside (-sin theta)
        ventral = max(0.0, -cy) ** 3.0
        chest_w = math.exp(-((u - u_chest) / 0.10) ** 2)
        neck_w = math.exp(-((u - u_neck_mid) / 0.11) ** 2)
        # Flatten belly slightly for armor scute fit
        vy = cy * ry
        if cy < 0:
            vy *= 0.92 + 0.12 * chest_w
            vy -= ventral * ry * (0.08 * chest_w + 0.05 * neck_w)
        else:
            vy += dorsal * ry * 0.09
        # Broaden pectoral upper flanks slightly
        vx = cx * rx * (1.0 + 0.08 * chest_w * math.exp(-((cy - 0.15) / 0.45) ** 2))
        # Subtle lateral muscle ripples along neck and tail
        ripple = 1.0 + 0.022 * math.sin(u * 68.0) * (1.0 - 0.5 * chest_w)
        return vx * ripple, vy * ripple

    body_obj = build_lofted_tube(
        "Dragon_Body",
        pts,
        frames,
        radii_x,
        radii_y,
        segments=32,
        shape_fn=body_shape,
        cap_start=True,
        cap_end=True,
        material=mats["scales"],
        collection=col,
        uv_scale=(3.0, 9.0),
    )

    # Ventral overlapping bronze belly scutes from tail through throat
    bm_belly = bmesh.new()
    bm_ember = bmesh.new()
    scute_indices = range(10, n_samples - 2, 2)
    for k, i in enumerate(scute_indices):
        u = ts[i]
        p = pts[i]
        t_v, r_v, u_v = frames[i]
        rx, ry = radii_x[i], radii_y[i]
        # Scute span angle narrower on tail/neck, wider across chest — sleeker overlapping armor!
        width_scale = 0.68 + 0.22 * math.exp(-((u - u_chest) / 0.12) ** 2)
        scute_thick = 0.015 + 0.022 * (ry / 0.95)
        scute_len = (pts[min(i + 2, n_samples - 1)] - pts[max(i - 1, 0)]).length * 0.56

        # Build curved overlapping plate wrapping lower arc
        n_arc = 11
        front_row_out = []
        front_row_in = []
        back_row_out = []
        back_row_in = []
        for s in range(n_arc):
            frac = (s / (n_arc - 1)) * 2.0 - 1.0  # -1..1
            ang = -math.pi * 0.5 + frac * (0.32 * math.pi * width_scale)
            px, py = body_shape(ang, u, rx, ry)
            edge_t = 1.0 - abs(frac) ** 2.2
            radial = (r_v * math.cos(ang) + u_v * math.sin(ang)).normalized()
            p_base = p + r_v * px + u_v * py
            v_fi = bm_belly.verts.new(p_base + t_v * (scute_len * 0.55) - radial * 0.018)
            v_fo = bm_belly.verts.new(p_base + t_v * (scute_len * 0.55) + radial * (scute_thick * 0.45 * edge_t))
            v_bi = bm_belly.verts.new(p_base - t_v * (scute_len * 0.62) - radial * 0.012)
            v_bo = bm_belly.verts.new(p_base - t_v * (scute_len * 0.62) + radial * (scute_thick * 0.95 * edge_t + 0.004))
            front_row_in.append(v_fi)
            front_row_out.append(v_fo)
            back_row_in.append(v_bi)
            back_row_out.append(v_bo)

        for s in range(n_arc - 1):
            f1 = bm_belly.faces.new((front_row_out[s], front_row_out[s + 1], back_row_out[s + 1], back_row_out[s]))
            f1.smooth = True
            f2 = bm_belly.faces.new((back_row_out[s], back_row_out[s + 1], back_row_in[s + 1], back_row_in[s]))
            f2.smooth = True
            f3 = bm_belly.faces.new((front_row_in[s], front_row_in[s + 1], front_row_out[s + 1], front_row_out[s]))
            f3.smooth = True

        # Keep throat ember strips strictly recessed inside the neck belly seam (no protruding rectangles!)
        if (u_shld + 0.04) <= u <= (u_skull - 0.08) and (k % 2 == 0):
            ang_c = -math.pi * 0.5
            px, py = body_shape(ang_c, u, rx, ry)
            radial = -u_v
            glow_p = p + r_v * px + u_v * py - radial * 0.008 - t_v * (scute_len * 0.12)
            w = rx * 0.24
            g_l = bm_ember.verts.new(glow_p - r_v * w)
            g_r = bm_ember.verts.new(glow_p + r_v * w)
            g_rb = bm_ember.verts.new(glow_p + r_v * w - t_v * (scute_len * 0.12))
            g_lb = bm_ember.verts.new(glow_p - r_v * w - t_v * (scute_len * 0.12))
            bm_ember.faces.new((g_l, g_r, g_rb, g_lb))

    _make_bmesh_obj("Dragon_BellyScutes", bm_belly, mats["belly"], col)
    _make_bmesh_obj("Dragon_ThroatEmbers", bm_ember, mats["ember_core"], col)

    # Dorsal curved obsidian blade crest from tail to back of skull
    bm_spines = bmesh.new()
    for i in range(6, n_samples - 3, 2):
        u = ts[i]
        p = pts[i]
        t_v, r_v, u_v = frames[i]
        rx, ry = radii_x[i], radii_y[i]

        # Height profile: small on tail tip, flares at mid-tail crest, lower on pelvis/back, dramatic mane over shoulders & neck!
        h_profile = (
            0.34 * math.exp(-((u - 0.16) / 0.11) ** 2)
            + 0.24 * math.exp(-((u - u_pelvis) / 0.12) ** 2)
            + 0.46 * math.exp(-((u - u_shld) / 0.11) ** 2)
            + 0.36 * math.exp(-((u - u_neck_mid) / 0.11) ** 2)
            + 0.16
        )
        # Keep slightly trimmed right behind skull for crown horn clearance
        if u > u_skull - 0.05:
            h_profile *= 0.65
        base = p + u_v * (ry * 0.94)
        length = 0.22 + h_profile * 0.48
        thickness = 0.055 + h_profile * 0.095
        sweep = 0.62 if u > u_pelvis else 0.78
        build_curved_blade_spine(bm_spines, base, t_v, u_v, r_v, h_profile * 1.18, length, thickness, sweep=sweep, curve_pts=7)

    # Lateral small shoulder/flank armor spikes flanking the neck crest
    for side in (-1.0, 1.0):
        for i in range(int(n_samples * 0.76), n_samples - 5, 4):
            u = ts[i]
            p = pts[i]
            t_v, r_v, u_v = frames[i]
            rx, ry = radii_x[i], radii_y[i]
            ang = math.pi * 0.5 - side * 0.62
            base = p + r_v * (math.cos(ang) * rx * 0.90) + u_v * (math.sin(ang) * ry * 0.90)
            out_dir = (u_v * 0.68 + r_v * side * 0.72 - t_v * 0.25).normalized()
            build_ridge_horn(
                bm_spines,
                [base, base + out_dir * 0.16 - t_v * 0.08, base + out_dir * 0.30 - t_v * 0.22],
                r_base=0.042,
                r_tip=0.005,
                samples=10,
                segments=8,
                ridge_amp=0.10,
                ridge_freq=8.0,
            )

    # Ornate bladed obsidian tail spade at pts[0] (pointing backward along -frames[0][0])
    t0, r0, u0 = frames[0]
    tail_dir = -t0.normalized()
    p_spade = pts[0] - tail_dir * 0.22
    spade_pts = [
        (0.0, 0.04, 0.055),
        (0.18, 0.14, 0.050),
        (0.42, 0.38, 0.042),
        (0.68, 0.29, 0.032),
        (0.95, 0.15, 0.020),
        (1.24, 0.015, 0.008),
    ]
    spade_rings = []
    for dist, half_w, half_h in spade_pts:
        c = p_spade + tail_dir * dist
        # Sculpted double-barbed arrowhead cross-section
        vr = bm_spines.verts.new(c + r0 * half_w)
        vut = bm_spines.verts.new(c + u0 * (half_h * 1.65))
        vl = bm_spines.verts.new(c - r0 * half_w)
        vub = bm_spines.verts.new(c - u0 * (half_h * 1.15))
        spade_rings.append((vr, vut, vl, vub))
    for i in range(len(spade_rings) - 1):
        for s in range(4):
            sn = (s + 1) % 4
            f = bm_spines.faces.new((spade_rings[i][s], spade_rings[i][sn], spade_rings[i + 1][sn], spade_rings[i + 1][s]))
            f.smooth = True
    tip_s = bm_spines.verts.new(p_spade + tail_dir * 1.38)
    for s in range(4):
        sn = (s + 1) % 4
        bm_spines.faces.new((tip_s, spade_rings[-1][s], spade_rings[-1][sn]))

    # Side barbs curving backwards near widest point of spade
    for side in (-1.0, 1.0):
        barb_base = p_spade + tail_dir * 0.42 + r0 * (side * 0.28)
        barb_mid = p_spade + tail_dir * 0.28 + r0 * (side * 0.56)
        barb_tip = p_spade + tail_dir * 0.08 + r0 * (side * 0.66)
        build_ridge_horn(bm_spines, [barb_base, barb_mid, barb_tip], 0.055, 0.006, samples=10, segments=8, ridge_amp=0.06)

    # Also build a matching UV layer for horn gradient shading on spines
    bm_spines.loops.layers.uv.new("UVMap")
    _make_bmesh_obj("Dragon_SpinesAndTailBlade", bm_spines, mats["horns"], col)

    # Return key world anchors for head, wings, and legs
    anchors = {
        "pts": pts,
        "frames": frames,
        "ts": ts,
        "u_pelvis": u_pelvis,
        "u_waist": u_waist,
        "u_chest": u_chest,
        "u_shld": u_shld,
        "u_skull": u_skull,
        "skull_base": pts[-1].copy(),
        "skull_tangent": frames[-1][0].copy(),
    }
    return body_obj, anchors


def build_head(anchors, mats, col):
    """Build a terrifyingly regal, expressive roaring dragon head with corrugated crown horns, brow ridges, glowing eyes, teeth, and inner fire."""
    base = anchors["skull_base"]
    # Turn head heroically toward camera (+X, +Y, tilted slightly downward in a commanding glare!)
    fwd = Vector((0.50, 0.85, -0.17)).normalized()
    world_up = Vector((0.0, 0.0, 1.0))
    right = fwd.cross(world_up).normalized()
    up = right.cross(fwd).normalized()

    def to_world(lx, ly, lz):
        """lx=right(+)/left(-), ly=forward(+), lz=up(+)"""
        return base + right * lx + fwd * ly + up * lz

    # 1. Upper cranium & sculpted snout lofted along +fwd
    snout_stations = [
        # (y_fwd, rx_width, rz_up, rz_down, z_center)
        (-0.22, 0.34, 0.32, 0.24, 0.02),   # Occiput / skull back
        (0.06,  0.46, 0.40, 0.24, 0.08),   # Broad cranial cheeks / temples
        (0.32,  0.40, 0.34, 0.16, 0.06),   # Orbital recess / eye socket region
        (0.58,  0.29, 0.24, 0.12, 0.01),   # Mid nasal bridge
        (0.88,  0.24, 0.20, 0.11, -0.02),  # Fore snout
        (1.16,  0.22, 0.19, 0.12, -0.02),  # Flared nostril muzzle
        (1.34,  0.14, 0.12, 0.10, -0.06),  # Hooked beak tip
        (1.42,  0.04, 0.05, 0.05, -0.11),  # Front tip
    ]
    pts_u = [to_world(0.0, s[0], s[4]) for s in snout_stations]
    frames_u = [(fwd, right, up) for _ in snout_stations]
    rx_u = [s[1] for s in snout_stations]
    ry_u = [s[2] for s in snout_stations]
    rd_u = [s[3] for s in snout_stations]

    bm_head = bmesh.new()
    uv_h = bm_head.loops.layers.uv.new("UVMap")
    segs = 28
    rings = []
    for i, (pt, rx, ru, rd) in enumerate(zip(pts_u, rx_u, ry_u, rd_u)):
        y_frac = i / (len(pts_u) - 1)
        ring = []
        for s in range(segs):
            th = (2.0 * math.pi * s) / segs
            cx, cy = math.cos(th), math.sin(th)
            # Squared-off reptilian skull with crisp dorsal nasal ridge and flat palate underside
            if cy >= 0:
                rz = ru
                py = (cy ** 0.80) * rz
                # Dorsal nasal keel ridge
                py += (max(0.0, cy) ** 8.0) * 0.065 * (1.0 - 0.5 * y_frac)
            else:
                rz = rd
                py = -((abs(cy)) ** 0.58) * rz
            px = math.copysign(abs(cx) ** 0.82, cx) * rx
            # Cheekbone flare near i==1
            if i == 1 and cy < 0.25:
                px *= 1.14
            # Slight concave eye socket dip near i==2
            if i == 2 and -0.15 < cy < 0.45 and abs(cx) > 0.65:
                px *= 0.82
            # Nostril flare near i==5
            if i == 5 and cy > 0.0 and abs(cx) > 0.55:
                px *= 1.18
                py += 0.045
            ring.append(bm_head.verts.new(pt + right * px + up * py))
        rings.append(ring)

    for i in range(len(rings) - 1):
        for s in range(segs):
            sn = (s + 1) % segs
            f = bm_head.faces.new((rings[i][s], rings[i][sn], rings[i + 1][sn], rings[i + 1][s]))
            f.smooth = True
            for loop, uv in zip(f.loops, ((s / segs * 2.0, i / 7.0), ((s + 1) / segs * 2.0, i / 7.0), ((s + 1) / segs * 2.0, (i + 1) / 7.0), (s / segs * 2.0, (i + 1) / 7.0))):
                loop[uv_h].uv = uv
    c_back = bm_head.verts.new(pts_u[0] - fwd * 0.08)
    c_tip = bm_head.verts.new(pts_u[-1] + fwd * 0.03)
    for s in range(segs):
        sn = (s + 1) % segs
        bm_head.faces.new((c_back, rings[0][sn], rings[0][s]))
        bm_head.faces.new((c_tip, rings[-1][s], rings[-1][sn]))

    # 2. Hinged Lower Jaw (Mandible) opened ~22 degrees in a fierce roaring snarl!
    jaw_pivot = to_world(0.0, 0.08, -0.12)
    jaw_angle = math.radians(22.0)
    jfwd = (fwd * math.cos(jaw_angle) - up * math.sin(jaw_angle)).normalized()
    jup = right.cross(jfwd).normalized()

    def to_jaw(lx, ly, lz):
        return jaw_pivot + right * lx + jfwd * ly + jup * lz

    jaw_stations = [
        (-0.08, 0.34, 0.14, 0.16, 0.00),
        (0.24,  0.30, 0.11, 0.15, -0.02),
        (0.56,  0.22, 0.09, 0.12, -0.02),
        (0.86,  0.17, 0.085, 0.11, -0.01),
        (1.08,  0.12, 0.08, 0.10, 0.02),
        (1.20,  0.04, 0.05, 0.05, 0.05),
    ]
    jrings = []
    for i, (ly, rx, ru, rd, cz) in enumerate(jaw_stations):
        pt = to_jaw(0.0, ly, cz)
        ring = []
        for s in range(20):
            th = (2.0 * math.pi * s) / 20
            cx, cy = math.cos(th), math.sin(th)
            px = math.copysign(abs(cx) ** 0.78, cx) * rx
            py = (cy ** 0.65 if cy >= 0 else -abs(cy) ** 0.85) * (ru if cy >= 0 else rd)
            ring.append(bm_head.verts.new(pt + right * px + jup * py))
        jrings.append(ring)

    for i in range(len(jrings) - 1):
        for s in range(20):
            sn = (s + 1) % 20
            f = bm_head.faces.new((jrings[i][s], jrings[i][sn], jrings[i + 1][sn], jrings[i + 1][s]))
            f.smooth = True
    cj0 = bm_head.verts.new(to_jaw(0.0, -0.14, 0.0))
    cj1 = bm_head.verts.new(to_jaw(0.0, 1.24, 0.07))
    for s in range(20):
        sn = (s + 1) % 20
        bm_head.faces.new((cj0, jrings[0][sn], jrings[0][s]))
        bm_head.faces.new((cj1, jrings[-1][s], jrings[-1][sn]))

    # Overhanging sculpted supraorbital brow ridges + nostril hoods + cheek plates
    for side in (-1.0, 1.0):
        brow_pts = [
            to_world(side * 0.22, 0.56, 0.24),
            to_world(side * 0.34, 0.34, 0.33),
            to_world(side * 0.42, 0.14, 0.34),
            to_world(side * 0.46, -0.08, 0.30),
        ]
        build_ridge_horn(bm_head, brow_pts, r_base=0.072, r_tip=0.032, samples=12, segments=10, ridge_amp=0.09, ridge_freq=6.0)
        # Cheek armor flange wrapping eye bottom
        cheek_pts = [
            to_world(side * 0.24, 0.50, 0.04),
            to_world(side * 0.36, 0.28, 0.02),
            to_world(side * 0.48, 0.06, 0.00),
        ]
        build_ridge_horn(bm_head, cheek_pts, r_base=0.062, r_tip=0.028, samples=10, segments=8, ridge_amp=0.06)

    head_obj = _make_bmesh_obj("Dragon_Head", bm_head, mats["scales"], col)
    sub = head_obj.modifiers.new("Subsurf", type="SUBSURF")
    sub.levels = 1
    sub.render_levels = 2

    # 3. Massive Corrugated Crown Horns, Temple Horns, Nasal Horn, Cheek/Jaw Spikes
    bm_horns = bmesh.new()
    uv_hn = bm_horns.loops.layers.uv.new("UVMap")

    # Sweeping double-S lyre primary crown horns!
    for side in (-1.0, 1.0):
        primary_horn = [
            to_world(side * 0.22, 0.06, 0.30),
            to_world(side * 0.44, -0.34, 0.56),
            to_world(side * 0.72, -0.84, 0.76),
            to_world(side * 0.88, -1.36, 0.96),
            to_world(side * 0.78, -1.82, 1.24),
        ]
        build_ridge_horn(
            bm_horns, primary_horn, r_base=0.145, r_tip=0.010,
            samples=32, segments=16, ridge_amp=0.16, ridge_freq=18.0, uv_layer=uv_hn, tip_sharpness=1.35
        )
        # Secondary flared temple horn below primary
        sec_horn = [
            to_world(side * 0.36, 0.02, 0.16),
            to_world(side * 0.62, -0.28, 0.20),
            to_world(side * 0.84, -0.68, 0.26),
            to_world(side * 0.96, -1.04, 0.40),
        ]
        build_ridge_horn(
            bm_horns, sec_horn, r_base=0.088, r_tip=0.008,
            samples=22, segments=12, ridge_amp=0.14, ridge_freq=12.0, uv_layer=uv_hn
        )
        # Fierce swept-back jugal cheekbone armor fins (sleek, hugging the jaw angle!)
        for k, (dy, dz, s_len, r0) in enumerate([
            (-0.04, -0.02, 0.54, 0.056),
            (0.08, -0.10, 0.42, 0.044),
            (-0.10, 0.08, 0.36, 0.038),
        ]):
            spike = [
                to_world(side * 0.39, 0.02 + dy, 0.02 + dz),
                to_world(side * 0.54, -0.26 + dy, -0.02 + dz * 1.15),
                to_world(side * (0.60 + s_len * 0.22), -0.34 - s_len * 0.72 + dy, 0.02 + dz * 1.3),
            ]
            build_ridge_horn(bm_horns, spike, r_base=r0, r_tip=0.005, samples=12, segments=8, ridge_amp=0.10, uv_layer=uv_hn)

        # Lower jaw beard spikes
        for k, (ly, lz, l_len) in enumerate([(0.35, -0.13, 0.30), (0.62, -0.10, 0.22), (0.86, -0.08, 0.16)]):
            jp = to_jaw(side * (0.18 - k * 0.03), ly, lz)
            build_ridge_horn(
                bm_horns,
                [jp, jp - jfwd * (l_len * 0.6) - jup * (l_len * 0.45) + right * (side * 0.08),
                 jp - jfwd * l_len - jup * (l_len * 0.52) + right * (side * 0.12)],
                r_base=0.038 - k * 0.006, r_tip=0.004, samples=10, segments=8, ridge_amp=0.08, uv_layer=uv_hn
            )

    # Prominent curled nasal horn on snout tip!
    nasal_horn = [
        to_world(0.0, 1.14, 0.15),
        to_world(0.0, 1.18, 0.32),
        to_world(0.0, 1.06, 0.46),
        to_world(0.0, 0.88, 0.54),
    ]
    build_ridge_horn(bm_horns, nasal_horn, r_base=0.068, r_tip=0.006, samples=18, segments=12, ridge_amp=0.14, ridge_freq=9.0, uv_layer=uv_hn)

    # Small chin spur & brow hornlets
    chin_p = to_jaw(0.0, 1.05, -0.09)
    build_ridge_horn(bm_horns, [chin_p, chin_p - jfwd * 0.16 - jup * 0.14, chin_p - jfwd * 0.28 - jup * 0.12], 0.042, 0.005, samples=10, segments=8, uv_layer=uv_hn)
    for side in (-1.0, 1.0):
        # Curved supraorbital brow spike pointing back-up
        bh = [
            to_world(side * 0.35, 0.30, 0.33),
            to_world(side * 0.44, 0.10, 0.44),
            to_world(side * 0.48, -0.14, 0.50),
        ]
        build_ridge_horn(bm_horns, bh, r_base=0.045, r_tip=0.005, samples=12, segments=8, ridge_amp=0.10, uv_layer=uv_hn)

    _make_bmesh_obj("Dragon_Horns", bm_horns, mats["horns"], col)

    # 4. Fierce Glowing Amber Slit-Pupil Eyes tucked menacingly beneath overhanging brow ridge!
    for side, ename in ((1.0, "Dragon_Eye_R"), (-1.0, "Dragon_Eye_L")):
        eye_pos = to_world(side * 0.295, 0.31, 0.145)
        eye_dir = (fwd * 0.72 + right * (side * 0.68) - up * 0.08).normalized()
        bpy.ops.mesh.primitive_uv_sphere_add(segments=24, ring_count=16, radius=0.082, location=eye_pos)
        eye_obj = bpy.context.active_object
        eye_obj.name = ename
        # Rotate sphere so local +Y (where our vertical slit pupil sits!) points along eye_dir
        rot_q = Vector((0.0, 1.0, 0.0)).rotation_difference(eye_dir)
        eye_obj.rotation_mode = "QUATERNION"
        eye_obj.rotation_quaternion = rot_q
        make_smooth(eye_obj.data)
        eye_obj.data.materials.append(mats["eye"])
        # Move into target collection cleanly
        for c in list(eye_obj.users_collection):
            c.objects.unlink(eye_obj)
        col.objects.link(eye_obj)

    # 5. Rows of Curved Ivory Fangs (upper + lower)
    bm_teeth = bmesh.new()
    for side in (-1.0, 1.0):
        # Upper teeth
        for k in range(8):
            t = k / 7.0
            ly = lerp(1.24, 0.38, t)
            lx = side * lerp(0.14, 0.25, math.sin(t * math.pi * 0.85))
            lz = -0.075
            # Prominent front fangs at k==1 and k==2!
            f_len = 0.175 if k == 1 else (0.135 if k == 2 else (0.095 if k == 0 else lerp(0.095, 0.055, t)))
            f_rad = f_len * 0.22
            p0 = to_world(lx, ly, lz)
            p1 = p0 - up * (f_len * 0.55) - fwd * (f_len * 0.12)
            p2 = p0 - up * f_len - fwd * (f_len * 0.28)
            build_ridge_horn(bm_teeth, [p0, p1, p2], f_rad, 0.004, samples=8, segments=8, ridge_amp=0.0)
        # Lower teeth
        for k in range(7):
            t = k / 6.0
            ly = lerp(1.06, 0.30, t)
            lx = side * lerp(0.10, 0.22, t ** 0.75)
            lz = 0.065
            f_len = 0.145 if k == 0 else (0.11 if k == 1 else lerp(0.085, 0.050, t))
            f_rad = f_len * 0.22
            p0 = to_jaw(lx, ly, lz)
            p1 = p0 + jup * (f_len * 0.55) - jfwd * (f_len * 0.08)
            p2 = p0 + jup * f_len - jfwd * (f_len * 0.22)
            build_ridge_horn(bm_teeth, [p0, p1, p2], f_rad, 0.004, samples=8, segments=8, ridge_amp=0.0)
    _make_bmesh_obj("Dragon_Teeth", bm_teeth, mats["teeth"], col)

    # 6. Inner mouth furnace fire glow + forked tongue + nostril embers
    bm_fire = bmesh.new()
    # Glowing throat core inside open jaws
    throat_p = to_world(0.0, 0.36, -0.14)
    bmesh.ops.create_icosphere(bm_fire, subdivisions=2, radius=0.16, matrix=Matrix.Translation(throat_p) @ Matrix.Scale(1.3, 4, fwd))
    # Curled tongue resting in lower jaw
    tongue_pts = [
        to_jaw(0.0, 0.18, 0.05),
        to_jaw(0.0, 0.52, 0.08),
        to_jaw(0.03, 0.80, 0.10),
        to_jaw(0.05, 0.98, 0.05),
    ]
    build_ridge_horn(bm_fire, tongue_pts, r_base=0.085, r_tip=0.015, samples=12, segments=10, ridge_amp=0.0, flatten_y=0.42)
    # Nostril ember vents
    for side in (-1.0, 1.0):
        np = to_world(side * 0.145, 1.18, 0.075)
        bmesh.ops.create_icosphere(bm_fire, subdivisions=1, radius=0.036, matrix=Matrix.Translation(np))
    _make_bmesh_obj("Dragon_InnerFire", bm_fire, mats["inner_fire"], col)


def _build_limb(name, joint_pts, radii_x, radii_y, toe_specs, mats, col, is_front=True, side=1.0):
    """Build a muscular sculpted leg + elbow/heel spur + spread articulated gripping toes + curved obsidian talons."""
    pts, ts = eval_curve_and_params(joint_pts, 38)
    frames = compute_frames(pts, up_hint=Vector((0.0, 1.0, 0.0)))

    rx_keys = [(i / (len(radii_x) - 1), r) for i, r in enumerate(radii_x)]
    ry_keys = [(i / (len(radii_y) - 1), r) for i, r in enumerate(radii_y)]
    rxs = [interp_profile(rx_keys, u) for u in ts]
    rys = [interp_profile(ry_keys, u) for u in ts]

    def leg_shape(theta, u, rx, ry):
        cx, cy = math.cos(theta), math.sin(theta)
        muscle = 1.0 + 0.08 * math.sin(theta * 2.0) * math.sin(u * math.pi)
        return cx * rx * muscle, cy * ry * muscle

    build_lofted_tube(
        name, pts, frames, rxs, rys, segments=20, shape_fn=leg_shape,
        cap_start=True, cap_end=True, material=mats["scales"], collection=col, uv_scale=(2.0, 4.0)
    )

    bm_claws = bmesh.new()
    uv_c = bm_claws.loops.layers.uv.new("UVMap")

    # Bony elbow / hock spur!
    spur_pos = joint_pts[1]
    spur_back = (joint_pts[1] - joint_pts[2]).normalized()
    spur_dir = (spur_back * 0.5 + Vector((side * 0.25, -0.78, 0.35))).normalized()
    build_ridge_horn(
        bm_claws,
        [spur_pos, spur_pos + spur_dir * 0.20, spur_pos + spur_dir * 0.36 + Vector((0.0, 0.0, 0.08))],
        r_base=0.062, r_tip=0.008, samples=10, segments=8, ridge_amp=0.10, uv_layer=uv_c
    )

    # Articulated toes gripping down around the basalt edge
    paw_center = joint_pts[-1]
    bm_toes = bmesh.new()
    for t_dir_xy, t_len, t_drop, r_toe, claw_len in toe_specs:
        d = Vector((t_dir_xy[0], t_dir_xy[1], 0.0)).normalized()
        p0 = paw_center + d * 0.05 + Vector((0.0, 0.0, 0.06))
        p1 = paw_center + d * (t_len * 0.52) + Vector((0.0, 0.0, 0.04))
        p2 = paw_center + d * t_len - Vector((0.0, 0.0, t_drop * 0.65))
        t_pts, _ = eval_curve_and_params([p0, p1, p2], 10)
        t_fr = compute_frames(t_pts, up_hint=Vector((0.0, 0.0, 1.0)))
        t_rx = [lerp(r_toe, r_toe * 0.58, k / 9.0) for k in range(10)]
        t_ry = [r * 0.92 for r in t_rx]
        # Append toe tube into bm_toes
        t_rings = []
        for k, (pt, fr) in enumerate(zip(t_pts, t_fr)):
            _, rv, uv = fr
            ring = []
            for s in range(10):
                th = (2.0 * math.pi * s) / 10
                ring.append(bm_toes.verts.new(pt + rv * (math.cos(th) * t_rx[k]) + uv * (math.sin(th) * t_ry[k])))
            t_rings.append(ring)
        for k in range(len(t_rings) - 1):
            for s in range(10):
                sn = (s + 1) % 10
                f = bm_toes.faces.new((t_rings[k][s], t_rings[k][sn], t_rings[k + 1][sn], t_rings[k + 1][s]))
                f.smooth = True
        tc = bm_toes.verts.new(p2 + d * 0.03)
        for s in range(10):
            sn = (s + 1) % 10
            bm_toes.faces.new((tc, t_rings[-1][s], t_rings[-1][sn]))

        # Wicked curved talon gripping downward onto basalt rock!
        c0 = p2 - d * 0.02
        c1 = c0 + d * (claw_len * 0.56) - Vector((0.0, 0.0, claw_len * 0.14))
        c2 = c0 + d * (claw_len * 0.78) - Vector((0.0, 0.0, claw_len * 0.80))
        build_ridge_horn(bm_claws, [c0, c1, c2], r_base=r_toe * 0.62, r_tip=0.006, samples=12, segments=10, ridge_amp=0.10, uv_layer=uv_c)

    _make_bmesh_obj(f"{name}_Toes", bm_toes, mats["scales"], col)
    _make_bmesh_obj(f"{name}_Claws", bm_claws, mats["horns"], col)


def build_legs(mats, col):
    """Build all 4 muscular dragon limbs planted precisely on FOOT_ANCHORS."""
    # Front Right (+X): stepped forward & high on hero ledge
    fr = FOOT_ANCHORS["front_right"]
    _build_limb(
        "Dragon_FrontLeg_R",
        [
            Vector((0.56, 1.12, 4.02)),   # Shoulder
            Vector((1.02, 0.74, 3.28)),   # Elbow swept back
            Vector((1.12, 1.38, 2.86)),   # Forearm wrist forward
            fr,
        ],
        [0.44, 0.27, 0.19, 0.20],
        [0.50, 0.29, 0.20, 0.16],
        [
            ((0.68, 0.75), 0.44, 0.08, 0.095, 0.34),
            ((0.18, 0.98), 0.50, 0.09, 0.102, 0.38),
            ((-0.36, 0.92), 0.44, 0.09, 0.095, 0.34),
            ((-0.32, -0.94), 0.30, 0.06, 0.082, 0.28),  # Rear dewclaw
        ],
        mats, col, is_front=True, side=1.0,
    )

    # Front Left (-X): slightly lower & wider for dynamic asymmetry
    fl = FOOT_ANCHORS["front_left"]
    _build_limb(
        "Dragon_FrontLeg_L",
        [
            Vector((-0.56, 1.06, 3.98)),
            Vector((-1.08, 0.60, 3.16)),
            Vector((-1.18, 1.04, 2.66)),
            fl,
        ],
        [0.44, 0.27, 0.19, 0.20],
        [0.50, 0.29, 0.20, 0.16],
        [
            ((-0.68, 0.75), 0.44, 0.09, 0.095, 0.34),
            ((-0.18, 0.98), 0.50, 0.10, 0.102, 0.38),
            ((0.36, 0.92), 0.44, 0.09, 0.095, 0.34),
            ((0.32, -0.94), 0.30, 0.06, 0.082, 0.28),
        ],
        mats, col, is_front=True, side=-1.0,
    )

    # Hind Right (+X): heavy coiled haunch driving power upward
    hr = FOOT_ANCHORS["hind_right"]
    _build_limb(
        "Dragon_HindLeg_R",
        [
            Vector((0.50, -1.25, 2.48)),   # Hip
            Vector((1.24, -0.46, 2.68)),   # Knee forward-high
            Vector((1.30, -1.26, 2.12)),   # Hock/ankle swept back
            hr,
        ],
        [0.54, 0.34, 0.21, 0.22],
        [0.64, 0.38, 0.22, 0.17],
        [
            ((0.72, 0.70), 0.46, 0.10, 0.102, 0.36),
            ((0.18, 0.98), 0.52, 0.10, 0.108, 0.40),
            ((-0.34, 0.94), 0.46, 0.10, 0.100, 0.36),
            ((-0.28, -0.96), 0.32, 0.06, 0.086, 0.28),
        ],
        mats, col, is_front=False, side=1.0,
    )

    # Hind Left (-X)
    hl = FOOT_ANCHORS["hind_left"]
    _build_limb(
        "Dragon_HindLeg_L",
        [
            Vector((-0.52, -1.30, 2.44)),
            Vector((-1.26, -0.56, 2.58)),
            Vector((-1.32, -1.38, 2.02)),
            hl,
        ],
        [0.54, 0.34, 0.21, 0.22],
        [0.64, 0.38, 0.22, 0.17],
        [
            ((-0.72, 0.70), 0.46, 0.10, 0.102, 0.36),
            ((-0.18, 0.98), 0.52, 0.10, 0.108, 0.40),
            ((0.34, 0.94), 0.46, 0.10, 0.100, 0.36),
            ((0.28, -0.96), 0.32, 0.06, 0.086, 0.28),
        ],
        mats, col, is_front=False, side=-1.0,
    )


def _add_membrane_panel(bm, uv_layer, spar_a_pts, spar_b_pts, scallop=0.22, camber_dir=Vector((0, 0, 1)), camber_amp=0.20, u_steps=20, v_steps=16):
    """Build a scalloped, cambered, subtly rippled leathery wing membrane between two sampled spar curves."""
    grid = []
    # Normalize both curves to v_steps+1 points
    pts_a, _ = eval_curve_and_params(spar_a_pts, v_steps + 1)
    pts_b, _ = eval_curve_and_params(spar_b_pts, v_steps + 1)
    cdir = camber_dir.normalized()

    for j in range(v_steps + 1):
        v = j / v_steps
        pa = pts_a[j]
        pb = pts_b[j]
        row = []
        # Scalloped parabolic dip along trailing edge (strongest at v==1)
        chord_len = (pb - pa).length
        for i in range(u_steps + 1):
            u = i / u_steps
            base = pa.lerp(pb, u)
            arch = 4.0 * u * (1.0 - u)  # 0 at spars, 1 in middle
            # Pull trailing edge smoothly inward toward wrist-midpoint direction
            if v > 0.0:
                wrist_ref = pts_a[0].lerp(pts_b[0], 0.5)
                inward = (wrist_ref - base)
                pull = scallop * (v ** 1.6) * arch
                base = base + inward * pull
            # Gentle aerodynamic billowing camber + subtle leather ripples!
            ripple = 0.025 * chord_len * math.sin(u * math.pi * 3.0) * math.sin(v * math.pi)
            billow = camber_amp * arch * math.sin(v * math.pi * 0.92) + ripple
            pos = base + cdir * billow
            row.append(bm.verts.new(pos))
        grid.append(row)

    for j in range(v_steps):
        for i in range(u_steps):
            f = bm.faces.new((grid[j][i], grid[j][i + 1], grid[j + 1][i + 1], grid[j + 1][i]))
            f.smooth = True
            uvs = (
                (i / u_steps, j / v_steps),
                ((i + 1) / u_steps, j / v_steps),
                ((i + 1) / u_steps, (j + 1) / v_steps),
                (i / u_steps, (j + 1) / v_steps),
            )
            for loop, uv in zip(f.loops, uvs):
                loop[uv_layer].uv = uv


def _build_wing(side, mats, col):
    """Build one massive sweeping cathedral bat-wing with muscular arm, clawed wrist, 4 arched finger spars, and scalloped translucent membranes."""
    tag = "R" if side > 0 else "L"
    # Slight heroic asymmetry: far left wing (-X) raised extra high & open for glowing backlight!
    elev = 0.0 if side > 0 else 0.58
    sweep_back = 0.0 if side > 0 else -0.35

    shoulder = Vector((side * 0.58, 0.72, 4.18))
    elbow = Vector((side * 2.05, -0.38, 5.25 + elev * 0.45))
    wrist = Vector((side * 3.55, 0.32 + sweep_back * 0.3, 8.05 + elev))

    # Build thick muscular wing arm (shoulder -> elbow -> wrist)
    arm_pts, arm_ts = eval_curve_and_params([shoulder, elbow, wrist], 36)
    arm_fr = compute_frames(arm_pts, up_hint=Vector((0.0, 1.0, 0.0)))
    arm_rx = [interp_profile([(0.0, 0.34), (0.35, 0.22), (0.75, 0.14), (1.0, 0.18)], u) for u in arm_ts]
    arm_ry = [interp_profile([(0.0, 0.38), (0.35, 0.24), (0.75, 0.16), (1.0, 0.21)], u) for u in arm_ts]
    build_lofted_tube(
        f"Dragon_WingArm_{tag}", arm_pts, arm_fr, arm_rx, arm_ry, segments=18,
        material=mats["scales"], collection=col, uv_scale=(2.0, 5.0)
    )

    # Wicked hooked wing-thumb claw + dorsal spur at wrist!
    bm_wclaw = bmesh.new()
    uv_wc = bm_wclaw.loops.layers.uv.new("UVMap")
    thumb_pts = [
        wrist + Vector((0.0, 0.06, 0.12)),
        wrist + Vector((side * 0.28, 0.46, 0.48)),
        wrist + Vector((side * 0.42, 0.72, 0.32)),
    ]
    build_ridge_horn(bm_wclaw, thumb_pts, r_base=0.115, r_tip=0.008, samples=16, segments=12, ridge_amp=0.12, uv_layer=uv_wc)
    # Wrist outer spur
    spur_pts = [
        wrist + Vector((side * 0.12, -0.02, 0.05)),
        wrist + Vector((side * 0.48, 0.14, 0.44)),
        wrist + Vector((side * 0.62, 0.18, 0.82)),
    ]
    build_ridge_horn(bm_wclaw, spur_pts, r_base=0.075, r_tip=0.006, samples=12, segments=10, ridge_amp=0.10, uv_layer=uv_wc)
    _make_bmesh_obj(f"Dragon_WingThumb_{tag}", bm_wclaw, mats["horns"], col)

    # 4 gracefully arched radiating finger spars fanning wide & sweeping backward!
    spars = [
        # Finger 1: Highest dramatic outer leading-edge tip
        [
            wrist,
            Vector((side * 5.85, -0.65 + sweep_back, 9.55 + elev * 1.15)),
            Vector((side * 8.15, -2.05 + sweep_back, 9.62 + elev * 1.15)),
            Vector((side * 9.55, -3.55 + sweep_back, 8.75 + elev * 1.05)),
        ],
        # Finger 2: Long wide sweeping mid-upper spar
        [
            wrist,
            Vector((side * 5.72, -1.25 + sweep_back, 8.05 + elev * 0.85)),
            Vector((side * 7.62, -2.95 + sweep_back, 7.10 + elev * 0.65)),
            Vector((side * 8.45, -4.45 + sweep_back, 5.45 + elev * 0.45)),
        ],
        # Finger 3: Mid-lower arched spar
        [
            wrist,
            Vector((side * 4.88, -1.55 + sweep_back, 6.75 + elev * 0.55)),
            Vector((side * 6.08, -3.22 + sweep_back, 5.02 + elev * 0.30)),
            Vector((side * 6.38, -4.45 + sweep_back, 3.12 + elev * 0.15)),
        ],
        # Finger 4: Innermost trailing spar dropping gracefully down beside the haunch
        [
            wrist,
            Vector((side * 3.72, -1.60 + sweep_back, 5.85 + elev * 0.30)),
            Vector((side * 3.92, -2.65 + sweep_back, 4.10 + elev * 0.10)),
            Vector((side * 3.65, -3.45 + sweep_back, 2.38)),
        ],
    ]

    # Build tapered bony finger spars with subtle knuckle swell
    bm_spars = bmesh.new()
    uv_sp = bm_spars.loops.layers.uv.new("UVMap")
    for idx, sp_ctrl in enumerate(spars):
        r0 = lerp(0.115, 0.082, idx / 3.0)
        build_ridge_horn(
            bm_spars, sp_ctrl, r_base=r0, r_tip=0.014,
            samples=24, segments=10, ridge_amp=0.04, ridge_freq=6.0, uv_layer=uv_sp, tip_sharpness=1.15
        )
    _make_bmesh_obj(f"Dragon_WingSpars_{tag}", bm_spars, mats["scales"], col)

    # Flank anchor curve connecting wing base smoothly back to dragon's lower rib/hip
    flank_curve = [
        shoulder,
        Vector((side * 0.72, -0.15, 3.35)),
        Vector((side * 0.78, -0.82, 2.75)),
        Vector((side * 0.68, -1.35, 2.42)),
    ]

    # Build scalloped translucent membrane panels!
    bm_mem = bmesh.new()
    uv_m = bm_mem.loops.layers.uv.new("UVMap")
    camber_out = Vector((-side * 0.25, 0.85, 0.32)).normalized()

    # Main 3 outer inter-finger panels
    _add_membrane_panel(bm_mem, uv_m, spars[0], spars[1], scallop=0.22, camber_dir=camber_out, camber_amp=0.28, u_steps=20, v_steps=18)
    _add_membrane_panel(bm_mem, uv_m, spars[1], spars[2], scallop=0.26, camber_dir=camber_out, camber_amp=0.30, u_steps=20, v_steps=18)
    _add_membrane_panel(bm_mem, uv_m, spars[2], spars[3], scallop=0.28, camber_dir=camber_out, camber_amp=0.26, u_steps=18, v_steps=16)
    # Inner flank membrane from finger 4 to dragon torso/hip
    _add_membrane_panel(bm_mem, uv_m, spars[3], flank_curve, scallop=0.24, camber_dir=camber_out, camber_amp=0.22, u_steps=18, v_steps=16)

    # Subtle leading-edge patagium webbing bridging shoulder to wrist
    leading_edge = [shoulder, elbow.lerp(wrist, 0.28) + Vector((0.0, 0.45, 0.15)), wrist]
    _add_membrane_panel(bm_mem, uv_m, leading_edge, [shoulder, elbow, wrist], scallop=0.04, camber_dir=camber_out, camber_amp=0.06, u_steps=12, v_steps=10)

    mem_obj = _make_bmesh_obj(f"Dragon_WingMembrane_{tag}", bm_mem, mats["membrane"], col)
    # Give membranes subtle real leathery thickness
    sol = mem_obj.modifiers.new("Solidify", type="SOLIDIFY")
    sol.thickness = 0.018
    sol.offset = 0.0


def build_wings(mats, col):
    _build_wing(1.0, mats, col)
    _build_wing(-1.0, mats, col)


def build_dragon(mats, col):
    """Assemble complete procedural dragon Vaelthor, the Obsidian Sun."""
    _, anchors = build_body_and_armor(mats, col)
    build_head(anchors, mats, col)
    build_legs(mats, col)
    build_wings(mats, col)
    return anchors
