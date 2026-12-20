#include <bits/stdc++.h>
using namespace std;

constexpr double pi = numbers::pi;
struct V {
    double x = 0, y = 0;
    V operator+(V b) const { return {x + b.x, y + b.y}; }
    V operator-(V b) const { return {x - b.x, y - b.y}; }
    V operator*(double k) const { return {x * k, y * k}; }
    double dot(V b) const { return x * b.x + y * b.y; }
    double sq() const { return dot(*this); }
    double len() const { return sqrt(sq()); }
    double angle() const { return atan2(y, x); }
    V unit() const { return *this * (1 / max(1e-8, len())); }
};
V polar(double a) {
    return {cos(a), sin(a)};
}
double dist(V a, V b) {
    return (a - b).len();
}
double sq(double a) {
    return a * a;
}
// Squared closest approach for initial separation r and relative velocity v.
double approach(V r, V v) {
    double t = -r.dot(v);
    if (t <= 0)
        return r.sq();
    if (t >= v.sq())
        return (r + v).sq();
    return r.sq() - t * t / v.sq();
}

struct Ship {
    V p, v, last;
    int id, owner, hp, status, planet, progress;
    double danger = 1e5, home = 1e5;
    int speed = 0, angle = 0;
    int enemy = -1, goal = -1, colony = -1;
    bool done = false, defend = false;
    double power() const { return .38 + .62 * hp / 255.; }
};
struct Planet {
    V p;
    int id, owner, spots, used, prod;
    double r, enemy = 1e5;
};
using Clock = chrono::steady_clock;
Clock::time_point start;
int me, W, H, players, turn;
int countShip[8], alive;
vector<Ship> ships;
vector<Planet> worlds;
vector<int> ours, fleet, foes, miners, enemies, targets;
unordered_map<int, V> prevPos;
V moves[8][360];
V rally;
bool grouping = false, delayDock = false;
bool rush = false, escapeMode = false;
V origin, enemyOrigin;
string output;

bool readMap() {
    string line;
    if (!getline(cin, line))
        return false;
    start = Clock::now();
    istringstream in(line);
    ships.clear();
    worlds.clear();
    ours.clear();
    fleet.clear();
    foes.clear();
    miners.clear();
    enemies.clear();
    targets.clear();
    output.clear();
    fill_n(countShip, 8, 0);
    alive = 0;
    int n;
    if (!(in >> n))
        return false;
    if (!turn)
        players = n;
    for (int i = 0; i < n; i++) {
        int owner, k;
        in >> owner >> k;
        countShip[owner] = k;
        alive += (k != 0);
        while (k--) {
            Ship s;
            double dummy;
            int cooldown;
            s.owner = owner;
            in >> s.id >> s.p.x >> s.p.y >> s.hp >> dummy >> dummy >> s.status >> s.planet >>
                s.progress >> cooldown;
            if (prevPos.count(s.id))
                s.last = s.p - prevPos[s.id];
            int j = ships.size();
            if (owner == me) {
                ours.push_back(j);
                (s.status ? miners : fleet).push_back(j);
            } else {
                foes.push_back(j);
                (s.status ? targets : enemies).push_back(j);
            }
            ships.push_back(s);
        }
    }
    prevPos.clear();
    for (auto &s : ships)
        prevPos[s.id] = s.p;
    in >> n;
    while (n--) {
        Planet b;
        int hp, res, owned, id;
        in >> b.id >> b.p.x >> b.p.y >> hp >> b.r >> b.spots >> b.prod >> res >> owned >> b.owner >>
            b.used;
        if (!owned)
            b.owner = -1;
        for (int j = 0; j < b.used; j++)
            in >> id;
        worlds.push_back(b);
    }
    return bool(in);
}

