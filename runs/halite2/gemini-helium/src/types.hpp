#pragma once

#include <cstdint>
#include <vector>
#include <array>
#include <cmath>
#include <algorithm>
#include <string>
#include <sstream>
#include <cstdlib>

namespace bot {

constexpr int MAX_PLAYERS = 4;
constexpr int MAX_SPEED = 7;
constexpr double SHIP_RADIUS = 0.5;
constexpr int MAX_SHIP_HEALTH = 255;
constexpr double WEAPON_RADIUS = 5.0;
constexpr double WEAPON_RANGE = WEAPON_RADIUS + 2.0 * SHIP_RADIUS; // 6.0 center-to-center (verified empirically)
constexpr int WEAPON_DAMAGE = 64;
constexpr double EXPLOSION_RADIUS = 10.0;
constexpr double DOCK_RADIUS = 4.0;
constexpr double DOCK_DIST_FROM_CENTER_EXTRA = DOCK_RADIUS + SHIP_RADIUS; // 4.5
constexpr int DOCK_TURNS = 5;
constexpr int BASE_PRODUCTIVITY = 6;
constexpr int PRODUCTION_PER_SHIP = 72;
constexpr double SPAWN_RADIUS = 2.0;
constexpr double COLLISION_DIST_SHIPS = 2.0 * SHIP_RADIUS; // 1.0
constexpr double PI = 3.14159265358979323846;

struct Vec2 {
    double x = 0.0;
    double y = 0.0;

    Vec2 operator+(const Vec2& o) const { return {x + o.x, y + o.y}; }
    Vec2 operator-(const Vec2& o) const { return {x - o.x, y - o.y}; }
    Vec2 operator*(double s) const { return {x * s, y * s}; }
    Vec2 operator/(double s) const { return {x / s, y / s}; }
    double dot(const Vec2& o) const { return x * o.x + y * o.y; }
    double cross(const Vec2& o) const { return x * o.y - y * o.x; }
    double norm2() const { return x * x + y * y; }
    double norm() const { return std::sqrt(norm2()); }
    double dist2(const Vec2& o) const {
        double dx = x - o.x;
        double dy = y - o.y;
        return dx * dx + dy * dy;
    }
    double dist(const Vec2& o) const { return std::sqrt(dist2(o)); }
};

enum class DockStatus : int {
    Undocked = 0,
    Docking = 1,
    Docked = 2,
    Undocking = 3,
};

struct Ship {
    int id = 0;
    int owner = 0;
    Vec2 pos;
    int health = 255;
    DockStatus status = DockStatus::Undocked;
    int docked_planet = -1;
    int docking_progress = 0;
    int weapon_cooldown = 0;

    bool is_undocked() const { return status == DockStatus::Undocked; }
    bool is_defenseless() const { return status != DockStatus::Undocked; }
    bool can_dock_at(const Vec2& p_pos, double p_radius) const {
        return pos.dist(p_pos) <= p_radius + DOCK_DIST_FROM_CENTER_EXTRA - 1e-4;
    }
};

struct Planet {
    int id = 0;
    Vec2 pos;
    int health = 0;
    double radius = 0.0;
    int docking_spots = 0;
    int current_production = 0;
    int remaining_production = 0;
    bool owned = false;
    int owner = -1;
    std::vector<int> docked_ships;

    int free_spots() const { return std::max(0, docking_spots - static_cast<int>(docked_ships.size())); }
    bool is_full() const { return static_cast<int>(docked_ships.size()) >= docking_spots; }
};

struct GameState {
    int width = 240;
    int height = 160;
    int my_id = 0;
    int turn = 0;
    int num_players_total = 2;
    std::vector<Ship> my_ships;
    std::vector<Ship> enemy_ships;
    std::array<int, MAX_PLAYERS> player_ship_counts{};
    std::array<int, MAX_PLAYERS> player_undocked_counts{};
    std::array<int, MAX_PLAYERS> player_docked_counts{};
    std::vector<Planet> planets;

    const Planet* find_planet(int id) const {
        for (const auto& p : planets) {
            if (p.id == id) return &p;
        }
        return nullptr;
    }

    int alive_players() const {
        int c = 0;
        for (int i = 0; i < MAX_PLAYERS; ++i) {
            if (player_ship_counts[i] > 0) ++c;
        }
        return c;
    }
};

enum class MoveType : int {
    Noop = 0,
    Thrust = 1,
    Dock = 2,
    Undock = 3,
};

struct Move {
    MoveType type = MoveType::Noop;
    int ship_id = 0;
    int thrust = 0;
    int angle_deg = 0;
    int dock_to = -1;

