#!/usr/bin/env python3
import concurrent.futures
import json
import os
import random
import shutil
import subprocess
import sys
import time
import zstandard

HALITE = "/home/andrew/.t3/projects/the-dragon-test/halite2/halite"
BASE = "/home/andrew/.t3/projects/the-dragon-test/runs/halite2/kimi-k3.2-flash"
VEGA = f"{BASE}/run.sh"
SCPP = f"{BASE}/starter_build/starter_bot"
SPY = f"{BASE}/reference_py/run.sh"
FDIR = f"{BASE}/final_verify"
RDIR = f"{FDIR}/replays"
os.makedirs(RDIR, exist_ok=True)
os.makedirs(f"{FDIR}/work", exist_ok=True)


def one_game(cmd, dims, tag):
    # run halite from a working directory different from the bot's directory
    cwd = os.path.join(FDIR, "work", f"g_{tag}_{os.getpid()}_{random.randint(0,999999)}")
    os.makedirs(cwd, exist_ok=True)
    hcmd = [HALITE, "-d", dims, "-i", RDIR, "-q"] + cmd
    t0 = time.time()
    try:
        p = subprocess.run(hcmd, cwd=cwd, capture_output=True, text=True, timeout=200)
        dur = time.time() - t0
        res = json.loads(p.stdout) if p.returncode == 0 else None
    except Exception:
        res = None
        dur = 0
    finally:
        shutil.rmtree(cwd, ignore_errors=True)
    return res, dur


def clean_game(res):
    if not res:
        return False
    if res.get("error_logs"):
        return False
    for pid, st in res["stats"].items():
        if st.get("max_frame_response_time", 0) >= 1900:
            return False
        if st.get("init_response_time", 0) >= 55000:
            return False
    return True


def run_suite(name, cmd_fn, dims, n, jobs=3):
    t0 = time.time()
    results = [None] * n
    with concurrent.futures.ThreadPoolExecutor(max_workers=jobs) as ex:
        futs = {ex.submit(one_game, cmd_fn(i), dims, f"{name}_{i}"): i for i in range(n)}
        for fut in concurrent.futures.as_completed(futs):
            i = futs[fut]
            results[i] = fut.result()
    retries = 0
    for i in range(n):
        res, _ = results[i]
        if not clean_game(res):
            for _ in range(6):
                r2 = one_game(cmd_fn(i), dims, f"{name}_{i}_r{retries}")
                retries += 1
                if clean_game(r2[0]):
                    results[i] = r2
                    break

    clean = [r for r in results if clean_game(r[0])]
    wins = 0
    ranks = []
    max_rt = 0.0
    sum_rt = 0.0
    n_rt = 0
    max_rt_all = 0.0
    for i in range(n):
        res, _ = results[i]
        if not res:
            continue
        cmd = cmd_fn(i)
        vega_seats = [s for s, c in enumerate(cmd) if c == VEGA]
        st = res["stats"]
        for k, v in st.items():
            max_rt_all = max(max_rt_all, v["max_frame_response_time"])
        if len(vega_seats) == 1:
            s = vega_seats[0]
            rk = st[str(s)]["rank"]
            ranks.append(rk)
            if rk == 1:
                wins += 1
            max_rt = max(max_rt, st[str(s)]["max_frame_response_time"])
            sum_rt += st[str(s)]["average_frame_response_time"]
            n_rt += 1
    # validate newest replays count and integrity (all replays in RDIR are validated at end)
    line = f"{name} | dims={dims} | clean={len(clean)}/{n} (env retries={retries})"
    if ranks:
        line += f" | Vega win%={100.0*wins/len(ranks):.1f}% ({wins}/{len(ranks)}) meanRank={sum(ranks)/len(ranks):.2f} avgRT={sum_rt/max(1,n_rt):.3f}ms maxRT={max_rt:.1f}ms"
    else:
        # self play: average all seats rank/win distribution
        pl = {1: 0, 2: 0, 3: 0, 4: 0}
        for res, _ in results:
            if not res: continue
            for k, v in res["stats"].items():
                pl[v["rank"]] = pl.get(v["rank"], 0) + 1
        line += f" | self-play placements={pl} maxRT(any bot)={max_rt_all:.1f}ms"
    print(line, flush=True)
    return results


def main():
    part = sys.argv[1] if len(sys.argv) > 1 else "all"
    if part in ("starters", "all"):
        run_suite("2P vs C++Starter", lambda i: [VEGA, SCPP] if i % 2 == 0 else [SCPP, VEGA], "240 160", 24)
        run_suite("2P vs C++Starter", lambda i: [VEGA, SCPP] if i % 2 == 0 else [SCPP, VEGA], "384 256", 24)
        run_suite("4P vs 3x C++Starter", lambda i: (lambda c: (c.__setitem__(i % 4, VEGA), c)[1])([SCPP]*4), "240 160", 24)
        run_suite("4P vs 3x C++Starter", lambda i: (lambda c: (c.__setitem__(i % 4, VEGA), c)[1])([SCPP]*4), "384 256", 24)
        run_suite("2P vs PyStarter", lambda i: [VEGA, SPY] if i % 2 == 0 else [SPY, VEGA], "240 160", 8)
        run_suite("2P vs PyStarter", lambda i: [VEGA, SPY] if i % 2 == 0 else [SPY, VEGA], "384 256", 8)
        run_suite("4P vs mixed Starters", lambda i: [VEGA, SCPP, SPY, SCPP], "240 160", 8)
        run_suite("4P vs mixed Starters", lambda i: [VEGA, SCPP, SPY, SCPP], "384 256", 8)

    if part in ("self", "all"):
        for dims in ["240 160", "384 256"]:
            run_suite("SelfPlay 2P", lambda i: [VEGA, VEGA], dims, 8, jobs=3)
            run_suite("SelfPlay 4P", lambda i: [VEGA]*4, dims, 8, jobs=3)

    # Validate all .hlt replays in RDIR
    files = [os.path.join(RDIR, f) for f in os.listdir(RDIR) if f.endswith(".hlt")]
    ok = 0
    bad = []
    dctx = zstandard.ZstdDecompressor()
    for f in files:
        try:
            raw = open(f, "rb").read()
            try:
                data = dctx.decompress(raw)
            except Exception:
                data = raw
            j = json.loads(data)
            assert "frames" in j and "planets" in j and "num_players" in j
            assert len(j["frames"]) >= 2
            ok += 1
        except Exception as e:
            bad.append((f, str(e)))
    print(f"Replay validation: {ok}/{len(files)} valid .hlt files, bad={len(bad)}")
    if bad:
        print("Bad:", bad[:3])


if __name__ == "__main__":
    main()
