#!/usr/bin/env python3
"""Local Halite II tournament runner with official TrueSkill (mu - 3*sigma) rankings
and web-ready gzip JSON replay export for DragonMaxxing.
"""
import argparse
import gzip
import json
import os
import random
import re
import subprocess
import sys
import tempfile
import time
from collections import defaultdict
from concurrent.futures import ThreadPoolExecutor, as_completed
from pathlib import Path

import trueskill
import zstandard

ROOT = Path("/home/andrew/.t3/projects/the-dragon-test")
HALITE_BIN = ROOT / "halite2/halite"
BOTS_DIR = ROOT / "runs/halite2"
OUT_JSON = ROOT / "halite2/standings.json"
WEB_REPLAY_DIR = ROOT / "assets/halite2/replays"

# Official Halite II 3:2 map sizes (240x160 .. 384x256)
MAP_SIZES = [
    (240, 160),
    (264, 176),
    (288, 192),
    (312, 208),
    (336, 224),
    (360, 240),
    (384, 256),
]

RANK_RE = re.compile(
    r"Player #(\d+), (.+?), came in rank #(\d+) and was last alive on frame #(\d+), "
    r"producing (\d+) ships and dealing (\d+) damage!"
)
REPLAY_RE = re.compile(r"Opening a file at (.+\.hlt)")


EXCLUDE_BOTS = {"andrew-2026"}


def discover_bots(only: list[str] | None = None):
    bots = []
    if not BOTS_DIR.exists():
        return bots
    for d in sorted(BOTS_DIR.iterdir()):
        if not d.is_dir():
            continue
        if d.name in EXCLUDE_BOTS and (not only or d.name not in only):
            continue
        if only and d.name not in only:
            continue
        run_sh = d / "run.sh"
        if run_sh.exists() and os.access(run_sh, os.X_OK):
            bots.append({"id": d.name, "cmd": str(run_sh), "dir": str(d)})
    return bots


def run_match(bot_list: list[dict], dims: tuple[int, int], seed: int, keep_replay_dir: Path | None = None):
    """Run one 2P or 4P Halite II match and parse official rankings + optional replay path."""
    w, h = dims
    with tempfile.TemporaryDirectory(prefix="hlt2_") as tmp:
        rdir = str(keep_replay_dir) if keep_replay_dir else tmp
        cmd = [str(HALITE_BIN), "-d", f"{w} {h}", "-s", str(seed), "-i", rdir]
        if not keep_replay_dir:
            cmd.append("-r")  # no replay file needed when not saving
        for b in bot_list:
            cmd.append(b["cmd"])

        t0 = time.time()
        try:
            proc = subprocess.run(cmd, capture_output=True, text=True, timeout=600)
            elapsed = time.time() - t0
            out = proc.stdout + "\n" + proc.stderr
        except subprocess.TimeoutExpired:
            return {"ok": False, "error": "match_timeout", "bots": [b["id"] for b in bot_list]}

        players = {}
        for m in RANK_RE.finditer(out):
            pid = int(m.group(1))
            players[pid] = {
                "bot_id": bot_list[pid]["id"],
                "bot_name": m.group(2).strip(),
                "rank": int(m.group(3)),
                "last_frame": int(m.group(4)),
                "ships_produced": int(m.group(5)),
                "damage": int(m.group(6)),
            }

        replay_path = None
        rm = REPLAY_RE.search(out)
        if rm and keep_replay_dir:
            replay_path = rm.group(1).strip()

        timed_out = []
        for line in out.splitlines():
            if "timed out" in line.lower() or "died" in line.lower() or "invalid" in line.lower():
                if "Player #" in line or "timeout" in line.lower():
                    timed_out.append(line.strip())

        if len(players) != len(bot_list):
            return {
                "ok": False,
                "error": f"parsed {len(players)}/{len(bot_list)} players",
                "bots": [b["id"] for b in bot_list],
                "tail": out[-500:],
            }

        ordered = [players[i] for i in range(len(bot_list))]
        return {
            "ok": True,
            "num_players": len(bot_list),
            "dims": [w, h],
            "seed": seed,
            "elapsed_s": round(elapsed, 2),
            "players": ordered,
            "replay_hlt": replay_path,
            "warnings": timed_out[:4],
        }


