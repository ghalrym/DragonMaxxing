#include <algorithm>
#include <array>
#include <charconv>
#include <chrono>
#include <cmath>
#include <cstdlib>
#include <iostream>
#include <limits>
#include <numbers>
#include <string>
#include <unordered_map>
#include <utility>
#include <vector>

namespace {
using Clock = std::chrono::steady_clock;
constexpr double maxSpeed = 7;
constexpr double weaponRange = 5;
constexpr double infinity = std::numeric_limits<double>::infinity();

struct Vec {
    double x = 0;
    double y = 0;

    Vec operator+(Vec other) const { return {x + other.x, y + other.y}; }
    Vec operator-(Vec other) const { return {x - other.x, y - other.y}; }
    Vec operator*(double factor) const { return {x * factor, y * factor}; }
    double dot(Vec other) const { return x * other.x + y * other.y; }
    double squared() const { return dot(*this); }
    double length() const { return std::sqrt(squared()); }
    Vec unit() const { return *this * (1.0 / std::max(1e-9, length())); }
};

double distance(Vec a, Vec b) { return (a - b).length(); }

double closestSquared(Vec difference, Vec relativeVelocity) {
    double projection = -difference.dot(relativeVelocity);
    if (projection <= 0) return difference.squared();
    double speedSquared = relativeVelocity.squared();
    if (projection >= speedSquared) return (difference + relativeVelocity).squared();
    return (difference + relativeVelocity * (projection / speedSquared)).squared();
}

struct Ship {
    int id;
    int owner;
    Vec pos;
    int health;
    int status;
    int planet;
    int progress;
    int cooldown;
    Vec recentVelocity;
};

struct Planet {
    int id;
    Vec pos;
    double radius;
    int slots;
    int production;
    int owner;
    int occupants;
    double threatDistance = infinity;
    double threat = 0;
    double support = 0;
};

struct Scanner {
    const char* next;
    const char* end;

    template <typename T>
    T read() {
        while (next != end && *next == ' ') ++next;
        T value{};
        next = std::from_chars(next, end, value).ptr;
        return value;
    }

    Vec point() { return {read<double>(), read<double>()}; }
};

class ShipGrid {
public:
    ShipGrid(int width, int height)
        : columns(width / cellSize + 1), rows(height / cellSize + 1),
          cells(columns * rows) {}

    void add(Vec point, int index) {
        cells[row(point.y) * columns + column(point.x)].push_back(index);
    }

    template <typename Visit>
    void visit(Vec point, double radius, Visit visitShip) const {
        int left = column(point.x - radius), right = column(point.x + radius);
        int top = row(point.y - radius), bottom = row(point.y + radius);
        for (int y = top; y <= bottom; ++y) {
            for (int x = left; x <= right; ++x) {
                for (int index : cells[y * columns + x]) visitShip(index);
            }
        }
    }

private:
    static constexpr int cellSize = 16;
    int columns;
    int rows;
    std::vector<std::vector<int>> cells;

    int column(double x) const { return std::clamp(static_cast<int>(x / cellSize), 0, columns - 1); }
    int row(double y) const { return std::clamp(static_cast<int>(y / cellSize), 0, rows - 1); }
};

struct Plan {
    Vec goal;
    Vec velocity;
    int dock = -1;
    int target = -1;
    bool undock = false;
    bool retreat = false;
    bool preserve = false;
    double priority = 0;
};

struct Move {
    int angle = 0;
    int speed = 0;
    double score = -infinity;
};

struct LocalThreat {
    const Ship* ship;
    std::array<Vec, 4> velocities;
    double cover;
    double range;
};

struct Nearby {
    std::vector<int> obstacles;
    std::vector<const Planet*> planets;
    std::vector<LocalThreat> threats;
};

struct Parameters {
    double dockCaution = 1;
    double aggression = 1;
    double growth = 1;
    double expansion = 1;
};

double environmentValue(const char* key, double defaultValue) {
    const char* value = std::getenv(key);
    if (!value) return defaultValue;
    return std::clamp(std::atof(value), 0.5, 1.8);
}

class Bot {
public:
    Bot(int self, int width, int height, bool timing)
        : me(self), width(width), height(height), timing(timing) {
        for (int angle = 0; angle < 360; ++angle) {
            double radians = angle * std::numbers::pi / 180;
            bearings[angle] = {std::cos(radians), std::sin(radians)};
        }
    }