    static Move dock(int sid, int pid) { return {MoveType::Dock, sid, 0, 0, pid}; }
    static Move undock(int sid) { return {MoveType::Undock, sid, 0, 0, -1}; }
    static Move thrust_cmd(int sid, int thr, int ang) {
        int a = ((ang % 360) + 360) % 360;
        int t = std::clamp(thr, 0, MAX_SPEED);
        return {MoveType::Thrust, sid, t, a, -1};
    }
};

struct Params {
    // Strategic / expansion weights (tuned via 3-round self-play sweep: ultra_econ champion)
    double dock_radius_target_offset = 4.1;   // target dist from planet surface (inside 4.5 dock range, wide spawn ring)
    double dock_enemy_danger_dist = 18.5;
    double dock_spot_bonus = 2.8;
    double dock_safety_weight = 0.65;
    double dock_center_bias = 0.12;
    double dock_already_assigned_pen = 6.0;
    double exp_budget_frac = 0.45;            // fraction of undocked ships allocated to dedicated safe expansion
    double exp_budget_cap_2p = 18.0;
    double exp_budget_cap_4p = 26.0;
    double exp_min_enemy_dist = 27.0;         // minimum enemy distance for safe backline expansion
    double min_fighters_frac = 0.38;          // minimum fraction kept for fighting when docked >= 4
    double multi_enemy_pen_4p = 18.0;

    // Raid / defend / attack
    double raid_value_bonus = 32.0;
    double raid_docking_extra = 15.0;
    double defend_urgency_weight = 22.0;
    double defend_trigger_dist = 32.0;
    double attack_cluster_bonus = 5.0;

    // Rush / opening
    double rush_detect_dist_2p = 90.0;

    // Combat micro weights (decisive aggression + coordinated squad focus-fire)
    double w_dmg_dealt = 2.7;
    double w_dmg_dealt_docked = 3.4;
    double w_dmg_taken = 1.6;
    double w_kill_enemy = 230.0;
    double w_kill_enemy_docked = 135.0;
    double w_death_self = 145.0;
    double w_kamikaze_bonus = 195.0;
    double w_goal_progress = 2.6;
    double w_kite_dist = 2.4;
    double w_ally_cohesion = 0.7;
    double w_unplanned_block_pen = 3.5;
    double w_next_turn_threat_pen = 16.0;
    double w_enemy_lunged_weight = 0.40;
    double w_hold_outside_range = 10.0;
    double w_clump_pen = 1.0;                 // mild penalty for ending < 1.35 from an ally (reduces self-collisions)
    double focus_wounded_boost = 0.005;       // bonus per missing enemy HP for coordinated focus-fire

    void apply_overrides(const std::string& spec) {
        if (spec.empty()) return;
        std::stringstream ss(spec);
        std::string item;
        while (std::getline(ss, item, ',')) {
            auto eq = item.find('=');
            if (eq == std::string::npos) continue;
            std::string k = item.substr(0, eq);
            double v = std::strtod(item.substr(eq + 1).c_str(), nullptr);
            if (k == "dock_offset") dock_radius_target_offset = v;
            else if (k == "dock_danger") dock_enemy_danger_dist = v;
            else if (k == "dock_spot") dock_spot_bonus = v;
            else if (k == "dock_safety") dock_safety_weight = v;
            else if (k == "dock_spread") dock_already_assigned_pen = v;
            else if (k == "exp_frac") exp_budget_frac = v;
            else if (k == "exp_cap_2p") exp_budget_cap_2p = v;
            else if (k == "exp_cap_4p") exp_budget_cap_4p = v;
            else if (k == "exp_ed") exp_min_enemy_dist = v;
            else if (k == "min_fight") min_fighters_frac = v;
            else if (k == "multi_e_pen") multi_enemy_pen_4p = v;
            else if (k == "raid_bonus") raid_value_bonus = v;
            else if (k == "raid_dock") raid_docking_extra = v;
            else if (k == "def_trig") defend_trigger_dist = v;
            else if (k == "atk_cluster") attack_cluster_bonus = v;
            else if (k == "rush_dist") rush_detect_dist_2p = v;
            else if (k == "w_dealt") w_dmg_dealt = v;
            else if (k == "w_dealt_dk") w_dmg_dealt_docked = v;
            else if (k == "w_taken") w_dmg_taken = v;
            else if (k == "w_kill") w_kill_enemy = v;
            else if (k == "w_death") w_death_self = v;
            else if (k == "w_goal") w_goal_progress = v;
            else if (k == "w_kite") w_kite_dist = v;
            else if (k == "w_clump") w_clump_pen = v;
            else if (k == "w_focus") focus_wounded_boost = v;
            else if (k == "w_lunge") w_enemy_lunged_weight = v;
            else if (k == "w_threat") w_next_turn_threat_pen = v;
        }
    }
};

} // namespace bot
