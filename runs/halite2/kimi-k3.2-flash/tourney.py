#!/usr/bin/env python3
import argparse
import concurrent.futures
import json
import math
import os
import random
import subprocess
import time

HALITE = "/home/andrew/.t3/projects/the-dragon-test/halite2/halite"
BASE = "/home/andrew/.t3/projects/the-dragon-test/runs/halite2/kimi-k3.2-flash"
STARTER_CPP = f"{BASE}/starter_build/starter_bot"
STARTER_PY = f"{BASE}/reference_py/run.sh"
VEGA = f"{BASE}/run.sh"


def norm_cdf(x):
    return 0.5 * (1.0 + math.erf(x / math.sqrt(2.0)))


def norm_pdf(x):
    return math.exp(-0.5 * x * x) / math.sqrt(2.0 * math.pi)


def norm_ppf(p):
    lo, hi = -10.0, 10.0
    for _ in range(55):
        mid = 0.5 * (lo + hi)
        if norm_cdf(mid) < p:
            lo = mid
        else:
            hi = mid
    return 0.5 * (lo + hi)


def ts_pair_win(mu_w, sig_w, mu_l, sig_l, beta=25.0 / 6.0, tau=25.0 / 300.0, draw_prob=0.10):
    sw2 = sig_w * sig_w + tau * tau
    sl2 = sig_l * sig_l + tau * tau
    c2 = sw2 + sl2 + 2.0 * beta * beta
    c = math.sqrt(c2)
    draw_margin = norm_ppf((draw_prob + 1.0) / 2.0) * math.sqrt(2.0) * beta
    t = (mu_w - mu_l) / c
    e = draw_margin / c
    denom = max(1e-12, norm_cdf(t - e))
    v = norm_pdf(t - e) / denom
    w = v * (v + t - e)
    mu_w2 = mu_w + (sw2 / c) * v
    mu_l2 = mu_l - (sl2 / c) * v
    sig_w2 = math.sqrt(max(1e-6, sw2 * (1.0 - (sw2 / c2) * w)))
    sig_l2 = math.sqrt(max(1e-6, sl2 * (1.0 - (sl2 / c2) * w)))
    return mu_w2, sig_w2, mu_l2, sig_l2


def run_one(task):
    cmd, dims, seed, keep_replay, owners = task
    cwd = os.path.join(BASE, "test_tmp", f"w{os.getpid()}_{random.randint(0, 999999)}")
    os.makedirs(cwd, exist_ok=True)
    repdir = os.path.join(BASE, "test_replays")
    os.makedirs(repdir, exist_ok=True)
    hcmd = [HALITE, "-d", dims, "-q"]
    if keep_replay:
        hcmd += ["-i", repdir, "--no-compression"]
    else:
        hcmd += ["-r"]
    if seed is not None:
        hcmd += ["-s", str(seed)]
    hcmd += cmd
    t0 = time.time()
    out = None
    try:
        p = subprocess.run(hcmd, cwd=cwd, capture_output=True, text=True, timeout=300)
        dur = time.time() - t0
        if p.returncode != 0:
            out = {"ok": False, "err": f"rc={p.returncode} stderr={p.stderr[-400:]} stdout={p.stdout[-600:]}", "task": task}
        else:
            out = {"ok": True, "res": json.loads(p.stdout), "task": task, "dur": dur}
    except Exception as e:
        out = {"ok": False, "err": str(e), "task": task}
    err_texts = []
    try:
        for f in os.listdir(cwd):
            if f.endswith(".log") and "IvanTheTerrible" not in f:
                try:
                    err_texts.append(open(os.path.join(cwd, f)).read()[:1000])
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
    if out is not None:
        out["err_texts"] = err_texts
    return out


