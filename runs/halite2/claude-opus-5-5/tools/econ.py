#!/usr/bin/env python3
"""Economy benchmark: bot vs idle opponents; reports my ship count at given frames.
usage: econ.py [-n 12] [-p 2] botcmd [botcmd2 ...]"""
import argparse, json, os, random, subprocess, tempfile, shutil, statistics
from concurrent.futures import ThreadPoolExecutor

HALITE = "/home/andrew/.t3/projects/the-dragon-test/halite2/halite"
IDLE = "python3 /home/andrew/.t3/projects/the-dragon-test/runs/halite2/claude-opus-5-5/opponents/idle/bot.py"
SIZES = [(240, 160), (264, 176), (288, 192), (312, 208), (336, 224), (360, 240), (384, 256)]
FR = [30, 50, 70, 90]


def run(bot, size, seed, p):
    d = tempfile.mkdtemp(dir="/home/andrew/.t3/projects/the-dragon-test/runs/halite2/claude-opus-5-5/games")
    bots = [bot] + [IDLE] * (p - 1)
    r = subprocess.run([HALITE, "-q", "--no-compression", "-d", f"{size[0]} {size[1]}", "-s", str(seed), "-i", d] + bots,
                       capture_output=True, text=True, cwd=d)
    js = json.loads(r.stdout[r.stdout.index("{"):])
    rep = json.load(open(os.path.join(d, os.path.basename(js["replay"]))))
    shutil.rmtree(d)
    out = []
    for f in FR:
        fr = rep["frames"][min(f, len(rep["frames"]) - 1)]
        out.append(len(fr["ships"].get("0", {})))
    return out


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("-n", type=int, default=14)
    ap.add_argument("-p", type=int, default=2)
    ap.add_argument("bots", nargs="+")
    a = ap.parse_args()
    rng = random.Random(5)
    games = [(SIZES[i % len(SIZES)], rng.randint(1, 10**9)) for i in range(a.n)]
    with ThreadPoolExecutor(8) as ex:
        for b in a.bots:
            res = list(ex.map(lambda g: run(b, g[0], g[1], a.p), games))
            avg = [statistics.mean(r[k] for r in res) for k in range(len(FR))]
            print(b, " ".join(f"f{f}={v:.1f}" for f, v in zip(FR, avg)))


main()