    void turn(const std::string& frame, Clock::time_point start) {
        ++turnNumber;
        ShipGrid grid(width, height);
        readFrame(frame, grid);
        plans.assign(ships.size(), {});
        profilePlanets(grid);
        assignDocking(grid);
        assignCombat(grid);

        std::vector<int> flying;
        for (int index : fleet) {
            if (ships[index].status == 0 && plans[index].dock < 0) flying.push_back(index);
        }
        std::stable_sort(flying.begin(), flying.end(), [&](int a, int b) {
            return plans[a].priority > plans[b].priority;
        });

        std::string commands;
        for (int index : flying) {
            auto elapsed = Clock::now() - start;
            if (elapsed >= std::chrono::milliseconds(1450)) break;
            bool detailed = elapsed < std::chrono::milliseconds(1050);
            Move move = navigate(index, grid, detailed);
            plans[index].velocity = bearings[move.angle] * move.speed;
            if (move.speed) {
                append(commands, 't', ships[index].id, move.speed);
                commands += ' ' + std::to_string(move.angle);
            }
        }
        for (int index : fleet) {
            const Plan& plan = plans[index];
            if (plan.dock >= 0) append(commands, 'd', ships[index].id, plan.dock);
            if (plan.undock) append(commands, 'u', ships[index].id);
        }
        std::cout << commands << '\n' << std::flush;
        if (timing) {
            double ms = std::chrono::duration<double, std::milli>(Clock::now() - start).count();
            std::cerr << "VESPER_TURN " << turnNumber << ' ' << ships.size() << ' ' << ms << '\n';
        }
    }

private:
    int me;
    int width;
    int height;
    bool timing;
    int turnNumber = 0;
    int dockedCount = 0;
    int activeEnemies = 0;
    std::array<Vec, 360> bearings;
    Parameters parameters;
    std::vector<Ship> ships;
    std::vector<Planet> planets;
    std::vector<int> fleet;
    std::vector<int> enemies;
    std::vector<Plan> plans;
    std::vector<double> defenseUrgency;
    std::unordered_map<int, Vec> lastEnemyPositions;
    std::unordered_map<int, int> previousClaims;

    static void append(std::string& commands, char type, int id, int argument = -1) {
        if (!commands.empty()) commands += ' ';
        commands += type;
        commands += ' ' + std::to_string(id);
        if (argument >= 0) commands += ' ' + std::to_string(argument);
    }

    void readFrame(const std::string& frame, ShipGrid& grid) {
        ships.clear();
        planets.clear();
        fleet.clear();
        enemies.clear();
        activeEnemies = 0;
        dockedCount = 0;
        std::unordered_map<int, Vec> positions;
        Scanner input{frame.data(), frame.data() + frame.size()};
        int players = input.read<int>();
        if (turnNumber == 1) {
            bool duel = players == 2;
            parameters.dockCaution = environmentValue("VESPER_DOCK_CAUTION", duel ? 0.92 : 1);
            parameters.aggression = environmentValue("VESPER_AGGRESSION", duel ? 1.38 : 1.23);
            parameters.growth = environmentValue("VESPER_GROWTH", duel ? 1.05 : 0.91);
            parameters.expansion = environmentValue("VESPER_EXPANSION", 1.55);
        }
        for (int player = 0; player < players; ++player) {
            int owner = input.read<int>();
            int count = input.read<int>();
            if (owner != me && count) ++activeEnemies;
            for (int slot = 0; slot < count; ++slot) {
                Ship ship{};
                ship.id = input.read<int>();
                ship.owner = owner;
                ship.pos = input.point();
                ship.health = input.read<int>();
                input.point();  // The velocity fields are deprecated in the protocol.
                ship.status = input.read<int>();
                ship.planet = input.read<int>();
                ship.progress = input.read<int>();
                ship.cooldown = input.read<int>();
                int index = static_cast<int>(ships.size());
                if (owner == me) {
                    fleet.push_back(index);
                    if (ship.status) ++dockedCount;
                } else {
                    enemies.push_back(index);
                    positions.emplace(ship.id, ship.pos);
                    auto previous = lastEnemyPositions.find(ship.id);
                    if (ship.status == 0 && previous != lastEnemyPositions.end()) {
                        Vec recent = ship.pos - previous->second;
                        if (recent.squared() <= 49.1) ship.recentVelocity = recent;
                    }
                }
                grid.add(ship.pos, index);
                ships.push_back(ship);
            }
        }
        lastEnemyPositions.swap(positions);

        int planetCount = input.read<int>();
        for (int index = 0; index < planetCount; ++index) {
            Planet planet{};
            planet.id = input.read<int>();
            planet.pos = input.point();
            input.read<int>();  // Health.
            planet.radius = input.read<double>();
            planet.slots = input.read<int>();
            planet.production = input.read<int>();
            input.read<int>();  // Resources.
            bool owned = input.read<int>() != 0;
            int owner = input.read<int>();
            planet.owner = owned ? owner : -1;
            planet.occupants = input.read<int>();
            for (int slot = 0; slot < planet.occupants; ++slot) input.read<int>();
            planets.push_back(planet);
        }
    }

