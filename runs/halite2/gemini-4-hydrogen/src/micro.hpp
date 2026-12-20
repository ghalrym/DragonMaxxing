#pragma once

#include "physics.hpp"
#include "strategy.hpp"
#include "types.hpp"

#include <algorithm>
#include <cmath>
#include <vector>

namespace h2 {
namespace micro {

inline Vec2 compute_waypoint(const GameState& st, const Vec2& start, const Vec2& goal, int ignore_planet_idx = -1, int depth = 0) {
    Vec2 diff = goal - start;
    double dist = diff.norm();
    if (dist < 1e-6 || depth >= 2) return goal;

    // Only look ahead up to 45 units for planet detours
    double look_dist = std::min(dist, 45.0);
    Vec2 ray_end = start + diff * (look_dist / dist);

    int hit_pi = -1;
    double hit_d2 = 1e18;
    for (int pi = 0; pi < (int)st.planets.size(); ++pi) {
        if (pi == ignore_planet_idx) continue;
        const Planet& pl = st.planets[pi];
        double safe_r = pl.radius + SHIP_RADIUS + 0.25;
        if (physics::segment_circle_hit(start, ray_end, pl.pos, safe_r)) {
            double d2 = start.dist2(pl.pos);
            if (d2 < hit_d2) {
                hit_d2 = d2;
                hit_pi = pi;
            }
        }
    }

    if (hit_pi < 0) return goal;

    const Planet& pl = st.planets[hit_pi];
    double clear_r = pl.radius + SHIP_RADIUS + 1.15;
    Vec2 to_c = pl.pos - start;
    double dc = to_c.norm();

    Vec2 wp_left, wp_right;
    if (dc <= clear_r + 0.1) {
        // Already very close to planet rim: step tangentially around it
        Vec2 radial = (dc > 1e-6) ? (start - pl.pos) / dc : Vec2(1, 0);
        Vec2 tang(-radial.y, radial.x);
        wp_left = pl.pos + (radial + tang * 1.2).operator/(std::hypot(1.0, 1.2)) * clear_r;
        wp_right = pl.pos + (radial - tang * 1.2).operator/(std::hypot(1.0, 1.2)) * clear_r;
    } else {
        double base_ang = std::atan2(to_c.y, to_c.x);
        double ratio = std::clamp(clear_r / dc, -0.999, 0.999);
        double theta = std::asin(ratio) + 0.08;
        double tang_len = std::sqrt(std::max(1.0, dc * dc - clear_r * clear_r));
        wp_left = Vec2(start.x + tang_len * std::cos(base_ang + theta),
                       start.y + tang_len * std::sin(base_ang + theta));
        wp_right = Vec2(start.x + tang_len * std::cos(base_ang - theta),
                        start.y + tang_len * std::sin(base_ang - theta));
    }

    auto score_wp = [&](const Vec2& wp) -> double {
        if (!physics::in_bounds(wp, st.width, st.height, 1.0)) return 1e9;
        for (int pi = 0; pi < (int)st.planets.size(); ++pi) {
            if (pi == hit_pi) continue;
            if (wp.dist(st.planets[pi].pos) <= st.planets[pi].radius + SHIP_RADIUS + 0.3) {
                return 1e8 + start.dist(wp) + wp.dist(goal);
            }
        }
        return start.dist(wp) + wp.dist(goal);
    };

    Vec2 best_wp = (score_wp(wp_left) <= score_wp(wp_right)) ? wp_left : wp_right;
    return compute_waypoint(st, start, best_wp, hit_pi, depth + 1);
}

inline std::vector<Move> solve_moves(const GameState& st, const StrategicPlan& plan) {
    std::vector<Move> moves;
    moves.reserve(st.my_ship_indices.size());

    physics::SpatialGrid grid;
    grid.init(st);

    // 1. Issue undock commands
    std::vector<uint8_t> undocking_now(st.ships.size(), 0);
    for (int sidx : plan.undock_ship_indices) {
        moves.push_back(Move::undock_cmd(st.ships[sidx].id));
        undocking_now[sidx] = 1;
    }

    // 2. Immediately dock ships assigned to Dock that are already in dock range
    std::vector<int> move_order;
    move_order.reserve(st.my_ship_indices.size());
    for (int sidx : st.my_ship_indices) {
        const Ship& s = st.ships[sidx];
        if (s.docking_status != DockingStatus::Undocked) continue;

        const ShipTask& task = plan.tasks[sidx];
        if (task.role == ShipRole::Dock && task.target_planet_idx >= 0) {
            const Planet& pl = st.planets[task.target_planet_idx];
            if (physics::can_dock(s, pl)) {
                moves.push_back(Move::dock_cmd(s.id, pl.id));
                grid.commit_ship(sidx, Vec2(0, 0));
                continue;
            }
        }
        move_order.push_back(sidx);
    }

    // 3. Sort remaining undocked ships:
    //    - Combat / retreating ships near enemies first so they coordinate & claim escape lanes
    //    - Then ships closest to their targets so front ships clear space for rear ships
    std::vector<double> nearest_e(st.ships.size(), 1e9);
    for (int sidx : move_order) {
        const Vec2& p = st.ships[sidx].pos;
        double md = 1e9;
        grid.query_radius(p, 22.0, [&](int j) {
            if (!st.ships[j].is_mine && st.ships[j].docking_status == DockingStatus::Undocked) {
                md = std::min(md, p.dist(st.ships[j].pos));
            }
        });
        nearest_e[sidx] = md;
    }

    std::sort(move_order.begin(), move_order.end(), [&](int a, int b) {
        bool ca = nearest_e[a] <= 18.0;
        bool cb = nearest_e[b] <= 18.0;
        if (ca != cb) return ca > cb;
        if (ca && cb) {
            if (plan.tasks[a].retreat_mode != plan.tasks[b].retreat_mode) {
                return plan.tasks[a].retreat_mode > plan.tasks[b].retreat_mode;
            }
            return nearest_e[a] < nearest_e[b];
        }
        return st.ships[a].pos.dist(plan.tasks[a].target_pos) <
               st.ships[b].pos.dist(plan.tasks[b].target_pos);
    });

    const auto& trig = physics::trig();
    std::vector<int> local_ships;
    std::vector<int> local_planets;

    // 4. Solve move per ship
    for (int sidx : move_order) {
        const Ship& s = st.ships[sidx];
        const ShipTask& task = plan.tasks[sidx];

        Vec2 goal = (task.role == ShipRole::None) ? s.pos : task.target_pos;
        int ignore_pi = (task.role == ShipRole::Dock) ? task.target_planet_idx : -1;
        bool in_combat = (nearest_e[sidx] <= 17.5);

        Vec2 wp = in_combat ? goal : compute_waypoint(st, s.pos, goal, ignore_pi);
        double dist_wp = s.pos.dist(wp);
        int base_deg = (dist_wp > 1e-4) ? physics::angle_deg_between(s.pos, wp) : 0;

        // Gather local ships & planets once
        local_ships.clear();
        grid.query_radius(s.pos, 22.0, [&](int j) {
            if (j != sidx) local_ships.push_back(j);
        });

        local_planets.clear();
        for (int pi = 0; pi < (int)st.planets.size(); ++pi) {
            const Planet& pl = st.planets[pi];
            if (s.pos.dist(pl.pos) <= pl.radius + 10.0) {
                local_planets.push_back(pi);
            }
        }

        // Build candidate (speed, angle) list
        struct Cand { int spd; int ang; };
        std::vector<Cand> cands;
        cands.reserve(200);

        auto add_cand = [&](int spd, int ang) {
            spd = std::clamp(spd, 0, MAX_SPEED);
            ang = ((ang % 360) + 360) % 360;
            cands.push_back({spd, ang});
        };

        add_cand(0, 0);

        if (in_combat) {
            static constexpr int COMBAT_SPDS[] = {7, 5, 3, 1};
            for (int deg = 0; deg < 360; deg += 10) {
                for (int spd : COMBAT_SPDS) add_cand(spd, deg);
            }
            for (int off : {0, 3, -3, 6, -6, 15, -15}) {
                add_cand(7, base_deg + off);
                add_cand(4, base_deg + off);
            }
            if (dist_wp < 7.0 && dist_wp >= 1.0) {
                add_cand((int)std::floor(dist_wp), base_deg);
                add_cand(std::min(7, (int)std::ceil(dist_wp)), base_deg);
            }
        } else {
            static constexpr int NAV_OFFSETS[] = {
                0, 2, -2, 5, -5, 10, -10, 16, -16, 24, -24, 34, -34,
                46, -46, 60, -60, 78, -78, 96, -96, 120, -120, 150, -150, 180
            };
            int ideal_spd = (dist_wp >= 7.0) ? 7 : std::max(1, (int)std::floor(dist_wp));
            if (task.role == ShipRole::Dock && dist_wp <= 7.8) {
                ideal_spd = std::min(7, (int)std::round(dist_wp));
            }
            for (int off : NAV_OFFSETS) {
                add_cand(ideal_spd, base_deg + off);
                if (ideal_spd != 7) add_cand(7, base_deg + off);
                if (std::abs(off) <= 96) {
                    add_cand(4, base_deg + off);
                    add_cand(2, base_deg + off);
                }
            }
        }

        double best_score = -1e18;
        int best_spd = 0;
        int best_ang = 0;
        Vec2 best_vel(0, 0);
        bool found_safe = false;

        // Fallback tracking in case every move is somehow boxed in
        double best_fallback_clear = -1e18;
        int fb_spd = 0;
        int fb_ang = 0;
        Vec2 fb_vel(0, 0);

        for (const Cand& c : cands) {
            const Vec2& vel = trig.get(c.spd, c.ang);
            Vec2 next_pos = s.pos + vel;

            if (!physics::in_bounds(next_pos, st.width, st.height)) continue;

            // Check planet collisions
            bool hit = false;
            double min_clear = 1e9;
            for (int pi : local_planets) {
                const Planet& pl = st.planets[pi];
                double r_lim = pl.radius + SHIP_RADIUS + 0.04;
                if (physics::segment_circle_hit(s.pos, next_pos, pl.pos, r_lim)) {
                    hit = true;
                    break;
                }
                min_clear = std::min(min_clear, next_pos.dist(pl.pos) - pl.radius);
            }
            if (hit) continue;

            // Check committed ship collisions
            for (int j : local_ships) {
                const Ship& o = st.ships[j];
                if (grid.has_committed[j]) {
                    // Enemy stationary docked ships: avoid unless intentional ram target
                    if (!o.is_mine && task.allow_ram && j == task.target_ship_idx) {
                        continue;
                    }
                    double d2 = physics::min_dist2_moving(s.pos, vel, grid.committed_pos[j], grid.committed_vel[j]);
                    if (d2 <= 1.035 * 1.035) {
                        hit = true;
                        break;
                    }
                    min_clear = std::min(min_clear, std::sqrt(d2));
                }
            }
            if (hit) {
                if (!found_safe && min_clear > best_fallback_clear) {
                    best_fallback_clear = min_clear;
                    fb_spd = c.spd;
                    fb_ang = c.ang;
                    fb_vel = vel;
                }
                continue;
            }

            found_safe = true;
            double score = 0.0;

            // 1. Navigation progress
            double progress = dist_wp - next_pos.dist(wp);
            score += progress * (in_combat ? 5.5 : 12.5);
            if (!in_combat) {
                // Slight preference for staying close to goal line
                score += (s.pos.dist(goal) - next_pos.dist(goal)) * 2.0;
            }

            // 2. Docking arrival bonus
            if (task.role == ShipRole::Dock && task.target_planet_idx >= 0) {
                const Planet& pl = st.planets[task.target_planet_idx];
                double d_pl = next_pos.dist(pl.pos);
                if (d_pl <= pl.radius + DOCK_RADIUS + SHIP_RADIUS - 0.03) {
                    score += 85.0;
                }
            }

            // 3. Combat & Enemy Evaluation
            int enemies_in_6 = 0;
            int enemies_threat_13 = 0;
            double min_e_combat_d = 1e9;
            double min_e_pred_coll_d = 1e9;
            double best_focus_bonus = 0.0;
            int focus_allies_ready = 1; // includes self

            // Precompute how many friendly combat ships are ready near this position
            int allies_near_next = 1;
            for (int j : local_ships) {
                const Ship& o = st.ships[j];
                if (o.is_mine && o.docking_status == DockingStatus::Undocked) {
                    Vec2 opos = grid.committed_pos[j] + grid.committed_vel[j];
                    double d = next_pos.dist(opos);
                    if (d <= 6.5) allies_near_next++;
                    if (grid.has_committed[j]) {
                        if (d < 1.35) score -= 8.0; // avoid useless crowding
                        else if (in_combat && d <= 4.5 && plan.tasks[j].role != ShipRole::Dock) {
                            score += 10.0; // pack cohesion bonus
                        }
                    } else {
                        // Uncommitted ally: keep its current spot free!
                        if (next_pos.dist(o.pos) <= 1.08) score -= 240.0;
                    }
                }
            }

            for (int j : local_ships) {
                const Ship& e = st.ships[j];
                if (e.is_mine) continue;

                if (e.docking_status != DockingStatus::Undocked) {
                    // Enemy miner: free damage if path passes within weapon range 6.0
                    double d2_seg = physics::min_dist2_moving(s.pos, vel, e.pos, Vec2(0, 0));
                    if (d2_seg <= 5.95 * 5.95) {
                        score += 115.0;
                        if (e.health <= WEAPON_DAMAGE) score += 45.0;
                        if (e.docking_status == DockingStatus::Docking) score += 25.0;
                        if (j == task.target_ship_idx) score += 25.0;
                    }
                    if (next_pos.dist(e.pos) < 2.1) score -= 14.0;
                } else {
                    double d_e = next_pos.dist(e.pos);
                    min_e_combat_d = std::min(min_e_combat_d, d_e);

                    // Predict enemy stepping toward us if within charge range
                    Vec2 to_s = s.pos - e.pos;
                    double ds = to_s.norm();
                    Vec2 e_pred_vel = (ds > 1e-4) ? (to_s * (std::min(ds, (double)MAX_SPEED) / ds)) : Vec2(0, 0);
                    double d_pred_coll = std::sqrt(physics::min_dist2_moving(s.pos, vel, e.pos, e_pred_vel));
                    min_e_pred_coll_d = std::min(min_e_pred_coll_d, d_pred_coll);

                    int a_help = 1;
                    if (d_e <= 12.85) {
                        for (int k : local_ships) {
                            const Ship& a = st.ships[k];
                            if (a.is_mine && a.docking_status == DockingStatus::Undocked) {
                                Vec2 apos = grid.committed_pos[k] + grid.committed_vel[k];
                                double da = apos.dist(e.pos);
                                if ((grid.has_committed[k] && da <= 6.5) || (!grid.has_committed[k] && da <= 12.5)) {
                                    a_help++;
                                }
                            }
                        }
                        enemies_threat_13++;
                        focus_allies_ready = std::max(focus_allies_ready, a_help);
                    }

                    if (d_e <= 5.95) {
                        enemies_in_6++;
                        best_focus_bonus = std::max(best_focus_bonus, (MAX_SHIP_HEALTH - e.health) * 0.14);
                    }
                }
            }

            if (task.retreat_mode) {
                score += std::min(min_e_combat_d, 18.0) * 18.0;
                score -= enemies_threat_13 * 450.0;
                score -= enemies_in_6 * 800.0;
            } else if (task.allow_ram && task.target_ship_idx >= 0) {
                double d_ram = next_pos.dist(st.ships[task.target_ship_idx].pos);
                if (d_ram <= 0.95) score += 650.0;
                else score += (15.0 - std::min(d_ram, 15.0)) * 28.0;
            } else if (in_combat || enemies_threat_13 > 0) {
                // Avoid accidental ramming & direct nose-to-nose mutual collisions when healthy
                if (min_e_combat_d <= 1.05) {
                    score -= 550.0;
                } else if (min_e_pred_coll_d <= 1.30 && s.health > WEAPON_DAMAGE) {
                    score -= 380.0;
                } else if (min_e_combat_d <= 2.3 && s.health > WEAPON_DAMAGE) {
                    score -= 95.0;
                }

                // Lanchester check: don't walk into more enemies than ready allies!
                int effective_allies = std::max(allies_near_next, focus_allies_ready);
                if (enemies_threat_13 > effective_allies && task.role != ShipRole::Defend) {
                    score -= 185.0 * (enemies_threat_13 - effective_allies);
                } else if (enemies_in_6 >= 1) {
                    score += 95.0 + best_focus_bonus;
                    if (enemies_in_6 == 1) score += 25.0; // Focus fire without splitting damage!
                } else if (enemies_threat_13 > 0 && enemies_threat_13 <= effective_allies) {
                    // Step to optimal weapon edge (3.5..5.8 from enemy or ~6..9 if enemy steps in)
                    score += 22.0;
                }
            }

            // 4. Keep planet spawn lanes clear if not docking there
            if (task.role != ShipRole::Dock) {
                for (int pi : local_planets) {
                    const Planet& pl = st.planets[pi];
                    if (pl.owned && pl.owner == st.my_id && pl.remaining_production <= 12) {
                        if (next_pos.dist(pl.pos) <= pl.radius + 2.3) {
                            score -= 14.0;
                        }
                    }
                }
            }

            if (score > best_score) {
                best_score = score;
                best_spd = c.spd;
                best_ang = c.ang;
                best_vel = vel;
            }
        }

        if (!found_safe) {
            best_spd = fb_spd;
            best_ang = fb_ang;
            best_vel = fb_vel;
        }

        if (best_spd > 0) {
            moves.push_back(Move::thrust_cmd(s.id, best_spd, best_ang));
        }
        grid.commit_ship(sidx, best_vel);
    }

    return moves;
}

} // namespace micro
} // namespace h2