def convert_hlt_to_web_gz(hlt_path: Path, out_gz: Path, player_ids: list[str], player_labels: list[str]):
    """Decompress .hlt (zstd JSON) and write a trimmed, fast-loading .json.gz for the web canvas player."""
    dctx = zstandard.ZstdDecompressor()
    raw = dctx.decompress(hlt_path.read_bytes(), max_output_size=80 * 1024 * 1024)
    d = json.loads(raw)

    # Trim heavy unused fields (`moves`, `poi`, `constants`) to keep web replays tiny (~15-40 KB)
    compact = {
        "width": d["width"],
        "height": d["height"],
        "seed": d.get("seed"),
        "num_players": d["num_players"],
        "num_frames": len(d["frames"]),
        "player_ids": player_ids,
        "player_names": player_labels,
        "bot_names": d.get("player_names", player_labels),
        "planets": [
            {"id": p["id"], "x": round(p["x"], 2), "y": round(p["y"], 2), "r": round(p["r"], 2)}
            for p in d["planets"]
        ],
        "frames": [],
    }
    moves_list = d.get("moves", [])
    for fi, fr in enumerate(d["frames"]):
        # Planets state per frame: [id, owner (-1 if none), health, docked_count]
        p_state = []
        for pid_s, p in fr["planets"].items():
            p_state.append([
                int(pid_s),
                -1 if p["owner"] is None else int(p["owner"]),
                int(p["health"]),
                len(p.get("docked_ships", [])),
            ])
        # Ships per frame: [owner, id, x, y, hp, docking_status(0..3), vx, vy, planet_id(-1 if undocked)]
        dmap = {"undocked": 0, "docking": 1, "docked": 2, "undocking": 3}
        f_moves = moves_list[fi] if fi < len(moves_list) else None
        s_state = []
        for owner_s, sdict in fr["ships"].items():
            oi = int(owner_s)
            p_moves = f_moves.get(owner_s, [{}])[0] if isinstance(f_moves, dict) else {}
            for sid_s, sh in sdict.items():
                dock = sh.get("docking", {})
                ds = dmap.get(dock.get("status", "undocked"), 0)
                pid_dock = int(dock["planet_id"]) if ds != 0 and "planet_id" in dock and dock["planet_id"] is not None else -1
                vx = float(sh.get("vel_x", 0.0))
                vy = float(sh.get("vel_y", 0.0))
                mv = p_moves.get(sid_s) if isinstance(p_moves, dict) else None
                if mv and mv.get("type") == "thrust" and ds == 0:
                    import math
                    ang = math.radians(mv.get("angle", 0))
                    mag = float(mv.get("magnitude", 0))
                    vx = mag * math.cos(ang)
                    vy = mag * math.sin(ang)
                s_state.append([
                    oi,
                    int(sid_s),
                    round(sh["x"], 2),
                    round(sh["y"], 2),
                    int(sh["health"]),
                    ds,
                    round(vx, 2),
                    round(vy, 2),
                    pid_dock,
                ])
        # Events: keep explosions (ship vs planet) & attacks (laser lines)
        evs = []
        for ev in fr.get("events", []):
            et = ev.get("event")
            if et == "destroyed":
                ent = ev.get("entity", {})
                kind = "px" if ent.get("type") == "planet" else "sx"
                evs.append([kind, round(ev.get("x", 0), 1), round(ev.get("y", 0), 1), round(ev.get("radius", 1), 1), ent.get("owner", -1)])
            elif et == "attack":
                ent = ev.get("entity", {})
                tgts = [t.get("id") for t in ev.get("targets", []) if "id" in t]
                if tgts:
                    evs.append(["a", ent.get("owner", 0), ent.get("id", -1), tgts])
        compact["frames"].append({"p": p_state, "s": s_state, "e": evs})

    out_gz.parent.mkdir(parents=True, exist_ok=True)
    with gzip.open(out_gz, "wb", compresslevel=9) as f:
        f.write(json.dumps(compact, separators=(",", ":")).encode("utf-8"))
    return out_gz.stat().st_size


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--games-2p", type=int, default=6, help="2P matches per unordered pair")
    ap.add_argument("--games-4p", type=int, default=20, help="Total 4P matches (when >=4 bots)")
    ap.add_argument("--workers", type=int, default=max(2, min(8, (os.cpu_count() or 4) // 2)))
    ap.add_argument("--seed", type=int, default=20261219)
    ap.add_argument("--only", nargs="*", help="Optional subset of bot slugs")
    ap.add_argument("--export-replays", type=int, default=0, help="Max replays to export (0 = export ALL matches)")
    args = ap.parse_args()

    bots = discover_bots(args.only)
    if len(bots) < 2:
        print(f"Need at least 2 bots with executable run.sh in {BOTS_DIR}, found {len(bots)}")
        sys.exit(1)

    rng = random.Random(args.seed)
    env = trueskill.TrueSkill(draw_probability=0.01)
    ratings = {b["id"]: env.create_rating() for b in bots}
    stats = {
        b["id"]: {
            "id": b["id"],
            "bot_name": b["id"],
            "games": 0,
            "wins": 0,
            "games_2p": 0,
            "wins_2p": 0,
            "games_4p": 0,
            "wins_4p": 0,
            "rank_sum": 0,
            "ships_produced": 0,
            "damage": 0,
            "errors": 0,
        }
        for b in bots
    }

    schedule = []
    # 2P round-robin (swapping player 0/1 seats fairly)
    for i in range(len(bots)):
        for j in range(i + 1, len(bots)):
            for g in range(args.games_2p):
                pair = [bots[i], bots[j]] if g % 2 == 0 else [bots[j], bots[i]]
                dims = MAP_SIZES[rng.randrange(len(MAP_SIZES))]
                schedule.append((pair, dims, rng.randint(1, 2_000_000_000)))

    # 4P matches when >= 4 bots
    if len(bots) >= 4 and args.games_4p > 0:
        for _ in range(args.games_4p):
            quad = rng.sample(bots, 4)
            dims = MAP_SIZES[rng.randrange(len(MAP_SIZES))]
            schedule.append((quad, dims, rng.randint(1, 2_000_000_000)))

    rng.shuffle(schedule)
    print(f"Running {len(schedule)} Halite II matches across {len(bots)} bots ({args.workers} workers)...")
    t0 = time.time()

    replay_tmp = Path(tempfile.mkdtemp(prefix="hlt2_replays_"))
    matches_out = []
    # Save replays for all matches when export_replays == 0, else first N*3
    save_all = args.export_replays <= 0
    save_indices = set(range(len(schedule))) if save_all else set(range(min(len(schedule), max(args.export_replays * 3, 6))))

    with ThreadPoolExecutor(max_workers=args.workers) as ex:
        futs = {}
        for idx, (blist, dims, mseed) in enumerate(schedule):
            rdir = replay_tmp if idx in save_indices else None
            futs[ex.submit(run_match, blist, dims, mseed, rdir)] = idx

        done = 0
        for fut in as_completed(futs):
            res = fut.result()
            done += 1
            if not res["ok"]:
                print(f"  [WARN] Match failed: {res.get('error')} bots={res.get('bots')}")
                for bid in res.get("bots", []):
                    stats[bid]["errors"] += 1
                continue
            matches_out.append(res)
            # Update TrueSkill (ranks 0-indexed for trueskill.rate)
            groups = [(ratings[p["bot_id"]],) for p in res["players"]]
            ranks = [p["rank"] - 1 for p in res["players"]]
            new_groups = env.rate(groups, ranks=ranks)
            for p, ng in zip(res["players"], new_groups):
                bid = p["bot_id"]
                ratings[bid] = ng[0]
                st = stats[bid]
                st["bot_name"] = p["bot_name"]
                st["games"] += 1
                st["rank_sum"] += p["rank"]
                st["ships_produced"] += p["ships_produced"]
                st["damage"] += p["damage"]
                if p["rank"] == 1:
                    st["wins"] += 1
                if res["num_players"] == 2:
                    st["games_2p"] += 1
                    if p["rank"] == 1:
                        st["wins_2p"] += 1
                else:
                    st["games_4p"] += 1
                    if p["rank"] == 1:
                        st["wins_4p"] += 1
            if done % 10 == 0 or done == len(schedule):
                print(f"  completed {done}/{len(schedule)} matches ({time.time()-t0:.1f}s)", flush=True)

    # Build final leaderboard sorted by official Halite II TrueSkill conservative rating (mu - 3*sigma)
    leaderboard = []
    for bid, st in stats.items():
        r = ratings[bid]
        score = r.mu - 3.0 * r.sigma
        g = max(1, st["games"])
        leaderboard.append({
            "id": bid,
            "bot_name": st["bot_name"],
            "rank_score": round(score, 2),
            "mu": round(r.mu, 2),
            "sigma": round(r.sigma, 2),
            "games": st["games"],
            "wins": st["wins"],
            "win_rate": round(100.0 * st["wins"] / g, 1),
            "games_2p": st["games_2p"],
            "wins_2p": st["wins_2p"],
            "games_4p": st["games_4p"],
            "wins_4p": st["wins_4p"],
            "avg_rank": round(st["rank_sum"] / g, 2),
            "avg_ships": round(st["ships_produced"] / g, 1),
            "avg_damage": round(st["damage"] / g, 1),
            "errors": st["errors"],
        })
    leaderboard.sort(key=lambda x: -x["rank_score"])

    # Export replays (.json.gz) sorted by highest total damage (most exciting action first!)
    replay_candidates = [m for m in matches_out if m.get("replay_hlt") and os.path.exists(m["replay_hlt"])]
    replay_candidates.sort(key=lambda m: -sum(p["damage"] for p in m["players"]))
    if args.export_replays > 0:
        replay_candidates = replay_candidates[:args.export_replays]

    # Clean stale replays before writing current tournament replays
    WEB_REPLAY_DIR.mkdir(parents=True, exist_ok=True)
    for old_f in list(WEB_REPLAY_DIR.glob("*.json.gz")) + list(WEB_REPLAY_DIR.glob("*.json.gz.js")):
        old_f.unlink()
    old_bundle = WEB_REPLAY_DIR.parent / "replays.js"
    if old_bundle.exists():
        old_bundle.unlink()

    exported_replays = []
    import base64
    for idx, m in enumerate(replay_candidates):
        pids = [p["bot_id"] for p in m["players"]]
        plabels = [f"{p['bot_id']} ({p['bot_name']})" for p in m["players"]]
        slug = f"match_{idx + 1:03d}_{m['num_players']}p_{m['seed']}.json.gz"
        rel_file = f"assets/halite2/replays/{slug}"
        out_gz = WEB_REPLAY_DIR / slug
        sz = convert_hlt_to_web_gz(Path(m["replay_hlt"]), out_gz, pids, plabels)
        # Emit per-match lazy JS wrapper so index.html loads instantly over both file:// and https://
        b64 = base64.b64encode(out_gz.read_bytes()).decode("ascii")
        (WEB_REPLAY_DIR / f"{slug}.js").write_text(
            f"window.HALITE2_REPLAY_DATA=window.HALITE2_REPLAY_DATA||{{}};"
            f"window.HALITE2_REPLAY_DATA[{json.dumps(rel_file)}]={json.dumps(b64)};\n"
        )
        winner = min(m["players"], key=lambda p: p["rank"])
        max_frame = max(p["last_frame"] for p in m["players"])
        exported_replays.append({
            "id": f"m{idx + 1:03d}",
            "file": rel_file,
            "size_kb": round(sz / 1024, 1),
            "num_players": m["num_players"],
            "dims": m["dims"],
            "seed": m["seed"],
            "turns": max_frame,
            "winner": winner["bot_id"],
            "players": m["players"],
        })

    # Detect bot languages from run folder
    for row in leaderboard:
        bdir = BOTS_DIR / row["id"]
        if any(bdir.rglob("*.cpp")) or any(bdir.rglob("*.cc")):
            row["lang"] = "C++"
        elif any(bdir.rglob("*.rs")) or (bdir / "Cargo.toml").exists():
            row["lang"] = "Rust"
        elif any(bdir.rglob("*.js")) or any(bdir.rglob("*.ts")):
            row["lang"] = "JS"
        else:
            row["lang"] = "Python"

    # Clean up temp .hlt files
    import shutil
    shutil.rmtree(replay_tmp, ignore_errors=True)

    summary = {
        "updated_at": time.strftime("%Y-%m-%d %H:%M:%S"),
        "total_matches": len(matches_out),
        "leaderboard": leaderboard,
        "replays": exported_replays,
    }
    OUT_JSON.write_text(json.dumps(summary, indent=2))
    (WEB_REPLAY_DIR.parent / "data.js").write_text(
        "window.HALITE2_DATA = " + json.dumps(summary) + ";\n"
    )

    print("\n=== HALITE II STANDINGS (TrueSkill mu - 3*sigma) ===")
    for i, row in enumerate(leaderboard, 1):
        print(
            f"  #{i:2d}  {row['id']:28s}  score={row['rank_score']:6.2f} "
            f"(mu={row['mu']:5.2f} ±{row['sigma']:4.2f})  "
            f"W={row['wins']:3d}/{row['games']:3d} ({row['win_rate']:5.1f}%)  "
            f"avg_dmg={row['avg_damage']:6.0f}"
        )
    print(f"\nSaved standings to {OUT_JSON}")
    print(f"Exported {len(exported_replays)} web replays to {WEB_REPLAY_DIR}")


if __name__ == "__main__":
    main()
