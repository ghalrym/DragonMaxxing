// Draconis — Halite II bot
// C++17, single file. Reads Halite II protocol on stdin, writes commands to stdout.
//
// Strategy:
//  - Role-based ship assignment with reservations: FLEE / DEFEND / ATTACK / COLONIZE / DOCK / PATROL
//  - Economy: dock surplus ships on owned planets (6 prod/turn per docked ship, 72 per ship)
//  - Capture: kill enemy docked ships -> planet becomes neutral -> dock it
//  - Combat micro: focus fire, attack defenseless ships, retreat when locally outgunned,
//    never collide with planets/ships, keep away from damaged planets (explosions)
//  - 4P: survival mode when hopeless (placement matters for TrueSkill)

#include <cstdio>
#include <cstdlib>
#include <iostream>
#include <cmath>
#include <string>
#include <vector>
#include <algorithm>
#include <sstream>
#include <unordered_map>
#include <chrono>

using namespace std;

// ---------------- constants ----------------
static const double MAX_SPEED = 7.0;
static const double WEAPON_RADIUS = 5.0;
static const double SHIP_RADIUS = 0.5;
static const double DOCK_RADIUS = 4.0;
static const int MAX_HP = 255;
static const double EXPLOSION_RADIUS = 10.0;
static const int PROD_PER_SHIP = 6;
static const int PROD_COST = 72;

// ---------------- geometry ----------------
struct V {
    double x, y;
    V(double x_ = 0, double y_ = 0) : x(x_), y(y_) {}
    V operator+(const V& o) const { return V(x + o.x, y + o.y); }
    V operator-(const V& o) const { return V(x - o.x, y - o.y); }
    V operator*(double s) const { return V(x * s, y * s); }
};
static inline double dist(const V& a, const V& b) { return hypot(a.x - b.x, a.y - b.y); }
static inline double surfDist(const V& p, double px, double py, double r) {
    return hypot(p.x - px, p.y - py) - r;
}
static inline double clampd(double v, double lo, double hi) { return v < lo ? lo : (v > hi ? hi : v); }
static inline int clampi(int v, int lo, int hi) { return v < lo ? lo : (v > hi ? hi : v); }

// angle in degrees [0,360) from a to b (engine: 0=east, 90=south, clockwise)
static inline double angleTo(const V& a, const V& b) {
    double deg = atan2(b.y - a.y, b.x - a.x) * 180.0 / M_PI;
    deg = fmod(deg, 360.0);
    if (deg < 0) deg += 360.0;
    return deg;
}

// ---------------- entities ----------------
struct Ship {
    int id = 0, owner = -1;
    double x = 0, y = 0;
    int hp = 0;
    double vx = 0, vy = 0;
    int status = 0;   // 0 undocked, 1 docking, 2 docked, 3 undocking
    int planet = -1;
    int progress = 0;
    int cooldown = 0;
    V pos() const { return V(x, y); }
};

struct Planet {
    int id = 0;
    double x = 0, y = 0, radius = 0;
    int hp = 0;
    int docks = 0;
    int curProd = 0, remProd = 0;
    int owner = -1;      // -1 neutral
    vector<int> docked;
    V pos() const { return V(x, y); }
};

// ---------------- globals ----------------
static int g_me = -1;
static int g_width = 0, g_height = 0;
static int g_numPlayers = 2;
static vector<Ship> g_ships;
static vector<Planet> g_planets;
static unordered_map<int, size_t> g_shipIdx;
static unordered_map<int, size_t> g_planetIdx;
static unordered_map<int, V> g_prevPos;  // ship id -> position last turn (for motion prediction)

struct PlanetInfo {
    int myDocked = 0;
    int enemyDocked = 0;
    int freeSlots = 0;
    int threat = 0;             // enemy undocked ships within 30 of surface
    double minEnemyDist = 1e9;  // closest enemy undocked ship to surface
    bool damaged = false;       // planet hp low -> explosion risk
};
static vector<PlanetInfo> g_pinfo;

static const Ship* shipById(int id) {
    auto it = g_shipIdx.find(id);
    return it == g_shipIdx.end() ? nullptr : &g_ships[it->second];
}
static const Planet* planetById(int id) {
    auto it = g_planetIdx.find(id);
    return it == g_planetIdx.end() ? nullptr : &g_planets[it->second];
}

