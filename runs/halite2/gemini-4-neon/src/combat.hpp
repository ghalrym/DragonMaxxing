#pragma once

#include "collision_grid.hpp"
#include "nav.hpp"
#include <vector>
#include <cmath>
#include <algorithm>

namespace hyperion {

enum class MissionType : int {
    None = 0,
    Dock,
    Defend,
    SnipeDocked,
    Attack,
    Rush,
    Evade
};

struct ShipMission {
    MissionType type = MissionType::None;
    Vec2 target_pos{0.0, 0.0};
    int target_planet_id = -1;
    int target_enemy_id = -1;
    int priority = 0;
};

// Predict next-turn velocity for every enemy ship based on observed velocity + nearest target.
inline void predict_enemy_velocities(GameState& st) {
    for (auto& e : st.enemy_ships) {
        if (e.is_immobile()) {
            e.pred_vel = {0.0, 0.0};
            continue;
        }

        double best_score = 1e18;
        Vec2 best_tgt = e.pos;
        bool has_tgt = false;
        for (const auto& m : st.my_ships) {
            double d = e.pos.dist(m.pos);
            double s = m.is_immobile() ? (d - 3.5) : d;
            if (s < best_score) {
                best_score = s;
                best_tgt = m.pos;
                has_tgt = true;
            }
        }

        double obs_spd = e.obs_vel.norm();
        if (e.has_prev && obs_spd > 0.5) {
            Vec2 v_obs = (obs_spd > MAX_SPEED) ? (e.obs_vel * (MAX_SPEED / obs_spd)) : e.obs_vel;
            if (has_tgt && e.pos.dist(best_tgt) < 18.0) {
                Vec2 to_tgt = (best_tgt - e.pos).normalized();
                double align = (v_obs / std::max(obs_spd, 1e-6)).dot(to_tgt);
                if (align > 0.25) {
                    double d = e.pos.dist(best_tgt);
                    double desired_spd = std::min(static_cast<double>(MAX_SPEED), std::max(0.0, d - 3.5));
                    if (d <= 6.5) desired_spd = std::min(obs_spd, 3.0);
                    e.pred_vel = (to_tgt * 0.7 + (v_obs / std::max(obs_spd, 1e-6)) * 0.3).normalized() * desired_spd;
                } else {
                    e.pred_vel = v_obs;
                }
            } else {
                e.pred_vel = v_obs;
            }
        } else if (has_tgt && e.pos.dist(best_tgt) < 16.0) {
            double d = e.pos.dist(best_tgt);
            double desired_spd = std::min(static_cast<double>(MAX_SPEED), std::max(0.0, d - 4.0));
            e.pred_vel = (best_tgt - e.pos).normalized() * desired_spd;
        } else {
            e.pred_vel = {0.0, 0.0};
        }
    }
}

struct CombatContext {
    std::vector<double> committed_dmg_on_enemy;
    std::vector<int> committed_attackers_on_enemy;

    void init(size_t num_enemies) {
        committed_dmg_on_enemy.assign(num_enemies, 0.0);
        committed_attackers_on_enemy.assign(num_enemies, 0);
    }

