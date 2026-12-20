#include "hlt/collision.hpp"
#include "hlt/hlt.hpp"
#include "hlt/util.hpp"

#include <algorithm>
#include <cmath>
#include <limits>
#include <unordered_map>
#include <unordered_set>
#include <vector>

namespace {

constexpr double kPi = 3.14159265358979323846;
constexpr double kShipClearance = 1.04;
constexpr double kPlanetFudge = 0.10;
constexpr double kAttackStandoff = 4.2;
constexpr int kMaxSpeed = hlt::constants::MAX_SPEED;

double dist(const hlt::Location& a, const hlt::Location& b) {
    return a.get_distance_to(b);
}

int clamp_speed(int speed) {
    return std::max(0, std::min(kMaxSpeed, speed));
}

hlt::Location advance(const hlt::Location& from, int thrust, int angle_deg) {
    const double rad = angle_deg * kPi / 180.0;
    return {from.pos_x + thrust * std::cos(rad), from.pos_y + thrust * std::sin(rad)};
}

hlt::Location attack_point(const hlt::Location& from, const hlt::Location& target, double standoff,
                          hlt::EntityId ship_id) {
    const double d = dist(from, target);
    double angle = 0.0;
    if (d <= 1e-6) {
        angle = (ship_id % 8) * (kPi / 4.0);
    } else {
        angle = std::atan2(from.pos_y - target.pos_y, from.pos_x - target.pos_x);
        angle += ((static_cast<int>(ship_id) % 5) - 2) * 0.18;
    }
    return {target.pos_x + standoff * std::cos(angle), target.pos_y + standoff * std::sin(angle)};
}

bool in_bounds(const hlt::Location& p, const hlt::Map& map) {
    constexpr double margin = 0.7;
    return p.pos_x >= margin && p.pos_y >= margin &&
           p.pos_x <= map.map_width - margin && p.pos_y <= map.map_height - margin;
}

double closest_approach(const hlt::Location& a0, const hlt::Location& a1,
                        const hlt::Location& b0, const hlt::Location& b1) {
    const double rx = a0.pos_x - b0.pos_x;
    const double ry = a0.pos_y - b0.pos_y;
    const double vx = (a1.pos_x - a0.pos_x) - (b1.pos_x - b0.pos_x);
    const double vy = (a1.pos_y - a0.pos_y) - (b1.pos_y - b0.pos_y);
    const double vv = vx * vx + vy * vy;
    double t = 0.0;
    if (vv > 1e-12) {
        t = std::max(0.0, std::min(1.0, -(rx * vx + ry * vy) / vv));
    }
    const double dx = rx + t * vx;
    const double dy = ry + t * vy;
    return std::sqrt(dx * dx + dy * dy);
}

bool ship_is_mobile(const hlt::Ship& ship) {
    return ship.docking_status == hlt::ShipDockingStatus::Undocked;
}

struct Path {
    hlt::Location start;
    hlt::Location end;
    bool active = false;
};

class Bot {
public:
    Bot(hlt::PlayerId player_id, const hlt::Map& initial_map)
        : me_(player_id),
          player_count_(static_cast<int>(initial_map.ships.size())) {}

    std::vector<hlt::Move> play(const hlt::Map& map) {
        ++turn_;
        map_ = &map;
        moves_.clear();
        assigned_.clear();
        fill_claims_.clear();
        paths_.clear();

        collect_entities();
        seed_paths();
        issue_immediate_docks();
        assign_jobs();
        finish_unassigned();
        return moves_;
    }

private:
    hlt::PlayerId me_;
    int player_count_;
    int turn_ = 0;
    const hlt::Map* map_ = nullptr;

    std::vector<const hlt::Ship*> my_mobile_;
    std::vector<const hlt::Ship*> my_busy_;
    std::vector<const hlt::Ship*> enemy_mobile_;
    std::vector<const hlt::Ship*> enemy_busy_;
    std::vector<const hlt::Planet*> owned_planets_;
    std::vector<const hlt::Planet*> unowned_planets_;
    std::vector<const hlt::Planet*> enemy_planets_;

    std::unordered_map<hlt::EntityId, Path> paths_;
    std::vector<hlt::Move> moves_;
    std::unordered_set<hlt::EntityId> assigned_;
    std::unordered_map<hlt::EntityId, int> fill_claims_;

