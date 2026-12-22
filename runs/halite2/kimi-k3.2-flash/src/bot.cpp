#include <algorithm>
#include <chrono>
#include <cmath>
#include <cstdint>
#include <cstdlib>
#include <cstring>
#include <iostream>
#include <string>
#include <unordered_map>
#include <utility>
#include <vector>

using namespace std;

static constexpr double PI = 3.14159265358979323846;
static double COS_T[360], SIN_T[360];

static inline double dist2_xy(double ax, double ay, double bx, double by) {
    double dx = ax - bx, dy = ay - by;
    return dx * dx + dy * dy;
}

struct Parser {
    const char* p;
    explicit Parser(const string& s) : p(s.c_str()) {}
    inline void skip() { while (*p == ' ') ++p; }
    int nextInt() {
        skip();
        int sign = 1;
        if (*p == '-') { sign = -1; ++p; }
        int v = 0;
        while (*p >= '0' && *p <= '9') { v = v * 10 + (*p - '0'); ++p; }
        return v * sign;
    }
    double nextDouble() {
        skip();
        char* end = nullptr;
        double v = strtod(p, &end);
        p = end;
        return v;
    }
};

struct Planet {
    int id;
    double x, y, radius;
    int health, docking_spots, current_prod, remaining_prod;
    bool owned;
    int owner;
    vector<int> docked_ids;
    int free_spots = 0;
    double e_near_power = 0.0;   // enemy undocked power within 36
    double e_closer_cnt = 0.0;
    double m_near_power = 0.0;   // our undocked power within 36
};

struct Ship {
    int id, owner, health, status, docked_planet, docking_progress, cooldown;
    double x, y;
    double prev_x = 0, prev_y = 0;
    bool has_prev = false;
};

struct SimEnt {
    double x0, y0, vx, vy;
    double hp;
    int owner;
    bool can_fire;
    bool alive;
    bool is_self;
};

struct AttackMission {
    int planet_idx;
    int need;
    double score;
    double e_def;
    int e_docked;
    double rally_x, rally_y;
    double rally_radius;
    vector<int> ships; // indices into my_undocked vector
};

static inline double seg_point_min_dist2(double ax, double ay, double bx, double by, double px, double py) {
    double dx = bx - ax, dy = by - ay;
    double l2 = dx * dx + dy * dy;
    double t = 0.0;
    if (l2 > 1e-12) t = ((px - ax) * dx + (py - ay) * dy) / l2;
    if (t < 0.0) t = 0.0;
    else if (t > 1.0) t = 1.0;
    return dist2_xy(ax + t * dx, ay + t * dy, px, py);
}

// Minimum squared distance between relative linear motion r(t) = r0 + t*d over t in [tmin, 1]
static inline double rel_motion_min_dist2(double r0x, double r0y, double dx, double dy, double tmin) {
    double a = dx * dx + dy * dy;
    double t = 0.0;
    if (a > 1e-12) t = -(r0x * dx + r0y * dy) / a;
    if (t < tmin) t = tmin;
    else if (t > 1.0) t = 1.0;
    double rx = r0x + t * dx, ry = r0y + t * dy;
    return rx * rx + ry * ry;
}

static int angle_deg_of(double vx, double vy) {
    double deg = atan2(vy, vx) * 180.0 / PI;
    long l = lround(deg);
    int d = (int)(((l % 360L) + 360L) % 360L);
    return d == 360 ? 0 : d;
}

