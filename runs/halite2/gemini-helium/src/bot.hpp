#pragma once

#include "types.hpp"
#include "geom.hpp"
#include <vector>
#include <array>
#include <unordered_map>
#include <algorithm>
#include <chrono>
#include <limits>
#include <cmath>

namespace bot {

enum class TaskKind : int {
    None = 0,
    Dock = 1,
    Defend = 2,
    Raid = 3,
    Attack = 4,
    Regroup = 5,
};

struct Task {
    TaskKind kind = TaskKind::None;
    Vec2 target_pos;
    int target_planet_id = -1;
    int target_ship_id = -1;
    double urgency = 0.0;
};

struct PlannedShip {
    int id = 0;
    Vec2 start;
    Vec2 vel;
    int health = 255;
    bool is_static = false;
    bool is_docking_now = false;
    bool active = true;
};

struct EnemyPred {
    const Ship* ship = nullptr;
    Vec2 engage_vel;
    Vec2 hold_vel;
    Vec2 ram_vel;
    bool has_ram = false;
};

class HeliumBot {
public:
    Params P;

    void init(const GameState& state) {
        num_players_init_ = state.num_players_total;
        initial_my_centroid_ = centroid(state.my_ships);
        initial_min_enemy_dist_ = 1e9;
        for (int pid = 0; pid < MAX_PLAYERS; ++pid) {
            if (pid == state.my_id || state.player_ship_counts[pid] == 0) continue;
            Vec2 c{0, 0};
            int n = 0;
            for (const auto& es : state.enemy_ships) {
                if (es.owner == pid) { c = c + es.pos; ++n; }
            }
            if (n > 0) {
                c = c / static_cast<double>(n);
                initial_min_enemy_dist_ = std::min(initial_min_enemy_dist_, initial_my_centroid_.dist(c));
            }
        }
        rush_mode_ = false;
    }

    std::vector<Move> play_turn(const GameState& state) {
        const auto t_start = std::chrono::steady_clock::now();
        const int n_my = static_cast<int>(state.my_ships.size());
        std::vector<Move> moves;
        moves.reserve(n_my);
        if (n_my == 0) return moves;

        update_rush_state(state);

        std::vector<EnemyPred> enemy_preds;
        build_enemy_preds(state, enemy_preds);

        std::vector<int> undocked_idx;
        undocked_idx.reserve(n_my);
        for (int i = 0; i < n_my; ++i) {
            if (state.my_ships[i].is_undocked()) undocked_idx.push_back(i);
        }

        std::vector<Task> tasks(n_my);
        assign_tasks(state, undocked_idx, tasks);

        std::vector<bool> want_undock(n_my, false);
        decide_undocks(state, want_undock);

        std::vector<Move> ship_moves(n_my, Move{});
        std::vector<bool> has_move(n_my, false);

        // Pass 1: Reserve all static friendly ships
        std::vector<PlannedShip> planned;
        planned.reserve(n_my);
        std::vector<int> ship_to_planned(n_my, -1);
        std::vector<int> planned_to_ship(n_my, -1);

        for (int i = 0; i < n_my; ++i) {
            const auto& sh = state.my_ships[i];
            if (!sh.is_undocked()) {
                int pidx = static_cast<int>(planned.size());
                ship_to_planned[i] = pidx;
                planned_to_ship[pidx] = i;
                planned.push_back({sh.id, sh.pos, {0.0, 0.0}, sh.health, true, false, true});
                if (want_undock[i]) {
                    ship_moves[i] = Move::undock(sh.id);
                    has_move[i] = true;
                }
            }
        }

        // Pre-decide docking for ships already inside dock range and strictly safe
        std::unordered_map<int, int> planet_dock_claimed;
        for (int i : undocked_idx) {
            const auto& sh = state.my_ships[i];
            const auto& task = tasks[i];
            if (task.kind == TaskKind::Dock && task.target_planet_id >= 0) {
                const Planet* p = state.find_planet(task.target_planet_id);
                if (p && (!p->owned || p->owner == state.my_id)) {
                    int used = static_cast<int>(p->docked_ships.size()) + planet_dock_claimed[p->id];
                    if (used < p->docking_spots && sh.can_dock_at(p->pos, p->radius) && is_safe_to_dock_here(state, sh, *p)) {
                        ship_moves[i] = Move::dock(sh.id, p->id);
                        has_move[i] = true;
                        int pidx = static_cast<int>(planned.size());
                        ship_to_planned[i] = pidx;
                        planned_to_ship[pidx] = i;
                        planned.push_back({sh.id, sh.pos, {0.0, 0.0}, sh.health, true, true, true});
                        planet_dock_claimed[p->id]++;
                    }
                }
            }
        }

        // Priority sort remaining movable ships
        std::vector<int> order;
        order.reserve(undocked_idx.size());
        std::vector<double> nearest_enemy_dist(n_my, 1e9);
        for (int i : undocked_idx) {
            if (has_move[i]) continue;
            const auto& sh = state.my_ships[i];
            double best = 1e9;
            for (const auto& es : state.enemy_ships) {
                double d = sh.pos.dist(es.pos);
                if (d < best) best = d;
            }
            nearest_enemy_dist[i] = best;
            order.push_back(i);
        }

        std::sort(order.begin(), order.end(), [&](int a, int b) {
            bool ca = nearest_enemy_dist[a] < 19.0;
            bool cb = nearest_enemy_dist[b] < 19.0;
            if (ca != cb) return ca > cb;
            if (ca && cb) {
                if (std::abs(nearest_enemy_dist[a] - nearest_enemy_dist[b]) > 1e-3)
                    return nearest_enemy_dist[a] < nearest_enemy_dist[b];
            }
            double da = state.my_ships[a].pos.dist(tasks[a].target_pos);
            double db = state.my_ships[b].pos.dist(tasks[b].target_pos);
            return da < db;
        });

        std::vector<Vec2> unplanned_starts;
        unplanned_starts.reserve(64);
        std::vector<int> nearby_enemies;
        nearby_enemies.reserve(64);
        std::vector<int> nearby_allies;
        nearby_allies.reserve(64);

        // Pass 2: Plan every remaining movable ship with wide unplanned-ally segment avoidance
        for (size_t oi = 0; oi < order.size(); ++oi) {
            int i = order[oi];
            const Ship& sh = state.my_ships[i];
            const Task& task = tasks[i];

            auto elapsed_ms = std::chrono::duration_cast<std::chrono::milliseconds>(
                std::chrono::steady_clock::now() - t_start).count();
            bool fast_budget_mode = (elapsed_ms > 1000);

            unplanned_starts.clear();
            if (!fast_budget_mode) {
                for (size_t oj = oi + 1; oj < order.size(); ++oj) {
                    const Vec2& p = state.my_ships[order[oj]].pos;
                    if (sh.pos.dist2(p) <= 16.0 * 16.0) {
                        unplanned_starts.push_back(p);
                    }
                }
            }

            bool strictly_safe = false;
            Move best_move;
            if (!fast_budget_mode && nearest_enemy_dist[i] < 20.0 && !state.enemy_ships.empty()) {
                best_move = solve_combat_move(state, sh, task, enemy_preds, planned, unplanned_starts,
                                              nearby_enemies, nearby_allies, false, strictly_safe);
            } else {
                best_move = solve_travel_move(state, sh, task, planned, unplanned_starts, fast_budget_mode, strictly_safe);
            }

            Vec2 vel = (best_move.type == MoveType::Thrust)
                ? geom::vel_for_move(best_move.thrust, best_move.angle_deg)
                : Vec2{0.0, 0.0};
            int pidx = static_cast<int>(planned.size());
            ship_to_planned[i] = pidx;
            planned_to_ship[pidx] = i;
            planned.push_back({sh.id, sh.pos, vel, sh.health, best_move.type != MoveType::Thrust, best_move.type == MoveType::Dock, true});
            ship_moves[i] = best_move;
            has_move[i] = true;
        }

        // Pass 3: Combat Coordination Refinement (sees ALL nearby allies' planned moves + squad focus-fire!)
        {
            unplanned_starts.clear();
            int refined = 0;
            for (int i : order) {
                if (refined >= 50) break;
                if (nearest_enemy_dist[i] >= 18.0 || state.enemy_ships.empty()) continue;
                auto elapsed_ms = std::chrono::duration_cast<std::chrono::milliseconds>(
                    std::chrono::steady_clock::now() - t_start).count();
                if (elapsed_ms > 850) break;

                int pidx = ship_to_planned[i];
                if (pidx < 0 || planned[pidx].is_static) continue;

                const Ship& sh = state.my_ships[i];
                Vec2 old_vel = planned[pidx].vel;
                Move old_move = ship_moves[i];
                planned[pidx].active = false;

                bool ok_new = false;
                Move new_move = solve_combat_move(state, sh, tasks[i], enemy_preds, planned, unplanned_starts,
                                                  nearby_enemies, nearby_allies, true, ok_new);
                if (ok_new) {
                    Vec2 new_vel = (new_move.type == MoveType::Thrust)
                        ? geom::vel_for_move(new_move.thrust, new_move.angle_deg)
                        : Vec2{0.0, 0.0};
                    if (is_move_safe_friendly(state, sh, new_vel, planned, 0.045, 0.04)) {
                        planned[pidx].vel = new_vel;
                        ship_moves[i] = new_move;
                    } else {
                        planned[pidx].vel = old_vel;
                        ship_moves[i] = old_move;
                    }
                } else {
                    planned[pidx].vel = old_vel;
                    ship_moves[i] = old_move;
                }
                planned[pidx].active = true;
                ++refined;
            }
        }

        // Pass 4: Fast Exact Pairwise Zero-Collision Verifier & Repair (spatial cell index + tight budget)
        {
            const int np = static_cast<int>(planned.size());
            constexpr double CELL = 16.0;
            const int gw = std::max(1, static_cast<int>(std::ceil(state.width / CELL)) + 2);
            const int gh = std::max(1, static_cast<int>(std::ceil(state.height / CELL)) + 2);
            std::vector<std::vector<int>> grid(static_cast<size_t>(gw * gh));

            for (int iter = 0; iter < 4; ++iter) {
                auto elapsed_ms = std::chrono::duration_cast<std::chrono::milliseconds>(
                    std::chrono::steady_clock::now() - t_start).count();
                if (elapsed_ms > 1050) break;

                for (auto& c : grid) c.clear();
                for (int a = 0; a < np; ++a) {
                    if (!planned[a].active) continue;
                    int cx = std::clamp(static_cast<int>(planned[a].start.x / CELL), 0, gw - 1);
                    int cy = std::clamp(static_cast<int>(planned[a].start.y / CELL), 0, gh - 1);
                    grid[cy * gw + cx].push_back(a);
                }

                bool found_conflict = false;
                for (int a = 0; a < np; ++a) {
                    if (!planned[a].active) continue;
                    int ax = std::clamp(static_cast<int>(planned[a].start.x / CELL), 0, gw - 1);
                    int ay = std::clamp(static_cast<int>(planned[a].start.y / CELL), 0, gh - 1);
                    for (int dy = -1; dy <= 1; ++dy) {
                        int ny = ay + dy;
                        if (ny < 0 || ny >= gh) continue;
                        for (int dx = -1; dx <= 1; ++dx) {
                            int nx = ax + dx;
                            if (nx < 0 || nx >= gw) continue;
                            for (int b : grid[ny * gw + nx]) {
                                if (b <= a || !planned[b].active) continue;
                                if (!geom::ships_collide(planned[a].start, planned[a].vel,
                                                         planned[b].start, planned[b].vel, 0.02)) continue;
                                found_conflict = true;
                                int tries[2] = {b, a};
                                bool fixed = false;
                                for (int k = 0; k < 2 && !fixed; ++k) {
                                    int pi = tries[k];
                                    if (planned[pi].is_static && !planned[pi].is_docking_now) continue;
                                    int si = planned_to_ship[pi];
                                    if (si < 0) continue;
                                    planned[pi].active = false;
                                    bool ok = false;
                                    Move nm = exhaustive_safe_move(state, state.my_ships[si], tasks[si].target_pos, planned, ok, 2);
                                    if (ok) {
                                        Vec2 nv = (nm.type == MoveType::Thrust) ? geom::vel_for_move(nm.thrust, nm.angle_deg) : Vec2{0, 0};
                                        planned[pi].vel = nv;
                                        planned[pi].is_static = false;
                                        planned[pi].is_docking_now = false;
                                        ship_moves[si] = nm;
                                        fixed = true;
                                    }
                                    planned[pi].active = true;
                                }
                            }
                        }
                    }
                }
                if (!found_conflict) break;
            }
        }

        for (int i = 0; i < n_my; ++i) {
            if (has_move[i] && ship_moves[i].type != MoveType::Noop) {
                moves.push_back(ship_moves[i]);
            }
        }
        return moves;
    }

private:
    int num_players_init_ = 2;
    Vec2 initial_my_centroid_{};
    double initial_min_enemy_dist_ = 1e9;
    bool rush_mode_ = false;