    void collect_entities() {
        my_mobile_.clear();
        my_busy_.clear();
        enemy_mobile_.clear();
        enemy_busy_.clear();
        owned_planets_.clear();
        unowned_planets_.clear();
        enemy_planets_.clear();

        for (const auto& player_ships : map_->ships) {
            const bool mine = player_ships.first == me_;
            for (const hlt::Ship& ship : player_ships.second) {
                if (ship_is_mobile(ship)) {
                    (mine ? my_mobile_ : enemy_mobile_).push_back(&ship);
                } else {
                    (mine ? my_busy_ : enemy_busy_).push_back(&ship);
                }
            }
        }

        for (const hlt::Planet& planet : map_->planets) {
            if (!planet.owned) {
                unowned_planets_.push_back(&planet);
            } else if (planet.owner_id == me_) {
                owned_planets_.push_back(&planet);
            } else {
                enemy_planets_.push_back(&planet);
            }
        }
    }

    void seed_paths() {
        for (const hlt::Ship* ship : my_busy_) {
            paths_[ship->entity_id] = {ship->location, ship->location, true};
        }
        for (const hlt::Ship* ship : my_mobile_) {
            paths_[ship->entity_id] = {ship->location, ship->location, false};
        }
    }

    int remaining_spots(const hlt::Planet& planet) const {
        const auto it = fill_claims_.find(planet.entity_id);
        const int claimed = it == fill_claims_.end() ? 0 : it->second;
        return static_cast<int>(planet.docking_spots) -
               static_cast<int>(planet.docked_ships.size()) - claimed;
    }

    void claim_spot(hlt::EntityId planet_id) {
        fill_claims_[planet_id] += 1;
    }

    bool can_dock_planet(const hlt::Ship& ship, const hlt::Planet& planet) const {
        if (!ship.can_dock(planet) || remaining_spots(planet) <= 0) {
            return false;
        }
        return !planet.owned || planet.owner_id == me_;
    }

    const hlt::Planet* dock_target_in_range(const hlt::Ship& ship) const {
        const hlt::Planet* best = nullptr;
        double best_d = std::numeric_limits<double>::infinity();
        auto consider = [&](const std::vector<const hlt::Planet*>& planets) {
            for (const hlt::Planet* planet : planets) {
                if (!can_dock_planet(ship, *planet)) {
                    continue;
                }
                const double d = dist(ship.location, planet->location);
                if (d < best_d) {
                    best_d = d;
                    best = planet;
                }
            }
        };
        consider(owned_planets_);
        if (best == nullptr) {
            consider(unowned_planets_);
        }
        return best;
    }

    void commit_dock(const hlt::Ship& ship, const hlt::Planet& planet) {
        moves_.push_back(hlt::Move::dock(ship.entity_id, planet.entity_id));
        assigned_.insert(ship.entity_id);
        paths_[ship.entity_id] = {ship.location, ship.location, true};
        claim_spot(planet.entity_id);
    }

    void issue_immediate_docks() {
        std::vector<const hlt::Ship*> ships = my_mobile_;
        std::sort(ships.begin(), ships.end(), [](const hlt::Ship* a, const hlt::Ship* b) {
            return a->entity_id < b->entity_id;
        });
        for (const hlt::Ship* ship : ships) {
            if (const hlt::Planet* planet = dock_target_in_range(*ship)) {
                commit_dock(*ship, *planet);
            }
        }
    }

    double nearest_enemy_distance(const hlt::Location& loc) const {
        double best = std::numeric_limits<double>::infinity();
        for (const hlt::Ship* ship : enemy_mobile_) {
            best = std::min(best, dist(ship->location, loc));
        }
        return best;
    }

    double claim_score(const hlt::Ship& ship, const hlt::Planet& planet) const {
        const double my_d = dist(ship.location, planet.location);
        const double enemy_d = nearest_enemy_distance(planet.location);
        double score = planet.docking_spots * 20.0 / (my_d + 6.0);
        if (enemy_d + 8.0 < my_d) {
            score *= 0.2;
        } else if (enemy_d < my_d + 10.0) {
            score *= 0.65;
        }
        return score;
    }