    void profilePlanets(const ShipGrid& grid) {
        defenseUrgency.assign(ships.size(), 0);
        for (Planet& planet : planets) {
            if (planet.owner >= 0 && planet.owner != me) continue;
            double frontier = planet.radius + 4.5;
            grid.visit(planet.pos, frontier + 48, [&](int index) {
                const Ship& ship = ships[index];
                double range = distance(ship.pos, planet.pos) - frontier;
                if (ship.owner == me) {
                    if (ship.status == 0) {
                        planet.support += std::clamp((29 - range) / 21, 0.0, 1.0);
                    }
                    return;
                }
                if (ship.status != 0 && !(ship.status == 3 && ship.progress < 3)) return;
                planet.threatDistance = std::min(planet.threatDistance, range);
                planet.threat += std::clamp((36 - range) / 22, 0.0, 1.0);
                if (planet.owner == me && planet.occupants && range < 30) {
                    double value = std::clamp((30 - range) * 0.39 + planet.occupants, 0.0, 13.0);
                    defenseUrgency[index] = std::max(defenseUrgency[index], value);
                }
            });
        }
    }

    void assignDocking(const ShipGrid& grid) {
        struct Claim {
            double cost;
            int ship;
            int planet;
        };
        std::vector<Claim> claims;
        std::vector<int> available(planets.size());
        std::vector<int> committed(planets.size());
        int maxTurns = std::min(300, static_cast<int>(100 + std::sqrt(width * height)));
        if (turnNumber > maxTurns - 10) {
            previousClaims.clear();
            return;
        }
        double opening = std::clamp((25.0 - turnNumber) / 18, 0.0, 1.0);
        bool behind = fleet.size() < enemies.size() * (activeEnemies > 1 ? 0.27 : 0.82);
        for (std::size_t p = 0; p < planets.size(); ++p) {
            const Planet& planet = planets[p];
            if (planet.owner >= 0 && planet.owner != me) continue;
            available[p] = planet.slots - planet.occupants;
            if (available[p] <= 0) continue;
            for (int index : fleet) {
                const Ship& ship = ships[index];
                if (ship.status != 0) continue;
                double edge = distance(ship.pos, planet.pos) - planet.radius;
                double travel = std::max(0.0, edge - 4.4);
                if (travel > (behind ? 30 : 55) + 25 * opening) continue;

                Vec dockingPoint = planet.pos + (ship.pos - planet.pos).unit() * (planet.radius + 4);
                double localThreat = 0;
                double nearest = infinity;
                if (planet.threatDistance < 45) {
                    grid.visit(dockingPoint, 58, [&](int enemyIndex) {
                        const Ship& enemy = ships[enemyIndex];
                        if (enemy.owner == me || enemy.status != 0) return;
                        double range = distance(dockingPoint, enemy.pos);
                        nearest = std::min(nearest, range);
                        localThreat += std::clamp((39 - range) / 20, 0.0, 1.0);
                    });
                }
                double buffer = (24 + 6 * opening + std::min(8.0, travel * 0.19))
                                * parameters.dockCaution;
                double defenders = planet.support - 1 - planet.occupants * 0.15;
                if (nearest < 12 * parameters.dockCaution) continue;
                if (nearest < buffer && defenders < localThreat * 1.7 + 0.75) continue;
                if (planet.threat > 1.25 && defenders < planet.threat * 0.8) continue;

                double traffic = planet.threat * 3 + localThreat * 6;
                double value = (2.5 * std::min(planet.slots, 8)
                                + 0.15 * std::min(planet.slots, 16)) / parameters.expansion;
                double production = planet.owner == me ? 2.5 + planet.production * 0.045 : 0;
                double newPlanet = planet.owner == -1 && opening < 0.5 ? 4 * parameters.expansion : 0;
                double immediate = edge <= 4.47 ? 10 * (parameters.expansion - 1) : 0;
                auto previous = previousClaims.find(ship.id);
                double continuity = previous != previousClaims.end() && previous->second == planet.id ? 5.5 : 0;
                double cost = travel + traffic + 0.018 * distance(planet.pos, {width * 0.5, height * 0.5})
                              - value - production - newPlanet - continuity - immediate;
                if (behind && turnNumber > 15 && travel > 10) cost += 9;
                claims.push_back({cost, index, static_cast<int>(p)});
            }
        }

        std::stable_sort(claims.begin(), claims.end(), [](const Claim& a, const Claim& b) {
            return a.cost < b.cost;
        });
        previousClaims.clear();
        int projectedDockers = dockedCount;
        int maxDockers = turnNumber < 12 && fleet.size() <= 3
            ? static_cast<int>(fleet.size())
            : std::max(3, static_cast<int>(fleet.size() * std::min(0.86, 0.63 * parameters.growth)));
        int remaining = std::max(0, maxDockers - projectedDockers);
        for (const Claim& claim : claims) {
            if (remaining <= 0) break;
            if (!available[claim.planet] || previousClaims.contains(ships[claim.ship].id)) continue;
            const Ship& ship = ships[claim.ship];
            const Planet& planet = planets[claim.planet];
            if (planet.threatDistance < 32) {
                double guards = planet.support - committed[claim.planet] - 1;
                if (guards < planet.threat * 1.25 && planet.threatDistance < 23) continue;
            }
            Plan& plan = plans[claim.ship];
            double separation = distance(ship.pos, planet.pos) - planet.radius;
            if (separation <= 4.47) plan.dock = planet.id;
            plan.goal = planet.pos + (ship.pos - planet.pos).unit() * (planet.radius + 3.5);
            plan.priority = 12 - separation * 0.18;
            previousClaims.emplace(ship.id, planet.id);
            --available[claim.planet];
            ++committed[claim.planet];
            --remaining;
        }
    }

