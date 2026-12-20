#pragma once

#include <algorithm>
#include <cmath>
#include <limits>
#include <unordered_map>
#include <vector>

#include "nav_graph.hpp"
#include "protocol.hpp"
#include "types.hpp"

namespace hyp {

enum class TaskType : int {
    Defend = 0,
    DockSlot = 1,
    RaidMiner = 2,
    HuntFighter = 3,
    EvadeCorner = 4,
    KiteBait = 5
};

struct Task {
    TaskType type = TaskType::HuntFighter;
    Vec2 target_pos;
    int target_planet_id = -1;
    int target_ship_id = -1;
    int dedicated_ship_id = -1;
    double base_priority = 0.0;
    int capacity = 1;
    int assigned = 0;
};

struct PlannedTraj {
    int ship_id = -1;
    Vec2 p0;
    Vec2 vel;
    Vec2 p1;
    Move move;
    bool is_micro = false;
    bool wants_fast = false;
};

// Exact local spatial neighborhood around a ship (radius bounds exceed max possible 1-turn interaction distance)
struct LocalEnv {
    std::vector<const Planet*> planets;
    std::vector<int> planned_indices;
    std::vector<const Ship*> col_enemies;
};

class Strategy {
public:
    NavGraph nav;

    std::vector<Move> step(const GameState& gs) {
        nav.update(gs.map_width, gs.map_height, gs.planets);

        std::vector<Move> out_moves;
        if (gs.my_ships.empty()) return out_moves;

        // 1. Global Strategic Situational Analysis
        int alive_enemies = 0;
        int max_enemy_ships = 0;
        int max_enemy_produced = 0;
        for (const auto& kv : gs.player_ship_count) {
            if (kv.first == gs.my_id) continue;
            if (kv.second > 0) {
                alive_enemies++;
                max_enemy_ships = std::max(max_enemy_ships, kv.second);
                auto pit = gs.player_total_produced.find(kv.first);
                if (pit != gs.player_total_produced.end()) {
                    max_enemy_produced = std::max(max_enemy_produced, pit->second);
                }
            }
        }
        int my_produced = 0;
        {
            auto pit = gs.player_total_produced.find(gs.my_id);
            if (pit != gs.player_total_produced.end()) my_produced = pit->second;
        }
        bool winning_tiebreaker = (my_produced > max_enemy_produced);

        bool is_ffa = (alive_enemies >= 2);
        int my_total_ships = static_cast<int>(gs.my_ships.size());
        int my_undocked_cnt = 0;
        int my_docked_or_docking_cnt = 0;
        int my_undocking_cnt = 0;
        Vec2 my_centroid{0.0, 0.0};
        Vec2 undocking_anchor{0.0, 0.0};

        for (const auto& s : gs.my_ships) {
            my_centroid += s.pos;
            if (s.is_undocked()) {
                my_undocked_cnt++;
            } else if (s.dock_status == DockStatus::Undocking) {
                my_undocking_cnt++;
                undocking_anchor += s.pos;
            } else {
                my_docked_or_docking_cnt++;
            }
        }
        my_centroid = my_centroid * (1.0 / std::max(1, my_total_ships));
        if (my_undocking_cnt > 0) {
            undocking_anchor = undocking_anchor * (1.0 / my_undocking_cnt);
        }

        int enemy_stationary_cnt = 0;
        Vec2 enemy_fighter_centroid{0.0, 0.0};
        int enemy_fighter_cnt = 0;
        double min_ef_to_my_ship = 1e9;
        for (const auto& es : gs.enemy_ships) {
            if (!es.is_undocked()) {
                enemy_stationary_cnt++;
            } else {
                enemy_fighter_centroid += es.pos;
                enemy_fighter_cnt++;
                for (const auto& ms : gs.my_ships) {
                    min_ef_to_my_ship = std::min(min_ef_to_my_ship, es.pos.dist(ms.pos));
                }
            }
        }
        if (enemy_fighter_cnt > 0) {
            enemy_fighter_centroid = enemy_fighter_centroid * (1.0 / enemy_fighter_cnt);
        }

        int my_planets_cnt = 0;
        {
            auto it_mp = gs.player_planet_count.find(gs.my_id);
            if (it_mp != gs.player_planet_count.end()) my_planets_cnt = it_mp->second;
        }

        // 4P Anti-4th-Place Evasion Mode
        bool survival_evade_mode = false;
        if (is_ffa && my_planets_cnt == 0 && my_docked_or_docking_cnt == 0 &&
            my_total_ships <= 3 && max_enemy_ships >= std::max(18, my_total_ships * 6)) {
            survival_evade_mode = true;
        }

        // Early Anti-Rush Detection & Synchronized Emergency Undock
        bool under_early_rush = false;
        if (gs.turn < 65 && my_total_ships <= 7 && !gs.enemy_ships.empty()) {
            int incoming_rushers = 0;
            double min_rusher_dist = 1e9;
            for (const auto& es : gs.enemy_ships) {
                if (!es.is_undocked()) continue;
                double d_min = 1e9;
                Vec2 closest_my = my_centroid;
                for (const auto& ms : gs.my_ships) {
                    double d = es.pos.dist(ms.pos);
                    if (d < d_min) {
                        d_min = d;
                        closest_my = ms.pos;
                    }
                }
                Vec2 to_me = (closest_my - es.pos).normalized();
                double approach_speed = es.inferred_vel.dot(to_me);
                if (d_min < 28.0 || (d_min < 68.0 && approach_speed > 2.6)) {
                    incoming_rushers++;
                    min_rusher_dist = std::min(min_rusher_dist, d_min);
                }
            }

            if (incoming_rushers >= 2 && incoming_rushers > my_undocked_cnt) {
                int spawns_soon = 0;
                double turns_to_hit = std::max(0.0, (min_rusher_dist - 6.0) / 7.0);
                for (const auto& pl : gs.planets) {
                    if (pl.owned && pl.owner == gs.my_id) {
                        int active_miners = 0;
                        for (int sid : pl.docked_ships) {
                            auto sit = gs.ship_idx_by_id.find(sid);
                            if (sit != gs.ship_idx_by_id.end() &&
                                gs.all_ships[sit->second].dock_status == DockStatus::Docked) {
                                active_miners++;
                            }
                        }
                        if (active_miners > 0) {
                            int rem = PRODUCTION_PER_SHIP - pl.current_production;
                            double t_spawn = std::ceil(rem / static_cast<double>(BASE_PRODUCTIVITY * active_miners));
                            if (t_spawn <= turns_to_hit - 1.5) spawns_soon++;
                        }
                    }
                }

                if (my_undocked_cnt + spawns_soon < incoming_rushers) {
                    under_early_rush = true;
                    if (min_rusher_dist <= 56.0) {
                        for (const auto& ms : gs.my_ships) {
                            if (ms.dock_status == DockStatus::Docked) {
                                out_moves.push_back(Move::make_undock(ms.id));
                                my_undocking_cnt++;
                                undocking_anchor = ms.pos;
                                my_docked_or_docking_cnt = std::max(0, my_docked_or_docking_cnt - 1);
                            }
                        }
                    }
                }
            }
        }

        std::vector<const Ship*> undocked_my;
        undocked_my.reserve(gs.my_ships.size());
        for (const auto& ms : gs.my_ships) {
            if (ms.is_undocked()) undocked_my.push_back(&ms);
        }
        if (undocked_my.empty()) return out_moves;

        std::unordered_map<int, Vec2> enemy_pred_vel;
        enemy_pred_vel.reserve(gs.enemy_ships.size() * 2 + 4);
        for (const auto& es : gs.enemy_ships) {
            if (!es.is_undocked()) {
                enemy_pred_vel[es.id] = {0.0, 0.0};
            } else {
                double spd = es.inferred_vel.norm();
                if (spd > 0.5 && spd <= 7.5) {
                    enemy_pred_vel[es.id] = es.inferred_vel * 0.55;
                } else {
                    enemy_pred_vel[es.id] = {0.0, 0.0};
                }
            }
        }

        // Strict "Split-Eco Fork" Stalemate Breaker:
        // ONLY activates when an enemy 0-economy rush squad is ACTIVELY right on top of our 0-economy ships (min_ef_to_my_ship <= 27.5)!
        // Never triggers on normal large-map openings where enemies are far away!
        int pioneer_ship_id = -1;
        int pioneer_planet_id = -1;
        if (!survival_evade_mode && !is_ffa &&
            my_docked_or_docking_cnt == 0 && my_undocking_cnt == 0 &&
            enemy_stationary_cnt == 0 && my_undocked_cnt >= 2 && my_total_ships <= 5 &&
            enemy_fighter_cnt > 0 && min_ef_to_my_ship <= 27.5)
        {
            const Ship* best_pioneer = nullptr;
            double best_p_ed = -1.0;
            for (const Ship* ms : undocked_my) {
                double d_ec = ms->pos.dist(enemy_fighter_centroid);
                if (d_ec > best_p_ed) {
                    best_p_ed = d_ec;
                    best_pioneer = ms;
                }
            }
            if (best_pioneer) {
                double best_pl_val = -1e18;
                for (const auto& pl : gs.planets) {
                    if ((pl.owned && pl.owner != gs.my_id) || pl.free_spots() <= 0) continue;
                    double min_ed = 1e9;
                    for (const auto& es : gs.enemy_ships) {
                        if (es.is_undocked()) {
                            min_ed = std::min(min_ed, es.pos.dist(pl.pos) - pl.radius);
                        }
                    }
                    if (min_ed < 18.0) continue;
                    double my_d = std::max(0.0, best_pioneer->pos.dist(pl.pos) - pl.radius - 3.4);
                    double val = min_ed * 1.45 - my_d * 0.95 + pl.docking_spots * 2.5;
                    if (val > best_pl_val) {
                        best_pl_val = val;
                        pioneer_ship_id = best_pioneer->id;
                        pioneer_planet_id = pl.id;
                    }
                }
            }
        }

        // 2. Build Macro Task Pool
        std::vector<Task> tasks;
        build_tasks(
            gs, is_ffa, survival_evade_mode, under_early_rush,
            my_undocking_cnt > 0, undocking_anchor,
            pioneer_ship_id, pioneer_planet_id,
            undocked_my, tasks);

        // 3. Fast O(N*M) Precomputed Matrix Assignment
        std::unordered_map<int, Task> ship_task;
        assign_tasks(gs, undocked_my, tasks, ship_task);

        // 4. Pre-populate ALL friendly ships into `planned` with {0,0} noop (Inductive Zero-Collision Guarantee!)
        std::vector<PlannedTraj> planned;
        planned.reserve(gs.my_ships.size());
        std::unordered_map<int, int> ship_planned_idx;
        ship_planned_idx.reserve(gs.my_ships.size() * 2 + 4);

        for (const auto& ms : gs.my_ships) {
            int idx = static_cast<int>(planned.size());
            planned.push_back({ms.id, ms.pos, {0.0, 0.0}, ms.pos, Move::noop(ms.id), false, false});
            ship_planned_idx[ms.id] = idx;
        }

        // 5. Check safe immediate docking for ships assigned to DockSlot
        std::unordered_map<int, int> planet_free_spots;
        for (const auto& pl : gs.planets) {
            planet_free_spots[pl.id] = pl.free_spots();
        }

        std::vector<const Ship*> moving_ships;
        moving_ships.reserve(undocked_my.size());
        std::unordered_map<int, bool> docked_this_turn;

        for (const Ship* s : undocked_my) {
            const Task& tk = ship_task[s->id];
            bool allow_dock = (tk.type == TaskType::DockSlot && tk.target_planet_id >= 0) &&
                              (!under_early_rush || s->id == pioneer_ship_id);
            bool did_dock = false;
            if (allow_dock) {
                auto pit = gs.planet_idx_by_id.find(tk.target_planet_id);
                if (pit != gs.planet_idx_by_id.end()) {
                    const Planet& pl = gs.planets[pit->second];
                    if ((!pl.owned || pl.owner == gs.my_id) &&
                        planet_free_spots[pl.id] > 0 &&
                        s->pos.dist(pl.pos) <= pl.radius + MAX_DOCK_CENTER_OFFSET) {
                        if (is_safe_to_dock(gs, *s, docked_this_turn)) {
                            Move dm = Move::make_dock(s->id, pl.id);
                            out_moves.push_back(dm);
                            planet_free_spots[pl.id] -= 1;
                            docked_this_turn[s->id] = true;
                            int pidx = ship_planned_idx[s->id];
                            planned[pidx].move = dm;
                            did_dock = true;
                        }
                    }
                }
            }
            if (!did_dock) {
                moving_ships.push_back(s);
            }
        }

        // 6. Priority sort moving ships: combat ships closest to enemies first, then vanguard cruise ships closest to goal
        struct ShipOrder {
            const Ship* ship;
            double nearest_enemy_d;
            double goal_d;
            bool micro;
        };
        std::vector<ShipOrder> order;
        order.reserve(moving_ships.size());
        for (const Ship* s : moving_ships) {
            double ned_sq = 1e18;
            for (const auto& es : gs.enemy_ships) {
                double d_sq = s->pos.dist_sq(es.pos);
                if (d_sq < ned_sq) ned_sq = d_sq;
            }
            double ned = std::sqrt(ned_sq);
            const Task& tk = ship_task[s->id];
            double gd = s->pos.dist(tk.target_pos);
            bool in_micro = (ned <= 22.5) ||
                            (tk.type == TaskType::EvadeCorner && ned <= 35.0) ||
                            (tk.type == TaskType::KiteBait && ned <= 34.0);
            order.push_back({s, ned, gd, in_micro});
        }
        std::sort(order.begin(), order.end(), [](const ShipOrder& a, const ShipOrder& b) {
            if (a.micro != b.micro) return a.micro > b.micro;
            if (a.micro) return a.nearest_enemy_d < b.nearest_enemy_d;
            return a.goal_d < b.goal_d;
        });

        // 7. Pass 1: Plan collision-free trajectories using exact LocalEnv
        std::vector<int> pass2_indices;
        pass2_indices.reserve(moving_ships.size());
        LocalEnv env;

        for (const auto& item : order) {
            const Ship& s = *item.ship;
            const Task& tk = ship_task[s.id];
            int pidx = ship_planned_idx[s.id];
            build_local_env(gs, s, planned, pidx, env);

            PlannedTraj chosen;
            if (item.micro && gs.elapsed_ms() < 1100.0) {
                chosen = plan_micro_move(gs, s, tk, winning_tiebreaker,
                                         my_undocking_cnt > 0, undocking_anchor,
                                         enemy_pred_vel, planned, env, nullptr);
                chosen.is_micro = true;
                pass2_indices.push_back(pidx);
            } else {
                chosen = plan_cruise_move(gs, s, tk, planned, env);
                chosen.is_micro = false;
                if (chosen.wants_fast && chosen.move.thrust < 5) {
                    pass2_indices.push_back(pidx);
                }
            }
            planned[pidx] = chosen;
        }

        // 8. Pass 2: Joint coordinate-ascent refinement on micro squadmates + unblocking traffic-delayed cruise ships
        if (!pass2_indices.empty() && gs.elapsed_ms() < 900.0) {
            for (int pidx : pass2_indices) {
                if (gs.elapsed_ms() > 1200.0) break;
                int sid = planned[pidx].ship_id;
                auto sit = gs.ship_idx_by_id.find(sid);
                if (sit == gs.ship_idx_by_id.end()) continue;
                const Ship& s = gs.all_ships[sit->second];
                const Task& tk = ship_task[sid];
                build_local_env(gs, s, planned, pidx, env);

                PlannedTraj prev_choice = planned[pidx];
                if (prev_choice.is_micro) {
                    PlannedTraj refined = plan_micro_move(
                        gs, s, tk, winning_tiebreaker,
                        my_undocking_cnt > 0, undocking_anchor,
                        enemy_pred_vel, planned, env, &prev_choice);
                    refined.is_micro = true;
                    planned[pidx] = refined;
                } else {
                    PlannedTraj refined = plan_cruise_move(gs, s, tk, planned, env);
                    refined.is_micro = false;
                    planned[pidx] = refined;
                }
            }
        }

        for (const auto& pt : planned) {
            if (pt.move.kind == MoveKind::Thrust && pt.move.thrust > 0) {
                out_moves.push_back(pt.move);
            }
        }

        return out_moves;
    }

private:
    static void build_local_env(
        const GameState& gs,
        const Ship& s,
        const std::vector<PlannedTraj>& planned,
        int ignore_planned_idx,
        LocalEnv& env)
    {
        env.planets.clear();
        for (const auto& pl : gs.planets) {
            double max_r = pl.radius + SHIP_RADIUS + MAX_SPEED + 0.3;
            if (s.pos.dist_sq(pl.pos) <= max_r * max_r) {
                env.planets.push_back(&pl);
            }
        }

        env.planned_indices.clear();
        for (int i = 0; i < static_cast<int>(planned.size()); ++i) {
            if (i == ignore_planned_idx) continue;
            if (s.pos.dist_sq(planned[i].p0) <= 275.0) { // <= 16.58 units (covers all possible collision + damage-split neighbors!)
                env.planned_indices.push_back(i);
            }
        }

        env.col_enemies.clear();
        for (const auto& es : gs.enemy_ships) {
            if (s.pos.dist_sq(es.pos) <= 112.0) { // <= 10.58 units
                env.col_enemies.push_back(&es);
            }
        }
    }