    static Vec2 centroid(const std::vector<Ship>& ships) {
        if (ships.empty()) return {0, 0};
        Vec2 s{0, 0};
        for (const auto& sh : ships) s = s + sh.pos;
        return s / static_cast<double>(ships.size());
    }

    int count_enemy_undocked_near(const GameState& state, const Vec2& pos, double radius) const {
        double r2 = radius * radius;
        int c = 0;
        for (const auto& es : state.enemy_ships) {
            if (es.is_undocked() && es.pos.dist2(pos) <= r2) ++c;
        }
        return c;
    }

    int count_my_undocked_near(const GameState& state, const Vec2& pos, double radius, int exclude_id = -1) const {
        double r2 = radius * radius;
        int c = 0;
        for (const auto& sh : state.my_ships) {
            if (sh.is_undocked() && sh.id != exclude_id && sh.pos.dist2(pos) <= r2) ++c;
        }
        return c;
    }

    double nearest_enemy_undocked_dist(const GameState& state, const Vec2& pos) const {
        double best = 1e9;
        for (const auto& es : state.enemy_ships) {
            if (!es.is_undocked()) continue;
            double d = es.pos.dist(pos);
            if (d < best) best = d;
        }
        return best;
    }

    bool is_safe_to_dock_here(const GameState& state, const Ship& sh, const Planet& p) const {
        if (rush_mode_ && state.turn <= 20 && num_players_init_ == 2) {
            double ed = nearest_enemy_undocked_dist(state, sh.pos);
            if (ed < 68.0) return false;
        }
        double min_ed = nearest_enemy_undocked_dist(state, sh.pos);
        if (min_ed <= 14.5) return false;

        int e_close = count_enemy_undocked_near(state, sh.pos, P.dock_enemy_danger_dist);
        int e_planet = count_enemy_undocked_near(state, p.pos, p.radius + 14.5);
        if (e_close == 0 && e_planet == 0) return true;

        int my_defenders = count_my_undocked_near(state, sh.pos, 15.0, sh.id);
        int e_threat = count_enemy_undocked_near(state, sh.pos, 26.0);
        if (e_threat > 0 && my_defenders < e_threat + 1) return false;
        return true;
    }

