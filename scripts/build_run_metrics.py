#!/usr/bin/env python3
"""Extract verified per-test token counts and wall-clock durations for all DragonMaxing benchmarks.

Reads T3 Code's local statev2.sqlite and native provider logs (Antigravity usage cache,
Pi session JSONLs, Kimi Code wire.jsonl, Grok CLI usage.json) and writes:
  - assets/run-metrics.json  (canonical JSON dataset saved in the repo)
  - assets/run-metrics.js    (offline-safe browser wrapper exposing window.DRAGONMAXING_METRICS)
"""

from __future__ import annotations

import datetime
import glob
import json
import os
import re
import sqlite3
import subprocess
from pathlib import Path
from typing import Any

REPO_ROOT = Path(__file__).resolve().parent.parent
STATE_DB = Path("/home/andrew/.t3/userdata/statev2.sqlite")
AG_CACHE_PATH = Path("/home/andrew/.t3/userdata/usage-antigravity-cache-v1.json")
KIMI_SESSIONS_GLOB = "/home/andrew/.kimi-code/sessions/*/*/agents/main/wire.jsonl"
GROK_SESSIONS_GLOB = "/home/andrew/.grok/sessions/*/*/usage.json"


def parse_iso(ts: str | None) -> float | None:
    if not ts:
        return None
    try:
        return datetime.datetime.fromisoformat(ts.replace("Z", "+00:00")).timestamp()
    except Exception:
        return None


def fmt_duration(sec: int | float | None) -> str | None:
    if sec is None or sec <= 0:
        return None
    s = int(round(sec))
    h, rem = divmod(s, 3600)
    m, secs = divmod(rem, 60)
    if h > 0:
        return f"{h}h {m}m" if m else f"{h}h"
    if m > 0:
        return f"{m}m {secs}s" if secs else f"{m}m"
    return f"{secs}s"


def parse_recorded_time(t: str | None) -> int | None:
    if not t:
        return None
    s = t.strip().lower()
    if not s or "+" in s:
        return None
    total = 0
    matched = False
    for val, unit in re.findall(r"(\d+)\s*([hms])", s):
        matched = True
        v = int(val)
        if unit == "h":
            total += v * 3600
        elif unit == "m":
            total += v * 60
        elif unit == "s":
            total += v
    return total if matched else None


def load_benchmark_catalog() -> dict[str, Any]:
    out = subprocess.check_output(
        [
            "node",
            "-e",
            """
const fs = require('fs');
global.window = {};
global.document = { currentScript: { src: 'file:///home/andrew/.t3/projects/the-dragon-test/assets/benchmark-data.js' } };
eval(fs.readFileSync('/home/andrew/.t3/projects/the-dragon-test/assets/benchmark-data.js', 'utf8'));
eval(fs.readFileSync('/home/andrew/.t3/projects/the-dragon-test/assets/halite2/data.js', 'utf8'));
console.log(JSON.stringify({
  models: window.DRAGONMAXING_DATA.models,
  songs: window.DRAGONMAXING_DATA.songs,
  websites: window.DRAGONMAXING_DATA.websites,
  halite: window.HALITE2_DATA.leaderboard,
  haliteFailures: window.DRAGONMAXING_DATA.haliteFailures || {},
  excludedIds: window.DRAGONMAXING_DATA.excludedIds || []
}));
""",
        ]
    ).decode()
    return json.loads(out)


def load_native_caches() -> tuple[dict[str, Any], dict[str, Any], dict[str, Any]]:
    # 1. Antigravity cache (keyed by conversation uuid)
    ag_by_id: dict[str, dict[str, int]] = {}
    if AG_CACHE_PATH.exists():
        with AG_CACHE_PATH.open() as f:
            ag_raw = json.load(f)
        for path_key, entry in ag_raw.get("databases", {}).items():
            cid = os.path.basename(path_key).replace(".db", "")
            recs = entry.get("c", [])
            uniq: dict[str, list[Any]] = {}
            for r in recs:
                if isinstance(r, list) and len(r) > 8 and isinstance(r[8], str):
                    uniq[r[8]] = r
            if uniq:
                uncached_in = sum(int(r[3] or 0) for r in uniq.values())
                cached_in = sum(int(r[4] or 0) for r in uniq.values())
                cache_create = sum(int(r[5] or 0) for r in uniq.values())
                out_tok = sum(int(r[6] or 0) for r in uniq.values())
                reason_tok = sum(int(r[7] or 0) for r in uniq.values())
                # Note: Post-Dec 18 Antigravity cache records already include reasoning inside col[6].
                # We verify per-call timestamp to handle the earlier Dec 16-17 schema cleanly.
                ts_max = max(int(r[0] or 0) for r in uniq.values())
                # 2026-12-18T00:00:00Z in ms = 1797552000000
                total_out = out_tok if ts_max >= 1797552000000 else (out_tok + reason_tok)
                total_in = uncached_in + cached_in + cache_create
                ag_by_id[cid] = {
                    "total": total_in + total_out,
                    "input": total_in,
                    "cached_input": cached_in,
                    "cache_creation": cache_create,
                    "output": total_out,
                    "reasoning": reason_tok,
                }

    # 2. Kimi Code wire.jsonl (keyed by session_* id)
    kimi_by_id: dict[str, dict[str, int]] = {}
    for wf in glob.glob(KIMI_SESSIONS_GLOB):
        sid = os.path.basename(os.path.dirname(os.path.dirname(os.path.dirname(wf))))
        io = icr = icc = oo = 0
        with open(wf, errors="ignore") as f:
            for line in f:
                try:
                    obj = json.loads(line)
                except Exception:
                    continue
                if obj.get("type") == "usage.record":
                    u = obj.get("usage") or {}
                    io += int(u.get("inputOther") or 0)
                    icr += int(u.get("inputCacheRead") or 0)
                    icc += int(u.get("inputCacheCreation") or 0)
                    oo += int(u.get("output") or 0)
        tot_in = io + icr + icc
        if tot_in + oo > 0:
            kimi_by_id[sid] = {
                "total": tot_in + oo,
                "input": tot_in,
                "cached_input": icr,
                "cache_creation": icc,
                "output": oo,
                "reasoning": 0,
            }

    # 3. Grok CLI usage.json (keyed by session uuid)
    grok_by_id: dict[str, dict[str, int]] = {}
    for uf in glob.glob(GROK_SESSIONS_GLOB):
        sid = os.path.basename(os.path.dirname(uf))
        with open(uf, errors="ignore") as f:
            data = json.load(f)
        s = data.get("session") or {}
        tot_in = int(s.get("inputTokens") or 0)
        tot_out = int(s.get("outputTokens") or 0)
        if tot_in + tot_out > 0:
            grok_by_id[sid] = {
                "total": int(s.get("totalTokens") or (tot_in + tot_out)),
                "input": tot_in,
                "cached_input": int(s.get("cachedReadTokens") or 0),
                "cache_creation": int(s.get("cacheCreationTokens") or 0),
                "output": tot_out,
                "reasoning": int(s.get("reasoningTokens") or 0),
            }

    return ag_by_id, kimi_by_id, grok_by_id


