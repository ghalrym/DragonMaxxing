// Glimmer II — Halite II bot (C++17, self-contained, no dependencies)
//
// Strategy:
//  * Fast expansion: sticky global greedy assignment spreads first ships to
//    distinct neutral planets, then fills free docking spots on own planets.
//  * Favourable concentrated attacks only: outnumber free defenders, docked
//    ships are defenceless so a force that outnumbers the free defenders and
//    can reach the docking ring wins the planet.
//  * Defense of threatened own planets; undock only under imminent threat.
//  * Combat micro: hold at 2.2-4.8 from a target (in weapon range, no
//    collision), engage at a 3.3 ring otherwise; 1-step lookahead steering
//    that penalises planet/ship collisions along the whole segment.
//  * No planet bombing: health = radius*255, spots = ceil(radius/3), so
//    bombing costs >=4 ships to kill <=2 docked ships. Never worth it.
//
// Protocol: official Halite II. First get_map() call sends the bot name.

#include <algorithm>
#include <cmath>
#include <iostream>
#include <map>
#include <sstream>
#include <string>
#include <unordered_map>
#include <utility>
#include <vector>

namespace {

constexpr double PI = 3.14159265358979323846;
constexpr double MAX_SPEED = 7.0;
constexpr double SHIP_RADIUS = 0.5;
constexpr double WEAPON_RANGE = 5.0;
constexpr double DOCK_RADIUS = 4.0; // from planet surface, plus ship radius

struct Loc { double x = 0, y = 0; };
static double dist(const Loc& a, const Loc& b) {
    double dx = a.x - b.x, dy = a.y - b.y;
    return std::sqrt(dx * dx + dy * dy);
}
static int angle_deg(const Loc& from, const Loc& to) {
    double d = std::fmod(std::atan2(to.y - from.y, to.x - from.x) * 180.0 / PI, 360.0);
    if (d < 0) d += 360.0;
    return (int)std::lround(d) % 360;
}
static Loc step_to(const Loc& from, int angle, int thrust) {
    double r = angle * PI / 180.0;
    return {from.x + thrust * std::cos(r), from.y + thrust * std::sin(r)};
}
// Closest distance from segment a->b to point c.
static double seg_point_dist(const Loc& a, const Loc& b, const Loc& c) {
    double dx = b.x - a.x, dy = b.y - a.y;
    double len2 = dx * dx + dy * dy;
    if (len2 < 1e-9) return dist(a, c);
    double t = ((c.x - a.x) * dx + (c.y - a.y) * dy) / len2;
    t = std::max(0.0, std::min(1.0, t));
    return dist({a.x + t * dx, a.y + t * dy}, c);
}

enum class DockSt : int { Undocked = 0, Docking = 1, Docked = 2, Undocking = 3 };

struct Ship {
    unsigned int id = 0;
    int owner = -1;
    Loc pos;
    int health = 255;
    DockSt status = DockSt::Undocked;
    unsigned int docked_planet = 0;
    int docking_progress = 0;
    int weapon_cooldown = 0;
    bool undocked() const { return status == DockSt::Undocked; }
    bool can_dock(const struct Planet& p) const;
};

struct Planet {
    unsigned int id = 0;
    Loc pos;
    int health = 0;
    double radius = 0;
    unsigned int spots = 0;
    int current_production = 0;
    int remaining_production = 0;
    bool owned = false;
    int owner = -1;
    std::vector<unsigned int> docked_ships; // ids (per owner, resolved by lookup)
};

inline bool Ship::can_dock(const Planet& p) const {
    return status == DockSt::Undocked && dist(pos, p.pos) <= p.radius + DOCK_RADIUS + SHIP_RADIUS;
}

struct Map {
    int width = 0, height = 0;
    std::vector<Ship> my_ships;
    std::vector<Ship> enemy_ships; // all non-mine
    std::vector<Ship> all_ships;
    std::vector<Planet> planets;
    int max_turns = 140;
};

static std::string get_line() {
    std::string s;
    std::getline(std::cin, s);
    return s;
}

static Map parse_map(const std::string& input, int W, int H, int my_id) {
    std::stringstream iss(input);
    Map m; m.width = W; m.height = H;
    m.max_turns = 100 + (int)std::sqrt((double)W * (double)H);
    int num_players = 0;
    iss >> num_players;
    for (int i = 0; i < num_players; ++i) {
        int pid; unsigned int n = 0;
        iss >> pid >> n;
        for (unsigned int j = 0; j < n; ++j) {
            Ship s; s.owner = pid;
            double vx, vy; int ds;
            iss >> s.id >> s.pos.x >> s.pos.y >> s.health >> vx >> vy >> ds
                >> s.docked_planet >> s.docking_progress >> s.weapon_cooldown;
            s.status = (DockSt)ds;
            m.all_ships.push_back(s);
            if (pid == my_id) m.my_ships.push_back(s);
            else m.enemy_ships.push_back(s);
        }
    }
    unsigned int np = 0;
    iss >> np;
    for (unsigned int i = 0; i < np; ++i) {
        Planet p;
        iss >> p.id >> p.pos.x >> p.pos.y >> p.health >> p.radius >> p.spots
            >> p.current_production >> p.remaining_production;
        int owned; iss >> owned;
        if (owned == 1) { p.owned = true; iss >> p.owner; }
        else { p.owned = false; p.owner = -1; iss >> p.owner; }
        unsigned int nd = 0; iss >> nd;
        p.docked_ships.reserve(nd);
        for (unsigned int k = 0; k < nd; ++k) { unsigned int sid; iss >> sid; p.docked_ships.push_back(sid); }
        m.planets.push_back(std::move(p));
    }
    return m;
}

static const Planet* find_planet(const Map& m, unsigned int id) {
    for (auto& p : m.planets) if (p.id == id) return &p;
    return nullptr;
}
// Enemy ships docked (any non-undocked status) to a planet, using ship list.
static std::vector<const Ship*> enemy_docked_to(const Map& m, const Planet& p) {
    std::vector<const Ship*> out;
    for (auto& s : m.enemy_ships)
        if (!s.undocked() && s.docked_planet == p.id) out.push_back(&s);
    return out;
}
static std::vector<const Ship*> my_docked_to(const Map& m, const Planet& p) {
    std::vector<const Ship*> out;
    for (auto& s : m.my_ships)
        if (!s.undocked() && s.docked_planet == p.id) out.push_back(&s);
    return out;
}

enum class Mode : int { Expand = 0, Attack = 1, Defend = 2 };
struct Assignment { unsigned int planet_id = 0; Mode mode = Mode::Expand; };

static void log_msg(const std::string&) { /* no file logging: keep stdout protocol clean */ }

// ---------------- movement ----------------
// 1-step lookahead steering toward `desired`. Penalises planet contact
// along the whole segment, ship proximity, and leaving the map.
struct ThrustMove { bool valid = false; int thrust = 0; int angle = 0; };

static ThrustMove move_toward(const Map& m, const Ship& ship, const Loc& desired,
                              int desired_speed, unsigned int exclude_planet_id = 0) {
    double d = dist(ship.pos, desired);
    if (d < 0.05) return ThrustMove{};
    int speed = desired_speed;
    if (speed <= 0) speed = 1;
    if (speed > 7) speed = 7;
    // Final approach: do not wildly overshoot the desired point.
    if (d <= 7.5) speed = std::max(1, std::min(speed, (int)std::ceil(d)));
    else if (d < 15.0 && speed > 6) speed = 6;

    int base = angle_deg(ship.pos, desired);
    static const int offs[] = {0, 12, -12, 25, -25, 40, -40, 60, -60, 85, -85, 115, -115, 150, -150};
    ThrustMove best; double best_score = 1e18;
    for (int off : offs) {
        int ang = ((base + off) % 360 + 360) % 360;
        Loc nxt = step_to(ship.pos, ang, speed);
        double score = dist(nxt, desired) * 1.0;
        // Bounds
        if (nxt.x < 1.2 || nxt.x > m.width - 1.2 || nxt.y < 1.2 || nxt.y > m.height - 1.2)
            score += 40.0 + 10.0 * std::max(0.0, 1.2 - std::min({nxt.x, nxt.y, (double)m.width - nxt.x, (double)m.height - nxt.y}));
        // Planets: endpoint inside or segment clipping a planet is fatal.
        for (auto& p : m.planets) {
            if (p.id == exclude_planet_id) continue;
            double dd = dist(nxt, p.pos);
            if (dd < p.radius + 0.9) score += 1000.0 + (p.radius + 0.9 - dd) * 200.0;
            double sd = seg_point_dist(ship.pos, nxt, p.pos);
            if (sd < p.radius + 0.85) score += 400.0 + (p.radius + 0.85 - sd) * 100.0;
        }
        // Ships (all): avoid collisions, keep separation.
        for (auto& s : m.all_ships) {
            if (s.owner == ship.owner && s.id == ship.id) continue;
            if (s.undocked() == false) {
                // Docked ships sit on planet rings; keep clear unless close to desired.
                double dd = dist(nxt, s.pos);
                if (dd < 1.3) score += 60.0;
                continue;
            }
            double dd = dist(nxt, s.pos);
            if (dd < 1.35) score += 80.0 + (1.35 - dd) * 60.0;
            else if (dd < 2.4) score += (2.4 - dd) * 6.0;
            if (s.owner != ship.owner && dd < WEAPON_RANGE) score += (WEAPON_RANGE - dd) * 1.2;
        }
        if (score < best_score) { best_score = score; best = {true, speed, ang}; }
    }
    return best;
}

// Ring point around planet at planet.radius + ring_off, in direction of `ref`
// (ship position or a target ship). Falls back to map-centre direction.
static Loc ring_point(const Map& m, const Planet& p, const Loc& ref, double ring_off) {
    double dx = ref.x - p.pos.x, dy = ref.y - p.pos.y;
    if (dx * dx + dy * dy < 1e-6) {
        dx = m.width / 2.0 - p.pos.x; dy = m.height / 2.0 - p.pos.y;
        if (dx * dx + dy * dy < 1e-6) { dx = 1.0; dy = 0.0; }
    }
    double len = std::sqrt(dx * dx + dy * dy);
    double r = p.radius + ring_off;
    return {p.pos.x + dx / len * r, p.pos.y + dy / len * r};
}

// Engage an enemy ship: hold in 2.2..4.8, approach to ~3.3 ring, flee if <2.2.
static void engage(const Map& m, const Ship& ship, const Ship& foe, std::vector<std::string>& out) {
    double d = dist(ship.pos, foe.pos);
    if (d >= 2.2 && d <= 4.8) return; // hold, in weapon range, no collision
    if (d < 2.2) {
        Loc away{ship.pos.x + (ship.pos.x - foe.pos.x), ship.pos.y + (ship.pos.y - foe.pos.y)};
        if (dist(away, ship.pos) < 1e-6) away = {ship.pos.x + 3.0, ship.pos.y};
        int sp = std::min(7, std::max(1, (int)std::ceil(3.5 - d)));
        auto mv = move_toward(m, ship, away, sp);
        if (mv.valid) out.push_back("t " + std::to_string(ship.id) + " " + std::to_string(mv.thrust) + " " + std::to_string(mv.angle) + " ");
        return;
    }
    // Approach: aim for a point 3.3 from the foe along current radial line.
    Loc desired;
    {
        double dx = foe.pos.x - ship.pos.x, dy = foe.pos.y - ship.pos.y;
        double len = std::max(1e-6, std::sqrt(dx * dx + dy * dy));
        desired = {foe.pos.x - dx / len * 3.3, foe.pos.y - dy / len * 3.3};
    }
    int sp = std::min(7, std::max(1, (int)std::ceil(d - 3.3)));
    auto mv = move_toward(m, ship, desired, sp);
    if (mv.valid) out.push_back("t " + std::to_string(ship.id) + " " + std::to_string(mv.thrust) + " " + std::to_string(mv.angle) + " ");
}

static const Ship* nearest_enemy_free(const Map& m, const Loc& from, double max_d) {
    const Ship* best = nullptr; double bd = max_d;
    for (auto& s : m.enemy_ships) {
        if (!s.undocked()) continue;
        double d = dist(from, s.pos);
        if (d < bd) { bd = d; best = &s; }
    }
    return best;
}

} // namespace