    bool enemy_can_shoot_point_this_turn(const GameState& gs, const Ship& es, Vec2 pt) const {
        if (!es.is_undocked()) return false;
        double d = es.pos.dist(pt);
        if (d <= WEAPON_TRIGGER_DIST + 0.05) return true;
        if (d > WEAPON_TRIGGER_DIST + MAX_SPEED + 0.1) return false;

        int base_deg = angle_deg_to(es.pos, pt);
        static constexpr int offsets[7] = {0, 12, -12, 25, -25, 42, -42};
        for (int off : offsets) {
            int deg = clip_deg(base_deg + off);
            Vec2 v = trig().vel[MAX_SPEED][deg];
            bool hit_planet = false;
            for (const auto& pl : gs.planets) {
                double r = pl.radius + SHIP_RADIUS;
                if (es.pos.dist_sq(pl.pos) > (r + MAX_SPEED + 1.0) * (r + MAX_SPEED + 1.0)) continue;
                if (min_dist_sq_moving(es.pos, v, pl.pos, {0.0, 0.0}) <= r * r) {
                    hit_planet = true;
                    break;
                }
            }
            if (!hit_planet) {
                double r_hit = WEAPON_TRIGGER_DIST + 0.05;
                if (min_dist_sq_moving(es.pos, v, pt, {0.0, 0.0}) <= r_hit * r_hit) {
                    return true;
                }
            }
        }
        return false;
    }

