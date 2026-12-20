#!/usr/bin/env python3
"""Run local Halite II verification matches and print a compact summary."""

from __future__ import annotations

import json
import subprocess
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parent
ENGINE = Path("/home/andrew/.t3/projects/the-dragon-test/halite2/halite")
STARTER = (
    "bash -c 'cd /home/andrew/.t3/projects/the-dragon-test/halite2/kit/starter-kits/Python3 "
    "&& python3 MyBot.py'"
)
BOT = str(ROOT / "run.sh")
REPLAY_DIR = ROOT / "logs"


def run_match(label: str, dims: str, seed: int, commands: list[str]) -> dict:
    cmd = [
        str(ENGINE),
        "-d",
        dims,
        "-s",
        str(seed),
        "-q",
        "-i",
        str(REPLAY_DIR),
        *commands,
    ]
    proc = subprocess.run(cmd, check=False, capture_output=True, text=True)
    if proc.returncode != 0:
        raise RuntimeError(f"{label} failed: {proc.stderr or proc.stdout}")
    data = json.loads(proc.stdout)
    stats = data["stats"]
    errors = data.get("error_logs") or {}
    ranks = {pid: info["rank"] for pid, info in stats.items()}
    max_time = max(info["max_frame_response_time"] for info in stats.values())
    avg_time = max(info["average_frame_response_time"] for info in stats.values())
    winner = min(ranks, key=ranks.get)
    print(
        f"{label:28} seed={seed:<4} winner={winner} ranks={ranks} "
        f"max_ms={max_time} avg_ms={avg_time:.3f} errors={bool(errors)} "
        f"replay={Path(data['replay']).name}"
    )
    if errors:
        print("  ERRORS", errors)
    return data


def main() -> int:
    REPLAY_DIR.mkdir(parents=True, exist_ok=True)
    cases = [
        ("2P vs starter 240", "240 160", 7, [BOT, STARTER]),
        ("2P vs starter 240 b", "240 160", 21, [STARTER, BOT]),
        ("2P self 240", "240 160", 11, [BOT, BOT]),
        ("2P vs starter 384", "384 256", 7, [BOT, STARTER]),
        ("2P self 384", "384 256", 11, [BOT, BOT]),
        ("4P vs starters 240", "240 160", 13, [BOT, STARTER, STARTER, STARTER]),
        ("4P self 240", "240 160", 17, [BOT, BOT, BOT, BOT]),
        ("4P vs starters 384", "384 256", 13, [BOT, STARTER, STARTER, STARTER]),
        ("4P self 384", "384 256", 17, [BOT, BOT, BOT, BOT]),
    ]
    extra_seeds = [3, 19, 42, 99]
    for seed in extra_seeds:
        cases.append((f"2P vs starter extra", "240 160", seed, [BOT, STARTER]))
        cases.append((f"4P vs starters extra", "240 160", seed, [BOT, STARTER, STARTER, STARTER]))

    failures = 0
    wins_vs_starter_2p = 0
    games_vs_starter_2p = 0
    wins_vs_starter_4p = 0
    games_vs_starter_4p = 0

    for label, dims, seed, commands in cases:
        data = run_match(label, dims, seed, commands)
        if data.get("error_logs"):
            failures += 1
        stats = data["stats"]
        if "starter" in label or "vs starter" in label:
            # BOT is player 0 except the swapped 2P case.
            bot_id = "1" if commands[0] == STARTER else "0"
            if "2P" in label:
                games_vs_starter_2p += 1
                if stats[bot_id]["rank"] == 1:
                    wins_vs_starter_2p += 1
            if "4P" in label:
                games_vs_starter_4p += 1
                if stats[bot_id]["rank"] == 1:
                    wins_vs_starter_4p += 1
            if stats[bot_id]["rank"] != 1:
                failures += 1
                print("  LOSS vs starter")

    print(
        f"\n2P vs starter wins {wins_vs_starter_2p}/{games_vs_starter_2p}; "
        f"4P vs starter wins {wins_vs_starter_4p}/{games_vs_starter_4p}; "
        f"failures={failures}"
    )
    return 1 if failures else 0


if __name__ == "__main__":
    sys.exit(main())