def label_of(cmd_part):
    if cmd_part == VEGA:
        return "Vega"
    if cmd_part == STARTER_CPP:
        return "StarterCPP"
    if cmd_part == STARTER_PY:
        return "StarterPy"
    if cmd_part.endswith("run.sh"):
        return os.path.basename(os.path.dirname(cmd_part.rstrip("/"))) or cmd_part
    return os.path.basename(cmd_part)


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--mode", choices=["2p", "4p"], default="2p")
    ap.add_argument("--pool", default="", help="comma separated commands")
    ap.add_argument("--opponent", default="cpp")
    ap.add_argument("--dims", default="240 160")
    ap.add_argument("--n", type=int, default=24)
    ap.add_argument("--jobs", type=int, default=4)
    ap.add_argument("--keep-replays", action="store_true")
    ap.add_argument("--seed-base", type=int, default=None)
    args = ap.parse_args()

    if args.pool:
        pool = args.pool.split(",")
    else:
        opp = STARTER_CPP if args.opponent == "cpp" else STARTER_PY if args.opponent == "py" else VEGA
        pool = [VEGA, opp]

    tasks = []
    seat_owner = []  # parallel: list of pool index occupying each seat
    for i in range(args.n):
        seed = (args.seed_base + i) if args.seed_base is not None else None
        kr = args.keep_replays or (i < 2)
        if args.mode == "2p":
            if len(pool) == 1:
                cmd = [pool[0], pool[0]]
                owners = [0, 0]
            elif len(pool) == 2:
                if i % 2 == 0:
                    cmd = [pool[0], pool[1]]
                    owners = [0, 1]
                else:
                    cmd = [pool[1], pool[0]]
                    owners = [1, 0]
            else:
                idx_a = i % len(pool)
                idx_b = (i // len(pool) + i + 1) % len(pool)
                if idx_b == idx_a:
                    idx_b = (idx_a + 1) % len(pool)
                if (i // (2 * len(pool))) % 2 == 0:
                    cmd = [pool[idx_a], pool[idx_b]]
                    owners = [idx_a, idx_b]
                else:
                    cmd = [pool[idx_b], pool[idx_a]]
                    owners = [idx_b, idx_a]
        else:
            if len(pool) == 1:
                cmd = [pool[0]] * 4
                owners = [0, 0, 0, 0]
            elif len(pool) == 2:
                # 2 seats each, alternating configurations for fairness
                if i % 2 == 0:
                    owners = [0, 1, 0, 1]
                else:
                    owners = [1, 0, 1, 0]
                cmd = [pool[o] for o in owners]
            elif len(pool) >= 4:
                off = i % len(pool)
                cmd = []
                owners = []
                for s in range(4):
                    pi = (s + off) % len(pool)
                    cmd.append(pool[pi])
                    owners.append(pi)
            else:
                # 3 pool bots: rotate which two are doubled or include external filler handled by caller
                off = i % 3
                owners = [(s + off) % 3 for s in range(4)]
                cmd = [pool[o] for o in owners]
        tasks.append((cmd, args.dims, seed, kr, owners))

    # Per pool entry stats
    stats_agg = {pi: {"games": 0, "wins": 0, "rank_sum": 0.0, "pl": {1: 0, 2: 0, 3: 0, 4: 0},
                      "max_rt": 0.0, "sum_rt": 0.0, "n_rt": 0, "ships": []} for pi in range(len(pool))}
    ts = {}
    bot_errors = 0
    failed = 0
    kept_replays = []
    t0 = time.time()

    repdir_global = os.path.join(BASE, "test_replays")
    results = [None] * len(tasks)
    with concurrent.futures.ThreadPoolExecutor(max_workers=args.jobs) as ex:
        fut_map = {ex.submit(run_one, t): i for i, t in enumerate(tasks)}
        for fut in concurrent.futures.as_completed(fut_map):
            results[fut_map[fut]] = fut.result()

    # Retry games that hit env pipe buffer issues or engine errors, serially, to get clean ground truth
    retry_idx = []
    for i, r in enumerate(results):
        if r is None or not r.get("ok"):
            retry_idx.append(i)
        else:
            et = " ".join(r.get("err_texts", []))
            if r["res"].get("error_logs") or "pipe buffer" in et:
                retry_idx.append(i)
    env_retries = 0
    genuine_errors = 0
    for i in retry_idx:
        # retry serially once (or twice if pipe buffer persists)
        for attempt in range(3):
            r2 = run_one(tasks[i])
            if r2.get("ok") and not r2["res"].get("error_logs"):
                results[i] = r2
                env_retries += 1
                break
            results[i] = r2
        else:
            pass
        r_final = results[i]
        if r_final.get("ok") and r_final["res"].get("error_logs"):
            genuine_errors += 1
            msgs = []
            for et in r_final.get("err_texts", []):
                try:
                    arr = json.loads(et)
                    for e in arr:
                        m = e.get("Error", {}).get("Message")
                        if m: msgs.append(m[:200])
                except Exception:
                    msgs.append(et[:200])
            print(f"Persistent game error (idx {i}, dims {tasks[i][1]}): logs={r_final['res']['error_logs']} msgs={msgs[:4]}", flush=True)
        elif not r_final.get("ok"):
            failed += 1
            print(f"Failed game (idx {i}): {r_final.get('err', '')[:300]}", flush=True)

    for idx, r in enumerate(results):
        if r is None or not r.get("ok"):
            continue
        res = r["res"]
        if "pipe buffer" in " ".join(r.get("err_texts", [])):
            continue  # environment pipe limit artifact, exclude
        task = tasks[idx]
        owners = task[4]
        if res.get("replay"):
            rp = res["replay"]
            if not os.path.isabs(rp):
                rp2 = os.path.join(BASE, rp)
                rp3 = os.path.join(os.path.join(BASE, "test_replays"), os.path.basename(rp))
                rp = rp2 if os.path.exists(rp2) else rp3
            if os.path.exists(rp):
                kept_replays.append(rp)
        nplayers = len(st) if False else len(res["stats"])
        st = res["stats"]
        labels = []
        for s in range(nplayers):
            pi = owners[s] if owners and s < len(owners) else s
            lbl = label_of(pool[pi]) + (f"@{pi}" if pool.count(pool[pi]) > 1 else "")
            labels.append(lbl)
            a = stats_agg[pi]
            rk = st[str(s)]["rank"]
            a["games"] += 1
            if rk == 1:
                a["wins"] += 1
            a["rank_sum"] += rk
            a["pl"][rk] = a["pl"].get(rk, 0) + 1
            art = st[str(s)].get("average_frame_response_time", 0.0)
            mrt = st[str(s)].get("max_frame_response_time", 0.0)
            a["max_rt"] = max(a["max_rt"], mrt)
            a["sum_rt"] += art
            a["n_rt"] += 1
            a["ships"].append(st[str(s)].get("total_ship_count", 0))
        if len(set(labels)) == nplayers:
            base = {l: list(ts.get(l, [25.0, 25.0 / 3.0])) for l in labels}
            acc = {l: [0.0, 0.0] for l in labels}
            order = sorted(range(nplayers), key=lambda s: st[str(s)]["rank"])
            if nplayers == 2:
                a, b = order[0], order[1]
                la, lb = labels[a], labels[b]
                mw, sw, ml, sl = ts_pair_win(base[la][0], base[la][1], base[lb][0], base[lb][1])
                ts[la] = [mw, sw]
                ts[lb] = [ml, sl]
            else:
                for a_pos in range(nplayers):
                    for b_pos in range(a_pos + 1, nplayers):
                        a, b = order[a_pos], order[b_pos]
                        la, lb = labels[a], labels[b]
                        mw, sw, ml, sl = ts_pair_win(base[la][0], base[la][1], base[lb][0], base[lb][1])
                        sc = 2.0 / (nplayers - 1)
                        acc[la][0] += (mw - base[la][0]) * sc
                        acc[lb][0] += (ml - base[lb][0]) * sc
                        acc[la][1] += (sw * sw - base[la][1] ** 2) * sc
                        acc[lb][1] += (sl * sl - base[lb][1] ** 2) * sc
                for l in labels:
                    ts[l] = [base[l][0] + acc[l][0], math.sqrt(max(1.0, base[l][1] ** 2 + acc[l][1]))]
            for s in range(nplayers):
                pi = owners[s] if owners and s < len(owners) else s
                lbl = labels[s]
                if lbl in ts and "ts" not in stats_agg[pi]:
                    stats_agg[pi]["ts"] = ts[lbl]

    dt = time.time() - t0
    print(f"=== Results ({args.mode}, dims {args.dims}, {args.n} games, {dt:.1f}s, failed={failed}, retried_clean={env_retries}, persistent_errors={genuine_errors}) ===")
    for pi in range(len(pool)):
        a = stats_agg[pi]
        g = max(1, a["games"])
        lbl = label_of(pool[pi])
        ts_str = ""
        if "ts" in a:
            m, s = a["ts"]
            ts_str = f" | TrueSkill mu={m:.2f} sig={s:.2f} mu-3sig={m - 3*s:.2f}"
        avg_ships = sum(a["ships"]) / max(1, len(a["ships"]))
        print(f"{lbl}: games={a['games']} win%={100.0*a['wins']/g:.1f} mean_rank={a['rank_sum']/g:.3f} "
              f"placements={a['pl']} avg_rt={a['sum_rt']/max(1,a['n_rt']):.3f}ms max_rt={a['max_rt']:.1f}ms avg_ships={avg_ships:.1f}{ts_str}")
    print("Sample replays:", kept_replays[:4])


if __name__ == "__main__":
    # patch tasks to include owners as 5th element
    main()
