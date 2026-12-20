#pragma once

#include "physics.hpp"
#include "types.hpp"

#include <algorithm>
#include <cmath>
#include <vector>

namespace h2 {

enum class ShipRole {
    None = 0,
    Dock,
    Defend,
    Raid,
    Fight,
    Rally
};

struct ShipTask {
    ShipRole role = ShipRole::None;
    int target_planet_idx = -1;
    int target_ship_idx = -1;
    Vec2 target_pos;
    bool allow_ram = false;
    bool retreat_mode = false;
};

struct StrategyMemory {
    Vec2 initial_my_centroid;
    double initial_min_enemy_dist = 1e9;
    bool rush_alert = false;
};

inline Vec2 compute_dock_point(const Ship& s, const Planet& p, const std::vector<Vec2>& claimed_angles) {
    // Desired distance from center: p.radius + 3.4 (safely inside 4.5 dock range, well outside collision)
    double base_ang = std::atan2(s.pos.y - p.pos.y, s.pos.x - p.pos.x);
    double best_ang = base_ang;
    double best_score = -1e9;
    double dock_r = p.radius + 3.35;

    // Test offsets around base_ang to spread multiple ships cleanly around the planet
    static constexpr double OFFSETS[] = {0.0, 0.28, -0.28, 0.56, -0.56, 0.90, -0.90, 1.30, -1.30};
    for (double off : OFFSETS) {
        double ang = base_ang + off;
        double min_sep = 1e9;
        for (const Vec2& cp : claimed_angles) {
            double d = std::hypot(p.pos.x + dock_r * std::cos(ang) - cp.x,
                                  p.pos.y + dock_r * std::sin(ang) - cp.y);
            min_sep = std::min(min_sep, d);
        }
        double score = std::min(min_sep, 3.0) * 10.0 - std::abs(off) * 3.0;
        if (score > best_score) {
            best_score = score;
            best_ang = ang;
        }
    }
    return Vec2(p.pos.x + dock_r * std::cos(best_ang), p.pos.y + dock_r * std::sin(best_ang));
}

struct StrategicPlan {
    std::vector<ShipTask> tasks; // indexed by ship.idx in st.ships
    std::vector<int> undock_ship_indices;
};

inline StrategicPlan plan_strategy(const GameState& st, StrategyMemory& mem) {
    StrategicPlan plan;
    plan.tasks.resize(st.ships.size());

    const bool four_player_mode = (st.num_initial_players > 2 && st.alive_players > 2);
    const int my_total = (int)st.my_ship_indices.size();
    const int my_miners = (st.my_id >= 0 && st.my_id < 4) ? st.player_miner_counts[st.my_id] : 0;

    int max_enemy_miners = 0;
    int total_enemy_ships = (int)st.enemy_ship_indices.size();
    for (int p = 0; p < 4; ++p) {
        if (p != st.my_id) {
            max_enemy_miners = std::max(max_enemy_miners, st.player_miner_counts[p]);
        }
    }

    // Track Turn 1 geometry for early rush detection
    if (st.turn == 1 && !st.my_ship_indices.empty()) {
        Vec2 sum(0, 0);
        for (int idx : st.my_ship_indices) sum = sum + st.ships[idx].pos;
        mem.initial_my_centroid = sum / (double)st.my_ship_indices.size();
        mem.initial_min_enemy_dist = 1e9;
        for (int eidx : st.enemy_ship_indices) {
            mem.initial_min_enemy_dist = std::min(mem.initial_min_enemy_dist,
                                                  mem.initial_my_centroid.dist(st.ships[eidx].pos));
        }
    }

    // Precompute nearest enemy combat ship distance for each of our ships and each planet
    std::vector<double> ship_nearest_enemy_combat(st.ships.size(), 1e9);
    std::vector<int> ship_enemy_combat_18(st.ships.size(), 0);
    std::vector<int> ship_ally_combat_16(st.ships.size(), 0);

    for (int idx : st.my_ship_indices) {
        const Ship& s = st.ships[idx];
        for (int eidx : st.enemy_ship_indices) {
            const Ship& e = st.ships[eidx];
            if (e.docking_status != DockingStatus::Undocked) continue;
            double d = s.pos.dist(e.pos);
            ship_nearest_enemy_combat[idx] = std::min(ship_nearest_enemy_combat[idx], d);
            if (d <= 18.0) ship_enemy_combat_18[idx]++;
        }
        for (int aidx : st.my_ship_indices) {
            if (aidx == idx) continue;
            const Ship& a = st.ships[aidx];
            if (a.docking_status != DockingStatus::Undocked) continue;
            if (s.pos.dist(a.pos) <= 16.0) ship_ally_combat_16[idx]++;
        }
    }

    // Planet threat & safety metrics
    const int P = (int)st.planets.size();
    std::vector<int> planet_free_spots(P, 0);
    std::vector<double> planet_min_enemy_dist(P, 1e9);
    std::vector<int> planet_enemy_combat_24(P, 0);
    std::vector<int> planet_ally_combat_22(P, 0);
    std::vector<std::vector<Vec2>> planet_claimed_points(P);

    for (int pi = 0; pi < P; ++pi) {
        const Planet& pl = st.planets[pi];
        planet_free_spots[pi] = pl.free_spots;
        for (int eidx : st.enemy_ship_indices) {
            const Ship& e = st.ships[eidx];
            double d = pl.pos.dist(e.pos);
            planet_min_enemy_dist[pi] = std::min(planet_min_enemy_dist[pi], d);
            if (e.docking_status == DockingStatus::Undocked && d <= pl.radius + 24.0) {
                planet_enemy_combat_24[pi]++;
            }
        }
        for (int aidx : st.my_ship_indices) {
            const Ship& a = st.ships[aidx];
            if (a.docking_status == DockingStatus::Undocked && pl.pos.dist(a.pos) <= pl.radius + 22.0) {
                planet_ally_combat_22[pi]++;
            }
            if (a.docking_status != DockingStatus::Undocked && a.docked_planet == pl.id) {
                planet_claimed_points[pi].push_back(a.pos);
            }
        }
    }

    // Check early rush situation (Turns 1..16)
    bool early_rush_defense = false;
    bool early_rush_offense = false;
    if (!four_player_mode && st.turn <= 16 && my_total <= 5) {
        int close_enemy_combat = 0;
        int close_enemy_miners = 0;
        double min_e_dist = 1e9;
        double min_e_to_home = 1e9;
        for (int eidx : st.enemy_ship_indices) {
            const Ship& e = st.ships[eidx];
            min_e_to_home = std::min(min_e_to_home, e.pos.dist(mem.initial_my_centroid));
            for (int midx : st.my_ship_indices) {
                double d = e.pos.dist(st.ships[midx].pos);
                min_e_dist = std::min(min_e_dist, d);
                if (d < 46.0) {
                    if (e.docking_status == DockingStatus::Undocked) close_enemy_combat++;
                    else close_enemy_miners++;
                }
            }
        }
        bool enemy_crossing_mid = (min_e_to_home < mem.initial_min_enemy_dist * 0.55);
        if ((min_e_dist < 32.0 || (min_e_dist < 46.0 && enemy_crossing_mid)) && close_enemy_combat >= 2) {
            early_rush_defense = true;
        } else if (min_e_dist < 56.0 && close_enemy_miners >= 2 && close_enemy_combat == 0 && my_miners == 0) {
            early_rush_offense = true;
        }
    }

    // Decide conservative undocking (only late-game when planet won't finish another ship before turn 300)
    int remaining_turns = MAX_TURNS - st.turn;
    if (remaining_turns >= 6 && remaining_turns <= 13 && my_miners >= 6) {
        for (int idx : st.my_ship_indices) {
            const Ship& s = st.ships[idx];
            if (s.docking_status == DockingStatus::Docked && ship_nearest_enemy_combat[idx] > 20.0) {
                int pi = st.planet_index_by_id(s.docked_planet);
                if (pi >= 0) {
                    const Planet& pl = st.planets[pi];
                    int prod_rate = std::max(1, pl.my_docked) * BASE_PRODUCTIVITY;
                    int needed = PRODUCTION_PER_SHIP - pl.current_production;
                    int turns_to_next = (needed + prod_rate - 1) / prod_rate;
                    if (turns_to_next >= remaining_turns) {
                        plan.undock_ship_indices.push_back(idx);
                        break; // undock gradually
                    }
                }
            }
        }
    }

    // Collect undocked friendly ships
    std::vector<int> free_ships;
    for (int idx : st.my_ship_indices) {
        if (st.ships[idx].docking_status == DockingStatus::Undocked) {
            free_ships.push_back(idx);
        }
    }
    if (free_ships.empty()) return plan;

    std::vector<uint8_t> ship_assigned(st.ships.size(), 0);

    // -------------------------------------------------------------------------
    // Step 1: Urgent Defense of our Docked / Docking ships
    // -------------------------------------------------------------------------
    struct Threat {
        int enemy_idx;
        int threatened_ship_idx;
        double dist_to_miner;
        int enemy_cluster_size;
    };
    std::vector<Threat> threats;
    for (int eidx : st.enemy_ship_indices) {
        const Ship& e = st.ships[eidx];
        if (e.docking_status != DockingStatus::Undocked) continue;
        double best_d = 1e9;
        int best_miner = -1;
        for (int midx : st.my_ship_indices) {
            const Ship& m = st.ships[midx];
            if (m.docking_status == DockingStatus::Docked || m.docking_status == DockingStatus::Docking) {
                double d = e.pos.dist(m.pos);
                if (d < best_d) {
                    best_d = d;
                    best_miner = midx;
                }
            }
        }
        double defend_radius = four_player_mode ? 38.0 : 48.0;
        if (best_miner >= 0 && best_d < defend_radius) {
            int cluster = 0;
            for (int e2 : st.enemy_ship_indices) {
                if (st.ships[e2].docking_status == DockingStatus::Undocked &&
                    e.pos.dist(st.ships[e2].pos) <= 12.0) {
                    cluster++;
                }
            }
            threats.push_back({eidx, best_miner, best_d, cluster});
        }
    }

    std::sort(threats.begin(), threats.end(), [](const Threat& a, const Threat& b) {
        return a.dist_to_miner < b.dist_to_miner;
    });

    std::vector<int> enemy_targeted_count(st.ships.size(), 0);

    for (const Threat& th : threats) {
        int desired_defs = th.enemy_cluster_size + 1;
        if (enemy_targeted_count[th.enemy_idx] >= desired_defs) continue;
        int needed = desired_defs - enemy_targeted_count[th.enemy_idx];
        const Ship& enemy = st.ships[th.enemy_idx];
        const Ship& miner = st.ships[th.threatened_ship_idx];

        // Intercept point slightly between enemy and miner
        Vec2 dir = miner.pos - enemy.pos;
        double d = dir.norm();
        Vec2 intercept = (d > 4.0) ? (enemy.pos + dir * std::min(3.5 / d, 0.3)) : enemy.pos;

        // Sort available free ships by distance to intercept
        std::vector<std::pair<double, int>> cands;
        for (int sidx : free_ships) {
            if (ship_assigned[sidx]) continue;
            double sd = st.ships[sidx].pos.dist(intercept);
            if (sd < th.dist_to_miner + 35.0) {
                cands.push_back({sd, sidx});
            }
        }
        std::sort(cands.begin(), cands.end());

        for (int k = 0; k < (int)cands.size() && needed > 0; ++k) {
            int sidx = cands[k].second;
            ship_assigned[sidx] = 1;
            ShipTask& t = plan.tasks[sidx];
            t.role = ShipRole::Defend;
            t.target_ship_idx = th.enemy_idx;
            t.target_pos = intercept;
            enemy_targeted_count[th.enemy_idx]++;
            needed--;
        }
    }

    // -------------------------------------------------------------------------
    // Step 2: Determine Docking Budget
    // -------------------------------------------------------------------------
    int unassigned_free = 0;
    for (int sidx : free_ships) {
        if (!ship_assigned[sidx]) unassigned_free++;
    }

    int dock_budget = 0;
    if (early_rush_defense || early_rush_offense || st.turn > 258) {
        dock_budget = 0;
    } else if (st.turn <= 10 && my_total <= 5) {
        dock_budget = unassigned_free;
    } else {
        int miner_cap = four_player_mode ? 28 : 22;
        if (!four_player_mode && my_miners >= 12 && my_miners >= max_enemy_miners + 7) {
            // Strong economic lead in 2P: convert production into decisive combat fleet
            miner_cap = my_miners;
        }
        if (my_miners >= miner_cap) {
            dock_budget = 0;
        } else {
            // Keep a combat reserve once we have >5 ships so we actively raid/defend while expanding
            int combat_reserve = 0;
            if (my_total >= 6) {
                double reserve_frac = four_player_mode ? 0.28 : 0.35;
                combat_reserve = std::max(1, (int)std::floor(unassigned_free * reserve_frac));
                if (my_miners < 5) combat_reserve = std::min(combat_reserve, 1);
            }
            dock_budget = std::min(miner_cap - my_miners, std::max(0, unassigned_free - combat_reserve));
        }
    }

    // -------------------------------------------------------------------------
    // Step 3: Global Utility Assignment (DOCK vs RAID vs FIGHT)
    // -------------------------------------------------------------------------
    struct CandAssign {
        double utility;
        int ship_idx;
        ShipRole role;
        int target_idx; // planet_idx for Dock, ship_idx for Raid/Fight
    };
    std::vector<CandAssign> all_cands;
    all_cands.reserve(free_ships.size() * (P + 12));

    // Precompute enemy combat defenders near each enemy ship (14u immediate + 22u reinforcement)
    std::vector<int> enemy_defenders_14(st.ships.size(), 0);
    std::vector<int> enemy_defenders_22(st.ships.size(), 0);
    for (int eidx : st.enemy_ship_indices) {
        const Ship& e = st.ships[eidx];
        int cnt14 = 0;
        int cnt22 = 0;
        for (int e2 : st.enemy_ship_indices) {
            if (e2 == eidx) continue;
            const Ship& s2 = st.ships[e2];
            if (s2.docking_status == DockingStatus::Undocked) {
                double d = e.pos.dist(s2.pos);
                if (d <= 14.0) cnt14++;
                if (d <= 22.0) cnt22++;
            }
        }
        enemy_defenders_14[eidx] = cnt14;
        enemy_defenders_22[eidx] = cnt22;
    }

    const Vec2 map_center(st.width * 0.5, st.height * 0.5);

    for (int sidx : free_ships) {
        if (ship_assigned[sidx]) continue;
        const Ship& s = st.ships[sidx];

        bool safe_to_dock_here = (ship_nearest_enemy_combat[sidx] > 16.5) ||
                                 (ship_ally_combat_16[sidx] >= ship_enemy_combat_18[sidx] + 2 &&
                                  ship_nearest_enemy_combat[sidx] > 11.5);

        // A) DOCK options
        if (dock_budget > 0 && safe_to_dock_here) {
            for (int pi = 0; pi < P; ++pi) {
                const Planet& pl = st.planets[pi];
                if (pl.owned && pl.owner != st.my_id) continue;
                if (planet_free_spots[pi] <= 0) continue;
                if (planet_enemy_combat_24[pi] > planet_ally_combat_22[pi]) continue;

                double dist = s.pos.dist(pl.pos);
                double travel_turns = std::max(0.0, (dist - pl.radius - 4.2) / (double)MAX_SPEED);
                double util = 135.0 / (travel_turns + 2.5);

                if (physics::can_dock(s, pl)) {
                    util += 45.0; // Ready to dock right now!
                }
                if (pl.owned && pl.owner == st.my_id) {
                    util += 14.0; // Consolidate production for faster spawn!
                }
                util += 1.8 * pl.docking_spots;

                // Safety relative to enemy proximity
                double enemy_margin = planet_min_enemy_dist[pi] - dist;
                if (four_player_mode) {
                    util += std::clamp(enemy_margin * 0.55, -35.0, 20.0);
                    if (st.turn <= 20 && pl.pos.dist(map_center) < 34.0 && enemy_margin < 12.0) {
                        util -= 22.0; // Avoid contested center planets early in 4P
                    }
                } else {
                    if (enemy_margin < -8.0 && st.turn <= 15) {
                        util -= 25.0; // Don't race across map to enemy's home planet
                    }
                }

                all_cands.push_back({util, sidx, ShipRole::Dock, pi});
            }
        }

        // B) RAID enemy docked/docking ships
        for (int eidx : st.enemy_ship_indices) {
            const Ship& e = st.ships[eidx];
            if (e.docking_status == DockingStatus::Undocked) continue;
            double dist = s.pos.dist(e.pos);
            double travel_turns = dist / (double)MAX_SPEED;
            int defs = enemy_defenders_14[eidx];

            double base_val = (e.docking_status == DockingStatus::Docking) ? 145.0 : 115.0;
            base_val += (MAX_SHIP_HEALTH - e.health) * 0.2;
            double util = base_val / (travel_turns + 3.0 + 3.2 * defs);

            if (four_player_mode && defs >= 3 && dist > 45.0) {
                util *= 0.45;
            }
            all_cands.push_back({util, sidx, ShipRole::Raid, eidx});
        }

        // C) FIGHT enemy undocked ships
        for (int eidx : st.enemy_ship_indices) {
            const Ship& e = st.ships[eidx];
            if (e.docking_status != DockingStatus::Undocked) continue;
            double dist = s.pos.dist(e.pos);
            double travel_turns = dist / (double)MAX_SPEED;
            int defs = enemy_defenders_14[eidx];

            double base_val = 82.0 + (MAX_SHIP_HEALTH - e.health) * 0.18;
            if (early_rush_defense || early_rush_offense) base_val += 40.0;
            double util = base_val / (travel_turns + 3.5 + 1.5 * defs);

            if (four_player_mode && dist > 55.0 && defs >= 2) {
                util *= 0.5;
            }
            all_cands.push_back({util, sidx, ShipRole::Fight, eidx});
        }
    }

    std::sort(all_cands.begin(), all_cands.end(), [](const CandAssign& a, const CandAssign& b) {
        return a.utility > b.utility;
    });

    int docked_assigned = 0;
    for (const CandAssign& c : all_cands) {
        if (ship_assigned[c.ship_idx]) continue;

        if (c.role == ShipRole::Dock) {
            if (docked_assigned >= dock_budget) continue;
            if (planet_free_spots[c.target_idx] <= 0) continue;

            planet_free_spots[c.target_idx]--;
            docked_assigned++;
            ship_assigned[c.ship_idx] = 1;

            const Planet& pl = st.planets[c.target_idx];
            Vec2 dpt = compute_dock_point(st.ships[c.ship_idx], pl, planet_claimed_points[c.target_idx]);
            planet_claimed_points[c.target_idx].push_back(dpt);

            ShipTask& t = plan.tasks[c.ship_idx];
            t.role = ShipRole::Dock;
            t.target_planet_idx = c.target_idx;
            t.target_pos = dpt;
        } else {
            int eidx = c.target_idx;
            int max_attackers = std::max(2, enemy_defenders_14[eidx] + 2);
            if (enemy_targeted_count[eidx] >= max_attackers && total_enemy_ships > 3) continue;

            ship_assigned[c.ship_idx] = 1;
            enemy_targeted_count[eidx]++;

            ShipTask& t = plan.tasks[c.ship_idx];
            t.role = c.role;
            t.target_ship_idx = eidx;
            t.target_pos = st.ships[eidx].pos;
        }
    }

    // Fallback for any remaining unassigned free ships (e.g. due to saturation caps)
    for (int sidx : free_ships) {
        if (ship_assigned[sidx]) continue;
        const Ship& s = st.ships[sidx];
        double best_d = 1e9;
        int best_e = -1;
        for (int eidx : st.enemy_ship_indices) {
            double d = s.pos.dist(st.ships[eidx].pos);
            if (d < best_d) {
                best_d = d;
                best_e = eidx;
            }
        }
        if (best_e >= 0) {
            ShipTask& t = plan.tasks[sidx];
            t.role = (st.ships[best_e].docking_status == DockingStatus::Undocked) ? ShipRole::Fight : ShipRole::Raid;
            t.target_ship_idx = best_e;
            t.target_pos = st.ships[best_e].pos;
            ship_assigned[sidx] = 1;
        }
    }

    // -------------------------------------------------------------------------
    // Step 4: Squad Cohesion, Retreat, and Kamikaze Evaluation
    // -------------------------------------------------------------------------
    for (int sidx : free_ships) {
        ShipTask& t = plan.tasks[sidx];
        if (t.role == ShipRole::Dock || t.role == ShipRole::None) continue;

        const Ship& s = st.ships[sidx];

        // Count local combat strength around s and around target
        int local_allies = 1;
        for (int aidx : free_ships) {
            if (aidx == sidx) continue;
            if (plan.tasks[aidx].role == ShipRole::Dock) continue;
            if (s.pos.dist(st.ships[aidx].pos) <= 14.0) local_allies++;
        }

        int local_enemies = 0;
        int max_nearby_enemy_hp = 0;
        double nearest_e_dist = 1e9;
        int nearest_e_idx = -1;
        for (int eidx : st.enemy_ship_indices) {
            const Ship& e = st.ships[eidx];
            if (e.docking_status != DockingStatus::Undocked) continue;
            double d = s.pos.dist(e.pos);
            if (d < nearest_e_dist) {
                nearest_e_dist = d;
                nearest_e_idx = eidx;
            }
            if (d <= 15.0) {
                local_enemies++;
                max_nearby_enemy_hp = std::max(max_nearby_enemy_hp, e.health);
            }
        }

        // Kamikaze rule: if 1 hit from death (<=64 HP) and facing a healthy enemy ship (>=128 HP)
        if (s.health <= WEAPON_DAMAGE && max_nearby_enemy_hp >= 128 && nearest_e_dist <= 13.0) {
            t.allow_ram = true;
            if (nearest_e_idx >= 0) {
                t.target_ship_idx = nearest_e_idx;
                t.target_pos = st.ships[nearest_e_idx].pos;
            }
            continue;
        }

        // If outnumbered locally and NOT urgently defending right next to our docked ship:
        bool urgent_base_defense = (t.role == ShipRole::Defend && nearest_e_dist <= 16.0);
        if (!urgent_base_defense && local_enemies > local_allies && nearest_e_dist <= 22.0) {
            t.retreat_mode = true;
            // Rally toward nearest larger friendly combat ship or owned planet
            double best_rally_d = 1e9;
            Vec2 rally_pt = s.pos;
            bool found_rally = false;
            for (int aidx : free_ships) {
                if (aidx == sidx) continue;
                if (plan.tasks[aidx].role == ShipRole::Dock) continue;
                double d = s.pos.dist(st.ships[aidx].pos);
                if (d > 6.0 && d < best_rally_d && ship_enemy_combat_18[aidx] <= ship_ally_combat_16[aidx]) {
                    best_rally_d = d;
                    rally_pt = st.ships[aidx].pos;
                    found_rally = true;
                }
            }
            if (!found_rally) {
                for (const Planet& pl : st.planets) {
                    if (pl.owned && pl.owner == st.my_id) {
                        double d = s.pos.dist(pl.pos);
                        if (d < best_rally_d) {
                            best_rally_d = d;
                            rally_pt = pl.pos;
                            found_rally = true;
                        }
                    }
                }
            }
            if (found_rally) {
                t.role = ShipRole::Rally;
                t.target_pos = rally_pt;
            }
        } else if (t.role == ShipRole::Fight || t.role == ShipRole::Raid) {
            // Also check if target area itself is defended by more enemies than our nearby allies
            if (t.target_ship_idx >= 0) {
                const Ship& tgt = st.ships[t.target_ship_idx];
                int tgt_enemies = 0;
                for (int eidx : st.enemy_ship_indices) {
                    const Ship& e = st.ships[eidx];
                    if (e.docking_status == DockingStatus::Undocked && e.pos.dist(tgt.pos) <= 13.0) {
                        tgt_enemies++;
                    }
                }
                int allies_near_me_or_tgt = 1;
                for (int aidx : free_ships) {
                    if (aidx == sidx || plan.tasks[aidx].role == ShipRole::Dock) continue;
                    const Ship& a = st.ships[aidx];
                    if (a.pos.dist(s.pos) <= 15.0 || a.pos.dist(tgt.pos) <= 16.0) {
                        allies_near_me_or_tgt++;
                    }
                }
                if (tgt_enemies > allies_near_me_or_tgt && s.pos.dist(tgt.pos) > 13.5 && s.pos.dist(tgt.pos) < 26.0) {
                    // Wait/rally with closest friendly combat ship before pushing in!
                    double best_d = 1e9;
                    Vec2 rally_pt = s.pos;
                    bool found = false;
                    for (int aidx : free_ships) {
                        if (aidx == sidx || plan.tasks[aidx].role == ShipRole::Dock) continue;
                        double d = s.pos.dist(st.ships[aidx].pos);
                        if (d > 5.0 && d < best_d) {
                            best_d = d;
                            rally_pt = st.ships[aidx].pos;
                            found = true;
                        }
                    }
                    if (found) {
                        t.role = ShipRole::Rally;
                        t.target_pos = rally_pt;
                    }
                }
            }
        }
    }

    return plan;
}

} // namespace h2
