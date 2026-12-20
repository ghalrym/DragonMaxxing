#pragma once

#include "state.hpp"
#include "collision_grid.hpp"
#include "nav.hpp"
#include "combat.hpp"

#include <vector>
#include <algorithm>
#include <numeric>
#include <cmath>
#include <unordered_map>

namespace hyperion {

class Strategy {
public:
    double rush_dist_threshold_2p = 76.0;
    double center_avoid_penalty_4p = 26.0;

    std::vector<Move> compute_turn(GameState& st) {
        std::vector<Move> moves;
        int n_my = static_cast<int>(st.my_ships.size());
        if (n_my == 0) return moves;
        moves.reserve(n_my);

        // 1. Predict enemy velocities
        predict_enemy_velocities(st);

        // 2. Initialize spatial collision grid & combat focus-fire tracker
        CollisionGrid grid;
        grid.init(st);
        CombatContext cctx;
        cctx.init(st.enemy_ships.size());

        int n_pl = static_cast<int>(st.planets.size());
        std::vector<int> pl_free_slots(n_pl, 0);
        for (int i = 0; i < n_pl; ++i) {
            if (!st.planets[i].owned || st.planets[i].owner == st.my_id) {
                pl_free_slots[i] = st.planets[i].free_spots();
            }
        }

        int my_undocked_cnt = 0;
        int my_docked_cnt = 0;
        int enemy_combat_cnt = 0;
        int enemy_docked_cnt = 0;
        for (const auto& s : st.my_ships) {
            if (s.is_undocked()) my_undocked_cnt++;
            else my_docked_cnt++;
        }
        for (const auto& e : st.enemy_ships) {
            if (e.is_combat_ready()) enemy_combat_cnt++;
            else enemy_docked_cnt++;
        }

        // Per-ship move table (allows clean Layer-3 yield/re-plan!)
        std::vector<Move> planned_moves(n_my);
        for (int i = 0; i < n_my; ++i) planned_moves[i] = Move::noop(st.my_ships[i].id);
        std::vector<bool> decided(n_my, false);
        std::vector<bool> was_combat_step(n_my, false);

        // Register all currently immobile friendly ships FIRST
        for (int i = 0; i < n_my; ++i) {
            if (st.my_ships[i].is_immobile()) {
                grid.add_committed(i, st.my_ships[i].id, st.my_ships[i].pos, {0.0, 0.0}, false, true);
                decided[i] = true;
            }
        }

        // 3. Update 2P Early Rush & Anti-Rush State
        update_2p_opening_state(st, my_undocked_cnt, my_docked_cnt, enemy_combat_cnt, enemy_docked_cnt);

        std::vector<ShipMission> missions(n_my);

        // 4. Check 4P Endgame Survival Mode (only if truly hopeless with >= 3 players alive)
        bool evade_mode = false;
        if (st.is_4p_active()) {
            int max_other_ships = 0;
            for (int p = 0; p < 4; ++p) {
                if (p != st.my_id) max_other_ships = std::max(max_other_ships, st.player_ship_counts[p]);
            }
            if (st.player_planet_counts[st.my_id] == 0 && n_my <= 4 &&
                max_other_ships >= std::max(14, n_my * 4)) {
                evade_mode = true;
            }
        }

        if (evade_mode) {
            Vec2 corner = pick_safest_corner(st);
            for (int i = 0; i < n_my; ++i) {
                if (decided[i]) continue;
                missions[i].type = MissionType::Evade;
                missions[i].target_pos = corner;
                missions[i].priority = 90;
            }
        } else if (st.rush_mode_active) {
            assign_2p_rush_missions(st, decided, missions, pl_free_slots, enemy_docked_cnt);
        } else {
            // A. Defend threatened friendly planets
            assign_defense_missions(st, decided, missions);

            // B. Exact joint opening optimizer for initial 3 ships (turns 0..5)
            bool used_exact_opening = false;
            if (st.turn <= 5 && !st.enemy_rush_detected && n_my == 3 && my_docked_cnt == 0) {
                used_exact_opening = assign_exact_opening(st, grid, decided, missions,
                                                          pl_free_slots, planned_moves);
            }

            // C. General safe expansion / docking (global min-cost slot matching)
            if (!used_exact_opening) {
                assign_dock_missions(st, grid, decided, missions, pl_free_slots, planned_moves,
                                     my_undocked_cnt, my_docked_cnt, enemy_combat_cnt);
            }

            // D. Offensive missions (raiding docked ships + main combat fleet)
            assign_offense_missions(st, decided, missions);
        }

        // 5. Priority order for all remaining mobile ships
        std::vector<int> order;
        order.reserve(n_my);
        for (int i = 0; i < n_my; ++i) {
            if (!decided[i]) order.push_back(i);
        }

        std::vector<double> nearest_enemy_d(n_my, 9999.0);
        for (int idx : order) {
            const auto& s = st.my_ships[idx];
            double md = 9999.0;
            for (const auto& e : st.enemy_ships) {
                double d2 = s.pos.dist2(e.pos);
                if (d2 < md * md) md = std::sqrt(d2);
            }
            nearest_enemy_d[idx] = md;
        }

        std::sort(order.begin(), order.end(), [&](int a, int b) {
            bool a_combat = (nearest_enemy_d[a] < 21.5 && missions[a].type != MissionType::Dock);
            bool b_combat = (nearest_enemy_d[b] < 21.5 && missions[b].type != MissionType::Dock);
            if (a_combat != b_combat) return a_combat > b_combat;
            if (a_combat && b_combat) {
                if (std::abs(nearest_enemy_d[a] - nearest_enemy_d[b]) > 1.0) {
                    return nearest_enemy_d[a] < nearest_enemy_d[b];
                }
                return st.my_ships[a].health > st.my_ships[b].health;
            }
            if (missions[a].priority != missions[b].priority) {
                return missions[a].priority > missions[b].priority;
            }
            double da = st.my_ships[a].pos.dist(missions[a].target_pos);
            double db = st.my_ships[b].pos.dist(missions[b].target_pos);
            return da < db;
        });

        // Helper to plan a single ship `idx` given current grid state
        auto plan_single = [&](int idx, bool& out_found, bool& out_is_combat) -> Move {
            const auto& ship = st.my_ships[idx];
            const auto& m = missions[idx];
            bool fast_fallback = (st.elapsed_ms() > 1350.0);
            out_found = false;
            out_is_combat = false;

            if (fast_fallback) {
                return navigate_to_target(st, grid, ship, m.target_pos, MAX_SPEED, false, -1, &out_found);
            } else if (m.type == MissionType::Evade) {
                if (nearest_enemy_d[idx] < 26.0) {
                    return compute_combat_move(st, grid, cctx, ship, m, false, &out_found);
                } else {
                    return navigate_to_target(st, grid, ship, m.target_pos, MAX_SPEED, true, -1, &out_found);
                }
            } else if (m.type == MissionType::Dock) {
                double min_ec = min_enemy_combat_dist(st, ship.pos);
                if (min_ec < 15.0) {
                    out_is_combat = true;
                    return compute_combat_move(st, grid, cctx, ship, m, false, &out_found);
                } else {
                    const Planet* pl = st.get_planet(m.target_planet_id);
                    Move chosen = Move::noop(ship.id);
                    if (pl && try_dock_landing(st, grid, ship, *pl, m.target_pos, chosen)) {
                        out_found = true;
                        return chosen;
                    }
                    return navigate_to_target(st, grid, ship, m.target_pos, MAX_SPEED, true, -1, &out_found);
                }
            } else {
                if (nearest_enemy_d[idx] < 22.5) {
                    out_is_combat = true;
                    return compute_combat_move(st, grid, cctx, ship, m, false, &out_found);
                } else {
                    bool avoid_ec = (m.type == MissionType::SnipeDocked);
                    return navigate_to_target(st, grid, ship, m.target_pos, MAX_SPEED, avoid_ec, -1, &out_found);
                }
            }
        };

        // 6. Worklist execution with Layer 1 + Layer 2 + Cascading Layer 3 Zero-Collision Guarantee!
        std::vector<int> worklist = order;
        std::vector<int> replan_count(n_my, 0);
        std::vector<int> blockers;
        blockers.reserve(8);
        size_t head = 0;

        while (head < worklist.size()) {
            int idx = worklist[head++];
            if (decided[idx]) continue;

            const auto& ship = st.my_ships[idx];
            bool found = false;
            bool is_combat_step = false;
            Move chosen = Move::noop(ship.id);

            if (replan_count[idx] < 4) {
                chosen = plan_single(idx, found, is_combat_step);
            } else {
                // After multiple replans, try dense escape or safely hold stationary
                found = find_dense_safe_move(st, grid, ship, missions[idx].target_pos, chosen);
            }

            // Layer 3: If ship is boxed in, uncommit colliding mobile blockers, lock self in, and re-queue blockers!
            if (!found) {
                grid.find_colliding_mobile(ship.id, ship.pos, {0.0, 0.0}, blockers);
                for (int bi : blockers) {
                    int cidx = grid.committed_idx_by_my_idx[bi];
                    if (cidx != -1 && was_combat_step[bi]) {
                        cctx.record_friendly_shot(st, st.my_ships[bi].pos, grid.committed[cidx].vel, -1.0);
                    }
                    grid.uncommit(bi);
                    planned_moves[bi] = Move::noop(st.my_ships[bi].id);
                    was_combat_step[bi] = false;
                    decided[bi] = false;
                    replan_count[bi]++;
                    worklist.push_back(bi);
                }

                // Now vel=(0,0) is guaranteed free of ALL committed ships!
                // Lock `idx` stationary if it already replanned, else pick best safe escape.
                Move safe_self = Move::noop(ship.id);
                if (replan_count[idx] < 2) {
                    if (!find_dense_safe_move(st, grid, ship, missions[idx].target_pos, safe_self)) {
                        safe_self = Move::noop(ship.id);
                    }
                }
                Vec2 self_vel = (safe_self.type == MoveType::Thrust)
                                    ? Vec2::from_polar(safe_self.thrust, safe_self.angle)
                                    : Vec2{0.0, 0.0};
                if (!grid.is_safe_move(st, ship.id, ship.pos, self_vel, false)) {
                    safe_self = Move::noop(ship.id);
                    self_vel = {0.0, 0.0};
                }
                planned_moves[idx] = safe_self;
                was_combat_step[idx] = false;
                grid.add_committed(idx, ship.id, ship.pos, self_vel, false, false);
                decided[idx] = true;
                continue;
            }

            Vec2 vel = (chosen.type == MoveType::Thrust)
                           ? Vec2::from_polar(chosen.thrust, chosen.angle)
                           : Vec2{0.0, 0.0};
            planned_moves[idx] = chosen;
            was_combat_step[idx] = is_combat_step;
            grid.add_committed(idx, ship.id, ship.pos, vel, is_combat_step, false);
            if (is_combat_step) {
                cctx.record_friendly_shot(st, ship.pos, vel, 1.0);
            }
            decided[idx] = true;
        }

        // 6b. Pass-2 Coordinate-Ascent Joint Combat Refinement!
        // Now that ALL friendly ships have committed Pass-1 trajectories, re-optimize front-line combat ships
        // with exact knowledge of every ally's trajectory & focus-fire damage!
        if (st.elapsed_ms() < 600.0) {
            for (int idx : order) {
                if (!was_combat_step[idx]) continue;
                if (nearest_enemy_d[idx] > 16.5) continue;
                if (st.elapsed_ms() > 750.0) break;

                const auto& ship = st.my_ships[idx];
                int prev_cidx = grid.committed_idx_by_my_idx[idx];
                if (prev_cidx == -1) continue;
                Vec2 old_vel = grid.committed[prev_cidx].vel;
                Move old_mv = planned_moves[idx];

                // Uncommit self temporarily
                cctx.record_friendly_shot(st, ship.pos, old_vel, -1.0);
                grid.uncommit(idx);

                bool found2 = false;
                Move new_mv = compute_combat_move(st, grid, cctx, ship, missions[idx], true, &found2);
                if (!found2) {
                    new_mv = old_mv;
                }
                Vec2 new_vel = (new_mv.type == MoveType::Thrust)
                                   ? Vec2::from_polar(new_mv.thrust, new_mv.angle)
                                   : Vec2{0.0, 0.0};
                if (!grid.is_safe_move(st, ship.id, ship.pos, new_vel, true)) {
                    new_mv = old_mv;
                    new_vel = old_vel;
                }

                planned_moves[idx] = new_mv;
                grid.add_committed(idx, ship.id, ship.pos, new_vel, true, false);
                cctx.record_friendly_shot(st, ship.pos, new_vel, 1.0);
            }
        }

        // Final invariant check: ensure zero pairwise friendly collisions before emitting moves!
        for (int pass = 0; pass < 3; ++pass) {
            bool any_fix = false;
            for (int i = 0; i < n_my; ++i) {
                if (planned_moves[i].type != MoveType::Thrust) continue;
                Vec2 vi = Vec2::from_polar(planned_moves[i].thrust, planned_moves[i].angle);
                // Temporarily uncommit i and check against all others
                grid.uncommit(i);
                bool ok = grid.is_safe_move(st, st.my_ships[i].id, st.my_ships[i].pos, vi, false);
                if (!ok) {
                    planned_moves[i] = Move::noop(st.my_ships[i].id);
                    vi = {0.0, 0.0};
                    any_fix = true;
                }
                grid.add_committed(i, st.my_ships[i].id, st.my_ships[i].pos, vi, was_combat_step[i], false);
            }
            if (!any_fix) break;
        }

        // Emit all non-noop planned moves
        for (int i = 0; i < n_my; ++i) {
            if (planned_moves[i].type != MoveType::Noop) {
                moves.push_back(planned_moves[i]);
            }
        }

        // Update hysteresis memory
        std::unordered_map<int, int> next_planet_mem;
        std::unordered_map<int, int> next_target_mem;
        for (int i = 0; i < n_my; ++i) {
            if (missions[i].target_planet_id != -1) {
                next_planet_mem[st.my_ships[i].id] = missions[i].target_planet_id;
            }
            if (missions[i].target_enemy_id != -1) {
                next_target_mem[st.my_ships[i].id] = missions[i].target_enemy_id;
            }
        }
        st.ship_last_planet = std::move(next_planet_mem);
        st.ship_last_target = std::move(next_target_mem);

        return moves;
    }

private:
    static double min_enemy_combat_dist(const GameState& st, const Vec2& p) {
        double md = 9999.0;
        for (const auto& e : st.enemy_ships) {
            if (!e.is_combat_ready()) continue;
            double d = p.dist(e.pos);
            if (d < md) md = d;
        }
        return md;
    }

