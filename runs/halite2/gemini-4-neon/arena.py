#!/usr/bin/env python3
"""
Local Halite II benchmarking, A/B testing, and replay telemetry analyzer for Hyperion.
"""
import argparse
import compression.zstd as zstd
import concurrent.futures
import json
import os
import subprocess
import sys
import tempfile
import math
from collections import defaultdict

HALITE_BIN = "/home/andrew/.t3/projects/the-dragon-test/halite2/halite"
MAP_SIZES = [(240, 160), (288, 192), (336, 224), (384, 256)]


def analyze_replay(replay_path, focus_pid=0):
    data = json.loads(zstd.decompress(open(replay_path, "rb").read()))
    frames = data["frames"]
    stats = {
        "frames": len(frames),
        "friendly_ship_collisions": 0,
        "planet_collisions": 0,
        "enemy_ship_collisions": 0,
        "oob_deaths": 0,
        "first_dock_turn": None,
        "ships_t30": 0,
        "ships_t60": 0,
        "ships_t100": 0,
        "docked_t30": 0,
        "docked_t60": 0,
        "damage_dealt": 0,
        "damage_taken": 0,
    }
    pid_str = str(focus_pid)

    pl_static = {str(p["id"]): p for p in data["planets"]}
    W, H = data["width"], data["height"]

    for t, frame in enumerate(frames):
        my_ships = frame["ships"].get(pid_str, {})
        if t == 30:
            stats["ships_t30"] = len(my_ships)
            stats["docked_t30"] = sum(1 for s in my_ships.values() if s["docking"]["status"] != "undocked")
        elif t == 60:
            stats["ships_t60"] = len(my_ships)
            stats["docked_t60"] = sum(1 for s in my_ships.values() if s["docking"]["status"] != "undocked")
        elif t == 100:
            stats["ships_t100"] = len(my_ships)

        if stats["first_dock_turn"] is None:
            for s in my_ships.values():
                if s["docking"]["status"] != "undocked":
                    stats["first_dock_turn"] = t
                    break

        evs = frame.get("events", [])
        dests = [ev for ev in evs if ev.get("event") == "destroyed" and ev.get("entity", {}).get("type") == "ship"]
        alive_pl = [pl_static[pid] for pid in frame["planets"].keys() if pid in pl_static]

        for i, d in enumerate(dests):
            own = d["entity"]["owner"]
            if own != focus_pid:
                continue
            x, y, tm = d["x"], d["y"], d["time"]
            if x <= 0.51 or y <= 0.51 or x >= W - 0.51 or y >= H - 0.51:
                stats["oob_deaths"] += 1
                continue
            if any(math.hypot(x - p["x"], y - p["y"]) <= p["r"] + 0.55 for p in alive_pl):
                stats["planet_collisions"] += 1
                continue
            hit_fr = False
            hit_en = False
            for j, d2 in enumerate(dests):
                if i == j:
                    continue
                if abs(d2["time"] - tm) < 0.002 and math.hypot(x - d2["x"], y - d2["y"]) <= 1.05:
                    if d2["entity"]["owner"] == own:
                        hit_fr = True
                    else:
                        hit_en = True
            if hit_fr:
                stats["friendly_ship_collisions"] += 1
            elif hit_en:
                stats["enemy_ship_collisions"] += 1

        for ev in evs:
            if ev.get("event") == "attack":
                ent = ev.get("entity", {})
                tgts = ev.get("targets", [])
                if not tgts:
                    continue
                dmg_each = 64.0 / len(tgts)
                if ent.get("owner") == focus_pid:
                    stats["damage_dealt"] += 64.0
                else:
                    for tgt in tgts:
                        if tgt.get("owner") == focus_pid:
                            stats["damage_taken"] += dmg_each
    return stats