int main() {
    std::ios::sync_with_stdio(false);
    std::cin.tie(nullptr);

    std::string id_line = get_line();
    int my_id = -1;
    { std::stringstream ss(id_line); ss >> my_id; }
    std::string dim_line = get_line();
    int W = 240, H = 160;
    { std::stringstream ss(dim_line); ss >> W >> H; }

    log_msg("started");

    // Handshake (official protocol): engine sends player_id, dimensions,
    // then the initial map; the bot replies with its name only. The
    // initial map must NOT be answered with moves — the engine's first
    // frame handler would consume that stale line as frame 1's response.
    {
        std::string initial_line = get_line();
        if (!std::cin.good()) return 0;
        (void)initial_line;
    }
    std::cout << "GlimmerII" << std::endl;
    std::cout.flush();
    if (!std::cout.good()) return 0;

    // Sticky assignments: ship_id -> Assignment
    std::map<unsigned int, Assignment> sticky;
    int turn = 0;

    for (;;) {
        std::string line = get_line();
        if (!std::cin.good()) break;
        ++turn;
        Map m = parse_map(line, W, H, my_id);
        log_msg("turn " + std::to_string(turn) + " ships=" + std::to_string(m.my_ships.size())
                + " enemies=" + std::to_string(m.enemy_ships.size()) + " planets=" + std::to_string(m.planets.size()));
        const int turns_left = m.max_turns - turn;
        const bool endgame = turns_left <= 22;

        std::vector<std::string> out;
        // Track ships already given a move, to avoid duplicates.
        std::unordered_map<unsigned int, bool> acted;

        auto emit_thrust = [&](const Ship& s, const ThrustMove& mv) {
            if (mv.valid && !acted[s.id]) {
                out.push_back("t " + std::to_string(s.id) + " " + std::to_string(mv.thrust) + " " + std::to_string(mv.angle) + " ");
                acted[s.id] = true;
            }
        };

        // ---- Defence: undock docked ships under imminent threat ----
        for (auto& p : m.planets) {
            if (!p.owned || p.owner != my_id) continue;
            auto docked = my_docked_to(m, p);
            if (docked.empty()) continue;
            int enemy_free_near = 0;
            double nearest_enemy = 1e9;
            for (auto& e : m.enemy_ships) {
                if (!e.undocked()) continue;
                double d = dist(e.pos, p.pos);
                if (d < p.radius + 11.0) ++enemy_free_near;
                nearest_enemy = std::min(nearest_enemy, d);
            }
            // Undock at most 2 ships/turn/planet, only if outnumbered and close.
            int undock_budget = (enemy_free_near >= 2 && nearest_enemy < p.radius + 10.0
                                 && (int)docked.size() <= enemy_free_near) ? 2 : 0;
            for (auto* ds : docked) {
                if (undock_budget <= 0) break;
                if (ds->status != DockSt::Docked) continue; // only fully docked
                out.push_back("u " + std::to_string(ds->id) + " ");
                acted[ds->id] = true;
                --undock_budget;
            }
        }

        // ---- Reservation accounting helpers ----
        // free spots (spots minus ships currently in any docking state)
        auto free_spots = [&](const Planet& p) -> int {
            int used = (int)p.docked_ships.size();
            return std::max(0, (int)p.spots - used);
        };
        // enemy free ships within radius+20 of planet
        auto enemy_free_near = [&](const Planet& p, double margin) -> int {
            int c = 0;
            for (auto& e : m.enemy_ships)
                if (e.undocked() && dist(e.pos, p.pos) < p.radius + margin) ++c;
            return c;
        };

        // ---- Validate sticky assignments ----
        {
            std::vector<unsigned int> drop;
            for (auto& kv : sticky) {
                const Ship* sp = nullptr;
                for (auto& s : m.my_ships) if (s.id == kv.first) { sp = &s; break; }
                if (!sp || !sp->undocked() || acted[kv.first]) { drop.push_back(kv.first); continue; }
                const Planet* p = find_planet(m, kv.second.planet_id);
                if (!p) { drop.push_back(kv.first); continue; }
                if (kv.second.mode == Mode::Attack) {
                    if (!(p->owned && p->owner != my_id)) drop.push_back(kv.first);
                    else if (sp->health < 70 && !endgame) drop.push_back(kv.first);
                } else if (kv.second.mode == Mode::Defend) {
                    if (!(p->owned && p->owner == my_id)) drop.push_back(kv.first);
                    // Keep defending while any enemy free ship is within radius+18.
                    if (enemy_free_near(*p, 18.0) == 0 && !endgame) drop.push_back(kv.first);
                } else { // Expand
                    if (p->owned && p->owner != my_id) drop.push_back(kv.first);
                    else if (p->owned && p->owner == my_id && free_spots(*p) <= 0) drop.push_back(kv.first);
                    else if (!p->owned && free_spots(*p) <= 0) drop.push_back(kv.first);
                }
            }
            for (auto id : drop) sticky.erase(id);
        }
        auto reserved_count = [&](unsigned int pid) -> int {
            int c = 0;
            for (auto& kv : sticky) if (kv.second.planet_id == pid) ++c;
            return c;
        };
        std::vector<Ship*> free_ships;
        for (auto& s : m.my_ships)
            if (s.undocked() && !acted[s.id] && !sticky.count(s.id)) free_ships.push_back(&s);
        // Sort by health desc so best ships get first pick in tie-breaking passes.
        std::sort(free_ships.begin(), free_ships.end(),
                  [](const Ship* a, const Ship* b) { return a->health > b->health; });

        // ---- Defense assignment: nearest free ships to threatened own planets ----
        {
            struct Threat { const Planet* p; int cnt; double nearest; };
            std::vector<Threat> threats;
            for (auto& p : m.planets) {
                if (!p.owned || p.owner != my_id) continue;
                int c = enemy_free_near(p, 16.0);
                if (c > 0) {
                    double nd = 1e9;
                    for (auto& e : m.enemy_ships) if (e.undocked()) nd = std::min(nd, dist(e.pos, p.pos));
                    threats.push_back({&p, c, nd});
                }
            }
            std::sort(threats.begin(), threats.end(), [](const Threat& a, const Threat& b) { return a.nearest < b.nearest; });
            for (auto& th : threats) {
                // Defenders needed = enemy free near (at most docked+2, keep a reserve)
                int need = std::min(th.cnt, 6);
                int have = 0;
                for (auto& kv : sticky) if (kv.second.planet_id == th.p->id && kv.second.mode == Mode::Defend) ++have;
                std::vector<Ship*> cand(free_ships.begin(), free_ships.end());
                for (auto* s : cand) {
                    if (have >= need) break;
                    if (sticky.count(s->id)) continue;
                    sticky[s->id] = {th.p->id, Mode::Defend};
                    free_ships.erase(std::remove(free_ships.begin(), free_ships.end(), s), free_ships.end());
                    ++have;
                }
            }
        }

        // ---- Attack evaluation ----
        struct AttackPlan { const Planet* p; int force; int docked; int free_near; double score; };
        std::vector<AttackPlan> attacks;
        for (auto& p : m.planets) {
            if (!p.owned || p.owner == my_id) continue;
            int docked = (int)enemy_docked_to(m, p).size();
            int fn = enemy_free_near(p, 20.0);
            // Force needed: outnumber free defenders, plus one per docked
            // (they are stationary targets, cheap, but arriving ships get shot
            // by free defenders on the way in).
            int force = fn + 2 + (docked > 0 ? 1 : 0);
            if (!endgame) {
                if (docked < 1) continue;              // empty-ish enemy planet: not a target
                if (p.spots < 3 && docked < 2 && fn > 0) continue; // small, defended
                if (fn > 0 && docked < 2) continue;    // free defenders + few docked: skip
                if (force > 8) continue;               // too big for an early wave
            } else {
                if (force > 14) continue;
            }
            if ((int)free_ships.size() < force + (endgame ? 0 : 1)) continue;
            // Prefer weak, big, close planets.
            double dmin = 1e9;
            for (auto* s : free_ships) dmin = std::min(dmin, dist(s->pos, p.pos));
            double score = p.spots * 4.0 + docked * 2.0 - fn * 3.0 - dmin * 0.04 - p.health * 0.001;
            attacks.push_back({&p, force, docked, fn, score});
        }
        std::sort(attacks.begin(), attacks.end(), [](const AttackPlan& a, const AttackPlan& b) { return a.score > b.score; });
        for (auto& ap : attacks) {
            if ((int)free_ships.size() < ap.force) break;
            // Assign nearest healthy ships to this planet.
            std::vector<Ship*> cand(free_ships.begin(), free_ships.end());
            std::sort(cand.begin(), cand.end(), [&](const Ship* a, const Ship* b) {
                return dist(a->pos, ap.p->pos) < dist(b->pos, ap.p->pos);
            });
            int assigned = 0;
            for (auto* s : cand) {
                if (assigned >= ap.force) break;
                if (!endgame && s->health < 110) continue;
                sticky[s->id] = {ap.p->id, Mode::Attack};
                free_ships.erase(std::remove(free_ships.begin(), free_ships.end(), s), free_ships.end());
                ++assigned;
            }
        }

        // ---- Expansion assignment (remaining free ships) ----
        {
            // Score ship->planet pairs; two passes: first only planets with
            // zero reservations (spread), then any planet with a free spot
            // not already reserved beyond capacity.
            struct Pair { double score; Ship* ship; const Planet* p; };
            auto build_pairs = [&](bool only_unreserved) {
                std::vector<Pair> pairs;
                for (auto* s : free_ships) {
                    for (auto& p : m.planets) {
                        if (p.owned && p.owner == my_id) {
                            int fs = free_spots(p) - reserved_count(p.id);
                            if (fs <= 0) continue;
                            if (only_unreserved && reserved_count(p.id) > 0) continue;
                            double sc = 20.0 + fs * 3.0 + p.spots * 0.8 - dist(s->pos, p.pos) * 0.34;
                            if (s->health < 100) sc -= 4.0; // prefer docking wounded ships
                            pairs.push_back({sc, s, &p});
                        } else if (!p.owned) {
                            int fs = free_spots(p) - reserved_count(p.id);
                            if (fs <= 0) continue;
                            if (only_unreserved && reserved_count(p.id) > 0) continue;
                            int threat = enemy_free_near(p, 18.0);
                            double sc = 8.0 + p.spots * 5.0 + p.radius * 0.7
                                        - dist(s->pos, p.pos) * 0.42 - threat * 5.0
                                        - reserved_count(p.id) * 9.0;
                            pairs.push_back({sc, s, &p});
                        }
                    }
                }
                std::sort(pairs.begin(), pairs.end(), [](const Pair& a, const Pair& b) { return a.score > b.score; });
                return pairs;
            };
            for (int pass = 0; pass < 2 && !free_ships.empty(); ++pass) {
                auto pairs = build_pairs(pass == 0);
                for (auto& pr : pairs) {
                    if (free_ships.empty()) break;
                    if (!std::any_of(free_ships.begin(), free_ships.end(), [&](Ship* x) { return x == pr.ship; })) continue;
                    if (sticky.count(pr.ship->id)) continue;
                    if (pass == 0 && reserved_count(pr.p->id) > 0) continue;
                    if (free_spots(*pr.p) - reserved_count(pr.p->id) <= 0) continue;
                    sticky[pr.ship->id] = {pr.p->id, Mode::Expand};
                    free_ships.erase(std::remove(free_ships.begin(), free_ships.end(), pr.ship), free_ships.end());
                }
            }
        }

        // ---- Execute assignments ----
        for (auto& s : m.my_ships) {
            if (!s.undocked() || acted[s.id]) continue;
            auto it = sticky.find(s.id);
            if (it == sticky.end()) continue;
            const Planet* p = find_planet(m, it->second.planet_id);
            if (!p) { sticky.erase(it); continue; }

            if (it->second.mode == Mode::Expand) {
                if (s.can_dock(*p)) { out.push_back("d " + std::to_string(s.id) + " " + std::to_string(p->id) + " "); acted[s.id] = true; continue; }
                // If we are already inside the dock ring but not quite, stop.
                if (dist(s.pos, p->pos) <= p->radius + DOCK_RADIUS + SHIP_RADIUS - 0.2) {
                    // thrust 0: stay, then dock next turn (can_dock above)
                    continue;
                }
                Loc target = ring_point(m, *p, s.pos, 2.0);
                double d = dist(s.pos, target);
                int speed = d > 14 ? 7 : (d > 7 ? 6 : 5);
                emit_thrust(s, move_toward(m, s, target, speed, p->id));
            } else if (it->second.mode == Mode::Attack) {
                if (!(p->owned && p->owner != my_id)) { sticky.erase(it); continue; }
                // Engage any free enemy within 14.
                if (const Ship* foe = nearest_enemy_free(m, s.pos, 14.0)) { engage(m, s, *foe, out); acted[s.id] = true; continue; }
                auto docked = enemy_docked_to(m, *p);
                if (!docked.empty()) {
                    // Target the nearest docked enemy ship.
                    const Ship* target = docked[0];
                    for (auto* e : docked) if (dist(s.pos, e->pos) < dist(s.pos, target->pos)) target = e;
                    double d = dist(s.pos, target->pos);
                    if (d >= 2.2 && d <= 4.8) { acted[s.id] = true; continue; } // hold, firing
                    Loc desired = ring_point(m, *p, target->pos, 2.0);
                    int speed = d > 14 ? 7 : (d > 7 ? 6 : 5);
                    emit_thrust(s, move_toward(m, s, desired, speed, p->id));
                } else {
                    // Planet unstaffed (about to flip unowned): move to dock ring.
                    if (s.can_dock(*p)) { out.push_back("d " + std::to_string(s.id) + " " + std::to_string(p->id) + " "); acted[s.id] = true; continue; }
                    Loc target = ring_point(m, *p, s.pos, 2.0);
                    emit_thrust(s, move_toward(m, s, target, 6, p->id));
                }
            } else { // Defend
                if (const Ship* foe = nearest_enemy_free(m, s.pos, 26.0)) { engage(m, s, *foe, out); acted[s.id] = true; continue; }
                if (dist(s.pos, p->pos) > p->radius + 4.0) {
                    // Move to a patrol ring, facing the nearest enemy if any.
                    const Ship* foe = nearest_enemy_free(m, p->pos, 40.0);
                    Loc ref = foe ? foe->pos : s.pos;
                    Loc target = ring_point(m, *p, ref, 3.0);
                    emit_thrust(s, move_toward(m, s, target, 6, p->id));
                }
                // else hold position
            }
        }

        // ---- Unassigned free ships: opportunistic dock, else hold ----
        for (auto& s : m.my_ships) {
            if (!s.undocked() || acted[s.id] || sticky.count(s.id)) continue;
            // Dock if already in range of a neutral/own planet with a free spot.
            for (auto& p : m.planets) {
                if ((p.owned && p.owner != my_id) || free_spots(p) <= 0) continue;
                if (s.can_dock(p)) {
                    out.push_back("d " + std::to_string(s.id) + " " + std::to_string(p.id) + " ");
                    acted[s.id] = true;
                    break;
                }
            }
            // otherwise hold (thrust 0): avoids collisions / desertion
        }

        if (!out.empty()) {
            std::string line_out;
            for (auto& mv : out) line_out += mv;
            std::cout << line_out << std::endl;
            std::cout.flush();
        } else {
            std::cout << std::endl;
            std::cout.flush();
        }
        if (!std::cout.good()) break;
    }
    return 0;
}