    const hlt::Ship* nearest_free_ship(const hlt::Location& loc) const {
        const hlt::Ship* best = nullptr;
        double best_d = std::numeric_limits<double>::infinity();
        for (const hlt::Ship* ship : my_mobile_) {
            if (assigned_.count(ship->entity_id)) {
                continue;
            }
            const double d = dist(ship->location, loc);
            if (d < best_d) {
                best_d = d;
                best = ship;
            }
        }
        return best;
    }

    void send_to_dock(const hlt::Ship& ship, const hlt::Planet& planet) {
        if (can_dock_planet(ship, planet)) {
            commit_dock(ship, planet);
            return;
        }
        const hlt::Location target = ship.location.get_closest_point(planet.location, planet.radius);
        navigate(ship, target, kMaxSpeed, true);
        assigned_.insert(ship.entity_id);
        claim_spot(planet.entity_id);
    }

    void send_to_attack(const hlt::Ship& ship, const hlt::Ship& target) {
        const double d = dist(ship.location, target.location);
        if (d <= hlt::constants::WEAPON_RADIUS - 0.4 && d >= kShipClearance + 0.2) {
            navigate(ship, ship.location, 0, false);
        } else {
            navigate(ship,
                     attack_point(ship.location, target.location, kAttackStandoff, ship.entity_id),
                     kMaxSpeed, false);
        }
        assigned_.insert(ship.entity_id);
    }

    bool planet_threatened(const hlt::Planet& planet) const {
        for (const hlt::Ship* enemy : enemy_mobile_) {
            if (dist(enemy->location, planet.location) <= planet.radius + 20.0) {
                return true;
            }
        }
        return false;
    }

    const hlt::Ship* weakest_docked_enemy(const hlt::Planet& planet) const {
        const hlt::Ship* best = nullptr;
        int best_hp = 1000;
        for (const hlt::Ship* ship : enemy_busy_) {
            if (ship->docked_planet != planet.entity_id) {
                continue;
            }
            if (ship->health < best_hp) {
                best_hp = ship->health;
                best = ship;
            }
        }
        return best;
    }

    int free_ship_count() const {
        int count = 0;
        for (const hlt::Ship* ship : my_mobile_) {
            if (!assigned_.count(ship->entity_id)) {
                ++count;
            }
        }
        return count;
    }

    int desired_fleet_size() const {
        if (owned_planets_.empty()) {
            return 0;
        }
        const int enemies = static_cast<int>(enemy_mobile_.size() + enemy_busy_.size());
        if (enemies == 0) {
            return 0;
        }
        int fleet = 3 + static_cast<int>(owned_planets_.size());
        fleet = std::max(fleet, static_cast<int>(enemy_mobile_.size()));
        if (player_count_ >= 4) {
            fleet += 2;
        }
        return std::min(fleet, std::max(0, free_ship_count() - 1));
    }

    hlt::Location fleet_rally_point() const {
        if (!enemy_planets_.empty() || !enemy_mobile_.empty()) {
            double best = std::numeric_limits<double>::infinity();
            hlt::Location rally = owned_planets_.empty() ? hlt::Location{map_->map_width * 0.5, map_->map_height * 0.5}
                                                         : owned_planets_.front()->location;
            for (const hlt::Planet* mine : owned_planets_) {
                for (const hlt::Planet* theirs : enemy_planets_) {
                    const double d = dist(mine->location, theirs->location);
                    if (d < best) {
                        best = d;
                        rally = {
                            (mine->location.pos_x + theirs->location.pos_x) * 0.5,
                            (mine->location.pos_y + theirs->location.pos_y) * 0.5,
                        };
                    }
                }
                for (const hlt::Ship* enemy : enemy_mobile_) {
                    const double d = dist(mine->location, enemy->location);
                    if (d < best) {
                        best = d;
                        rally = enemy->location;
                    }
                }
            }
            return rally;
        }
        return owned_planets_.front()->location;
    }

