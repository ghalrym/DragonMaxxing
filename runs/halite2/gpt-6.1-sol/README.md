# Asterion

Self-contained C++17 Halite II bot. No neural network, external runtime dependencies, downloaded data, or training.

## Running

`run.sh` is executable and starts the ready compiled `bot` from any working directory. It reads the official protocol on stdin, writes only the bot name and move lines to stdout, and emits no stderr. This engine merges bot stderr into the protocol, so diagnostic prints must stay disabled.

Rebuild with `./build.sh` (g++ with C++17 and -O3).

## Strategy

- Assign ships to nearby available docking slots with shared capacity reservations; avoid production commitments near mobile enemies.
- In two-player games where an enemy starts within 100 units, attack together for up to 30 turns, favoring defenseless workers. On other starts, build production immediately.
- Allocate fighters to intercept threats to owned planets, prioritize vulnerable ships, and spread assignments to avoid excessive pursuit of one target.
- Compare nearby combat strength and retreat toward support when outnumbered.
- Generate tangent waypoints around blocking planets. Search integer thrust speeds and angles; reject planet intersections, map exits, and continuous relative-motion collisions with planned friendly trajectories. Score remaining moves by progress, enemy exposure, attack opportunity, and support.
- Reduce angle sampling at large fleet counts and stop assigning movement after a 1.5-second planning budget.

## Final validation

Official engine, normal timeouts enabled (no `-t`), map seeds 111, 222, 333, 444, 555, 666 for starter games. Seats vary by seed. Official Python3 Settler copied unchanged from the supplied kit; starter launch wrapper is in this folder.

| Opponents | Players | Map | Wins / matches | Errors |
|---|---:|---|---:|---:|
| Official Settler | 2 | 240 x 160 | 6 / 6 | 0 |
| Official Settler | 2 | 384 x 256 | 6 / 6 | 0 |
| Three official Settlers | 4 | 240 x 160 | 6 / 6 | 0 |
| Three official Settlers | 4 | 384 x 256 | 6 / 6 | 0 |
| Asterion self-play | 2 | Both sizes | 4 completed | 0 |
| Asterion self-play | 4 | Both sizes | 4 completed | 0 |

Self-play seeds: 777 and 888 for each size/player-count combination. All 32 final games finished with clean, parseable `.hlt` replays and no bot errors, crashes, or timeouts. Maximum observed engine turn response: 32 ms. Maximum against Settler: 1 ms in 2P and 4 ms in 4P. Engine times are integer milliseconds; zero means below its timing resolution.

A separate synthetic protocol test, including process startup, parsed and planned for fleets of 100, 500, and 1,500 ships per player in approximately 16, 100, and 406 ms, respectively. This is a stress test, not an engine match.

The selective opening was tested against our saved first revision: 15/16 wins on small-map 2P games, compared with 8/16 on large maps where the opening was unchanged. A 4P rush experiment was discarded after 0/8 first-place finishes on small maps. The final build uses economic openings in all 4P games. These are local comparisons; no tournament TrueSkill estimate is claimed.

## Artifacts

- `bot.cpp`, `build.sh`, `bot`, `run.sh`: final implementation and launch.
- `test_matches.py`: reproduce the 32-match final matrix.
- `test_results.json`, `final_test_progress.log`: final results, timing, and replay paths.
- `tests/starter-*`, `tests/self-*`: final replays and engine logs.
- `bot-v1.cpp`, `bot-v1`, `run-v1.sh`, `compare.py`, `compare_results.json`: opening refinement comparison.
- `stress_test.py`, `stress_results.json`: fleet-size timing checks.