void assess() {
    for (int i : fleet) {
        auto &s = ships[i];
        for (int j : enemies) {
            double d = dist(s.p, ships[j].p);
            if (d < s.danger) {
                s.enemy = j;
                s.danger = d;
            }
        }
    }
    for (int j : enemies) {
        auto &e = ships[j];
        for (int i : miners)
            e.home = min(e.home, dist(e.p, ships[i].p));
    }
    for (auto &b : worlds) {
        for (int j : enemies)
            b.enemy = min(b.enemy, dist(b.p, ships[j].p) - b.r);
    }
    if (!turn && !ours.empty() && !foes.empty()) {
        origin = ships[ours[0]].p;
        enemyOrigin = ships[foes[0]].p;
        double gap = dist(origin, enemyOrigin);
        double nearest = 1e6, arrival = 0;
        for (auto &b : worlds) {
            double d = dist(b.p, enemyOrigin) - b.r - 4.5;
            if (d < nearest) {
                nearest = d;
                V likely = b.p + (enemyOrigin - b.p).unit() * (b.r + 3.5);
                arrival = dist(origin, likely) - d;
            }
        }
        rush = players == 2 && (gap < 125 || (gap < 154 && arrival < 112));
    }
    // An opening attack loses its purpose once the other fleet is gone.
    if (foes.empty() || !miners.empty() || turn > 52)
        rush = false;
    if (players == 2 && miners.empty() && turn < 10 && targets.empty() && !fleet.empty()) {
        double nearest = 1e6;
        int approaching = 0;
        for (int j : enemies) {
            auto &e = ships[j];
            if ((origin - e.p).unit().dot(e.last) > 5.85)
                approaching++;
            nearest = min(nearest, dist(e.p, origin));
        }
        if (ships[fleet[0]].danger < 59 || (approaching >= 2 && nearest < 111 && turn >= 2))
            rush = true;
    }
    // Keep the fleet mobile if all three of a neighbor's ships
    // are closing fast. A lone scout does not stop expansion.
    bool invasion = false;
    if (players == 4 && turn < 13 && miners.empty()) {
        int charging[8] = {};
        for (int j : enemies) {
            auto &e = ships[j];
            if (dist(origin, e.p) < 72 && (origin - e.p).unit().dot(e.last) > 5.8)
                charging[e.owner]++;
        }
        invasion = *max_element(charging, charging + 8) >= 3;
    }
    delayDock = invasion;
    grouping = false;
    if (rush && fleet.size() == 3 && targets.empty() && enemies.size() == 3) {
        V center, enemy;
        for (int i : fleet)
            center = center + ships[i].p * (1. / 3);
        double near = 1e9;
        for (int i : enemies) {
            auto &e = ships[i];
            if (dist(e.p, center) < near) {
                near = dist(e.p, center);
                enemy = e.p;
            }
        }
        if (near > 13.5) {
            grouping = true;
            double speed = 7;
            V dir = (enemy - center).unit();
            for (int i : fleet)
                speed = min(speed, 7.45 + dir.dot(ships[i].p - center));
            rally = center + dir * min(speed, near - 13.85);
        }
    }
    if (players == 4 && alive >= 3 && turn > 14 && ours.size() <= 10 && miners.size() <= 4) {
        int largest = *max_element(countShip, countShip + 8);
        int threats = 0;
        for (int j : enemies)
            threats += ships[j].home < 32;
        if ((largest >= max(12, 2 * int(ours.size())) &&
             (miners.empty() || threats > int(fleet.size()) + 1)) ||
            (miners.empty() && ours.size() == 1 && largest >= 5))
            escapeMode = true;
    }
    if (alive <= 2)
        escapeMode = false;
    if (escapeMode && fleet.empty()) {
        for (int i : miners)
            if (ships[i].status == 2)
                output += "u " + to_string(ships[i].id) + " ";
    }
}

