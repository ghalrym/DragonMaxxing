#!/usr/bin/env python3
"""
Parallel Halite II match evaluator for 2P and 4P testing across official tournament map sizes.
Strictly operates inside /home/andrew/.t3/projects/the-dragon-test/runs/halite2/gemini-4-carbon/.
"""
import argparse
import concurrent.futures
import json
import os
import random
import shutil
import subprocess
import sys
import tempfile
import time

HALITE_BIN = "/home/andrew/.t3/projects/the-dragon-test/halite2/halite"
RUN_ROOT = "/home/andrew/.t3/projects/the-dragon-test/runs/halite2/gemini-4-carbon"
WORK_ROOT = os.path.join(RUN_ROOT, "scratch", "work")

MAP_SIZES = [
    (240, 160),
    (264, 176),
    (288, 192),
    (312, 208),
    (336, 224),
    (360, 240),
    (384, 256),
]


def run_single_match(job):
    match_id, dims, seed, bot_cmds, seat_labels, save_replay_dir = job
    w, h = dims
    work_dir = os.path.join(WORK_ROOT, f"m_{os.getpid()}_{match_id}")
    os.makedirs(work_dir, exist_ok=True)
    try:
        cmd = [HALITE_BIN, "-d", f"{w} {h}", "-s", str(seed), "-q"]
        if save_replay_dir:
            cmd.extend(["-i", save_replay_dir])
        else:
            cmd.append("-r")
        cmd.extend(bot_cmds)
        t0 = time.perf_counter()
        proc = subprocess.run(
            cmd,
            cwd=work_dir,
            stdout=subprocess.PIPE,
            stderr=subprocess.PIPE,
            text=True,
            timeout=180,
        )
        elapsed = time.perf_counter() - t0
        if proc.returncode != 0:
            return {
                "ok": False,
                "error": f"returncode={proc.returncode} stderr={proc.stderr[:300]}",
                "seed": seed,
                "dims": dims,
                "seat_labels": seat_labels,
            }
        data = json.loads(proc.stdout)
        err_contents = {}
        for pid_s, lpath in data.get("error_logs", {}).items():
            full_lp = lpath if os.path.isabs(lpath) else os.path.join(work_dir, lpath)
            if os.path.exists(full_lp):
                try:
                    with open(full_lp, "r", errors="replace") as ef:
                        raw = ef.read()
                    parsed_err = json.loads(raw)
                    if isinstance(parsed_err, list) and parsed_err and parsed_err[0].get("Error"):
                        err_contents[pid_s] = json.dumps(parsed_err[0]["Error"])[:400]
                except Exception:
                    err_contents[pid_s] = raw[:400]
            else:
                err_contents[pid_s] = f"(missing {lpath})"
        return {
            "ok": True,
            "seed": seed,
            "dims": dims,
            "seat_labels": seat_labels,
            "stats": data.get("stats", {}),
            "error_logs": err_contents,
            "replay": data.get("replay", ""),
            "elapsed": elapsed,
        }
    except Exception as e:
        return {
            "ok": False,
            "error": str(e),
            "seed": seed,
            "dims": dims,
            "seat_labels": seat_labels,
        }
    finally:
        shutil.rmtree(work_dir, ignore_errors=True)


