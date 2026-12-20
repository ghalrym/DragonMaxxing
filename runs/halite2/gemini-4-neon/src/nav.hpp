#pragma once

#include "collision_grid.hpp"
#include <cmath>
#include <limits>

namespace hyperion {

// Layer-2 dense escape solver: searches all speeds 0..7 and angles every 3 degrees
// to guarantee finding any valid collision-free move if one exists.
inline bool find_dense_safe_move(const GameState& st, const CollisionGrid& grid,
                                 const Ship& ship, const Vec2& target, Move& out_move) {
    double best_score = -1e18;
    bool found = false;

    auto try_mv = [&](int th, int ang) {
        Vec2 vel = Vec2::from_polar(th, ang);
        if (!grid.is_safe_move(st, ship.id, ship.pos, vel, true)) return;
        Vec2 p1 = ship.pos + vel;
        double sc = -p1.dist(target);
        int ov = grid.check_unplanned_overlap(st, ship.id, ship.pos, vel);
        if (ov == 2) sc -= 200.0;
        else if (ov == 1) sc -= 40.0;
        if (sc > best_score) {
            best_score = sc;
            out_move = Move::thrust_cmd(ship.id, th, ang);
            found = true;
        }
    };

    try_mv(0, 0);
    for (int th = MAX_SPEED; th >= 1; --th) {
        for (int deg = 0; deg < 360; deg += 3) {
            try_mv(th, deg);
        }
    }
    return found;
}

// Compute an optimal docking point around a planet.
// Balances speed-to-dock (closest side when enemies are far) with planet-shielding (far side when enemies are near).
inline Vec2 compute_dock_point(const GameState& st, const Planet& pl, const Vec2& ship_pos,
                               const std::vector<Vec2>& reserved_dock_pts) {
    double min_enemy_d = 9999.0;
    Vec2 threat_dir{0.0, 0.0};
    for (const auto& e : st.enemy_ships) {
        if (!e.is_combat_ready()) continue;
        double d = pl.pos.dist(e.pos);
        if (d < min_enemy_d) min_enemy_d = d;
        if (d < 85.0) {
            double w = 1.0 / (d * d + 10.0);
            Vec2 dir = (e.pos - pl.pos).normalized();
            threat_dir += dir * w;
        }
    }

    if (st.is_4p_active()) {
        Vec2 map_center{st.width * 0.5, st.height * 0.5};
        Vec2 to_center = (map_center - pl.pos).normalized();
        double dc = pl.pos.dist(map_center);
        if (dc > 10.0) {
            threat_dir += to_center * 0.0004;
        }
    }

    double safe_angle = 0.0;
    bool has_threat = (threat_dir.norm2() > 1e-12);
    if (has_threat) {
        safe_angle = std::atan2(-threat_dir.y, -threat_dir.x);
    }

    double target_r = pl.radius + 3.65;

    double safety_weight = 0.0;
    if (has_threat) {
        if (min_enemy_d < 35.0) safety_weight = 14.0;
        else if (min_enemy_d < 55.0) safety_weight = 8.0;
        else if (min_enemy_d < 80.0) safety_weight = 3.5;
        else if (st.is_4p_active()) safety_weight = 2.0;
    }

    Vec2 best_pt = pl.pos + (ship_pos - pl.pos).normalized() * target_r;
    double best_cost = 1e18;

    for (int i = 0; i < 24; ++i) {
        int deg = i * 15;
        Vec2 pt = pl.pos + Vec2::from_polar(1, deg) * target_r;
        if (!in_map_bounds(pt, st.width, st.height)) continue;

        bool bad = false;
        for (const auto& other : st.planets) {
            if (other.id == pl.id) continue;
            if (pt.dist(other.pos) < other.radius + 1.2) { bad = true; break; }
        }
        if (bad) continue;

        double cost = ship_pos.dist(pt);

        if (has_threat && safety_weight > 0.0) {
            double ang = deg * DEG_TO_RAD;
            double diff = std::atan2(std::sin(ang - safe_angle), std::cos(ang - safe_angle));
            cost += safety_weight * std::abs(diff);
        }

        for (int sid : pl.docked_ships) {
            const Ship* ds = st.get_my_ship(sid);
            if (!ds) continue;
            double d = pt.dist(ds->pos);
            if (d < 1.6) cost += 25.0;
            else if (d < 2.8) cost += 4.0 * (2.8 - d);
        }
        for (const auto& rpt : reserved_dock_pts) {
            double d = pt.dist(rpt);
            if (d < 1.6) cost += 25.0;
            else if (d < 2.8) cost += 4.0 * (2.8 - d);
        }

        if (cost < best_cost) {
            best_cost = cost;
            best_pt = pt;
        }
    }

    return best_pt;
}

// Try to find an exact 1-turn landing move into the docking ring of `pl`.
inline bool try_dock_landing(const GameState& st, const CollisionGrid& grid,
                             const Ship& ship, const Planet& pl,
                             const Vec2& preferred_pt, Move& out_move) {
    double dist_to_center = ship.pos.dist(pl.pos);
    double dock_outer = pl.radius + DOCK_RANGE_SAFE;
    if (dist_to_center > dock_outer + MAX_SPEED + 0.05) return false;

    int base_ang = ship.pos.angle_deg_to(preferred_pt);
    int planet_ang = ship.pos.angle_deg_to(pl.pos);

    double best_score = -1e18;
    Move best_move = Move::noop(ship.id);
    bool found = false;

    auto eval_candidate = [&](int thrust, int ang) {
        Vec2 vel = Vec2::from_polar(thrust, ang);
        Vec2 p1 = ship.pos + vel;
        double d_pl = p1.dist(pl.pos);
        if (d_pl > dock_outer || d_pl < pl.radius + PLANET_COLLIDE_PAD + 0.15) return;
        if (!grid.is_safe_move(st, ship.id, ship.pos, vel, true)) return;

        double score = 100.0 - p1.dist(preferred_pt) * 2.0;

        // Layer 1: don't sweep through unplanned allies
        int ov = grid.check_unplanned_overlap(st, ship.id, ship.pos, vel);
        if (ov == 2) score -= 240.0;
        else if (ov == 1) score -= 50.0;

        // Prefer staying outside the spawn ring (radius + 2.05) so we never block spawns
        if (d_pl >= pl.radius + 2.15) score += 8.0;
        else score -= 12.0;

        for (const auto& e : st.enemy_ships) {
            if (!e.is_combat_ready()) continue;
            double de = p1.dist(e.pos);
            if (de < 14.0) score -= (14.0 - de) * 6.0;
        }

        for (const auto& ally : st.my_ships) {
            if (ally.id == ship.id) continue;
            double da = p1.dist(ally.pos);
            if (da < 1.35) score -= (1.35 - da) * 20.0;
        }

        if (score > best_score) {
            best_score = score;
            best_move = Move::thrust_cmd(ship.id, thrust, ang);
            found = true;
        }
    };

    static constexpr int offsets[] = {
        0, 2, -2, 5, -5, 10, -10, 16, -16, 24, -24, 35, -35, 50, -50, 70, -70, 95, -95
    };
    for (int base : {base_ang, planet_ang}) {
        for (int off : offsets) {
            int ang = norm_angle(base + off);
            for (int th = MAX_SPEED; th >= 1; --th) {
                eval_candidate(th, ang);
            }
        }
    }
    eval_candidate(0, 0);

    if (found) {
        out_move = best_move;
        return true;
    }
    return false;
}

inline int compute_routed_angle(const GameState& st, const Vec2& p0, const Vec2& target,
                                int ignore_planet_id = -1) {
    Vec2 diff = target - p0;
    double dist = diff.norm();
    if (dist < 1e-6) return 0;
    double look_dist = std::min(dist, 28.0);
    Vec2 dir = diff / dist;
    Vec2 seg_v = dir * look_dist;

    const Planet* blocker = nullptr;
    double best_proj = 1e18;
    for (const auto& pl : st.planets) {
        if (pl.id == ignore_planet_id) continue;
        double pad_r = pl.radius + 1.05;
        if (segment_circle_collide(p0, seg_v, pl.pos, pad_r)) {
            double proj = (pl.pos - p0).dot(dir);
            if (proj > -pl.radius && proj < best_proj) {
                best_proj = proj;
                blocker = &pl;
            }
        }
    }

    int direct_ang = p0.angle_deg_to(target);
    if (!blocker) return direct_ang;

    double d_pl = p0.dist(blocker->pos);
    double avoid_r = blocker->radius + 1.35;
    double base_rad = p0.angle_rad_to(blocker->pos);
    double delta_rad = (d_pl <= avoid_r) ? (PI * 0.5) : std::asin(std::clamp(avoid_r / d_pl, -1.0, 1.0));

    double cand1 = base_rad + delta_rad;
    double cand2 = base_rad - delta_rad;

    Vec2 step1 = p0 + Vec2{std::cos(cand1), std::sin(cand1)} * 7.0;
    Vec2 step2 = p0 + Vec2{std::cos(cand2), std::sin(cand2)} * 7.0;

    double c1 = step1.dist(target) + (in_map_bounds(step1, st.width, st.height) ? 0.0 : 50.0);
    double c2 = step2.dist(target) + (in_map_bounds(step2, st.width, st.height) ? 0.0 : 50.0);

    double chosen = (c1 <= c2) ? cand1 : cand2;
    return norm_angle(static_cast<int>(std::llround(chosen * RAD_TO_DEG)));
}

// Fast collision-free navigation toward `target` for non-combat / transit ships.
// Sets `*out_found = false` ONLY if literally NO valid collision-free move exists (triggers Layer-3 yield).
inline Move navigate_to_target(const GameState& st, const CollisionGrid& grid,
                               const Ship& ship, const Vec2& target,
                               int max_speed = MAX_SPEED,
                               bool avoid_enemies = false,
                               int ignore_planet_id = -1,
                               bool* out_found = nullptr) {
    double dist = ship.pos.dist(target);
    if (dist < 0.25) {
        if (grid.is_safe_move(st, ship.id, ship.pos, {0.0, 0.0}, true)) {
            if (out_found) *out_found = true;
            return Move::noop(ship.id);
        }
    }

    int routed_ang = compute_routed_angle(st, ship.pos, target, ignore_planet_id);
    int direct_ang = ship.pos.angle_deg_to(target);

    int ideal_speed = std::clamp(static_cast<int>(std::llround(dist)), 1, max_speed);
    if (dist < max_speed && dist > 0.8) {
        ideal_speed = std::clamp(static_cast<int>(std::floor(dist + 0.4)), 1, max_speed);
    }

    std::vector<const Ship*> near_enemies;
    if (avoid_enemies) {
        for (const auto& e : st.enemy_ships) {
            if (!e.is_combat_ready()) continue;
            if (ship.pos.dist2(e.pos) < 23.0 * 23.0) {
                near_enemies.push_back(&e);
            }
        }
    }

    // Fast path: straight routed move is safe and doesn't overlap any unplanned ally
    if (near_enemies.empty()) {
        Vec2 v_fast = Vec2::from_polar(ideal_speed, routed_ang);
        if (grid.is_safe_move(st, ship.id, ship.pos, v_fast, true) &&
            grid.check_unplanned_overlap(st, ship.id, ship.pos, v_fast) == 0) {
            if (out_found) *out_found = true;
            return Move::thrust_cmd(ship.id, ideal_speed, routed_ang);
        }
    }

    double best_score = -1e18;
    Move best_move = Move::noop(ship.id);
    bool found = false;

    auto eval = [&](int th, int ang) {
        Vec2 vel = Vec2::from_polar(th, ang);
        if (!grid.is_safe_move(st, ship.id, ship.pos, vel, true)) return;
        Vec2 p1 = ship.pos + vel;

        double progress = dist - p1.dist(target);
        double score = progress * 4.0;

        if (routed_ang != direct_ang) {
            int diff = std::abs(norm_angle(ang - routed_ang));
            if (diff > 180) diff = 360 - diff;
            score += th * std::cos(diff * DEG_TO_RAD) * 3.5;
        }

        if (avoid_enemies) {
            for (const Ship* e : near_enemies) {
                Vec2 ep1 = e->pos + e->pred_vel;
                double d_pred = p1.dist(ep1);
                double d_curr = p1.dist(e->pos);
                double d_min = std::min(d_pred, d_curr);
                if (d_min < 6.5) score -= 180.0 + (6.5 - d_min) * 30.0;
                else if (d_min < 13.5) score -= (13.5 - d_min) * 14.0;
            }
        }

        // Layer 1: strongly avoid plowing over unplanned friendly ships' starting spots
        int ov = grid.check_unplanned_overlap(st, ship.id, ship.pos, vel);
        if (ov == 2) score -= 260.0;
        else if (ov == 1) score -= 55.0;

        if (score > best_score) {
            best_score = score;
            best_move = Move::thrust_cmd(ship.id, th, ang);
            found = true;
        }
    };

    static constexpr int ang_offsets[] = {
        0, 3, -3, 7, -7, 13, -13, 21, -21, 31, -31, 44, -44,
        60, -60, 80, -80, 105, -105, 135, -135, 165, -165, 180
    };

    int speeds[5];
    int n_speeds = 0;
    auto push_speed = [&](int s) {
        if (s < 0 || s > max_speed) return;
        for (int k = 0; k < n_speeds; ++k) if (speeds[k] == s) return;
        speeds[n_speeds++] = s;
    };
    push_speed(ideal_speed);
    push_speed(max_speed);
    push_speed(5);
    push_speed(3);
    push_speed(1);

    for (int off : ang_offsets) {
        int ang = norm_angle(routed_ang + off);
        for (int si = 0; si < n_speeds; ++si) {
            eval(speeds[si], ang);
        }
    }
    eval(0, 0);

    // Layer 2 dense escape scan if boxed in!
    if (!found) {
        found = find_dense_safe_move(st, grid, ship, target, best_move);
    }

    if (out_found) *out_found = found;
    return best_move;
}

} // namespace hyperion