    static int turns_to_dock_range(const Vec2& ship_pos, const Planet& pl) {
        double d_edge = ship_pos.dist(pl.pos) - pl.radius;
        if (d_edge <= DOCK_RANGE_SAFE) return 0;
        return static_cast<int>(std::ceil((d_edge - DOCK_RANGE_SAFE) / static_cast<double>(MAX_SPEED)));
    }

    static Vec2 pick_safest_corner(const GameState& st) {
        Vec2 corners[4] = {
            {2.0, 2.0},
            {st.width - 2.0, 2.0},
            {2.0, st.height - 2.0},
            {st.width - 2.0, st.height - 2.0}
        };
        Vec2 best = corners[0];
        double best_score = -1e18;
        for (const auto& c : corners) {
            double md = 9999.0;
            for (const auto& e : st.enemy_ships) {
                md = std::min(md, c.dist(e.pos));
            }
            if (md > best_score) {
                best_score = md;
                best = c;
            }
        }
        return best;
    }

    void update_2p_opening_state(GameState& st, int my_undocked, int my_docked,
                                 int enemy_combat, int enemy_docked) {
        if (st.is_4p_game()) {
            st.rush_mode_active = false;
            st.enemy_rush_detected = false;
            return;
        }

        if (st.turn == 0) {
            if (st.initial_min_enemy_dist <= rush_dist_threshold_2p) {
                st.rush_mode_active = true;
            }
        }

        if (st.rush_mode_active) {
            if (st.turn >= 28 || st.my_ships.size() >= 6 || st.enemy_ships.empty()) {
                st.rush_mode_active = false;
            } else if (st.turn >= 16 && enemy_docked == 0 && enemy_combat <= my_undocked && my_docked == 0) {
                st.rush_mode_active = false;
                st.rush_aborted = true;
            }
        }

        st.enemy_rush_detected = false;
        if (!st.rush_mode_active && st.turn >= 1 && st.turn <= 24 &&
            enemy_docked <= 1 && st.my_ships.size() <= 6 && !st.my_ships.empty()) {
            Vec2 my_center{0.0, 0.0};
            for (const auto& s : st.my_ships) my_center += s.pos;
            my_center = my_center / static_cast<double>(st.my_ships.size());

            int rushing_enemies = 0;
            for (const auto& e : st.enemy_ships) {
                if (!e.is_combat_ready()) continue;
                double d = e.pos.dist(my_center);
                if (d < (enemy_docked == 0 ? 85.0 : 58.0)) {
                    Vec2 to_us = (my_center - e.pos).normalized();
                    double closing = e.obs_vel.dot(to_us);
                    if (closing > 3.5 || d < 42.0) {
                        rushing_enemies++;
                    }
                }
            }
            if (rushing_enemies >= 2 && enemy_combat >= my_undocked) {
                st.enemy_rush_detected = true;
            }
        }
    }