    std::pair<double, double> localForces(int index, const ShipGrid& grid) const {
        const Ship& ship = ships[index];
        double friends = 0;
        double foes = 0;
        grid.visit(ship.pos, 30, [&](int otherIndex) {
            const Ship& other = ships[otherIndex];
            if (other.status != 0) return;
            if (other.owner == me && previousClaims.contains(other.id)) return;
            double range = distance(other.pos, ship.pos);
            double weight = std::clamp((30 - range) / 15, 0.0, 1.0);
            weight *= 0.45 + 0.55 * other.health / 255.0;
            if (other.owner == me) friends += weight;
            else foes += weight;
        });
        return {friends, foes};
    }

    Vec keepOnMap(Vec point) const {
        return {std::clamp(point.x, 0.55, width - 0.55), std::clamp(point.y, 0.55, height - 0.55)};
    }

    Vec retreatGoal(int index, const ShipGrid& grid, Vec fallback) const {
        const Ship& ship = ships[index];
        Vec away{};
        Vec rally{};
        double strength = 0;
        grid.visit(ship.pos, 34, [&](int otherIndex) {
            if (index == otherIndex) return;
            const Ship& other = ships[otherIndex];
            double range = distance(ship.pos, other.pos);
            if (other.status != 0 || range > 34) return;
            if (other.owner == me && !previousClaims.contains(other.id)) {
                if (range < 7) return;
                double weight = (34 - range) / 34;
                rally = rally + (other.pos - ship.pos).unit() * weight;
                strength += weight;
            } else if (other.owner != me && range < 25) {
                double weight = (25 - range) / 16;
                away = away + (ship.pos - other.pos).unit() * weight;
            }
        });
        Vec direction = away.unit() * 1.3;
        if (strength > 0.2) direction = direction + rally.unit() * 0.62;
        if (away.squared() < 0.001) direction = (ship.pos - fallback).unit();
        Vec center{width * 0.5, height * 0.5};
        double edge = std::min({ship.pos.x, ship.pos.y, width - ship.pos.x, height - ship.pos.y});
        if (edge < 22) direction = direction + (center - ship.pos).unit() * (0.9 * (22 - edge) / 22);
        return keepOnMap(ship.pos + direction.unit() * 24);
    }

