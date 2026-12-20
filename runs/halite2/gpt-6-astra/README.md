# Astra Vanguard

Ready entry point: `/home/andrew/.t3/projects/the-dragon-test/runs/halite2/gpt-6-astra/run.sh`

C++17, compiled with GCC at `-O3`. No ML training, downloaded weights, or runtime dependencies beyond the standard C++ runtime. `run.sh` resolves its own location and works from any directory. It runs the already-built binary; compilation is not part of startup. Rebuild with `./build.sh`.

## Strategy

- Greedy planet allocation accounts for distance, capacity, assignments this turn, ownership, and nearby enemy ships. Docking requires sufficient separation from mobile enemies.
- Expansion is balanced against combat according to the current production fleet and travel distances. Enemy ships threatening docked assets receive extra priority; enemy production ships are attractive attack targets.
- Combat uses local force and health estimates, withdrawal when outnumbered, and target allocation penalties to limit overconcentration.
- Positions from successive turns estimate enemy movement. Pursuit and combat scoring use partial extrapolation; collision checks incorporate observed enemy velocity.
- Navigation evaluates integer thrust commands with 5-degree angular corrections and all speeds. Planet tangent waypoints help route around obstacles. Continuous relative-motion collision checks account for already-planned friendly paths, stationary unplanned allies, enemy movement, planets, and map boundaries.

## Final validation

The official engine enforced its normal timeouts throughout. Tests used both 240×160 and 384×256 maps, varied seeds and seats, and the unmodified official C++ starter compiled inside this run folder.

| Opponents | Players | Games | Astra wins | Maximum turn time |
|---|---:|---:|---:|---:|
| Official starter | 2 | 18 | 18 (100%) | 3 ms |
| Official starter | 4 | 18 | 18 (100%) | 7 ms |
| Astra self-play | 2 | 14 | 6/14 designated-seat wins | 9 ms |
| Astra self-play | 4 | 14 | 4/14 designated-seat wins | 30 ms |

All 64 matches completed with empty engine error reports. All 64 `.hlt` files were decoded as JSON and checked for frame sequences. This covers 120 Astra bot instances. Maximum initialization response was 4 ms. Weighted mean engine-reported turn times in self-play were approximately 0.66 ms (2P) and 0.92 ms (4P); the engine reports millisecond-resolution times.

Self-play wins measure the designated rotating seat, not relative strength, since every participant runs the same bot. Starter wins do not establish a tournament TrueSkill rating against other competitors.

Final result data: `tests/summary.json` (16 matches) and `tests/final-validation.json` (48 matches). Replay paths are recorded in each match directory's `result.json`. Reproduce with `python3 test.py` and `python3 final_validation.py`.

## Refinement evidence

The first probe exposed the engine combining stderr with protocol output. All diagnostics were removed before validation. A permissive-expansion experiment performed poorly and was discarded.

A 32-match controlled comparison tested enemy-motion prediction against the original implementation saved in `baseline/`. Identical seeds and designated seats with all-baseline participants provided controls. Prediction won 11/16 two-player games versus 9/16 designated-seat control wins. Four-player mean rank improved from 2.3125 in the control to 1.8125 with prediction (7/16 first places versus 6/16). These small development samples guided the final choice; they are separate from the final 64-match reliability suite.

Comparison details are in `tests/comparison.json`, `tests/control.json`, and `tests/prediction-compare.log`.
