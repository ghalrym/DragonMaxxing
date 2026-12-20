#pragma once

#include <cmath>
#include <cstdint>
#include <vector>

namespace h2 {

constexpr double SHIP_RADIUS = 0.5;
constexpr double DOCK_RADIUS = 4.0;
constexpr double WEAPON_RADIUS = 5.0;
constexpr double EFFECTIVE_WEAPON_RANGE = WEAPON_RADIUS + 2.0 * SHIP_RADIUS; // 6.0 center-to-center
constexpr double EXPLOSION_RADIUS = 10.0;
constexpr int MAX_SPEED = 7;
constexpr int MAX_SHIP_HEALTH = 255;
constexpr int WEAPON_DAMAGE = 64;
constexpr int DOCK_TURNS = 5;
constexpr int BASE_PRODUCTIVITY = 6;
constexpr int PRODUCTION_PER_SHIP = 72;
constexpr int SPAWN_RADIUS = 2;
constexpr int MAX_TURNS = 300;
constexpr double PI = 3.14159265358979323846;

struct Vec2 {
    double x = 0.0;
    double y = 0.0;

    constexpr Vec2() = default;
    constexpr Vec2(double x_, double y_) : x(x_), y(y_) {}

    constexpr Vec2 operator+(const Vec2& o) const { return {x + o.x, y + o.y}; }
    constexpr Vec2 operator-(const Vec2& o) const { return {x - o.x, y - o.y}; }
    constexpr Vec2 operator*(double s) const { return {x * s, y * s}; }
    constexpr Vec2 operator/(double s) const { return {x / s, y / s}; }

    constexpr double dot(const Vec2& o) const { return x * o.x + y * o.y; }
    constexpr double cross(const Vec2& o) const { return x * o.y - y * o.x; }
    constexpr double norm2() const { return x * x + y * y; }
    double norm() const { return std::sqrt(x * x + y * y); }
    double dist(const Vec2& o) const { return (*this - o).norm(); }
    double dist2(const Vec2& o) const { return (*this - o).norm2(); }
};

enum class DockingStatus : int {
    Undocked = 0,
    Docking = 1,
    Docked = 2,
    Undocking = 3
};

struct Ship {
    int id = 0;
    int owner = 0;
    Vec2 pos;
    int health = 255;
    DockingStatus docking_status = DockingStatus::Undocked;
    int docked_planet = -1;
    int docking_progress = 0;
    int weapon_cooldown = 0;

    // Derived per-turn fields
    int idx = -1; // index in state.ships
    bool is_mine = false;
};

struct Planet {
    int id = 0;
    Vec2 pos;
    double radius = 0.0;
    int health = 0;
    int docking_spots = 0;
    int current_production = 0;
    int remaining_production = 0;
    bool owned = false;
    int owner = -1;
    std::vector<int> docked_ship_ids;

    // Derived per-turn fields
    int idx = -1;
    int occupied_spots = 0; // actual Docking + Docked + Undocking count
    int free_spots = 0;
    int my_docked = 0;
    int enemy_docked = 0;
};

enum class MoveType {
    Noop = 0,
    Thrust,
    Dock,
    Undock
};

struct Move {
    MoveType type = MoveType::Noop;
    int ship_id = 0;
    int thrust = 0;
    int angle_deg = 0;
    int planet_id = 0;

    static Move noop() { return {}; }
    static Move thrust_cmd(int sid, int spd, int ang) {
        Move m;
        m.type = MoveType::Thrust;
        m.ship_id = sid;
        m.thrust = spd;
        m.angle_deg = ((ang % 360) + 360) % 360;
        return m;
    }
    static Move dock_cmd(int sid, int pid) {
        Move m;
        m.type = MoveType::Dock;
        m.ship_id = sid;
        m.planet_id = pid;
        return m;
    }
    static Move undock_cmd(int sid) {
        Move m;
        m.type = MoveType::Undock;
        m.ship_id = sid;
        return m;
    }
};

struct GameState {
    int my_id = 0;
    int width = 0;
    int height = 0;
    int turn = 0;
    int num_initial_players = 2;
    int alive_players = 2;

    std::vector<Ship> ships;
    std::vector<Planet> planets;

    std::vector<int> my_ship_indices;
    std::vector<int> enemy_ship_indices;
    std::vector<int> player_ship_counts;
    std::vector<int> player_miner_counts;

    int planet_index_by_id(int pid) const {
        for (int i = 0; i < (int)planets.size(); ++i) {
            if (planets[i].id == pid) return i;
        }
        return -1;
    }
};

} // namespace h2