void assignJobs() {
    // Intercept incoming attackers before assigning any new mining capacity.
    vector<pair<double, pair<int, int>>> threats;
    for (int j : enemies) {
        auto &e = ships[j];
        if (e.home > 40)
            continue;
        for (int i : fleet) {
            double d = dist(ships[i].p, e.p);
            if (d <= max(30., e.home + 12))
                threats.push_back({d + e.home * .65, {i, j}});
        }
    }
    sort(threats.begin(), threats.end());
    vector<int> assigned(ships.size());
    for (auto [cost, pair] : threats) {
        auto [i, j] = pair;
        auto &s = ships[i];
        if (s.goal >= 0 || assigned[j])
            continue;
        s.goal = j;
        s.defend = true;
        assigned[j]++;
    }
    for (auto [cost, pair] : threats) {
        auto [i, j] = pair;
        auto &s = ships[i];
        if (s.goal >= 0 || assigned[j] >= 2 || ships[j].home > 30)
            continue;
        s.goal = j;
        s.defend = true;
        assigned[j]++;
    }

    vector<tuple<double, int, int>> bids;
    if (!rush && !escapeMode) {
        for (int i : fleet) {
            auto &s = ships[i];
            if (s.goal >= 0 || s.danger < 27)
                continue;
            double attack = 1e5;
            for (int j : targets)
                attack = min(attack, dist(s.p, ships[j].p));
            for (int k = 0; k < int(worlds.size()); k++) {
                auto &b = worlds[k];
                if (b.used >= b.spots || (b.owner >= 0 && b.owner != me))
                    continue;
                double d = max(0., dist(b.p, s.p) - b.r - 4.49);
                V near = b.p + (s.p - b.p).unit() * (b.r + 3.);
                double margin = 1e5;
                for (int j : enemies)
                    margin = min(margin, dist(near, ships[j].p) - d);
                if (margin < 31 && b.enemy < d + 35)
                    continue;
                if (delayDock && margin < 47)
                    continue;
                if (!miners.empty() && (d > attack * .65 || (d > 39 && d > s.danger * .55)))
                    continue;
                double cost = d + max(0., 50 - margin) * .6 - 1.5 * min(b.spots, 4);
                if (turn < 10)
                    cost += ceil(d / 7) * 5;
                if (b.owner == me)
                    cost -= 7;
                bids.emplace_back(cost, i, k);
            }
        }
    }
    sort(bids.begin(), bids.end());
    for (auto [cost, i, k] : bids) {
        auto &s = ships[i];
        auto &b = worlds[k];
        if (s.colony >= 0 || b.used == b.spots)
            continue;
        bool dock = dist(s.p, b.p) < b.r + 4.49999;
        if (dock && ((s.danger < 34 && fleet.size() < 5) || (delayDock && s.danger < 69)))
            continue;
        b.used++;
        s.colony = k;
        if (dock) {
            output += "d " + to_string(s.id) + " " + to_string(b.id) + " ";
            s.done = true;
        }
    }
    // Keep attack groups together, while limiting the number chasing one scout.
    for (int i : fleet) {
        auto &s = ships[i];
        if (s.colony >= 0 || s.goal >= 0)
            continue;
        double best = 1e9;
        for (int j : foes) {
            auto &e = ships[j];
            double d = dist(s.p, e.p);
            double score = d + .011 * e.hp;
            if (e.status)
                score -= 16;
            else if (!targets.empty())
                score += min(24., d * .4);
            if (e.home < 30)
                score -= 10;
            if (!rush)
                score += max(0, assigned[j] - (e.status ? 5 : 3)) * 3;
            if (score < best) {
                best = score;
                s.goal = j;
            }
        }
        if (s.goal >= 0)
            assigned[s.goal]++;
    }
}

// Aim along a tangent to the first obstructing planet. Ranking both sides
// by remaining path length keeps a fleet on the same side of the obstacle.
V steer(V p, V goal, int colony) {
    V delta = goal - p;
    double length = delta.len();
    V u = delta.unit();
    double first = 1e6;
    int block = -1;
    for (int k = 0; k < int(worlds.size()); k++) {
        if (k == colony)
            continue;
        auto &b = worlds[k];
        V r = b.p - p;
        double t = u.dot(r), h = sq(b.r + .59) - max(0., r.sq() - t * t);
        if (t <= 0 || h <= 0)
            continue;
        double enter = t - sqrt(h);
        if (enter < min({length, first, 19.})) {
            first = enter;
            block = k;
        }
    }
    if (block < 0)
        return goal;
    auto &b = worlds[block];
    V r = b.p - p, way;
    double a = asin(min(1., (b.r + .65) / r.len())), best = 1e6;
    for (int sign : {-1, 1}) {
        V dir = polar(r.angle() + sign * a);
        V z = p + dir * max(7., r.dot(dir));
        double cost = dist(z, goal) + .2 * sign;
        for (auto &other : worlds)
            if (other.id != b.id)
                cost += 3 * max(0., other.r + 1. - dist(z, other.p));
        if (cost < best) {
            best = cost;
            way = z;
        }
    }
    return way;
}

