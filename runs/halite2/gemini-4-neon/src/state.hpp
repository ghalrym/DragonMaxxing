#pragma once

#include "geom.hpp"

#include <iostream>
#include <string>
#include <vector>
#include <unordered_map>
#include <cstdlib>
#include <cstring>
#include <cstdio>
#include <chrono>

namespace hyperion {

enum class DockingStatus : int {
    Undocked = 0,
    Docking = 1,
    Docked = 2,
    Undocking = 3
};

enum class MoveType : int {
    Noop = 0,
    Thrust = 1,
    Dock = 2,
    Undock = 3
};

struct Move {
    MoveType type = MoveType::Noop;
    int ship_id = -1;
    int thrust = 0;
    int angle = 0;
    int target_planet_id = -1;

    static Move noop(int sid) { return {MoveType::Noop, sid, 0, 0, -1}; }
    static Move thrust_cmd(int sid, int mag, int ang) {
        if (mag <= 0) return {MoveType::Noop, sid, 0, 0, -1};
        return {MoveType::Thrust, sid, std::clamp(mag, 0, MAX_SPEED), norm_angle(ang), -1};
    }
    static Move dock_cmd(int sid, int pid) { return {MoveType::Dock, sid, 0, 0, pid}; }
    static Move undock_cmd(int sid) { return {MoveType::Undock, sid, 0, 0, -1}; }
};

struct Ship {
    int id = -1;
    int owner = -1;
    Vec2 pos;
    int health = MAX_SHIP_HEALTH;
    DockingStatus status = DockingStatus::Undocked;
    int docked_planet = -1;
    int docking_progress = 0;
    int weapon_cooldown = 0;

    // Derived per-turn tracking
    Vec2 obs_vel{0.0, 0.0};    // observed velocity from previous turn
    Vec2 pred_vel{0.0, 0.0};   // predicted velocity for current turn (enemies)
    bool has_prev = false;

    bool is_undocked() const { return status == DockingStatus::Undocked; }
    bool is_combat_ready() const { return status == DockingStatus::Undocked; }
    bool is_immobile() const { return status != DockingStatus::Undocked; }

    bool can_dock(const Vec2& planet_pos, double planet_radius) const {
        return is_undocked() &&
               pos.dist(planet_pos) <= (planet_radius + DOCK_RANGE_SAFE);
    }
};

struct Planet {
    int id = -1;
    Vec2 pos;
    int health = 0;
    double radius = 0.0;
    int docking_spots = 0;
    int current_production = 0;
    int remaining_production = 0;
    bool owned = false;
    int owner = -1;
    std::vector<int> docked_ships;

    int free_spots() const {
        int used = static_cast<int>(docked_ships.size());
        return std::max(0, docking_spots - used);
    }
    bool is_full() const { return free_spots() <= 0; }
};

// Fast ASCII token reader (zero stringstream overhead)
struct FastParser {
    const char* p;
    explicit FastParser(const char* s) : p(s) {}

    inline void skip_ws() {
        while (*p == ' ' || *p == '\t' || *p == '\r' || *p == '\n') ++p;
    }

    inline int next_int() {
        skip_ws();
        bool neg = false;
        if (*p == '-') { neg = true; ++p; }
        int v = 0;
        while (*p >= '0' && *p <= '9') {
            v = v * 10 + (*p - '0');
            ++p;
        }
        return neg ? -v : v;
    }

    inline double next_double() {
        skip_ws();
        char* end = nullptr;
        double v = std::strtod(p, &end);
        p = end;
        return v;
    }
};

struct GameState {
    int my_id = 0;
    int width = 0;
    int height = 0;
    int turn = 0;
    int initial_num_players = 2;
    int alive_players = 2;

    std::vector<Ship> my_ships;
    std::vector<Ship> enemy_ships;
    std::vector<Planet> planets;

    // Indexed lookups
    std::unordered_map<int, int> my_ship_idx;     // ship_id -> index in my_ships
    std::unordered_map<int, int> enemy_ship_idx;  // ship_id -> index in enemy_ships
    std::unordered_map<int, int> planet_idx;      // planet_id -> index in planets

    std::array<int, 4> player_ship_counts{};
    std::array<int, 4> player_undocked_counts{};
    std::array<int, 4> player_planet_counts{};

    // Persistent cross-turn memory
    std::unordered_map<int, Vec2> prev_ship_pos;
    std::unordered_map<int, int> ship_last_planet; // hysteresis for dock assignments
    std::unordered_map<int, int> ship_last_target; // hysteresis for attack targets
    std::array<Vec2, 4> spawn_centers{};
    double initial_min_enemy_dist = 999.0;
    bool enemy_rush_detected = false;
    bool rush_mode_active = false;
    bool rush_aborted = false;

    // Per-turn timing guard
    std::chrono::steady_clock::time_point turn_start;

    double elapsed_ms() const {
        auto now = std::chrono::steady_clock::now();
        return std::chrono::duration<double, std::milli>(now - turn_start).count();
    }

    bool is_4p_game() const { return initial_num_players > 2; }
    bool is_4p_active() const { return alive_players > 2; }

