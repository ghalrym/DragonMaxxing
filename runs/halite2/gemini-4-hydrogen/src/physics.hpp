#pragma once

#include "types.hpp"

#include <algorithm>
#include <array>
#include <cmath>
#include <vector>

namespace h2 {
namespace physics {

struct TrigTable {
    std::array<std::array<Vec2, 360>, MAX_SPEED + 1> vel{};

    TrigTable() {
        for (int spd = 0; spd <= MAX_SPEED; ++spd) {
            for (int deg = 0; deg < 360; ++deg) {
                double rad = deg * (PI / 180.0);
                vel[spd][deg] = Vec2(spd * std::cos(rad), spd * std::sin(rad));
            }
        }
    }

    const Vec2& get(int spd, int deg) const {
        int d = ((deg % 360) + 360) % 360;
        return vel[spd][d];
    }
};

inline const TrigTable& trig() {
    static const TrigTable table;
    return table;
}

inline int rad_to_deg(double rad) {
    long deg = std::lround(rad * (180.0 / PI));
    return static_cast<int>(((deg % 360L) + 360L) % 360L);
}

inline int angle_deg_between(const Vec2& a, const Vec2& b) {
    return rad_to_deg(std::atan2(b.y - a.y, b.x - a.x));
}

// Minimum squared distance between origin and segment dp + t * dv for t in [0, 1]
inline double min_dist2_moving(const Vec2& p1, const Vec2& v1, const Vec2& p2, const Vec2& v2) {
    Vec2 dp = p1 - p2;
    Vec2 dv = v1 - v2;
    double a = dv.norm2();
    if (a < 1e-12) {
        return dp.norm2();
    }
    double t = -dp.dot(dv) / a;
    if (t < 0.0) t = 0.0;
    else if (t > 1.0) t = 1.0;
    Vec2 c = dp + dv * t;
    return c.norm2();
}

inline bool will_collide_moving(const Vec2& p1, const Vec2& v1, const Vec2& p2, const Vec2& v2, double min_dist) {
    return min_dist2_moving(p1, v1, p2, v2) <= min_dist * min_dist;
}

inline bool segment_circle_hit(const Vec2& start, const Vec2& end, const Vec2& center, double radius) {
    Vec2 d = end - start;
    double a = d.norm2();
    if (a < 1e-12) {
        return start.dist2(center) <= radius * radius;
    }
    double t = ((center - start).dot(d)) / a;
    if (t < 0.0) t = 0.0;
    else if (t > 1.0) t = 1.0;
    Vec2 closest = start + d * t;
    return closest.dist2(center) <= radius * radius;
}

inline bool in_bounds(const Vec2& p, int w, int h, double margin = SHIP_RADIUS + 0.08) {
    return p.x >= margin && p.x <= w - margin && p.y >= margin && p.y <= h - margin;
}

inline bool can_dock(const Ship& s, const Planet& p) {
    if (s.docking_status != DockingStatus::Undocked) return false;
    if (p.owned && p.owner != s.owner) return false;
    if (p.free_spots <= 0) return false;
    double max_d = p.radius + DOCK_RADIUS + SHIP_RADIUS - 0.01;
    return s.pos.dist2(p.pos) <= max_d * max_d;
}

// Fast spatial grid for collision and proximity queries
struct SpatialGrid {
    static constexpr double CELL_SIZE = 16.0;
    int cols = 1;
    int rows = 1;
    std::vector<std::vector<int>> ship_cells;
    std::vector<Vec2> committed_pos;
    std::vector<Vec2> committed_vel;
    std::vector<uint8_t> has_committed;
    mutable std::vector<int> visit_stamp;
    mutable int cur_stamp = 0;

    void init(const GameState& st) {
        cols = std::max(1, (int)std::ceil(st.width / CELL_SIZE));
        rows = std::max(1, (int)std::ceil(st.height / CELL_SIZE));
        int n_cells = cols * rows;
        ship_cells.assign(n_cells, {});
        committed_pos.resize(st.ships.size());
        committed_vel.assign(st.ships.size(), Vec2(0, 0));
        has_committed.assign(st.ships.size(), 0);
        visit_stamp.assign(st.ships.size(), 0);
        cur_stamp = 0;

        for (int i = 0; i < (int)st.ships.size(); ++i) {
            const Ship& s = st.ships[i];
            committed_pos[i] = s.pos;
            int cx = std::clamp((int)(s.pos.x / CELL_SIZE), 0, cols - 1);
            int cy = std::clamp((int)(s.pos.y / CELL_SIZE), 0, rows - 1);
            ship_cells[cy * cols + cx].push_back(i);
            if (!s.is_mine || s.docking_status != DockingStatus::Undocked) {
                has_committed[i] = 1;
            }
        }
    }

    void commit_ship(int ship_idx, const Vec2& vel) {
        committed_vel[ship_idx] = vel;
        has_committed[ship_idx] = 1;
        // Also insert endpoint cell if different from start cell so moving ships are always found
        Vec2 endp = committed_pos[ship_idx] + vel;
        int cx0 = std::clamp((int)(committed_pos[ship_idx].x / CELL_SIZE), 0, cols - 1);
        int cy0 = std::clamp((int)(committed_pos[ship_idx].y / CELL_SIZE), 0, rows - 1);
        int cx1 = std::clamp((int)(endp.x / CELL_SIZE), 0, cols - 1);
        int cy1 = std::clamp((int)(endp.y / CELL_SIZE), 0, rows - 1);
        if (cx0 != cx1 || cy0 != cy1) {
            ship_cells[cy1 * cols + cx1].push_back(ship_idx);
        }
    }

    template <typename Fn>
    void query_radius(const Vec2& p, double r, Fn&& fn) const {
        int s = ++cur_stamp;
        int x0 = std::max(0, (int)((p.x - r) / CELL_SIZE));
        int x1 = std::min(cols - 1, (int)((p.x + r) / CELL_SIZE));
        int y0 = std::max(0, (int)((p.y - r) / CELL_SIZE));
        int y1 = std::min(rows - 1, (int)((p.y + r) / CELL_SIZE));
        for (int cy = y0; cy <= y1; ++cy) {
            int row_off = cy * cols;
            for (int cx = x0; cx <= x1; ++cx) {
                for (int idx : ship_cells[row_off + cx]) {
                    if (visit_stamp[idx] != s) {
                        visit_stamp[idx] = s;
                        fn(idx);
                    }
                }
            }
        }
    }
};

} // namespace physics
} // namespace h2