V escapePoint(Ship &s) {
    V best;
    double high = -1e9;
    for (int x : {2, W - 2})
        for (int y : {2, H - 2}) {
            V z{double(x), double(y)};
            double safe = 1e5;
            for (int j : enemies)
                safe = min(safe, dist(z, ships[j].p));
            double val = safe - 1.13 * dist(s.p, z);
            if (val > high) {
                high = val;
                best = z;
            }
        }
    return best;
}

struct Obstacle {
    V r, v;
    double size2;
};
void fly(int idx) {
    auto &s = ships[idx];
    if (s.done || (s.goal < 0 && s.colony < 0 && !escapeMode))
        return;
    bool settle = s.colony >= 0 && !escapeMode;
    V target;
    if (escapeMode)
        target = escapePoint(s);
    else if (settle)
        target = worlds[s.colony].p;
    else {
        auto &e = ships[s.goal];
        target = e.p;
        if (!e.status && dist(s.p, e.p) > 10 && e.last.len() > 2)
            target = target + e.last * .63;
    }
    if (grouping)
        target = rally;
    V way = steer(s.p, target, s.colony);
    int heading = (int(round((way - s.p).angle() * 180 / pi)) + 360) % 360;
    vector<Obstacle> rocks;
    vector<int> nearby, allies, pack;
    for (auto &b : worlds)
        if (dist(b.p, s.p) < b.r + 7.6)
            rocks.push_back({s.p - b.p, {}, sq(b.r + .502)});
    for (int j : ours) {
        if (j == idx)
            continue;
        auto &f = ships[j];
        double d = dist(s.p, f.p);
        if (d < 8.01 + f.v.len())
            rocks.push_back({s.p - f.p, f.v, 1.00401});
        if (!f.status && !(f.done && f.colony >= 0) && d < 20) {
            allies.push_back(j);
            if (f.done && d < 11 && f.colony < 0)
                pack.push_back(j);
        }
    }
    for (int j : foes) {
        auto &e = ships[j];
        double d = dist(s.p, e.p);
        if (e.status) {
            if (d < 8.01)
                rocks.push_back({s.p - e.p, {}, 1.00401});
        } else if (d < 20)
            nearby.push_back(j);
    }
    bool fight = !grouping && !nearby.empty();
    bool ram = fight && s.hp <= 64 && ships[s.enemy].hp > s.hp + 45;
    if (ram) {
        auto &e = ships[s.enemy];
        way = e.p + e.last * .35;
        heading = (int(round((way - s.p).angle() * 180 / pi)) + 360) % 360;
    }
    bool engage = !grouping && !settle && !escapeMode && !ram;
    double best = 1e12;
    int speed = 0, angle = 0;
    auto consider = [&](int v, int a) {
        V move = moves[v][a], p = s.p + move;
        if (p.x < .51 || p.x > W - .51 || p.y < .51 || p.y > H - .51)
            return;
        double cost = dist(p, way);
        if (settle) {
            auto &b = worlds[s.colony];
            if (dist(p, b.p) < b.r + 4.49)
                cost = -1 + abs(dist(p, b.p) - b.r - 3.6) * .25;
        }
        if (engage && dist(s.p, target) < 12 && dist(way, target) < .01) {
            double d = dist(p, target);
            cost = abs(d - 3.65) * .7 + max(0., d - 5.95) * 1.25;
            if (ships[s.goal].status && d <= 5.97)
                cost -= 3;
        }
        if (!fight && !engage && cost >= best)
            return;
        for (auto &o : rocks)
            if (approach(o.r, move - o.v) < o.size2)
                return;
        if (engage && !pack.empty()) {
            double gap = 1e5;
            for (int j : pack)
                gap = min(gap, dist(ships[j].p + ships[j].v, p));
            cost += (rush ? .62 : .32) * min(10., max(0., gap - 1.45));
        }
        if (fight) {
            double threat = 0, close = 25, risk = 0, hit = 1e5;
            for (int j : nearby) {
                auto &e = ships[j];
                double d = dist(p, e.p);
                close = min(close, d);
                if (d < 13.05)
                    threat += e.power();
                if (ram && j == s.enemy) {
                    hit = sqrt(approach(s.p - e.p, move - e.last * .45));
                    continue;
                }
                if (d < 4.98 && engage)
                    cost -= .22;
                if (approach(s.p - e.p, move) < 1.08)
                    risk += 5;
                if (approach(s.p - e.p, move - e.last) < 1.08)
                    risk += 1.8;
                if (approach(s.p - e.p, move - (s.p - e.p).unit() * 7) < 1.08)
                    risk += 1.6;
            }
            if (ram)
                cost = hit * 3 + dist(p, way) * .2 + (hit < .94 ? -12 : 0);
            else if (escapeMode)
                cost += max(0., 18 - close) * 3;
            else {
                if (threat > 0) {
                    double force = s.power();
                    for (int j : allies) {
                        auto &f = ships[j];
                        double gap = dist(p, f.p + f.v);
                        double radius = f.done ? 6.2 : 12.5;
                        force += f.power() * clamp((radius - gap) / 3., 0., 1.);
                    }
                    double deficit = threat - force;
                    bool hold = s.defend && ships[s.goal].home < 15;
                    if (deficit > .12 && !hold) {
                        cost += 8 + min(4., deficit) * 2 + max(0., 13.1 - close) * .67;
                    }
                    if (engage && deficit <= .12 && close < 5.96)
                        cost -= 1.4;
                }
                cost += risk;
                if (engage && close < 2.9)
                    cost += (2.9 - close) * 2;
            }
        }
        if (cost < best) {
            best = cost;
            speed = v;
            angle = a;
        }
    };
    consider(0, 0);
    // Search fast moves first, then finer options near obstacles and in fights.
    for (int v = 7; v >= 1; --v) {
        int step = fight ? 6 : 4;
        if (v < 7)
            step *= 2;
        for (int off = 0; off <= 180; off += step) {
            consider(v, (heading + off) % 360);
            if (off > 0 && off < 180)
                consider(v, (heading + 360 - off) % 360);
        }
        if (!fight && !settle && dist(s.p, way) > 14 && best < dist(s.p, way) - 6.1)
            break;
    }
    int a0 = angle, v0 = speed;
    if (v0)
        for (int offset = -5; offset <= 5; offset++)
            consider(v0, (a0 + 360 + offset) % 360);
    s.v = moves[speed][angle];
    s.done = true;
    s.speed = speed;
    s.angle = angle;
}

