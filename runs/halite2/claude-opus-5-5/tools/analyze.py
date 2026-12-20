#!/usr/bin/env python3
"""Death-cause analysis of a replay. usage: analyze.py replay.hlt [...]"""
import json, sys, math, collections


def load(fn):
    try:
        return json.load(open(fn))
    except Exception:
        import zstandard
        return json.loads(zstandard.ZstdDecompressor().decompress(open(fn, "rb").read()))


def analyze(fn):
    d = load(fn)
    fr = d["frames"]
    P = {p["id"]: p for p in d["planets"]}
    W, H = d["width"], d["height"]
    causes = collections.defaultdict(collections.Counter)
    for i, f in enumerate(fr):
        des = [e for e in f.get("events", []) if e["event"] == "destroyed" and e["entity"]["type"] == "ship"]
        for e in des:
            o = e["entity"]["owner"]
            sid = e["entity"]["id"]
            c = None
            for e2 in des:
                if e2 is e:
                    continue
                if abs(e2["time"] - e["time"]) < 1e-3 and math.hypot(e2["x"] - e["x"], e2["y"] - e["y"]) < 1.2:
                    c = "collide_own" if e2["entity"]["owner"] == o else "collide_enemy"
            if c is None:
                for p in P.values():
                    if math.hypot(p["x"] - e["x"], p["y"] - e["y"]) < p["r"] + 0.7:
                        c = "planet"
            if c is None and (e["x"] < 0.6 or e["y"] < 0.6 or e["x"] > W - 0.6 or e["y"] > H - 0.6):
                c = "oob"
            if c is None:
                prev = fr[i]["ships"].get(str(o), {}).get(str(sid))
                if prev and prev["docking"]["status"] != "undocked":
                    c = "combat_docked"
                else:
                    c = "combat"
            causes[o][c] += 1
    names = d["player_names"]
    print(fn.split("/")[-1], "frames", len(fr), {k: v["rank"] for k, v in d["stats"].items()})
    for o in range(d["num_players"]):
        print(f"  p{o} {names[o]:12s} produced={d['stats'][str(o)]['total_ship_count']} deaths={dict(causes[o])}")


for fn in sys.argv[1:]:
    analyze(fn)