// ---------------- parsing ----------------
static bool parseState(const string& line) {
    istringstream iss(line);
    int nplayers;
    if (!(iss >> nplayers)) return false;
    if (nplayers < 1 || nplayers > 4) return false;
    g_numPlayers = nplayers;

    vector<Ship> ships;
    for (int p = 0; p < nplayers; p++) {
        int pid, ns;
        if (!(iss >> pid)) return false;
        if (!(iss >> ns)) return false;
        if (ns < 0 || ns > 10000) return false;
        for (int i = 0; i < ns; i++) {
            Ship s;
            string t;
            if (!(iss >> t)) return false; s.id = atoi(t.c_str());
            if (!(iss >> t)) return false; s.x = atof(t.c_str());
            if (!(iss >> t)) return false; s.y = atof(t.c_str());
            if (!(iss >> t)) return false; s.hp = atoi(t.c_str());
            if (!(iss >> t)) return false; s.vx = atof(t.c_str());
            if (!(iss >> t)) return false; s.vy = atof(t.c_str());
            if (!(iss >> t)) return false; s.status = atoi(t.c_str());
            if (!(iss >> t)) return false; s.planet = atoi(t.c_str());
            if (!(iss >> t)) return false; s.progress = atoi(t.c_str());
            if (!(iss >> t)) return false; s.cooldown = atoi(t.c_str());
            s.owner = pid;
            ships.push_back(s);
        }
    }
    int nplanets;
    if (!(iss >> nplanets)) return false;
    if (nplanets < 0 || nplanets > 1000) return false;
    vector<Planet> planets;
    for (int i = 0; i < nplanets; i++) {
        Planet pl;
        string t;
        if (!(iss >> t)) return false; pl.id = atoi(t.c_str());
        if (!(iss >> t)) return false; pl.x = atof(t.c_str());
        if (!(iss >> t)) return false; pl.y = atof(t.c_str());
        if (!(iss >> t)) return false; pl.hp = atoi(t.c_str());
        if (!(iss >> t)) return false; pl.radius = atof(t.c_str());
        if (!(iss >> t)) return false; pl.docks = atoi(t.c_str());
        if (!(iss >> t)) return false; pl.curProd = atoi(t.c_str());
        if (!(iss >> t)) return false; pl.remProd = atoi(t.c_str());
        int owned;
        if (!(iss >> t)) return false; owned = atoi(t.c_str());
        int owner;
        if (!(iss >> t)) return false; owner = atoi(t.c_str());
        pl.owner = owned ? owner : -1;
        int nd;
        if (!(iss >> t)) return false; nd = atoi(t.c_str());
        if (nd < 0 || nd > 100) return false;
        pl.docked.resize(nd);
        for (int k = 0; k < nd; k++) {
            if (!(iss >> t)) return false; pl.docked[k] = atoi(t.c_str());
        }
        planets.push_back(pl);
    }
    g_ships.swap(ships);
    g_planets.swap(planets);
    return true;
}

static void rebuildIndices() {
    g_shipIdx.clear();
    for (size_t i = 0; i < g_ships.size(); i++) g_shipIdx[g_ships[i].id] = i;
    g_planetIdx.clear();
    for (size_t i = 0; i < g_planets.size(); i++) g_planetIdx[g_planets[i].id] = i;
}

// estimated velocity of a ship from last turn's position
static V estVel(const Ship& s) {
    auto it = g_prevPos.find(s.id);
    if (it == g_prevPos.end()) return V(0, 0);
    V v = s.pos() - it->second;
    double m = hypot(v.x, v.y);
    if (m > MAX_SPEED) { v.x *= MAX_SPEED / m; v.y *= MAX_SPEED / m; }
    if (m < 0.5) return V(0, 0);
    return v;
}

static void updatePrevPos() {
    for (const auto& s : g_ships) g_prevPos[s.id] = s.pos();
}

// ---------------- per-turn derived state ----------------
static int g_turn = 0;
static int g_myUndocked = 0, g_myDocked = 0, g_myDocking = 0, g_myUndocking = 0;
static int g_myTotalShips = 0;
static vector<int> g_myPlanets;
static double g_myProduction = 0;
static unordered_map<int, int> g_enemyUndocked;   // player -> count
static unordered_map<int, int> g_enemyPlanets;
static unordered_map<int, double> g_enemyProd;
static unordered_map<int, int> g_enemyTotalShips;
static int g_maxEnemyProd = 0;
static int g_maxEnemyShips = 0;
static int g_maxThreat = 0;
static bool g_attackMode = false;
static bool g_survivalMode = false;
static int g_desiredMobile = 3;
static int g_mobileCount = 0;
static int g_waveTarget = -1;  // planet id of the coordinated attack wave target
static bool g_endgame = false;
static bool g_winningProd = false;
static int g_maxTurns = 300;

static void computePlanetInfo() {
    g_pinfo.assign(g_planets.size(), PlanetInfo());
    for (size_t pi = 0; pi < g_planets.size(); pi++) {
        const Planet& pl = g_planets[pi];
        PlanetInfo& info = g_pinfo[pi];
        info.freeSlots = max(0, pl.docks - (int)pl.docked.size());
        info.damaged = (pl.hp < 500);
        for (int sid : pl.docked) {
            const Ship* s = shipById(sid);
            if (!s) continue;
            if (s->owner == g_me) info.myDocked++;
            else info.enemyDocked++;
        }
        for (const auto& s : g_ships) {
            if (s.owner == g_me) continue;
            if (s.status != 0) continue;
            double d = surfDist(s.pos(), pl.x, pl.y, pl.radius);
            if (d < 30) info.threat++;
            if (d < info.minEnemyDist) info.minEnemyDist = d;
        }
    }
}