    void update_rush_state(const GameState& state) {
        if (num_players_init_ != 2 || state.alive_players() != 2 || state.turn > 24) {
            rush_mode_ = false;
            return;
        }
        int e_undocked = 0;
        int e_docked = 0;
        double min_d = 1e9;
        for (const auto& es : state.enemy_ships) {
            if (es.is_undocked()) ++e_undocked;
            else ++e_docked;
            for (const auto& sh : state.my_ships) {
                min_d = std::min(min_d, sh.pos.dist(es.pos));
            }
        }
        if (min_d <= 48.0 && e_undocked >= 2) {
            rush_mode_ = true;
            return;
        }
        if (state.turn >= 3 && state.turn <= 14 && initial_min_enemy_dist_ <= P.rush_detect_dist_2p) {
            if (e_docked == 0 && e_undocked >= 3 && min_d < initial_min_enemy_dist_ - 5.0 * (state.turn - 1)) {
                rush_mode_ = true;
                return;
            }
            if (e_docked >= 2 && state.my_ships.size() == 3 && state.player_undocked_counts[state.my_id] == 3 && min_d <= 85.0) {
                rush_mode_ = true;
                return;
            }
        }
        if (rush_mode_ && (e_undocked == 0 && e_docked == 0)) rush_mode_ = false;
        if (rush_mode_ && state.my_ships.size() >= 7 && state.player_docked_counts[state.my_id] >= 2) rush_mode_ = false;
    }

    void build_enemy_preds(const GameState& state, std::vector<EnemyPred>& preds) const {
        preds.clear();
        preds.reserve(state.enemy_ships.size());
        for (const auto& es : state.enemy_ships) {
            EnemyPred ep;
            ep.ship = &es;
            ep.hold_vel = {0.0, 0.0};
            ep.engage_vel = {0.0, 0.0};
            ep.ram_vel = {0.0, 0.0};
            ep.has_ram = false;
            if (es.is_undocked() && !state.my_ships.empty()) {
                double best_score = 1e9;
                const Ship* target = nullptr;
                const Ship* healthy_target = nullptr;
                double best_hd = 1e9;
                for (const auto& ms : state.my_ships) {
                    double d = es.pos.dist(ms.pos);
                    if (d > 22.0) continue;
                    double s = ms.is_defenseless() ? d * 0.85 : d;
                    if (s < best_score) {
                        best_score = s;
                        target = &ms;
                    }
                    if (!ms.is_defenseless() && d < best_hd) {
                        best_hd = d;
                        healthy_target = &ms;
                    }
                }
                if (target) {
                    double d = es.pos.dist(target->pos);
                    if (d > 1e-4) {
                        double step = std::min(static_cast<double>(MAX_SPEED), std::max(0.0, d - 1.8));
                        if (d <= 8.5) step = std::min(static_cast<double>(MAX_SPEED), std::max(0.0, d - 3.6));
                        Vec2 dir = (target->pos - es.pos) / d;
                        ep.engage_vel = dir * step;
                        if (geom::move_hits_planet_or_bound(state, es.pos, ep.engage_vel, 0.0)) {
                            ep.engage_vel = {0.0, 0.0};
                        }
                    }
                }
                if (healthy_target && best_hd <= 11.5 && (es.health <= 127 || best_hd <= 8.2)) {
                    double d = best_hd;
                    if (d > 1e-4) {
                        double step = std::min(static_cast<double>(MAX_SPEED), d);
                        Vec2 dir = (healthy_target->pos - es.pos) / d;
                        Vec2 rv = dir * step;
                        if (!geom::move_hits_planet_or_bound(state, es.pos, rv, 0.0)) {
                            ep.ram_vel = rv;
                            ep.has_ram = true;
                        }
                    }
                }
            }
            preds.push_back(ep);
        }
    }

    void decide_undocks(const GameState& state, std::vector<bool>& want_undock) const {
        bool any_unowned = false;
        for (const auto& p : state.planets) {
            if (!p.owned) { any_unowned = true; break; }
        }
        if (any_unowned) return;
        int my_undocked = state.player_undocked_counts[state.my_id];
        int my_docked = state.player_docked_counts[state.my_id];
        int max_e_undocked = 0;
        for (int pid = 0; pid < MAX_PLAYERS; ++pid) {
            if (pid != state.my_id) max_e_undocked = std::max(max_e_undocked, state.player_undocked_counts[pid]);
        }
        if (my_undocked < max_e_undocked && my_docked > 16 && state.turn > 170) {
            int to_undock = std::min(4, (my_docked - 10) / 3);
            for (size_t i = 0; i < state.my_ships.size() && to_undock > 0; ++i) {
                const auto& sh = state.my_ships[i];
                if (sh.status == DockStatus::Docked && nearest_enemy_undocked_dist(state, sh.pos) > 32.0) {
                    want_undock[i] = true;
                    --to_undock;
                }
            }
        }
    }

    Vec2 dock_goal_for(const GameState& state, const Ship& sh, const Planet& p, double ed) const {
        const Vec2 map_center{state.width * 0.5, state.height * 0.5};
        Vec2 goal_pt;
        if (ed < 65.0 && !state.enemy_ships.empty()) {
            Vec2 threat = map_center;
            double best_ed = 1e9;
            for (const auto& es : state.enemy_ships) {
                if (!es.is_undocked()) continue;
                double d = es.pos.dist(p.pos);
                if (d < best_ed) { best_ed = d; threat = es.pos; }
            }
            goal_pt = geom::shielded_dock_point(p, threat, P.dock_radius_target_offset);
        } else {
            goal_pt = geom::approach_point(sh.pos, p, P.dock_radius_target_offset);
        }
        return geom::clamp_to_bounds(goal_pt, state.width, state.height, 1.0);
    }