def main():
    parser = argparse.ArgumentParser()
    parser.add_argument("--cand", required=True, help="Candidate bot command")
    parser.add_argument("--opp", action="append", required=True, help="Opponent bot command(s)")
    parser.add_argument("--games-2p", type=int, default=20)
    parser.add_argument("--games-4p", type=int, default=20)
    parser.add_argument("--workers", type=int, default=16)
    parser.add_argument("--seed", type=int, default=1000)
    parser.add_argument("--replays", default="", help="Optional replay output dir")
    args = parser.parse_args()

    os.makedirs(WORK_ROOT, exist_ok=True)
    if args.replays:
        os.makedirs(args.replays, exist_ok=True)

    rng = random.Random(args.seed)
    jobs = []
    match_id = 0

    # Schedule 2P matches (paired seats for fairness: each seed/map played with cand as P0 and as P1)
    half_2p = max(0, args.games_2p // 2)
    for i in range(half_2p):
        dims = MAP_SIZES[i % len(MAP_SIZES)]
        opp_cmd = args.opp[i % len(args.opp)]
        opp_name = f"opp{i % len(args.opp)}"
        seed = args.seed + i * 17 + 1
        jobs.append((match_id, dims, seed, [args.cand, opp_cmd], ["cand", opp_name], args.replays))
        match_id += 1
        jobs.append((match_id, dims, seed, [opp_cmd, args.cand], [opp_name, "cand"], args.replays))
        match_id += 1

    # Schedule 4P matches (1 cand vs 3 opps, rotating cand seat 0..3; plus 2 cand vs 2 opps if desired)
    for i in range(args.games_4p):
        dims = MAP_SIZES[i % len(MAP_SIZES)]
        seed = args.seed + 5000 + i * 31
        seat = i % 4
        cmds = []
        labels = []
        opp_idx = 0
        for s in range(4):
            if s == seat:
                cmds.append(args.cand)
                labels.append("cand")
            else:
                oc = args.opp[(i + opp_idx) % len(args.opp)]
                cmds.append(oc)
                labels.append(f"opp{(i + opp_idx) % len(args.opp)}")
                opp_idx += 1
        jobs.append((match_id, dims, seed, cmds, labels, args.replays))
        match_id += 1

    t_start = time.perf_counter()
    results = []
    with concurrent.futures.ProcessPoolExecutor(max_workers=args.workers) as ex:
        for res in ex.map(run_single_match, jobs):
            results.append(res)

    wall = time.perf_counter() - t_start

    # Aggregate statistics
    w2, n2 = 0, 0
    ranks_4p = [0, 0, 0, 0]
    n4 = 0
    max_turn_ms = 0.0
    avg_turn_ms_list = []
    errors = []

    for r in results:
        if not r["ok"]:
            errors.append(r["error"])
            continue
        if r["error_logs"]:
            for pid_s, log_path in r["error_logs"].items():
                lbl = r["seat_labels"][int(pid_s)]
                errors.append(f"seed={r['seed']} dims={r['dims']} player={lbl} error_log={log_path}")
        n_players = len(r["seat_labels"])
        for pid_s, st in r["stats"].items():
            pid = int(pid_s)
            lbl = r["seat_labels"][pid]
            if lbl == "cand":
                max_turn_ms = max(max_turn_ms, st.get("max_frame_response_time", 0))
                avg_turn_ms_list.append(st.get("average_frame_response_time", 0.0))
                rk = st["rank"]
                if n_players == 2:
                    n2 += 1
                    if rk == 1:
                        w2 += 1
                elif n_players == 4:
                    n4 += 1
                    ranks_4p[rk - 1] += 1

    mean_turn_ms = sum(avg_turn_ms_list) / max(1, len(avg_turn_ms_list))
    print(f"Completed {len(results)} games in {wall:.1f}s | Errors/Timeouts: {len(errors)}")
    if n2 > 0:
        print(f"  2P Results: {w2}/{n2} wins ({100.0 * w2 / n2:.1f}%)")
    if n4 > 0:
        pts_4p = (3 * ranks_4p[0] + 2 * ranks_4p[1] + 1 * ranks_4p[2]) / (3.0 * n4)
        print(
            f"  4P Results: 1st={ranks_4p[0]}, 2nd={ranks_4p[1]}, 3rd={ranks_4p[2]}, 4th={ranks_4p[3]} / {n4} "
            f"(1st%: {100.0 * ranks_4p[0] / n4:.1f}%, Top2%: {100.0 * (ranks_4p[0] + ranks_4p[1]) / n4:.1f}%, NormScore: {100.0 * pts_4p:.1f}%)"
        )
    print(f"  Timing (cand): mean={mean_turn_ms:.2f}ms, max={max_turn_ms:.1f}ms (limit=2000ms)")
    for e in errors[:10]:
        print("  ERROR:", e)


if __name__ == "__main__":
    main()
