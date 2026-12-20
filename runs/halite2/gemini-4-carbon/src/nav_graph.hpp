#pragma once

#include <algorithm>
#include <cmath>
#include <limits>
#include <vector>

#include "types.hpp"

namespace hyp {

// Global visibility waypoint graph around all planets.
// Places 8 ring waypoints around each planet at (radius + 1.35) and computes all-pairs shortest paths via Floyd-Warshall.
// Rebuilt ONLY when planet count or planet IDs change (< 1.5 ms for 28 planets = 224 nodes).
struct NavGraph {
    static constexpr int RING_PTS = 8;
    static constexpr double RING_CLEARANCE = 1.35; // > SHIP_RADIUS (0.5) + safety margin
    static constexpr double SEG_CLEARANCE = 0.68;  // SHIP_RADIUS (0.5) + 0.18 clearance for line-of-sight

    int map_w = 240;
    int map_h = 160;
    std::vector<int> cached_planet_ids;
    std::vector<Planet> cached_planets;

    std::vector<Vec2> nodes;
    std::vector<double> dist_mat; // N x N
    std::vector<int> next_hop;    // N x N

    void update(int w, int h, const std::vector<Planet>& planets) {
        map_w = w;
        map_h = h;
        std::vector<int> pids;
        pids.reserve(planets.size());
        for (const auto& p : planets) pids.push_back(p.id);
        if (pids == cached_planet_ids && !nodes.empty()) {
            cached_planets = planets;
            return;
        }
        cached_planet_ids = std::move(pids);
        cached_planets = planets;
        rebuild();
    }

    bool segment_clear_of_planets(Vec2 a, Vec2 b, double extra_margin = SEG_CLEARANCE, int ignore_planet_id = -1) const {
        for (const auto& p : cached_planets) {
            if (p.id == ignore_planet_id) continue;
            double r = p.radius + extra_margin;
            if (segment_point_dist_sq(a, b, p.pos) <= r * r) {
                return false;
            }
        }
        return true;
    }

    void rebuild() {
        nodes.clear();
        nodes.reserve(cached_planets.size() * RING_PTS);

        for (const auto& p : cached_planets) {
            double rr = p.radius + RING_CLEARANCE;
            for (int k = 0; k < RING_PTS; ++k) {
                double ang = k * (2.0 * PI / RING_PTS);
                Vec2 pt = {p.pos.x + rr * std::cos(ang), p.pos.y + rr * std::sin(ang)};
                if (pt.x < 1.0 || pt.x > map_w - 1.0 || pt.y < 1.0 || pt.y > map_h - 1.0) continue;
                bool inside_other = false;
                for (const auto& op : cached_planets) {
                    if (op.id == p.id) continue;
                    double min_r = op.radius + 0.85;
                    if (pt.dist_sq(op.pos) <= min_r * min_r) {
                        inside_other = true;
                        break;
                    }
                }
                if (!inside_other) {
                    nodes.push_back(pt);
                }
            }
        }

        int n = static_cast<int>(nodes.size());
        const double INF = 1e18;
        dist_mat.assign(n * n, INF);
        next_hop.assign(n * n, -1);

        for (int i = 0; i < n; ++i) {
            dist_mat[i * n + i] = 0.0;
            next_hop[i * n + i] = i;
            for (int j = i + 1; j < n; ++j) {
                double d = nodes[i].dist(nodes[j]);
                // Prune very long edges ONLY if blocked; checking all pairs for n <= 224 is 25,000 segment checks -> ~0.8 ms
                if (segment_clear_of_planets(nodes[i], nodes[j], SEG_CLEARANCE)) {
                    dist_mat[i * n + j] = d;
                    dist_mat[j * n + i] = d;
                    next_hop[i * n + j] = j;
                    next_hop[j * n + i] = i;
                }
            }
        }

        // Floyd-Warshall on n <= 224 (~11M simple ops, ~1.2 ms in -O3)
        for (int k = 0; k < n; ++k) {
            const double* row_k = &dist_mat[k * n];
            for (int i = 0; i < n; ++i) {
                double dik = dist_mat[i * n + k];
                if (dik >= INF * 0.5) continue;
                double* row_i = &dist_mat[i * n];
                int* hop_i = &next_hop[i * n];
                int hik = hop_i[k];
                for (int j = 0; j < n; ++j) {
                    double cand = dik + row_k[j];
                    if (cand < row_i[j]) {
                        row_i[j] = cand;
                        hop_i[j] = hik;
                    }
                }
            }
        }
    }