    void assign_tasks(const GameState& state, const std::vector<int>& undocked_idx, std::vector<Task>& tasks) const {
        if (undocked_idx.empty()) return;
        const Vec2 map_center{state.width * 0.5, state.height * 0.5};
        const bool is_2p = (num_players_init_ == 2);
        const int my_total = static_cast<int>(state.my_ships.size());
        const int my_undocked = static_cast<int>(undocked_idx.size());

        int leader_id = -1;
        int leader_score = -1;
        for (int pid = 0; pid < MAX_PLAYERS; ++pid) {
            if (pid == state.my_id || state.player_ship_counts[pid] == 0) continue;
            int sc = state.player_ship_counts[pid] + state.player_docked_counts[pid];
            if (sc > leader_score) { leader_score = sc; leader_id = pid; }
        }

        if (rush_mode_ && is_2p) {
            const Ship* rush_target = nullptr;
            Vec2 my_c = centroid(state.my_ships);
            double best_d = 1e9;
            for (const auto& es : state.enemy_ships) {
                double d = es.pos.dist(my_c) + (es.is_defenseless() ? -28.0 : 0.0);
                if (d < best_d) { best_d = d; rush_target = &es; }
            }
            if (rush_target) {
                for (int i : undocked_idx) {
                    tasks[i].kind = rush_target->is_defenseless() ? TaskKind::Raid : TaskKind::Attack;
                    tasks[i].target_pos = rush_target->pos;
                    tasks[i].target_ship_id = rush_target->id;
                    tasks[i].urgency = 100.0;
                }
                return;
            }
        }

        std::unordered_map<int, int> free_dock_spots;
        std::unordered_map<int, int> assigned_to_planet_dock;
        std::unordered_map<int, int> assigned_to_planet_raid;
        std::unordered_map<int, double> planet_enemy_dist;
        std::unordered_map<int, int> planet_enemy_combat_near;
        std::unordered_map<int, double> planet_my_min_dist;
        std::unordered_map<int, int> planet_enemies_within_45_players;

        int total_enemy_planets = 0;
        int total_free_planets = 0;
        for (const auto& p : state.planets) {
            if (!p.owned) { ++total_free_planets; free_dock_spots[p.id] = p.free_spots(); }
            else if (p.owner == state.my_id) { free_dock_spots[p.id] = p.free_spots(); }
            else ++total_enemy_planets;

            double med = 1e9;
            int ecn = 0;
            int pmask = 0;
            for (const auto& es : state.enemy_ships) {
                if (!es.is_undocked()) continue;
                double d = es.pos.dist(p.pos) - p.radius;
                if (d < med) med = d;
                if (d < 22.0) ++ecn;
                if (d < 45.0 && es.owner >= 0 && es.owner < MAX_PLAYERS) pmask |= (1 << es.owner);
            }
            planet_enemy_dist[p.id] = med;
            planet_enemy_combat_near[p.id] = ecn;
            int cnt_pl = 0;
            while (pmask) { cnt_pl += (pmask & 1); pmask >>= 1; }
            planet_enemies_within_45_players[p.id] = cnt_pl;

            double mmd = 1e9;
            for (int i : undocked_idx) {
                double d = state.my_ships[i].pos.dist(p.pos) - p.radius;
                if (d < mmd) mmd = d;
            }
            planet_my_min_dist[p.id] = mmd;
        }

        int total_e_ships = static_cast<int>(state.enemy_ships.size());
        bool winning_finish = (total_free_planets > 0 && my_total > total_e_ships * 2 && total_enemy_planets == 0);
        int my_docked_total = state.player_docked_counts[state.my_id];

        std::vector<bool> assigned(state.my_ships.size(), false);

        // Step A: Dynamic Backline Safe Expansion
        if (my_undocked >= 4 && !state.enemy_ships.empty()) {
            struct ExpTarget {
                const Planet* p;
                double value;
                int want;
            };
            std::vector<ExpTarget> exp_targets;
            for (const auto& p : state.planets) {
                if ((p.owned && p.owner != state.my_id) || free_dock_spots[p.id] <= 0) continue;
                double ed = planet_enemy_dist[p.id];
                double md = planet_my_min_dist[p.id];
                if (ed < P.exp_min_enemy_dist) continue;
                if (md > ed - 12.0 && !winning_finish) continue;
                double multi_enemy_pen = (!is_2p && planet_enemies_within_45_players[p.id] >= 2) ? P.multi_enemy_pen_4p : 0.0;
                double val = p.docking_spots * 14.0 + (!p.owned ? 34.0 : 12.0)
                           + std::min(65.0, ed - md) * 0.6 - md * 0.45 - multi_enemy_pen;
                int want = std::min(free_dock_spots[p.id], p.owned ? 3 : std::max(1, std::min(3, p.docking_spots)));
                if (state.turn < 35 && !p.owned) want = std::min(free_dock_spots[p.id], 2);
                exp_targets.push_back({&p, val, want});
            }
            std::sort(exp_targets.begin(), exp_targets.end(), [](const ExpTarget& a, const ExpTarget& b) {
                return a.value > b.value;
            });

            int cap_exp = static_cast<int>(is_2p ? P.exp_budget_cap_2p : P.exp_budget_cap_4p);
            int exp_budget = winning_finish ? my_undocked
                : std::max(0, std::min(cap_exp, static_cast<int>(my_undocked * P.exp_budget_frac)));
            if (my_docked_total < 8 && my_undocked >= 5) exp_budget = std::max(exp_budget, 3);
            int exp_used = 0;

            for (const auto& et : exp_targets) {
                if (exp_used >= exp_budget) break;
                const Planet* p = et.p;
                std::vector<std::pair<double, int>> cands;
                for (int i : undocked_idx) {
                    if (assigned[i]) continue;
                    const Ship& sh = state.my_ships[i];
                    if (nearest_enemy_undocked_dist(state, sh.pos) < 16.0) continue;
                    double d = sh.pos.dist(p->pos) - p->radius;
                    if (d > planet_enemy_dist[p->id] - 6.0 && !winning_finish) continue;
                    cands.push_back({d, i});
                }
                std::sort(cands.begin(), cands.end());
                int got = 0;
                for (const auto& [d, i] : cands) {
                    if (got >= et.want || exp_used >= exp_budget || free_dock_spots[p->id] <= 0) break;
                    tasks[i].kind = TaskKind::Dock;
                    tasks[i].target_planet_id = p->id;
                    tasks[i].target_pos = dock_goal_for(state, state.my_ships[i], *p, planet_enemy_dist[p->id]);
                    tasks[i].urgency = 40.0;
                    assigned[i] = true;
                    free_dock_spots[p->id]--;
                    assigned_to_planet_dock[p->id]++;
                    ++got;
                    ++exp_used;
                }
            }
        }

        // Step B: Weighted Planet Defense
        struct DefendNeed {
            Vec2 pos;
            int planet_id;
            int threat_count;
            double min_enemy_dist;
            int docked_count;
            int needed;
            double priority;
        };
        std::vector<DefendNeed> defend_needs;
        for (const auto& p : state.planets) {
            if (!p.owned || p.owner != state.my_id || p.docked_ships.empty()) continue;
            int e_near = 0;
            double min_ed = 1e9;
            Vec2 threat_centroid{0, 0};
            for (const auto& es : state.enemy_ships) {
                if (!es.is_undocked()) continue;
                double d = es.pos.dist(p.pos) - p.radius;
                if (d < P.defend_trigger_dist) {
                    ++e_near;
                    threat_centroid = threat_centroid + es.pos;
                    if (d < min_ed) min_ed = d;
                }
            }
            if (e_near > 0) {
                int dk = static_cast<int>(p.docked_ships.size());
                Vec2 tc = threat_centroid / static_cast<double>(e_near);
                Vec2 dir = tc - p.pos;
                double dn = dir.norm();
                Vec2 ipos = (dn > 1e-4) ? (p.pos + dir * ((p.radius + 5.0) / dn)) : p.pos;
                int cap = (dk <= 1) ? std::min(3, e_near + 1) : std::min(my_undocked, e_near + (min_ed < 16.0 ? 2 : 1));
                double prio = dk * 10.0 + std::max(0.0, 32.0 - min_ed);
                defend_needs.push_back({ipos, p.id, e_near, min_ed, dk, cap, prio});
            }
        }
        std::sort(defend_needs.begin(), defend_needs.end(), [](const DefendNeed& a, const DefendNeed& b) {
            return a.priority > b.priority;
        });

        for (const auto& dn : defend_needs) {
            std::vector<std::pair<double, int>> cands;
            for (int i : undocked_idx) {
                if (assigned[i]) continue;
                double d = state.my_ships[i].pos.dist(dn.pos);
                if (d <= dn.min_enemy_dist + 22.0) {
                    cands.push_back({d, i});
                }
            }
            std::sort(cands.begin(), cands.end());
            int count = 0;
            for (const auto& [d, i] : cands) {
                if (count >= dn.needed) break;
                tasks[i].kind = TaskKind::Defend;
                tasks[i].target_pos = dn.pos;
                tasks[i].target_planet_id = dn.planet_id;
                tasks[i].urgency = P.defend_urgency_weight + dn.priority * 0.5;
                assigned[i] = true;
                ++count;
            }
        }

        // Step C: Opportunistic Local Docking
        std::vector<int> free_ships;
        for (int i : undocked_idx) if (!assigned[i]) free_ships.push_back(i);

        std::vector<const Planet*> dock_planets;
        for (const auto& p : state.planets) {
            if ((!p.owned || p.owner == state.my_id) && free_dock_spots[p.id] > 0) {
                dock_planets.push_back(&p);
            }
        }

        int remaining = static_cast<int>(free_ships.size());
        int max_dockers_now = remaining;
        if (my_docked_total >= 4 && !state.enemy_ships.empty() && !winning_finish) {
            int min_fighters = std::min(remaining, std::max(1, static_cast<int>(my_undocked * P.min_fighters_frac)));
            max_dockers_now = std::max(0, remaining - min_fighters);
        }

        int dockers_assigned = 0;
        if (max_dockers_now > 0 && !dock_planets.empty()) {
            while (dockers_assigned < max_dockers_now) {
                double best_cost = 1e9;
                int best_ship = -1;
                const Planet* best_planet = nullptr;

                for (int si : free_ships) {
                    if (assigned[si]) continue;
                    const Ship& sh = state.my_ships[si];
                    double ship_ed = nearest_enemy_undocked_dist(state, sh.pos);
                    if (ship_ed < 16.0 && state.turn > 5) continue;

                    for (const Planet* p : dock_planets) {
                        if (free_dock_spots[p->id] <= 0) continue;
                        double d = std::max(0.0, sh.pos.dist(p->pos) - (p->radius + P.dock_radius_target_offset));
                        double ed = planet_enemy_dist[p->id];

                        if (ed < 13.5 && planet_enemy_combat_near[p->id] >= 1) continue;
                        if (state.turn <= 10 && ed < d + 8.0 && is_2p) continue;
                        if (ed < 40.0 && d > 55.0 && ship_ed < 26.0 && !winning_finish) continue;

                        double safety_pen = 0.0;
                        if (ed < 36.0) safety_pen += (36.0 - ed) * P.dock_safety_weight * (is_2p ? 0.9 : 1.35);
                        if (planet_enemy_combat_near[p->id] > 0) safety_pen += 14.0 * planet_enemy_combat_near[p->id];

                        double spot_bonus = p->docking_spots * P.dock_spot_bonus;
                        double claim_bonus = (!p->owned ? (winning_finish ? 28.0 : (state.turn <= 25 ? 11.0 : 8.0)) : 0.0);
                        double backline_bonus = (ed > 38.0 && d < 28.0) ? 12.0 : 0.0;
                        double spread_pen = assigned_to_planet_dock[p->id] * (state.turn <= 15 ? P.dock_already_assigned_pen : 1.5);
                        double center_d = p->pos.dist(map_center);
                        double center_term = (state.turn <= 20) ? -center_d * 0.08 : center_d * P.dock_center_bias;
                        double immediate_bonus = sh.can_dock_at(p->pos, p->radius) ? 16.0 : 0.0;

                        double cost = d + safety_pen + spread_pen + center_term - spot_bonus - claim_bonus - backline_bonus - immediate_bonus;
                        if (cost < best_cost) {
                            best_cost = cost;
                            best_ship = si;
                            best_planet = p;
                        }
                    }
                }

                if (best_ship < 0 || !best_planet) break;

                tasks[best_ship].kind = TaskKind::Dock;
                tasks[best_ship].target_planet_id = best_planet->id;
                tasks[best_ship].target_pos = dock_goal_for(state, state.my_ships[best_ship], *best_planet, planet_enemy_dist[best_planet->id]);
                tasks[best_ship].urgency = 15.0;
                assigned[best_ship] = true;
                free_dock_spots[best_planet->id]--;
                assigned_to_planet_dock[best_planet->id]++;
                ++dockers_assigned;
            }
        }

        // Step D: Raid & Attack with smart anti-overkill & massing
        for (int si : free_ships) {
            if (assigned[si]) continue;
            const Ship& sh = state.my_ships[si];
            double best_score = -1e9;
            Task best_task;

            int allies_near = count_my_undocked_near(state, sh.pos, 18.0, sh.id) + 1;

            for (const auto& es : state.enemy_ships) {
                if (!es.is_defenseless()) continue;
                double d = sh.pos.dist(es.pos);
                int pid = es.docked_planet;
                int defenders_near = count_enemy_undocked_near(state, es.pos, 16.0);
                int already = (pid >= 0) ? assigned_to_planet_raid[pid] : 0;

                double overkill_pen = 0.0;
                if (pid >= 0) {
                    const Planet* pl = state.find_planet(pid);
                    int p_docked = pl ? static_cast<int>(pl->docked_ships.size()) : 1;
                    int ideal = std::max(2, p_docked + defenders_near + 2);
                    if (already >= ideal) overkill_pen = (already - ideal + 1) * 14.0;
                }

                double docking_bonus = (es.status == DockStatus::Docking) ? P.raid_docking_extra : 0.0;
                double leader_bonus = (!is_2p && es.owner == leader_id) ? 7.0 : 0.0;
                double low_hp_bonus = (255 - es.health) * 0.05;
                double def_pen = std::max(0, defenders_near - allies_near + 1) * 8.0;

                double score = P.raid_value_bonus + docking_bonus + leader_bonus + low_hp_bonus
                               - d * 0.9 - overkill_pen - def_pen;
                if (score > best_score) {
                    best_score = score;
                    best_task.kind = TaskKind::Raid;
                    best_task.target_pos = es.pos;
                    best_task.target_ship_id = es.id;
                    best_task.target_planet_id = pid;
                    best_task.urgency = score;
                }
            }

            for (const auto& es : state.enemy_ships) {
                if (!es.is_undocked()) continue;
                double d = sh.pos.dist(es.pos);
                int e_near = count_enemy_undocked_near(state, es.pos, 15.0);
                int my_near = count_my_undocked_near(state, es.pos, 18.0, sh.id) + 1;
                double advantage = (my_near - e_near) * P.attack_cluster_bonus;
                double leader_bonus = (!is_2p && es.owner == leader_id) ? 4.5 : 0.0;
                double low_hp_bonus = (255 - es.health) * 0.06;

                double score = 12.0 + advantage + leader_bonus + low_hp_bonus - d * 1.0;
                if (score > best_score) {
                    best_score = score;
                    best_task.kind = TaskKind::Attack;
                    best_task.target_pos = es.pos;
                    best_task.target_ship_id = es.id;
                    best_task.target_planet_id = -1;
                    best_task.urgency = score;
                }
            }

            if (best_task.kind == TaskKind::None) {
                best_task.kind = TaskKind::Regroup;
                best_task.target_pos = map_center;
            }
            if (best_task.kind == TaskKind::Raid && best_task.target_planet_id >= 0) {
                assigned_to_planet_raid[best_task.target_planet_id]++;
            }
            tasks[si] = best_task;
            assigned[si] = true;
        }
    }

