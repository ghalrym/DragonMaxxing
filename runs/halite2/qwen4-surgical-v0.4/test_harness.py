#!/usr/bin/env python3
"""Test harness: run Dragon bot vs Settler baseline, measure win rate + timing."""
import subprocess
import sys
import os
import json
import time
import statistics

ENGINE = "/home/andrew/.t3/projects/the-dragon-test/halite2/halite"
KIT = "/home/andrew/.t3/projects/the-dragon-test/halite2/kit/starter-kits/Python3"
MYBOT = "/home/andrew/.t3/projects/the-dragon-test/runs/halite2/qwen4-surgical-v0.4/bot.py"
PY = sys.executable

def run_game(dim, seed, nplayers, bot_cmds, timeout=120):
    cmd = [ENGINE, "-d", dim, "-s", str(seed), "-n", str(nplayers), "-q"]
    cmd.extend(bot_cmds)
    t0 = time.time()
    try:
        proc = subprocess.run(cmd, capture_output=True, text=True, timeout=timeout)
        elapsed = time.time() - t0
        return proc, elapsed
    except subprocess.TimeoutExpired:
        return None, timeout

def parse_stats(stdout):
    # Engine -q prints JSON stats at end. Try to find JSON.
    try:
        # find last { ... } block
        start = stdout.rfind('{')
        if start == -1:
            return None
        # attempt to parse progressively
        data = json.loads(stdout[start:])
        return data
    except Exception:
        return None

def main():
    dim = sys.argv[1] if len(sys.argv) > 1 else "240 160"
    n = int(sys.argv[2]) if len(sys.argv) > 2 else 2
    num_games = int(sys.argv[3]) if len(sys.argv) > 3 else 10
    base_seed = int(sys.argv[4]) if len(sys.argv) > 4 else 1000

    wins = 0
    losses = 0
    ties = 0
    errors = 0
    max_frame = 0.0
    avg_frame = 0.0
    frame_samples = []
    for i in range(num_games):
        seed = base_seed + i
        # Player 0 = Dragon (me), Player 1 = Settler
        if n == 2:
            bot_cmds = [PY, MYBOT, PY, os.path.join(KIT, "MyBot.py")]
        else:
            bot_cmds = [PY, MYBOT, os.path.join(KIT, "MyBot.py"), os.path.join(KIT, "MyBot.py"), os.path.join(KIT, "MyBot.py")]
        proc, elapsed = run_game(dim, seed, n, bot_cmds)
        if proc is None:
            errors += 1
            print("TIMEOUT game", i)
            continue
        if proc.returncode != 0:
            errors += 1
            print("ERROR game", i, "rc=", proc.returncode, proc.stderr[:200])
            continue
        # Parse output for stats
        data = parse_stats(proc.stdout)
        if data is None:
            # try to find rank info
            print("game", i, "no stats parsed; stdout tail:", proc.stdout[-200:])
            continue
        # data structure unknown; print once
        if i == 0:
            print("SAMPLE STATS KEYS:", json.dumps(data, indent=2)[:1500])
        # Determine winner: look for rank or player stats
        # We'll parse based on structure discovered
        # For now just count
        # Assume data has 'players' list with 'rank'
        try:
            players = data.get('players', [])
            ranks = {p.get('id', p.get('tag')): p.get('rank') for p in players}
            my_rank = ranks.get(0)
            if my_rank == 1:
                wins += 1
            elif my_rank is None:
                pass
            else:
                losses += 1
        except Exception as e:
            print("parse err", e)
        # frame timing
        try:
            for p in data.get('players', []):
                mft = p.get('max_frame_response_time')
                aft = p.get('average_frame_response_time')
                if mft is not None:
                    max_frame = max(max_frame, mft)
                    frame_samples.append(aft if aft else 0)
        except Exception:
            pass

    print("\n=== RESULTS ===")
    print("dim=%s n=%d games=%d" % (dim, n, num_games))
    print("wins=%d losses=%d errors=%d" % (wins, losses, errors))
    if frame_samples:
        print("avg frame time (ms): %.3f  max: %.3f" % (statistics.mean(frame_samples), max_frame))

if __name__ == "__main__":
    main()