    // Exact joint production-maximizing opening assignment for the initial 3 ships!
    bool assign_exact_opening(const GameState& st, CollisionGrid& grid,
                              std::vector<bool>& decided,
                              std::vector<ShipMission>& missions,
                              std::vector<int>& pl_free_slots,
                              std::vector<Move>& planned_moves) {
        // Ensure all 3 ships are unassigned
        for (int i = 0; i < 3; ++i) {
            if (decided[i] || missions[i].type != MissionType::None) return false;
        }

        Vec2 my_center = (st.my_ships[0].pos + st.my_ships[1].pos + st.my_ships[2].pos) / 3.0;
        Vec2 map_center{st.width * 0.5, st.height * 0.5};
        double min_dim = static_cast<double>(std::min(st.width, st.height));
        Vec2 my_spawn = st.spawn_centers[st.my_id];

        // Gather top candidate safe planets
        struct CandPl {
            int pl_idx;
            double base_rank;
            double safety_score;
        };
        std::vector<CandPl> cands;
        for (int p = 0; p < static_cast<int>(st.planets.size()); ++p) {
            const auto& pl = st.planets[p];
            if (pl_free_slots[p] <= 0) continue;
            if (pl.owned && pl.owner != st.my_id) continue;

            double d_us = std::max(0.0, my_center.dist(pl.pos) - pl.radius - 3.6);
            double d_ec = min_enemy_combat_dist(st, pl.pos) - pl.radius;
            if (d_ec < 22.0) continue;

            double safety = 0.0;
            if (d_ec < 55.0) safety -= (55.0 - d_ec) * (st.is_4p_active() ? 1.1 : 0.5);
            if (st.is_4p_active()) {
                double dc = pl.pos.dist(map_center);
                if (dc < min_dim * 0.28) {
                    safety -= center_avoid_penalty_4p * (1.0 - dc / (min_dim * 0.28));
                }
                double min_other = 9999.0;
                for (int pid = 0; pid < 4; ++pid) {
                    if (pid == st.my_id || st.player_ship_counts[pid] == 0) continue;
                    min_other = std::min(min_other, pl.pos.dist(st.spawn_centers[pid]));
                }
                double ds = pl.pos.dist(my_spawn);
                if (ds < min_other) safety += std::min(14.0, (min_other - ds) * 0.22);
                else safety -= std::min(20.0, (ds - min_other) * 0.30);
            }
            cands.push_back({p, d_us - safety * 0.6, safety});
        }
        if (cands.empty()) return false;

        std::sort(cands.begin(), cands.end(), [](const CandPl& a, const CandPl& b) {
            return a.base_rank < b.base_rank;
        });
        int K = std::min(static_cast<int>(cands.size()), 7);

        // Precompute exact turns-to-dock for ship i -> cand c
        int t_dock[3][7];
        double raw_d[3][7];
        for (int i = 0; i < 3; ++i) {
            for (int c = 0; c < K; ++c) {
                const auto& pl = st.planets[cands[c].pl_idx];
                t_dock[i][c] = turns_to_dock_range(st.my_ships[i].pos, pl);
                raw_d[i][c] = std::max(0.0, st.my_ships[i].pos.dist(pl.pos) - pl.radius - 3.6);
            }
        }

        // Enumerate all K^3 <= 343 joint assignments and simulate exact 28-turn ship production!
        double best_val = -1e18;
        int best_a[3] = {-1, -1, -1};

        for (int a0 = 0; a0 < K; ++a0) {
            for (int a1 = 0; a1 < K; ++a1) {
                for (int a2 = 0; a2 < K; ++a2) {
                    int assign[3] = {a0, a1, a2};
                    int used[7] = {0, 0, 0, 0, 0, 0, 0};
                    bool ok = true;
                    for (int i = 0; i < 3; ++i) {
                        used[assign[i]]++;
                        if (used[assign[i]] > pl_free_slots[cands[assign[i]].pl_idx]) {
                            ok = false;
                            break;
                        }
                    }
                    if (!ok) continue;

                    // Simulate exact ship production WITH SELF-REPLICATION over horizon H = 30 turns!
                    // When a planet with free spots spawns a ship at turn t, that ship docks at turn t (0 travel!)
                    // and begins producing at t + DOCK_TURNS!
                    double prod_score = 0.0;
                    double safety_sum = 0.0;
                    double dist_sum = 0.0;

                    for (int c = 0; c < K; ++c) {
                        if (used[c] == 0) continue;
                        const auto& pl = st.planets[cands[c].pl_idx];
                        int prod = pl.current_production;
                        int spots_left = pl.docking_spots - used[c];
                        int self_dock_ready[36] = {};
                        int extra_active = 0;

                        for (int t = 0; t <= 30; ++t) {
                            extra_active += self_dock_ready[t];
                            int active = extra_active;
                            for (int i = 0; i < 3; ++i) {
                                if (assign[i] == c && t >= t_dock[i][c] + DOCK_TURNS) {
                                    active++;
                                }
                            }
                            prod += active * BASE_PRODUCTIVITY;
                            while (prod >= PRODUCTION_PER_SHIP) {
                                prod -= PRODUCTION_PER_SHIP;
                                prod_score += 125.0 * std::pow(0.952, t);
                                if (spots_left > 0) {
                                    spots_left--;
                                    if (t + DOCK_TURNS <= 30) {
                                        self_dock_ready[t + DOCK_TURNS]++;
                                    }
                                }
                            }
                        }
                        prod_score += (prod / static_cast<double>(PRODUCTION_PER_SHIP)) * 30.0;
                        prod_score += std::min(spots_left, 3) * 5.0;
                    }

                    for (int i = 0; i < 3; ++i) {
                        safety_sum += cands[assign[i]].safety_score * 1.4;
                        dist_sum += raw_d[i][assign[i]] * 0.45;
                        // Hysteresis with previous turn
                        auto it = st.ship_last_planet.find(st.my_ships[i].id);
                        if (it != st.ship_last_planet.end() && it->second == st.planets[cands[assign[i]].pl_idx].id) {
                            prod_score += 4.0;
                        }
                    }

                    double total_val = prod_score + safety_sum - dist_sum;
                    if (total_val > best_val) {
                        best_val = total_val;
                        best_a[0] = a0; best_a[1] = a1; best_a[2] = a2;
                    }
                }
            }
        }

        if (best_a[0] == -1) return false;

        std::vector<std::vector<Vec2>> reserved_pts(st.planets.size());
        for (int i = 0; i < 3; ++i) {
            int pidx = cands[best_a[i]].pl_idx;
            const auto& pl = st.planets[pidx];
            const auto& s = st.my_ships[i];
            if (s.can_dock(pl.pos, pl.radius)) {
                planned_moves[i] = Move::dock_cmd(s.id, pl.id);
                grid.add_committed(i, s.id, s.pos, {0.0, 0.0}, false, true);
                decided[i] = true;
                missions[i].type = MissionType::Dock;
                missions[i].target_planet_id = pl.id;
                reserved_pts[pidx].push_back(s.pos);
            } else {
                Vec2 dock_pt = compute_dock_point(st, pl, s.pos, reserved_pts[pidx]);
                missions[i].type = MissionType::Dock;
                missions[i].target_planet_id = pl.id;
                missions[i].target_pos = dock_pt;
                missions[i].priority = 70;
                reserved_pts[pidx].push_back(dock_pt);
            }
            pl_free_slots[pidx]--;
        }
        return true;
    }