    bool is_move_safe_friendly(const GameState& state,
                               const Ship& sh,
                               const Vec2& vel,
                               const std::vector<PlannedShip>& planned,
                               double ship_fudge = 0.045,
                               double planet_fudge = 0.04) const {
        if (geom::move_hits_planet_or_bound(state, sh.pos, vel, planet_fudge)) return false;
        for (const auto& ps : planned) {
            if (!ps.active || ps.id == sh.id) continue;
            if (std::abs(sh.pos.x - ps.start.x) > 16.0 || std::abs(sh.pos.y - ps.start.y) > 16.0) continue;
            if (geom::ships_collide(sh.pos, vel, ps.start, ps.vel, ship_fudge)) return false;
        }
        return true;
    }

    int count_unplanned_segment_blocks(const Vec2& start, const Vec2& vel, const std::vector<Vec2>& unplanned_starts) const {
        int hits = 0;
        for (const auto& up : unplanned_starts) {
            if (geom::ship_planet_collide(start, vel, up, SHIP_RADIUS, 0.08)) {
                ++hits;
            }
        }
        return hits;
    }

    Move solve_travel_move(const GameState& state,
                           const Ship& sh,
                           const Task& task,
                           const std::vector<PlannedShip>& planned,
                           const std::vector<Vec2>& unplanned_starts,
                           bool fast_mode,
                           bool& out_strictly_safe) const {
        out_strictly_safe = false;
        Vec2 to_goal = task.target_pos - sh.pos;
        double dist_goal = to_goal.norm();

        if (dist_goal < 0.25) {
            if (is_move_safe_friendly(state, sh, {0.0, 0.0}, planned)) {
                out_strictly_safe = true;
                return Move::thrust_cmd(sh.id, 0, 0);
            }
        }

        int base_ang = geom::angle_deg(sh.pos, task.target_pos);
        int max_thr = std::min(MAX_SPEED, std::max(1, static_cast<int>(std::lround(dist_goal))));
        if (dist_goal >= 6.5) max_thr = MAX_SPEED;

        if (dist_goal >= 0.25) {
            Vec2 v_direct = geom::vel_for_move(max_thr, base_ang);
            if (is_move_safe_friendly(state, sh, v_direct, planned)) {
                if (fast_mode || count_unplanned_segment_blocks(sh.pos, v_direct, unplanned_starts) == 0) {
                    out_strictly_safe = true;
                    return Move::thrust_cmd(sh.id, max_thr, base_ang);
                }
            }
        }

        double best_score = -1e12;
        Move best_move = Move::thrust_cmd(sh.id, 0, 0);
        bool found = false;

        int ang_step = fast_mode ? 15 : 4;
        int thr_list_fast[3] = {max_thr, 4, 2};
        int thr_list_full[5] = {max_thr, std::max(1, max_thr - 1), 5, 3, 1};
        const int* thrs = fast_mode ? thr_list_fast : thr_list_full;
        int n_thrs = fast_mode ? 3 : 5;
        int pref_sign = (sh.id & 1) ? 1 : -1;

        for (int ti = 0; ti < n_thrs; ++ti) {
            int thr = thrs[ti];
            if (thr <= 0 || thr > MAX_SPEED) continue;
            if (ti > 0 && thr == thrs[ti - 1]) continue;

            for (int off = 0; off <= 180; off += ang_step) {
                int signs[2] = {pref_sign, -pref_sign};
                int ns = (off == 0 || off == 180) ? 1 : 2;
                for (int si = 0; si < ns; ++si) {
                    int ang = geom::wrap_deg(base_ang + signs[si] * off);
                    Vec2 v = geom::vel_for_move(thr, ang);
                    if (!is_move_safe_friendly(state, sh, v, planned)) continue;

                    Vec2 end = sh.pos + v;
                    double progress = dist_goal - end.dist(task.target_pos);
                    double score = progress * 3.0;
                    if (task.kind == TaskKind::Dock && task.target_planet_id >= 0) {
                        const Planet* p = state.find_planet(task.target_planet_id);
                        if (p && end.dist(p->pos) <= p->radius + DOCK_DIST_FROM_CENTER_EXTRA - 0.15) {
                            score += 4.0;
                        }
                    }
                    int u_blocks = fast_mode ? 0 : count_unplanned_segment_blocks(sh.pos, v, unplanned_starts);
                    score -= u_blocks * 1200.0;
                    score -= off * 0.004;

                    if (score > best_score) {
                        best_score = score;
                        best_move = Move::thrust_cmd(sh.id, thr, ang);
                        found = true;
                    }
                }
            }
            if (found && ti == 0 && best_score > 3.5) break;
        }

        if (is_move_safe_friendly(state, sh, {0.0, 0.0}, planned)) {
            int u_blocks = fast_mode ? 0 : count_unplanned_segment_blocks(sh.pos, {0.0, 0.0}, unplanned_starts);
            double score = -u_blocks * 1200.0;
            if (!found || score > best_score) {
                best_score = score;
                best_move = Move::thrust_cmd(sh.id, 0, 0);
                found = true;
            }
        }

        if (found) {
            out_strictly_safe = true;
            return best_move;
        }
        return exhaustive_safe_move(state, sh, task.target_pos, planned, out_strictly_safe, 2);
    }