#include "tactics.h"

int main() {
    ios::sync_with_stdio(false);
    cin.tie(nullptr);
    if (!(cin >> me >> W >> H))
        return 0;
    string line;
    getline(cin, line);
    getline(cin, line);
    for (int v = 0; v <= 7; v++)
        for (int a = 0; a < 360; a++)
            moves[v][a] = polar(a * pi / 180) * v;
    cout << "Kestrel" << endl;
    for (turn = 0; readMap(); turn++) {
        assess();
        assignJobs();
        auto priority = [](int i) {
            auto &s = ships[i];
            if (s.danger < 20)
                return s.danger;
            if (s.colony >= 0)
                return 21 + dist(s.p, worlds[s.colony].p);
            if (s.goal >= 0)
                return 21 + dist(s.p, ships[s.goal].p);
            return 1e5;
        };
        stable_sort(fleet.begin(), fleet.end(), [&](int a, int b) { return priority(a) < priority(b); });
        // Each trajectory also clears the starting positions of ships
        // that haven't moved yet, so stopping early is safe.
        for (int i : fleet) {
            if (Clock::now() - start > chrono::milliseconds(1050))
                break;
            fly(i);
        }
        tactics::coordinate();
        for (int i : fleet) {
            auto &s = ships[i];
            if (s.speed)
                output +=
                    "t " + to_string(s.id) + " " + to_string(s.speed) + " " + to_string(s.angle) + " ";
        }
        cout << output << endl;
    }
}