def run_single_match(args):
    bots, width, height, seed, analyze_pid, keep_replay = args
    with tempfile.TemporaryDirectory() as td:
        cmd = [HALITE_BIN, "-q", "-d", f"{width} {height}", "-s", str(seed)] + list(bots)
        res = subprocess.run(cmd, cwd=td, capture_output=True, text=True)
        if res.returncode != 0:
            return {"error": f"halite rc={res.returncode}: {res.stderr}"}
        try:
            out = json.loads(res.stdout)
        except Exception as e:
            return {"error": f"bad json: {e}\n{res.stdout[:300]}"}
        err_logs = out.get("error_logs", {})
        replay_rel = out.get("replay", "")
        replay_path = os.path.join(td, replay_rel) if replay_rel else ""
        tel = None
        if analyze_pid is not None and replay_path and os.path.exists(replay_path):
            tel = analyze_replay(replay_path, focus_pid=analyze_pid)
        return {
            "width": width,
            "height": height,
            "seed": seed,
            "stats": out["stats"],
            "error_logs": err_logs,
            "telemetry": tel,
        }


def run_ab_2p(bot_a, bot_b, seeds, workers=8, telemetry=False):
    tasks = []
    # Run each seed twice with swapped seats!
    for i, seed in enumerate(seeds):
        w, h = MAP_SIZES[i % len(MAP_SIZES)]
        tasks.append(([bot_a, bot_b], w, h, seed, 0 if telemetry else None, False))
        tasks.append(([bot_b, bot_a], w, h, seed, 1 if telemetry else None, False))

    a_wins = 0
    b_wins = 0
    errors = 0
    max_t_a = 0
    avg_t_a = []
    tel_agg = defaultdict(list)

    with concurrent.futures.ThreadPoolExecutor(max_workers=workers) as ex:
        results = list(ex.map(run_single_match, tasks))

    for idx, r in enumerate(results):
        if "error" in r:
            errors += 1
            print("ERROR:", r["error"])
            continue
        if r["error_logs"]:
            errors += 1
            print("BOT ERROR LOGS:", r["error_logs"])
        a_seat = 0 if (idx % 2 == 0) else 1
        b_seat = 1 - a_seat
        ra = r["stats"][str(a_seat)]
        rb = r["stats"][str(b_seat)]
        if ra["rank"] == 1:
            a_wins += 1
        elif rb["rank"] == 1:
            b_wins += 1
        max_t_a = max(max_t_a, ra["max_frame_response_time"])
        avg_t_a.append(ra["average_frame_response_time"])
        if r["telemetry"]:
            for k, v in r["telemetry"].items():
                if v is not None:
                    tel_agg[k].append(v)

    total = a_wins + b_wins
    print(f"=== 2P A/B ({total} games across {len(seeds)} seeds x 2 seats) ===")
    print(f"Bot A wins: {a_wins}/{total} ({100.0*a_wins/max(1,total):.1f}%) | Bot B wins: {b_wins}/{total} | Errors: {errors}")
    print(f"Bot A timing: avg={sum(avg_t_a)/max(1,len(avg_t_a)):.2f}ms, max={max_t_a}ms")
    if tel_agg:
        print("Bot A Telemetry:")
        for k in ["friendly_ship_collisions", "planet_collisions", "enemy_ship_collisions",
                  "oob_deaths", "first_dock_turn", "ships_t30", "ships_t60", "ships_t100",
                  "damage_dealt", "damage_taken", "frames"]:
            vals = tel_agg.get(k, [])
            if vals:
                print(f"  {k:26s}: mean={sum(vals)/len(vals):.2f}, total={sum(vals):.0f}, max={max(vals):.1f}")
    return a_wins, b_wins, errors