    void assign_jobs() {
        const bool early = turn_ <= 40 || owned_planets_.size() < 2;

        // Defend threatened planets first.
        for (const hlt::Planet* planet : owned_planets_) {
            if (!planet_threatened(*planet)) {
                continue;
            }
            for (const hlt::Ship* enemy : enemy_mobile_) {
                if (dist(enemy->location, planet->location) > planet->radius + 24.0) {
                    continue;
                }
                for (int i = 0; i < 4; ++i) {
                    const hlt::Ship* defender = nearest_free_ship(enemy->location);
                    if (defender == nullptr) {
                        break;
                    }
                    if (dist(defender->location, enemy->location) > 42.0) {
                        break;
                    }
                    send_to_attack(*defender, *enemy);
                }
            }
        }

        // Early expansion: claim distinct nearby planets before filling.
        if (early) {
            std::vector<const hlt::Planet*> planets = unowned_planets_;
            std::sort(planets.begin(), planets.end(), [&](const hlt::Planet* a, const hlt::Planet* b) {
                const hlt::Ship* sa = nearest_free_ship(a->location);
                const hlt::Ship* sb = nearest_free_ship(b->location);
                const double da = sa ? dist(sa->location, a->location) : 1e9;
                const double db = sb ? dist(sb->location, b->location) : 1e9;
                return da < db;
            });
            for (const hlt::Planet* planet : planets) {
                if (remaining_spots(*planet) <= 0) {
                    continue;
                }
                const hlt::Ship* ship = nearest_free_ship(planet->location);
                if (ship == nullptr) {
                    break;
                }
                if (claim_score(*ship, *planet) < 0.4) {
                    continue;
                }
                send_to_dock(*ship, *planet);
            }
        }

        const int reserve = desired_fleet_size();

        // Fill owned planets, but keep a mobile fleet once the enemy is active.
        for (const hlt::Planet* planet : owned_planets_) {
            while (remaining_spots(*planet) > 0 && free_ship_count() > reserve) {
                const hlt::Ship* ship = nearest_free_ship(planet->location);
                if (ship == nullptr) {
                    break;
                }
                send_to_dock(*ship, *planet);
            }
        }

        // Claim nearby unowned planets. Safe planets can use reserved fleet ships.
        while (free_ship_count() > 0) {
            const hlt::Planet* best_planet = nullptr;
            const hlt::Ship* best_ship = nullptr;
            double best_score = 0.35;
            for (const hlt::Planet* planet : unowned_planets_) {
                if (remaining_spots(*planet) <= 0) {
                    continue;
                }
                const hlt::Ship* ship = nearest_free_ship(planet->location);
                if (ship == nullptr) {
                    continue;
                }
                const double my_d = dist(ship->location, planet->location);
                const double enemy_d = nearest_enemy_distance(planet->location);
                const bool safe = enemy_d > my_d + 10.0;
                if (!safe && free_ship_count() <= reserve) {
                    continue;
                }
                double score = claim_score(*ship, *planet);
                if (player_count_ >= 4 && enemy_d + 6.0 < my_d) {
                    score *= 0.35;
                }
                if (score > best_score) {
                    best_score = score;
                    best_planet = planet;
                    best_ship = ship;
                }
            }
            if (best_planet == nullptr || best_ship == nullptr) {
                break;
            }
            send_to_dock(*best_ship, *best_planet);
        }

        // If planets still need bodies and no enemy pressure remains, finish filling.
        if (enemy_mobile_.empty() && enemy_busy_.empty()) {
            for (const hlt::Planet* planet : owned_planets_) {
                while (remaining_spots(*planet) > 0) {
                    const hlt::Ship* ship = nearest_free_ship(planet->location);
                    if (ship == nullptr) {
                        break;
                    }
                    send_to_dock(*ship, *planet);
                }
            }
        }

        // Attack enemy planets with grouped ships.
        std::vector<const hlt::Planet*> targets = enemy_planets_;
        std::sort(targets.begin(), targets.end(), [&](const hlt::Planet* a, const hlt::Planet* b) {
            const hlt::Ship* sa = nearest_free_ship(a->location);
            const hlt::Ship* sb = nearest_free_ship(b->location);
            const double da = sa ? dist(sa->location, a->location) : 1e9;
            const double db = sb ? dist(sb->location, b->location) : 1e9;
            const int def_a = static_cast<int>(a->docked_ships.size());
            const int def_b = static_cast<int>(b->docked_ships.size());
            return (da + def_a * 4.0) < (db + def_b * 4.0);
        });

        const int mobile_advantage =
            static_cast<int>(my_mobile_.size()) - static_cast<int>(enemy_mobile_.size());
        for (const hlt::Planet* planet : targets) {
            const hlt::Ship* docked = weakest_docked_enemy(*planet);
            if (docked == nullptr) {
                continue;
            }
            if (mobile_advantage < 0 && free_ship_count() < 4) {
                break;
            }
            const int needed = std::max(3, static_cast<int>(planet->docked_ships.size()) + 1);
            if (free_ship_count() < std::min(needed, 3)) {
                break;
            }
            int sent = 0;
            while (sent < needed) {
                const hlt::Ship* ship = nearest_free_ship(docked->location);
                if (ship == nullptr) {
                    break;
                }
                send_to_attack(*ship, *docked);
                ++sent;
            }
        }

        // Hunt leftover enemy mobile ships, preferring local numerical advantage.
        for (const hlt::Ship* enemy : enemy_mobile_) {
            int nearby_friends = 0;
            int nearby_foes = 0;
            for (const hlt::Ship* ship : my_mobile_) {
                if (dist(ship->location, enemy->location) <= 16.0) {
                    ++nearby_friends;
                }
            }
            for (const hlt::Ship* other : enemy_mobile_) {
                if (dist(other->location, enemy->location) <= 16.0) {
                    ++nearby_foes;
                }
            }
            if (nearby_friends < nearby_foes && nearby_foes > 1) {
                continue;
            }
            const hlt::Ship* hunter = nearest_free_ship(enemy->location);
            if (hunter != nullptr) {
                send_to_attack(*hunter, *enemy);
            }
        }

        // Keep unused fleet ships rallied on the front instead of idle at home.
        if (free_ship_count() > 0 && (!enemy_mobile_.empty() || !enemy_planets_.empty())) {
            const hlt::Location rally = fleet_rally_point();
            for (const hlt::Ship* ship : my_mobile_) {
                if (assigned_.count(ship->entity_id)) {
                    continue;
                }
                navigate(*ship, rally, kMaxSpeed, true);
                assigned_.insert(ship->entity_id);
            }
        }
    }

