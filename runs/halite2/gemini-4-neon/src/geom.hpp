#pragma once

#include <cmath>
#include <algorithm>
#include <array>

namespace hyperion {

constexpr double PI = 3.14159265358979323846;
constexpr double DEG_TO_RAD = PI / 180.0;
constexpr double RAD_TO_DEG = 180.0 / PI;

// Exact Halite II constants (verified against compiled halite binary)
constexpr int MAX_SPEED = 7;
constexpr double SHIP_RADIUS = 0.5;
constexpr double WEAPON_RADIUS = 5.0;
constexpr double WEAPON_RANGE = WEAPON_RADIUS + 2.0 * SHIP_RADIUS; // 6.0 center-to-center
constexpr double DOCK_RADIUS = 4.0;
constexpr double DOCK_RANGE_EXACT = DOCK_RADIUS + SHIP_RADIUS;     // + planet.radius = 4.5 + r
constexpr double DOCK_RANGE_SAFE = 4.46;                           // safety margin for floating point
constexpr int WEAPON_DAMAGE = 64;
constexpr int MAX_SHIP_HEALTH = 255;
constexpr int DOCK_TURNS = 5;
constexpr int PRODUCTION_PER_SHIP = 72;
constexpr int BASE_PRODUCTIVITY = 6;
constexpr int SPAWN_RADIUS = 2;
constexpr double EXPLOSION_RADIUS = 10.0;
constexpr int MAX_TURNS = 300;

// Safety margins for collision avoidance
constexpr double SHIP_COLLIDE_DIST = 2.0 * SHIP_RADIUS + 0.06;     // 1.06
constexpr double PLANET_COLLIDE_PAD = SHIP_RADIUS + 0.06;          // 0.56
constexpr double MAP_MARGIN = SHIP_RADIUS + 0.14;                  // 0.64

struct TrigTable {
    std::array<double, 360> cos_deg{};
    std::array<double, 360> sin_deg{};

    TrigTable() {
        for (int a = 0; a < 360; ++a) {
            double rad = a * DEG_TO_RAD;
            cos_deg[a] = std::cos(rad);
            sin_deg[a] = std::sin(rad);
        }
    }
};

inline const TrigTable& trig() {
    static const TrigTable table;
    return table;
}

inline int norm_angle(int deg) {
    deg %= 360;
    if (deg < 0) deg += 360;
    return deg;
}

struct Vec2 {
    double x = 0.0;
    double y = 0.0;

    constexpr Vec2() = default;
    constexpr Vec2(double x_, double y_) : x(x_), y(y_) {}

    constexpr Vec2 operator+(const Vec2& o) const { return {x + o.x, y + o.y}; }
    constexpr Vec2 operator-(const Vec2& o) const { return {x - o.x, y - o.y}; }
    constexpr Vec2 operator*(double s) const { return {x * s, y * s}; }
    constexpr Vec2 operator/(double s) const { return {x / s, y / s}; }

    Vec2& operator+=(const Vec2& o) { x += o.x; y += o.y; return *this; }
    Vec2& operator-=(const Vec2& o) { x -= o.x; y -= o.y; return *this; }

    constexpr double dot(const Vec2& o) const { return x * o.x + y * o.y; }
    constexpr double cross(const Vec2& o) const { return x * o.y - y * o.x; }
    constexpr double norm2() const { return x * x + y * y; }
    double norm() const { return std::sqrt(x * x + y * y); }

    double dist2(const Vec2& o) const {
        double dx = x - o.x;
        double dy = y - o.y;
        return dx * dx + dy * dy;
    }

    double dist(const Vec2& o) const {
        return std::sqrt(dist2(o));
    }

    Vec2 normalized() const {
        double n = norm();
        if (n < 1e-12) return {0.0, 0.0};
        return {x / n, y / n};
    }

    double angle_rad_to(const Vec2& o) const {
        return std::atan2(o.y - y, o.x - x);
    }

    int angle_deg_to(const Vec2& o) const {
        double deg = std::atan2(o.y - y, o.x - x) * RAD_TO_DEG;
        int rounded = static_cast<int>(std::llround(deg));
        return norm_angle(rounded);
    }

    static Vec2 from_polar(int thrust, int angle_deg) {
        if (thrust <= 0) return {0.0, 0.0};
        int a = norm_angle(angle_deg);
        const auto& t = trig();
        return {thrust * t.cos_deg[a], thrust * t.sin_deg[a]};
    }
};

// Exact minimum squared distance between two moving points p1 + v1*t and p2 + v2*t for t in [0, 1]
inline double min_dist2_moving(const Vec2& p1, const Vec2& v1,
                               const Vec2& p2, const Vec2& v2,
                               double* out_t = nullptr) {
    double dx = p2.x - p1.x;
    double dy = p2.y - p1.y;
    double dvx = v2.x - v1.x;
    double dvy = v2.y - v1.y;
    double a = dvx * dvx + dvy * dvy;
    double t = 0.0;
    if (a > 1e-12) {
        t = -(dx * dvx + dy * dvy) / a;
        if (t < 0.0) t = 0.0;
        else if (t > 1.0) t = 1.0;
    }
    if (out_t) *out_t = t;
    double rx = dx + dvx * t;
    double ry = dy + dvy * t;
    return rx * rx + ry * ry;
}

inline bool segments_collide(const Vec2& p1, const Vec2& v1,
                             const Vec2& p2, const Vec2& v2,
                             double r_sum) {
    return min_dist2_moving(p1, v1, p2, v2) <= r_sum * r_sum;
}

inline bool segment_circle_collide(const Vec2& p1, const Vec2& v1,
                                   const Vec2& center, double r_sum) {
    return min_dist2_moving(p1, v1, center, Vec2{0.0, 0.0}) <= r_sum * r_sum;
}

// Earliest substep t in [0, 1] when dist(p1 + v1*t, p2 + v2*t) <= R.
// Returns 2.0 if they never come within R during t in [0, 1].
inline double time_to_enter_range(const Vec2& p1, const Vec2& v1,
                                  const Vec2& p2, const Vec2& v2,
                                  double R) {
    double dx = p2.x - p1.x;
    double dy = p2.y - p1.y;
    double R2 = R * R;
    double c = dx * dx + dy * dy - R2;
    if (c <= 0.0) return 0.0; // already in range at t = 0

    double dvx = v2.x - v1.x;
    double dvy = v2.y - v1.y;
    double a = dvx * dvx + dvy * dvy;
    if (a < 1e-12) return 2.0;

    double b = 2.0 * (dx * dvx + dy * dvy);
    if (b >= 0.0) return 2.0; // moving apart

    double disc = b * b - 4.0 * a * c;
    if (disc < 0.0) return 2.0;

    double t = (-b - std::sqrt(disc)) / (2.0 * a);
    if (t >= 0.0 && t <= 1.0) return t;
    return 2.0;
}

inline bool in_map_bounds(const Vec2& p, int width, int height) {
    return p.x >= MAP_MARGIN && p.x <= (width - MAP_MARGIN) &&
           p.y >= MAP_MARGIN && p.y <= (height - MAP_MARGIN);
}

inline Vec2 clamp_to_map(const Vec2& p, int width, int height, double margin = 1.5) {
    return {
        std::clamp(p.x, margin, width - margin),
        std::clamp(p.y, margin, height - margin)
    };
}

} // namespace hyperion
