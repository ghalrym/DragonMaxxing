# Wyrmling — Halite II bot (C++17)

* `run.sh`      – launcher (runs `bin/wyrmling`; rebuilds from `src/bot.cpp` with g++/clang++ only if the binary is missing). Prints nothing itself.
* `src/bot.cpp` – the whole bot (single file, no dependencies).
* `work/`       – local test tooling (arena, analysis, replay renderer, frozen bot versions, sweeps). Not needed at runtime.

## Architecture
1. **Parser / state**: raw protocol parsing; name sent after init; no stdout noise (stderr is never used - the engine merges it into the protocol stream).
2. **Settling (economy)**: every free ship is greedily matched (cost = travel distance to the dock ring − spot bonus + contest penalty + hysteresis) to planets with free docking spots; planets with more enemy armed ships than my free ships nearby are skipped. Ships already inside dock range issue `d`.
3. **Fighters** (ships without a planet): pick a target by `distance − bonus` (docked/docking enemy ships and enemies near my docked ships get big bonuses).
4. **Navigation** (`navigate`): brute-force over (speed 0-7, angle 0-359; coarse 4° grid + 1° refinement) end points, scored by distance to goal (via tangent waypoints around planets), collision-checked against planets (swept segment), friendly planned trajectories (continuous-time closest approach) and map bounds. Ships are planned sequentially so later ships avoid earlier ones.
5. **Combat potential field**: when scoring a candidate end point, fighters add `danger_w * max(0, enemyArmedWeight(reach) - kappa * friendlyWeight(reach))` (hp-weighted counts within `reach`=20), so ships press when locally superior, hold/retreat to friends when outnumbered, and naturally mass up before engaging.
6. **2-player opening rush**: if the enemy start is within 150 units, the 3 starting ships skip settling and attack the nearest docked/docking enemy ships (rush ends when the enemy has no docked ships left or by turn 45), because pure eco openings are helpless against it. On far maps (>150) and in 4-player games the bot plays the economic opening.
7. Time guard: per-turn computation is ~1-10 ms; a 1.3 s watchdog skips remaining planning (ships hold) in the pathological case.

Tunables are baked in as defaults; `H2P="key=val,..."` overrides them for testing (used by `work/arena.py`).
