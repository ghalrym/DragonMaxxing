#include <algorithm>
#include <array>
#include <chrono>
#include <cmath>
#include <iostream>
#include <limits>
#include <sstream>
#include <string>
#include <unordered_map>
#include <utility>
#include <vector>

using Clock = std::chrono::steady_clock;
constexpr double PI = 3.14159265358979323846;
constexpr double EPS = 1e-7;

struct Vec {
    double x = 0, y = 0;
};
static Vec operator+(Vec a, Vec b) { return {a.x + b.x, a.y + b.y}; }
static Vec operator-(Vec a, Vec b) { return {a.x - b.x, a.y - b.y}; }
static Vec operator*(Vec a, double k) { return {a.x * k, a.y * k}; }
static double dot(Vec a, Vec b) { return a.x * b.x + a.y * b.y; }
static double norm2(Vec a) { return dot(a, a); }
static double dist(Vec a, Vec b) { return std::sqrt(norm2(a - b)); }

struct Ship {
    int id = 0, owner = 0, hp = 255, status = 0, planet = -1, progress = 0, cooldown = 0;
    Vec p;
};
struct Planet {
    int id = 0, owner = -1, spots = 0;
    double hp = 0, radius = 0;
    Vec p;
    std::vector<int> docked;
};
struct Game {
    int me = 0, width = 0, height = 0, players = 0, turn = 0;
    std::vector<Ship> ships;
    std::vector<Planet> planets;
};

static bool readMap(Game& g) {
    std::string line;
    if (!std::getline(std::cin, line)) return false;
    std::istringstream in(line);
    int np;
    if (!(in >> np)) return false;
    g.players = np;
    g.ships.clear();
    g.planets.clear();
    for (int i = 0; i < np; ++i) {
        int owner, count;
        in >> owner >> count;
        for (int j = 0; j < count; ++j) {
            Ship s;
            double vx, vy;
            in >> s.id >> s.p.x >> s.p.y >> s.hp >> vx >> vy >> s.status >> s.planet >> s.progress >> s.cooldown;
            s.owner = owner;
            g.ships.push_back(s);
        }
    }
    int nplanets;
    in >> nplanets;
    for (int i = 0; i < nplanets; ++i) {
        Planet p;
        int owned, owner, current, remaining, count;
        in >> p.id >> p.p.x >> p.p.y >> p.hp >> p.radius >> p.spots >> current >> remaining >> owned >> owner >> count;
        p.owner = owned ? owner : -1;
        p.docked.resize(count);
        for (int& id : p.docked) in >> id;
        g.planets.push_back(p);
    }
    return static_cast<bool>(in);
}

static double segmentDistance(Vec a, Vec b, Vec p) {
    Vec d = b - a;
    double l2 = norm2(d);
    if (l2 < EPS) return dist(a, p);
    double t = std::max(0.0, std::min(1.0, dot(p - a, d) / l2));
    return dist(a + d * t, p);
}

static double segmentsDistance(Vec a, Vec b, Vec c, Vec d) {
    auto cross = [](Vec u, Vec v) { return u.x * v.y - u.y * v.x; };
    Vec r = b - a, s = d - c;
    double den = cross(r, s);
    if (std::abs(den) > EPS) {
        double t = cross(c - a, s) / den;
        double u = cross(c - a, r) / den;
        if (t >= 0 && t <= 1 && u >= 0 && u <= 1) return 0;
    }
    return std::min({segmentDistance(a, b, c), segmentDistance(a, b, d),
                     segmentDistance(c, d, a), segmentDistance(c, d, b)});
}

struct Move {
    int type = 0, ship = 0, arg1 = 0, arg2 = 0;
    Vec end;
    Vec start;
};
struct Assignment {
    int ship = -1;
    int kind = 0; // 0 dock, 1 fight, 2 guard
    int target = -1;
    double score = -1e100;
};