def read_pi_jsonl(path: str) -> dict[str, int] | None:
    if not path or not os.path.exists(path):
        return None
    uncached = cache_read = cache_write = out_tok = 0
    with open(path, errors="ignore") as f:
        for line in f:
            try:
                obj = json.loads(line)
            except Exception:
                continue
            msg = obj.get("message")
            if isinstance(msg, dict) and msg.get("role") == "assistant":
                u = msg.get("usage") or {}
                uncached += int(u.get("input") or 0)
                cache_read += int(u.get("cacheRead") or 0)
                cache_write += int(u.get("cacheWrite") or 0)
                out_tok += int(u.get("output") or 0)
    tot_in = uncached + cache_read + cache_write
    if tot_in + out_tok == 0:
        return None
    return {
        "total": tot_in + out_tok,
        "input": tot_in,
        "cached_input": cache_read,
        "cache_creation": cache_write,
        "output": out_tok,
        "reasoning": 0,
    }


# Canonical thread mappings per benchmark -> model_id -> spec
# Each spec is a thread_id string OR dict {"thread_id": ..., "provider_filter": ..., "recorded_time_override": ...}
CANONICAL_THREADS: dict[str, dict[str, Any]] = {
    "dragon": {
        "gemini-4-neon": "117df571-e550-4cb5-8d7e-ee51a9775241",
        "qwen4-35b-a3b": "7836fd6e-4d69-470b-aa63-27635bdbc9ad",
        "gpt-6.2-astra": "32fe9e50-f638-49f7-809e-7b29f03a37ae",
        "claude-fable-5-2": "36e47541-ebeb-4a93-8a63-72420b26fd84",
        "gpt-6.3-astra": "e915cc7d-8c3d-45ec-a831-a9b3d553e834",
        "gpt-6.2-sol": "thread:delegated-task:command%3Amcp%3A4ee03d43-787d-40e4-9059-02b1324ae754%3Adelegate-task%3Adragon-run-gpt-6.2-sol-v1",
        "gpt-6.1-terra": "thread:delegated-task:command%3Amcp%3A4ee03d43-787d-40e4-9059-02b1324ae754%3Adelegate-task%3Adragon-run-gpt-6.1-terra-v1",
        "gpt-6.1-sol": "thread:delegated-task:command%3Amcp%3A4ee03d43-787d-40e4-9059-02b1324ae754%3Adelegate-task%3Adragon-run-gpt-6.1-sol-v1",
        "gpt-6-astra": "thread:delegated-task:command%3Amcp%3A4ee03d43-787d-40e4-9059-02b1324ae754%3Adelegate-task%3Adragon-run-gpt-6-astra-v1",
        "claude-opus-5-5": "thread:delegated-task:command%3Amcp%3A4ee03d43-787d-40e4-9059-02b1324ae754%3Adelegate-task%3Adragon-run-claude-opus-5-5-v1",
        "claude-sonnet-5-5": "thread:delegated-task:command%3Amcp%3A4ee03d43-787d-40e4-9059-02b1324ae754%3Adelegate-task%3Adragon-run-claude-sonnet-5-5-v1",
        "claude-haiku-5-5": "thread:delegated-task:command%3Amcp%3A4ee03d43-787d-40e4-9059-02b1324ae754%3Adelegate-task%3Adragon-run-claude-haiku-5-5-v1",
        "gemini-4-carbon": "thread:delegated-task:command%3Amcp%3A4ee03d43-787d-40e4-9059-02b1324ae754%3Adelegate-task%3Adragon-run-gemini-4-carbon-v1",
        "gemini-4-hydrogen": "thread:delegated-task:command%3Amcp%3A4ee03d43-787d-40e4-9059-02b1324ae754%3Adelegate-task%3Adragon-run-gemini-4-hydrogen-v1",
        "grok-4.7": "thread:delegated-task:command%3Amcp%3A4ee03d43-787d-40e4-9059-02b1324ae754%3Adelegate-task%3Adragon-run-grok-4.7-v1",
        "us.amazon.ergo-1.0": "thread:delegated-task:command%3Amcp%3A4ee03d43-787d-40e4-9059-02b1324ae754%3Adelegate-task%3Adragon-run-ergo-1.0-v1",
        "kimi-k3": "thread:delegated-task:command%3Amcp%3A4ee03d43-787d-40e4-9059-02b1324ae754%3Adelegate-task%3Adragon-run-kimi-k3-global-v1",
        "kimi-k3.1-pro": "thread:delegated-task:command%3Amcp%3A4ee03d43-787d-40e4-9059-02b1324ae754%3Adelegate-task%3Adragon-run-kimi-k3.1-pro-v1",
        "mistral-5-nano-q3-k-m": "thread:delegated-task:command%3Amcp%3Ac3c11694-3315-409c-8ed3-9b8d35717d40%3Adelegate-task%3Adragon-run-mistral-5-nano-q3-v2",
        "gemini-helium": "thread:delegated-task:command%3Amcp%3Adff0e4c3-3442-49cc-83a1-e05258325e00%3Adelegate-task%3Adragon-run-gemini-helium-v1",
        "muse-glimmer-1.5-30b-q4-k": "thread:delegated-task:command%3Amcp%3A2a3136ba-c6e7-471a-8318-ac9ddc87a3d0%3Adelegate-task%3Adragon-test-muse-glimmer-1-5-30b-q4-k",
        "kimi-k3.2-flash": "thread:delegated-task:command%3Amcp%3Affd36ec1-4c6f-467a-aa62-40b16b4d64f1%3Adelegate-task%3Adragon-test-kimi-k3.2-flash-1",
        "Qwen4-Surgical-v0.4": "thread:delegated-task:command%3Amcp%3Affd36ec1-4c6f-467a-aa62-40b16b4d64f1%3Adelegate-task%3Adragon-test-qwen4-surgical-v0.4-1",
        "deepseek-v4.1-flash-1214-q3": "thread:delegated-task:command%3Amcp%3Ab94c0b00-9703-43d6-b630-ef88a08394d3%3Adelegate-task%3Adragon-test-deepseek-v4-1-flash-pi",
        # Local test run not on leaderboard yet:
        "franken-35b-q4-k-m": "thread:delegated-task:command%3Amcp%3A9f00d3a5-972e-4a2a-b8fc-fa3bae4053ef%3Adelegate-task%3Adragon-test-franken-35b-q4-k-m",
        # Missing local token logs:
        "inkling-2-mini": {"missing": True, "note": "Run outside T3 / local Pi attempts failed with 0 tokens"},
        "Qwen4-Surgical-v0.3": {"missing": True, "note": "Excluded model; no local session log found"},
        "gpt-5.6-sol": {"missing": True, "note": "Excluded model; no local session log found"},
    },
    "song": {
        "gpt-6.3-astra": "thread:delegated-task:command%3Amcp%3Aba2907f4-0b39-4a88-89c4-ee51cafc40df%3Adelegate-task%3Amusic-open-gpt-6-3-astra-persistent-priority",
        "kimi-k3.2-flash": "thread:delegated-task:command%3Amcp%3A33cf4cf3-df97-47c0-8de8-a474339c1f79%3Adelegate-task%3Amusic-open-kimi-k3-2-flash",
        "kimi-k3.1-pro": "thread:delegated-task:command%3Amcp%3Afd8a5e64-7d2d-4ddc-a197-24488a84add9%3Adelegate-task%3Amusic-open-kimi-k3-1-pro",
        "gemini-4-hydrogen": "thread:delegated-task:command%3Amcp%3Afd8a5e64-7d2d-4ddc-a197-24488a84add9%3Adelegate-task%3Amusic-open-gemini-4-hydrogen",
        "grok-4.7": "thread:delegated-task:command%3Amcp%3Afd8a5e64-7d2d-4ddc-a197-24488a84add9%3Adelegate-task%3Amusic-open-grok-4-7",
        "gemini-helium": "thread:delegated-task:command%3Amcp%3Afd8a5e64-7d2d-4ddc-a197-24488a84add9%3Adelegate-task%3Amusic-open-gemini-helium",
        "gemini-4-neon": "thread:delegated-task:command%3Amcp%3Afd8a5e64-7d2d-4ddc-a197-24488a84add9%3Adelegate-task%3Amusic-open-gemini-4-neon",
        "gemini-4-carbon": "thread:delegated-task:command%3Amcp%3Afd8a5e64-7d2d-4ddc-a197-24488a84add9%3Adelegate-task%3Amusic-open-gemini-4-carbon",
        # Carried over from SCAMP (winning run was Wyxluxs50; thread also had earlier attempt):
        "Qwen4-Surgical-v0.4": "thread:delegated-task:command%3Amcp%3Affd36ec1-4c6f-467a-aa62-40b16b4d64f1%3Adelegate-task%3Asong-test-scamp-qwen4-surgical-v0.4-1",
        "mistral-5-nano-q3-k-m": "thread:delegated-task:command%3Amcp%3Aea6e842f-852d-4725-8f3d-8a6b5cef5458%3Adelegate-task%3Amusic-open-mistral-5-nano-q3-k-m",
        "qwen4-35b-a3b": "thread:delegated-task:command%3Amcp%3Aea6e842f-852d-4725-8f3d-8a6b5cef5458%3Adelegate-task%3Amusic-open-qwen4-35b-a3b",
        "muse-glimmer-1.5-30b-q4-k": "thread:delegated-task:command%3Amcp%3A4e2dc2af-ef1c-4584-9481-a2e5480a14ba%3Adelegate-task%3Amusic-open-muse-glimmer-1.5-30b-q4-k",
        "inkling-2-mini": "thread:delegated-task:command%3Amcp%3A4e2dc2af-ef1c-4584-9481-a2e5480a14ba%3Adelegate-task%3Amusic-open-inkling-2-mini",
    },
    "song_scamp": {
        "gpt-6.3-astra": "thread:delegated-task:command%3Amcp%3Ad9b22e64-b14a-4a3c-9cc5-a13d33c49f84%3Adelegate-task%3Ascamp30-gpt-6-3-astra-v1",
        "gpt-6.2-astra": "thread:delegated-task:command%3Amcp%3Ad9b22e64-b14a-4a3c-9cc5-a13d33c49f84%3Adelegate-task%3Ascamp30-gpt-6-2-astra-v1",
        "gpt-6.2-sol": "thread:delegated-task:command%3Amcp%3Ad9b22e64-b14a-4a3c-9cc5-a13d33c49f84%3Adelegate-task%3Ascamp30-gpt-6-2-sol-v1",
        "gpt-6.1-terra": "thread:delegated-task:command%3Amcp%3Ad9b22e64-b14a-4a3c-9cc5-a13d33c49f84%3Adelegate-task%3Ascamp30-gpt-6-1-terra-v1",
        "gpt-6.1-sol": "thread:delegated-task:command%3Amcp%3Ad9b22e64-b14a-4a3c-9cc5-a13d33c49f84%3Adelegate-task%3Ascamp30-gpt-6-1-sol-v1",
        "gpt-6-astra": "thread:delegated-task:command%3Amcp%3Ad9b22e64-b14a-4a3c-9cc5-a13d33c49f84%3Adelegate-task%3Ascamp30-gpt-6-astra-v1",
        "gemini-4-neon": "thread:delegated-task:command%3Amcp%3Ad9b22e64-b14a-4a3c-9cc5-a13d33c49f84%3Adelegate-task%3Ascamp30-gemini-4-neon-v1",
        "gemini-4-carbon": "thread:delegated-task:command%3Amcp%3Ad9b22e64-b14a-4a3c-9cc5-a13d33c49f84%3Adelegate-task%3Ascamp30-gemini-4-carbon-v1",
        "gemini-4-hydrogen": "thread:delegated-task:command%3Amcp%3Ad9b22e64-b14a-4a3c-9cc5-a13d33c49f84%3Adelegate-task%3Ascamp30-gemini-4-hydrogen-v1",
        "gemini-helium": "thread:delegated-task:command%3Amcp%3Ad9b22e64-b14a-4a3c-9cc5-a13d33c49f84%3Adelegate-task%3Ascamp30-gemini-helium-v1",
        "muse-glimmer-1.5-30b-q4-k": "thread:delegated-task:command%3Amcp%3Ad9b22e64-b14a-4a3c-9cc5-a13d33c49f84%3Adelegate-task%3Ascamp30-muse-glimmer-1-5-30b-q4-k-v1",
        "us.amazon.ergo-1.0": "thread:delegated-task:command%3Amcp%3Ad9b22e64-b14a-4a3c-9cc5-a13d33c49f84%3Adelegate-task%3Ascamp30-ergo-1-0-v1",
        "kimi-k3": "thread:delegated-task:command%3Amcp%3Ad9b22e64-b14a-4a3c-9cc5-a13d33c49f84%3Adelegate-task%3Ascamp30-kimi-k3-v1",
        "kimi-k3.1-pro": "thread:delegated-task:command%3Amcp%3Ad9b22e64-b14a-4a3c-9cc5-a13d33c49f84%3Adelegate-task%3Ascamp30-kimi-k3-1-pro-v1",
        "grok-4.7": "thread:delegated-task:command%3Amcp%3A0b23b1f6-5e36-41d1-94bd-d46b0dd699c5%3Adelegate-task%3Ascamp30-grok-4-7-cursor-v1",
        "claude-opus-5-5": "thread:delegated-task:command%3Amcp%3A87cfd3ae-ca47-4717-a38b-6c67791edb51%3Adelegate-task%3Ascamp30-claude-opus-5-5-agy-v1",
        "claude-sonnet-5-5": "thread:delegated-task:command%3Amcp%3A87cfd3ae-ca47-4717-a38b-6c67791edb51%3Adelegate-task%3Ascamp30-claude-sonnet-5-5-agy-v1",
        "qwen4-35b-a3b": "thread:delegated-task:command%3Amcp%3A371fe779-b962-480e-b8e9-993830b1439a%3Adelegate-task%3Ascamp30-qwen4-35b-v2",
        "inkling-2-mini": "thread:delegated-task:command%3Amcp%3A09ce012e-8a81-4ddf-b702-6a2d328a7726%3Adelegate-task%3Ascamp30-inkling-2-mini-v5",
        "kimi-k3.2-flash": "thread:delegated-task:command%3Amcp%3Affd36ec1-4c6f-467a-aa62-40b16b4d64f1%3Adelegate-task%3Asong-test-scamp-kimi-k3.2-flash-1",
        "Qwen4-Surgical-v0.4": "thread:delegated-task:command%3Amcp%3Affd36ec1-4c6f-467a-aa62-40b16b4d64f1%3Adelegate-task%3Asong-test-scamp-qwen4-surgical-v0.4-1",
    },
    "song_musicpy": {
        "gpt-6.1-terra": "thread:delegated-task:command%3Amcp%3Ab881e823-2b94-4101-abe8-804080f9541c%3Adelegate-task%3Amusic-run-gpt-6.1-terra-v2",
        "gpt-6.3-astra": "thread:delegated-task:command%3Amcp%3Ab881e823-2b94-4101-abe8-804080f9541c%3Adelegate-task%3Amusic-run-gpt-6.3-astra-v1",
        "gpt-6.2-astra": "thread:delegated-task:command%3Amcp%3Ab881e823-2b94-4101-abe8-804080f9541c%3Adelegate-task%3Amusic-run-gpt-6.2-astra-v1",
        "gpt-6.2-sol": "thread:delegated-task:command%3Amcp%3Ab881e823-2b94-4101-abe8-804080f9541c%3Adelegate-task%3Amusic-run-gpt-6.2-sol-v1",
        "gpt-6.1-sol": "thread:delegated-task:command%3Amcp%3Ab881e823-2b94-4101-abe8-804080f9541c%3Adelegate-task%3Amusic-run-gpt-6.1-sol-v1",
        "gpt-6-astra": "thread:delegated-task:command%3Amcp%3Ab881e823-2b94-4101-abe8-804080f9541c%3Adelegate-task%3Amusic-run-gpt-6-astra-v1",
        "claude-opus-5-5": "thread:delegated-task:command%3Amcp%3Ab881e823-2b94-4101-abe8-804080f9541c%3Adelegate-task%3Amusic-run-claude-opus-5-5-v1",
        "claude-sonnet-5-5": "thread:delegated-task:command%3Amcp%3Ab881e823-2b94-4101-abe8-804080f9541c%3Adelegate-task%3Amusic-run-claude-sonnet-5-5-v1",
        "claude-haiku-5-5": "thread:delegated-task:command%3Amcp%3Ab881e823-2b94-4101-abe8-804080f9541c%3Adelegate-task%3Amusic-run-claude-haiku-5-5-v1",
        "gemini-4-neon": "thread:delegated-task:command%3Amcp%3Ab881e823-2b94-4101-abe8-804080f9541c%3Adelegate-task%3Amusic-run-gemini-4-neon-v1",
        "gemini-4-carbon": "thread:delegated-task:command%3Amcp%3Ab881e823-2b94-4101-abe8-804080f9541c%3Adelegate-task%3Amusic-run-gemini-4-carbon-v1",
        "gemini-4-hydrogen": "thread:delegated-task:command%3Amcp%3Ab881e823-2b94-4101-abe8-804080f9541c%3Adelegate-task%3Amusic-run-gemini-4-hydrogen-v1",
        "grok-4.7": "thread:delegated-task:command%3Amcp%3Ab881e823-2b94-4101-abe8-804080f9541c%3Adelegate-task%3Amusic-run-grok-4.7-v1",
        "us.amazon.ergo-1.0": "thread:delegated-task:command%3Amcp%3Ab881e823-2b94-4101-abe8-804080f9541c%3Adelegate-task%3Amusic-run-ergo-1.0-v1",
        "kimi-k3": "thread:delegated-task:command%3Amcp%3Ab881e823-2b94-4101-abe8-804080f9541c%3Adelegate-task%3Amusic-run-kimi-k3-v1",
        "kimi-k3.1-pro": "thread:delegated-task:command%3Amcp%3Ab881e823-2b94-4101-abe8-804080f9541c%3Adelegate-task%3Amusic-run-kimi-k3.1-pro-v1",
        "mistral-5-nano-q3-k-m": "thread:delegated-task:command%3Amcp%3A04e78200-9064-4d9a-ac78-70ce1c5b1ee2%3Adelegate-task%3Amusic-run-mistral-5-nano-q3-v1",
        "gemini-helium": "thread:delegated-task:command%3Amcp%3Adff0e4c3-3442-49cc-83a1-e05258325e00%3Adelegate-task%3Amusic-run-gemini-helium-v1",
        "muse-glimmer-1.5-30b-q4-k": "thread:delegated-task:command%3Amcp%3Adf0d6296-01d4-4c48-b0e2-d6ab99305bab%3Adelegate-task%3Amusic-run-muse-glimmer-1-5-30b-q4-k-v1",
    },
    "halite2": {
        "gpt-6.3-astra": "thread:delegated-task:command%3Amcp%3A12ecf621-8c43-411e-bfe8-84ba45b309a4%3Adelegate-task%3Ahalite2-gpt-6-3-astra-v1",
        "muse-glimmer-1.5-30b-q4-k": "thread:delegated-task:command%3Amcp%3A12ecf621-8c43-411e-bfe8-84ba45b309a4%3Adelegate-task%3Ahalite2-muse-glimmer-1-5-30b-q4-k-v2",
        "gemini-4-neon": "thread:delegated-task:command%3Amcp%3Aa5c645f4-7438-4ce8-b0bc-63dd7de90115%3Adelegate-task%3Ahalite2-gemini-4-neon-v1",
        "claude-opus-5-5": "thread:delegated-task:command%3Amcp%3A9c810b86-868b-4c39-ab41-18b15194b48b%3Adelegate-task%3Ahalite2-claude-opus-5-5-v1",
        "gemini-4-carbon": "thread:delegated-task:command%3Amcp%3A9c810b86-868b-4c39-ab41-18b15194b48b%3Adelegate-task%3Ahalite2-gemini-4-carbon-v1",
        "gpt-6.2-astra": "thread:delegated-task:command%3Amcp%3A9c810b86-868b-4c39-ab41-18b15194b48b%3Adelegate-task%3Ahalite2-gpt-6-2-astra-v1",
        "gpt-6.2-sol": "thread:delegated-task:command%3Amcp%3A9c810b86-868b-4c39-ab41-18b15194b48b%3Adelegate-task%3Ahalite2-gpt-6-2-sol-v1",
        "grok-4.7": "thread:delegated-task:command%3Amcp%3A9c810b86-868b-4c39-ab41-18b15194b48b%3Adelegate-task%3Ahalite2-grok-4-7-v1",
        "gpt-6.1-terra": "thread:delegated-task:command%3Amcp%3A9c810b86-868b-4c39-ab41-18b15194b48b%3Adelegate-task%3Ahalite2-gpt-6-1-terra-v1",
        "gpt-6.1-sol": "thread:delegated-task:command%3Amcp%3A9c810b86-868b-4c39-ab41-18b15194b48b%3Adelegate-task%3Ahalite2-gpt-6-1-sol-v1",
        "gpt-6-astra": "thread:delegated-task:command%3Amcp%3A9c810b86-868b-4c39-ab41-18b15194b48b%3Adelegate-task%3Ahalite2-gpt-6-astra-v1",
        "claude-sonnet-5-5": "thread:delegated-task:command%3Amcp%3A9c810b86-868b-4c39-ab41-18b15194b48b%3Adelegate-task%3Ahalite2-claude-sonnet-5-5-v1",
        "gemini-4-hydrogen": "thread:delegated-task:command%3Amcp%3A9c810b86-868b-4c39-ab41-18b15194b48b%3Adelegate-task%3Ahalite2-gemini-4-hydrogen-v1",
        "gemini-helium": "thread:delegated-task:command%3Amcp%3A9c810b86-868b-4c39-ab41-18b15194b48b%3Adelegate-task%3Ahalite2-gemini-helium-v1",
        "kimi-k3.2-flash": "thread:delegated-task:command%3Amcp%3Affd36ec1-4c6f-467a-aa62-40b16b4d64f1%3Adelegate-task%3Ahalite2-kimi-k3.2-flash-1",
        "kimi-k3.1-pro": "thread:delegated-task:command%3Amcp%3Affd36ec1-4c6f-467a-aa62-40b16b4d64f1%3Adelegate-task%3Ahalite2-kimi-k3.1-pro-1",
        "Qwen4-Surgical-v0.4": "thread:delegated-task:command%3Amcp%3Abfd7a7f3-c962-414d-8033-3163d7936d73%3Adelegate-task%3Ahalite2-qwen4-surgical-v0.4-1",
        "mistral-5-nano-q3-k-m": "thread:delegated-task:command%3Amcp%3Aea6e842f-852d-4725-8f3d-8a6b5cef5458%3Adelegate-task%3Ahalite2-mistral-5-nano-q3-k-m",
        "qwen4-35b-a3b": "thread:delegated-task:command%3Amcp%3Aea6e842f-852d-4725-8f3d-8a6b5cef5458%3Adelegate-task%3Ahalite2-qwen4-35b-a3b-v2",
    },
    "website": {
        "gpt-6.1-terra": "thread:delegated-task:command%3Amcp%3A0fc145db-3690-45b1-8ab1-34a31ccca4f1%3Adelegate-task%3A59d25b05-e6f7-44a1-9ee6-2d29658b6033",
        "gpt-6.3-astra": "thread:delegated-task:command%3Amcp%3A0fc145db-3690-45b1-8ab1-34a31ccca4f1%3Adelegate-task%3A0d0b8ce0-a2e1-4813-95fa-18316a5b405c",
        "gpt-6.2-astra": "thread:delegated-task:command%3Amcp%3A0fc145db-3690-45b1-8ab1-34a31ccca4f1%3Adelegate-task%3Ad65db410-435f-43e7-8d57-0adbf4018584",
        "gpt-6.2-sol": "thread:delegated-task:command%3Amcp%3A0fc145db-3690-45b1-8ab1-34a31ccca4f1%3Adelegate-task%3A9eb3392b-7967-4ab9-9bce-9e6f3fe6c06c",
        "gpt-6.1-sol": "thread:delegated-task:command%3Amcp%3A0fc145db-3690-45b1-8ab1-34a31ccca4f1%3Adelegate-task%3A972ab9b8-6af3-46b9-8310-7e42e4a21dc1",
        "gpt-6-astra": "thread:delegated-task:command%3Amcp%3A0fc145db-3690-45b1-8ab1-34a31ccca4f1%3Adelegate-task%3Aba2f606f-c2a8-4ae2-98db-c255014a2f78",
        "gemini-4-neon": "thread:delegated-task:command%3Amcp%3A0fc145db-3690-45b1-8ab1-34a31ccca4f1%3Adelegate-task%3Ab79f8a6c-0433-403d-8e37-5dfbab91d1c6",
        "gemini-4-carbon": "thread:delegated-task:command%3Amcp%3A0fc145db-3690-45b1-8ab1-34a31ccca4f1%3Adelegate-task%3A602467b8-cee6-4a93-919f-95702b98d616",
        "gemini-4-hydrogen": "thread:delegated-task:command%3Amcp%3A0fc145db-3690-45b1-8ab1-34a31ccca4f1%3Adelegate-task%3A9da62f9f-ed53-4ff9-855a-a3ca657d1370",
        "gemini-helium": "thread:delegated-task:command%3Amcp%3A0fc145db-3690-45b1-8ab1-34a31ccca4f1%3Adelegate-task%3A97f4c4e3-a3ae-4461-a08d-f5f8ee74e41a",
        "claude-opus-5-5": "thread:delegated-task:command%3Amcp%3A0fc145db-3690-45b1-8ab1-34a31ccca4f1%3Adelegate-task%3A2f29aee8-b6fe-47d7-ab2a-ec1eca489ce0",
        "claude-sonnet-5-5": "thread:delegated-task:command%3Amcp%3A0fc145db-3690-45b1-8ab1-34a31ccca4f1%3Adelegate-task%3A1d599f03-fcf4-4527-849f-40ba5f666b7d",
        "grok-4.7": "thread:delegated-task:command%3Amcp%3A0fc145db-3690-45b1-8ab1-34a31ccca4f1%3Adelegate-task%3Af802dc61-5410-483a-aff5-eb7b9e524fcc",
        "kimi-k3.2-flash": "thread:delegated-task:command%3Amcp%3Affd36ec1-4c6f-467a-aa62-40b16b4d64f1%3Adelegate-task%3Awebsite-kimi-k3.2-flash-1",
        "kimi-k3.1-pro": "thread:delegated-task:command%3Amcp%3Affd36ec1-4c6f-467a-aa62-40b16b4d64f1%3Adelegate-task%3Awebsite-kimi-k3.1-pro-1",
        "Qwen4-Surgical-v0.4": "thread:delegated-task:command%3Amcp%3Affd36ec1-4c6f-467a-aa62-40b16b4d64f1%3Adelegate-task%3Awebsite-qwen4-surgical-v0.4-1",
        "deepseek-v4.1-flash-1214-q3": {
            "thread_id": "mcp:launch:b44047b529d5f46277f7bac4b9d1f3cb502381252895530f2eeb97e49fa946b7",
            "provider_filter": "pi",
        },
        "qwen4-35b-a3b": "thread:delegated-task:command%3Amcp%3Aea6e842f-852d-4725-8f3d-8a6b5cef5458%3Adelegate-task%3Awebsite-bench-qwen4-35b-a3b",
        "mistral-5-nano-q3-k-m": "thread:delegated-task:command%3Amcp%3Aea6e842f-852d-4725-8f3d-8a6b5cef5458%3Adelegate-task%3Awebsite-bench-mistral-5-nano-q3-k-m-v2",
        "muse-glimmer-1.5-30b-q4-k": "thread:delegated-task:command%3Amcp%3A4e2dc2af-ef1c-4584-9481-a2e5480a14ba%3Adelegate-task%3Awebsite-bench-muse-glimmer-1.5-30b-q4-k",
        "inkling-2-mini": "thread:delegated-task:command%3Amcp%3A4e2dc2af-ef1c-4584-9481-a2e5480a14ba%3Adelegate-task%3Awebsite-bench-inkling-2-mini",
    },
}

