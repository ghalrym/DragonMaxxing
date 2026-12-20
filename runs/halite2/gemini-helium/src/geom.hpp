#pragma once

#include "types.hpp"
#include <array>
#include <cmath>
#include <algorithm>

namespace bot {
namespace geom {

struct TrigLUT {
    std::array<double, 360> cos_deg{};
    std::array<double, 360> sin_deg{};
    TrigLUT() {
        for (int a = 0; a < 360; ++a) {
            double r = static_cast<double>(a) * PI / 180.0;
            cos_deg[a] = std::cos(r);
            sin_deg[a] = std::sin(r);
        }
    }
};

inline const TrigLUT& trig() {
    static const TrigLUT lut;
    return lut;
}

inline int wrap_deg(int a) {
    int r = a % 360;
    return r < 0 ? r + 360 : r;
}

inline int rad_to_deg(double rad) {
    long d = std::lround(rad * 180.0 / PI);
    return wrap_deg(static_cast<int>(d));
}

inline Vec2 vel_for_move(int thrust, int angle_deg) {
    if (thrust <= 0) return {0.0, 0.0};
    int a = wrap_deg(angle_deg);
    const auto& t = trig();
    return {t.cos_deg[a] * thrust, t.sin_deg[a] * thrust};
}

inline Vec2 endpoint_for_move(const Vec2& pos, int thrust, int angle_deg) {
    return pos + vel_for_move(thrust, angle_deg);
}

inline double angle_rad(const Vec2& from, const Vec2& to) {
    return std::atan2(to.y - from.y, to.x - from.x);
}

inline int angle_deg(const Vec2& from, const Vec2& to) {
    return rad_to_deg(angle_rad(from, to));
}

// Minimum squared distance between (a0 + t*va) and (b0 + t*vb) for t in [0, 1].
inline double min_dist_sq_moving(const Vec2& a0, const Vec2& va, const Vec2& b0, const Vec2& vb, double* out_t = nullptr) {
    double px = a0.x - b0.x;
    double py = a0.y - b0.y;
    double dx = va.x - vb.x;
    double dy = va.y - vb.y;
    double dd = dx * dx + dy * dy;
    double t = 0.0;
    if (dd > 1e-12) {
        t = -(px * dx + py * dy) / dd;
        if (t < 0.0) t = 0.0;
        else if (t > 1.0) t = 1.0;
    }
    if (out_t) *out_t = t;
    double cx = px + t * dx;
    double cy = py + t * dy;
    return cx * cx + cy * cy;
}

// Earliest time t in [0, 1] when |(a0 - b0) + t*(va - vb)| <= radius. Returns -1.0 if never.
inline double first_entry_time_moving(const Vec2& a0, const Vec2& va, const Vec2& b0, const Vec2& vb, double radius) {
    double px = a0.x - b0.x;
    double py = a0.y - b0.y;
    double r2 = radius * radius;
    double c = px * px + py * py - r2;
    if (c <= 0.0) return 0.0;

    double dx = va.x - vb.x;
    double dy = va.y - vb.y;
    double a = dx * dx + dy * dy;
    if (a <= 1e-12) return -1.0;

    double b = px * dx + py * dy;
    if (b >= 0.0) return -1.0; // moving apart

    double disc = b * b - a * c;
    if (disc < 0.0) return -1.0;

    double t = (-b - std::sqrt(disc)) / a;
    if (t >= 0.0 && t <= 1.0) return t;
    return -1.0;
}

inline bool ships_collide(const Vec2& a0, const Vec2& va, const Vec2& b0, const Vec2& vb, double fudge = 0.025) {
    double r = COLLISION_DIST_SHIPS + fudge;
    return min_dist_sq_moving(a0, va, b0, vb) <= r * r;
}

inline bool ship_planet_collide(const Vec2& a0, const Vec2& va, const Vec2& p_center, double p_radius, double fudge = 0.03) {
    double r = p_radius + SHIP_RADIUS + fudge;
    return min_dist_sq_moving(a0, va, p_center, {0.0, 0.0}) <= r * r;
}

inline bool in_bounds(const Vec2& p, int width, int height, double margin = SHIP_RADIUS + 0.05) {
    return p.x >= margin && p.x <= static_cast<double>(width) - margin &&
           p.y >= margin && p.y <= static_cast<double>(height) - margin;
}

inline bool move_hits_planet_or_bound(const GameState& state, const Vec2& a0, const Vec2& va, double planet_fudge = 0.03) {
    Vec2 end = a0 + va;
    if (!in_bounds(end, state.width, state.height, SHIP_RADIUS + 0.05)) return true;
    for (const auto& p : state.planets) {
        if (ship_planet_collide(a0, va, p.pos, p.radius, planet_fudge)) return true;
    }
    return false;
}

inline Vec2 clamp_to_bounds(const Vec2& p, int width, int height, double margin = 1.0) {
    return {
        std::clamp(p.x, margin, static_cast<double>(width) - margin),
        std::clamp(p.y, margin, static_cast<double>(height) - margin)
    };
}

// Compute safe point around planet closest to `from`, at distance `planet.radius + offset` from center.
inline Vec2 approach_point(const Vec2& from, const Planet& p, double offset) {
    Vec2 d = from - p.pos;
    double n = d.norm();
    if (n < 1e-6) return {p.pos.x + p.radius + offset, p.pos.y};
    return p.pos + d * ((p.radius + offset) / n);
}

// Compute safe dock point on the planet side farthest from `threat_pos`.
inline Vec2 shielded_dock_point(const Planet& p, const Vec2& threat_pos, double offset) {
    Vec2 d = p.pos - threat_pos;
    double n = d.norm();
    if (n < 1e-6) return {p.pos.x + p.radius + offset, p.pos.y};
    return p.pos + d * ((p.radius + offset) / n);
}

} // namespace geom
} // namespace bot
