#!/usr/bin/env python3
"""Parallel local match runner for Halite II.

usage: match.py -n 40 -p 2 [-j 16] [--sizes small|large|all] [--keep] botA botB [botC ...]
Each bot spec is a command string (e.g. path to run.sh or a binary, optionally with env prefix).
In 2p games, two distinct bots are picked (round robin over pairs, both seat orders).
In 4p games, 4 bots are sampled (with repetition if fewer than 4 given).
"""
import argparse, itertools, json, os, random, subprocess, sys, tempfile, collections
from concurrent.futures import ThreadPoolExecutor

HALITE = "/home/andrew/.t3/projects/the-dragon-test/halite2/halite"
SIZES_ALL = [(240, 160), (264, 176), (288, 192), (312, 208), (336, 224), (360, 240), (384, 256)]


def run_game(bots, size, seed, outdir, keep, nocomp):
    d = tempfile.mkdtemp(dir=outdir)
    cmd = [HALITE, "-q", "-d", f"{size[0]} {size[1]}", "-s", str(seed), "-i", d]
    if nocomp:
        cmd.append("--no-compression")
    cmd += bots
    r = subprocess.run(cmd, capture_output=True, text=True, cwd=d)
    try:
        js = json.loads(r.stdout[r.stdout.index("{"):])
    except Exception:
        return {"error": r.stdout + r.stderr, "bots": bots, "seed": seed, "size": size}
    res = {"bots": bots, "seed": seed, "size": size, "stats": js["stats"],
           "errors": js.get("error_logs", {}), "replay": os.path.join(d, os.path.basename(js["replay"]))}
    if not keep and not res["errors"]:
        for f in os.listdir(d):
            os.remove(os.path.join(d, f))
        os.rmdir(d)
    return res


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("-n", type=int, default=20)
    ap.add_argument("-p", type=int, default=2)
    ap.add_argument("-j", type=int, default=16)
    ap.add_argument("--sizes", default="all")
    ap.add_argument("--keep", action="store_true")
    ap.add_argument("--nocomp", action="store_true")
    ap.add_argument("--seed", type=int, default=None)
    ap.add_argument("--out", default="/home/andrew/.t3/projects/the-dragon-test/runs/halite2/claude-opus-5-5/games")
    ap.add_argument("bots", nargs="+")
    a = ap.parse_args()
    rng = random.Random(a.seed)
    sizes = {"small": SIZES_ALL[:2], "large": SIZES_ALL[-2:], "all": SIZES_ALL}[a.sizes]
    os.makedirs(a.out, exist_ok=True)
    jobs = []
    nb = len(a.bots)
    for g in range(a.n):
        seed = rng.randint(1, 10**9)
        size = rng.choice(sizes)
        if a.p == 2:
            pairs = list(itertools.permutations(range(nb), 2))
            i, j = pairs[g % len(pairs)]
            idx = [i, j]
        else:
            if nb >= 4:
                idx = rng.sample(range(nb), 4)
            else:
                idx = [k % nb for k in range(4)]
                rng.shuffle(idx)
        jobs.append((idx, size, seed))
    wins = collections.Counter(); games = collections.Counter(); rank_sum = collections.Counter()
    maxt = collections.defaultdict(float); errs = []; envfail = 0
    with ThreadPoolExecutor(a.j) as ex:
        futs = [ex.submit(run_game, [a.bots[k] for k in idx], size, seed, a.out, a.keep, a.nocomp) for idx, size, seed in jobs]
        for (idx, size, seed), f in zip(jobs, futs):
            r = f.result()
            if r.get("errors") and any("pipe buffer" in open(os.path.join(os.path.dirname(r["replay"]), os.path.basename(f))).read() for f in r["errors"].values()):
                envfail += 1
                import shutil; shutil.rmtree(os.path.dirname(r["replay"]), ignore_errors=True)
                continue
            if "error" in r:
                errs.append(r); print("ENGINE ERROR", r["error"][:500]); continue
            line = []
            for pid, k in enumerate(idx):
                st = r["stats"][str(pid)]
                games[k] += 1
                rank_sum[k] += st["rank"]
                if st["rank"] == 1:
                    wins[k] += 1
                maxt[k] = max(maxt[k], st["max_frame_response_time"])
                line.append(f"b{k}:r{st['rank']}:s{st['total_ship_count']}")
            if r["errors"]:
                errs.append(r)
                print("BOT ERROR", r["errors"], r["replay"])
            print(f"{size} seed={seed} " + " ".join(line) + (f"  {r['replay']}" if a.keep else ""), flush=True)
    print("\n=== summary ===")
    for k, b in enumerate(a.bots):
        if games[k]:
            print(f"b{k} {b}: games={games[k]} wins={wins[k]} ({100*wins[k]/games[k]:.1f}%) avg_rank={rank_sum[k]/games[k]:.2f} max_ms={maxt[k]}")
    print("errors:", len(errs), "envfail(skipped):", envfail)


if __name__ == "__main__":
    main()