    const Ship* chooseTarget(int index, const ShipGrid& grid, const std::vector<int>& assigned,
                             int& bestIndex) const {
        const Ship& ship = ships[index];
        double bestScore = infinity;
        auto consider = [&](int candidateIndex) {
            const Ship& candidate = ships[candidateIndex];
            if (candidate.owner == me) return;
            double range = distance(ship.pos, candidate.pos);
            double score = range;
            if (candidate.status == 0) {
                score += 7 + candidate.health * 0.034 - defenseUrgency[candidateIndex];
                if (range < 15) score -= 18 - range * 0.5;
                score += std::max(0, assigned[candidateIndex] - 3) * 2.8;
            } else {
                score -= 9 + (255 - candidate.health) * 0.025;
                score += std::max(0, assigned[candidateIndex] - 2) * 4.5;
            }
            if (score < bestScore) {
                bestScore = score;
                bestIndex = candidateIndex;
            }
        };
        grid.visit(ship.pos, 45, consider);
        if (bestScore > 27) {
            for (int candidate : enemies) consider(candidate);
        }
        return bestIndex >= 0 ? &ships[bestIndex] : nullptr;
    }

    void assignCombat(const ShipGrid& grid) {
        std::vector<int> assigned(ships.size());
        for (int index : fleet) {
            const Ship& ship = ships[index];
            Plan& plan = plans[index];
            if (ship.status != 0) {
                if (ship.status == 2 && dockedCount > 1 && turnNumber > 8) {
                    auto [friends, foes] = localForces(index, grid);
                    double nearest = infinity;
                    grid.visit(ship.pos, 24, [&](int other) {
                        if (ships[other].owner != me && ships[other].status == 0) {
                            nearest = std::min(nearest, distance(ships[other].pos, ship.pos));
                        }
                    });
                    plan.undock = nearest > 9 && nearest < 23 && foes > friends + 1.1;
                }
                continue;
            }
            if (previousClaims.contains(ship.id)) continue;
            plan.goal = {width * 0.5, height * 0.5};
            int targetIndex = -1;
            const Ship* target = chooseTarget(index, grid, assigned, targetIndex);
            if (!target) continue;
            ++assigned[targetIndex];
            plan.target = targetIndex;
            auto [friends, foes] = localForces(index, grid);
            double range = distance(ship.pos, target->pos);
            double nearestFighter = infinity;
            grid.visit(ship.pos, 28, [&](int other) {
                if (ships[other].owner != me && ships[other].status == 0) {
                    nearestFighter = std::min(nearestFighter, distance(ships[other].pos, ship.pos));
                }
            });
            double disadvantage = foes - friends * (1.05 * parameters.aggression);
            bool survival = activeEnemies > 1 && fleet.size() <= 4 && dockedCount == 0 && turnNumber > 24;
            plan.preserve = survival && (fleet.size() <= 2 || disadvantage > -0.2);
            plan.retreat = nearestFighter < 24 && (plan.preserve || disadvantage > 0.55
                || (ship.health <= 64 && disadvantage > -0.8 && nearestFighter < 13));
            if (plan.preserve && !plan.retreat) {
                plan.goal = ship.pos;
                continue;
            }
            if (plan.retreat) {
                plan.goal = retreatGoal(index, grid, target->pos);
                plan.priority = 40 - nearestFighter;
                continue;
            }

            Vec predicted = target->pos;
            if (target->status == 0 && range > 9 && range < 35) {
                Vec projection = target->recentVelocity * (range > 18 ? 0.72 : 0.44);
                predicted = keepOnMap(predicted + projection);
            }
            double standoff = target->status == 0 ? 3.75 : 4.25;
            plan.goal = predicted + (ship.pos - predicted).unit() * standoff;
            if (nearestFighter > 12 && nearestFighter < 29 && disadvantage > -1.4) {
                Vec wing{};
                double wingWeight = 0;
                Vec forward = (predicted - ship.pos).unit();
                grid.visit(ship.pos, 16, [&](int allyIndex) {
                    if (allyIndex == index) return;
                    const Ship& ally = ships[allyIndex];
                    if (ally.owner != me || ally.status != 0 || previousClaims.contains(ally.id)) return;
                    Vec offset = ally.pos - ship.pos;
                    double separation = offset.length();
                    if (offset.dot(forward) > 3 || separation > 16 || separation < 4) return;
                    double weight = (16 - separation) / 12;
                    wing = wing + offset * weight;
                    wingWeight += weight;
                });
                if (wingWeight > 0.15) {
                    plan.goal = plan.goal + wing * (0.55 / wingWeight);
                }
            }
            plan.priority = 18 - range * 0.17 + (target->status != 0 ? 2 : 0);
        }
    }

