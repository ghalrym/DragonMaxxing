#!/usr/bin/env python3
"""
Final verification suite for Hyperion (run.sh):
1. Verifies 2P & 4P matches against official Starter Bots across 240x160 and 384x256 (with .hlt replays).
2. Verifies 2P & 4P Self-Play matches across 240x160 and 384x256 (with .hlt replays).
3. Verifies zero crashes, zero timeouts, zero stray files produced by run.sh, and clean .hlt replay files.
"""
import json
import os
import shutil
import subprocess
import sys

HALITE = "/home/andrew/.t3/projects/the-dragon-test/halite2/halite"
ROOT = "/home/andrew/.t3/projects/the-dragon-test/runs/halite2/gemini-4-carbon"
RUN_SH = os.path.join(ROOT, "run.sh")
PY_STARTER = "python3 /home/andrew/.t3/projects/the-dragon-test/halite2/kit/starter-kits/Python3/MyBot.py"
CPP_STARTER = os.path.join(ROOT, "scratch", "starter_cpp")
REPLAY_DIR = os.path.join(ROOT, "scratch", "final_replays")
CWD_TEST = os.path.join(ROOT, "scratch", "verify_cwd")


def run_case(label, dims, seed, bots, cand_seats):
    shutil.rmtree(CWD_TEST, ignore_errors=True)
    os.makedirs(CWD_TEST, exist_ok=True)
    cmd = [HALITE, "-d", dims, "-s", str(seed), "-q", "-i", REPLAY_DIR] + bots
    proc = subprocess.run(cmd, cwd=CWD_TEST, stdout=subprocess.PIPE, stderr=subprocess.PIPE, text=True, timeout=120)
    assert proc.returncode == 0, f"{label} failed: rc={proc.returncode} stderr={proc.stderr}"
    data = json.loads(proc.stdout)
    assert not data.get("error_logs"), f"{label} had error_logs: {data.get('error_logs')}"
    replay_path = data.get("replay", "")
    assert replay_path and os.path.exists(replay_path) and os.path.getsize(replay_path) > 100, (
        f"{label} missing/empty replay: {replay_path}"
    )

    # Check if purely self-play produced zero stray files in CWD_TEST
    if len(cand_seats) == len(bots):
        leftover = os.listdir(CWD_TEST)
        assert leftover == [], f"{label} created stray files in working directory: {leftover}"

    ranks = [data["stats"][str(s)]["rank"] for s in cand_seats]
    max_ms = max(data["stats"][str(s)]["max_frame_response_time"] for s in cand_seats)
    avg_ms = sum(data["stats"][str(s)]["average_frame_response_time"] for s in cand_seats) / len(cand_seats)
    ships = [data["stats"][str(s)]["total_ship_count"] for s in cand_seats]
    print(
        f"[PASS] {label:34s} | dims={dims:7s} | ranks={ranks} | produced={ships} "
        f"| avg={avg_ms:.2f}ms max={max_ms}ms | replay={os.path.basename(replay_path)} ({os.path.getsize(replay_path)} B)"
    )
    return data


def main():
    shutil.rmtree(REPLAY_DIR, ignore_errors=True)
    os.makedirs(REPLAY_DIR, exist_ok=True)

    # 1. Official Starter Bot Verification (2P & 4P across 240x160 and 384x256)
    cases = [
        ("2P Small vs Python Starter (P0)", "240 160", 101, [RUN_SH, PY_STARTER], [0]),
        ("2P Small vs Python Starter (P1)", "240 160", 102, [PY_STARTER, RUN_SH], [1]),
        ("2P Small vs C++ Starter", "240 160", 103, [RUN_SH, CPP_STARTER], [0]),
        ("2P Large vs Python Starter (P0)", "384 256", 201, [RUN_SH, PY_STARTER], [0]),
        ("2P Large vs C++ Starter (P1)", "384 256", 202, [CPP_STARTER, RUN_SH], [1]),
        ("4P Small vs Official Starters", "240 160", 301, [RUN_SH, PY_STARTER, CPP_STARTER, PY_STARTER], [0]),
        ("4P Large vs Official Starters", "384 256", 401, [PY_STARTER, CPP_STARTER, RUN_SH, CPP_STARTER], [2]),
        # 2. Self-Play Verification (2P & 4P across 240x160 and 384x256)
        ("2P Small Self-Play", "240 160", 501, [RUN_SH, RUN_SH], [0, 1]),
        ("2P Large Self-Play", "384 256", 601, [RUN_SH, RUN_SH], [0, 1]),
        ("4P Small Self-Play", "240 160", 701, [RUN_SH, RUN_SH, RUN_SH, RUN_SH], [0, 1, 2, 3]),
        ("4P Large Self-Play", "384 256", 801, [RUN_SH, RUN_SH, RUN_SH, RUN_SH], [0, 1, 2, 3]),
    ]

    for label, dims, seed, bots, cand_seats in cases:
        d = run_case(label, dims, seed, bots, cand_seats)
        if len(cand_seats) == 1:
            rk = d["stats"][str(cand_seats[0])]["rank"]
            assert rk == 1, f"Expected rank 1 in {label}, got {rk}"

    shutil.rmtree(CWD_TEST, ignore_errors=True)
    print("\nALL 11 OFFICIAL & SELF-PLAY VERIFICATION MATCHES PASSED CLEANLY!")


if __name__ == "__main__":
    main()
