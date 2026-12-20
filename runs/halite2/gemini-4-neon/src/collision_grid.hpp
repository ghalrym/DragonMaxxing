#pragma once

#include "state.hpp"
#include <vector>
#include <cmath>
#include <algorithm>

namespace hyperion {

struct CommittedTraj {
    int my_idx = -1;
    int ship_id = -1;
    Vec2 p0;
    Vec2 vel;
    bool is_combat = false;
    bool is_immobile = false;
    bool active = true;
};

class CollisionGrid {
public:
    static constexpr double CELL_SIZE = 16.0;

    int cols = 0;
    int rows = 0;
    int width = 0;
    int height = 0;

    std::vector<CommittedTraj> committed;
    std::vector<std::vector<int>> cells; // indices into `committed`
    std::vector<int> committed_idx_by_my_idx;

    // Spatial index of ALL friendly ships' initial positions (for fast Layer-1 unplanned-ship check)
    std::vector<std::vector<int>> init_pos_cells; // indices into `st.my_ships`

    void init(const GameState& st) {
        width = st.width;
        height = st.height;
        int num_my_ships = static_cast<int>(st.my_ships.size());
        cols = static_cast<int>(std::ceil(width / CELL_SIZE)) + 1;
        rows = static_cast<int>(std::ceil(height / CELL_SIZE)) + 1;
        committed.clear();
        committed.reserve(num_my_ships + 16);
        cells.assign(cols * rows, {});
        committed_idx_by_my_idx.assign(num_my_ships, -1);

        init_pos_cells.assign(cols * rows, {});
        for (int i = 0; i < num_my_ships; ++i) {
            int cx = cell_x(st.my_ships[i].pos.x);
            int cy = cell_y(st.my_ships[i].pos.y);
            init_pos_cells[cy * cols + cx].push_back(i);
        }
    }

    inline int cell_x(double x) const {
        return std::clamp(static_cast<int>(x / CELL_SIZE), 0, cols - 1);
    }

    inline int cell_y(double y) const {
        return std::clamp(static_cast<int>(y / CELL_SIZE), 0, rows - 1);
    }

    void add_committed(int my_idx, int ship_id, const Vec2& p0, const Vec2& vel,
                       bool is_combat, bool is_immobile) {
        // Deactivate any previous committed entry for this ship
        if (my_idx >= 0 && my_idx < static_cast<int>(committed_idx_by_my_idx.size())) {
            int prev = committed_idx_by_my_idx[my_idx];
            if (prev != -1) committed[prev].active = false;
        }
        int idx = static_cast<int>(committed.size());
        committed.push_back({my_idx, ship_id, p0, vel, is_combat, is_immobile, true});
        if (my_idx >= 0 && my_idx < static_cast<int>(committed_idx_by_my_idx.size())) {
            committed_idx_by_my_idx[my_idx] = idx;
        }
        double minx = std::min(p0.x, p0.x + vel.x) - 1.25;
        double maxx = std::max(p0.x, p0.x + vel.x) + 1.25;
        double miny = std::min(p0.y, p0.y + vel.y) - 1.25;
        double maxy = std::max(p0.y, p0.y + vel.y) + 1.25;
        int x0 = cell_x(minx), x1 = cell_x(maxx);
        int y0 = cell_y(miny), y1 = cell_y(maxy);
        for (int cy = y0; cy <= y1; ++cy) {
            for (int cx = x0; cx <= x1; ++cx) {
                cells[cy * cols + cx].push_back(idx);
            }
        }
    }

    void uncommit(int my_idx) {
        if (my_idx < 0 || my_idx >= static_cast<int>(committed_idx_by_my_idx.size())) return;
        int prev = committed_idx_by_my_idx[my_idx];
        if (prev != -1) {
            committed[prev].active = false;
            committed_idx_by_my_idx[my_idx] = -1;
        }
    }

    bool collides_planets(const GameState& st, const Vec2& p0, const Vec2& vel,
                          double extra_pad = 0.0) const {
        for (const auto& pl : st.planets) {
            double r = pl.radius + PLANET_COLLIDE_PAD + extra_pad;
            double cx = p0.x + 0.5 * vel.x;
            double cy = p0.y + 0.5 * vel.y;
            double max_reach = r + 3.6;
            if (std::abs(cx - pl.pos.x) > max_reach || std::abs(cy - pl.pos.y) > max_reach) {
                continue;
            }
            if (segment_circle_collide(p0, vel, pl.pos, r)) {
                return true;
            }
        }
        return false;
    }