    int angleOf(Vec direction) const {
        return (static_cast<int>(std::lround(std::atan2(direction.y, direction.x)
                    * 180 / std::numbers::pi)) + 360) % 360;
    }

    Vec safeProjection(const Ship& ship, Vec velocity, const Nearby& nearby) const {
        Vec end = ship.pos + velocity;
        if (end.x < 0.55 || end.y < 0.55 || end.x > width - 0.55 || end.y > height - 0.55) {
            return {};
        }
        for (const Planet* planet : nearby.planets) {
            double radius = planet->radius + 0.51;
            if (closestSquared(ship.pos - planet->pos, velocity) < radius * radius) return {};
        }
        return velocity;
    }

    Nearby gatherNearby(int index, const ShipGrid& grid, bool detailed) const {
        const Ship& ship = ships[index];
        Nearby nearby;
        for (const Planet& planet : planets) {
            double reach = planet.radius + 23;
            if ((planet.pos - ship.pos).squared() <= reach * reach) nearby.planets.push_back(&planet);
        }
        std::vector<std::pair<double, int>> candidates;
        grid.visit(ship.pos, 21, [&](int otherIndex) {
            if (index == otherIndex) return;
            const Ship& other = ships[otherIndex];
            double squared = (other.pos - ship.pos).squared();
            if ((other.owner == me && squared < 231.1)
                || (other.owner != me && squared < 72.3)) nearby.obstacles.push_back(otherIndex);
            if (detailed && other.owner != me && squared < 375 && (other.status == 0 || squared < 151)) {
                candidates.emplace_back(squared, otherIndex);
            }
        });
        std::sort(candidates.begin(), candidates.end());
        for (std::size_t i = 0; i < std::min<std::size_t>(candidates.size(), 12); ++i) {
            auto [squared, otherIndex] = candidates[i];
            const Ship& other = ships[otherIndex];
            LocalThreat threat{&other, {}, 0, std::sqrt(squared)};
            if (other.status == 0) {
                Vec axis = (ship.pos - other.pos).unit();
                threat.velocities = {
                    Vec{}, safeProjection(other, other.recentVelocity, nearby),
                    safeProjection(other, axis * maxSpeed, nearby),
                    safeProjection(other, axis * -maxSpeed, nearby)
                };
                grid.visit(other.pos, 18, [&](int allyIndex) {
                    if (allyIndex == index) return;
                    const Ship& ally = ships[allyIndex];
                    if (ally.owner != me || ally.status != 0 || previousClaims.contains(ally.id)) return;
                    double initialRange = distance(ally.pos, other.pos);
                    double plannedRange = distance(ally.pos + plans[allyIndex].velocity, other.pos);
                    threat.cover += std::clamp((13.0 - std::min(initialRange, plannedRange)) / 7, 0.0, 1.0);
                });
            }
            nearby.threats.push_back(threat);
        }
        return nearby;
    }