    Move exhaustive_safe_move(const GameState& state,
                              const Ship& sh,
                              const Vec2& goal,
                              const std::vector<PlannedShip>& planned,
                              bool& out_strictly_safe,
                              int ang_step = 2) const {
        double best_d = 1e12;
        Move best = Move::thrust_cmd(sh.id, 0, 0);
        bool found = false;
        for (int thr = MAX_SPEED; thr >= 1; --thr) {
            for (int ang = 0; ang < 360; ang += ang_step) {
                Vec2 v = geom::vel_for_move(thr, ang);
                if (!is_move_safe_friendly(state, sh, v, planned, 0.02, 0.02)) continue;
                double d = (sh.pos + v).dist(goal);
                if (d < best_d) {
                    best_d = d;
                    best = Move::thrust_cmd(sh.id, thr, ang);
                    found = true;
                }
            }
            if (found) break;
        }
        if (!found && is_move_safe_friendly(state, sh, {0.0, 0.0}, planned, 0.02, 0.02)) {
            out_strictly_safe = true;
            return Move::thrust_cmd(sh.id, 0, 0);
        }
        out_strictly_safe = found;
        return best;
    }

    void compute_ally_dmg_on_enemies(const std::vector<int>& near_enemies,
                                     const std::vector<EnemyPred>& enemy_preds,
                                     const std::vector<int>& near_allies,
                                     const std::vector<PlannedShip>& planned,
                                     int scenario,
                                     std::vector<double>& ally_dmg_out) const {
        const int ne = static_cast<int>(near_enemies.size());
        ally_dmg_out.assign(ne, 0.0);

        auto get_ev = [&](int ei) -> const Vec2& {
            const auto& ep = enemy_preds[ei];
            if (scenario == 0) return ep.engage_vel;
            if (scenario == 2 && ep.has_ram) return ep.ram_vel;
            return ep.hold_vel;
        };

        for (int ai : near_allies) {
            const PlannedShip& ally = planned[ai];
            if (!ally.active || ally.is_static) continue;

            double min_t = 2.0;
            std::array<int, 16> hit_k{};
            int n_hit = 0;
            for (int k = 0; k < ne; ++k) {
                int ei = near_enemies[k];
                const Ship& es = *enemy_preds[ei].ship;
                const Vec2& ev = get_ev(ei);
                double t = geom::first_entry_time_moving(ally.start, ally.vel, es.pos, ev, WEAPON_RANGE);
                if (t < 0.0) continue;
                if (t < min_t - 1e-4) {
                    min_t = t;
                    n_hit = 0;
                    hit_k[n_hit++] = k;
                } else if (std::abs(t - min_t) <= 1e-4 && n_hit < 16) {
                    hit_k[n_hit++] = k;
                }
            }
            if (n_hit > 0) {
                double per = static_cast<double>(WEAPON_DAMAGE) / n_hit;
                for (int h = 0; h < n_hit; ++h) ally_dmg_out[hit_k[h]] += per;
            }
        }
    }