    bool is_safe_to_dock(
        const GameState& gs,
        const Ship& s,
        const std::unordered_map<int, bool>& docked_this_turn) const
    {
        for (const auto& es : gs.enemy_ships) {
            if (enemy_can_shoot_point_this_turn(gs, es, s.pos)) {
                return false;
            }
        }

        int enemy_threats = 0;
        for (const auto& es : gs.enemy_ships) {
            if (!es.is_undocked()) continue;
            if (es.pos.dist_sq(s.pos) <= 26.5 * 26.5) {
                enemy_threats++;
            }
        }

        for (const auto& pl : gs.planets) {
            if (pl.owned && pl.owner != gs.my_id) {
                if (s.pos.dist(pl.pos) - pl.radius <= 14.0) {
                    int active_e = 0;
                    for (int sid : pl.docked_ships) {
                        auto it = gs.ship_idx_by_id.find(sid);
                        if (it != gs.ship_idx_by_id.end() && gs.all_ships[it->second].dock_status == DockStatus::Docked) {
                            active_e++;
                        }
                    }
                    if (pl.current_production + active_e * BASE_PRODUCTIVITY >= PRODUCTION_PER_SHIP) {
                        enemy_threats++;
                    }
                }
            }
        }

        if (enemy_threats == 0) return true;

        int friendly_guards = 0;
        for (const auto& ms : gs.my_ships) {
            if (ms.id == s.id || !ms.is_undocked()) continue;
            if (docked_this_turn.count(ms.id)) continue;
            if (ms.pos.dist_sq(s.pos) <= 22.0 * 22.0) {
                friendly_guards++;
            }
        }

        return friendly_guards >= enemy_threats;
    }