int main() {
    ios::sync_with_stdio(false);
    cin.tie(nullptr);

    for (int i = 0; i < 360; ++i) {
        COS_T[i] = cos(i * PI / 180.0);
        SIN_T[i] = sin(i * PI / 180.0);
    }

    string line;
    if (!getline(cin, line)) return 0;
    int me = stoi(line);
    if (!getline(cin, line)) return 0;
    int W = 0, H = 0;
    {
        const char* p = line.c_str();
        W = (int)strtol(p, const_cast<char**>(&p), 10);
        H = (int)strtol(p, const_cast<char**>(&p), 10);
    }
    if (!getline(cin, line)) return 0; // initial map
    cout << "Vega" << endl;

    int max_turns = (int)min(300.0, floor(100.0 + sqrt((double)W * (double)H)));
    int turn = 0;

    unordered_map<int, pair<double, double>> prev_pos;
    unordered_map<int, int> prev_planet_goal;
    vector<pair<double, double>> player_home(4, {-1, -1});
    vector<vector<pair<double, double>>> player_start_ships(4);

    while (getline(cin, line)) {
        auto turn_start = chrono::steady_clock::now();
        Parser ps(line);
        int np = ps.nextInt();
        vector<Ship> all_ships;
        all_ships.reserve(512);
        vector<int> my_ship_indices, enemy_ship_indices;
        vector<int> player_ids(np);
        for (int p = 0; p < np; ++p) {
            int pid = ps.nextInt();
            int ns = ps.nextInt();
            for (int s = 0; s < ns; ++s) {
                Ship sh;
                sh.id = ps.nextInt();
                sh.x = ps.nextDouble();
                sh.y = ps.nextDouble();
                sh.health = ps.nextInt();
                ps.nextDouble(); // vel x deprecated
                ps.nextDouble(); // vel y deprecated
                sh.status = ps.nextInt();
                sh.docked_planet = ps.nextInt();
                sh.docking_progress = ps.nextInt();
                sh.cooldown = ps.nextInt();
                sh.owner = pid;
                auto it = prev_pos.find(sh.id);
                if (it != prev_pos.end()) {
                    sh.has_prev = true;
                    sh.prev_x = it->second.first;
                    sh.prev_y = it->second.second;
                }
                int idx = (int)all_ships.size();
                all_ships.push_back(sh);
                if (pid == me) my_ship_indices.push_back(idx);
                else enemy_ship_indices.push_back(idx);
                if (turn == 0 && pid >= 0 && pid < 4) {
                    player_start_ships[pid].push_back({sh.x, sh.y});
                }
            }
        }
        if (turn == 0) {
            for (int p = 0; p < 4; ++p) {
                if (!player_start_ships[p].empty()) {
                    double sx = 0, sy = 0;
                    for (auto& q : player_start_ships[p]) { sx += q.first; sy += q.second; }
                    player_home[p] = {sx / player_start_ships[p].size(), sy / player_start_ships[p].size()};
                }
            }
        }

        int npl = ps.nextInt();
        vector<Planet> planets(npl);
        vector<int> planet_idx_by_id(32768, -1);
        for (int i = 0; i < npl; ++i) {
            Planet pl;
            pl.id = ps.nextInt();
            pl.x = ps.nextDouble();
            pl.y = ps.nextDouble();
            pl.health = ps.nextInt();
            pl.radius = ps.nextDouble();
            pl.docking_spots = ps.nextInt();
            pl.current_prod = ps.nextInt();
            pl.remaining_prod = ps.nextInt();
            int owned = ps.nextInt();
            pl.owned = owned == 1;
            pl.owner = ps.nextInt();
            int nd = ps.nextInt();
            pl.docked_ids.reserve(nd);
            for (int k = 0; k < nd; ++k) pl.docked_ids.push_back(ps.nextInt());
            pl.free_spots = max(0, pl.docking_spots - nd);
            if (pl.id >= 0 && pl.id < 32768) planet_idx_by_id[pl.id] = i;
            planets[i] = move(pl);
        }

        // Save prev_pos for next turn
        prev_pos.clear();
        prev_pos.reserve(all_ships.size() * 2);
        for (const auto& sh : all_ships) prev_pos[sh.id] = {sh.x, sh.y};

        // Ship lookup by id (ids < 32768 assumed safe; fallback map if bigger)
        vector<int> ship_idx_by_id(65536, -1);
        for (int i = 0; i < (int)all_ships.size(); ++i) {
            if (all_ships[i].id >= 0 && all_ships[i].id < 65536) ship_idx_by_id[all_ships[i].id] = i;
        }
        auto find_ship_idx = [&](int id) -> int {
            if (id >= 0 && id < 65536) return ship_idx_by_id[id];
            return -1;
        };

        // Velocity estimate for all ships (for collision & combat prediction)
        vector<double> evx(all_ships.size(), 0.0), evy(all_ships.size(), 0.0);
        for (int i = 0; i < (int)all_ships.size(); ++i) {
            const auto& sh = all_ships[i];
            if (sh.status != 0) continue;
            if (sh.has_prev) {
                double vx = sh.x - sh.prev_x, vy = sh.y - sh.prev_y;
                double m2 = vx * vx + vy * vy;
                if (m2 > 49.0) { double m = sqrt(m2); vx = vx * 7.0 / m; vy = vy * 7.0 / m; }
                evx[i] = vx; evy[i] = vy;
            }
        }

        // Planet nearby threat stats
        for (int pi = 0; pi < npl; ++pi) {
            Planet& P = planets[pi];
            double R2 = 38.0 * 38.0;
            for (int si : enemy_ship_indices) {
                const auto& sh = all_ships[si];
                if (sh.status != 0) continue;
                double d2 = dist2_xy(sh.x, sh.y, P.x, P.y);
                if (d2 < R2) {
                    double d = sqrt(d2);
                    P.e_near_power += (sh.health / 255.0) * max(0.0, 1.0 - d / 38.0);
                }
            }
            R2 = 40.0 * 40.0;
            for (int si : my_ship_indices) {
                const auto& sh = all_ships[si];
                if (sh.status != 0) continue;
                double d2 = dist2_xy(sh.x, sh.y, P.x, P.y);
                if (d2 < R2) {
                    double d = sqrt(d2);
                    P.m_near_power += (sh.health / 255.0) * max(0.0, 1.0 - d / 40.0);
                }
            }
        }

        // My undocked ships list
        vector<int> my_u; // indices into all_ships
        my_u.reserve(my_ship_indices.size());
        for (int si : my_ship_indices) if (all_ships[si].status == 0) my_u.push_back(si);
        int nu = (int)my_u.size();
        if (nu == 0) {
            cout << endl;
            ++turn;
            continue;
        }

        // goal_type: 0 = none yet, 1 = colonize, 2 = attack/rally on planet, 3 = chase/intercept point, 4 = fallback
        vector<int> goal_type(nu, 0);
        vector<int> goal_planet_idx(nu, -1);
        vector<double> gx(nu, 0.0), gy(nu, 0.0);
        vector<int> mission_idx_of_ship(nu, -1);

        // 1. Colonization assignment
        struct Cand { double score; int s_local, p_idx; };
        vector<Cand> cands;
        cands.reserve(nu * max(1, min(npl, 20)));
        for (int li = 0; li < nu; ++li) {
            const Ship& s = all_ships[my_u[li]];
            for (int pi = 0; pi < npl; ++pi) {
                const Planet& P = planets[pi];
                if (P.free_spots <= 0) continue;
                if (P.owned && P.owner != me) continue;
                double d = sqrt(dist2_xy(s.x, s.y, P.x, P.y));
                double dsurf = max(0.0, d - P.radius - 3.2);
                // Penalize heavily contested neutral planets
                double risk_mult = 1.0 + (P.owned ? 0.4 : 0.9) * P.e_near_power;
                // Count enemies closer to planet than s
                double closer = 0;
                if (!P.owned) {
                    for (int esi : enemy_ship_indices) {
                        const auto& es = all_ships[esi];
                        if (es.status != 0) continue;
                        double ed = sqrt(dist2_xy(es.x, es.y, P.x, P.y));
                        if (ed < d - 2.0 && ed < P.radius + 28.0) closer += 1.0;
                    }
                    risk_mult += closer * 0.09;
                    if (turn < 55) {
                        double my_home_d = sqrt(dist2_xy(P.x, P.y, player_home[me].first, player_home[me].second));
                        double e_home_d = 1e9;
                        for (int p = 0; p < 4; ++p) if (p != me && player_home[p].first >= 0) {
                            e_home_d = min(e_home_d, sqrt(dist2_xy(P.x, P.y, player_home[p].first, player_home[p].second)));
                        }
                        if (e_home_d + 8.0 < my_home_d) risk_mult *= 1.45;
                    }
                }
                double val = (P.docking_spots + 2.0) * 10.0;
                double score = val / (pow(dsurf + 26.0, 1.18) * risk_mult);
                auto it = prev_planet_goal.find(s.id);
                if (it != prev_planet_goal.end() && it->second == P.id) score *= 1.18;
                cands.push_back({score, li, pi});
            }
        }
        sort(cands.begin(), cands.end(), [](const Cand& a, const Cand& b) { return a.score > b.score; });
        vector<int> p_assigned_count(npl, 0);
        for (const auto& c : cands) {
            if (goal_type[c.s_local] != 0) continue;
            if (p_assigned_count[c.p_idx] >= planets[c.p_idx].free_spots) continue;
            goal_type[c.s_local] = 1;
            goal_planet_idx[c.s_local] = c.p_idx;
            p_assigned_count[c.p_idx]++;
        }

        // 2. Defense & Attack missions for remaining ships
        struct DefenseMission {
            int planet_idx;
            double urgency;
            int need;
            vector<int> raider_ships; // all_ships indices of enemy raiders
        };
        vector<DefenseMission> def_missions;
        for (int pi = 0; pi < npl; ++pi) {
            const Planet& P = planets[pi];
            if (!P.owned || P.owner != me || P.docked_ids.empty()) continue;
            double threat = 0;
            vector<int> raiders;
            double nearest_e = 1e9;
            for (int esi : enemy_ship_indices) {
                const auto& es = all_ships[esi];
                if (es.status != 0) continue;
                double d = sqrt(dist2_xy(es.x, es.y, P.x, P.y));
                nearest_e = min(nearest_e, d);
                if (d < P.radius + 45.0) {
                    double w = max(0.15, 1.0 - (d - P.radius) / 45.0);
                    threat += (es.health / 255.0) * w;
                    raiders.push_back(esi);
                }
            }
            double local_def = 0;
            for (int msi : my_ship_indices) {
                const auto& ms = all_ships[msi];
                if (ms.status != 0) continue;
                double d = sqrt(dist2_xy(ms.x, ms.y, P.x, P.y));
                if (d < P.radius + 28.0) local_def += (ms.health / 255.0);
            }
            if (threat > 0.25 && (threat > local_def * 0.8 || nearest_e < P.radius + 16.0)) {
                int need = max(1, min(24, (int)ceil(threat - local_def * 0.5)));
                sort(raiders.begin(), raiders.end(), [&](int a, int b) {
                    return dist2_xy(all_ships[a].x, all_ships[a].y, P.x, P.y) <
                           dist2_xy(all_ships[b].x, all_ships[b].y, P.x, P.y);
                });
                double urgency = (threat + 1.0) / (local_def + 1.0) + (raiders.size() > 0 ? 1.0 / (nearest_e - P.radius + 2.0) : 0);
                def_missions.push_back({pi, urgency, need, move(raiders)});
            }
        }
        sort(def_missions.begin(), def_missions.end(), [](const DefenseMission& a, const DefenseMission& b) {
            return a.urgency > b.urgency;
        });

        vector<int> chase_target_ship(nu, -1);
        for (auto& dm : def_missions) {
            // Find unassigned ships, closest first to planet
            vector<pair<double, int>> avail;
            for (int li = 0; li < nu; ++li) {
                if (goal_type[li] != 0) continue;
                const auto& s = all_ships[my_u[li]];
                avail.push_back({dist2_xy(s.x, s.y, planets[dm.planet_idx].x, planets[dm.planet_idx].y), li});
            }
            sort(avail.begin(), avail.end());
            int taken = min(dm.need, (int)avail.size());
            for (int k = 0; k < taken; ++k) {
                int li = avail[k].second;
                goal_type[li] = 3;
                // target the nearest raider to this ship (from top raiders)
                const auto& s = all_ships[my_u[li]];
                int best_r = -1;
                double best_d2 = 1e18;
                int check_n = min((int)dm.raider_ships.size(), 12);
                for (int r = 0; r < check_n; ++r) {
                    int ridx = dm.raider_ships[r];
                    double d2 = dist2_xy(s.x, s.y, all_ships[ridx].x, all_ships[ridx].y);
                    if (d2 < best_d2) { best_d2 = d2; best_r = ridx; }
                }
                chase_target_ship[li] = best_r;
                if (best_r >= 0) {
                    gx[li] = all_ships[best_r].x;
                    gy[li] = all_ships[best_r].y;
                } else {
                    gx[li] = planets[dm.planet_idx].x;
                    gy[li] = planets[dm.planet_idx].y;
                }
            }
        }

        // Attack missions on enemy planets
        vector<AttackMission> atk_missions;
        for (int pi = 0; pi < npl; ++pi) {
            const Planet& P = planets[pi];
            if (!P.owned || P.owner == me) continue;
            int e_docked = (int)P.docked_ids.size();
            double e_def = 0;
            double Rdef = max(36.0, P.radius + 28.0);
            for (int esi : enemy_ship_indices) {
                const auto& es = all_ships[esi];
                if (es.status != 0) continue;
                double d = sqrt(dist2_xy(es.x, es.y, P.x, P.y));
                if (d < Rdef) {
                    double w = max(0.2, 1.0 - d / (Rdef + 10.0));
                    e_def += (es.health / 255.0) * w;
                }
            }
            int need = max(2, min(70, (int)ceil(e_def * 1.3 + e_docked * 0.14)));
            double value = e_docked * 180.0 + P.docking_spots * 65.0;
            double score = value / (need + 3.0);
            // Rally direction: toward nearest owned friendly planet, else my home, else map center
            double rx = W * 0.5, ry = H * 0.5;
            double best_fd = 1e18;
            for (const auto& FP : planets) {
                if (FP.owned && FP.owner == me) {
                    double d2 = dist2_xy(FP.x, FP.y, P.x, P.y);
                    if (d2 < best_fd) { best_fd = d2; rx = FP.x; ry = FP.y; }
                }
            }
            if (best_fd > 1e17 && player_home[me].first >= 0) { rx = player_home[me].first; ry = player_home[me].second; }
            double ux = rx - P.x, uy = ry - P.y;
            double um = hypot(ux, uy);
            if (um < 1e-6) { ux = 1; uy = 0; um = 1; }
            double rrad = max(28.0, P.radius + 21.0);
            double rally_x = P.x + ux / um * rrad;
            double rally_y = P.y + uy / um * rrad;
            atk_missions.push_back({pi, need, score, e_def, e_docked, rally_x, rally_y, rrad, {}});
        }
        sort(atk_missions.begin(), atk_missions.end(), [](const AttackMission& a, const AttackMission& b) {
            return a.score > b.score;
        });

        int max_active_missions = (np >= 4) ? 2 : 1;
        int started_missions = 0;
        for (int mi = 0; mi < (int)atk_missions.size(); ++mi) {
            if (started_missions >= max_active_missions) break;
            auto& m = atk_missions[mi];
            vector<pair<double, int>> avail;
            for (int li = 0; li < nu; ++li) {
                if (goal_type[li] != 0) continue;
                const auto& s = all_ships[my_u[li]];
                avail.push_back({dist2_xy(s.x, s.y, planets[m.planet_idx].x, planets[m.planet_idx].y), li});
            }
            sort(avail.begin(), avail.end());
            int take = min(m.need, (int)avail.size());
            if (take <= 0) continue;
            // Avoid starting hopeless trickles when very few available for a big mission and other missions active
            if (!atk_missions.empty() && m.need >= 8 && take < m.need / 3 && m.score < 12.0 && !atk_missions[0].ships.empty() && mi > 0) {
                // let ships reinforce earlier stronger mission instead
            }
            for (int k = 0; k < take; ++k) {
                int li = avail[k].second;
                goal_type[li] = 2;
                goal_planet_idx[li] = m.planet_idx;
                m.ships.push_back(li);
                mission_idx_of_ship[li] = mi;
            }
            if (take > 0) started_missions++;
        }

        // Fallback for remaining unassigned ships: reinforce strongest attack group or chase nearest enemy
        int best_atk_to_join = -1;
        for (int mi = 0; mi < (int)atk_missions.size(); ++mi) {
            if (!atk_missions[mi].ships.empty()) { best_atk_to_join = mi; break; }
        }
        for (int li = 0; li < nu; ++li) {
            if (goal_type[li] != 0) continue;
            const auto& s = all_ships[my_u[li]];
            if (best_atk_to_join >= 0 && turn > 12) {
                // join nearest active attack mission's planet
                double bd = 1e18; int bpi = -1;
                for (auto& m : atk_missions) if (!m.ships.empty()) {
                    double d2 = dist2_xy(s.x, s.y, planets[m.planet_idx].x, planets[m.planet_idx].y);
                    if (d2 < bd) { bd = d2; bpi = m.planet_idx; }
                }
                if (bpi >= 0) {
                    goal_type[li] = 2;
                    goal_planet_idx[li] = bpi;
                    // find mission by planet
                    for (int mi = 0; mi < (int)atk_missions.size(); ++mi) {
                        if (atk_missions[mi].planet_idx == bpi) {
                            atk_missions[mi].ships.push_back(li);
                            mission_idx_of_ship[li] = mi;
                            break;
                        }
                    }
                    continue;
                }
            }
            // chase nearest enemy undocked ship if close, else move away from own full planets toward center-ish frontier
            double bd = 1e18; int best_e = -1;
            for (int esi : enemy_ship_indices) {
                const auto& es = all_ships[esi];
                if (es.status != 0) continue;
                double d2 = dist2_xy(s.x, s.y, es.x, es.y);
                if (d2 < bd) { bd = d2; best_e = esi; }
            }
            goal_type[li] = 3;
            if (best_e >= 0) {
                chase_target_ship[li] = best_e;
                gx[li] = all_ships[best_e].x;
                gy[li] = all_ships[best_e].y;
            } else {
                gx[li] = W * 0.5; gy[li] = H * 0.5;
            }
        }

        // Compute strategic targets (gx, gy) for colonize & attack ships
        vector<char> hold_pos(nu, 0);
        // Compute per-planet attack readiness
        vector<char> atk_assault(atk_missions.size(), 0);
        for (size_t mi = 0; mi < atk_missions.size(); ++mi) {
            auto& m = atk_missions[mi];
            const auto& P = planets[m.planet_idx];
            int group_total = (int)m.ships.size();
            int near_cnt = 0, committed = 0;
            for (int li : m.ships) {
                const auto& s = all_ships[my_u[li]];
                double d = sqrt(dist2_xy(s.x, s.y, P.x, P.y));
                if (d < m.rally_radius + 14.0) near_cnt++;
                if (d < P.radius + 15.0) committed++;
            }
            int eff_need = min(group_total, m.need);
            int ready_thresh = max(1, (int)ceil(0.72 * eff_need));
            bool assault = (near_cnt >= ready_thresh) || (committed >= 2) || (m.e_def < 0.9) || (turn > max_turns - 28);
            atk_assault[mi] = assault ? 1 : 0;
        }

        for (int li = 0; li < nu; ++li) {
            const auto& s = all_ships[my_u[li]];
            if (goal_type[li] == 1) {
                const auto& P = planets[goal_planet_idx[li]];
                double dx = s.x - P.x, dy = s.y - P.y;
                double d = hypot(dx, dy);
                if (d < 1e-6) { dx = 1; dy = 0; d = 1; }
                double tr = P.radius + 2.0;
                gx[li] = P.x + dx / d * tr;
                gy[li] = P.y + dy / d * tr;
            } else if (goal_type[li] == 2) {
                int pi = goal_planet_idx[li];
                const auto& P = planets[pi];
                int mi = mission_idx_of_ship[li];
                bool assault = (mi >= 0) ? (atk_assault[mi] != 0) : true;
                if (!assault && mi >= 0) {
                    // personal rally point on fan around rally center direction
                    double ux = atk_missions[mi].rally_x - P.x, uy = atk_missions[mi].rally_y - P.y;
                    double um = hypot(ux, uy);
                    if (um < 1e-6) { ux = 1; uy = 0; um = 1; }
                    double base_ang = atan2(uy / um, ux / um);
                    double h = ((uint32_t)(s.id * 2654435761u) % 1000u) / 1000.0; // 0..1
                    double off_ang = (h - 0.5) * 1.3; // spread +-37 deg
                    double rr = atk_missions[mi].rally_radius * (0.88 + 0.28 * ((h * 7.13) - floor(h * 7.13)));
                    gx[li] = P.x + cos(base_ang + off_ang) * rr;
                    gy[li] = P.y + sin(base_ang + off_ang) * rr;
                    double d_now = sqrt(dist2_xy(s.x, s.y, P.x, P.y));
                    if (d_now > rr - 4.0 && d_now < rr + 6.0) hold_pos[li] = 1;
                } else {
                    // target nearest enemy docked/docking ship on P
                    int best_s = -1;
                    double bd2 = 1e18;
                    for (int did : P.docked_ids) {
                        int sidx = find_ship_idx(did);
                        if (sidx < 0) continue;
                        double d2 = dist2_xy(s.x, s.y, all_ships[sidx].x, all_ships[sidx].y);
                        if (d2 < bd2) { bd2 = d2; best_s = sidx; }
                    }
                    if (best_s >= 0) {
                        gx[li] = all_ships[best_s].x;
                        gy[li] = all_ships[best_s].y;
                    } else {
                        gx[li] = P.x; gy[li] = P.y;
                    }
                }
            } else if (goal_type[li] == 3) {
                int ti = chase_target_ship[li];
                if (ti >= 0) {
                    const auto& es = all_ships[ti];
                    double lead = min(3.0, sqrt(dist2_xy(s.x, s.y, es.x, es.y)) / 7.0);
                    gx[li] = es.x + evx[ti] * lead;
                    gy[li] = es.y + evy[ti] * lead;
                }
            }
        }

        // Update prev_planet_goal for next turn
        unordered_map<int, int> new_planet_goal;
        new_planet_goal.reserve(nu * 2);
        for (int li = 0; li < nu; ++li) {
            if (goal_planet_idx[li] >= 0) new_planet_goal[all_ships[my_u[li]].id] = planets[goal_planet_idx[li]].id;
        }
        prev_planet_goal.swap(new_planet_goal);

        // Precompute naive velocities for all undocked my ships (used as predictions by other ships)
        vector<double> naive_vx(all_ships.size(), 0.0), naive_vy(all_ships.size(), 0.0);
        for (int li = 0; li < nu; ++li) {
            const auto& s = all_ships[my_u[li]];
            double dx = gx[li] - s.x, dy = gy[li] - s.y;
            double d = hypot(dx, dy);
            double mag = 0;
            if (goal_type[li] == 1) {
                const auto& P = planets[goal_planet_idx[li]];
                double dring = max(0.0, hypot(s.x - P.x, s.y - P.y) - (P.radius + 3.2));
                mag = min(7.0, floor(dring));
                if (dring > 0.4 && mag < 1) mag = 1;
            } else {
                mag = min(7.0, floor(d));
            }
            if (d > 1e-6) {
                naive_vx[my_u[li]] = dx / d * mag;
                naive_vy[my_u[li]] = dy / d * mag;
            }
        }

        // Decide DOCK commands first for all ships in safe dock range
        string moves_str;
        moves_str.reserve(nu * 24);
        vector<char> dock_planned(all_ships.size(), 0);
        vector<int> dock_issued(npl, 0);
        vector<char> decided(nu, 0);
        vector<double> chosen_vx(all_ships.size(), 0.0), chosen_vy(all_ships.size(), 0.0);

        auto safe_to_dock = [&](int ship_all_idx, int pi) -> bool {
            const Ship& s = all_ships[ship_all_idx];
            const Planet& P = planets[pi];
            int worst_dmg = 0;
            double nearest_e = 1e9;
            double m_pow = 0, e_pow = 0;
            for (int esi : enemy_ship_indices) {
                const auto& es = all_ships[esi];
                if (es.status != 0) continue;
                double d = sqrt(dist2_xy(es.x, es.y, s.x, s.y));
                nearest_e = min(nearest_e, d);
                if (d < 34.0) e_pow += es.health / 255.0;
            }
            for (int k = 0; k < 5; ++k) {
                double reach = 6.0 + 7.0 * (k + 1);
                int cnt = 0;
                for (int esi : enemy_ship_indices) {
                    const auto& es = all_ships[esi];
                    if (es.status != 0) continue;
                    double d2 = dist2_xy(es.x, es.y, s.x, s.y);
                    if (d2 <= reach * reach) cnt++;
                }
                worst_dmg += cnt * 64;
            }
            for (int msi : my_ship_indices) {
                const auto& ms = all_ships[msi];
                if (ms.status != 0) continue;
                double d = sqrt(dist2_xy(ms.x, ms.y, s.x, s.y));
                if (d < 28.0) m_pow += ms.health / 255.0;
            }
            (void)P;
            if (nearest_e < 7.5) return m_pow > e_pow * 2.2;
            double allowance = (m_pow > e_pow * 1.1) ? s.health * 1.6 : s.health * 0.85;
            return worst_dmg <= allowance;
        };

        for (int li = 0; li < nu; ++li) {
            const auto& s = all_ships[my_u[li]];
            int best_pi = -1;
            double best_pref = 1e18;
            // Prefer assigned colonize planet if in range; also allow any open planet in range
            for (int pi = 0; pi < npl; ++pi) {
                const Planet& P = planets[pi];
                if (P.owned && P.owner != me) continue;
                if ((int)P.docked_ids.size() + dock_issued[pi] >= P.docking_spots) continue;
                double d2 = dist2_xy(s.x, s.y, P.x, P.y);
                double lim = P.radius + 4.15;
                if (d2 > lim * lim) continue;
                double pref = sqrt(d2) + (pi == goal_planet_idx[li] ? -10.0 : 0.0) - P.docking_spots * 0.5;
                if (pref < best_pref) {
                    if (safe_to_dock(my_u[li], pi)) {
                        best_pref = pref;
                        best_pi = pi;
                    }
                }
            }
            if (best_pi >= 0) {
                moves_str += "d ";
                moves_str += to_string(s.id);
                moves_str += ' ';
                moves_str += to_string(planets[best_pi].id);
                moves_str += ' ';
                dock_planned[my_u[li]] = 1;
                dock_issued[best_pi]++;
                decided[li] = 1;
                goal_planet_idx[li] = best_pi;
                prev_planet_goal[s.id] = planets[best_pi].id;
            }
        }

        // Nearby planet and ship lists per ship for candidate evaluation
        // Build candidate list once per ship based on angle offsets
        const int ANG_OFFS[23] = {0, -5, 5, -10, 10, -17, 17, -26, 26, -38, 38, -52, 52, -70, 70, -90, 90, -115, 115, -140, 140, 170, -170};

        // Process ships with enemies nearby first
        vector<int> order;
        order.reserve(nu);
        for (int li = 0; li < nu; ++li) if (!decided[li]) order.push_back(li);
        vector<int> en_near_cnt(nu, 0);
        for (int li : order) {
            const auto& s = all_ships[my_u[li]];
            for (int esi : enemy_ship_indices) {
                if (dist2_xy(s.x, s.y, all_ships[esi].x, all_ships[esi].y) < 25.0 * 25.0) en_near_cnt[li]++;
            }
        }
        sort(order.begin(), order.end(), [&](int a, int b) {
            if (en_near_cnt[a] != en_near_cnt[b]) return en_near_cnt[a] > en_near_cnt[b];
            return all_ships[my_u[a]].id < all_ships[my_u[b]].id;
        });

        vector<int> cand_mag(512);
        vector<int> cand_deg(512);
        vector<double> cur_vx(all_ships.size(), 0.0), cur_vy(all_ships.size(), 0.0);
        for (int li = 0; li < nu; ++li) {
            int ai = my_u[li];
            cur_vx[ai] = naive_vx[ai];
            cur_vy[ai] = naive_vy[ai];
        }
        vector<char> dock_planned_all = dock_planned;

        for (int pass = 0; pass < 2; ++pass) {
        bool global_time_low = false;
        for (size_t oi = 0; oi < order.size(); ++oi) {
            int li = order[oi];
            const int ai = my_u[li];
            const Ship& s = all_ships[ai];

            if (!global_time_low && (oi & 15) == 0) {
                double ms = chrono::duration<double, milli>(chrono::steady_clock::now() - turn_start).count();
                if (ms > 100.0) global_time_low = true;
            }
            bool time_low = global_time_low;

            int near_p[64]; int np_n = 0;
            for (int pi = 0; pi < npl && np_n < 64; ++pi) {
                double r = planets[pi].radius + 24.0;
                if (dist2_xy(s.x, s.y, planets[pi].x, planets[pi].y) < r * r) near_p[np_n++] = pi;
            }
            int near_s[160]; int ns_n = 0;
            for (int j = 0; j < (int)all_ships.size() && ns_n < 160; ++j) {
                if (j == ai) continue;
                if (dist2_xy(s.x, s.y, all_ships[j].x, all_ships[j].y) < 19.0 * 19.0) near_s[ns_n++] = j;
            }

            int sim_n = 0;
            SimEnt sim_init[64];
            int sim_ship_idx[64];
            bool do_combat = false;
            if (!time_low && en_near_cnt[li] > 0) do_combat = true;
            if (do_combat) {
                sim_init[0] = {s.x, s.y, 0, 0, (double)s.health, me, true, true, true};
                sim_ship_idx[0] = ai;
                sim_n = 1;
                vector<pair<double, int>> es_cand;
                for (int j = 0; j < (int)all_ships.size(); ++j) {
                    if (j == ai) continue;
                    double d2 = dist2_xy(s.x, s.y, all_ships[j].x, all_ships[j].y);
                    if (d2 < 27.0 * 27.0) es_cand.push_back({d2, j});
                }
                sort(es_cand.begin(), es_cand.end());
                for (auto& pr : es_cand) {
                    if (sim_n >= 50) break;
                    int j = pr.second;
                    const Ship& o = all_ships[j];
                    bool can_fire = (o.status == 0) && !dock_planned_all[j];
                    double ovx = 0, ovy = 0;
                    if (o.status == 0 && !dock_planned_all[j]) {
                        if (o.owner == me) { ovx = cur_vx[j]; ovy = cur_vy[j]; }
                        else { ovx = evx[j]; ovy = evy[j]; }
                    }
                    sim_init[sim_n] = {o.x, o.y, ovx, ovy, (double)o.health, o.owner, can_fire, true, false};
                    sim_ship_idx[sim_n] = j;
                    sim_n++;
                }
            }

            bool is_colon = (goal_type[li] == 1);
            int cpi = goal_planet_idx[li];
            double tx = gx[li], ty = gy[li];
            double d_before = hypot(tx - s.x, ty - s.y);
            double target_r_for_progress = 0.0;
            if (is_colon) target_r_for_progress = planets[cpi].radius + 3.3;
            double desired_mag_f = (is_colon) ? max(0.0, hypot(s.x - planets[cpi].x, s.y - planets[cpi].y) - target_r_for_progress) : d_before;
            int desired_mag = min(7, (int)floor(desired_mag_f));
            if (is_colon && desired_mag_f > 0.5 && desired_mag < 1) desired_mag = 1;

            int base_deg = angle_deg_of(tx - s.x, ty - s.y);

            bool seen[8][360];
            memset(seen, 0, sizeof(seen));
            int nc = 0;
            auto add_cand = [&](int mag, int deg) {
                mag = max(0, min(7, mag));
                deg = ((deg % 360) + 360) % 360;
                if (!seen[mag][deg]) {
                    seen[mag][deg] = true;
                    if (nc < (int)cand_mag.size()) { cand_mag[nc] = mag; cand_deg[nc] = deg; nc++; }
                }
            };
            vector<int> mags;
            mags.reserve(12);
            auto add_mag = [&](int m) {
                m = max(0, min(7, m));
                for (int x : mags) if (x == m) return;
                mags.push_back(m);
            };
            add_mag(desired_mag);
            add_mag(desired_mag - 1);
            add_mag(desired_mag + 1);
            add_mag(7);
            if (time_low) { add_mag(4); add_mag(2); }
            else { add_mag(5); add_mag(3); add_mag(2); add_mag(1); }
            add_mag(0);
            int num_offs = time_low ? 9 : 23;
            for (int mi = 0; mi < (int)mags.size(); ++mi) {
                for (int oi2 = 0; oi2 < num_offs; ++oi2) {
                    add_cand(mags[mi], base_deg + ANG_OFFS[oi2]);
                }
            }

            double best_score = -1e30;
            int best_mag = 0, best_deg = base_deg;

            for (int ci = 0; ci < nc; ++ci) {
                int mag = cand_mag[ci], deg = cand_deg[ci];
                double dx = mag * COS_T[deg], dy = mag * SIN_T[deg];
                double nx = s.x + dx, ny = s.y + dy;

                if (nx < 0.85 || nx > W - 0.85 || ny < 0.85 || ny > H - 0.85) continue;

                bool hit_planet = false;
                for (int k = 0; k < np_n; ++k) {
                    const Planet& P = planets[near_p[k]];
                    double min_r = P.radius + 0.78;
                    if (seg_point_min_dist2(s.x, s.y, nx, ny, P.x, P.y) < min_r * min_r) { hit_planet = true; break; }
                }
                if (hit_planet) continue;

                double min_clear_d2 = 1e9;
                double coll_pen = 0.0;
                for (int k = 0; k < ns_n; ++k) {
                    int j = near_s[k];
                    const Ship& o = all_ships[j];
                    double ovx = 0, ovy = 0;
                    if (o.status != 0 || dock_planned_all[j]) { ovx = 0; ovy = 0; }
                    else if (o.owner == me) { ovx = cur_vx[j]; ovy = cur_vy[j]; }
                    else { ovx = evx[j]; ovy = evy[j]; }
                    double r0x = s.x - o.x, r0y = s.y - o.y;
                    double rdx = dx - ovx, rdy = dy - ovy;
                    double md2 = rel_motion_min_dist2(r0x, r0y, rdx, rdy, 0.06);
                    double md = sqrt(md2);
                    if (md < min_clear_d2) min_clear_d2 = md2;
                    double lim = (o.status == 0) ? 1.2 : 1.34;
                    if (md < lim) coll_pen -= 90000.0 + (lim - md) * 50000.0;
                    else if (md < lim + 0.25) coll_pen -= (lim + 0.25 - md) * 3000.0;
                    double md2_st = rel_motion_min_dist2(r0x, r0y, dx, dy, 0.06);
                    if (md2_st < 1.12 * 1.12 && o.status == 0) coll_pen -= 12000.0;
                }

                double score = coll_pen + 30.0 * sqrt(min(min_clear_d2, 16.0));
                double d_after;
                if (is_colon) {
                    double dc = sqrt(dist2_xy(nx, ny, planets[cpi].x, planets[cpi].y));
                    d_after = max(0.0, dc - target_r_for_progress);
                    double d_b = max(0.0, hypot(s.x - planets[cpi].x, s.y - planets[cpi].y) - target_r_for_progress);
                    score += (d_b - d_after) * 12.0;
                    if (dc <= planets[cpi].radius + 3.95) score += 55.0;
                } else {
                    d_after = hypot(nx - tx, ny - ty);
                    if (d_before < 6.0 || hold_pos[li]) score -= d_after * 9.0;
                    else {
                        double pw = (goal_type[li] == 2) ? 11.0 : 11.0;
                        score += (d_before - d_after) * pw;
                        if (goal_type[li] == 2 && d_after < 5.8 && d_before >= 5.8) score += 0.0;
                    }
                }

                if (do_combat) {
                    constexpr int S = 7;
                    double hp[64], x0[64], y0[64], vx[64], vy[64], dmg[64], dmg_us[64];
                    bool alive[64], fired[64], cf[64];
                    int own[64], orig_st[64];
                    for (int e = 0; e < sim_n; ++e) {
                        hp[e] = sim_init[e].hp;
                        x0[e] = sim_init[e].x0; y0[e] = sim_init[e].y0;
                        if (e == 0) { vx[e] = dx; vy[e] = dy; }
                        else { vx[e] = sim_init[e].vx; vy[e] = sim_init[e].vy; }
                        own[e] = sim_init[e].owner;
                        orig_st[e] = (e == 0) ? 0 : all_ships[sim_ship_idx[e]].status;
                        cf[e] = sim_init[e].can_fire;
                        alive[e] = true; fired[e] = false;
                    }
                    double d_eu = 0, d_ed = 0, l_self = 0, l_fr = 0, l_dk = 0;
                    int k_eu = 0, k_ed = 0, k_fr = 0, k_self = 0, k_dk = 0;
                    double px[64], py[64];
                    for (int st = 1; st <= S; ++st) {
                        double t = (double)st / S;
                        for (int e = 0; e < sim_n; ++e) { px[e] = x0[e] + vx[e] * t; py[e] = y0[e] + vy[e] * t; }
                        bool dead_col[64] = {false};
                        for (int i = 0; i < sim_n; ++i) if (alive[i]) {
                            for (int j = i + 1; j < sim_n; ++j) if (alive[j]) {
                                if (dist2_xy(px[i], py[i], px[j], py[j]) <= 1.0) { dead_col[i] = true; dead_col[j] = true; }
                            }
                        }
                        memset(dmg, 0, sizeof(double) * sim_n);
                        memset(dmg_us, 0, sizeof(double) * sim_n);
                        for (int i = 0; i < sim_n; ++i) {
                            if (!alive[i] || dead_col[i] || fired[i] || !cf[i]) continue;
                            int nt = 0;
                            for (int j = 0; j < sim_n; ++j) {
                                if (j == i || !alive[j] || dead_col[j] || own[j] == own[i]) continue;
                                if (dist2_xy(px[i], py[i], px[j], py[j]) <= 36.0) nt++;
                            }
                            if (nt > 0) {
                                fired[i] = true;
                                double share = 64.0 / nt;
                                for (int j = 0; j < sim_n; ++j) {
                                    if (j == i || !alive[j] || dead_col[j] || own[j] == own[i]) continue;
                                    if (dist2_xy(px[i], py[i], px[j], py[j]) <= 36.0) {
                                        dmg[j] += share;
                                        if (own[i] == me && own[j] != me) dmg_us[j] += share;
                                    }
                                }
                            }
                        }
                        for (int e = 0; e < sim_n; ++e) {
                            if (!alive[e]) continue;
                            if (dead_col[e]) {
                                double loss = hp[e];
                                hp[e] = 0; alive[e] = false;
                                if (own[e] == me) {
                                    if (e == 0) { l_self += loss; k_self++; }
                                    else if (orig_st[e] == 0) { l_fr += loss; k_fr++; }
                                    else { l_dk += loss; k_dk++; }
                                } else {
                                    if (dist2_xy(px[0], py[0], px[e], py[e]) <= 1.0) {
                                        if (orig_st[e] == 0) { k_eu++; d_eu += loss; } else { k_ed++; d_ed += loss; }
                                    }
                                }
                            } else if (dmg[e] > 0) {
                                double actual = min(hp[e], floor(dmg[e] + 1e-6));
                                double us_part = min(actual, floor(dmg_us[e] + 1e-6));
                                hp[e] -= actual;
                                if (own[e] == me) {
                                    if (e == 0) l_self += actual;
                                    else if (orig_st[e] == 0) l_fr += actual;
                                    else l_dk += actual;
                                } else if (us_part > 0) {
                                    if (orig_st[e] == 0) d_eu += us_part; else d_ed += us_part;
                                }
                                if (hp[e] <= 1e-6) {
                                    hp[e] = 0; alive[e] = false;
                                    if (own[e] == me) {
                                        if (e == 0) k_self++;
                                        else if (orig_st[e] == 0) k_fr++;
                                        else k_dk++;
                                    } else if (us_part > 0) {
                                        if (orig_st[e] == 0) k_eu++; else k_ed++;
                                    }
                                }
                            }
                        }
                    }
                    double u_com = 5.0 * d_eu + 7.0 * d_ed + 480.0 * k_eu + 720.0 * k_ed
                                - 5.0 * l_self - 3.8 * l_fr - 5.0 * l_dk
                                - 620.0 * k_self - 480.0 * k_fr - 650.0 * k_dk;
                    double end_near_bonus = 0;
                    for (int e = 1; e < sim_n; ++e) {
                        if (own[e] != me && alive[e]) {
                            double d2 = dist2_xy(nx, ny, x0[e] + vx[e], y0[e] + vy[e]);
                            if (d2 < 12.0 * 12.0) end_near_bonus += (orig_st[e] == 0 ? 25.0 : 40.0) * (1.0 - hp[e] / 255.0);
                        }
                    }
                    score += u_com + end_near_bonus;
                }

                if (score > best_score) {
                    best_score = score;
                    best_mag = mag;
                    best_deg = deg;
                }
            }

            if (best_score < -1e29) {
                double best_cl = -1;
                for (int ci = 0; ci < nc; ++ci) {
                    int mag = cand_mag[ci], deg = cand_deg[ci];
                    double nx = s.x + mag * COS_T[deg], ny = s.y + mag * SIN_T[deg];
                    if (nx < 0.85 || nx > W - 0.85 || ny < 0.85 || ny > H - 0.85) continue;
                    double mc = 1e9;
                    for (int k = 0; k < np_n; ++k) {
                        const Planet& P = planets[near_p[k]];
                        double c = sqrt(dist2_xy(nx, ny, P.x, P.y)) - P.radius;
                        mc = min(mc, c);
                    }
                    if (mc > best_cl) { best_cl = mc; best_mag = mag; best_deg = deg; best_score = 0; }
                }
            }

            cur_vx[ai] = best_mag * COS_T[best_deg];
            cur_vy[ai] = best_mag * SIN_T[best_deg];
            if (pass == 1 && best_mag > 0) {
                moves_str += "t ";
                moves_str += to_string(s.id);
                moves_str += ' ';
                moves_str += to_string(best_mag);
                moves_str += ' ';
                moves_str += to_string(best_deg);
                moves_str += ' ';
            }
        }
        }

        cout << moves_str << '\n' << flush;
        ++turn;
    }
    return 0;
}