    double eval_combat_scenario(const Ship& sh,
                                const Vec2& v,
                                const std::vector<int>& near_enemies,
                                const std::vector<EnemyPred>& enemy_preds,
                                const std::vector<int>& near_allies,
                                const std::vector<PlannedShip>& planned,
                                const std::vector<double>& ally_dmg_on_e,
                                int scenario,
                                bool is_kamikaze_target_found,
                                bool& out_accidental_collision) const {
        out_accidental_collision = false;
        double dmg_dealt = 0.0;
        double dmg_taken = 0.0;
        double kill_bonus = 0.0;
        double death_pen = 0.0;
        double kamikaze_score = 0.0;

        bool can_ram = (sh.health <= WEAPON_DAMAGE) && is_kamikaze_target_found;

        auto get_ev = [&](int ei) -> const Vec2& {
            const auto& ep = enemy_preds[ei];
            if (scenario == 0) return ep.engage_vel;
            if (scenario == 2 && ep.has_ram) return ep.ram_vel;
            return ep.hold_vel;
        };

        for (int ei : near_enemies) {
            const Ship& es = *enemy_preds[ei].ship;
            const Vec2& ev = get_ev(ei);
            if (geom::ships_collide(sh.pos, v, es.pos, ev, 0.04)) {
                if (can_ram && es.is_undocked() && es.health >= 120) {
                    kamikaze_score += P.w_kamikaze_bonus + (es.health - sh.health) * 0.4;
                } else if (es.is_undocked() && sh.health <= es.health - 64 && sh.health <= 127) {
                    kamikaze_score += 80.0 + (es.health - sh.health) * 0.3;
                } else {
                    out_accidental_collision = true;
                    return -5000.0;
                }
            }
        }

        double my_min_t = 2.0;
        std::array<int, 32> my_hit_k{};
        int n_my_hits = 0;
        const int ne = static_cast<int>(near_enemies.size());

        for (int k = 0; k < ne; ++k) {
            int ei = near_enemies[k];
            const Ship& es = *enemy_preds[ei].ship;
            const Vec2& ev = get_ev(ei);
            double t = geom::first_entry_time_moving(sh.pos, v, es.pos, ev, WEAPON_RANGE);
            if (t < 0.0) continue;
            if (t < my_min_t - 1e-4) {
                my_min_t = t;
                n_my_hits = 0;
                my_hit_k[n_my_hits++] = k;
            } else if (std::abs(t - my_min_t) <= 1e-4 && n_my_hits < 32) {
                my_hit_k[n_my_hits++] = k;
            }
        }

        if (n_my_hits > 0) {
            double per_target = static_cast<double>(WEAPON_DAMAGE) / n_my_hits;
            for (int h = 0; h < n_my_hits; ++h) {
                int k = my_hit_k[h];
                const Ship& es = *enemy_preds[near_enemies[k]].ship;
                double w = es.is_defenseless() ? P.w_dmg_dealt_docked : P.w_dmg_dealt;
                if (es.status == DockStatus::Docking) w += 0.25;
                double hp_before = std::max(0.0, static_cast<double>(es.health) - ally_dmg_on_e[k]);
                double wounded_boost = (255.0 - hp_before) * P.focus_wounded_boost;
                double effective_dmg = std::min(per_target, std::max(8.0, hp_before));
                dmg_dealt += effective_dmg * (w + wounded_boost);
                if (hp_before > 0.0 && per_target >= hp_before) {
                    kill_bonus += es.is_defenseless() ? P.w_kill_enemy_docked : P.w_kill_enemy;
                }
            }
        }

        for (int ei : near_enemies) {
            const Ship& es = *enemy_preds[ei].ship;
            if (!es.is_undocked()) continue;
            const Vec2& ev = get_ev(ei);

            double t_me = geom::first_entry_time_moving(sh.pos, v, es.pos, ev, WEAPON_RANGE);
            if (t_me < 0.0) continue;

            bool beaten = false;
            int split = 1;
            for (int ai : near_allies) {
                const PlannedShip& ally = planned[ai];
                if (!ally.active || ally.is_static) continue;
                double t_a = geom::first_entry_time_moving(ally.start, ally.vel, es.pos, ev, WEAPON_RANGE);
                if (t_a < 0.0) continue;
                if (t_a < t_me - 1e-4) {
                    beaten = true;
                    break;
                }
                if (std::abs(t_a - t_me) <= 1e-4) {
                    ++split;
                }
            }
            if (!beaten) {
                dmg_taken += static_cast<double>(WEAPON_DAMAGE) / split;
            }
        }

        if (dmg_taken >= sh.health) {
            death_pen = P.w_death_self;
        }
        return kamikaze_score + dmg_dealt + kill_bonus - dmg_taken * P.w_dmg_taken - death_pen;
    }