static void assessGlobal() {
    g_myUndocked = g_myDocked = g_myDocking = g_myUndocking = 0;
    g_myTotalShips = 0;
    g_myPlanets.clear();
    g_myProduction = 0;
    g_enemyUndocked.clear();
    g_enemyPlanets.clear();
    g_enemyProd.clear();
    g_maxEnemyProd = 0;
    g_maxThreat = 0;

    for (const auto& s : g_ships) {
        if (s.owner == g_me) {
            g_myTotalShips++;
            if (s.status == 0) g_myUndocked++;
            else if (s.status == 1) g_myDocking++;
            else if (s.status == 2) g_myDocked++;
            else g_myUndocking++;
        } else {
            g_enemyTotalShips[s.owner]++;
            if (s.status == 0) g_enemyUndocked[s.owner]++;
        }
    }
    for (auto& kv : g_enemyTotalShips) g_maxEnemyShips = max(g_maxEnemyShips, kv.second);
    for (const auto& pl : g_planets) {
        if (pl.owner == g_me) {
            g_myPlanets.push_back(pl.id);
            g_myProduction += (double)PROD_PER_SHIP * min((int)pl.docked.size(), pl.docks) / PROD_COST;
        } else if (pl.owner >= 0) {
            g_enemyPlanets[pl.owner]++;
            g_enemyProd[pl.owner] += (double)PROD_PER_SHIP * min((int)pl.docked.size(), pl.docks) / PROD_COST;
            if (g_enemyProd[pl.owner] > g_maxEnemyProd) g_maxEnemyProd = (int)g_enemyProd[pl.owner];
        }
    }
    for (const auto& info : g_pinfo) g_maxThreat = max(g_maxThreat, info.threat);

    // endgame policy: timeout is decided by production tiebreak
    g_maxTurns = min(300, 100 + (int)sqrt((double)g_width * g_height));
    g_endgame = (g_maxTurns - g_turn) < 30;
    g_winningProd = !g_myPlanets.empty() && g_myProduction > 1.15 * max(1, g_maxEnemyProd);

    // attack mode: outproduce everyone (or double their ships) and have a fleet
    g_attackMode = false;
    if (!g_myPlanets.empty() && g_myTotalShips >= 7 &&
        (g_myProduction >= 1.5 * max(1, g_maxEnemyProd) ||
         g_myTotalShips >= 2 * max(1, g_maxEnemyShips))) {
        g_attackMode = true;
    }
    g_mobileCount = g_myUndocked + g_myDocking + g_myUndocking;

    // desired mobile fleet
    int desired = 2 + 2 * g_maxThreat;
    if (g_attackMode) desired += 3;
    if (g_numPlayers == 4) desired += 1;
    g_desiredMobile = clampi(desired, 2, 12);

    // coordinated wave target: one enemy planet for the whole surplus fleet
    g_waveTarget = -1;
    bool wantWave = g_attackMode || (g_endgame && !g_winningProd);
    if (wantWave && g_mobileCount >= (g_attackMode ? 5 : 3)) {
        double bestScore = 1e18;
        for (const auto& pl : g_planets) {
            if (pl.owner < 0 || pl.owner == g_me) continue;
            // defender strength: docked ships + undocked enemies near planet
            int defenders = 0;
            double defHp = 0;
            for (int sid : pl.docked) {
                const Ship* ds = shipById(sid);
                if (ds) { defenders++; defHp += ds->hp; }
            }
            for (const auto& s : g_ships) {
                if (s.owner == g_me || s.status != 0) continue;
                if (dist(s.pos(), pl.pos()) < pl.radius + 30) { defenders++; defHp += s.hp; }
            }
            double myDist = 1e9;
            for (const auto& s : g_ships) {
                if (s.owner != g_me || s.status != 0) continue;
                myDist = min(myDist, surfDist(s.pos(), pl.x, pl.y, pl.radius));
            }
            // prefer weakly defended, valuable, and reachable planets
            double score = defHp / 64.0 * 10.0 + defenders * 3.0 + myDist * 0.5 - pl.docks * 4.0;
            if (score < bestScore) { bestScore = score; g_waveTarget = pl.id; }
        }
    }

    // survival mode (4P): hopeless everywhere -> run to survive for placement
    g_survivalMode = false;
    if (g_numPlayers == 4 && g_turn > 60 && g_myTotalShips > 0) {
        int aliveOthers = 0;
        for (auto& kv : g_enemyUndocked) if (kv.second > 0) aliveOthers++;
        for (auto& kv : g_enemyPlanets) if (kv.second > 0) aliveOthers++;
        if (aliveOthers >= 1) {
            bool hopeless = true;
            for (size_t pi = 0; pi < g_planets.size(); pi++) {
                if (g_planets[pi].owner != g_me) continue;
                int e = 0, m = 0;
                for (const auto& s : g_ships) {
                    if (s.status != 0) continue;
                    double d = surfDist(s.pos(), g_planets[pi].x, g_planets[pi].y, g_planets[pi].radius);
                    if (d > 50) continue;
                    if (s.owner == g_me) m++; else e++;
                }
                if (e <= m + 3) { hopeless = false; break; }
            }
            g_survivalMode = hopeless;
        }
    }
}

// ---------------- movement ----------------
// Would endpoint of a move from p at `speed`/`ang` hit a planet (or leave map)?
static bool moveBlocked(const V& p, double ang, double speed) {
    double rad = ang * M_PI / 180.0;
    V end(p.x + speed * cos(rad), p.y + speed * sin(rad));
    V mid((p.x + end.x) / 2, (p.y + end.y) / 2);
    if (end.x < 1.5 || end.x > g_width - 1.5 || end.y < 1.5 || end.y > g_height - 1.5) return true;
    for (const auto& pl : g_planets) {
        double margin = g_pinfo[&pl - &g_planets[0]].damaged ? (pl.radius + EXPLOSION_RADIUS) : (pl.radius + 0.7);
        if (dist(end, pl.pos()) < margin) return true;
        if (dist(mid, pl.pos()) < margin) return true;
    }
    return false;
}

