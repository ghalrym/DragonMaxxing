#!/usr/bin/env python3
"""Render replay frames to PNG.  usage: render.py replay.hlt out_prefix f0 f1 [step]
Produces a contact sheet of frames f0..f1 (step) in one PNG.
"""
import json, sys, math
import matplotlib
matplotlib.use("Agg")
import matplotlib.pyplot as plt
from matplotlib.patches import Circle

COL = ["#e6194b", "#3cb44b", "#4363d8", "#f58231"]


def load(fn):
    if fn.endswith(".hlt"):
        try:
            return json.load(open(fn))
        except Exception:
            import zstandard
            return json.loads(zstandard.ZstdDecompressor().decompress(open(fn, "rb").read()))


def draw(ax, d, fi, zoom=None):
    f = d["frames"][fi]
    W, H = d["width"], d["height"]
    ax.set_xlim(0, W); ax.set_ylim(H, 0); ax.set_aspect("equal"); ax.set_facecolor("black")
    if zoom:
        ax.set_xlim(zoom[0], zoom[1]); ax.set_ylim(zoom[3], zoom[2])
    for p in d["planets"]:
        fp = f["planets"].get(str(p["id"]))
        if fp is None:
            continue
        own = fp["owner"]
        c = COL[own] if own is not None else "#888888"
        ax.add_patch(Circle((p["x"], p["y"]), p["r"], color=c, alpha=0.35))
        ax.text(p["x"], p["y"], f"{p['id']}", color="white", fontsize=5, ha="center", va="center")
    for o, ships in f["ships"].items():
        for sid, s in ships.items():
            c = COL[int(o)]
            st = s["docking"]["status"]
            mk = "o" if st == "undocked" else "s"
            sz = 2 + 3 * s["health"] / 255
            ax.plot(s["x"], s["y"], mk, color=c, markersize=sz)
            if st == "undocked" and zoom:
                ax.add_patch(Circle((s["x"], s["y"]), 6, fill=False, color=c, lw=0.3, alpha=0.5))
    mv = d["moves"][fi] if fi < len(d["moves"]) else {}
    for o, l in mv.items():
        for sid, m in (l[0] if l else {}).items():
            if m["type"] == "thrust":
                s = f["ships"][o].get(sid)
                if s:
                    a = math.radians(m["angle"])
                    ax.plot([s["x"], s["x"] + m["magnitude"] * math.cos(a)], [s["y"], s["y"] + m["magnitude"] * math.sin(a)], color=COL[int(o)], lw=0.5)
    cnt = {o: len(sh) for o, sh in f["ships"].items()}
    ax.set_title(f"frame {fi} {cnt}", fontsize=6)
    ax.tick_params(labelsize=4)


def main():
    d = load(sys.argv[1])
    out = sys.argv[2]
    f0, f1 = int(sys.argv[3]), int(sys.argv[4])
    step = int(sys.argv[5]) if len(sys.argv) > 5 else 1
    zoom = None
    if len(sys.argv) > 6:
        zoom = [float(x) for x in sys.argv[6].split(",")]
    frames = list(range(f0, min(f1 + 1, len(d["frames"])), step))
    n = len(frames)
    cols = min(4, n); rows = math.ceil(n / cols)
    fig, axs = plt.subplots(rows, cols, figsize=(4 * cols, 2.8 * rows), dpi=150, squeeze=False)
    for k, fi in enumerate(frames):
        draw(axs[k // cols][k % cols], d, fi, zoom)
    for k in range(n, rows * cols):
        axs[k // cols][k % cols].axis("off")
    plt.tight_layout()
    plt.savefig(out)
    print(d["player_names"], "frames", len(d["frames"]))


if __name__ == "__main__":
    main()