    void assign_2p_rush_missions(GameState& st, std::vector<bool>& decided,
                                 std::vector<ShipMission>& missions,
                                 std::vector<int>& pl_free_slots,
                                 int enemy_docked_cnt) {
        (void)pl_free_slots;
        Vec2 target_pt{st.width * 0.5, st.height * 0.5};
        int best_eid = -1;
        double best_score = 1e18;

        Vec2 my_center{0.0, 0.0};
        int cnt = 0;
        for (const auto& s : st.my_ships) {
            if (s.is_undocked()) { my_center += s.pos; cnt++; }
        }
        if (cnt > 0) my_center = my_center / static_cast<double>(cnt);

        for (const auto& e : st.enemy_ships) {
            double sc = e.pos.dist(my_center);
            if (e.is_immobile()) sc -= 35.0;
            if (sc < best_score) {
                best_score = sc;
                best_eid = e.id;
                target_pt = e.pos;
            }
        }

        int peel_idx = -1;
        int peel_pl = -1;
        if (enemy_docked_cnt == 0 && st.turn >= 10 && cnt >= 3 &&
            cnt > static_cast<int>(st.enemy_ships.size())) {
            double best_d = 1e18;
            for (int i = 0; i < static_cast<int>(st.my_ships.size()); ++i) {
                if (decided[i]) continue;
                for (int p = 0; p < static_cast<int>(st.planets.size()); ++p) {
                    const auto& pl = st.planets[p];
                    if (pl.owned && pl.owner != st.my_id) continue;
                    if (pl.is_full()) continue;
                    double d = st.my_ships[i].pos.dist(pl.pos) - pl.radius;
                    if (d < best_d && min_enemy_combat_dist(st, pl.pos) > 26.0) {
                        best_d = d;
                        peel_idx = i;
                        peel_pl = p;
                    }
                }
            }
        }

        for (int i = 0; i < static_cast<int>(st.my_ships.size()); ++i) {
            if (decided[i]) continue;
            if (i == peel_idx && peel_pl != -1) {
                const auto& pl = st.planets[peel_pl];
                missions[i].type = MissionType::Dock;
                missions[i].target_planet_id = pl.id;
                missions[i].target_pos = compute_dock_point(st, pl, st.my_ships[i].pos, {});
                missions[i].priority = 60;
                continue;
            }
            missions[i].type = MissionType::Rush;
            missions[i].target_enemy_id = best_eid;
            missions[i].target_pos = target_pt;
            missions[i].priority = 85;
        }
    }