    void build_tasks(
        const GameState& gs,
        bool is_ffa,
        bool survival_evade_mode,
        bool under_early_rush,
        bool has_undocking_allies,
        Vec2 undocking_anchor,
        int pioneer_ship_id,
        int pioneer_planet_id,
        const std::vector<const Ship*>& undocked_my,
        std::vector<Task>& tasks) const
    {
        tasks.clear();
        int n_ships = static_cast<int>(undocked_my.size());

        if (survival_evade_mode) {
            Vec2 best_pt = {10.0, 10.0};
            double best_min_e = -1.0;
            for (int gx = 0; gx <= 12; ++gx) {
                for (int gy = 0; gy <= 8; ++gy) {
                    Vec2 cand = {
                        3.0 + (gs.map_width - 6.0) * (gx / 12.0),
                        3.0 + (gs.map_height - 6.0) * (gy / 8.0)
                    };
                    bool inside_pl = false;
                    for (const auto& pl : gs.planets) {
                        if (cand.dist(pl.pos) <= pl.radius + 2.0) { inside_pl = true; break; }
                    }
                    if (inside_pl) continue;
                    double min_e = 1e9;
                    for (const auto& es : gs.enemy_ships) {
                        min_e = std::min(min_e, cand.dist(es.pos));
                    }
                    if (min_e > best_min_e) {
                        best_min_e = min_e;
                        best_pt = cand;
                    }
                }
            }
            Task t;
            t.type = TaskType::EvadeCorner;
            t.target_pos = best_pt;
            t.base_priority = 1000.0;
            t.capacity = n_ships;
            tasks.push_back(t);
            return;
        }

        if (pioneer_ship_id >= 0 && pioneer_planet_id >= 0) {
            auto pit = gs.planet_idx_by_id.find(pioneer_planet_id);
            if (pit != gs.planet_idx_by_id.end()) {
                const Planet& pl = gs.planets[pit->second];
                Task tp;
                tp.type = TaskType::DockSlot;
                tp.target_pos = pl.pos;
                tp.target_planet_id = pl.id;
                tp.dedicated_ship_id = pioneer_ship_id;
                tp.base_priority = 900.0;
                tp.capacity = 1;
                tasks.push_back(tp);

                Vec2 away_dir = (gs.map_center - pl.pos).normalized();
                if ((gs.map_center - pl.pos).norm() < 12.0) {
                    away_dir = Vec2{1.0, -0.6}.normalized();
                }
                Vec2 bait_goal = {
                    std::clamp(gs.map_center.x + away_dir.x * (gs.map_width * 0.36), 14.0, gs.map_width - 14.0),
                    std::clamp(gs.map_center.y + away_dir.y * (gs.map_height * 0.36), 14.0, gs.map_height - 14.0)
                };
                Task tb;
                tb.type = TaskType::KiteBait;
                tb.target_pos = bait_goal;
                tb.base_priority = 500.0;
                tb.capacity = n_ships;
                tasks.push_back(tb);
                return;
            }
        }

        int turns_rem = std::max(0, gs.max_turns - gs.turn);

        bool enemy_owns_any_planet = false;
        for (const auto& pl : gs.planets) {
            if (pl.owned && pl.owner != gs.my_id) {
                enemy_owns_any_planet = true;
                break;
            }
        }

        Vec2 my_anchor = gs.map_center;
        {
            auto sit = gs.initial_spawn.find(gs.my_id);
            if (sit != gs.initial_spawn.end()) my_anchor = sit->second;
        }
        if (!gs.my_ships.empty()) {
            Vec2 sum{0.0, 0.0};
            double wsum = 0.0;
            for (const auto& ms : gs.my_ships) {
                double w = ms.is_stationary() ? 2.0 : 1.0;
                sum += ms.pos * w;
                wsum += w;
            }
            if (wsum > 0.0) my_anchor = sum * (1.0 / wsum);
        }

        bool punish_rush_2p = false;
        if (!is_ffa && gs.turn <= 12 && n_ships == 3 && gs.my_ships.size() == 3) {
            int enemy_vuln_close = 0;
            int enemy_guards_close = 0;
            for (const auto& es : gs.enemy_ships) {
                double d = es.pos.dist(my_anchor);
                if (!es.is_undocked() && d <= 68.0) enemy_vuln_close++;
                else if (es.is_undocked() && d <= 75.0) enemy_guards_close++;
            }
            if (enemy_vuln_close >= 2 && enemy_guards_close <= 1) {
                punish_rush_2p = true;
            }
        }

        // --- TASK A: Base Defense / Anti-Rush Interception ---
        for (const auto& es : gs.enemy_ships) {
            if (!es.is_undocked()) continue;
            double min_miner_d = 1e9;
            for (const auto& ms : gs.my_ships) {
                if (under_early_rush || has_undocking_allies || !ms.is_undocked()) {
                    double d = es.pos.dist(ms.pos);
                    if (d < min_miner_d) min_miner_d = d;
                }
            }
            double threat_r = (under_early_rush || has_undocking_allies) ? 65.0 : 40.0;
            if (min_miner_d <= threat_r) {
                Task t;
                t.type = TaskType::Defend;
                t.target_pos = has_undocking_allies ? undocking_anchor : es.pos;
                t.target_ship_id = es.id;
                t.base_priority = 248.0 + (threat_r - min_miner_d) * 2.5;
                t.capacity = (min_miner_d < 20.0) ? 2 : 1;
                tasks.push_back(t);
            }
        }

        // --- TASK B: Colonization / Open Docking Slots (+ Escorts for contested home-side planets!) ---
        double map_diag = std::hypot(gs.map_width, gs.map_height);
        if (!under_early_rush && !has_undocking_allies && !punish_rush_2p) {
            double early_econ_mult = 1.0 + 1.45 * std::exp(-gs.turn / 60.0);

            for (const auto& pl : gs.planets) {
                if (pl.owned && pl.owner != gs.my_id) continue;
                int free_sp = pl.free_spots();
                if (free_sp <= 0) continue;

                double min_ship_d = 1e9;
                for (const Ship* ms : undocked_my) {
                    min_ship_d = std::min(min_ship_d, std::max(0.0, ms->pos.dist(pl.pos) - pl.radius - 3.5));
                }
                double min_travel_turns = min_ship_d / MAX_SPEED;
                bool win_cond_capture = (!enemy_owns_any_planet && !pl.owned);
                if (!win_cond_capture && (turns_rem - min_travel_turns - 6.0 < 13.0)) {
                    continue;
                }

                int e_near = 0;
                double nearest_e_dist = 1e9;
                for (const auto& es : gs.enemy_ships) {
                    double d = es.pos.dist(pl.pos) - pl.radius;
                    if (es.is_undocked()) {
                        nearest_e_dist = std::min(nearest_e_dist, d);
                        if (d < 26.0) e_near++;
                    }
                }

                double horizon_factor = std::clamp((turns_rem - min_travel_turns - 6.0) / 115.0, 0.25, 1.55);
                double base_val = (is_ffa ? 174.0 : 158.0) * early_econ_mult * (0.55 + 0.45 * horizon_factor);
                if (win_cond_capture) base_val += 220.0;

                if (!pl.owned) {
                    base_val += pl.docking_spots * 7.2;
                } else {
                    double prog_frac = pl.current_production / static_cast<double>(PRODUCTION_PER_SHIP);
                    base_val += 16.0 + 18.0 * prog_frac;
                }

                if (is_ffa) {
                    double d_corner = pl.pos.dist(gs.my_corner) / map_diag;
                    double d_center = pl.pos.dist(gs.map_center) / (map_diag * 0.5);
                    double early_weight = std::max(0.15, 1.0 - gs.turn / 130.0);
                    base_val += (0.62 - d_corner) * 54.0 * early_weight;
                    base_val += (d_center - 0.35) * 35.0 * early_weight;
                    if (nearest_e_dist < 40.0) {
                        base_val -= (40.0 - nearest_e_dist) * 0.9;
                    }
                } else {
                    double d_center = pl.pos.dist(gs.map_center) / (map_diag * 0.5);
                    if (gs.turn >= 10 && nearest_e_dist > 18.0) {
                        base_val += (1.0 - d_center) * 16.0;
                    }
                }

                // Mild caution when contested (don't abandon valuable planets; our Safe-Dock check ensures colonists fight first!)
                if (e_near > 0) {
                    base_val -= std::min(36.0, e_near * 12.0);
                }

                for (int slot = 0; slot < free_sp; ++slot) {
                    Task t;
                    t.type = TaskType::DockSlot;
                    Vec2 dir = (my_anchor - pl.pos).normalized();
                    t.target_pos = pl.pos + dir * (pl.radius + 3.4);
                    t.target_planet_id = pl.id;
                    t.base_priority = base_val - slot * 4.5;
                    t.capacity = 1;
                    tasks.push_back(t);
                }
            }
        }

        // --- TASK C: Raid Enemy Docked Miners (with Focused Single-Planet Offensive Concentration!) ---
        std::unordered_map<int, int> planet_enemy_guards;
        int focus_assault_planet_id = -1;
        double best_assault_planet_score = -1e18;

        for (const auto& pl : gs.planets) {
            if (!pl.owned || pl.owner == gs.my_id) continue;
            int g = 0;
            for (const auto& es : gs.enemy_ships) {
                if (es.is_undocked() && es.owner == pl.owner && es.pos.dist(pl.pos) - pl.radius <= 24.0) {
                    g++;
                }
            }
            planet_enemy_guards[pl.id] = g;

            // Score this enemy planet as our primary concentrated offensive target!
            double d_emp = pl.pos.dist(my_anchor);
            double a_sc = -d_emp * 1.85 + pl.docking_spots * 7.5 + pl.docked_ships.size() * 6.0 - g * 12.0;
            if (is_ffa) {
                int owner_ships = 10;
                auto oit = gs.player_ship_count.find(pl.owner);
                if (oit != gs.player_ship_count.end()) owner_ships = oit->second;
                int my_tot = static_cast<int>(gs.my_ships.size());
                if (owner_ships < my_tot * 0.78) a_sc += 28.0; // annex weakened neighbor!
                else if (gs.turn < 160 && owner_ships > my_tot * 1.20) a_sc -= 35.0; // don't poke distant leader early
            }
            if (a_sc > best_assault_planet_score) {
                best_assault_planet_score = a_sc;
                focus_assault_planet_id = pl.id;
            }
        }

        for (const auto& es : gs.enemy_ships) {
            if (es.is_undocked()) continue;
            int guards = 0;
            auto git = planet_enemy_guards.find(es.docked_planet);
            if (es.docked_planet >= 0 && git != planet_enemy_guards.end()) {
                guards = git->second;
            } else {
                for (const auto& o : gs.enemy_ships) {
                    if (o.is_undocked() && o.pos.dist(es.pos) <= 20.0) guards++;
                }
            }

            double prio = 166.0;
            if (punish_rush_2p) prio += 130.0;
            if (guards == 0) prio += 38.0;
            else if (guards == 1) prio += 15.0;
            else prio -= std::min(42.0, (guards - 1) * 8.5);

            // Concentrated single-front assault bonus in 4P FFA so offensive fleet balls up onto 1 target planet at a time!
            if (is_ffa && es.docked_planet >= 0 && es.docked_planet == focus_assault_planet_id) {
                prio += 28.0;
            }

            prio += (255 - es.health) * 0.12;
            if (es.dock_status == DockStatus::Docking) prio += 16.0;

            if (is_ffa) {
                int owner_ships = 10;
                auto oit = gs.player_ship_count.find(es.owner);
                if (oit != gs.player_ship_count.end()) owner_ships = oit->second;
                if (gs.turn < 145 && owner_ships > static_cast<int>(gs.my_ships.size()) * 1.25) {
                    prio -= 26.0;
                }
            }

            Task t;
            t.type = TaskType::RaidMiner;
            t.target_pos = es.pos;
            t.target_ship_id = es.id;
            t.target_planet_id = es.docked_planet;
            t.base_priority = prio;
            t.capacity = std::max(2, guards + 2);
            tasks.push_back(t);
        }

        // --- TASK D: Hunt Enemy Undocked Fighters ---
        for (const auto& es : gs.enemy_ships) {
            if (!es.is_undocked()) continue;
            double prio = 128.0 + (255 - es.health) * 0.14;
            if (is_ffa) {
                double d_my_corner = es.pos.dist(gs.my_corner);
                double d_center = es.pos.dist(gs.map_center);
                if (d_my_corner < d_center) prio += 25.0;
                else prio -= 18.0;
            }
            Task t;
            t.type = TaskType::HuntFighter;
            t.target_pos = es.pos;
            t.target_ship_id = es.id;
            t.base_priority = prio;
            t.capacity = std::max(3, (n_ships / std::max(1, static_cast<int>(gs.enemy_ships.size()))) + 2);
            tasks.push_back(t);
        }

        if (!gs.enemy_ships.empty()) {
            const Ship* closest_e = &gs.enemy_ships[0];
            double best_ed = 1e18;
            for (const auto& es : gs.enemy_ships) {
                double d = es.pos.dist_sq(my_anchor);
                if (d < best_ed) { best_ed = d; closest_e = &es; }
            }
            Task overflow;
            overflow.type = closest_e->is_undocked() ? TaskType::HuntFighter : TaskType::RaidMiner;
            overflow.target_pos = closest_e->pos;
            overflow.target_ship_id = closest_e->id;
            overflow.base_priority = 60.0;
            overflow.capacity = n_ships + 10;
            tasks.push_back(overflow);
        }
    }