    void parse_frame(const std::string& line) {
        turn_start = std::chrono::steady_clock::now();

        my_ships.clear();
        enemy_ships.clear();
        planets.clear();
        my_ship_idx.clear();
        enemy_ship_idx.clear();
        planet_idx.clear();
        player_ship_counts.fill(0);
        player_undocked_counts.fill(0);
        player_planet_counts.fill(0);

        FastParser fp(line.c_str());
        int num_players = fp.next_int();
        alive_players = 0;

        for (int i = 0; i < num_players; ++i) {
            int pid = fp.next_int();
            int num_ships = fp.next_int();
            if (pid >= 0 && pid < 4) {
                player_ship_counts[pid] = num_ships;
                if (num_ships > 0) ++alive_players;
            }
            for (int j = 0; j < num_ships; ++j) {
                Ship s;
                s.id = fp.next_int();
                s.pos.x = fp.next_double();
                s.pos.y = fp.next_double();
                s.health = fp.next_int();
                (void)fp.next_double(); // deprecated vx
                (void)fp.next_double(); // deprecated vy
                s.status = static_cast<DockingStatus>(fp.next_int());
                s.docked_planet = fp.next_int();
                s.docking_progress = fp.next_int();
                s.weapon_cooldown = fp.next_int();
                s.owner = pid;

                auto it = prev_ship_pos.find(s.id);
                if (it != prev_ship_pos.end()) {
                    s.obs_vel = s.pos - it->second;
                    s.has_prev = true;
                }

                if (pid >= 0 && pid < 4 && s.is_undocked()) {
                    player_undocked_counts[pid]++;
                }

                if (pid == my_id) {
                    my_ship_idx[s.id] = static_cast<int>(my_ships.size());
                    my_ships.push_back(s);
                } else {
                    enemy_ship_idx[s.id] = static_cast<int>(enemy_ships.size());
                    enemy_ships.push_back(s);
                }
            }
        }

        int num_planets = fp.next_int();
        planets.reserve(num_planets);
        for (int i = 0; i < num_planets; ++i) {
            Planet pl;
            pl.id = fp.next_int();
            pl.pos.x = fp.next_double();
            pl.pos.y = fp.next_double();
            pl.health = fp.next_int();
            pl.radius = fp.next_double();
            pl.docking_spots = fp.next_int();
            pl.current_production = fp.next_int();
            pl.remaining_production = fp.next_int();
            int owned = fp.next_int();
            int owner_val = fp.next_int();
            pl.owned = (owned == 1);
            pl.owner = pl.owned ? owner_val : -1;
            int num_docked = fp.next_int();
            pl.docked_ships.reserve(num_docked);
            for (int k = 0; k < num_docked; ++k) {
                pl.docked_ships.push_back(fp.next_int());
            }
            if (pl.owned && pl.owner >= 0 && pl.owner < 4) {
                player_planet_counts[pl.owner]++;
            }
            planet_idx[pl.id] = static_cast<int>(planets.size());
            planets.push_back(std::move(pl));
        }

        // Turn 0 initialization
        if (turn == 0) {
            initial_num_players = num_players;
            std::array<int, 4> cnt{};
            spawn_centers.fill({0.0, 0.0});
            for (const auto& s : my_ships) {
                spawn_centers[s.owner] += s.pos;
                cnt[s.owner]++;
            }
            for (const auto& s : enemy_ships) {
                if (s.owner >= 0 && s.owner < 4) {
                    spawn_centers[s.owner] += s.pos;
                    cnt[s.owner]++;
                }
            }
            for (int p = 0; p < 4; ++p) {
                if (cnt[p] > 0) spawn_centers[p] = spawn_centers[p] / static_cast<double>(cnt[p]);
            }
            initial_min_enemy_dist = 9999.0;
            for (const auto& ms : my_ships) {
                for (const auto& es : enemy_ships) {
                    initial_min_enemy_dist = std::min(initial_min_enemy_dist, ms.pos.dist(es.pos));
                }
            }
        }

        // Update prev_ship_pos for next turn
        prev_ship_pos.clear();
        for (const auto& s : my_ships) prev_ship_pos[s.id] = s.pos;
        for (const auto& s : enemy_ships) prev_ship_pos[s.id] = s.pos;
    }

    const Planet* get_planet(int pid) const {
        auto it = planet_idx.find(pid);
        if (it == planet_idx.end()) return nullptr;
        return &planets[it->second];
    }

    const Ship* get_enemy_ship(int sid) const {
        auto it = enemy_ship_idx.find(sid);
        if (it == enemy_ship_idx.end()) return nullptr;
        return &enemy_ships[it->second];
    }

    const Ship* get_my_ship(int sid) const {
        auto it = my_ship_idx.find(sid);
        if (it == my_ship_idx.end()) return nullptr;
        return &my_ships[it->second];
    }
};

inline void send_moves(const std::vector<Move>& moves) {
    std::string out;
    out.reserve(moves.size() * 18 + 8);
    char buf[64];
    for (const auto& m : moves) {
        int n = 0;
        switch (m.type) {
            case MoveType::Noop:
                continue;
            case MoveType::Undock:
                n = std::snprintf(buf, sizeof(buf), "u %d ", m.ship_id);
                break;
            case MoveType::Dock:
                n = std::snprintf(buf, sizeof(buf), "d %d %d ", m.ship_id, m.target_planet_id);
                break;
            case MoveType::Thrust:
                if (m.thrust <= 0) continue;
                n = std::snprintf(buf, sizeof(buf), "t %d %d %d ", m.ship_id, m.thrust, norm_angle(m.angle));
                break;
        }
        if (n > 0) out.append(buf, n);
    }
    out.push_back('\n');
    std::fwrite(out.data(), 1, out.size(), stdout);
    std::fflush(stdout);
}

} // namespace hyperion