    void assign_defense_missions(const GameState& st, const std::vector<bool>& decided,
                                 std::vector<ShipMission>& missions) {
        int n_my = static_cast<int>(st.my_ships.size());

        struct Threat {
            int enemy_idx;
            double urgency;
            Vec2 planet_pos;
        };
        std::vector<Threat> threats;

        for (const auto& pl : st.planets) {
            if (!pl.owned || pl.owner != st.my_id || pl.docked_ships.empty()) continue;
            double alert_r = pl.radius + 36.0;
            for (int ei = 0; ei < static_cast<int>(st.enemy_ships.size()); ++ei) {
                const auto& e = st.enemy_ships[ei];
                if (!e.is_combat_ready()) continue;
                double d = e.pos.dist(pl.pos) - pl.radius;
                if (d > alert_r) continue;
                Vec2 to_pl = (pl.pos - e.pos).normalized();
                double closing = e.obs_vel.dot(to_pl);
                if (d < 22.0 || closing > 1.0) {
                    double urg = d - closing * 2.0 - static_cast<double>(pl.docked_ships.size()) * 2.5;
                    threats.push_back({ei, urg, pl.pos});
                }
            }
        }

        if (threats.empty()) return;

        std::sort(threats.begin(), threats.end(), [](const Threat& a, const Threat& b) {
            return a.urgency < b.urgency;
        });

        std::vector<bool> enemy_handled(st.enemy_ships.size(), false);
        for (const auto& th : threats) {
            if (enemy_handled[th.enemy_idx]) continue;
            enemy_handled[th.enemy_idx] = true;

            const auto& e = st.enemy_ships[th.enemy_idx];
            int needed = (e.pos.dist(th.planet_pos) < 22.0) ? 2 : 1;
            if (st.enemy_rush_detected) needed = 3;

            for (int k = 0; k < needed; ++k) {
                int best_s = -1;
                double best_d = 46.0;
                for (int i = 0; i < n_my; ++i) {
                    if (decided[i] || missions[i].type != MissionType::None) continue;
                    double d = st.my_ships[i].pos.dist(e.pos);
                    if (d < best_d) {
                        best_d = d;
                        best_s = i;
                    }
                }
                if (best_s != -1) {
                    missions[best_s].type = MissionType::Defend;
                    missions[best_s].target_enemy_id = e.id;
                    missions[best_s].target_pos = e.pos + e.pred_vel * 0.5;
                    missions[best_s].priority = 95;
                }
            }
        }
    }