    bool pathIsClear(int index, Vec velocity, const Nearby& nearby) const {
        const Ship& ship = ships[index];
        Vec end = ship.pos + velocity;
        if (end.x < 0.53 || end.y < 0.53 || end.x > width - 0.53 || end.y > height - 0.53) {
            return false;
        }
        for (const Planet* planet : nearby.planets) {
            Vec diff = ship.pos - planet->pos;
            double radius = planet->radius + 0.535;
            if (diff.squared() > (radius + maxSpeed) * (radius + maxSpeed)) continue;
            double minimum = std::min(radius * radius, diff.squared() - 1e-7);
            if (closestSquared(diff, velocity) < minimum) return false;
        }
        for (int otherIndex : nearby.obstacles) {
            const Ship& other = ships[otherIndex];
            Vec diff = ship.pos - other.pos;
            Vec relative = velocity - plans[otherIndex].velocity;
            double minimum = std::min(1.035 * 1.035, diff.squared() - 1e-7);
            if (closestSquared(diff, relative) < minimum) return false;
        }
        return true;
    }

    double combatScore(int index, Vec velocity, const Nearby& nearby) const {
        const Ship& ship = ships[index];
        const Plan& plan = plans[index];
        constexpr std::array<double, 4> weights{0.28, 0.46, 0.18, 0.08};
        double reward = 0;
        double incoming = 0;
        double collisions = 0;
        for (const LocalThreat& threat : nearby.threats) {
            const Ship& enemy = *threat.ship;
            Vec diff = ship.pos - enemy.pos;
            if (enemy.status != 0) {
                if (closestSquared(diff, velocity) <= weaponRange * weaponRange) {
                    reward += plan.target >= 0 && ships[plan.target].id == enemy.id ? 6 : 2.5;
                }
                continue;
            }

            double probability = 0;
            double collisionRisk = 0;
            for (int sample = 0; sample < static_cast<int>(weights.size()); ++sample) {
                Vec relative = velocity - threat.velocities[sample];
                double closest = closestSquared(diff, relative);
                if (closest <= weaponRange * weaponRange) probability += weights[sample];
                if (closest < 1.08) {
                    collisionRisk += (sample == 2 ? 0.4 : 1) * weights[sample];
                }
            }
            if (threat.range < 4.99) probability *= 0.28;
            double vulnerability = 1 + (enemy.health <= 64 ? 0.8 : 0);
            reward += probability * vulnerability * (1.2 + 1.45 * std::min(2.0, threat.cover));
            incoming += probability * (3.1 / (1 + 0.61 * threat.cover));
            collisions += collisionRisk * (enemy.health > ship.health * 2 ? 6 : 19);
            if (plan.retreat) {
                Vec predicted = enemy.pos + threat.velocities[1] * 0.75;
                double endRange = distance(ship.pos + velocity, predicted);
                incoming += (plan.preserve ? 0.67 : 0.43) * std::max(0.0, 17 - endRange);
            }
        }
        double healthRisk = ship.health <= 64 ? 2.7 : (ship.health <= 128 ? 1.5 : 1);
        if (plan.retreat) healthRisk *= 1.45;
        return std::min(reward, 9.0) * parameters.aggression - incoming * healthRisk - collisions;
    }