    void finish_unassigned() {
        for (const hlt::Ship* ship : my_mobile_) {
            if (assigned_.count(ship->entity_id)) {
                continue;
            }
            if (!enemy_planets_.empty()) {
                const hlt::Planet* planet = enemy_planets_.front();
                double best = dist(ship->location, planet->location);
                for (const hlt::Planet* other : enemy_planets_) {
                    const double d = dist(ship->location, other->location);
                    if (d < best) {
                        best = d;
                        planet = other;
                    }
                }
                if (const hlt::Ship* docked = weakest_docked_enemy(*planet)) {
                    send_to_attack(*ship, *docked);
                    continue;
                }
            }
            if (!enemy_mobile_.empty()) {
                const hlt::Ship* enemy = enemy_mobile_.front();
                double best = dist(ship->location, enemy->location);
                for (const hlt::Ship* other : enemy_mobile_) {
                    const double d = dist(ship->location, other->location);
                    if (d < best) {
                        best = d;
                        enemy = other;
                    }
                }
                send_to_attack(*ship, *enemy);
                continue;
            }
            navigate(*ship, ship->location, 0, true);
            assigned_.insert(ship->entity_id);
        }
    }

    bool path_hits_planet(const hlt::Location& start, const hlt::Location& end) const {
        for (const hlt::Planet& planet : map_->planets) {
            if (hlt::collision::segment_circle_intersect(
                    start, end, planet, hlt::constants::SHIP_RADIUS + kPlanetFudge)) {
                return true;
            }
            if (dist(end, planet.location) <= planet.radius + hlt::constants::SHIP_RADIUS + kPlanetFudge) {
                return true;
            }
        }
        return false;
    }