    void assign_tasks(
        const GameState& gs,
        const std::vector<const Ship*>& undocked_my,
        std::vector<Task>& tasks,
        std::unordered_map<int, Task>& ship_task) const
    {
        int n_ships = static_cast<int>(undocked_my.size());
        int n_tasks = static_cast<int>(tasks.size());
        if (n_ships == 0) return;

        std::vector<bool> ship_done(n_ships, false);
        constexpr double DIST_PENALTY_PER_UNIT = 2.15;

        std::vector<const Planet*> task_planet(n_tasks, nullptr);
        for (int ti = 0; ti < n_tasks; ++ti) {
            if (tasks[ti].target_planet_id >= 0) {
                auto pit = gs.planet_idx_by_id.find(tasks[ti].target_planet_id);
                if (pit != gs.planet_idx_by_id.end()) {
                    task_planet[ti] = &gs.planets[pit->second];
                }
            }
        }

        std::vector<double> base_mat(static_cast<size_t>(n_ships) * std::max(1, n_tasks), -1e18);
        for (int si = 0; si < n_ships; ++si) {
            const Ship& s = *undocked_my[si];
            double* row = &base_mat[static_cast<size_t>(si) * n_tasks];
            for (int ti = 0; ti < n_tasks; ++ti) {
                const Task& tk = tasks[ti];
                if (tk.dedicated_ship_id >= 0 && tk.dedicated_ship_id != s.id) {
                    row[ti] = -1e18;
                    continue;
                }
                Vec2 goal = tk.target_pos;
                const Planet* pl = task_planet[ti];
                double dock_bonus = 0.0;
                if (tk.type == TaskType::DockSlot && pl) {
                    Vec2 dir = (s.pos - pl->pos).normalized();
                    goal = pl->pos + dir * (pl->radius + 3.4);
                    if (s.pos.dist(pl->pos) <= pl->radius + MAX_DOCK_CENTER_OFFSET) {
                        dock_bonus = 24.0;
                    }
                }
                double d = nav.approx_dist(s.pos, goal);
                row[ti] = tk.base_priority - d * DIST_PENALTY_PER_UNIT + dock_bonus;
            }
        }

        for (int step = 0; step < n_ships; ++step) {
            int best_s = -1;
            int best_t = -1;
            double best_score = -1e17;

            for (int si = 0; si < n_ships; ++si) {
                if (ship_done[si]) continue;
                const double* row = &base_mat[static_cast<size_t>(si) * n_tasks];
                for (int ti = 0; ti < n_tasks; ++ti) {
                    const Task& tk = tasks[ti];
                    if (tk.assigned >= tk.capacity) continue;
                    double crowd_pen = (tk.capacity > 1) ? (tk.assigned * 4.0) : 0.0;
                    double sc = row[ti] - crowd_pen;
                    if (sc > best_score) {
                        best_score = sc;
                        best_s = si;
                        best_t = ti;
                    }
                }
            }

            if (best_s < 0 || best_t < 0) break;
            ship_done[best_s] = true;
            tasks[best_t].assigned += 1;

            Task assigned_tk = tasks[best_t];
            const Planet* pl = task_planet[best_t];
            if (assigned_tk.type == TaskType::DockSlot && pl) {
                Vec2 dir = (undocked_my[best_s]->pos - pl->pos).normalized();
                assigned_tk.target_pos = pl->pos + dir * (pl->radius + 3.4);
            }
            ship_task[undocked_my[best_s]->id] = assigned_tk;
        }

        for (int si = 0; si < n_ships; ++si) {
            if (!ship_done[si]) {
                Task fb;
                fb.type = TaskType::HuntFighter;
                fb.target_pos = gs.map_center;
                ship_task[undocked_my[si]->id] = fb;
            }
        }
    }