int main() {
    std::ios::sync_with_stdio(false);
    std::cin.tie(nullptr);
    Game g;
    std::string line;
    if (!std::getline(std::cin, line)) return 0;
    g.me = std::stoi(line);
    if (!std::getline(std::cin, line)) return 0;
    std::istringstream dims(line);
    dims >> g.width >> g.height;
    if (!readMap(g)) return 0;
    std::cout << "KimiAegis" << std::endl;

    while (readMap(g)) {
        auto started = Clock::now();
        ++g.turn;
        std::vector<int> mine, enemies;
        std::unordered_map<int, int> shipIndex;
        std::unordered_map<int, int> planetIndex;
        for (int i = 0; i < static_cast<int>(g.ships.size()); ++i) {
            shipIndex[g.ships[i].id + g.ships[i].owner * 1000000] = i;
            if (g.ships[i].owner == g.me) mine.push_back(i);
            else enemies.push_back(i);
        }
        for (int i = 0; i < static_cast<int>(g.planets.size()); ++i) planetIndex[g.planets[i].id] = i;

        std::vector<int> freeShips;
        std::vector<int> vulnerable;
        for (int i : mine) {
            if (g.ships[i].status == 0) freeShips.push_back(i);
            else vulnerable.push_back(i);
        }

        // Nearest hostile pressure around each friendly ship and productive planet.
        std::unordered_map<int, int> threatCount;
        std::unordered_map<int, double> nearestThreat;
        for (const Planet& p : g.planets) {
            if (p.owner != g.me) continue;
            int count = 0;
            double nearest = 1e9;
            for (int ei : enemies) {
                if (g.ships[ei].status != 0) continue;
                double d = dist(g.ships[ei].p, p.p) - p.radius;
                nearest = std::min(nearest, d);
                if (d < 22) ++count;
            }
            threatCount[p.id] = count;
            nearestThreat[p.id] = nearest;
        }

        int economyQuota = freeShips.size();
        double aggression;
        if (g.players == 2) {
            aggression = 0.95;
            if (g.turn < 18) aggression = 0.04;
            if (mine.size() >= enemies.size() * 1.4 + 3) aggression = 0.95;
        } else {
            aggression = 0.34;
            if (g.turn < 35) aggression = 0.10;
            else if (g.turn < 60) aggression = 0.22;
            if (mine.size() >= enemies.size() * 1.4 + 3) aggression = 0.52;
        }
        if (g.planets.size() <= 4) aggression += 0.12;
        aggression = std::min(0.95, aggression);
        int desiredEconomy = static_cast<int>(std::ceil(freeShips.size() * (1.0 - aggression)));
        economyQuota = std::max(0, std::min(static_cast<int>(freeShips.size()), desiredEconomy));

        std::vector<int> ecoAssignments(freeShips.size(), 0);
        std::vector<int> planetLoad(g.planets.size(), 0);
        for (int pi = 0; pi < static_cast<int>(g.planets.size()); ++pi) {
            if (g.planets[pi].owner == g.me || g.planets[pi].owner == -1) {
                planetLoad[pi] = g.planets[pi].docked.size();
            }
        }

        std::vector<Assignment> assignments;
        assignments.reserve(freeShips.size());
        std::vector<char> assigned(g.ships.size(), 0);
        std::vector<int> targetLoad(g.ships.size(), 0);
        int ecoUsed = 0;

        // Defend threatened docked ships first; these attackers are often free kills.
        for (int si : freeShips) {
            const Ship& s = g.ships[si];
            double best = 25;
            int target = -1;
            for (int ei : enemies) {
                const Ship& e = g.ships[ei];
                double d = dist(s.p, e.p);
                if (d > 32) continue;
                int threatened = 0;
                for (int vi : vulnerable) {
                    if (dist(e.p, g.ships[vi].p) < 12) ++threatened;
                }
                double value = threatened * 85 - d * 2 + (e.status ? 35 : 0);
                value -= targetLoad[ei] * 75;
                if (value > best) { best = value; target = ei; }
            }
            if (target >= 0) {
                assignments.push_back({si, 1, target, best});
                assigned[si] = 1;
                ++targetLoad[target];
            }
        }

        // Global greedy economic matching avoids sending the whole fleet to one planet.
        while (ecoUsed < economyQuota) {
            Assignment best;
            for (int si : freeShips) {
                if (assigned[si]) continue;
                const Ship& s = g.ships[si];
                for (int pi = 0; pi < static_cast<int>(g.planets.size()); ++pi) {
                    const Planet& p = g.planets[pi];
                    if (p.owner != -1 && p.owner != g.me) continue;
                    if (planetLoad[pi] >= p.spots) continue;
                    double d = dist(s.p, p.p) - p.radius;
                    double value = 240 + p.spots * 16 - d * 4.2;
                    if (p.owner == g.me) value -= 25;
                    if (g.turn < 15) value += 120;
                    if (threatCount[p.id] > 0) value -= 55 * threatCount[p.id];
                    if (value > best.score) best = {si, 0, pi, value};
                }
            }
            if (best.ship < 0) break;
            assignments.push_back(best);
            assigned[best.ship] = 1;
            ++planetLoad[best.target];
            ++ecoUsed;
        }

        // Remaining ships attack vulnerable docked fleets, then hunt with local superiority.
        for (int si : freeShips) {
            if (assigned[si]) continue;
            const Ship& s = g.ships[si];
            Assignment best;
            for (int ei : enemies) {
                const Ship& e = g.ships[ei];
                double d = dist(s.p, e.p);
                int friendlyNear = 0, enemyNear = 0;
                for (int mi : mine) {
                    if (g.ships[mi].status == 0 && dist(g.ships[mi].p, e.p) < 14) ++friendlyNear;
                }
                for (int oi : enemies) {
                    if (g.ships[oi].status == 0 && dist(g.ships[oi].p, e.p) < 14) ++enemyNear;
                }
                double value = 125 - d * 2.4 + (e.status != 0 ? 105 : 0);
                value += (friendlyNear - enemyNear) * 19;
                value += (255 - e.hp) * 0.14;
                value -= targetLoad[ei] * 16;
                if (d > 65 && e.status == 0) value -= (d - 65) * 2;
                if (value > best.score) best = {si, 1, ei, value};
            }
            if (best.ship >= 0) {
                assignments.push_back(best);
                ++targetLoad[best.target];
            } else {
                // With no enemies, fill remaining productive capacity.
                double bs = -1e9;
                int bp = -1;
                for (int pi = 0; pi < static_cast<int>(g.planets.size()); ++pi) {
                    const Planet& p = g.planets[pi];
                    if ((p.owner == -1 || p.owner == g.me) && planetLoad[pi] < p.spots) {
                        double v = 100 - dist(s.p, p.p) * 2;
                        if (v > bs) { bs = v; bp = pi; }
                    }
                }
                if (bp >= 0) {
                    assignments.push_back({si, 0, bp, bs});
                    ++planetLoad[bp];
                }
            }
        }

        std::stable_sort(assignments.begin(), assignments.end(), [](const Assignment& a, const Assignment& b) {
            if ((a.kind == 0) != (b.kind == 0)) return a.kind == 0;
            return a.ship < b.ship;
        });
        std::vector<Move> moves;
        std::vector<Move> planned;
        moves.reserve(assignments.size());

        for (const Assignment& a : assignments) {
            const Ship& s = g.ships[a.ship];
            if (a.kind == 0) {
                const Planet& p = g.planets[a.target];
                if (dist(s.p, p.p) <= p.radius + 4.5 + EPS) {
                    Move m;
                    m.type = 2; m.ship = s.id; m.arg1 = p.id; m.start = m.end = s.p;
                    moves.push_back(m);
                    planned.push_back(m);
                    continue;
                }
            }

            Vec targetPoint;
            double desiredRange = 0;
            bool combat = a.kind == 1;
            int targetShip = combat ? a.target : -1;
            if (combat) {
                const Ship& e = g.ships[targetShip];
                Vec away = s.p - e.p;
                double d = std::sqrt(norm2(away));
                if (d < EPS) away = {1, 0}, d = 1;
                desiredRange = 4.35;
                targetPoint = e.p + away * (desiredRange / d);
            } else {
                const Planet& p = g.planets[a.target];
                Vec toward = s.p - p.p;
                double d = std::sqrt(norm2(toward));
                if (d < EPS) toward = {1, 0}, d = 1;
                targetPoint = p.p + toward * ((p.radius + 3.9) / d);
            }

            // Tactical retreat only when badly hurt and locally outnumbered.
            bool retreat = false;
            if (combat && s.hp <= 100 && g.ships[targetShip].status == 0) {
                int ef = 0, ff = 0;
                for (int ei : enemies) if (dist(g.ships[ei].p, s.p) < 11) ++ef;
                for (int mi : mine) if (g.ships[mi].status == 0 && dist(g.ships[mi].p, s.p) < 11) ++ff;
                retreat = ef > ff + 1;
                if (retreat) {
                    Vec away = s.p - g.ships[targetShip].p;
                    double d = std::sqrt(norm2(away));
                    targetPoint = s.p + away * (12.0 / std::max(d, 0.1));
                    desiredRange = 8.0;
                }
            }

            Vec delta = targetPoint - s.p;
            double distance = std::sqrt(norm2(delta));
            double baseAngle = std::atan2(delta.y, delta.x);
            if (distance < 0.25 && !retreat) {
                Move m;
                m.type = 1; m.ship = s.id; m.arg1 = 0; m.arg2 = 0; m.start = m.end = s.p;
                moves.push_back(m); planned.push_back(m);
                continue;
            }

            static constexpr std::array<double, 15> offsets = {0, 12, -12, 25, -25, 42, -42, 65, -65, 90, -90, 125, -125, 155, -155};
            static constexpr std::array<int, 4> speeds = {7, 5, 3, 1};
            Move bestMove;
            bestMove.type = 1; bestMove.ship = s.id; bestMove.arg1 = 0; bestMove.arg2 = 0; bestMove.start = bestMove.end = s.p;
            double bestCost = 1e100;
            for (double offset : offsets) {
                int angle = static_cast<int>(std::lround((baseAngle + offset * PI / 180.0) * 180.0 / PI));
                angle %= 360; if (angle < 0) angle += 360;
                double rad = angle * PI / 180.0;
                for (int speed : speeds) {
                    if (combat && !retreat && dist(s.p, g.ships[targetShip].p) < 5.2 && speed > 1) continue;
                    int actualSpeed = speed;
                    if (!combat && distance < speed && distance >= 0.25) actualSpeed = std::max(1, static_cast<int>(distance));
                    if (combat && distance < speed && distance > 1.0) actualSpeed = std::max(1, static_cast<int>(distance));
                    Vec end = {s.p.x + std::cos(rad) * actualSpeed, s.p.y + std::sin(rad) * actualSpeed};
                    double cost = offset == 0 ? 0 : std::abs(offset) * 0.055;
                    cost += dist(end, targetPoint) * (combat ? 1.8 : 2.8);
                    cost += (7 - actualSpeed) * (combat ? 0.08 : 0.32);
                    if (end.x < 0.55 || end.y < 0.55 || end.x > g.width - 0.55 || end.y > g.height - 0.55) cost += 100000;

                    for (int pi = 0; pi < static_cast<int>(g.planets.size()); ++pi) {
                        const Planet& p = g.planets[pi];
                        double clearance = p.radius + 0.57;
                        double md = segmentDistance(s.p, end, p.p);
                        if (md < clearance) cost += 200000 + (clearance - md) * 1000;
                        else if (md < clearance + 0.4) cost += 40;
                    }
                    for (int mi : mine) {
                        if (mi == a.ship) continue;
                        const Ship& o = g.ships[mi];
                        double md = segmentDistance(s.p, end, o.p);
                        if (md < 1.08) cost += o.status != 0 ? 150000 : 100000;
                    }
                    for (const Move& pm : planned) {
                        if (pm.type == 2) {
                            double md = segmentDistance(s.p, end, pm.end);
                            if (md < 1.08) cost += 150000;
                        } else {
                            double md = segmentsDistance(s.p, end, pm.start, pm.end);
                            if (md < 1.02) cost += 150000;
                            double de = dist(end, pm.end);
                            if (de < 1.04) cost += 150000;
                        }
                    }
                    if (combat) {
                        double enemyDist = dist(end, g.ships[targetShip].p);
                        if (enemyDist < 1.12) cost += 80000;
                        if (!retreat) cost += std::abs(enemyDist - desiredRange) * 1.5;
                        int exposed = 0;
                        for (int ei : enemies) {
                            if (dist(end, g.ships[ei].p) < 5.1) ++exposed;
                        }
                        cost += std::max(0, exposed - 1) * 4.0;
                        if (s.hp <= 70) cost += exposed * 8;
                    } else {
                        for (int ei : enemies) {
                            double ed = dist(end, g.ships[ei].p);
                            if (ed < 1.1) cost += 60000;
                            else if (ed < 5 && g.ships[ei].status == 0) cost += (5 - ed) * 4;
                        }
                    }
                    if (cost < bestCost) {
                        bestCost = cost;
                        bestMove.arg1 = actualSpeed;
                        bestMove.arg2 = angle;
                        bestMove.end = end;
                    }
                }
            }
            moves.push_back(bestMove);
            planned.push_back(bestMove);
            if (Clock::now() - started > std::chrono::milliseconds(1450)) {
                // Preserve a generous engine/communication margin on unusually large fleets.
                for (const Assignment& rest : assignments) {
                    if (rest.ship == a.ship) continue;
                    bool done = false;
                    for (const Move& m : moves) if (m.ship == g.ships[rest.ship].id) { done = true; break; }
                    if (!done) {
                        Move m; m.type = 1; m.ship = g.ships[rest.ship].id; m.start = m.end = g.ships[rest.ship].p;
                        moves.push_back(m);
                    }
                }
                break;
            }
        }

        for (const Move& m : moves) {
            if (m.type == 1) std::cout << "t " << m.ship << ' ' << m.arg1 << ' ' << m.arg2 << ' ';
            else if (m.type == 2) std::cout << "d " << m.ship << ' ' << m.arg1 << ' ';
        }
        std::cout << std::endl;
    }
    return 0;
}
