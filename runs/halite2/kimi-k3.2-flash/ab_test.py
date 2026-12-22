#!/usr/bin/env python3
"""Compare two Halite II bot run.sh scripts head-to-head on identical seed sets.
Usage: ab_test.py BOT_A/run.sh BOT_B/run.sh [n2p] [n4p] [jobs]
"""
import concurrent.futures
import json
import os
import random
import subprocess
import sys
import time

HALITE = "/home/andrew/.t3/projects/the-dragon-test/halite2/halite"
BASE = "/home/andrew/.t3/projects/the-dragon-test/runs/halite2/kimi-k3.2-flash"


def run_game(cmd, dims, seed, save_dir=None):
    cwd = os.path.join(BASE, "test_tmp", f"ab{os.getpid()}_{random.randint(0, 99999999)}")
    os.makedirs(cwd, exist_ok=True)
    hcmd = [HALITE, "-d", dims, "-q"]
    if save_dir:
        os.makedirs(save_dir, exist_ok=True)
        hcmd += ["-i", save_dir, "--no-compression"]
    else:
        hcmd += ["-r"]
    if seed is not None:
        hcmd += ["-s", str(seed)]
    hcmd += cmd
    try:
        p = subprocess.run(hcmd, cwd=cwd, capture_output=True, text=True, timeout=240)
        if p.returncode != 0:
            res = None
        else:
            res = json.loads(p.stdout)
    except Exception as e:
        res = None
    err_texts = []
    try:
        for f in os.listdir(cwd):
            if f.endswith(".log") and "IvanTheTerrible" not in f:
                try:
                    err_texts.append(open(os.path.join(cwd, f)).read()[:1500])
                except Exception:
                    pass
    except Exception:
        pass
    try:
        for f in os.listdir(cwd):
            os.remove(os.path.join(cwd, f))
        os.rmdir(cwd)
    except Exception:
        pass
    return res, err_texts


def clean_game(res, err_texts):
    if not res:
        return False
    if "pipe buffer" in " ".join(err_texts):
        return False
    return True