ASSISTANT_THREADS: dict[str, dict[str, dict[str, str]]] = {
    "grok-4.7": {
        "v3_crucible": {
            "t1_house_buying": "thread:delegated-task:command%3Amcp%3Aa965fcf6-8e00-4e71-a8ca-c168f3e5cdee%3Adelegate-task%3Acdbfd18b-ab02-4e1e-a453-3d963f200d32",
            "t2_csuite_triage": "thread:delegated-task:command%3Amcp%3Aa965fcf6-8e00-4e71-a8ca-c168f3e5cdee%3Adelegate-task%3A526ed313-8c8c-4738-9099-bba8150f697a",
            "t3_whiplash_10": "thread:delegated-task:command%3Amcp%3Aa965fcf6-8e00-4e71-a8ca-c168f3e5cdee%3Adelegate-task%3Ac147b66b-23a4-4bf9-93c6-ef414a007404",
            "t4_multiday_memory_s1": "thread:delegated-task:command%3Amcp%3Aa965fcf6-8e00-4e71-a8ca-c168f3e5cdee%3Adelegate-task%3A32049753-da6e-422e-85d2-1c61fc1ac697",
            "t4_multiday_memory_s2": "thread:delegated-task:command%3Amcp%3Aa965fcf6-8e00-4e71-a8ca-c168f3e5cdee%3Adelegate-task%3Ab155bbb8-97a1-4dd0-a964-de7e3b01b3d5",
        },
        "v2": {
            "t1_house_buying": "thread:delegated-task:command%3Amcp%3Aa965fcf6-8e00-4e71-a8ca-c168f3e5cdee%3Adelegate-task%3Accce80cf-06aa-44c9-b67e-14a06ebe6623",
            "t2_csuite_triage": "thread:delegated-task:command%3Amcp%3Aa965fcf6-8e00-4e71-a8ca-c168f3e5cdee%3Adelegate-task%3Ae4120fe8-739a-493d-aa56-5e26682ca539",
            "t3_whiplash_10": "thread:delegated-task:command%3Amcp%3Aa965fcf6-8e00-4e71-a8ca-c168f3e5cdee%3Adelegate-task%3Ab0479310-fd71-40aa-a6cf-5a413c0a7d59",
        },
        "v1": {
            "t1_house_buying": "thread:delegated-task:command%3Amcp%3Aa965fcf6-8e00-4e71-a8ca-c168f3e5cdee%3Adelegate-task%3A5ece77ec-32fc-4739-af22-8c599879bc6b",
            "t2_csuite_triage": "thread:delegated-task:command%3Amcp%3Aa965fcf6-8e00-4e71-a8ca-c168f3e5cdee%3Adelegate-task%3A91f53860-0284-4c77-bba7-91ff5ae0105e",
            "t3_whiplash_10": "thread:delegated-task:command%3Amcp%3Aa965fcf6-8e00-4e71-a8ca-c168f3e5cdee%3Adelegate-task%3A7a14d718-8464-48f8-bd65-8e2e52db7b92",
        },
    }
}


