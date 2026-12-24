#include <algorithm>
#include <cmath>
#include <cstdlib>
#include <iostream>
#include <limits>
#include <map>
#include <set>
#include <sstream>
#include <string>
#include <unordered_map>
#include <vector>

// A self-contained Halite II bot.  The protocol is deliberately kept in this
// file so run.sh has no dependency on the starter-kit directory.
struct Ship {
    int id = 0;
    int owner = -1;
    double x = 0, y = 0, vx = 0, vy = 0;
    int hp = 255;
    int status = 0; // 0 undocked, 1 docking, 2 docked, 3 undocking
    int planet = -1;
    int progress = 0;
    int cooldown = 0;
};

struct Planet {
    int id = 0;
    double x = 0, y = 0, radius = 0;
    int hp = 0;
    int spots = 0;
    int current = 0;
    int remaining = 0;
    bool owned = false;
    int owner = -1;
    std::vector<int> docked;
};

struct State {
    int myId = -1;
    int width = 0, height = 0;
    std::vector<Ship> ships;
    std::vector<Planet> planets;
};

static double dist(double x1, double y1, double x2, double y2) {
    double dx = x1 - x2, dy = y1 - y2;
    return std::sqrt(dx * dx + dy * dy);
}

static double angleTo(double x1, double y1, double x2, double y2) {
    double a = std::atan2(y2 - y1, x2 - x1) * 180.0 / M_PI;
    if (a < 0) a += 360.0;
    return a;
}

// Distance from a circle to a segment, used for inexpensive pathfinding.
static bool segmentHitsCircle(double x1, double y1, double x2, double y2,
                              double cx, double cy, double radius) {
    double dx = x2 - x1, dy = y2 - y1;
    double a = dx * dx + dy * dy;
    if (a < 1e-12) return dist(x1, y1, cx, cy) <= radius;
    double t = ((cx - x1) * dx + (cy - y1) * dy) / a;
    t = std::max(0.0, std::min(1.0, t));
    double px = x1 + t * dx, py = y1 + t * dy;
    return dist(px, py, cx, cy) <= radius;
}

static State parseState(const std::string& line, int myId, int width, int height) {
    State s;
    s.myId = myId;
    s.width = width;
    s.height = height;
    std::stringstream in(line);
    int players = 0;
    in >> players;
    for (int p = 0; p < players; ++p) {
        int owner = -1, count = 0;
        in >> owner >> count;
        for (int j = 0; j < count; ++j) {
            Ship ship;
            ship.owner = owner;
            in >> ship.id >> ship.x >> ship.y >> ship.hp >> ship.vx >> ship.vy
               >> ship.status >> ship.planet >> ship.progress >> ship.cooldown;
            s.ships.push_back(ship);
        }
    }
    int planets = 0;
    in >> planets;
    for (int j = 0; j < planets; ++j) {
        Planet planet;
        int owned = 0, owner = -1, dockedCount = 0;
        in >> planet.id >> planet.x >> planet.y >> planet.hp >> planet.radius
           >> planet.spots >> planet.current >> planet.remaining >> owned >> owner
           >> dockedCount;
        planet.owned = owned != 0;
        planet.owner = owner;
        for (int k = 0; k < dockedCount; ++k) {
            int id = -1;
            in >> id;
            planet.docked.push_back(id);
        }
        s.planets.push_back(planet);
    }
    return s;
}

class Bot {
public:
    Bot() : turn_(0), width_(0), height_(0), myId_(-1) {}

    void initialize(int myId, int width, int height) {
        myId_ = myId;
        width_ = width;
        height_ = height;
    }

