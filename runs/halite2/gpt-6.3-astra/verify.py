"""Run the official engine with its default timeouts. Retain and check every replay."""
import json
import os
import subprocess
from concurrent.futures import ThreadPoolExecutor
from pathlib import Path

BASE = Path(__file__).resolve().parent
ENGINE = BASE.parents[2] / "halite2/halite"
STARTER = f"python3 {ENGINE.parent}/kit/starter-kits/Python3/MyBot.py"
BOT = str(BASE / "run.sh")
OUT = BASE / "results"


def match(job):
    kind, players, width, seed = job
    height = width * 2 // 3
    folder = OUT / f"{kind}-{players}-{width}-{seed}"
    folder.mkdir(parents=True, exist_ok=True)
    bots = [BOT if kind == "self" or i == seed % players else STARTER for i in range(players)]
    args = [ENGINE, "-q", "--no-compression", "-s", str(seed), "-d", f"{width} {height}", *bots]
    result = json.loads(subprocess.check_output(args, cwd=folder, timeout=120))
    (folder / "result.json").write_text(json.dumps(result, indent=2))
    assert not result["error_logs"], folder
    game = json.loads((folder / result["replay"]).read_bytes())
    assert (game["width"], game["height"], game["num_players"], game["seed"]) == (width, height, players, seed)
    assert len(game["frames"]) == game["num_frames"] == len(game["moves"]) + 1
    assert len(game["moves"]) > 0 and game["stats"] == result["stats"]
    assert sorted(s["rank"] for s in game["stats"].values()) == list(range(1, players + 1))
    assert game["player_names"] == ["Kestrel" if bot == BOT else "Settler" for bot in bots]
    ours = [game["stats"][str(i)] for i, bot in enumerate(bots) if bot == BOT]
    assert all(s["max_frame_response_time"] < 2000 and s["init_response_time"] < 60000 for s in ours)
    print(folder.name, len(game["moves"]), [s["rank"] for s in ours], flush=True)
    return ours


def main():
    os.environ["PYTHONDONTWRITEBYTECODE"] = "1"
    jobs = [(kind, n, w, 2000 + t) for kind, count in [("starter", 12), ("self", 4)]
            for n in (2, 4) for w in (240, 384) for t in range(count)]
    with ThreadPoolExecutor(4) as pool:
        results = list(pool.map(match, jobs))
    summary = []
    for kind, n, w in dict.fromkeys(job[:3] for job in jobs):
        games = [g for j, g in zip(jobs, results) if j[:3] == (kind, n, w)]
        bots = [s for g in games for s in g]
        turns = sum(s["last_frame_alive"] + 1 for s in bots)
        elapsed = sum(s["average_frame_response_time"] * (s["last_frame_alive"] + 1) for s in bots)
        summary.append(dict(mode=kind, players=n, width=w, games=len(games),
                            wins=sum(g[0]["rank"] == 1 for g in games) if kind == "starter" else None,
                            mean_ms=round(elapsed / turns, 4),
                            max_ms=max(s["max_frame_response_time"] for s in bots),
                            max_init_ms=max(s["init_response_time"] for s in bots)))
    (OUT / "summary.json").write_text(json.dumps(summary, indent=2) + "\n")
    print(json.dumps(summary, indent=2))


if __name__ == "__main__":
    main()