// Find thrust angle toward target avoiding planets/map edge/ships (with motion prediction).
static double safeAngle(const V& p, const V& target, double speed,
                        const vector<const Ship*>& avoidShips, double avoidShipDist) {
    double direct = angleTo(p, target);
    auto clear = [&](double ang) {
        if (moveBlocked(p, ang, speed)) return false;
        double rad = ang * M_PI / 180.0;
        V end(p.x + speed * cos(rad), p.y + speed * sin(rad));
        V mid((p.x + end.x) / 2, (p.y + end.y) / 2);
        for (const Ship* s : avoidShips) {
            // current position check (endpoint & midpoint)
            if (dist(end, s->pos()) < avoidShipDist) return false;
            if (dist(mid, s->pos()) < avoidShipDist * 0.8) return false;
            // motion prediction: other ships move too
            if (s->status == 0) {
                V pred = s->pos() + estVel(*s);
                if (dist(end, pred) < avoidShipDist + 0.8) return false;
            }
        }
        return true;
    };
    if (clear(direct)) return direct;
    static const double steps[] = {12, -12, 25, -25, 40, -40, 55, -55, 70, -70, 90, -90,
                                   110, -110, 135, -135, 160, -160, 180};
    for (double off : steps) {
        double ang = fmod(direct + off, 360.0);
        if (ang < 0) ang += 360.0;
        if (clear(ang)) return ang;
    }
    return direct;
}

static string thrustCmd(const Ship& me, const V& target, double speed,
                        const vector<const Ship*>& avoidShips, double avoidDist) {
    double ang = safeAngle(me.pos(), target, speed, avoidShips, avoidDist);
    int mag = (int)clampd(llround(speed), 0, 7);
    int iang = (int)llround(ang);
    if (iang >= 360) iang -= 360;
    if (iang < 0) iang += 360;
    char buf[64];
    snprintf(buf, sizeof(buf), "t %d %d %d", me.id, mag, iang);
    return string(buf);
}

// point at distance `off` beyond planet surface, on the side facing `from`
static V pointNearPlanet(const Planet& pl, const V& from, double off) {
    V dir = from - pl.pos();
    double d = hypot(dir.x, dir.y);
    if (d < 1e-6) dir = V(1, 0);
    else { dir.x /= d; dir.y /= d; }
    double r = pl.radius + off;
    return V(pl.x + dir.x * r, pl.y + dir.y * r);
}

// ---------------- combat targeting ----------------
struct TargetPick {
    double score = -1e18;
    const Ship* target = nullptr;
};

static TargetPick pickCombatTarget(const Ship& me, double engageRange) {
    TargetPick best;
    vector<const Ship*> candidates;
    for (const auto& s : g_ships) {
        if (s.owner == g_me) continue;
        if (s.status == 0) {
            if (dist(s.pos(), me.pos()) < engageRange) candidates.push_back(&s);
        } else {
            const Planet* pl = planetById(s.planet);
            if (pl && dist(pl->pos(), me.pos()) < pl->radius + 30) candidates.push_back(&s);
        }
    }
    if (candidates.empty()) return best;

    for (const Ship* cand : candidates) {
        double score = 0;
        double d = dist(cand->pos(), me.pos());
        score -= d * 1.0;

        if (cand->status == 2) score += 45;                       // docked: defenseless
        else if (cand->status == 1 || cand->status == 3) score += 55;  // docking/undocking

        score += (double)(MAX_HP - cand->hp) / MAX_HP * 35.0;     // finish wounded

        // near my planets? defend / capture opportunity
        const Planet* nearPl = nullptr;
        double bestPlD = 1e9;
        for (const auto& pl : g_planets) {
            double dp = dist(pl.pos(), cand->pos());
            if (dp < bestPlD) { bestPlD = dp; nearPl = &pl; }
        }
        if (nearPl && bestPlD < nearPl->radius + 25) {
            if (nearPl->owner == g_me) score += 40;
            else if (nearPl->owner >= 0) {
                int myDockedHere = 0;
                for (int sid : nearPl->docked) {
                    const Ship* ds = shipById(sid);
                    if (ds && ds->owner == g_me) myDockedHere++;
                }
                if (myDockedHere == 0) score += 30;  // capture opportunity
            }
        }

        // focus fire bonus
        int alliesNear = 0;
        for (const auto& s : g_ships) {
            if (s.owner != g_me || s.id == me.id || s.status != 0) continue;
            if (dist(s.pos(), cand->pos()) < 20) alliesNear++;
        }
        score += alliesNear * 12.0;

        // local strength: only undocked ships fight
        double myHp = 0, enemyHp = 0;
        int myCount = 0, enemyCount = 0;
        for (const auto& s : g_ships) {
            if (s.status != 0) continue;
            if (dist(s.pos(), cand->pos()) > 22) continue;
            if (s.owner == g_me) { myHp += s.hp; myCount++; }
            else { enemyHp += s.hp; enemyCount++; }
        }
        double ratio = enemyHp > 0 ? myHp / enemyHp : 2.0;
        if (ratio < 0.8) score -= 80;
        else if (ratio < 1.15) score -= 35;
        else if (ratio > 1.5) score += 10;
        if (enemyCount >= 3 && myCount < enemyCount) score -= 40;

        if (score > best.score) {
            best.score = score;
            best.target = cand;
        }
    }
    return best;
}