    Vec routeWaypoint(const Ship& ship, Vec goal, const Nearby& nearby) const {
        Vec direct = goal - ship.pos;
        double length = direct.length();
        if (length < 1e-6) return goal;
        const Planet* blocking = nullptr;
        double nearest = infinity;
        for (const Planet* planet : nearby.planets) {
            Vec diff = planet->pos - ship.pos;
            double radius = planet->radius + 0.97;
            double along = diff.dot(direct) / length;
            if (along <= 0 || along >= length || along > nearest) continue;
            if (closestSquared(diff, direct * -1) < radius * radius) {
                blocking = planet;
                nearest = along;
            }
        }
        if (!blocking) return goal;
        Vec offset = blocking->pos - ship.pos;
        double base = std::atan2(offset.y, offset.x);
        double radius = blocking->radius + 0.94;
        double tangentAngle = std::asin(std::min(0.996, radius / offset.length()));
        double ray = std::max(6.0, std::sqrt(std::max(0.0, offset.squared() - radius * radius)) + 6);
        double bestValue = infinity;
        Vec best = goal;
        for (double sign : {-1.0, 1.0}) {
            double bearing = base + sign * (tangentAngle + 0.085);
            Vec waypoint = ship.pos + Vec{std::cos(bearing), std::sin(bearing)} * ray;
            Vec clamped = keepOnMap(waypoint);
            double score = distance(waypoint, goal) + 3 * distance(waypoint, clamped);
            if (score < bestValue) {
                bestValue = score;
                best = clamped;
            }
        }
        return best;
    }

    Move navigate(int index, const ShipGrid& grid, bool detailed) const {
        const Ship& ship = ships[index];
        const Plan& plan = plans[index];
        Nearby nearby = gatherNearby(index, grid, detailed);
        Vec waypoint = routeWaypoint(ship, plan.goal, nearby);
        Vec direction = waypoint - ship.pos;
        int heading = angleOf(direction);
        bool tactical = !nearby.threats.empty();
        double originalDistance = direction.length();
        Move best;
        auto tryMove = [&](int speed, int offset) {
            int angle = (heading + offset + 360) % 360;
            Vec velocity = bearings[angle] * speed;
            if (speed && !pathIsClear(index, velocity, nearby)) return;
            Vec end = ship.pos + velocity;
            double progress = originalDistance - distance(end, waypoint);
            double score = progress - speed * 0.012;
            if (tactical) score += combatScore(index, velocity, nearby);
            if (score > best.score) best = {angle, speed, score};
        };
        tryMove(0, 0);
        int preferred = std::clamp(static_cast<int>(std::lround(originalDistance)), 1, 7);
        if (!tactical) {
            tryMove(preferred, 0);
            if (best.speed == preferred && preferred == 7) return best;
        }
        static constexpr std::array<int, 16> offsets{
            5, 11, 18, 26, 36, 47, 60, 74, 89, 104, 120, 136, 150, 163, 174, 180
        };
        if (tactical) {
            for (int speed : {7, 5, 3, 1}) {
                tryMove(speed, 0);
                for (int offset : offsets) {
                    if (speed < 7 && offset > 104) break;
                    tryMove(speed, offset);
                    if (offset != 180) tryMove(speed, -offset);
                }
            }
            int aroundBest = (best.angle - heading + 540) % 360 - 180;
            for (int speed = std::max(1, best.speed - 1); speed <= std::min(7, best.speed + 1); ++speed) {
                for (int offset : {-4, -2, 0, 2, 4}) tryMove(speed, aroundBest + offset);
            }
        } else {
            for (int speed = preferred; speed >= 1; --speed) {
                tryMove(speed, 0);
                for (int offset : offsets) {
                    if (offset >= 104) break;
                    tryMove(speed, offset);
                    tryMove(speed, -offset);
                }
                if (best.score >= speed - 1.02 || (best.speed && !detailed)) break;
            }
        }
        return best;
    }
};
}  // namespace

int main() {
    std::ios::sync_with_stdio(false);
    std::cin.tie(nullptr);
    int player, width, height;
    if (!(std::cin >> player >> width >> height)) return 0;
    std::cin.ignore(std::numeric_limits<std::streamsize>::max(), '\n');
    std::string frame;
    if (!std::getline(std::cin, frame)) return 0;
    Bot bot(player, width, height, std::getenv("VESPER_TIMING") != nullptr);
    std::cout << "Vesper\n" << std::flush;
    while (std::getline(std::cin, frame)) bot.turn(frame, Clock::now());
}