def run_ab_4p(bot_a, bot_b, seeds, mode="2v2", workers=8, telemetry=False):
    """
    mode='1v3': 1 copy of A vs 3 copies of B (rotated seats)
    mode='2v2': 2 copies of A vs 2 copies of B (rotated seats)
    """
    tasks = []
    seat_maps = []
    for i, seed in enumerate(seeds):
        w, h = MAP_SIZES[i % len(MAP_SIZES)]
        if mode == "1v3":
            a_seat = i % 4
            bots = [bot_b] * 4
            bots[a_seat] = bot_a
            a_seats = [a_seat]
        else:
            if i % 2 == 0:
                bots = [bot_a, bot_b, bot_a, bot_b]
                a_seats = [0, 2]
            else:
                bots = [bot_b, bot_a, bot_b, bot_a]
                a_seats = [1, 3]
        tasks.append((bots, w, h, seed, a_seats[0] if telemetry else None, False))
        seat_maps.append(a_seats)

    a_ranks = []
    b_ranks = []
    a_first = 0
    errors = 0
    max_t_a = 0
    avg_t_a = []
    tel_agg = defaultdict(list)

    with concurrent.futures.ThreadPoolExecutor(max_workers=workers) as ex:
        results = list(ex.map(run_single_match, tasks))

    for r, a_seats in zip(results, seat_maps):
        if "error" in r:
            errors += 1
            print("ERROR:", r["error"])
            continue
        if r["error_logs"]:
            errors += 1
            print("BOT ERROR LOGS:", r["error_logs"])
        for seat in range(4):
            rs = r["stats"][str(seat)]
            if seat in a_seats:
                a_ranks.append(rs["rank"])
                if rs["rank"] == 1:
                    a_first += 1
                max_t_a = max(max_t_a, rs["max_frame_response_time"])
                avg_t_a.append(rs["average_frame_response_time"])
            else:
                b_ranks.append(rs["rank"])
        if r["telemetry"]:
            for k, v in r["telemetry"].items():
                if v is not None:
                    tel_agg[k].append(v)

    n_games = len(results) - errors
    print(f"=== 4P {mode} ({n_games} games) ===")
    print(f"Bot A 1st-place: {a_first}/{n_games} ({100.0*a_first/max(1,n_games):.1f}%) | "
          f"Avg Rank A={sum(a_ranks)/max(1,len(a_ranks)):.2f} vs B={sum(b_ranks)/max(1,len(b_ranks)):.2f} | Errors: {errors}")
    print(f"Bot A rank dist: 1st={a_ranks.count(1)}, 2nd={a_ranks.count(2)}, 3rd={a_ranks.count(3)}, 4th={a_ranks.count(4)}")
    print(f"Bot A timing: avg={sum(avg_t_a)/max(1,len(avg_t_a)):.2f}ms, max={max_t_a}ms")
    if tel_agg:
        print("Bot A Telemetry:")
        for k in ["friendly_ship_collisions", "planet_collisions", "enemy_ship_collisions",
                  "oob_deaths", "first_dock_turn", "ships_t30", "ships_t60", "ships_t100",
                  "damage_dealt", "damage_taken", "frames"]:
            vals = tel_agg.get(k, [])
            if vals:
                print(f"  {k:26s}: mean={sum(vals)/len(vals):.2f}, total={sum(vals):.0f}, max={max(vals):.1f}")


if __name__ == "__main__":
    ap = argparse.ArgumentParser()
    ap.add_argument("mode", choices=["2p", "4p-1v3", "4p-2v2"])
    ap.add_argument("bot_a")
    ap.add_argument("bot_b")
    ap.add_argument("--n", type=int, default=16)
    ap.add_argument("--seed-base", type=int, default=1000)
    ap.add_argument("--workers", type=int, default=8)
    ap.add_argument("--telemetry", action="store_true")
    args = ap.parse_args()

    bot_a = os.path.abspath(args.bot_a)
    bot_b = os.path.abspath(args.bot_b)
    seeds = [args.seed_base + i * 17 for i in range(args.n)]
    if args.mode == "2p":
        run_ab_2p(bot_a, bot_b, seeds, workers=args.workers, telemetry=args.telemetry)
    elif args.mode == "4p-1v3":
        run_ab_4p(bot_a, bot_b, seeds, mode="1v3", workers=args.workers, telemetry=args.telemetry)
    else:
        run_ab_4p(bot_a, bot_b, seeds, mode="2v2", workers=args.workers, telemetry=args.telemetry)