    bool is_move_collision_free_fast(
        const GameState& gs,
        const Ship& s,
        Vec2 vel,
        const std::vector<PlannedTraj>& planned,
        const LocalEnv& env,
        bool allow_ram_undocked_enemy = false) const
    {
        Vec2 p1 = s.pos + vel;
        if (p1.x < 0.58 || p1.x > gs.map_width - 0.58 ||
            p1.y < 0.58 || p1.y > gs.map_height - 0.58) {
            return false;
        }

        for (const Planet* pl : env.planets) {
            double col_r = pl->radius + SHIP_RADIUS + 0.045;
            if (min_dist_sq_moving(s.pos, vel, pl->pos, {0.0, 0.0}) <= col_r * col_r) {
                return false;
            }
        }

        constexpr double FRIENDLY_COL_R = 2.0 * SHIP_RADIUS + 0.04;
        constexpr double FRIENDLY_COL_RSQ = FRIENDLY_COL_R * FRIENDLY_COL_R;
        for (int idx : env.planned_indices) {
            const auto& pt = planned[idx];
            if (min_dist_sq_moving(s.pos, vel, pt.p0, pt.vel) <= FRIENDLY_COL_RSQ) {
                return false;
            }
        }

        constexpr double ENEMY_STAT_COL_R = 2.0 * SHIP_RADIUS + 0.045;
        constexpr double ENEMY_STAT_COL_RSQ = ENEMY_STAT_COL_R * ENEMY_STAT_COL_R;
        for (const Ship* es : env.col_enemies) {
            if (es->is_undocked()) {
                if (!allow_ram_undocked_enemy) {
                    if (min_dist_sq_moving(s.pos, vel, es->pos, {0.0, 0.0}) <= 1.02 * 1.02) {
                        return false;
                    }
                }
            } else {
                if (min_dist_sq_moving(s.pos, vel, es->pos, {0.0, 0.0}) <= ENEMY_STAT_COL_RSQ) {
                    return false;
                }
            }
        }

        return true;
    }

    PlannedTraj plan_cruise_move(
        const GameState& gs,
        const Ship& s,
        const Task& tk,
        const std::vector<PlannedTraj>& planned,
        const LocalEnv& env) const
    {
        auto [waypoint, _geo_d] = nav.query(s.pos, tk.target_pos);
        double dist_wp = s.pos.dist(waypoint);

        int desired_speed = MAX_SPEED;
        const Planet* dock_pl = nullptr;
        if (tk.type == TaskType::DockSlot && tk.target_planet_id >= 0) {
            auto pit = gs.planet_idx_by_id.find(tk.target_planet_id);
            if (pit != gs.planet_idx_by_id.end()) {
                dock_pl = &gs.planets[pit->second];
                double d_surf_dock = s.pos.dist(dock_pl->pos) - (dock_pl->radius + MAX_DOCK_CENTER_OFFSET);
                if (d_surf_dock <= MAX_SPEED && nav.segment_clear_of_planets(s.pos, tk.target_pos, 0.56, dock_pl->id)) {
                    double ideal_step = std::max(0.0, s.pos.dist(dock_pl->pos) - (dock_pl->radius + 3.1));
                    desired_speed = std::clamp(static_cast<int>(std::round(ideal_step)), 0, MAX_SPEED);
                    waypoint = dock_pl->pos;
                }
            }
        } else if (dist_wp < MAX_SPEED) {
            desired_speed = std::clamp(static_cast<int>(std::floor(dist_wp)), 0, MAX_SPEED);
        }

        bool wants_fast = (desired_speed >= 5);
        int base_deg = angle_deg_to(s.pos, waypoint);

        double best_score = -s.pos.dist(waypoint) - 2.5;
        if (dock_pl && s.pos.dist(dock_pl->pos) <= dock_pl->radius + MAX_DOCK_CENTER_OFFSET) {
            best_score += 5.0;
        }
        Move best_move = Move::noop(s.id);
        Vec2 best_vel{0.0, 0.0};

        int speeds_to_try[5] = {desired_speed, MAX_SPEED, 5, 3, 1};
        for (int sp_i = 0; sp_i < 5; ++sp_i) {
            int mag = speeds_to_try[sp_i];
            if (mag <= 0) continue;
            bool dup = false;
            for (int prev = 0; prev < sp_i; ++prev) if (speeds_to_try[prev] == mag) dup = true;
            if (dup) continue;

            for (int step = 0; step <= 180; step += 4) {
                for (int sign = -1; sign <= 1; sign += 2) {
                    if ((step == 0 || step == 180) && sign == 1) continue;
                    int deg = clip_deg(base_deg + sign * step);
                    Vec2 v = trig().vel[mag][deg];
                    if (!is_move_collision_free_fast(gs, s, v, planned, env)) continue;

                    Vec2 p1 = s.pos + v;
                    double sc = -p1.dist(waypoint);
                    if (dock_pl) {
                        double dp = p1.dist(dock_pl->pos);
                        if (dp <= dock_pl->radius + MAX_DOCK_CENTER_OFFSET && dp >= dock_pl->radius + 1.1) {
                            sc += 6.0;
                        }
                    }
                    sc -= step * 0.012;

                    if (sc > best_score) {
                        best_score = sc;
                        best_vel = v;
                        best_move = Move::make_thrust(s.id, mag, deg);
                    }
                }
                if (step >= 28 && best_move.kind == MoveKind::Thrust && sp_i == 0) {
                    break;
                }
            }
        }

        return {s.id, s.pos, best_vel, s.pos + best_vel, best_move, false, wants_fast};
    }