    Move solve_combat_move(const GameState& state,
                           const Ship& sh,
                           const Task& task,
                           const std::vector<EnemyPred>& enemy_preds,
                           const std::vector<PlannedShip>& planned,
                           const std::vector<Vec2>& unplanned_starts,
                           std::vector<int>& near_enemies,
                           std::vector<int>& near_allies,
                           bool is_refinement_pass,
                           bool& out_strictly_safe) const {
        out_strictly_safe = false;
        near_enemies.clear();
        near_allies.clear();

        double min_e_undocked_d = 1e9;
        Vec2 nearest_e_undocked_pos = task.target_pos;
        Vec2 threat_centroid{0, 0};
        int e_undocked_15 = 0;
        bool has_high_hp_enemy_close = false;
        bool has_any_ram_enemy = false;

        for (int ei = 0; ei < static_cast<int>(enemy_preds.size()); ++ei) {
            const Ship& es = *enemy_preds[ei].ship;
            double d = sh.pos.dist(es.pos);
            if (d <= 21.0) {
                near_enemies.push_back(ei);
                if (es.is_undocked()) {
                    if (d < min_e_undocked_d) {
                        min_e_undocked_d = d;
                        nearest_e_undocked_pos = es.pos;
                    }
                    if (d <= 15.0) {
                        ++e_undocked_15;
                        threat_centroid = threat_centroid + es.pos;
                    }
                    if (d <= 14.0 && es.health >= 120) has_high_hp_enemy_close = true;
                    if (enemy_preds[ei].has_ram) has_any_ram_enemy = true;
                }
            }
        }
        if (e_undocked_15 > 0) threat_centroid = threat_centroid / static_cast<double>(e_undocked_15);

        int my_undocked_15 = 1;
        Vec2 ally_centroid{0, 0};
        int ally_c_n = 0;
        for (const auto& ms : state.my_ships) {
            if (ms.id == sh.id || !ms.is_undocked()) continue;
            double d = sh.pos.dist(ms.pos);
            if (d <= 15.0) {
                ++my_undocked_15;
                ally_centroid = ally_centroid + ms.pos;
                ++ally_c_n;
            }
        }
        if (ally_c_n > 0) ally_centroid = ally_centroid / static_cast<double>(ally_c_n);

        for (int ai = 0; ai < static_cast<int>(planned.size()); ++ai) {
            if (!planned[ai].active || planned[ai].id == sh.id || planned[ai].is_static) continue;
            if (sh.pos.dist2(planned[ai].start) <= 21.0 * 21.0) {
                near_allies.push_back(ai);
            }
        }

        std::vector<double> ally_dmg_eng, ally_dmg_hold, ally_dmg_ram;
        compute_ally_dmg_on_enemies(near_enemies, enemy_preds, near_allies, planned, 0, ally_dmg_eng);
        compute_ally_dmg_on_enemies(near_enemies, enemy_preds, near_allies, planned, 1, ally_dmg_hold);
        if (has_any_ram_enemy) {
            compute_ally_dmg_on_enemies(near_enemies, enemy_preds, near_allies, planned, 2, ally_dmg_ram);
        }

        bool outnumbered = (e_undocked_15 > my_undocked_15) || (e_undocked_15 == my_undocked_15 && sh.health <= 127 && e_undocked_15 > 0);
        if (task.kind == TaskKind::Defend && e_undocked_15 <= my_undocked_15 + 1) {
            outnumbered = false;
        }
        Vec2 regroup_target = ally_centroid;
        if (ally_c_n == 0 || outnumbered) {
            double best_ally_d = 1e9;
            for (const auto& ms : state.my_ships) {
                if (ms.id == sh.id || !ms.is_undocked()) continue;
                double d = sh.pos.dist(ms.pos);
                if (d > 4.0 && d < best_ally_d) {
                    best_ally_d = d;
                    regroup_target = ms.pos;
                }
            }
        }

        struct Cand { int thr; int ang; };
        std::vector<Cand> cands;
        cands.reserve(200);
        auto add_cand = [&](int thr, int ang) {
            int t = std::clamp(thr, 0, MAX_SPEED);
            int a = (t == 0) ? 0 : geom::wrap_deg(ang);
            cands.push_back({t, a});
        };

        add_cand(0, 0);
        int ang_goal = geom::angle_deg(sh.pos, task.target_pos);
        double dist_goal = sh.pos.dist(task.target_pos);
        int thr_goal = std::min(MAX_SPEED, std::max(1, static_cast<int>(std::lround(dist_goal))));
        add_cand(thr_goal, ang_goal);
        add_cand(MAX_SPEED, ang_goal);

        if (e_undocked_15 > 0) {
            int ang_e = geom::angle_deg(sh.pos, nearest_e_undocked_pos);
            int ang_away = geom::wrap_deg(ang_e + 180);
            int ang_away_c = geom::wrap_deg(geom::angle_deg(sh.pos, threat_centroid) + 180);
            add_cand(MAX_SPEED, ang_e);
            add_cand(MAX_SPEED, ang_away);
            add_cand(MAX_SPEED, ang_away_c);
            add_cand(MAX_SPEED, ang_e + 90);
            add_cand(MAX_SPEED, ang_e - 90);
            add_cand(4, ang_away);
            if (min_e_undocked_d > 6.1 && min_e_undocked_d < 13.5) {
                int hold_t = std::max(0, static_cast<int>(std::floor(min_e_undocked_d - 6.3)));
                add_cand(hold_t, ang_e);
            }
            if (sh.health <= WEAPON_DAMAGE) {
                for (int ei : near_enemies) {
                    const Ship& es = *enemy_preds[ei].ship;
                    if (es.is_undocked() && es.health >= 120) {
                        double d = sh.pos.dist(es.pos);
                        if (d <= 8.0) {
                            int ae = geom::angle_deg(sh.pos, es.pos);
                            add_cand(MAX_SPEED, ae);
                            add_cand(std::min(MAX_SPEED, static_cast<int>(std::ceil(d))), ae);
                        }
                    }
                }
            }
        }
        if (ally_c_n > 0) {
            int ang_a = geom::angle_deg(sh.pos, regroup_target);
            add_cand(MAX_SPEED, ang_a);
            add_cand(4, ang_a);
        }

        int step_fast = is_refinement_pass ? 15 : 10;
        for (int a = 0; a < 360; a += step_fast) add_cand(MAX_SPEED, a);
        for (int a = 0; a < 360; a += 24) add_cand(4, a);
        if (!is_refinement_pass) {
            for (int a = 0; a < 360; a += 45) add_cand(2, a);
        }
        for (int off : {-15, -8, -4, 4, 8, 15}) {
            add_cand(MAX_SPEED, ang_goal + off);
        }

        double best_score = -1e12;
        Move best_move = Move::thrust_cmd(sh.id, 0, 0);
        bool found_non_colliding = false;
        double best_fallback_score = -1e12;
        Move best_fallback_move = Move::thrust_cmd(sh.id, 0, 0);
        bool found_any_friendly_safe = false;

        const bool kamikaze_ok = (sh.health <= WEAPON_DAMAGE) && has_high_hp_enemy_close;

        for (const auto& c : cands) {
            Vec2 v = geom::vel_for_move(c.thr, c.ang);
            if (!is_move_safe_friendly(state, sh, v, planned)) continue;
            found_any_friendly_safe = true;

            Vec2 end = sh.pos + v;

            bool col_eng = false, col_hold = false, col_ram = false;
            double sc_eng = eval_combat_scenario(sh, v, near_enemies, enemy_preds, near_allies, planned, ally_dmg_eng, 0, kamikaze_ok, col_eng);
            double sc_hold = eval_combat_scenario(sh, v, near_enemies, enemy_preds, near_allies, planned, ally_dmg_hold, 1, kamikaze_ok, col_hold);

            double combat_ev;
            if (has_any_ram_enemy) {
                double sc_ram = eval_combat_scenario(sh, v, near_enemies, enemy_preds, near_allies, planned, ally_dmg_ram, 2, kamikaze_ok, col_ram);
                combat_ev = 0.50 * sc_eng + 0.30 * sc_hold + 0.20 * sc_ram;
            } else {
                combat_ev = P.w_enemy_lunged_weight * sc_eng + (1.0 - P.w_enemy_lunged_weight) * sc_hold;
            }

            double shape = 0.0;
            double progress = dist_goal - end.dist(task.target_pos);
            shape += progress * P.w_goal_progress;

            if (outnumbered && !kamikaze_ok && e_undocked_15 > 0) {
                double new_min_ed = 1e9;
                for (int ei : near_enemies) {
                    const Ship& es = *enemy_preds[ei].ship;
                    if (!es.is_undocked()) continue;
                    new_min_ed = std::min(new_min_ed, end.dist(es.pos));
                }
                shape += (new_min_ed - min_e_undocked_d) * P.w_kite_dist;
                if (new_min_ed > WEAPON_RANGE + 7.2) shape += 14.0;
                else if (new_min_ed > WEAPON_RANGE + 0.3) shape += 6.0;
                if (ally_c_n > 0) {
                    shape += (sh.pos.dist(regroup_target) - end.dist(regroup_target)) * P.w_ally_cohesion;
                }
            } else if (e_undocked_15 > 0 && my_undocked_15 > e_undocked_15) {
                if (ally_c_n > 0) {
                    double d_ally = end.dist(ally_centroid);
                    if (d_ally < 4.5) shape += 1.5;
                    else shape -= (d_ally - 4.5) * 0.2;
                }
                if (min_e_undocked_d > 6.2 && min_e_undocked_d <= 13.5 && sc_hold <= 0.0 && sc_eng < 0.0) {
                    double end_min_e = 1e9;
                    for (int ei : near_enemies) {
                        const Ship& es = *enemy_preds[ei].ship;
                        if (es.is_undocked()) end_min_e = std::min(end_min_e, end.dist(es.pos));
                    }
                    if (end_min_e > WEAPON_RANGE + 0.3) shape += P.w_hold_outside_range;
                }
            }

            // Anti-clump spacing: discourage ending too tightly packed (< 1.35) against planned allies
            if (P.w_clump_pen > 0.0) {
                for (int ai : near_allies) {
                    const PlannedShip& ally = planned[ai];
                    if (!ally.active) continue;
                    Vec2 aend = ally.start + ally.vel;
                    double d2 = end.dist2(aend);
                    if (d2 < 1.35 * 1.35) {
                        shape -= P.w_clump_pen;
                    }
                }
            }

            int e_in_strike = 0;
            for (int ei : near_enemies) {
                const Ship& es = *enemy_preds[ei].ship;
                if (es.is_undocked() && end.dist(es.pos) <= WEAPON_RANGE + MAX_SPEED) {
                    ++e_in_strike;
                }
            }
            if (e_in_strike >= 2 && my_undocked_15 < e_in_strike && !kamikaze_ok) {
                shape -= P.w_next_turn_threat_pen * (e_in_strike - my_undocked_15);
            }

            if (!unplanned_starts.empty()) {
                int u_blocks = count_unplanned_segment_blocks(sh.pos, v, unplanned_starts);
                shape -= u_blocks * 420.0;
            }

            if (end.x < 6.0 || end.x > state.width - 6.0 || end.y < 6.0 || end.y > state.height - 6.0) {
                shape -= 3.0;
            }

            double total = combat_ev + shape;

            if (!col_eng && !col_hold && !col_ram) {
                if (total > best_score) {
                    best_score = total;
                    best_move = Move::thrust_cmd(sh.id, c.thr, c.ang);
                    found_non_colliding = true;
                }
            }
            if (total > best_fallback_score) {
                best_fallback_score = total;
                best_fallback_move = Move::thrust_cmd(sh.id, c.thr, c.ang);
            }
        }

        if (found_non_colliding) {
            out_strictly_safe = true;
            return best_move;
        }
        if (found_any_friendly_safe) {
            out_strictly_safe = true;
            return best_fallback_move;
        }
        return exhaustive_safe_move(state, sh, task.target_pos, planned, out_strictly_safe, 2);
    }
};

} // namespace bot