    std::string commands(const State& s) {
        ++turn_;
        std::vector<Ship> mine;
        std::vector<Ship> enemies;
        for (const Ship& ship : s.ships) {
            if (ship.owner == myId_) mine.push_back(ship);
            else enemies.push_back(ship);
        }

        // Remember targets between turns.  This prevents ships from oscillating
        // between two equally good planets as the map changes.
        for (const Ship& ship : mine) {
            if (ship.status != 0) continue;
            auto it = target_.find(ship.id);
            if (it != target_.end()) {
                const Planet* p = planetById(s, it->second);
                if (p == nullptr || (p->owned && p->owner == myId_)) {
                    target_.erase(it);
                }
            }
        }

        // Assign mobile ships to planets.  A small assignment penalty spreads
        // the initial fleet instead of sending all three ships to one planet.
        std::unordered_map<int, int> assigned;
        for (const Planet& p : s.planets) assigned[p.id] = 0;
        std::vector<Ship> mobile;
        for (const Ship& ship : mine) if (ship.status == 0) mobile.push_back(ship);
        std::sort(mobile.begin(), mobile.end(), [](const Ship& a, const Ship& b) {
            return a.id < b.id;
        });
        for (const Ship& ship : mobile) {
            const Planet* best = nullptr;
            double bestScore = std::numeric_limits<double>::infinity();
            for (const Planet& p : s.planets) {
                // Do not send mobile ships to our own production planets.
                if (p.owned && p.owner == myId_) continue;
                double d = dist(ship.x, ship.y, p.x, p.y);
                double score = d + 18.0 * assigned[p.id];
                if (!p.owned) score -= 12.0; // neutral expansion first
                if (p.owned && p.owner != myId_) score += 8.0;
                // Prefer a planet with a weak garrison when attacking.
                if (p.owned && p.owner != myId_) {
                    int garrison = 0;
                    for (int id : p.docked) {
                        const Ship* e = shipById(s, id);
                        if (e != nullptr) garrison += e->hp;
                    }
                    score -= std::min(20.0, garrison / 40.0);
                }
                if (score < bestScore) {
                    bestScore = score;
                    best = &p;
                }
            }
            if (best != nullptr) {
                target_[ship.id] = best->id;
                assigned[best->id]++;
            }
        }

        // If a ship is close to an enemy, attack the nearest enemy ship.  This
        // is useful both for capturing planets and for defending production.
        for (const Ship& ship : mobile) {
            const Ship* nearest = nullptr;
            double nearestD = 18.0;
            for (const Ship& e : enemies) {
                double d = dist(ship.x, ship.y, e.x, e.y);
                if (d < nearestD) {
                    nearestD = d;
                    nearest = &e;
                }
            }
            if (nearest != nullptr) {
                target_[ship.id] = -nearest->id - 1; // negative means ship target
            }
        }

        std::vector<std::string> out;
        int ownedPlanets = 0;
        int dockedCount = 0;
        for (const Planet& p : s.planets) {
            if (p.owned && p.owner == myId_) {
                ++ownedPlanets;
                for (int id : p.docked) {
                    const Ship* ship = shipById(s, id);
                    if (ship != nullptr && ship->status == 2) ++dockedCount;
                }
            }
        }
        int mobileCount = (int)mobile.size();

        // Keep production alive, but periodically release surplus docked ships
        // so the fleet can contest other planets.  Never release the last ship
        // on a planet.
        if (ownedPlanets > 0 && mobileCount == 0 && dockedCount > ownedPlanets) {
            for (const Planet& p : s.planets) {
                if (!p.owned || p.owner != myId_) continue;
                int fullyDocked = 0;
                for (int id : p.docked) {
                    const Ship* ship = shipById(s, id);
                    if (ship != nullptr && ship->status == 2) ++fullyDocked;
                }
                if (fullyDocked > 1) {
                    for (int id : p.docked) {
                        const Ship* ship = shipById(s, id);
                        if (ship != nullptr && ship->status == 2) {
                            out.push_back("u " + std::to_string(id));
                            break;
                        }
                    }
                    break;
                }
            }
        }

        for (const Ship& ship : mine) {
            if (ship.status != 0) continue;
            auto it = target_.find(ship.id);
            if (it == target_.end()) continue;
            int targetId = it->second;
            if (targetId < 0) {
                const Ship* enemy = shipById(s, -targetId - 1);
                if (enemy != nullptr) {
                    double d = dist(ship.x, ship.y, enemy->x, enemy->y);
                    // Approach at a controlled speed; automatic weapons do the
                    // damage, while a lower speed reduces accidental collisions.
                    int speed = d < 12 ? 3 : 5;
                    out.push_back(thrust(ship, enemy->x, enemy->y, speed, s, -1));
                    continue;
                }
            }
            const Planet* p = planetById(s, targetId);
            if (p == nullptr) continue;
            double d = dist(ship.x, ship.y, p->x, p->y);
            if (d <= p->radius + 4.5) {
                out.push_back("d " + std::to_string(ship.id) + " " + std::to_string(p->id));
                continue;
            }
            double tx = p->x, ty = p->y;
            double a = angleTo(p->x, p->y, ship.x, ship.y);
            double r = p->radius + 3.0;
            tx = p->x + r * std::cos(a * M_PI / 180.0);
            ty = p->y + r * std::sin(a * M_PI / 180.0);
            int speed = d < 14 ? 4 : 7;
            out.push_back(thrust(ship, tx, ty, speed, s, p->id));
        }

        std::ostringstream result;
        for (size_t i = 0; i < out.size(); ++i) {
            if (i) result << ' ';
            result << out[i];
        }
        return result.str();
    }

private:
    int turn_;
    int width_, height_, myId_;
    std::unordered_map<int, int> target_;