    bool is_planet_safe_to_dock(const GameState& st, const Planet& pl, const Ship& ship) const {
        if (st.enemy_rush_detected) return false;

        double pl_min_ec = 9999.0;
        int enemy_near_pl = 0;
        for (const auto& e : st.enemy_ships) {
            if (!e.is_combat_ready()) continue;
            double d = e.pos.dist(pl.pos) - pl.radius;
            if (d < pl_min_ec) pl_min_ec = d;
            if (d < 34.0) enemy_near_pl++;
        }

        if (enemy_near_pl == 0) return true;

        int ally_guards = 0;
        for (const auto& a : st.my_ships) {
            if (a.id == ship.id || !a.is_combat_ready()) continue;
            double d = a.pos.dist(pl.pos) - pl.radius;
            if (d < 30.0) ally_guards++;
        }

        double ship_min_ec = min_enemy_combat_dist(st, ship.pos);
        if (ship_min_ec < 19.0 && ally_guards <= enemy_near_pl) return false;

        if (pl_min_ec < 23.0 && ally_guards < enemy_near_pl + 1) return false;
        if (pl_min_ec < 30.0 && ally_guards < enemy_near_pl) return false;

        return true;
    }

    void assign_dock_missions(const GameState& st, CollisionGrid& grid,
                              std::vector<bool>& decided,
                              std::vector<ShipMission>& missions,
                              std::vector<int>& pl_free_slots,
                              std::vector<Move>& planned_moves,
                              int my_undocked_cnt,
                              int my_docked_cnt,
                              int enemy_combat_cnt) {
        if (st.enemy_rush_detected) return;

        int n_my = static_cast<int>(st.my_ships.size());
        int n_pl = static_cast<int>(st.planets.size());
        int rem_turns = std::max(0, MAX_TURNS - st.turn);

        int non_my_planets = 0;
        for (const auto& pl : st.planets) {
            if (!pl.owned || pl.owner != st.my_id) non_my_planets++;
        }
        bool going_for_all_planets = (non_my_planets <= 3 &&
                                      n_my > static_cast<int>(st.enemy_ships.size()) * 2);

        int available_undocked = 0;
        for (int i = 0; i < n_my; ++i) {
            if (!decided[i] && missions[i].type == MissionType::None) available_undocked++;
        }
        if (available_undocked == 0) return;

        // Smooth expansion budget: balanced booming + conquering in 4P and 2P
        int max_dockers = available_undocked;
        if (n_my > 14) {
            double combat_share = st.is_4p_active()
                                      ? ((my_docked_cnt < 28) ? 0.28 : 0.38)
                                      : 0.44;
            if (!st.is_4p_active() && my_docked_cnt > 30) combat_share += 0.14;
            int min_combat_reserve = std::max(3, static_cast<int>(available_undocked * combat_share));
            if (!st.is_4p_active()) {
                min_combat_reserve = std::min(min_combat_reserve, std::max(3, enemy_combat_cnt));
            }
            max_dockers = std::max(1, available_undocked - min_combat_reserve);
            if (my_undocked_cnt > enemy_combat_cnt + 10) {
                max_dockers = std::max(max_dockers, available_undocked * 70 / 100);
            }
        } else if (!st.is_4p_active() && st.turn >= 14 && my_docked_cnt >= 4 && available_undocked >= 2) {
            // 2P Early Raider: once our initial economy is rolling, send at least 1 ship to punish enemy dockers!
            int enemy_docked = static_cast<int>(st.enemy_ships.size()) - enemy_combat_cnt;
            if (enemy_docked >= 2) {
                max_dockers = std::min(max_dockers, available_undocked - 1);
            }
        }
        // Anti-stagnation: if we have < 10 docked ships early/mid-game, never drop below 2-3 dockers!
        if (my_docked_cnt < 10 && st.turn < 75 && available_undocked >= 3) {
            max_dockers = std::max(max_dockers, std::min(3, available_undocked - 1));
        }

        Vec2 map_center{st.width * 0.5, st.height * 0.5};
        double min_dim = static_cast<double>(std::min(st.width, st.height));
        Vec2 my_spawn = st.spawn_centers[st.my_id];

        std::vector<double> pl_bonus(n_pl, 0.0);
        std::vector<bool> pl_eligible(n_pl, false);

        for (int p = 0; p < n_pl; ++p) {
            const auto& pl = st.planets[p];
            if (pl_free_slots[p] <= 0) continue;
            if (pl.owned && pl.owner != st.my_id) continue;

            if (!going_for_all_planets && rem_turns <= 17) {
                int future_prod = pl.current_production +
                                  (static_cast<int>(pl.docked_ships.size()) + 1) * BASE_PRODUCTIVITY * std::max(0, rem_turns - DOCK_TURNS);
                if (future_prod < PRODUCTION_PER_SHIP) continue;
            }

            pl_eligible[p] = true;

            double bonus = 0.0;
            bonus += std::min(pl.docking_spots, 6) * 2.8;
            // Self-replication bonus: large planets let spawned ships dock in 0 turns!
            if (pl.docking_spots >= 4 && st.turn < 45) bonus += 3.5;

            // Cluster density bonus: value planets near other safe unowned/friendly planets
            int nearby_free_spots = 0;
            for (int q = 0; q < n_pl; ++q) {
                if (q == p) continue;
                const auto& o = st.planets[q];
                if (o.owned && o.owner != st.my_id) continue;
                if (pl.pos.dist2(o.pos) < 38.0 * 38.0) {
                    nearby_free_spots += o.free_spots();
                }
            }
            bonus += std::min(nearby_free_spots, 10) * 0.45;

            if (pl.owned && pl.owner == st.my_id) {
                bonus += 4.5;
                if (st.turn < 18) bonus += 4.0;
            }

            double d_ec = min_enemy_combat_dist(st, pl.pos) - pl.radius;
            if (d_ec < 55.0) {
                bonus -= (55.0 - d_ec) * (st.is_4p_active() ? 0.85 : 0.45);
            }

            if (st.is_4p_active()) {
                double d_center = pl.pos.dist(map_center);
                if (st.turn < 42 && d_center < min_dim * 0.28) {
                    bonus -= center_avoid_penalty_4p * (1.0 - d_center / (min_dim * 0.28));
                }
                double d_spawn = pl.pos.dist(my_spawn);
                double min_other_spawn = 9999.0;
                for (int pid = 0; pid < 4; ++pid) {
                    if (pid == st.my_id || st.player_ship_counts[pid] == 0) continue;
                    min_other_spawn = std::min(min_other_spawn, pl.pos.dist(st.spawn_centers[pid]));
                }
                if (d_spawn < min_other_spawn) {
                    bonus += std::min(14.0, (min_other_spawn - d_spawn) * 0.22);
                } else {
                    bonus -= std::min(16.0, (d_spawn - min_other_spawn) * 0.25);
                }
            }

            pl_bonus[p] = bonus;
        }

        // First: ships ALREADY inside a safe eligible planet's dock range -> instant Dock!
        std::vector<std::vector<Vec2>> reserved_pts(n_pl);
        int assigned_dockers = 0;

        for (int i = 0; i < n_my; ++i) {
            if (decided[i] || missions[i].type != MissionType::None) continue;
            const auto& s = st.my_ships[i];
            int best_p = -1;
            double best_b = -1e18;
            for (int p = 0; p < n_pl; ++p) {
                if (!pl_eligible[p] || pl_free_slots[p] <= 0) continue;
                const auto& pl = st.planets[p];
                if (!s.can_dock(pl.pos, pl.radius)) continue;
                if (!is_planet_safe_to_dock(st, pl, s)) continue;
                if (pl_bonus[p] > best_b) {
                    best_b = pl_bonus[p];
                    best_p = p;
                }
            }
            if (best_p != -1) {
                const auto& pl = st.planets[best_p];
                planned_moves[i] = Move::dock_cmd(s.id, pl.id);
                grid.add_committed(i, s.id, s.pos, {0.0, 0.0}, false, true);
                decided[i] = true;
                missions[i].type = MissionType::Dock;
                missions[i].target_planet_id = pl.id;
                pl_free_slots[best_p]--;
                reserved_pts[best_p].push_back(s.pos);
                assigned_dockers++;
            }
        }

        if (assigned_dockers >= max_dockers) return;

        struct PairCand {
            double cost;
            int ship_idx;
            int pl_idx;
        };
        std::vector<PairCand> pairs;
        pairs.reserve(available_undocked * n_pl);

        for (int i = 0; i < n_my; ++i) {
            if (decided[i] || missions[i].type != MissionType::None) continue;
            const auto& s = st.my_ships[i];
            int last_pl = -1;
            auto it = st.ship_last_planet.find(s.id);
            if (it != st.ship_last_planet.end()) last_pl = it->second;

            for (int p = 0; p < n_pl; ++p) {
                if (!pl_eligible[p] || pl_free_slots[p] <= 0) continue;
                const auto& pl = st.planets[p];
                if (!is_planet_safe_to_dock(st, pl, s)) continue;

                int turns = turns_to_dock_range(s.pos, pl);
                double raw_d = std::max(0.0, s.pos.dist(pl.pos) - pl.radius - 3.6);
                if (st.turn > 20 && raw_d > 110.0 && !going_for_all_planets) continue;

                // Turn-quantized travel cost!
                double cost = turns * 6.5 + raw_d * 0.12 - pl_bonus[p];
                if (pl.id == last_pl) cost -= 5.0;

                pairs.push_back({cost, i, p});
            }
        }

        std::sort(pairs.begin(), pairs.end(), [](const PairCand& a, const PairCand& b) {
            return a.cost < b.cost;
        });

        for (const auto& pc : pairs) {
            if (assigned_dockers >= max_dockers) break;
            if (decided[pc.ship_idx] || missions[pc.ship_idx].type != MissionType::None) continue;
            if (pl_free_slots[pc.pl_idx] <= 0) continue;

            const auto& pl = st.planets[pc.pl_idx];
            const auto& s = st.my_ships[pc.ship_idx];

            Vec2 dock_pt = compute_dock_point(st, pl, s.pos, reserved_pts[pc.pl_idx]);
            missions[pc.ship_idx].type = MissionType::Dock;
            missions[pc.ship_idx].target_planet_id = pl.id;
            missions[pc.ship_idx].target_pos = dock_pt;
            missions[pc.ship_idx].priority = (s.pos.dist(pl.pos) <= pl.radius + DOCK_RANGE_SAFE + MAX_SPEED) ? 75 : 40;

            pl_free_slots[pc.pl_idx]--;
            reserved_pts[pc.pl_idx].push_back(dock_pt);
            assigned_dockers++;
        }
    }