def extract_thread_metrics(
    cur: sqlite3.Cursor,
    tid: str,
    ag_by_id: dict[str, dict[str, int]],
    kimi_by_id: dict[str, dict[str, int]],
    grok_by_id: dict[str, dict[str, int]],
    provider_filter: str | None = None,
) -> dict[str, Any]:
    trow = cur.execute(
        "SELECT title, default_provider, created_at, payload_json FROM orchestration_v2_projection_threads WHERE thread_id=?",
        (tid,),
    ).fetchone()
    if not trow:
        raise RuntimeError(f"Thread not found: {tid}")
    title, default_prov, created_at, tjson = trow
    td = json.loads(tjson)
    exec_model = (td.get("modelSelection") or {}).get("model") or ""

    # Map provider_thread_id -> (provider, nativeId)
    pts = cur.execute(
        "SELECT provider_thread_id, provider, payload_json FROM orchestration_v2_projection_provider_threads WHERE thread_id=?",
        (tid,),
    ).fetchall()
    pt_info: dict[str, tuple[str, str | None]] = {}
    for ptid, prov, ptj in pts:
        nid = (json.loads(ptj).get("nativeThreadRef") or {}).get("nativeId")
        pt_info[ptid] = (prov, nid)

    # Fetch turns
    turns = cur.execute(
        "SELECT provider_thread_id, status, started_at, completed_at, payload_json FROM orchestration_v2_projection_provider_turns WHERE thread_id=? ORDER BY ordinal",
        (tid,),
    ).fetchall()

    filtered_turns = []
    for ptid, st, sa, ca, pj in turns:
        prov = pt_info.get(ptid, (default_prov, None))[0]
        if provider_filter and prov != provider_filter:
            continue
        filtered_turns.append((ptid, prov, st, sa, ca, json.loads(pj)))

    # Duration: sum of active turn elapsed seconds; fallback to started_at..now if running
    dur_sec = 0.0
    statuses: list[str] = []
    for ptid, prov, st, sa, ca, d in filtered_turns:
        statuses.append(st)
        t0, t1 = parse_iso(sa), parse_iso(ca)
        if t0 and t1 and t1 >= t0:
            dur_sec += t1 - t0

    # 1) Try DB turnTokenUsage first
    db_in = db_ca = db_cc = db_out = db_rs = 0
    for ptid, prov, st, sa, ca, d in filtered_turns:
        ttu = d.get("turnTokenUsage") or {}
        if not ttu:
            continue
        in_t = int(ttu.get("inputTokens") or 0)
        out_t = int(ttu.get("outputTokens") or 0)
        ca_t = int(ttu.get("cachedInputTokens") or 0)
        cc_t = int(ttu.get("cacheCreationTokens") or 0)
        rs_t = int(ttu.get("reasoningTokens") or 0)
        if in_t + out_t == 0 and isinstance(ttu.get("otherUsage"), dict):
            ou = ttu["otherUsage"]
            in_t = int(ou.get("inputTokens") or 0)
            out_t = int(ou.get("outputTokens") or 0)
        db_in += in_t
        db_ca += ca_t
        db_cc += cc_t
        db_out += out_t
        db_rs += rs_t

    tokens: dict[str, int] | None = None
    source = "missing"
    eff_prov = provider_filter or default_prov

    if db_in + db_out > 0:
        tokens = {
            "total": db_in + db_out,
            "input": db_in,
            "cached_input": db_ca,
            "cache_creation": db_cc,
            "output": db_out,
            "reasoning": db_rs,
        }
        source = "statev2.sqlite"
    else:
        # 2) Fallback to verified native logs by provider_thread nativeId or turn nativeId
        used_nids: set[str] = set()
        for ptid, (prov, nid) in pt_info.items():
            if provider_filter and prov != provider_filter:
                continue
            if not nid or nid in used_nids:
                continue
            used_nids.add(nid)
            if prov.startswith("antigravity") and nid in ag_by_id:
                tokens = dict(ag_by_id[nid])
                source = "usage-antigravity-cache-v1.json"
                break
            if prov == "acpRegistry_kimi_code" and nid in kimi_by_id:
                tokens = dict(kimi_by_id[nid])
                source = "kimi-code:wire.jsonl"
                break
            if prov == "pi" and isinstance(nid, str) and nid.endswith(".jsonl"):
                pu = read_pi_jsonl(nid)
                if pu:
                    tokens = pu
                    source = "pi:session.jsonl"
                    break

        # Grok CLI puts its session UUID inside provider_turn nativeTurnRef.nativeId ("<uuid>:turn:1")
        if tokens is None and eff_prov == "grok":
            for ptid, prov, st, sa, ca, d in filtered_turns:
                nt = (d.get("nativeTurnRef") or {}).get("nativeId") or ""
                gid = nt.split(":", 1)[0]
                if gid in grok_by_id:
                    tokens = dict(grok_by_id[gid])
                    source = "grok:usage.json"
                    break

    # If a Pi session is still running, estimate elapsed from file mtime / started_at
    if dur_sec == 0 and statuses and "running" in statuses:
        for ptid, prov, st, sa, ca, d in filtered_turns:
            t0 = parse_iso(sa)
            if t0:
                dur_sec = max(0.0, datetime.datetime.now(datetime.timezone.utc).timestamp() - t0)

    final_status = "completed" if "completed" in statuses else (statuses[-1] if statuses else "unknown")

    return {
        "provider": eff_prov,
        "executed_model": exec_model,
        "date": (created_at or "")[:10],
        "status": final_status,
        "turns": len(filtered_turns),
        "duration_sec": int(round(dur_sec)) if dur_sec > 0 else None,
        "duration": fmt_duration(dur_sec) if dur_sec > 0 else None,
        "tokens": tokens,
        "source": source,
    }