    static const Planet* planetById(const State& s, int id) {
        for (const Planet& p : s.planets) if (p.id == id) return &p;
        return nullptr;
    }
    static const Ship* shipById(const State& s, int id) {
        for (const Ship& ship : s.ships) if (ship.id == id) return &ship;
        return nullptr;
    }

    static std::string thrust(const Ship& ship, double tx, double ty, int speed,
                              const State& s, int ignorePlanet) {
        double d = dist(ship.x, ship.y, tx, ty);
        if (d < 1.0) speed = 0;
        else speed = std::min(speed, (int)d);
        double baseAngle = angleTo(ship.x, ship.y, tx, ty);
        // Try small angular corrections around the direct path.  Planets are
        // solid obstacles; ships are intentionally not treated as obstacles.
        for (int correction = 0; correction <= 90; ++correction) {
            int sign = correction == 0 ? 1 : (correction & 1 ? 1 : -1);
            int magnitude = correction == 0 ? 0 : (correction + 1) / 2;
            double a = (baseAngle + sign * magnitude) * M_PI / 180.0;
            double ex = ship.x + std::cos(a) * std::max(d, 1.0);
            double ey = ship.y + std::sin(a) * std::max(d, 1.0);
            bool blocked = false;
            for (const Planet& p : s.planets) {
                if (p.id == ignorePlanet) continue;
                if (segmentHitsCircle(ship.x, ship.y, ex, ey, p.x, p.y, p.radius + 0.65)) {
                    blocked = true;
                    break;
                }
            }
            if (!blocked) {
                int angle = (int)std::lround(baseAngle + sign * magnitude);
                angle %= 360;
                if (angle < 0) angle += 360;
                std::ostringstream cmd;
                cmd << "t " << ship.id << ' ' << speed << ' ' << angle;
                return cmd.str();
            }
        }
        std::ostringstream cmd;
        cmd << "t " << ship.id << " 0 " << (int)std::lround(baseAngle);
        return cmd.str();
    }
};

int main() {
    std::ios::sync_with_stdio(false);
    std::cin.tie(nullptr);

    std::string line;
    if (!std::getline(std::cin, line)) return 0;
    int myId = std::stoi(line);
    if (!std::getline(std::cin, line)) return 0;
    std::stringstream dimensions(line);
    int width = 0, height = 0;
    dimensions >> width >> height;
    if (!std::getline(std::cin, line)) return 0; // initial map

    std::cout << "Nebula" << std::endl;
    Bot bot;
    bot.initialize(myId, width, height);
    while (std::getline(std::cin, line)) {
        if (line.empty()) continue;
        State state = parseState(line, myId, width, height);
        std::cout << bot.commands(state) << std::endl;
    }
    return 0;
}