    void record_friendly_shot(const GameState& st, const Vec2& p0, const Vec2& vel, double sign = 1.0) {
        double t_min = 2.0;
        int n_hit = 0;
        int hits[16];
        for (int i = 0; i < static_cast<int>(st.enemy_ships.size()); ++i) {
            const auto& e = st.enemy_ships[i];
            if (p0.dist2(e.pos) > 21.0 * 21.0) continue;
            double t = time_to_enter_range(p0, vel, e.pos, e.pred_vel, WEAPON_RANGE);
            if (t <= 1.0) {
                if (t < t_min - 0.02) {
                    t_min = t;
                    n_hit = 0;
                    hits[n_hit++] = i;
                } else if (t <= t_min + 0.02) {
                    if (n_hit < 16) hits[n_hit++] = i;
                }
            }
        }
        if (n_hit > 0) {
            double dmg = (static_cast<double>(WEAPON_DAMAGE) / n_hit) * sign;
            int delta = (sign > 0.0) ? 1 : -1;
            for (int k = 0; k < n_hit; ++k) {
                committed_dmg_on_enemy[hits[k]] = std::max(0.0, committed_dmg_on_enemy[hits[k]] + dmg);
                committed_attackers_on_enemy[hits[k]] = std::max(0, committed_attackers_on_enemy[hits[k]] + delta);
            }
        }
    }
};

// High-precision 1-turn tactical combat micro solver (supports Pass-2 joint coordinate ascent!)
inline Move compute_combat_move(const GameState& st, const CollisionGrid& grid,
                                const CombatContext& cctx, const Ship& ship,
                                const ShipMission& mission,
                                bool is_pass2 = false,
                                bool* out_found = nullptr) {
    std::vector<int> local_enemy_combat;
    std::vector<int> local_enemy_docked;
    local_enemy_combat.reserve(20);
    local_enemy_docked.reserve(20);

    double min_enemy_combat_d = 9999.0;
    int nearest_enemy_combat_idx = -1;
    double min_enemy_docked_d = 9999.0;
    int nearest_enemy_docked_idx = -1;

    for (int i = 0; i < static_cast<int>(st.enemy_ships.size()); ++i) {
        const auto& e = st.enemy_ships[i];
        double d2 = ship.pos.dist2(e.pos);
        if (d2 > 24.0 * 24.0) continue;
        double d = std::sqrt(d2);
        if (e.is_combat_ready()) {
            local_enemy_combat.push_back(i);
            if (d < min_enemy_combat_d) {
                min_enemy_combat_d = d;
                nearest_enemy_combat_idx = i;
            }
        } else {
            local_enemy_docked.push_back(i);
            if (d < min_enemy_docked_d) {
                min_enemy_docked_d = d;
                nearest_enemy_docked_idx = i;
            }
        }
    }

    if (local_enemy_combat.empty() && local_enemy_docked.empty()) {
        return navigate_to_target(st, grid, ship, mission.target_pos, MAX_SPEED, false, -1, out_found);
    }

    struct LocalAlly {
        Vec2 p0;
        Vec2 vel;
        bool committed;
        int health;
    };
    std::vector<LocalAlly> local_allies;
    local_allies.reserve(20);

    // Strictly symmetric local combat power
    double ally_power = static_cast<double>(ship.health);
    int ally_count = 1;
    Vec2 ally_centroid = ship.pos;
    int ally_centroid_n = 1;

    Vec2 rally_pos = ship.pos;
    double best_rally_score = -1e18;
    bool has_rally = false;

    // Also check trailing allies behind us (ONLY used for safe outside-lunge formation sync when d_ec >= 14.2!)
    int trailing_allies = 0;
    Vec2 trailing_centroid{0.0, 0.0};
    Vec2 near_ec_pos = (nearest_enemy_combat_idx != -1) ? st.enemy_ships[nearest_enemy_combat_idx].pos : mission.target_pos;

    for (int i = 0; i < static_cast<int>(st.my_ships.size()); ++i) {
        const auto& a = st.my_ships[i];
        if (a.id == ship.id || !a.is_combat_ready()) continue;
        double d2 = ship.pos.dist2(a.pos);
        if (d2 <= 18.0 * 18.0) {
            double d = std::sqrt(d2);
            int cidx = grid.committed_idx_by_my_idx[i];
            bool is_comm = (cidx != -1 && grid.committed[cidx].active);
            Vec2 v = is_comm ? grid.committed[cidx].vel : Vec2{0.0, 0.0};
            local_allies.push_back({a.pos, v, is_comm, a.health});
            double w = (d <= 12.0) ? 1.0 : std::max(0.25, 1.0 - (d - 12.0) / 9.0);
            ally_power += a.health * w;
            if (d <= 15.0) {
                ally_count++;
                ally_centroid += (a.pos + v);
                ally_centroid_n++;
            }
            if (nearest_enemy_combat_idx != -1 && d >= 5.0 && d <= 16.0 &&
                a.pos.dist(near_ec_pos) > min_enemy_combat_d + 2.5) {
                trailing_allies++;
                trailing_centroid += a.pos;
            }
        } else if (d2 <= 42.0 * 42.0) {
            double d = std::sqrt(d2);
            double sc = -d;
            if (nearest_enemy_combat_idx != -1) {
                sc += a.pos.dist(near_ec_pos) * 0.5;
            }
            if (sc > best_rally_score) {
                best_rally_score = sc;
                rally_pos = a.pos;
                has_rally = true;
            }
        }
    }
    ally_centroid = ally_centroid / static_cast<double>(ally_centroid_n);
    if (trailing_allies > 0) trailing_centroid = trailing_centroid / static_cast<double>(trailing_allies);

    double enemy_power = 0.0;
    int enemy_count = 0;
    for (int idx : local_enemy_combat) {
        const auto& e = st.enemy_ships[idx];
        double d = ship.pos.dist(e.pos);
        if (d <= 18.0) {
            double w = (d <= 12.0) ? 1.0 : std::max(0.25, 1.0 - (d - 12.0) / 9.0);
            enemy_power += e.health * w;
            if (d <= 15.0) enemy_count++;
        }
    }

    bool protecting_docked = false;
    Vec2 nearest_my_docked{0.0, 0.0};
    double min_my_docked_d = 9999.0;
    for (const auto& m : st.my_ships) {
        if (!m.is_immobile()) continue;
        double d = ship.pos.dist(m.pos);
        if (d < 17.5 && d < min_my_docked_d) {
            min_my_docked_d = d;
            nearest_my_docked = m.pos;
            protecting_docked = true;
        }
    }

    bool global_advantage = (static_cast<int>(st.my_ships.size()) >= static_cast<int>(st.enemy_ships.size()) + 4);
    bool only_docked_enemies = local_enemy_combat.empty() || (min_enemy_combat_d > 17.5);
    bool winning_fight = (enemy_power < 1.0) ||
                         (ally_power >= enemy_power * 1.03) ||
                         (ally_count > enemy_count && ally_power >= enemy_power * 0.90) ||
                         (!st.is_4p_active() && global_advantage && ally_power >= enemy_power * 0.94);
    bool losing_fight = (!only_docked_enemies) && (ally_power < enemy_power * 0.85);
    bool critically_wounded = (ship.health <= WEAPON_DAMAGE);
    bool is_evading = (mission.type == MissionType::Evade);
    bool is_rushing = (mission.type == MissionType::Rush);

    if (st.is_4p_active() && !protecting_docked && !only_docked_enemies) {
        // In 4P, fight fiercely when equal or ahead (never turn tail and get shot in the back!),
        // and kite cleanly whenever genuinely outnumbered (< 0.92).
        if (ally_power < enemy_power * 0.92) {
            losing_fight = true;
            winning_fight = false;
        } else if (ally_power < enemy_power * 1.12) {
            winning_fight = false;
        }
    }

    // Safe Outside-Lunge Formation Sync:
    // ONLY triggers when strictly OUTSIDE enemy lunge range (>= 14.2) and currently outnumbered at front
    // with trailing allies right behind us (so we merge safely without taking a single shot!)
    bool sync_hold = (!only_docked_enemies) && (!protecting_docked) && (!is_rushing) &&
                     (min_enemy_combat_d >= 14.2) && (min_enemy_combat_d <= 22.0) &&
                     (ally_count < enemy_count) && (trailing_allies >= 1);

    Vec2 focus_pos = mission.target_pos;
    if (mission.target_enemy_id != -1) {
        if (const Ship* te = st.get_enemy_ship(mission.target_enemy_id)) {
            focus_pos = te->pos + te->pred_vel * 0.5;
        }
    } else if (nearest_enemy_docked_idx != -1 &&
               (only_docked_enemies || mission.type == MissionType::SnipeDocked || is_rushing)) {
        focus_pos = st.enemy_ships[nearest_enemy_docked_idx].pos;
    } else if (nearest_enemy_combat_idx != -1) {
        focus_pos = st.enemy_ships[nearest_enemy_combat_idx].pos;
    }

    struct Cand { int thrust; int angle; };
    std::vector<Cand> cands;
    cands.reserve(76);
    cands.push_back({0, 0});

    for (int deg = 0; deg < 360; deg += 15) {
        cands.push_back({MAX_SPEED, deg});
    }
    for (int deg = 0; deg < 360; deg += 30) {
        cands.push_back({4, deg});
    }

    auto add_precision = [&](const Vec2& pt, bool include_standoff) {
        double d = ship.pos.dist(pt);
        if (d < 0.1) return;
        int ang = ship.pos.angle_deg_to(pt);
        cands.push_back({MAX_SPEED, ang});
        cands.push_back({5, ang});
        cands.push_back({2, ang});
        if (include_standoff && d > 5.0 && d < 12.8) {
            int exact_th = std::clamp(static_cast<int>(std::llround(d - 5.4)), 1, MAX_SPEED);
            cands.push_back({exact_th, ang});
            cands.push_back({exact_th, norm_angle(ang + 10)});
            cands.push_back({exact_th, norm_angle(ang - 10)});
        }
        int away = norm_angle(ang + 180);
        cands.push_back({MAX_SPEED, away});
        cands.push_back({MAX_SPEED, norm_angle(away + 25)});
        cands.push_back({MAX_SPEED, norm_angle(away - 25)});
    };

    add_precision(focus_pos, true);
    if (nearest_enemy_docked_idx != -1) {
        add_precision(st.enemy_ships[nearest_enemy_docked_idx].pos, true);
    }
    if (nearest_enemy_combat_idx != -1) {
        const auto& ec = st.enemy_ships[nearest_enemy_combat_idx];
        add_precision(ec.pos + ec.pred_vel, true);
        if (critically_wounded && ec.health >= 191) {
            Vec2 intercept = ec.pos + ec.pred_vel;
            double d = ship.pos.dist(intercept);
            if (d <= MAX_SPEED + 1.0) {
                int th = std::clamp(static_cast<int>(std::llround(d)), 1, MAX_SPEED);
                cands.push_back({th, ship.pos.angle_deg_to(intercept)});
            }
        }
    }
    if (has_rally) {
        int r_ang = ship.pos.angle_deg_to(rally_pos);
        cands.push_back({MAX_SPEED, r_ang});
    }

    double dmg_taken_weight = st.is_4p_active() ? 1.48 : 1.30;
    double lethal_penalty = st.is_4p_active() ? 105.0 : 95.0;
    if (is_evading) {
        dmg_taken_weight = 5.0;
        lethal_penalty = 500.0;
    } else if ((losing_fight || sync_hold) && !protecting_docked) {
        dmg_taken_weight = st.is_4p_active() ? 3.4 : 3.2;
        lethal_penalty = 210.0;
    } else if (winning_fight || is_rushing) {
        dmg_taken_weight = st.is_4p_active() ? 1.02 : 0.92;
        lethal_penalty = 65.0;
    } else if (protecting_docked) {
        dmg_taken_weight = 1.18;
        lethal_penalty = 85.0;
    }

    double best_score = -1e18;
    Move best_move = Move::noop(ship.id);
    bool found_valid = false;

    for (const auto& cand : cands) {
        Vec2 vel = Vec2::from_polar(cand.thrust, cand.angle);
        if (!grid.is_safe_move(st, ship.id, ship.pos, vel, true)) continue;
        Vec2 p1 = ship.pos + vel;

        double score = 0.0;

        // Layer 1: in Pass 1 avoid sweeping over unplanned allies; in Pass 2 all allies are committed!
        if (!is_pass2) {
            int ov = grid.check_unplanned_overlap(st, ship.id, ship.pos, vel);
            if (ov == 2) score -= 320.0;
            else if (ov == 1) score -= 60.0;
        }

        // --- 1. Exact 1-Turn Weapon Damage WE Deal (Cascading Focus-Fire!) ---
        double t_min_hit = 2.0;
        int hit_list[16];
        int n_hits = 0;

        auto check_enemy_hit = [&](int eidx) {
            const auto& e = st.enemy_ships[eidx];
            double t = time_to_enter_range(ship.pos, vel, e.pos, e.pred_vel, WEAPON_RANGE);
            if (t <= 1.0) {
                if (t < t_min_hit - 0.02) {
                    t_min_hit = t;
                    n_hits = 0;
                    hit_list[n_hits++] = eidx;
                } else if (t <= t_min_hit + 0.02) {
                    if (n_hits < 16) hit_list[n_hits++] = eidx;
                }
            }
        };

        for (int eidx : local_enemy_combat) check_enemy_hit(eidx);
        for (int eidx : local_enemy_docked) check_enemy_hit(eidx);

        double dmg_dealt_value = 0.0;
        bool hits_docked = false;
        if (n_hits > 0 && !is_evading) {
            double dmg_each = static_cast<double>(WEAPON_DAMAGE) / n_hits;
            for (int k = 0; k < n_hits; ++k) {
                int eidx = hit_list[k];
                const auto& e = st.enemy_ships[eidx];
                double rem_hp = e.health - cctx.committed_dmg_on_enemy[eidx];

                if (e.is_immobile()) hits_docked = true;

                if (rem_hp <= -8.0) {
                    dmg_dealt_value += dmg_each * 0.10;
                    continue;
                }

                double mult = e.is_immobile() ? (e.status == DockingStatus::Docking ? 3.1 : 2.85) : 1.58;
                if (e.id == mission.target_enemy_id) mult *= 1.12;

                double effective_dmg = std::min(dmg_each, std::max(0.0, rem_hp));
                dmg_dealt_value += effective_dmg * mult;

                if (cctx.committed_attackers_on_enemy[eidx] > 0 && rem_hp > 0.0) {
                    dmg_dealt_value += 28.0 + std::min(cctx.committed_dmg_on_enemy[eidx], 192.0) * 0.18;
                }
                if (e.health < MAX_SHIP_HEALTH) {
                    dmg_dealt_value += (MAX_SHIP_HEALTH - e.health) * 0.18;
                }
                if (rem_hp > 0.0 && dmg_each >= rem_hp - 0.5) {
                    dmg_dealt_value += e.is_immobile() ? 185.0 : 150.0;
                }
            }
            // Substep first-strike concentration bonus: prefer landing full 64 dmg on 1 target over splitting!
            if (n_hits == 1) {
                dmg_dealt_value += 9.0;
            }
        }
        score += dmg_dealt_value;

        // --- 2. Expected Damage WE Take (Exact Multi-Ship Sharing!) ---
        double expected_dmg_taken = 0.0;
        double lunge_threat_dmg = 0.0;
        double min_dist_to_ec_pred = 9999.0;
        double min_dist_to_ec_curr = 9999.0;

        for (int eidx : local_enemy_combat) {
            const auto& e = st.enemy_ships[eidx];
            Vec2 ep1 = e.pos + e.pred_vel;
            double d_pred = p1.dist(ep1);
            double d_curr = p1.dist(e.pos);
            if (d_pred < min_dist_to_ec_pred) min_dist_to_ec_pred = d_pred;
            if (d_curr < min_dist_to_ec_curr) min_dist_to_ec_curr = d_curr;

            double t_e = time_to_enter_range(ship.pos, vel, e.pos, e.pred_vel, WEAPON_RANGE);
            if (t_e <= 1.0) {
                double sharing = 1.0;
                Vec2 e_at_t = e.pos + e.pred_vel * t_e;
                for (const auto& la : local_allies) {
                    if (la.committed) {
                        Vec2 a_at_t = la.p0 + la.vel * t_e;
                        if (a_at_t.dist2(e_at_t) <= (WEAPON_RANGE + 0.3) * (WEAPON_RANGE + 0.3)) {
                            sharing += 1.0;
                        }
                    } else {
                        if (la.p0.dist2(e.pos) <= 13.5 * 13.5) {
                            sharing += 0.45;
                        }
                    }
                }
                expected_dmg_taken += static_cast<double>(WEAPON_DAMAGE) / sharing;
            } else if (d_curr <= 13.05) {
                double sharing = 1.0;
                for (const auto& la : local_allies) {
                    if (la.committed) {
                        if ((la.p0 + la.vel).dist2(e.pos) <= 13.2 * 13.2) sharing += 0.85;
                    } else {
                        if (la.p0.dist2(e.pos) <= 13.5 * 13.5) sharing += 0.55;
                    }
                }
                double prox = std::clamp((13.05 - d_curr) / 7.0, 0.0, 1.0);
                lunge_threat_dmg += (static_cast<double>(WEAPON_DAMAGE) / sharing) * (0.20 + 0.40 * prox);
            }

            bool pred_collide = segments_collide(ship.pos, vel, e.pos, e.pred_vel, SHIP_COLLIDE_DIST + 0.08);
            if (critically_wounded && e.health >= 191 && !is_evading && !st.is_4p_active()) {
                if (pred_collide) {
                    score += 220.0;
                } else if (d_pred < 2.2) {
                    score += (2.2 - d_pred) * 45.0;
                }
            } else {
                if (pred_collide) {
                    score -= 520.0;
                }
                if (e.health < ship.health && d_curr < 8.1) {
                    score -= (8.1 - d_curr) * 34.0;
                } else {
                    double buf = st.is_4p_active() ? 2.55 : 2.20;
                    if (d_pred < buf) {
                        score -= (buf - d_pred) * (st.is_4p_active() ? 26.0 : 30.0);
                    }
                }
            }
        }

        double total_dmg_risk = expected_dmg_taken + 0.38 * lunge_threat_dmg;
        score -= total_dmg_risk * dmg_taken_weight;
        if (expected_dmg_taken >= ship.health - 1.0 && !(critically_wounded && !st.is_4p_active() && score > 150.0)) {
            score -= lethal_penalty;
        }

        // --- 3. Tactical Positioning ---
        if (is_evading) {
            score += std::min(min_dist_to_ec_curr, 25.0) * 6.0;
            score -= p1.dist(mission.target_pos) * 3.5;
        } else if (sync_hold) {
            // Stay strictly outside 13.5 lunge range while letting trailing allies catch up!
            if (min_dist_to_ec_curr >= 13.6) {
                score += 75.0;
            } else {
                score += min_dist_to_ec_curr * 5.0;
            }
            score -= p1.dist(trailing_centroid) * 2.5;
        } else if (losing_fight && !protecting_docked && !hits_docked) {
            if (min_dist_to_ec_curr >= 13.2) {
                score += 65.0;
            } else {
                score += min_dist_to_ec_curr * 4.8;
            }
            if (has_rally) {
                score -= p1.dist(rally_pos) * 3.0;
            } else {
                score -= p1.dist(ally_centroid) * 2.0;
            }
        } else {
            if (hits_docked) {
                score += 42.0;
                if (min_dist_to_ec_curr < 15.0) {
                    score += min_dist_to_ec_curr * 3.2;
                }
            }

            double d_focus = p1.dist(focus_pos);
            if (only_docked_enemies && nearest_enemy_docked_idx != -1) {
                const auto& ed = st.enemy_ships[nearest_enemy_docked_idx];
                double d_ed = p1.dist(ed.pos);
                if (d_ed <= WEAPON_RANGE - 0.1) {
                    score += 34.0 + d_ed * 2.2;
                } else {
                    score -= d_ed * 5.0;
                }
            } else {
                if (winning_fight || is_rushing) {
                    score -= d_focus * 4.8;
                } else {
                    score -= d_focus * 3.2;
                }
            }

            if (protecting_docked && nearest_enemy_combat_idx != -1) {
                const auto& ec = st.enemy_ships[nearest_enemy_combat_idx];
                Vec2 mid = (nearest_my_docked + ec.pos) * 0.5;
                score -= p1.dist(mid) * 2.4;
            }

            int close_allies = 0;
            for (const auto& la : local_allies) {
                Vec2 ap = la.committed ? (la.p0 + la.vel) : la.p0;
                double da = p1.dist(ap);
                if (da < 1.65) {
                    score -= (1.65 - da) * 16.0;
                } else if (da <= 4.8) {
                    score += la.committed ? 12.0 : 5.5;
                    close_allies++;
                    if (close_allies >= 3) break;
                }
            }
        }

        double edge_d = std::min({p1.x, st.width - p1.x, p1.y, st.height - p1.y});
        if (edge_d < 4.0 && !is_evading) {
            score -= (4.0 - edge_d) * 3.0;
        }

        if (score > best_score) {
            best_score = score;
            best_move = Move::thrust_cmd(ship.id, cand.thrust, cand.angle);
            found_valid = true;
        }
    }

    if (!found_valid) {
        return navigate_to_target(st, grid, ship, mission.target_pos, MAX_SPEED, false, -1, out_found);
    }
    if (out_found) *out_found = true;
    return best_move;
}

} // namespace hyperion
