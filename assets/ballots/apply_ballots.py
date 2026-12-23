#!/usr/bin/env python3
"""Average all judge ballots in assets/ballots/*.json and update benchmark-data.js + index.html."""
import glob
import json
import os
import re
from collections import defaultdict

ROOT = os.path.dirname(os.path.dirname(os.path.dirname(os.path.abspath(__file__))))
BALLOTS_DIR = os.path.join(ROOT, "assets", "ballots")
BENCHMARK_JS = os.path.join(ROOT, "assets", "benchmark-data.js")
INDEX_HTML = os.path.join(ROOT, "index.html")


def fmt_score(val: float) -> str:
    r = round(val, 2)
    if abs(r - round(r)) < 1e-9:
        return str(int(round(r)))
    return f"{r:.2f}".rstrip("0").rstrip(".")


def load_averaged_scores():
    files = sorted(glob.glob(os.path.join(BALLOTS_DIR, "*.json")))
    if not files:
        raise SystemExit("No ballot JSON files found in assets/ballots/")

    votes = {"dragon": defaultdict(list), "song": defaultdict(list), "website": defaultdict(list)}
    voters = []
    for path in files:
        with open(path, "r", encoding="utf-8") as f:
            data = json.load(f)
        ballots = data.get("ballots") if isinstance(data.get("ballots"), list) else [data]
        for b in ballots:
            voters.append(b.get("voter", os.path.basename(path)))
            scores = b.get("scores", {})
            for cat in ("dragon", "song", "website"):
                cat_scores = scores.get(cat) or {}
                for mid, val in cat_scores.items():
                    if isinstance(val, (int, float)):
                        votes[cat][mid].append(float(val))

    averaged = {}
    for cat in ("dragon", "song", "website"):
        averaged[cat] = {
            mid: round(sum(vals) / len(vals), 2)
            for mid, vals in votes[cat].items()
            if vals
        }
    return voters, averaged


def update_section_scores(text: str, start_marker: str, end_marker: str, score_map: dict, mode: str):
    """Update numeric score fields within [start_marker, end_marker] for exact model IDs."""
    s_idx = text.index(start_marker)
    e_idx = text.index(end_marker, s_idx)
    section = text[s_idx:e_idx]
    updated_ids = set()

    if mode == "array":
        # Matches objects inside MODELS = [ ... ]
        # Handles both quoted ("id": "...", "score": 9.2) and unquoted (id: "...", score: 9.2)
        pattern = re.compile(
            r'((?:"id"|id)\s*:\s*"([^"]+)"[^{}]*?(?:"score"|score)\s*:\s*)(-?\d+(?:\.\d+)?)'
        )

        def repl(m):
            prefix, mid, old_val = m.group(1), m.group(2), m.group(3)
            if mid in score_map:
                updated_ids.add(mid)
                return f"{prefix}{fmt_score(score_map[mid])}"
            return m.group(0)

        new_section = pattern.sub(repl, section)
    elif mode == "object":
        # Matches entries inside SONGS = { "id": { ... "score": 4 ... } } or WEBSITES = { ... }
        pattern = re.compile(
            r'("([^"]+)"\s*:\s*\{[^{}]*?"score"\s*:\s*)(-?\d+(?:\.\d+)?)'
        )

        def repl(m):
            prefix, mid, old_val = m.group(1), m.group(2), m.group(3)
            if mid in score_map:
                updated_ids.add(mid)
                return f"{prefix}{fmt_score(score_map[mid])}"
            return m.group(0)

        new_section = pattern.sub(repl, section)
    else:
        raise ValueError(mode)

    missing = sorted(set(score_map.keys()) - updated_ids)
    if missing:
        raise RuntimeError(f"Failed to update IDs in {start_marker}: {missing}")
    return text[:s_idx] + new_section + text[e_idx:], len(updated_ids)


def main():
    voters, avg = load_averaged_scores()
    print(f"Loaded {len(voters)} judge ballot(s): {', '.join(voters)}")

    with open(BENCHMARK_JS, "r", encoding="utf-8") as f:
        bjs = f.read()

    bjs, n_d = update_section_scores(bjs, "const MODELS = [", "const SONGS = {", avg["dragon"], "array")
    bjs, n_s = update_section_scores(bjs, "const SONGS = {", "const WEBSITES = {", avg["song"], "object")
    bjs, n_w = update_section_scores(bjs, "const WEBSITES = {", "const HALITE2_EXTRA_BOTS =", avg["website"], "object")

    with open(BENCHMARK_JS, "w", encoding="utf-8") as f:
        f.write(bjs)
    print(f"Updated benchmark-data.js: dragon={n_d}, song={n_s}, website={n_w}")

    with open(INDEX_HTML, "r", encoding="utf-8") as f:
        idx = f.read()

    idx, in_d = update_section_scores(idx, "const MODELS = [", "const SONGS = {", avg["dragon"], "array")
    idx, in_s = update_section_scores(idx, "const SONGS = {", "const WEBSITES =", avg["song"], "object")

    with open(INDEX_HTML, "w", encoding="utf-8") as f:
        f.write(idx)
    print(f"Updated index.html: dragon={in_d}, song={in_s} (websites loaded live from benchmark-data.js)")


if __name__ == "__main__":
    main()