    // Returns (next_steer_point, geodesic_distance_estimate)
    std::pair<Vec2, double> query(Vec2 start, Vec2 goal) const {
        double direct_d = start.dist(goal);
        if (direct_d < 1e-6 || segment_clear_of_planets(start, goal, SEG_CLEARANCE)) {
            return {goal, direct_d};
        }

        int n = static_cast<int>(nodes.size());
        if (n == 0) return {goal, direct_d};

        // Find visible start nodes and visible goal nodes (keep top candidates near the corridor for speed)
        struct VisNode { int idx; double d; };
        std::vector<VisNode> vis_s;
        std::vector<VisNode> vis_g;
        vis_s.reserve(24);
        vis_g.reserve(24);

        double max_corridor = direct_d + 70.0;
        for (int i = 0; i < n; ++i) {
            double ds = start.dist(nodes[i]);
            double dg = goal.dist(nodes[i]);
            if (ds + dg > max_corridor) continue;
            if (ds < 90.0 && segment_clear_of_planets(start, nodes[i], 0.58)) {
                vis_s.push_back({i, ds});
            }
            if (dg < 90.0 && segment_clear_of_planets(nodes[i], goal, 0.58)) {
                vis_g.push_back({i, dg});
            }
        }

        double best_total = 1e18;
        Vec2 best_wp = goal;

        // Check 1-hop direct visible waypoints first (start -> u -> goal)
        for (const auto& us : vis_s) {
            if (segment_clear_of_planets(nodes[us.idx], goal, 0.58)) {
                double tot = us.d + nodes[us.idx].dist(goal);
                if (tot < best_total) {
                    best_total = tot;
                    best_wp = nodes[us.idx];
                }
            }
        }

        // Check multi-hop shortest paths (start -> u -> ... -> v -> goal)
        for (const auto& us : vis_s) {
            if (us.d >= best_total) continue;
            const double* row_u = &dist_mat[us.idx * n];
            for (const auto& vg : vis_g) {
                double tot = us.d + row_u[vg.idx] + vg.d;
                if (tot < best_total) {
                    best_total = tot;
                    best_wp = nodes[us.idx];
                }
            }
        }

        if (best_total < 1e17) {
            return {best_wp, best_total};
        }

        // Fallback if start or goal is hugging a planet closer than 0.58: tangent deflection around first blocking planet
        const Planet* blocker = nullptr;
        double best_blk_d = 1e18;
        for (const auto& p : cached_planets) {
            double r = p.radius + SEG_CLEARANCE;
            if (segment_point_dist_sq(start, goal, p.pos) <= r * r) {
                double d = start.dist(p.pos);
                if (d < best_blk_d) {
                    best_blk_d = d;
                    blocker = &p;
                }
            }
        }
        if (blocker) {
            Vec2 radial = (start - blocker->pos).normalized();
            Vec2 tang1 = {-radial.y, radial.x};
            Vec2 tang2 = {radial.y, -radial.x};
            Vec2 wp1 = blocker->pos + (radial * 0.4 + tang1 * 0.95).normalized() * (blocker->radius + 1.8);
            Vec2 wp2 = blocker->pos + (radial * 0.4 + tang2 * 0.95).normalized() * (blocker->radius + 1.8);
            Vec2 chosen = (wp1.dist(goal) <= wp2.dist(goal)) ? wp1 : wp2;
            return {chosen, direct_d * 1.25};
        }

        return {goal, direct_d};
    }

    // Fast approximate geodesic distance for macro scoring (with AABB pre-filter)
    double approx_dist(Vec2 a, Vec2 b) const {
        double d = a.dist(b);
        double min_x = std::min(a.x, b.x);
        double max_x = std::max(a.x, b.x);
        double min_y = std::min(a.y, b.y);
        double max_y = std::max(a.y, b.y);
        double penalty = 0.0;
        for (const auto& p : cached_planets) {
            double r = p.radius + 0.7;
            if (p.pos.x + r < min_x || p.pos.x - r > max_x ||
                p.pos.y + r < min_y || p.pos.y - r > max_y) {
                continue;
            }
            double dsq = segment_point_dist_sq(a, b, p.pos);
            if (dsq < r * r) {
                double depth = r - std::sqrt(dsq);
                penalty += depth * 0.85;
            }
        }
        return d + penalty;
    }
};

} // namespace hyp