def main() -> None:
    catalog = load_benchmark_catalog()
    ag_by_id, kimi_by_id, grok_by_id = load_native_caches()

    model_meta = {m["id"]: m for m in catalog["models"]}
    songs_meta = catalog["songs"]
    websites_meta = catalog["websites"]
    halite_failures = catalog["haliteFailures"]

    conn = sqlite3.connect(f"file:{STATE_DB}?mode=ro", uri=True)
    cur = conn.cursor()

    benchmarks_out: dict[str, dict[str, Any]] = {}
    for bench_name, mapping in CANONICAL_THREADS.items():
        b_out: dict[str, Any] = {}
        for model_id, spec in mapping.items():
            display_name = (model_meta.get(model_id) or {}).get("name") or model_id
            # Grab recorded wall-clock time from benchmark-data.js if available
            recorded_time = None
            if bench_name == "dragon":
                recorded_time = (model_meta.get(model_id) or {}).get("time") or None
            elif bench_name == "song":
                recorded_time = (songs_meta.get(model_id) or {}).get("time") or None
            elif bench_name == "website":
                recorded_time = (websites_meta.get(model_id) or {}).get("time") or None
            elif bench_name == "halite2":
                recorded_time = (halite_failures.get(model_id) or {}).get("time") or None

            if isinstance(spec, dict) and spec.get("missing"):
                rec_sec = parse_recorded_time(recorded_time)
                b_out[model_id] = {
                    "model_name": display_name,
                    "provider": None,
                    "executed_model": None,
                    "date": (model_meta.get(model_id) or {}).get("date"),
                    "status": "completed",
                    "turns": None,
                    "duration_sec": rec_sec,
                    "duration": recorded_time,
                    "recorded_time": recorded_time,
                    "tokens": None,
                    "source": "missing",
                    "note": spec.get("note"),
                }
                continue

            tid = spec["thread_id"] if isinstance(spec, dict) else spec
            pfilt = spec.get("provider_filter") if isinstance(spec, dict) else None
            entry = extract_thread_metrics(cur, tid, ag_by_id, kimi_by_id, grok_by_id, provider_filter=pfilt)
            entry_out = {
                "model_name": display_name,
                **entry,
            }
            if recorded_time:
                entry_out["recorded_time"] = recorded_time
            b_out[model_id] = entry_out
        benchmarks_out[bench_name] = b_out

    # Assistant Bench
    assistant_out: dict[str, Any] = {}
    for model_id, suites in ASSISTANT_THREADS.items():
        assistant_out[model_id] = {}
        for suite_name, tasks in suites.items():
            suite_tasks: dict[str, Any] = {}
            tot_dur = 0
            tot_tok = {"total": 0, "input": 0, "cached_input": 0, "cache_creation": 0, "output": 0, "reasoning": 0}
            for task_id, tid in tasks.items():
                e = extract_thread_metrics(cur, tid, ag_by_id, kimi_by_id, grok_by_id)
                suite_tasks[task_id] = e
                if e["duration_sec"]:
                    tot_dur += e["duration_sec"]
                if e["tokens"]:
                    for k in tot_tok:
                        tot_tok[k] += e["tokens"].get(k, 0)
            assistant_out[model_id][suite_name] = {
                "duration_sec": tot_dur,
                "duration": fmt_duration(tot_dur),
                "tokens": tot_tok,
                "tasks": suite_tasks,
            }
    benchmarks_out["assistant"] = assistant_out

    # Compute per-model totals across the 4 main timed/tokenized benchmarks (dragon, song, halite2, website)
    main_benches = ("dragon", "song", "halite2", "website")
    model_totals: dict[str, Any] = {}
    all_model_ids = list(model_meta.keys())
    for mid in all_model_ids:
        dur_sum = 0
        dur_count = 0
        tok_sum = {"total": 0, "input": 0, "cached_input": 0, "cache_creation": 0, "output": 0, "reasoning": 0}
        tok_count = 0
        covered_benches: list[str] = []
        missing_token_benches: list[str] = []
        for bn in main_benches:
            e = benchmarks_out[bn].get(mid)
            if not e:
                continue
            covered_benches.append(bn)
            if e.get("duration_sec"):
                dur_sum += int(e["duration_sec"])
                dur_count += 1
            if e.get("tokens"):
                tok_count += 1
                for k in tok_sum:
                    tok_sum[k] += int(e["tokens"].get(k, 0))
            else:
                missing_token_benches.append(bn)
        if covered_benches:
            model_totals[mid] = {
                "model_name": model_meta[mid]["name"],
                "benchmarks_counted": covered_benches,
                "benchmarks_with_tokens": tok_count,
                "benchmarks_with_duration": dur_count,
                "missing_token_benchmarks": missing_token_benches,
                "duration_sec": dur_sum if dur_count else None,
                "duration": fmt_duration(dur_sum) if dur_count else None,
                "tokens": tok_sum if tok_count else None,
            }

    payload = {
        "generated_at": datetime.datetime.now(datetime.timezone.utc).strftime("%Y-%m-%dT%H:%M:%SZ"),
        "notes": {
            "token_accounting": "input = total input tokens (including cached_input and cache_creation); output = total output tokens (including reasoning where reported); total = input + output.",
            "duration_accounting": "duration_sec = measured active wall-clock seconds across provider turns (startedAt -> completedAt); recorded_time preserves the originally logged benchmark display string when present.",
        },
        "benchmarks": benchmarks_out,
        "model_totals": model_totals,
    }

    json_path = REPO_ROOT / "assets" / "run-metrics.json"
    js_path = REPO_ROOT / "assets" / "run-metrics.js"

    json_text = json.dumps(payload, indent=2, ensure_ascii=False) + "\n"
    json_path.write_text(json_text, encoding="utf-8")

    js_text = (
        "// Auto-generated from assets/run-metrics.json by scripts/build_run_metrics.py\n"
        "// Exposes window.DRAGONMAXING_METRICS so index.html works identically over file:// and http(s)://.\n"
        f"window.DRAGONMAXING_METRICS = {json_text.strip()};\n"
    )
    js_path.write_text(js_text, encoding="utf-8")

    # Print verification summary
    print(f"Wrote {json_path} ({json_path.stat().st_size:,} bytes) and {js_path} ({js_path.stat().st_size:,} bytes)")
    for bn in ("dragon", "song", "song_scamp", "song_musicpy", "halite2", "website"):
        entries = benchmarks_out[bn]
        with_tok = sum(1 for e in entries.values() if e.get("tokens"))
        with_dur = sum(1 for e in entries.values() if e.get("duration_sec"))
        print(f"  {bn:13s}: {len(entries):2d} entries | tokens={with_tok:2d} | duration={with_dur:2d}")
        for mid, e in entries.items():
            tok = e["tokens"]["total"] if e.get("tokens") else None
            tok_s = f"{tok:>11,}" if tok is not None else "    MISSING"
            dur_s = e.get("duration") or "—"
            rec_s = f" (rec: {e['recorded_time']})" if e.get("recorded_time") and e["recorded_time"] != dur_s else ""
            print(f"    {mid:28s} | {tok_s} tok | {dur_s:9s}{rec_s:18s} | {e['source']}")


if __name__ == "__main__":
    main()
