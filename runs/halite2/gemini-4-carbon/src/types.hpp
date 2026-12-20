#pragma once

#include <algorithm>
#include <array>
#include <cmath>
#include <cstdint>
#include <vector>

namespace hyp {

constexpr double PI = 3.14159265358979323846;
constexpr double DEG2RAD = PI / 180.0;
constexpr double RAD2DEG = 180.0 / PI;

constexpr int MAX_SPEED = 7;
constexpr double SHIP_RADIUS = 0.5;
constexpr int MAX_SHIP_HEALTH = 255;
constexpr double WEAPON_RADIUS = 5.0;
constexpr double WEAPON_TRIGGER_DIST = 6.0; // 5.0 + 0.5 + 0.5 (verified from engine replays)
constexpr int WEAPON_DAMAGE = 64;
constexpr double DOCK_RADIUS = 4.0;
constexpr double MAX_DOCK_CENTER_OFFSET = 4.499; // DOCK_RADIUS + SHIP_RADIUS - eps
constexpr int DOCK_TURNS = 5;
constexpr int BASE_PRODUCTIVITY = 6;
constexpr int PRODUCTION_PER_SHIP = 72;

struct Vec2 {
    double x = 0.0;
    double y = 0.0;

    constexpr Vec2() = default;
    constexpr Vec2(double x_, double y_) : x(x_), y(y_) {}

    constexpr Vec2 operator+(const Vec2& o) const { return {x + o.x, y + o.y}; }
    constexpr Vec2 operator-(const Vec2& o) const { return {x - o.x, y - o.y}; }
    constexpr Vec2 operator*(double s) const { return {x * s, y * s}; }
    Vec2& operator+=(const Vec2& o) { x += o.x; y += o.y; return *this; }

    constexpr double dot(const Vec2& o) const { return x * o.x + y * o.y; }
    constexpr double norm_sq() const { return x * x + y * y; }
    double norm() const { return std::sqrt(x * x + y * y); }
    double dist_sq(const Vec2& o) const {
        double dx = x - o.x;
        double dy = y - o.y;
        return dx * dx + dy * dy;
    }
    double dist(const Vec2& o) const { return std::sqrt(dist_sq(o)); }

    Vec2 normalized() const {
        double n = norm();
        if (n < 1e-12) return {1.0, 0.0};
        return {x / n, y / n};
    }
};

struct TrigTables {
    double cos_deg[360];
    double sin_deg[360];
    Vec2 vel[8][360];

    TrigTables() {
        for (int d = 0; d < 360; ++d) {
            double r = d * DEG2RAD;
            cos_deg[d] = std::cos(r);
            sin_deg[d] = std::sin(r);
            for (int m = 0; m <= MAX_SPEED; ++m) {
                vel[m][d] = {m * cos_deg[d], m * sin_deg[d]};
            }
        }
    }
};

inline const TrigTables& trig() {
    static const TrigTables tbl;
    return tbl;
}

inline int clip_deg(int deg) {
    int m = deg % 360;
    return m < 0 ? m + 360 : m;
}

inline int rad_to_deg(double rad) {
    long d = std::lround(rad * RAD2DEG);
    int m = static_cast<int>(d % 360L);
    return m < 0 ? m + 360 : m;
}

inline int angle_deg_to(Vec2 from, Vec2 to) {
    return rad_to_deg(std::atan2(to.y - from.y, to.x - from.x));
}

enum class DockStatus : int {
    Undocked = 0,
    Docking = 1,
    Docked = 2,
    Undocking = 3
};

struct Ship {
    int id = -1;
    int owner = -1;
    Vec2 pos;
    Vec2 inferred_vel; // curr_pos - prev_pos
    int health = 255;
    DockStatus dock_status = DockStatus::Undocked;
    int docked_planet = -1;
    int dock_progress = 0;
    int cooldown = 0;

    bool is_undocked() const { return dock_status == DockStatus::Undocked; }
    bool is_stationary() const { return dock_status != DockStatus::Undocked; }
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
        return std::max(0, docking_spots - static_cast<int>(docked_ships.size()));
    }
};

enum class MoveKind : int {
    Noop = 0,
    Thrust = 1,
    Dock = 2,
    Undock = 3
};

struct Move {
    MoveKind kind = MoveKind::Noop;
    int ship_id = -1;
    int thrust = 0;
    int angle_deg = 0;
    int planet_id = -1;

    static Move noop(int sid = -1) { return {MoveKind::Noop, sid, 0, 0, -1}; }
    static Move make_thrust(int sid, int mag, int deg) {
        if (mag <= 0) return {MoveKind::Noop, sid, 0, 0, -1};
        return {MoveKind::Thrust, sid, std::min(mag, MAX_SPEED), clip_deg(deg), -1};
    }
    static Move make_dock(int sid, int pid) { return {MoveKind::Dock, sid, 0, 0, pid}; }
    static Move make_undock(int sid) { return {MoveKind::Undock, sid, 0, 0, -1}; }
};

// Exact minimum squared distance between moving point 1 (p1 + t*v1) and moving point 2 (p2 + t*v2) for t in [0, 1].
inline double min_dist_sq_moving(Vec2 p1, Vec2 v1, Vec2 p2, Vec2 v2, double* t_out = nullptr) {
    double dx = p1.x - p2.x;
    double dy = p1.y - p2.y;
    double dvx = v1.x - v2.x;
    double dvy = v1.y - v2.y;
    double a = dvx * dvx + dvy * dvy;
    double t = 0.0;
    if (a > 1e-12) {
        t = -(dx * dvx + dy * dvy) / a;
        if (t < 0.0) t = 0.0;
        else if (t > 1.0) t = 1.0;
    }
    if (t_out) *t_out = t;
    double cx = dx + dvx * t;
    double cy = dy + dvy * t;
    return cx * cx + cy * cy;
}

// Static segment A -> B minimum squared distance to point C.
inline double segment_point_dist_sq(Vec2 a, Vec2 b, Vec2 c) {
    return min_dist_sq_moving(a, b - a, c, {0.0, 0.0});
}

// Exact earliest time t in [0, 1] when dist(p1 + t*v1, p2 + t*v2) <= radius.
// Returns > 1.0 (e.g. 2.0) if they never come within radius during [0, 1].
inline double first_contact_time(Vec2 p1, Vec2 v1, Vec2 p2, Vec2 v2, double radius) {
    double r2 = radius * radius;
    double dx = p1.x - p2.x;
    double dy = p1.y - p2.y;
    double d0_sq = dx * dx + dy * dy;
    if (d0_sq <= r2) return 0.0;

    double dvx = v1.x - v2.x;
    double dvy = v1.y - v2.y;
    double b = dx * dvx + dy * dvy;
    if (b >= 0.0) return 2.0; // diverging or parallel

    double a = dvx * dvx + dvy * dvy;
    if (a < 1e-12) return 2.0;

    double c = d0_sq - r2;
    double disc = b * b - a * c;
    if (disc < 0.0) return 2.0;

    double t = (-b - std::sqrt(disc)) / a;
    if (t >= 0.0 && t <= 1.0) return t;
    return 2.0;
}

} // namespace hyp
