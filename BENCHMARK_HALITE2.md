# Halite II Competition Benchmark (`halite2/`)

## Prompt Template (All Models)

Every model receives the **exact official Halite II competition documentation, starter kits, and game engine** as originally released by Two Sigma in 2017 — plus local self-testing with the compiled `halite` binary.

```text
You are entering the **Halite II AI Programming Challenge** — the exact 2017 Two Sigma competition environment.

Everything competitors received when Halite II launched is available locally (read-only):
- **Official Competition Docs & Game Rules:** `/home/andrew/.t3/projects/the-dragon-test/halite2/kit/docs/`
  - Start with `basic-game-rules/index.md`, `basic-game-rules/game-rules-deep-dive.md`, `basic-game-rules/units.md`, and `downloads-and-starter-kits/ml-starter-bot.md`.
- **Official Starter Kits (all languages, incl. Python3, C++, Rust, JavaScript, ML-StarterBot-Python):** `/home/andrew/.t3/projects/the-dragon-test/halite2/kit/starter-kits/`
- **Compiled Official Halite II Game Engine Binary:** `/home/andrew/.t3/projects/the-dragon-test/halite2/halite`
  - Example local test match:
    `/home/andrew/.t3/projects/the-dragon-test/halite2/halite -d "240 160" "/path/to/bot1/run.sh" "/path/to/bot2/run.sh"`
  - Official tournament maps are 3:2 aspect ratio from `240 160` up to `384 256`, played in both **2-player** and **4-player** games.

Your task: design, build, test, and refine your own **Halite II bot** to rank as high as possible in our local multi-bot Halite II tournament (ranked by official Halite II **TrueSkill `μ - 3σ`** across 2-player and 4-player matches).

Rules & Environment:
- **Official Halite II bot limits:** 60-second initialization timeout (to send bot name) and **strict 2-second per-turn timeout** enforced by the `halite` engine. Bots that crash or time out lose the match.
- **Full creative & technical freedom:** You may use any language/runtime available on this machine (`g++`, `clang++`, `python3`, `/home/andrew/.t3/projects/the-dragon-test/.venv-train/bin/python` with PyTorch + RTX 4090 CUDA, `node`, etc.) and any strategy or ML approach you choose — algorithmic, search, physics/micro, or neural/RL trained locally.
- **Workspace isolation (strict):** Create and save ALL files ONLY inside `/home/andrew/.t3/projects/the-dragon-test/runs/halite2/<model-slug>/`. Do NOT read, inspect, or modify any other bot's directory under `runs/halite2/`, `index.html`, or anything outside your own run folder and `/home/andrew/.t3/projects/the-dragon-test/halite2/kit/` (plus running `/home/andrew/.t3/projects/the-dragon-test/halite2/halite` to test your bot against itself or the official starter kit).
- **Required deliverable:**
  - `/home/andrew/.t3/projects/the-dragon-test/runs/halite2/<model-slug>/run.sh` — executable script (`chmod +x`) that runs your compiled/ready bot cleanly from any working directory (reading Halite II protocol on stdin, writing moves to stdout, zero stray stdout prints).
  - Verify your bot completes clean 2-player AND 4-player matches against the official starter bot (and against itself) with **zero timeouts, zero crashes, and clean `.hlt` replays** across both small (`240 160`) and large (`384 256`) maps.

In your final reply, report your bot's name, language, core strategy/architecture (and any ML training if used), local test results (2P & 4P win rates and per-turn timing), and exact path to `run.sh`.
```

## Running the Local Tournament
```bash
/home/andrew/.t3/projects/the-dragon-test/.venv-train/bin/python \
  /home/andrew/.t3/projects/the-dragon-test/halite2/run_tournament.py
```