    bool collides_committed(int self_id, const Vec2& p0, const Vec2& vel,
                            double pad = SHIP_COLLIDE_DIST) const {
        double minx = std::min(p0.x, p0.x + vel.x) - pad;
        double maxx = std::max(p0.x, p0.x + vel.x) + pad;
        double miny = std::min(p0.y, p0.y + vel.y) - pad;
        double maxy = std::max(p0.y, p0.y + vel.y) + pad;
        int x0 = cell_x(minx), x1 = cell_x(maxx);
        int y0 = cell_y(miny), y1 = cell_y(maxy);
        for (int cy = y0; cy <= y1; ++cy) {
            for (int cx = x0; cx <= x1; ++cx) {
                for (int idx : cells[cy * cols + cx]) {
                    const auto& c = committed[idx];
                    if (!c.active || c.ship_id == self_id) continue;
                    if (segments_collide(p0, vel, c.p0, c.vel, pad)) {
                        return true;
                    }
                }
            }
        }
        return false;
    }

    // Find all active committed mobile ships colliding with (p0, vel) — used for Layer-3 yield/backtrack!
    void find_colliding_mobile(int self_id, const Vec2& p0, const Vec2& vel,
                               std::vector<int>& out_my_indices,
                               double pad = SHIP_COLLIDE_DIST) const {
        out_my_indices.clear();
        double minx = std::min(p0.x, p0.x + vel.x) - pad;
        double maxx = std::max(p0.x, p0.x + vel.x) + pad;
        double miny = std::min(p0.y, p0.y + vel.y) - pad;
        double maxy = std::max(p0.y, p0.y + vel.y) + pad;
        int x0 = cell_x(minx), x1 = cell_x(maxx);
        int y0 = cell_y(miny), y1 = cell_y(maxy);
        for (int cy = y0; cy <= y1; ++cy) {
            for (int cx = x0; cx <= x1; ++cx) {
                for (int idx : cells[cy * cols + cx]) {
                    const auto& c = committed[idx];
                    if (!c.active || c.is_immobile || c.ship_id == self_id) continue;
                    if (segments_collide(p0, vel, c.p0, c.vel, pad)) {
                        if (std::find(out_my_indices.begin(), out_my_indices.end(), c.my_idx) == out_my_indices.end()) {
                            out_my_indices.push_back(c.my_idx);
                        }
                    }
                }
            }
        }
    }

    // Layer 1 check: does (p0, vel) sweep right over an unplanned friendly ship's current position?
    // Returns penalty severity: 2 if early hit (t < 0.45, hard to dodge!), 1 if late hit, 0 if clear.
    int check_unplanned_overlap(const GameState& st, int self_id, const Vec2& p0, const Vec2& vel) const {
        double pad = SHIP_COLLIDE_DIST + 0.08;
        double minx = std::min(p0.x, p0.x + vel.x) - pad;
        double maxx = std::max(p0.x, p0.x + vel.x) + pad;
        double miny = std::min(p0.y, p0.y + vel.y) - pad;
        double maxy = std::max(p0.y, p0.y + vel.y) + pad;
        int x0 = cell_x(minx), x1 = cell_x(maxx);
        int y0 = cell_y(miny), y1 = cell_y(maxy);
        int worst = 0;
        for (int cy = y0; cy <= y1; ++cy) {
            for (int cx = x0; cx <= x1; ++cx) {
                for (int mi : init_pos_cells[cy * cols + cx]) {
                    if (committed_idx_by_my_idx[mi] != -1) continue; // already planned
                    const auto& ally = st.my_ships[mi];
                    if (ally.id == self_id) continue;
                    double t_min = 0.0;
                    double d2 = min_dist2_moving(p0, vel, ally.pos, {0.0, 0.0}, &t_min);
                    if (d2 <= pad * pad) {
                        if (t_min < 0.45) return 2;
                        worst = 1;
                    }
                }
            }
        }
        return worst;
    }

    bool collides_enemy_immobile(const GameState& st, const Vec2& p0, const Vec2& vel) const {
        for (const auto& e : st.enemy_ships) {
            if (!e.is_immobile()) continue;
            if (std::abs(p0.x - e.pos.x) > 8.5 || std::abs(p0.y - e.pos.y) > 8.5) continue;
            if (segment_circle_collide(p0, vel, e.pos, SHIP_COLLIDE_DIST)) {
                return true;
            }
        }
        return false;
    }

    bool is_safe_move(const GameState& st, int self_id, const Vec2& p0, const Vec2& vel,
                      bool avoid_enemy_immobile = true) const {
        Vec2 p1 = p0 + vel;
        if (!in_map_bounds(p1, width, height)) return false;
        if (collides_planets(st, p0, vel)) return false;
        if (collides_committed(self_id, p0, vel)) return false;
        if (avoid_enemy_immobile && collides_enemy_immobile(st, p0, vel)) return false;
        return true;
    }
};

} // namespace hyperion