// ---------------- main ----------------
int main() {
    ios::sync_with_stdio(false);
    cin.tie(nullptr);

    // ---- init handshake (starter-kit order) ----
    string line;
    if (!getline(cin, line)) return 0;   // tag = player id
    g_me = atoi(line.c_str());
    if (!getline(cin, line)) return 0;   // dimensions
    {
        istringstream iss(line);
        if (!(iss >> g_width >> g_height)) return 0;
    }
    if (!getline(cin, line)) return 0;   // initial state (consume before sending name)

    cout << "Draconis" << "\n";
    cout.flush();

    vector<int> lastShipIds;
    (void)lastShipIds;
    int turn = 0;

    while (true) {
        if (!getline(cin, line)) break;

        auto turnStart = chrono::steady_clock::now();
        g_turn = turn;

        bool ok = false;
        try { ok = parseState(line); } catch (...) { ok = false; }

        if (!ok || line.find_first_not_of(" \t\r\n") == string::npos) {
            // malformed/empty state: emit no commands (ships hold position)
            cout << "\n";
            cout.flush();
            turn++;
            continue;
        }

        rebuildIndices();
        lastShipIds.clear();
        for (const auto& s : g_ships) if (s.owner == g_me) lastShipIds.push_back(s.id);
        // NOTE: g_prevPos still holds last turn's positions here; estVel uses it.
        // It gets updated at end of turn via updatePrevPos().

        computePlanetInfo();
        assessGlobal();

        vector<const Ship*> myShips;
        vector<const Ship*> myAll;
        vector<const Ship*> avoidShips;
        for (const auto& s : g_ships) {
            avoidShips.push_back(&s);
            if (s.owner == g_me) {
                myAll.push_back(&s);
                if (s.status == 0) myShips.push_back(&s);
            }
        }
        // wounded ships first
        sort(myShips.begin(), myShips.end(), [](const Ship* a, const Ship* b) { return a->hp < b->hp; });

        // reservations
        unordered_map<int, int> slotReserve;    // planet id -> committed ships
        unordered_map<int, int> combatAssign;   // enemy ship id -> my ships assigned

        int mobileCount = g_mobileCount;

        ostringstream out;
        bool firstCmd = true;
        auto emit = [&](const string& cmd) {
            if (!firstCmd) out << " ";
            out << cmd;
            firstCmd = false;
        };

        // coordinated wave needs mobile ships: undock from safe, over-stocked planets
        if (g_attackMode && (g_mobileCount + g_myDocking) < 5) {
            for (size_t pi = 0; pi < g_planets.size(); pi++) {
                const Planet& pl = g_planets[pi];
                if (pl.owner != g_me) continue;
                if (g_pinfo[pi].myDocked < 3) continue;
                bool safe = true;
                for (const auto& s : g_ships) {
                    if (s.owner == g_me || s.status != 0) continue;
                    if (surfDist(s.pos(), pl.x, pl.y, pl.radius) < 35) { safe = false; break; }
                }
                if (!safe) continue;
                for (int sid : pl.docked) {
                    const Ship* ds = shipById(sid);
                    if (ds && ds->status == 2) {
                        char buf[64];
                        snprintf(buf, sizeof(buf), "u %d", sid);
                        emit(buf);
                        break;
                    }
                }
                break;  // at most one undock order per turn
            }
        }

        bool timeUp = false;
        int shipIdx = 0;

        for (const Ship* me : myShips) {
            shipIdx++;
            if (shipIdx % 8 == 0) {
                auto el = chrono::duration_cast<chrono::milliseconds>(
                    chrono::steady_clock::now() - turnStart).count();
                if (el > 1500) { timeUp = true; break; }
            }

            V myPos = me->pos();

            // ---------- survival mode ----------
            if (g_survivalMode) {
                double bestScore = -1e18, bestAng = 0;
                for (int a = 0; a < 360; a += 15) {
                    double rad = a * M_PI / 180.0;
                    V p(myPos.x + 25 * cos(rad), myPos.y + 25 * sin(rad));
                    p.x = clampd(p.x, 6, g_width - 6);
                    p.y = clampd(p.y, 6, g_height - 6);
                    double minED = 1e9;
                    for (const auto& s : g_ships) {
                        if (s.owner == g_me) continue;
                        minED = min(minED, dist(p, s.pos()));
                    }
                    for (const auto& pl : g_planets) minED = min(minED, surfDist(p, pl.x, pl.y, pl.radius));
                    if (minED > bestScore) { bestScore = minED; bestAng = a; }
                }
                char buf[64];
                snprintf(buf, sizeof(buf), "t %d 7 %d", me->id, (int)bestAng);
                emit(buf);
                continue;
            }

            // ---------- 1. flee ----------
            {
                int enemiesNear = 0;
                double nearestEnemy = 1e9;
                const Ship* nearest = nullptr;
                for (const auto& s : g_ships) {
                    if (s.owner == g_me || s.status != 0) continue;
                    double d = dist(s.pos(), myPos);
                    if (d < 30) enemiesNear++;
                    if (d < nearestEnemy) { nearestEnemy = d; nearest = &s; }
                }
                bool flee = (me->hp < 90 && nearestEnemy < 25) ||
                            (enemiesNear >= 2 && me->hp < 150 && nearestEnemy < 15);
                if (!flee && enemiesNear >= 2) {
                    // healthy but locally outgunned: disengage
                    double myHpL = 0, enemyHpL = 0;
                    for (const auto& s : g_ships) {
                        if (s.status != 0) continue;
                        double d = dist(s.pos(), myPos);
                        if (d > 20) continue;
                        if (s.owner == g_me) myHpL += s.hp; else enemyHpL += s.hp;
                    }
                    if (enemyHpL > myHpL * 1.4) flee = true;
                }
                if (flee && nearest) {
                    // flee from the centroid of nearby enemies (stable direction)
                    V cen(0, 0); int cenN = 0;
                    for (const auto& s : g_ships) {
                        if (s.owner == g_me || s.status != 0) continue;
                        if (dist(s.pos(), myPos) < 35) { cen = cen + s.pos(); cenN++; }
                    }
                    V away;
                    if (cenN > 0) {
                        cen = cen * (1.0 / cenN);
                        away = myPos * 2 - cen;
                    } else {
                        away = myPos * 2 - nearest->pos();
                    }
                    away.x = clampd(away.x, 12, g_width - 12);
                    away.y = clampd(away.y, 12, g_height - 12);
                    emit(thrustCmd(*me, away, MAX_SPEED, avoidShips, 2.0));
                    continue;
                }
            }

            // ---------- 1.5 wounded-ship retirement (no regen: preserve & use safely) ----------
            if (me->hp < 90) {
                V cen(0, 0); int cenN = 0; double nearestD = 1e9;
                for (const auto& s : g_ships) {
                    if (s.owner == g_me || s.status != 0) continue;
                    double d = dist(s.pos(), myPos);
                    if (d < nearestD) nearestD = d;
                    if (d < 40) { cen = cen + s.pos(); cenN++; }
                }
                if (cenN > 0 && nearestD < 28) {
                    cen = cen * (1.0 / cenN);
                    V away = myPos * 2 - cen;
                    away.x = clampd(away.x, 12, g_width - 12);
                    away.y = clampd(away.y, 12, g_height - 12);
                    emit(thrustCmd(*me, away, MAX_SPEED, avoidShips, 2.0));
                    continue;
                }
                // safe for now: dock on my planet (prefer one far from enemies)
                double bestScore = -1e18;
                const Planet* bestPl = nullptr;
                for (size_t pi = 0; pi < g_planets.size(); pi++) {
                    const Planet& pl = g_planets[pi];
                    if (pl.owner != g_me) continue;
                    const PlanetInfo& info = g_pinfo[pi];
                    if (info.freeSlots - slotReserve[pl.id] <= 0) continue;
                    double dSurf = surfDist(myPos, pl.x, pl.y, pl.radius);
                    double score = clampd(info.minEnemyDist, 0, 60) * 2.0 - dSurf * 0.5;
                    if (score > bestScore) { bestScore = score; bestPl = &pl; }
                }
                if (!bestPl) {
                    // else colonize a safe unowned planet
                    for (size_t pi = 0; pi < g_planets.size(); pi++) {
                        const Planet& pl = g_planets[pi];
                        if (pl.owner != -1) continue;
                        const PlanetInfo& info = g_pinfo[pi];
                        if (info.freeSlots - slotReserve[pl.id] <= 0) continue;
                        if (info.minEnemyDist < 35) continue;
                        double dSurf = surfDist(myPos, pl.x, pl.y, pl.radius);
                        double score = -dSurf;
                        if (score > bestScore) { bestScore = score; bestPl = &pl; }
                    }
                }
                if (bestPl) {
                    slotReserve[bestPl->id]++;
                    double dSurf = surfDist(myPos, bestPl->x, bestPl->y, bestPl->radius);
                    if (dSurf <= DOCK_RADIUS + SHIP_RADIUS) {
                        char buf[64];
                        snprintf(buf, sizeof(buf), "d %d %d", me->id, bestPl->id);
                        emit(buf);
                    } else {
                        V target = pointNearPlanet(*bestPl, myPos, DOCK_RADIUS + SHIP_RADIUS + 0.5);
                        double speed = MAX_SPEED;
                        if (dSurf < 8.0) speed = clampd(ceil(dSurf) - 4.0, 1.0, MAX_SPEED);
                        emit(thrustCmd(*me, target, speed, avoidShips, 1.6));
                    }
                    continue;
                }
                // nothing safe to do: hold position (preserve the ship)
                char buf[64];
                snprintf(buf, sizeof(buf), "t %d 0 0", me->id);
                emit(buf);
                continue;
            }

            // ---------- 2. combat ----------
            {
                double engageRange = 30;
                TargetPick ts = pickCombatTarget(*me, engageRange);

                // defensive reaction: an enemy within 9 is shooting us — fight back
                // at the weakest enemy within 14 (focus the threat).
                const Ship* defensive = nullptr;
                double bestDefHp = 1e9;
                bool threatened = false;
                for (const auto& s : g_ships) {
                    if (s.owner == g_me || s.status != 0) continue;
                    double d = dist(s.pos(), myPos);
                    if (d < 6.5) threatened = true;
                    if (d < 14 && s.hp < bestDefHp) { bestDefHp = s.hp; defensive = &s; }
                }
                // only fight back if not badly outgunned locally
                if (threatened) {
                    double myHpL = 0, enemyHpL = 0;
                    for (const auto& s : g_ships) {
                        if (s.status != 0) continue;
                        if (dist(s.pos(), myPos) > 20) continue;
                        if (s.owner == g_me) myHpL += s.hp; else enemyHpL += s.hp;
                    }
                    if (myHpL < enemyHpL * 0.75) threatened = false;  // flee instead (handled below)
                }

                bool engage = false;
                const Ship* tgt = nullptr;
                // wave discipline: while marching to the wave target, ignore minor targets
                double engageBar = 0;
                if (g_waveTarget >= 0) {
                    const Planet* wpl = planetById(g_waveTarget);
                    if (wpl && surfDist(myPos, wpl->x, wpl->y, wpl->radius) > 40) engageBar = 25;
                }
                // endgame: ahead on production -> turtle (no offensive fights);
                //         behind -> all-in (attack anything)
                if (g_endgame && g_winningProd) engageBar = 1e9;
                else if (g_endgame && !g_winningProd) engageBar = -30;
                if (ts.target && ts.target->status != 0 && dist(ts.target->pos(), myPos) < 22) {
                    engage = true;  // defenseless target in reach: free damage
                    tgt = ts.target;
                } else if (ts.target && ts.score > engageBar) {
                    engage = true;
                    tgt = ts.target;
                } else if (threatened && defensive) {
                    engage = true;
                    tgt = defensive;
                }

                if (engage) {
                    V tgtPos = tgt->pos();
                    // lead moving targets (predict one step ahead) — helps catch fleeing ships
                    if (tgt->status == 0) {
                        V v = estVel(*tgt);
                        tgtPos = tgtPos + v;
                    }
                    double d = dist(myPos, tgtPos);

                    // attack point: for docked/docking targets, stay outside planet
                    V attackPoint = tgtPos;
                    if (tgt->status != 0) {
                        const Planet* pl = planetById(tgt->planet);
                        if (pl) {
                            V dir = tgtPos - pl->pos();
                            double dd = hypot(dir.x, dir.y);
                            if (dd > 1e-6) { dir.x /= dd; dir.y /= dd; }
                            attackPoint = tgtPos + dir * (WEAPON_RADIUS - 0.5);
                            if (surfDist(attackPoint, pl->x, pl->y, pl->radius) < 1.5) {
                                attackPoint = pointNearPlanet(*pl, tgtPos, WEAPON_RADIUS + 1.5);
                            }
                        }
                    }

                    if (d > WEAPON_RADIUS - 0.3) {
                        emit(thrustCmd(*me, attackPoint, MAX_SPEED, avoidShips, 1.6));
                    } else {
                        // in range: hold & shoot, or retreat if losing
                        double myHp = 0, enemyHp = 0;
                        for (const auto& s : g_ships) {
                            if (s.status != 0) continue;
                            if (dist(s.pos(), tgtPos) > 20) continue;
                            if (s.owner == g_me) myHp += s.hp; else enemyHp += s.hp;
                        }
                        if (me->hp < 70 || myHp < enemyHp * 0.8) {
                            V away = myPos * 2 - tgtPos;
                            away.x = clampd(away.x, 12, g_width - 12);
                            away.y = clampd(away.y, 12, g_height - 12);
                            emit(thrustCmd(*me, away, MAX_SPEED, avoidShips, 2.0));
                        } else if (d <= WEAPON_RADIUS - 0.8) {
                            // hold & shoot (don't close further: ship-ship collision kills both)
                            char buf[64];
                            snprintf(buf, sizeof(buf), "t %d 0 0", me->id);
                            emit(buf);
                        } else {
                            emit(thrustCmd(*me, tgtPos, 1, avoidShips, 1.6));
                        }
                    }
                    continue;
                }
            }

            // ---------- 3. attack wave: coordinated swarm on one enemy planet ----------
            bool waveActive = g_waveTarget >= 0 &&
                ((g_attackMode && mobileCount > g_desiredMobile) ||
                 (g_endgame && !g_winningProd && mobileCount >= 2));
            if (waveActive) {
                const Planet* targetPl = planetById(g_waveTarget);
                if (targetPl && (targetPl->owner < 0 || targetPl->owner == g_me)) {
                    // wave target gone/ours: fall through to other roles this turn
                } else if (targetPl) {
                    double bestD = surfDist(myPos, targetPl->x, targetPl->y, targetPl->radius);
                    if (bestD > WEAPON_RADIUS + 2) {
                        // approach from our side of the planet ring (natural spread)
                        V goal = pointNearPlanet(*targetPl, myPos, WEAPON_RADIUS + 3);
                        emit(thrustCmd(*me, goal, MAX_SPEED, avoidShips, 1.6));
                        continue;
                    }
                    // arrived: combat role handles the assault next turns
                }
            }

            // ---------- 4. colonize ----------
            {
                double bestScore = -1e18;
                const Planet* bestPl = nullptr;
                for (size_t pi = 0; pi < g_planets.size(); pi++) {
                    const Planet& pl = g_planets[pi];
                    if (pl.owner != -1) continue;
                    const PlanetInfo& info = g_pinfo[pi];
                    if (info.freeSlots - slotReserve[pl.id] <= 0) continue;

                    double dSurf = surfDist(myPos, pl.x, pl.y, pl.radius);
                    double score = pl.docks * 15.0 + pl.radius * 2.0 - dSurf * 1.4;

                    int nearby = 0;
                    for (const auto& pl2 : g_planets) {
                        if (pl2.id != pl.id && dist(pl.pos(), pl2.pos()) < 45) nearby++;
                    }
                    score += nearby * 4.0;

                    if (info.threat > 0) score -= info.threat * 20.0;
                    if (info.minEnemyDist < 18) score -= 30;
                    // 4P early: avoid planets near enemy starting areas
                    if (g_numPlayers == 4 && g_turn < 40) {
                        for (const auto& s : g_ships) {
                            if (s.owner == g_me || s.status != 0) continue;
                            if (dist(s.pos(), pl.pos()) < 50) { score -= 25; break; }
                        }
                    }

                    if (g_turn < 60) {
                        double minMyD = 1e9;
                        for (const Ship* s : myAll) minMyD = min(minMyD, dist(s->pos(), pl.pos()));
                        score -= minMyD * 0.25;
                    }

                    if (score > bestScore) { bestScore = score; bestPl = &pl; }
                }

                if (bestPl && (bestScore > 0 || mobileCount > g_desiredMobile)) {
                    slotReserve[bestPl->id]++;
                    double dSurf = surfDist(myPos, bestPl->x, bestPl->y, bestPl->radius);
                    if (dSurf <= DOCK_RADIUS + SHIP_RADIUS) {
                        char buf[64];
                        snprintf(buf, sizeof(buf), "d %d %d", me->id, bestPl->id);
                        emit(buf);
                    } else {
                        V target = pointNearPlanet(*bestPl, myPos, DOCK_RADIUS + SHIP_RADIUS + 0.5);
                        double speed = MAX_SPEED;
                        if (dSurf < 8.0) speed = clampd(ceil(dSurf) - 4.0, 1.0, MAX_SPEED);
                        emit(thrustCmd(*me, target, speed, avoidShips, 1.6));
                    }
                    continue;
                }
            }

            // ---------- 5. economy: dock surplus ----------
            {
                bool shouldDock = mobileCount > g_desiredMobile;
                if (g_endgame && g_winningProd) shouldDock = true;        // turtle: dock everything
                else if (g_endgame && !g_winningProd) shouldDock = false; // all-in: keep ships mobile
                if (!shouldDock && g_turn > 25 && !g_myPlanets.empty()) {
                    bool enemyNearMyPlanets = false;
                    for (size_t pi = 0; pi < g_planets.size(); pi++) {
                        if (g_planets[pi].owner == g_me && g_pinfo[pi].threat > 0) {
                            enemyNearMyPlanets = true; break;
                        }
                    }
                    if (!enemyNearMyPlanets && g_myUndocked >= 2) shouldDock = true;
                }

                if (shouldDock) {
                    double bestScore = -1e18;
                    const Planet* bestPl = nullptr;
                    for (size_t pi = 0; pi < g_planets.size(); pi++) {
                        const Planet& pl = g_planets[pi];
                        if (pl.owner != g_me) continue;
                        const PlanetInfo& info = g_pinfo[pi];
                        if (info.freeSlots - slotReserve[pl.id] <= 0) continue;
                        double dSurf = surfDist(myPos, pl.x, pl.y, pl.radius);
                        double score = info.freeSlots * 6.0 - dSurf * 1.0 + pl.docks * 2.0;
                        if (score > bestScore) { bestScore = score; bestPl = &pl; }
                    }
                    if (bestPl) {
                        slotReserve[bestPl->id]++;
                        double dSurf = surfDist(myPos, bestPl->x, bestPl->y, bestPl->radius);
                        if (dSurf <= DOCK_RADIUS + SHIP_RADIUS) {
                            char buf[64];
                            snprintf(buf, sizeof(buf), "d %d %d", me->id, bestPl->id);
                            emit(buf);
                        } else {
                            V target = pointNearPlanet(*bestPl, myPos, DOCK_RADIUS + SHIP_RADIUS + 0.5);
                            double speed = MAX_SPEED;
                            if (dSurf < 8.0) speed = clampd(ceil(dSurf) - 4.0, 1.0, MAX_SPEED);
                            emit(thrustCmd(*me, target, speed, avoidShips, 1.6));
                        }
                        continue;
                    }
                }
            }

            // ---------- 6. patrol ----------
            {
                V goal;
                bool hasGoal = false;
                int worstThreat = 0;
                const Planet* worstPl = nullptr;
                for (size_t pi = 0; pi < g_planets.size(); pi++) {
                    if (g_planets[pi].owner != g_me) continue;
                    if (g_pinfo[pi].threat > worstThreat) {
                        worstThreat = g_pinfo[pi].threat;
                        worstPl = &g_planets[pi];
                    }
                }
                if (worstPl && worstThreat > 0) {
                    goal = pointNearPlanet(*worstPl, myPos, 12);
                    hasGoal = true;
                } else if (!g_myPlanets.empty()) {
                    const Planet* bigPl = nullptr;
                    for (size_t pi = 0; pi < g_planets.size(); pi++) {
                        if (g_planets[pi].owner != g_me) continue;
                        if (!bigPl || g_planets[pi].docks > bigPl->docks) bigPl = &g_planets[pi];
                    }
                    if (bigPl) { goal = pointNearPlanet(*bigPl, myPos, 15); hasGoal = true; }
                }
                if (!hasGoal) goal = V(g_width / 2.0, g_height / 2.0);

                double d = dist(myPos, goal);
                if (d > 6) {
                    emit(thrustCmd(*me, goal, MAX_SPEED, avoidShips, 1.6));
                } else {
                    char buf[64];
                    snprintf(buf, sizeof(buf), "t %d 0 0", me->id);
                    emit(buf);
                }
                continue;
            }
        }

        if (timeUp) {
            // ships without commands simply hold; flush what we have
        }

        cout << out.str() << "\n";
        cout.flush();
        updatePrevPos();
        turn++;
    }
    return 0;
}