    bool hits_friendly_paths(const hlt::Ship& ship, const hlt::Location& end) const {
        for (const auto& entry : paths_) {
            if (entry.first == ship.entity_id) {
                continue;
            }
            const Path& other = entry.second;
            const hlt::Location other_end = other.active ? other.end : other.start;
            const double start_sep = dist(ship.location, other.start);
            const double sep = closest_approach(ship.location, end, other.start, other_end);
            if (sep + 1e-6 < std::min(kShipClearance, start_sep)) {
                return true;
            }
            if (start_sep >= kShipClearance && sep < kShipClearance) {
                return true;
            }
        }
        return false;
    }

    bool hits_enemy_ships(const hlt::Location& end, bool avoid_mobile) const {
        for (const hlt::Ship* enemy : enemy_busy_) {
            if (dist(end, enemy->location) < kShipClearance) {
                return true;
            }
        }
        if (avoid_mobile) {
            for (const hlt::Ship* enemy : enemy_mobile_) {
                if (dist(end, enemy->location) < kShipClearance + 0.25) {
                    return true;
                }
            }
        } else {
            for (const hlt::Ship* enemy : enemy_mobile_) {
                if (dist(end, enemy->location) < kShipClearance) {
                    return true;
                }
            }
        }
        return false;
    }

    bool move_is_safe(const hlt::Ship& ship, int thrust, int angle, bool avoid_mobile_enemies) const {
        const hlt::Location dest = thrust == 0 ? ship.location : advance(ship.location, thrust, angle);
        if (!in_bounds(dest, *map_)) {
            return false;
        }
        if (path_hits_planet(ship.location, dest)) {
            return false;
        }
        if (hits_friendly_paths(ship, dest)) {
            return false;
        }
        if (hits_enemy_ships(dest, avoid_mobile_enemies)) {
            return false;
        }
        return true;
    }

    void commit_thrust(const hlt::Ship& ship, int thrust, int angle) {
        const hlt::Location dest = thrust == 0 ? ship.location : advance(ship.location, thrust, angle);
        paths_[ship.entity_id] = {ship.location, dest, true};
        moves_.push_back(hlt::Move::thrust(ship.entity_id, thrust, thrust == 0 ? 0 : angle));
    }

    void navigate(const hlt::Ship& ship, const hlt::Location& target, int max_speed, bool avoid_mobile_enemies) {
        const double distance = dist(ship.location, target);
        int desired_speed = clamp_speed(max_speed);
        if (distance < desired_speed) {
            desired_speed = clamp_speed(static_cast<int>(std::floor(distance)));
        }
        if (desired_speed == 0 && distance > 0.55 && max_speed > 0) {
            desired_speed = 1;
        }

        const int desired_angle = distance < 1e-6 ? 0 : ship.location.orient_towards_in_deg(target);

        auto try_commit = [&](int thrust, int angle) -> bool {
            if (!move_is_safe(ship, thrust, angle, avoid_mobile_enemies)) {
                return false;
            }
            commit_thrust(ship, thrust, angle);
            return true;
        };

        if (desired_speed == 0 && try_commit(0, 0)) {
            return;
        }

        static const int kAngleSteps[] = {
            0, 4, -4, 8, -8, 12, -12, 16, -16, 22, -22, 28, -28, 36, -36,
            45, -45, 55, -55, 70, -70, 90, -90, 110, -110, 135, -135, 160, -160, 180};
        for (int delta : kAngleSteps) {
            int angle = desired_angle + delta;
            angle %= 360;
            if (angle < 0) {
                angle += 360;
            }
            const int start_speed = (delta == 0) ? desired_speed : std::max(desired_speed, 1);
            for (int speed = start_speed; speed >= 1; --speed) {
                if (try_commit(speed, angle)) {
                    return;
                }
            }
        }

        if (try_commit(0, 0)) {
            return;
        }

        for (int angle = 0; angle < 360; angle += 20) {
            if (try_commit(1, angle) || try_commit(2, angle) || try_commit(3, angle)) {
                return;
            }
        }

        commit_thrust(ship, 0, 0);
    }
};

}  // namespace

int main() {
    const hlt::Metadata metadata = hlt::initialize("GrokSwarm");
    Bot bot(metadata.player_id, metadata.initial_map);

    for (;;) {
        const hlt::Map map = hlt::in::get_map();
        const std::vector<hlt::Move> moves = bot.play(map);
        if (!hlt::out::send_moves(moves)) {
            break;
        }
    }
}