def run_setting(mode, cmdA, cmdB, dims, n, jobs, seed_base):
    tasks = []
    for i in range(n):
        seed = seed_base + i
        if mode == "2p":
            if i % 2 == 0:
                cmd = [cmdA, cmdB]
            else:
                cmd = [cmdB, cmdA]
        else:
            if i % 2 == 0:
                cmd = [cmdA, cmdB, cmdA, cmdB]
            else:
                cmd = [cmdB, cmdA, cmdB, cmdA]
        tasks.append((cmd, dims, seed))

    results = [None] * n
    with concurrent.futures.ThreadPoolExecutor(max_workers=jobs) as ex:
        futs = {ex.submit(run_game, t[0], t[1], t[2]): i for i, t in enumerate(tasks)}
        for f in concurrent.futures.as_completed(futs):
            i = futs[f]
            results[i] = f.result()

    # retry tainted games serially up to 3 times
    for i in range(n):
        res, ets = results[i]
        if not clean_game(res, ets) or (res and res.get("error_logs")):
            for _ in range(4):
                res2, ets2 = run_game(tasks[i][0], tasks[i][1], tasks[i][2])
                if clean_game(res2, ets2):
                    results[i] = (res2, ets2)
                    break
            else:
                results[i] = (res2, ets2)

    a_first = 0
    valid = 0
    rank_a = []
    rank_b = []
    rt_a_max = 0.0
    rt_a_sum = 0.0
    rt_a_n = 0
    err_a = 0
    err_b = 0
    ships_a = 0.0
    ships_b = 0.0
    turns_sum = 0.0
    for i in range(n):
        res, ets = results[i]
        if not clean_game(res, ets):
            continue
        valid += 1
        st = res["stats"]
        # seat positions of A
        if i % 2 == 0:
            seats_a = [0] if mode == "2p" else [0, 2]
        else:
            seats_a = [1] if mode == "2p" else [1, 3]
        if mode == "2p":
            sa = seats_a[0]
            sb = 1 - sa
            ra, rb = st[str(sa)]["rank"], st[str(sb)]["rank"]
            if ra < rb:
                a_first += 1
            rank_a.append(ra)
            rank_b.append(rb)
            rt_a_max = max(rt_a_max, st[str(sa)]["max_frame_response_time"])
            rt_a_sum += st[str(sa)]["average_frame_response_time"]
            rt_a_n += 1
            ships_a += st[str(sa)].get("total_ship_count", 0)
            ships_b += st[str(sb)].get("total_ship_count", 0)
        else:
            ra = sum(st[str(s)]["rank"] for s in seats_a) / 2.0
            sb_seats = [s for s in range(4) if s not in seats_a]
            rb = sum(st[str(s)]["rank"] for s in sb_seats) / 2.0
            # first place overall owner
            win_seat = min(range(4), key=lambda s: st[str(s)]["rank"])
            if win_seat in seats_a:
                a_first += 1
            rank_a.append(ra)
            rank_b.append(rb)
            for s in seats_a:
                rt_a_max = max(rt_a_max, st[str(s)]["max_frame_response_time"])
                rt_a_sum += st[str(s)]["average_frame_response_time"]
                rt_a_n += 1
            ships_a += sum(st[str(s)].get("total_ship_count", 0) for s in seats_a) / 2.0
            ships_b += sum(st[str(s)].get("total_ship_count", 0) for s in sb_seats) / 2.0
        # check errors attributable to A seats
        elogs = res.get("error_logs", {})
        for k in elogs:
            try:
                kk = int(k)
            except Exception:
                kk = -1
            if kk in seats_a:
                err_a += 1
            else:
                err_b += 1
        turns_sum += st[list(st.keys())[0]].get("last_frame_alive", 0)

    tag = os.path.basename(os.path.dirname(cmdA.rstrip("/"))) or cmdA
    tgb = os.path.basename(os.path.dirname(cmdB.rstrip("/"))) or cmdB
    if mode == "2p":
        print(f"[2P {dims}] {tag} win%={100.0*a_first/max(1,valid):.1f}% ({a_first}/{valid}) meanRanks A={sum(rank_a)/max(1,len(rank_a)):.3f} B={sum(rank_b)/max(1,len(rank_b)):.3f} | A avgRT={rt_a_sum/max(1,rt_a_n):.2f}ms maxRT={rt_a_max:.0f}ms shipsA={ships_a/max(1,valid):.1f} shipsB={ships_b/max(1,valid):.1f} turns={turns_sum/max(1,valid):.0f} errsA={err_a} errsB={err_b}", flush=True)
    else:
        print(f"[4P {dims}] {tag} 1st-place share={100.0*a_first/max(1,valid):.1f}% ({a_first}/{valid}, fair=50%) meanRanks A={sum(rank_a)/max(1,len(rank_a)):.3f} B={sum(rank_b)/max(1,len(rank_b)):.3f} | A avgRT={rt_a_sum/max(1,rt_a_n):.2f}ms maxRT={rt_a_max:.0f}ms shipsA={ships_a/max(1,valid):.1f} shipsB={ships_b/max(1,valid):.1f} turns={turns_sum/max(1,valid):.0f} errsA={err_a} errsB={err_b}", flush=True)


def main():
    cmdA, cmdB = sys.argv[1], sys.argv[2]
    n2 = int(sys.argv[3]) if len(sys.argv) > 3 else 40
    n4 = int(sys.argv[4]) if len(sys.argv) > 4 else 40
    jobs = int(sys.argv[5]) if len(sys.argv) > 5 else 8
    run_setting("2p", cmdA, cmdB, "240 160", n2, jobs, 10000)
    run_setting("2p", cmdA, cmdB, "384 256", n2, jobs, 20000)
    run_setting("4p", cmdA, cmdB, "240 160", n4, jobs, 30000)
    run_setting("4p", cmdA, cmdB, "384 256", n4, jobs, 40000)


if __name__ == "__main__":
    main()