    void assign_offense_missions(const GameState& st, const std::vector<bool>& decided,
                                 std::vector<ShipMission>& missions) {
        if (st.enemy_ships.empty()) return;

        int n_my = static_cast<int>(st.my_ships.size());
        int n_en = static_cast<int>(st.enemy_ships.size());

        int leader_id = -1;
        int leader_ships = -1;
        for (int p = 0; p < 4; ++p) {
            if (p == st.my_id) continue;
            if (st.player_ship_counts[p] > leader_ships) {
                leader_ships = st.player_ship_counts[p];
                leader_id = p;
            }
        }

        std::vector<int> enemy_defenders(n_en, 0);
        for (int i = 0; i < n_en; ++i) {
            if (!st.enemy_ships[i].is_immobile()) continue;
            int defs = 0;
            for (int j = 0; j < n_en; ++j) {
                if (st.enemy_ships[j].is_combat_ready() &&
                    st.enemy_ships[j].owner == st.enemy_ships[i].owner &&
                    st.enemy_ships[i].pos.dist2(st.enemy_ships[j].pos) < 24.0 * 24.0) {
                    defs++;
                }
            }
            enemy_defenders[i] = defs;
        }

        std::vector<double> dist_to_my_planets(n_en, 9999.0);
        for (int i = 0; i < n_en; ++i) {
            for (const auto& pl : st.planets) {
                if (pl.owned && pl.owner == st.my_id) {
                    dist_to_my_planets[i] = std::min(dist_to_my_planets[i],
                                                     st.enemy_ships[i].pos.dist(pl.pos));
                }
            }
        }

        // Count local nearby enemy combat ships around each enemy combat ship (prefer soft targets in 4P!)
        std::vector<int> enemy_cluster_size(n_en, 0);
        if (st.is_4p_active()) {
            for (int i = 0; i < n_en; ++i) {
                if (!st.enemy_ships[i].is_combat_ready()) continue;
                int c = 0;
                for (int j = 0; j < n_en; ++j) {
                    if (st.enemy_ships[j].is_combat_ready() &&
                        st.enemy_ships[j].owner == st.enemy_ships[i].owner &&
                        st.enemy_ships[i].pos.dist2(st.enemy_ships[j].pos) < 18.0 * 18.0) {
                        c++;
                    }
                }
                enemy_cluster_size[i] = c;
            }
        }

        std::vector<int> assigned_to_enemy(n_en, 0);

        for (int i = 0; i < n_my; ++i) {
            if (decided[i] || missions[i].type != MissionType::None) continue;
            const auto& s = st.my_ships[i];

            int last_tgt = -1;
            auto it = st.ship_last_target.find(s.id);
            if (it != st.ship_last_target.end()) last_tgt = it->second;

            int best_ei = -1;
            double best_cost = 1e18;

            for (int ei = 0; ei < n_en; ++ei) {
                const auto& e = st.enemy_ships[ei];
                double d = s.pos.dist(e.pos);
                double cost = d;

                if (e.is_immobile()) {
                    cost -= 28.0;
                    if (enemy_defenders[ei] == 0) cost -= (st.is_4p_active() ? 32.0 : 22.0);
                    else if (enemy_defenders[ei] == 1) cost -= (st.is_4p_active() ? 15.0 : 10.0);
                    if (e.status == DockingStatus::Docking) cost -= 10.0;
                    if (assigned_to_enemy[ei] >= 2 && enemy_defenders[ei] == 0) {
                        cost += (assigned_to_enemy[ei] - 1) * 20.0;
                    }
                } else {
                    if (dist_to_my_planets[ei] < 55.0) {
                        cost -= (55.0 - dist_to_my_planets[ei]) * (st.is_4p_active() ? 0.50 : 0.28);
                    } else if (st.is_4p_active()) {
                        // Gently prefer softer enemy flanks over distant heavy 3-way meat grinders
                        cost += enemy_cluster_size[ei] * 2.5;
                    }
                    if (assigned_to_enemy[ei] >= 1 && assigned_to_enemy[ei] <= 4) {
                        cost -= 6.5;
                    } else if (assigned_to_enemy[ei] > 6) {
                        cost += (assigned_to_enemy[ei] - 6) * 8.0;
                    }
                }

                if (e.health < MAX_SHIP_HEALTH) {
                    cost -= (MAX_SHIP_HEALTH - e.health) * 0.04;
                }

                if (st.is_4p_active() && e.owner == leader_id && d < 95.0) {
                    cost -= 8.0;
                }

                if (e.id == last_tgt) cost -= 4.5;

                if (cost < best_cost) {
                    best_cost = cost;
                    best_ei = ei;
                }
            }

            if (best_ei != -1) {
                const auto& e = st.enemy_ships[best_ei];
                assigned_to_enemy[best_ei]++;
                missions[i].target_enemy_id = e.id;
                if (e.is_immobile()) {
                    missions[i].target_pos = e.pos;
                    missions[i].type = MissionType::SnipeDocked;
                    missions[i].priority = 65;
                } else {
                    // Intercept-lead moving targets (cuts off kiting/fleeing ships cleanly!)
                    double lead_t = std::clamp(s.pos.dist(e.pos) / 14.0, 0.4, 2.2);
                    missions[i].target_pos = clamp_to_map(e.pos + e.pred_vel * lead_t, st.width, st.height, 1.5);
                    missions[i].type = MissionType::Attack;
                    missions[i].priority = 55;
                }
            }
        }
    }
};

} // namespace hyperion
