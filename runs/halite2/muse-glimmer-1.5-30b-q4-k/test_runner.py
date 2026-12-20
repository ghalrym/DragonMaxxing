#!/usr/bin/env python3
"""Local test harness for GlimmerII. Runs games via the official engine and
parses the printed rankings. Usage: python3 test_runner.py [games]"""
import subprocess, re, sys, os, shutil

ROOT = os.path.dirname(os.path.abspath(__file__))
HALITE = "/home/andrew/.t3/projects/the-dragon-test/halite2/halite"
ME = os.path.join(ROOT, "run.sh")
SETTLER = "python3 /home/andrew/.t3/projects/the-dragon-test/halite2/kit/starter-kits/Python3/MyBot.py"

def run_game(dims, bots, seed=None, workdir=None):
    wd = workdir or os.path.join(ROOT, "test_out")
    os.makedirs(wd, exist_ok=True)
    for f in os.listdir(wd):
        if f.endswith((".hlt", ".log")):
            try: os.remove(os.path.join(wd, f))
            except OSError: pass
    cmd = [HALITE, "-d", dims] + bots
    if seed is not None:
        cmd = [HALITE, "-s", str(seed), "-d", dims] + bots
    r = subprocess.run(cmd, cwd=wd, capture_output=True, text=True, timeout=180)
    out = r.stdout + r.stderr
    ranks = {}
    for m in re.finditer(r"Player #(\d+), (\S+), came in rank #(\d+).*?producing (\d+) ships and dealing (\d+) damage", out):
        ranks[int(m.group(1))] = dict(name=m.group(2), rank=int(m.group(3)), ships=int(m.group(4)), dmg=int(m.group(5)))
    hlt = [f for f in os.listdir(wd) if f.endswith(".hlt")]
    killed = "was killed" in out or "timed out" in out.lower()
    return ranks, bool(hlt), killed, out

def main():
    n = int(sys.argv[1]) if len(sys.argv) > 1 else 4
    base_seed = 1000
    print(f"=== 2P 240x160 vs Settler x{n} ===")
    w = 0
    for i in range(n):
        ranks, has_hlt, killed, _ = run_game("240 160", [ME, SETTLER], seed=base_seed + i)
        ok = ranks.get(0, {}).get("rank") == 1
        w += ok
        print(f" seed {base_seed+i}: {ranks} hlt={has_hlt} killed={killed} {'WIN' if ok else 'LOSS'}")
    print(f"2P small win rate: {w}/{n}")
    print(f"=== 2P 384x256 vs Settler x{n} ===")
    w = 0
    for i in range(n):
        ranks, has_hlt, killed, _ = run_game("384 256", [ME, SETTLER], seed=2000 + i)
        ok = ranks.get(0, {}).get("rank") == 1
        w += ok
        print(f" seed {2000+i}: {ranks} hlt={has_hlt} killed={killed} {'WIN' if ok else 'LOSS'}")
    print(f"2P large win rate: {w}/{n}")
    print("=== 4P 240x160 Glimmer vs 3x Settler x2 ===")
    w = 0
    for i in range(2):
        ranks, has_hlt, killed, _ = run_game("240 160", [ME, SETTLER, SETTLER, SETTLER], seed=3000 + i)
        ok = ranks.get(0, {}).get("rank") == 1
        w += ok
        print(f" seed {3000+i}: {ranks} hlt={has_hlt} killed={killed} {'WIN' if ok else 'LOSS'}")
    print(f"4P win rate (player 0): {w}/2")
    print("=== 4P 384x256 Glimmer vs 3x Settler x1 ===")
    ranks, has_hlt, killed, _ = run_game("384 256", [ME, SETTLER, SETTLER, SETTLER], seed=4000)
    print(f" seed 4000: {ranks} hlt={has_hlt} killed={killed}")

if __name__ == "__main__":
    main()