    PlannedTraj plan_micro_move(
        const GameState& gs,
        const Ship& s,
        const Task& tk,
        bool winning_tiebreaker,
        bool has_undocking_allies,
        Vec2 undocking_anchor,
        const std::unordered_map<int, Vec2>& enemy_pred_vel,
        const std::vector<PlannedTraj>& planned,
        const LocalEnv& env,
        const PlannedTraj* keep_candidate) const
    {
        std::vector<const Ship*> near_enemies;
        near_enemies.reserve(24);
        const Ship* nearest_fighter = nullptr;
        double nearest_fighter_d = 1e9;
        for (const auto& es : gs.enemy_ships) {
            double dsq = s.pos.dist_sq(es.pos);
            if (dsq <= 26.0 * 26.0) {
                near_enemies.push_back(&es);
                if (es.is_undocked()) {
                    double d = std::sqrt(dsq);
                    if (d < nearest_fighter_d) {
                        nearest_fighter_d = d;
                        nearest_fighter = &es;
                    }
                }
            }
        }

        Vec2 skirmish_center = nearest_fighter ? ((s.pos + nearest_fighter->pos) * 0.5) : s.pos;
        std::vector<const Ship*> local_allies;
        local_allies.reserve(24);
        double my_power = 0.0;
        double my_reinforce = 0.0;
        Vec2 ally_centroid{0.0, 0.0};
        int ally_cnt = 0;

        for (const auto& ms : gs.my_ships) {
            if (ms.pos.dist_sq(s.pos) <= 32.0 * 32.0) {
                local_allies.push_back(&ms);
            }
            if (!ms.is_undocked()) continue;
            double dsq = ms.pos.dist_sq(skirmish_center);
            if (dsq > 23.0 * 23.0) continue;
            double d = std::sqrt(dsq);
            double w = 0.55 + 0.45 * (ms.health / 255.0);
            if (d <= 14.5) {
                my_power += w;
                if (ms.id != s.id) {
                    ally_centroid += ms.pos;
                    ally_cnt++;
                }
            } else {
                my_reinforce += 0.45 * w;
                if (ms.id != s.id && ally_cnt == 0) {
                    ally_centroid += ms.pos;
                    ally_cnt++;
                }
            }
        }
        if (ally_cnt > 0) ally_centroid = ally_centroid * (1.0 / ally_cnt);
        else ally_centroid = s.pos;

        std::unordered_map<int, int> enemy_t0_engaged_count;
        for (const Ship* es : near_enemies) {
            if (!es->is_undocked()) continue;
            int cnt = 0;
            for (const Ship* ms : local_allies) {
                if (ms->pos.dist_sq(es->pos) <= WEAPON_TRIGGER_DIST * WEAPON_TRIGGER_DIST) {
                    cnt++;
                }
            }
            enemy_t0_engaged_count[es->id] = cnt;
        }

        double enemy_power = 0.0;
        for (const Ship* es : near_enemies) {
            if (!es->is_undocked()) continue;
            double d = es->pos.dist(skirmish_center);
            double w = 0.55 + 0.45 * (es->health / 255.0);
            if (d <= 14.5) enemy_power += w;
            else if (d <= 21.0) enemy_power += 0.35 * w;
        }

        const Ship* focus_enemy = nullptr;
        double best_focus_val = -1e18;
        Vec2 squad_ref = (ally_cnt > 0) ? ((ally_centroid * ally_cnt + s.pos) * (1.0 / (ally_cnt + 1))) : s.pos;
        for (const Ship* es : near_enemies) {
            double d_sq_ref = es->pos.dist(squad_ref);
            if (d_sq_ref > 21.0) continue;
            double val = -d_sq_ref * 2.2 + (255 - es->health) * 0.22;
            if (!es->is_undocked()) {
                val += 32.0;
            } else {
                int enemy_buddies = 0;
                for (const Ship* oes : near_enemies) {
                    if (oes->id != es->id && oes->is_undocked() && oes->pos.dist_sq(es->pos) <= 49.0) {
                        enemy_buddies++;
                    }
                }
                val -= enemy_buddies * 5.5;
            }
            if (es->id == tk.target_ship_id) val += 10.0;
            if (val > best_focus_val) {
                best_focus_val = val;
                focus_enemy = es;
            }
        }

        bool concave_arc_advantage = false;
        if (focus_enemy && focus_enemy->is_undocked()) {
            int allies_in_reach = 0;
            for (const Ship* ms : local_allies) {
                if (ms->is_undocked() && ms->pos.dist_sq(focus_enemy->pos) <= 12.7 * 12.7) {
                    allies_in_reach++;
                }
            }
            Vec2 arc_pt = focus_enemy->pos + (squad_ref - focus_enemy->pos).normalized() * 5.4;
            int enemies_covering_arc = 0;
            for (const Ship* es : near_enemies) {
                if (es->is_undocked() && es->pos.dist_sq(arc_pt) <= 11.5 * 11.5) {
                    enemies_covering_arc++;
                }
            }
            if (allies_in_reach >= 2 && allies_in_reach > enemies_covering_arc) {
                concave_arc_advantage = true;
            }
        }

        bool defending_miner = (tk.type == TaskType::Defend && !has_undocking_allies);
        if (!defending_miner && !has_undocking_allies && nearest_fighter) {
            for (const Ship* ms : local_allies) {
                if (ms->dock_status != DockStatus::Undocked && ms->dock_status != DockStatus::Undocking &&
                    ms->pos.dist_sq(nearest_fighter->pos) <= 14.0 * 14.0) {
                    defending_miner = true;
                    break;
                }
            }
        }

        bool late_need_aggression = (gs.turn > gs.max_turns - 45 && !winning_tiebreaker && my_power >= enemy_power * 0.92);

        double eff_my_power = my_power + 0.35 * my_reinforce;
        bool has_advantage = false;
        if (tk.type != TaskType::KiteBait && !has_undocking_allies) {
            has_advantage = (enemy_power < 1e-6) ||
                            concave_arc_advantage ||
                            late_need_aggression ||
                            (eff_my_power >= enemy_power * (defending_miner ? 0.72 : 0.99)) ||
                            (my_power >= enemy_power + 0.35);
        }
        bool severely_outnumbered = (enemy_power > eff_my_power * 1.35 + 0.3) && !defending_miner;

        auto [macro_wp, _geo_d] = nav.query(s.pos, tk.target_pos);
        bool can_kamikaze = (s.health <= 58 && tk.type != TaskType::EvadeCorner && tk.type != TaskType::KiteBait);

        struct CandMove { int mag; int deg; };
        std::vector<CandMove> cands;
        cands.reserve(184);
        cands.push_back({0, 0});
        for (int deg = 0; deg < 360; deg += 5) cands.push_back({7, deg});
        for (int deg = 0; deg < 360; deg += 10) cands.push_back({6, deg});
        for (int deg = 0; deg < 360; deg += 15) cands.push_back({5, deg});
        for (int deg = 0; deg < 360; deg += 30) cands.push_back({3, deg});
        int dir_wp = angle_deg_to(s.pos, macro_wp);
        for (int m : {1, 2, 4, 6}) cands.push_back({m, dir_wp});
        if (focus_enemy) {
            int dir_fe = angle_deg_to(s.pos, focus_enemy->pos);
            for (int off : {-20, -10, 0, 10, 20, 180}) {
                int d = clip_deg(dir_fe + off);
                for (int m : {2, 4, 6, 7}) cands.push_back({m, d});
            }
        }
        if (keep_candidate && keep_candidate->move.kind == MoveKind::Thrust) {
            cands.push_back({keep_candidate->move.thrust, keep_candidate->move.angle_deg});
        }

        double best_score = -1e18;
        Move best_move = Move::noop(s.id);
        Vec2 best_vel{0.0, 0.0};

        for (const auto& cm : cands) {
            Vec2 v = (cm.mag == 0) ? Vec2{0.0, 0.0} : trig().vel[cm.mag][cm.deg];
            if (!is_move_collision_free_fast(gs, s, v, planned, env, can_kamikaze)) {
                continue;
            }
            Vec2 p1 = s.pos + v;

            if (tk.type == TaskType::EvadeCorner) {
                double min_ed = 1e9;
                for (const Ship* es : near_enemies) min_ed = std::min(min_ed, p1.dist(es->pos));
                double sc = std::min(30.0, min_ed) * 12.0 - p1.dist(macro_wp) * 1.5;
                if (sc > best_score) {
                    best_score = sc;
                    best_vel = v;
                    best_move = Move::make_thrust(s.id, cm.mag, cm.deg);
                }
                continue;
            }

            if (tk.type == TaskType::KiteBait) {
                double min_ed = 1e9;
                for (const Ship* es : near_enemies) {
                    if (es->is_undocked()) min_ed = std::min(min_ed, p1.dist(es->pos));
                }
                double sc = -p1.dist(macro_wp) * 1.8;
                if (min_ed < 13.5) sc -= (13.5 - min_ed) * 28.0;
                else if (min_ed > 18.5) sc -= (min_ed - 18.5) * 2.5;
                else sc += 15.0;
                if (sc > best_score) {
                    best_score = sc;
                    best_vel = v;
                    best_move = Move::make_thrust(s.id, cm.mag, cm.deg);
                }
                continue;
            }

            double score = 0.0;

            bool ramming_high_value = false;
            bool unsafe_enemy_ram_risk = false;
            for (const Ship* es : near_enemies) {
                if (!es->is_undocked()) continue;
                Vec2 ev{0.0, 0.0};
                auto vit = enemy_pred_vel.find(es->id);
                if (vit != enemy_pred_vel.end()) ev = vit->second;

                double d_pred_sq = min_dist_sq_moving(s.pos, v, es->pos, ev);
                if (can_kamikaze && es->health >= 190 && d_pred_sq <= 1.05 * 1.05) {
                    ramming_high_value = true;
                } else if (!can_kamikaze && d_pred_sq <= 1.35 * 1.35) {
                    unsafe_enemy_ram_risk = true;
                }
                if (s.health >= 180 && es->health <= 80 && p1.dist_sq(es->pos) < 3.4 * 3.4) {
                    score -= (3.4 - p1.dist(es->pos)) * 18.0;
                }
            }
            if (unsafe_enemy_ram_risk) score -= 220.0;
            if (ramming_high_value) score += (200.0 - s.health);

            double t_fire = 2.0;
            for (const Ship* es : near_enemies) {
                Vec2 ev{0.0, 0.0};
                auto vit = enemy_pred_vel.find(es->id);
                if (vit != enemy_pred_vel.end()) ev = vit->second;
                double tc = first_contact_time(s.pos, v, es->pos, ev, WEAPON_TRIGGER_DIST);
                if (tc < t_fire) t_fire = tc;
            }

            double outgoing_val = 0.0;
            if (t_fire <= 1.0) {
                Vec2 my_fire_pos = s.pos + v * t_fire;
                const Ship* hit_buf[24];
                int n_hit = 0;
                for (const Ship* es : near_enemies) {
                    Vec2 ev{0.0, 0.0};
                    auto vit = enemy_pred_vel.find(es->id);
                    if (vit != enemy_pred_vel.end()) ev = vit->second;
                    Vec2 ep = es->pos + ev * t_fire;
                    double tol = es->is_undocked() ? 6.30 : 6.02;
                    if (my_fire_pos.dist_sq(ep) <= tol * tol && n_hit < 24) {
                        hit_buf[n_hit++] = es;
                    }
                }
                if (n_hit > 0) {
                    double dmg_each = static_cast<double>(WEAPON_DAMAGE) / n_hit;
                    for (int hi = 0; hi < n_hit; ++hi) {
                        const Ship* tgt = hit_buf[hi];
                        if (!tgt->is_undocked()) {
                            outgoing_val += dmg_each * 1.72;
                            if (tgt->health <= WEAPON_DAMAGE) outgoing_val += 35.0 / n_hit;
                        } else {
                            double mult = 1.06;
                            if (focus_enemy && tgt->id == focus_enemy->id) mult += 0.34;
                            if (tgt->health <= WEAPON_DAMAGE) mult += 0.58;
                            else if (tgt->health <= 128) mult += 0.24;
                            outgoing_val += dmg_each * mult;
                        }
                    }
                }
            }

            double incoming_dmg = 0.0;
            int potential_shooters = 0;
            for (const Ship* es : near_enemies) {
                if (!es->is_undocked()) continue;
                int t0_cnt = enemy_t0_engaged_count[es->id];
                bool i_was_in_t0 = (s.pos.dist_sq(es->pos) <= WEAPON_TRIGGER_DIST * WEAPON_TRIGGER_DIST);
                if (t0_cnt > 0 && !i_was_in_t0) continue;

                Vec2 ev{0.0, 0.0};
                auto vit = enemy_pred_vel.find(es->id);
                if (vit != enemy_pred_vel.end()) ev = vit->second;

                double min_d_pred_sq = min_dist_sq_moving(s.pos, v, es->pos, ev);
                double end_d_raw = p1.dist(es->pos);

                double hit_prob = 0.0;
                if (i_was_in_t0 || min_d_pred_sq <= WEAPON_TRIGGER_DIST * WEAPON_TRIGGER_DIST) {
                    hit_prob = 1.0;
                } else if (end_d_raw <= WEAPON_TRIGGER_DIST + MAX_SPEED) {
                    hit_prob = (13.0 - end_d_raw) / 7.0;
                    Vec2 to_p1 = (p1 - es->pos).normalized();
                    if (es->inferred_vel.dot(to_p1) > 2.0) {
                        hit_prob = std::min(1.0, hit_prob + 0.25);
                    }
                    hit_prob *= 0.85;
                }

                if (hit_prob > 0.01) {
                    potential_shooters++;
                    double split_allies = 1.0;
                    if (i_was_in_t0) {
                        split_allies = std::max(1, t0_cnt);
                    } else {
                        for (int pi : env.planned_indices) {
                            const auto& pt = planned[pi];
                            if (pt.p1.dist_sq(es->pos) <= 7.5 * 7.5 ||
                                min_dist_sq_moving(pt.p0, pt.vel, es->pos, ev) <= 6.5 * 6.5) {
                                split_allies += 0.88;
                            }
                        }
                    }
                    incoming_dmg += hit_prob * (WEAPON_DAMAGE / split_allies);
                }
            }

            double dmg_taken_weight = has_advantage ? 0.90 : (severely_outnumbered ? 1.85 : 1.38);
            if (incoming_dmg >= s.health - 10 && !ramming_high_value) {
                score -= 65.0;
            }
            score += outgoing_val - incoming_dmg * dmg_taken_weight;

            if (has_undocking_allies) {
                if (nearest_fighter) {
                    double df = p1.dist(nearest_fighter->pos);
                    if (df < 13.5) score -= (13.5 - df) * 14.0;
                }
                score -= p1.dist(undocking_anchor) * 2.2;
            } else if (has_advantage) {
                Vec2 goal_pt = focus_enemy ? focus_enemy->pos : macro_wp;
                double d_goal = p1.dist(goal_pt);
                if (focus_enemy) {
                    if (d_goal > 5.65) {
                        score -= (d_goal - 5.65) * 4.4;
                    } else if (d_goal < 3.6) {
                        score -= (3.6 - d_goal) * 6.0;
                    } else {
                        score += 11.0;
                    }
                } else {
                    score -= p1.dist(macro_wp) * 3.5;
                }
                if (ally_cnt > 0) {
                    double d_ally = p1.dist(ally_centroid);
                    if (d_ally > 7.0) score -= (d_ally - 7.0) * 0.85;
                }
            } else {
                bool safe_snipe = (tk.type == TaskType::RaidMiner && potential_shooters == 0);
                if (safe_snipe) {
                    double d_miner = p1.dist(tk.target_pos);
                    if (d_miner > 5.6) score -= (d_miner - 5.6) * 4.5;
                    else if (d_miner < 2.5) score -= (2.5 - d_miner) * 4.0;
                    else score += 14.0;
                } else if (nearest_fighter) {
                    double df = p1.dist(nearest_fighter->pos);
                    if (df < 13.4) {
                        score -= (13.4 - df) * (severely_outnumbered ? 10.0 : 6.5);
                    } else if (df > 15.2) {
                        score -= (df - 15.2) * 2.4;
                    } else {
                        score += 12.0;
                    }
                    if (ally_cnt > 0) {
                        score -= p1.dist(ally_centroid) * 1.6;
                    }
                } else {
                    score -= p1.dist(macro_wp) * 3.0;
                }
            }

            if (tk.type == TaskType::RaidMiner || tk.type == TaskType::DockSlot) {
                score -= p1.dist(macro_wp) * 1.15;
            }

            if (score > best_score + 1e-9) {
                best_score = score;
                best_vel = v;
                best_move = Move::make_thrust(s.id, cm.mag, cm.deg);
            }
        }

        return {s.id, s.pos, best_vel, s.pos + best_vel, best_move, true, false};
    }
};

} // namespace hyp
