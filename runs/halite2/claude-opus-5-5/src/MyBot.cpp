// Wyrm - Halite II bot (C++17)
// Single-file bot: parsing, exact-motion collision-free navigation, target assignment,
// and count/health based local combat evaluation.
#include <bits/stdc++.h>
using namespace std;

static const double PI = acos(-1.0);
static const double SHIP_R = 0.5;
static const double ATK_R = 6.0;  // verified: attack when center distance <= 6.0
static const double MAXV = 7.0;

// ---------------------------------------------------------------- parameters
struct Params {
    double colonizeValue = 60;
    double spotValue = 1.5;
    double contestPenalty = 20;
    double attackDockedValue = 125;
    double defenderPenalty = 6;
    double fightValue = 45;
    double defendValue = 95;
    double defendRange = 35;
    double distW = 1.0;
    double aggr = 1.0;  // attack when support >= enemy * aggr
    double dangerW = 30.0;
    double dangerBase = 6.0;
    double reach = 12.0;  // full-weight enemy reach (7 move + 5..6 range)
    double reachFade = 2.5;
    double supportR = 6.0;
    double supportRUn = 8.0;  // support radius for allies not yet planned
    double dockSafeR = 30.0;
    double dockSafeTurns = 6;  // early-game projected threat horizon
    double spongeW = 0.35;
    double attackW = 8.0;
    double ramHp = 64;
    double rush = 0;  // 1: initial ships rush in 2p
    double rushTurns = 60;
    double hide4p = 1;
    double fightCap = 2;
    double defendCap = 3;
    double dockedCap = 2;
    double order = 0;     // 0: front-first planning, 1: back-first
    double retarget = 18; // local re-targeting radius (0=off)
    double chasePen = 0;  // penalty for chasing armed enemies moving away
    double planetSafeR = 0;   // colonize target safety radius (0=off)
    double unsafePen = 80;
    double dockSafeEarlyR = 0;  // early 2p dock safety radius (0=off)
    double regroupW = 0;
    double passes = 1;
    double simMicro = 0;  // score per 64hp of sim value (0=off)
    double simRounds = 2;
    double simLossW = 1.0;
    double simKillB = 100;
    double simMinW = 0.5;
    double simDockedW = 1.3;
};
static Params PR;

static const char* DEFAULT_4P = "";
static void loadParams(const char* e) {
    if (!e) return;
    map<string, double*> m = {
        {"colonizeValue", &PR.colonizeValue}, {"spotValue", &PR.spotValue},
        {"contestPenalty", &PR.contestPenalty}, {"attackDockedValue", &PR.attackDockedValue},
        {"defenderPenalty", &PR.defenderPenalty}, {"fightValue", &PR.fightValue},
        {"defendValue", &PR.defendValue}, {"defendRange", &PR.defendRange},
        {"distW", &PR.distW}, {"aggr", &PR.aggr}, {"dangerW", &PR.dangerW},
        {"dangerBase", &PR.dangerBase}, {"reach", &PR.reach}, {"reachFade", &PR.reachFade},
        {"supportR", &PR.supportR}, {"supportRUn", &PR.supportRUn}, {"dockSafeR", &PR.dockSafeR},
        {"dockSafeTurns", &PR.dockSafeTurns}, {"spongeW", &PR.spongeW}, {"attackW", &PR.attackW},
        {"ramHp", &PR.ramHp}, {"rush", &PR.rush}, {"rushTurns", &PR.rushTurns}, {"hide4p", &PR.hide4p},
        {"fightCap", &PR.fightCap}, {"defendCap", &PR.defendCap}, {"dockedCap", &PR.dockedCap},
        {"order", &PR.order}, {"retarget", &PR.retarget}, {"chasePen", &PR.chasePen},
        {"planetSafeR", &PR.planetSafeR}, {"unsafePen", &PR.unsafePen}, {"dockSafeEarlyR", &PR.dockSafeEarlyR},
        {"regroupW", &PR.regroupW}, {"passes", &PR.passes},
        {"simMicro", &PR.simMicro}, {"simRounds", &PR.simRounds}, {"simLossW", &PR.simLossW},
        {"simKillB", &PR.simKillB}, {"simMinW", &PR.simMinW}, {"simDockedW", &PR.simDockedW},
    };
    string s(e);
    stringstream ss(s);
    string kv;
    while (getline(ss, kv, ',')) {
        auto p = kv.find('=');
        if (p == string::npos) continue;
        string k = kv.substr(0, p);
        double v = atof(kv.substr(p + 1).c_str());
        auto it = m.find(k);
        if (it != m.end()) *it->second = v;
    }
}

// ---------------------------------------------------------------- state
struct Ship {
    int id, owner;
    double x, y;
    int hp;
    int dock;  // 0 undocked 1 docking 2 docked 3 undocking
    int planet;
    int prog;
    int cd;
};
struct Planet {
    int id;
    double x, y;
    int hp;
    double r;
    int spots;
    int prod, rem;
    int owner;  // -1 none
    vector<int> docked;
};

static int W, H, ME, NP = 0, TURN = 0, MAXTURN = 300, INIT_PLAYERS = 2;
static vector<Ship> S;
static vector<Planet> P;
static unordered_map<int, int> sIdx, pIdx;
static unordered_map<int, pair<double, double>> prevPos;  // enemy ship id -> last position
static double COS_T[360], SIN_T[360];
static FILE* LOGF = nullptr;
static chrono::steady_clock::time_point turnStart;

static double elapsedMs() {
    return chrono::duration<double, milli>(chrono::steady_clock::now() - turnStart).count();
}

static void logf_(const char* fmt, ...) {
    if (!LOGF) return;
    va_list ap;
    va_start(ap, fmt);
    vfprintf(LOGF, fmt, ap);
    va_end(ap);
    fflush(LOGF);
}

// ---------------------------------------------------------------- parsing
struct Tok {
    const char* p;
    explicit Tok(const string& s) : p(s.c_str()) {}
    double d() {
        char* e;
        double v = strtod(p, &e);
        p = e;
        return v;
    }
    long i() {
        char* e;
        long v = strtol(p, &e, 10);
        p = e;
        return v;
    }
};

static void parseMap(const string& line) {
    Tok t(line);
    S.clear();
    P.clear();
    sIdx.clear();
    pIdx.clear();
    int np = t.i();
    NP = np;
    for (int k = 0; k < np; k++) {
        int pid = t.i();
        int ns = t.i();
        for (int j = 0; j < ns; j++) {
            Ship s;
            s.owner = pid;
            s.id = t.i();
            s.x = t.d();
            s.y = t.d();
            s.hp = t.i();
            t.d();
            t.d();
            s.dock = t.i();
            s.planet = t.i();
            s.prog = t.i();
            s.cd = t.i();
            sIdx[s.id] = (int)S.size();
            S.push_back(s);
        }
    }
    int npl = t.i();
    for (int k = 0; k < npl; k++) {
        Planet p;
        p.id = t.i();
        p.x = t.d();
        p.y = t.d();
        p.hp = t.i();
        p.r = t.d();
        p.spots = t.i();
        p.prod = t.i();
        p.rem = t.i();
        int owned = t.i();
        int ow = t.i();
        p.owner = owned ? ow : -1;
        int nd = t.i();
        for (int j = 0; j < nd; j++) p.docked.push_back(t.i());
        pIdx[p.id] = (int)P.size();
        P.push_back(p);
    }
}

// ---------------------------------------------------------------- geometry
static inline double dist2(double ax, double ay, double bx, double by) {
    double dx = ax - bx, dy = ay - by;
    return dx * dx + dy * dy;
}
static inline double dist(double ax, double ay, double bx, double by) { return sqrt(dist2(ax, ay, bx, by)); }

// min distance from point c to segment a-b
static inline double segPointDist(double ax, double ay, double bx, double by, double cx, double cy) {
    double dx = bx - ax, dy = by - ay;
    double l2 = dx * dx + dy * dy;
    double t = 0;
    if (l2 > 1e-12) {
        t = ((cx - ax) * dx + (cy - ay) * dy) / l2;
        if (t < 0) t = 0;
        if (t > 1) t = 1;
    }
    double px = ax + dx * t, py = ay + dy * t;
    return dist(px, py, cx, cy);
}

// detour-aware path length estimate from p to g around the given planets
static double pathDist(double px, double py, double gx, double gy, const vector<int>& pls) {
    double d = dist(px, py, gx, gy);
    if (d < 1e-9) return 0;
    double extra = 0;
    for (int pi : pls) {
        const Planet& pl = P[pi];
        double R = pl.r + 0.7;
        if (segPointDist(px, py, gx, gy, pl.x, pl.y) >= R) continue;
        double ax = px - pl.x, ay = py - pl.y, bx = gx - pl.x, by = gy - pl.y;
        double a0 = sqrt(ax * ax + ay * ay), b0 = sqrt(bx * bx + by * by);
        double a = max(a0, R + 0.01), b = max(b0, R + 0.01);
        double ca = (ax * bx + ay * by) / (a0 * b0 + 1e-12);
        ca = max(-1.0, min(1.0, ca));
        double th = acos(ca);
        double arc = th - acos(R / a) - acos(R / b);
        if (arc < 0) arc = 0;
        double L = sqrt(a * a - R * R) + sqrt(b * b - R * R) + R * arc;
        double ex = L - d;
        if (ex > 0) extra += ex;
    }
    return d + extra;
}

// ---------------------------------------------------------------- per-turn analysis
static vector<int> myAll, myFree, myDockedV, enArmed, enUnarmed;
static vector<int> shipCount;      // per player
static vector<int> dockedCount;    // per player
static vector<double> enVx, enVy;  // per S index (estimated velocity)

struct Plan {
    bool committed = false;
    double vx = 0, vy = 0;
    int type = 0;  // 0 none/stay, 1 thrust, 2 dock, 3 undock
    int thrust = 0, angle = 0, planet = -1;
};
static vector<Plan> plan;  // per S index (only mine used)

static inline double hpW(int hp) { return max(0.2, hp / 255.0); }
static inline bool armed(const Ship& s) { return s.dock == 0 || (s.dock == 3 && s.prog <= 1); }

// ---------------------------------------------------------------- targets
enum TType { T_NONE = 0, T_COLONIZE, T_ATTACK_DOCKED, T_FIGHT, T_DEFEND, T_HIDE };
struct Target {
    int type;
    int pi;  // planet index
    int si;  // ship index (enemy)
    double x, y;
    double value;
    int cap;
};
struct Assign {
    int type = T_NONE;
    int planet = -1;  // planet index for colonize
    int target = -1;  // enemy ship index
    double gx = 0, gy = 0, arrive = 0;
    int ignorePlanet = -1;  // planet id excluded from detour cost
};
static vector<Assign> asg;  // per S index

// ---------------------------------------------------------------- movement checks
static const double OWN_MARGIN = 0.08;
static const double PLANET_MARGIN = 0.12;
static const double EN_MARGIN = 0.15;

static bool moveOK(int si, double vx, double vy, const vector<int>& nearOwn, const vector<int>& nearEn,
                   const vector<int>& nearPl, int ramTarget) {
    const Ship& s = S[si];
    double ex = s.x + vx, ey = s.y + vy;
    if (ex < 1.0 || ey < 1.0 || ex > W - 1.0 || ey > H - 1.0) return false;
    for (int pi : nearPl) {
        const Planet& pl = P[pi];
        if (segPointDist(s.x, s.y, ex, ey, pl.x, pl.y) < pl.r + SHIP_R + PLANET_MARGIN) return false;
    }
    for (int oi : nearOwn) {
        const Ship& o = S[oi];
        const Plan& op = plan[oi];
        double dx = s.x - o.x, dy = s.y - o.y;
        double dvx = vx - op.vx, dvy = vy - op.vy;
        if (segPointDist(dx, dy, dx + dvx, dy + dvy, 0, 0) < 2 * SHIP_R + OWN_MARGIN) return false;
    }
    for (int ei : nearEn) {
        if (ei == ramTarget) continue;
        const Ship& e = S[ei];
        if (segPointDist(s.x, s.y, ex, ey, e.x, e.y) < 2 * SHIP_R + EN_MARGIN) return false;
    }
    return true;
}

// ---------------------------------------------------------------- analysis
static void analyze() {
    myAll.clear();
    myFree.clear();
    myDockedV.clear();
    enArmed.clear();
    enUnarmed.clear();
    shipCount.assign(max(4, NP), 0);
    dockedCount.assign(max(4, NP), 0);
    enVx.assign(S.size(), 0);
    enVy.assign(S.size(), 0);
    for (int i = 0; i < (int)S.size(); i++) {
        const Ship& s = S[i];
        shipCount[s.owner]++;
        if (s.dock) dockedCount[s.owner]++;
        if (s.owner == ME) {
            myAll.push_back(i);
            if (s.dock == 0)
                myFree.push_back(i);
            else
                myDockedV.push_back(i);
        } else {
            if (armed(s))
                enArmed.push_back(i);
            else
                enUnarmed.push_back(i);
            auto it = prevPos.find(s.id);
            if (it != prevPos.end()) {
                enVx[i] = s.x - it->second.first;
                enVy[i] = s.y - it->second.second;
            }
        }
    }
}

static void savePrev() {
    prevPos.clear();
    for (auto& s : S)
        if (s.owner != ME) prevPos[s.id] = {s.x, s.y};
}

static int alivePlayers() {
    int c = 0;
    for (int x : shipCount)
        if (x > 0) c++;
    return c;
}

static int nearestEnemyShip(double x, double y, bool armedOnly) {
    double best = 1e18;
    int bi = -1;
    for (int i = 0; i < (int)S.size(); i++) {
        if (S[i].owner == ME) continue;
        if (armedOnly && !armed(S[i])) continue;
        double d = dist2(S[i].x, S[i].y, x, y);
        if (d < best) best = d, bi = i;
    }
    return bi;
}

static void setEnemyGoal(int si, int ei, int type) {
    Assign& a = asg[si];
    a.type = type;
    a.target = ei;
    a.planet = -1;
    a.ignorePlanet = -1;
    const Ship& e = S[ei];
    if (armed(e)) {
        a.gx = e.x + enVx[ei];
        a.gy = e.y + enVy[ei];
        a.arrive = 3.0;
    } else {
        a.gx = e.x;
        a.gy = e.y;
        a.arrive = 4.0;
    }
}

// ------------------------------------------------------------ hiding (4p survival)
static vector<char> hider;
static void chooseHiders() {
    hider.assign(S.size(), 0);
    if (!PR.hide4p || INIT_PLAYERS < 3) return;
    if (alivePlayers() < 3) return;
    if (TURN < 40) return;
    int mine = shipCount[ME];
    int maxEn = 0;
    for (int p = 0; p < (int)shipCount.size(); p++)
        if (p != ME) maxEn = max(maxEn, shipCount[p]);
    bool weak = mine * 4 < maxEn || (dockedCount[ME] == 0 && mine * 2 < maxEn);
    if (!weak) return;
    // choose up to 2 free ships farthest from enemies
    vector<pair<double, int>> c;
    for (int si : myFree) {
        int ei = nearestEnemyShip(S[si].x, S[si].y, true);
        double d = ei >= 0 ? dist(S[ei].x, S[ei].y, S[si].x, S[si].y) : 1e9;
        c.push_back({-d, si});
    }
    sort(c.begin(), c.end());
    int nh = min((int)c.size(), mine <= 4 ? (int)c.size() : 2);
    for (int k = 0; k < nh; k++) hider[c[k].second] = 1;
}

static void hideGoal(int si) {
    // corner farthest from enemy armed ships, weighted
    double cx[4] = {2, (double)W - 2, 2, (double)W - 2};
    double cy[4] = {2, 2, (double)H - 2, (double)H - 2};
    double best = -1e18;
    int bk = 0;
    for (int k = 0; k < 4; k++) {
        double sc = 0;
        double mind = 1e9;
        for (int ei : enArmed) mind = min(mind, dist(S[ei].x, S[ei].y, cx[k], cy[k]));
        sc = mind - 0.3 * dist(S[si].x, S[si].y, cx[k], cy[k]);
        if (sc > best) best = sc, bk = k;
    }
    Assign& a = asg[si];
    a.type = T_HIDE;
    a.gx = cx[bk];
    a.gy = cy[bk];
    a.arrive = 0;
    a.ignorePlanet = -1;
}

// ------------------------------------------------------------ assignment
static void computeAssignments() {
    int n = S.size();
    asg.assign(n, Assign());
    vector<Target> T;
    bool rushing = PR.rush > 0 && INIT_PLAYERS == 2 && TURN < PR.rushTurns && dockedCount[ME] == 0;

    if (!rushing) {
        for (int pi = 0; pi < (int)P.size(); pi++) {
            const Planet& pl = P[pi];
            if (pl.owner == -1 || pl.owner == ME) {
                int freeSpots = pl.spots - (int)pl.docked.size();
                if (freeSpots <= 0) continue;
                double enemyNear = 0;
                for (int ei : enArmed) {
                    double d = dist(S[ei].x, S[ei].y, pl.x, pl.y) - pl.r;
                    if (d < 25) enemyNear += hpW(S[ei].hp);
                }
                double v = PR.colonizeValue + PR.spotValue * pl.spots - PR.contestPenalty * enemyNear;
                if (PR.planetSafeR > 0) {
                    double en = 0, mine = 0;
                    for (int ei : enArmed)
                        if (dist(S[ei].x, S[ei].y, pl.x, pl.y) < PR.planetSafeR + pl.r) en += hpW(S[ei].hp);
                    if (en > 0) {
                        for (int mi : myFree)
                            if (dist(S[mi].x, S[mi].y, pl.x, pl.y) < PR.planetSafeR + pl.r) mine += hpW(S[mi].hp);
                        if (en > mine - 0.5) v -= PR.unsafePen;
                    }
                }
                T.push_back({T_COLONIZE, pi, -1, pl.x, pl.y, v, freeSpots});
            }
        }
    }
    for (int ei : enUnarmed) {
        const Ship& e = S[ei];
        double defenders = 0;
        for (int aj : enArmed)
            if (S[aj].owner == e.owner && dist(S[aj].x, S[aj].y, e.x, e.y) < 15) defenders += hpW(S[aj].hp);
        double v = PR.attackDockedValue - PR.defenderPenalty * defenders;
        T.push_back({T_ATTACK_DOCKED, -1, ei, e.x, e.y, v, (int)PR.dockedCap});
    }
    for (int ei : enArmed) {
        const Ship& e = S[ei];
        double mind = 1e9;
        for (int mi : myDockedV) mind = min(mind, dist(S[mi].x, S[mi].y, e.x, e.y));
        if (mind < PR.defendRange) {
            T.push_back({T_DEFEND, -1, ei, e.x, e.y, PR.defendValue - 0.5 * mind, (int)PR.defendCap});
        } else {
            T.push_back({T_FIGHT, -1, ei, e.x, e.y, PR.fightValue + (rushing ? 60 : 0), (int)PR.fightCap});
        }
    }

    struct Pair {
        double sc;
        int si, ti;
    };
    vector<Pair> pairs;
    pairs.reserve(myFree.size() * T.size());
    for (int si : myFree) {
        if (hider[si]) continue;
        const Ship& s = S[si];
        for (int ti = 0; ti < (int)T.size(); ti++) {
            const Target& t = T[ti];
            double d;
            if (t.type == T_COLONIZE) {
                const Planet& pl = P[t.pi];
                d = max(0.0, dist(s.x, s.y, pl.x, pl.y) - pl.r - 4.0);
            } else {
                d = dist(s.x, s.y, t.x, t.y);
            }
            double sc = t.value - PR.distW * d;
            if (t.type == T_FIGHT && PR.chasePen > 0 && d > 1) {
                double ux = (t.x - s.x) / d, uy = (t.y - s.y) / d;
                double away = enVx[t.si] * ux + enVy[t.si] * uy;
                if (away > 2) sc -= PR.chasePen * min(1.0, (away - 2) / 4);
            }
            pairs.push_back({sc, si, ti});
        }
    }
    sort(pairs.begin(), pairs.end(), [](const Pair& a, const Pair& b) { return a.sc > b.sc; });
    vector<int> capLeft(T.size());
    for (int ti = 0; ti < (int)T.size(); ti++) capLeft[ti] = T[ti].cap;
    vector<char> done(n, 0);
    for (auto& pr : pairs) {
        if (done[pr.si] || capLeft[pr.ti] <= 0) continue;
        done[pr.si] = 1;
        capLeft[pr.ti]--;
        const Target& t = T[pr.ti];
        if (t.type == T_COLONIZE) {
            Assign& a = asg[pr.si];
            const Planet& pl = P[t.pi];
            const Ship& s = S[pr.si];
            double d = dist(s.x, s.y, pl.x, pl.y);
            double rr = pl.r + 3.6;
            a.type = T_COLONIZE;
            a.planet = t.pi;
            a.gx = pl.x + (s.x - pl.x) / max(d, 1e-9) * rr;
            a.gy = pl.y + (s.y - pl.y) / max(d, 1e-9) * rr;
            a.arrive = 0.6;
            a.ignorePlanet = pl.id;
        } else {
            setEnemyGoal(pr.si, t.si, t.type);
        }
    }
    for (int si : myFree) {
        if (hider[si]) {
            hideGoal(si);
            continue;
        }
        if (!done[si]) {
            int bi = nearestEnemyShip(S[si].x, S[si].y, false);
            if (bi >= 0)
                setEnemyGoal(si, bi, T_FIGHT);
            else {
                asg[si].type = T_NONE;
                asg[si].gx = S[si].x;
                asg[si].gy = S[si].y;
            }
        }
    }
}

// can ship si safely start docking now?
static bool dockSafe(int si, const vector<char>& willDock) {
    const Ship& s = S[si];
    double en = 0, mine = 0;
    double R0 = PR.dockSafeR;
    if (INIT_PLAYERS == 2 && TURN < 40 && PR.dockSafeEarlyR > R0) R0 = PR.dockSafeEarlyR;
    for (int ei : enArmed) {
        const Ship& e = S[ei];
        double d = dist(e.x, e.y, s.x, s.y);
        bool thr = d < R0;
        if (!thr && d < 7 * PR.dockSafeTurns + PR.dockSafeR) {
            // moving towards us?
            double ux = (s.x - e.x) / d, uy = (s.y - e.y) / d;
            double vt = enVx[ei] * ux + enVy[ei] * uy;
            if (vt > 3.0 && (d - PR.dockSafeR) / vt < PR.dockSafeTurns) thr = true;
        }
        if (thr) en += hpW(e.hp);
    }
    if (en <= 0) return true;
    for (int mi : myFree) {
        if (mi == si || willDock[mi]) continue;
        double d = dist(S[mi].x, S[mi].y, s.x, s.y);
        if (d < R0 * 0.8) mine += hpW(S[mi].hp);
    }
    return mine >= en;
}

static void emit(vector<string>& cmds) {
    for (int si : myAll) {
        const Plan& p = plan[si];
        char buf[64];
        if (p.type == 1) {
            snprintf(buf, sizeof buf, "t %d %d %d", S[si].id, p.thrust, p.angle);
            cmds.push_back(buf);
        } else if (p.type == 2) {
            snprintf(buf, sizeof buf, "d %d %d", S[si].id, p.planet);
            cmds.push_back(buf);
        } else if (p.type == 3) {
            snprintf(buf, sizeof buf, "u %d", S[si].id);
            cmds.push_back(buf);
        }
    }
}


// ------------------------------------------------------------ per-ship planning context
struct Ctx {
    int si;
    vector<int> nearOwn, nearEn, nearPl, threatEn, allyNear, pathPl, dockNear, enInRange;
    bool threat = false, hiding = false;
    double selfW = 1;
};

static void buildCtx(int si, Ctx& c) {
    int n = S.size();
    const Ship& s = S[si];
    const Assign& a = asg[si];
    c.si = si;
    for (int mi : myAll) {
        if (mi == si) continue;
        double d = dist(S[mi].x, S[mi].y, s.x, s.y);
        if (d < 16) c.nearOwn.push_back(mi);
        if (S[mi].dock == 0 && d < 22) c.allyNear.push_back(mi);
        if (S[mi].dock != 0 && d < 16) c.dockNear.push_back(mi);
    }
    double threatR = 7 + PR.reach + PR.reachFade + 1;
    for (int i = 0; i < n; i++) {
        if (S[i].owner == ME) continue;
        double d = dist(S[i].x, S[i].y, s.x, s.y);
        if (d < 9) c.nearEn.push_back(i);
        if (armed(S[i]) && d < threatR) c.threatEn.push_back(i);
        if (d < 7 + ATK_R + 1) c.enInRange.push_back(i);
    }
    for (int pi = 0; pi < (int)P.size(); pi++) {
        const Planet& pl = P[pi];
        if (dist(pl.x, pl.y, s.x, s.y) < pl.r + 8.5) c.nearPl.push_back(pi);
        if (pl.id != a.ignorePlanet && segPointDist(s.x, s.y, a.gx, a.gy, pl.x, pl.y) < pl.r + 0.7 + 7.5)
            c.pathPl.push_back(pi);
    }
    c.threat = !c.threatEn.empty();
    c.selfW = hpW(s.hp);
    c.hiding = a.type == T_HIDE;
}

static double evalPos(const Ctx& c, double qx, double qy) {
    const Assign& a = asg[c.si];
    double nav = pathDist(qx, qy, a.gx, a.gy, c.pathPl) - a.arrive;
    if (nav < 0) nav = 0;
    double sc = -PR.distW * nav;
    if (c.threat) {
        double E = 0;
        for (int ei : c.threatEn) {
            double d = dist(S[ei].x, S[ei].y, qx, qy);
            double f;
            if (d <= PR.reach)
                f = 1;
            else if (d >= PR.reach + PR.reachFade)
                f = 0;
            else
                f = (PR.reach + PR.reachFade - d) / PR.reachFade;
            E += f * hpW(S[ei].hp);
        }
        if (E > 1e-6) {
            if (c.hiding) return sc - 100 * E;
            double A = c.selfW;
            double dAlly = 1e9;
            for (int mi : c.allyNear) {
                double px = S[mi].x + plan[mi].vx, py = S[mi].y + plan[mi].vy;
                double d = dist(px, py, qx, qy);
                if (d < dAlly) dAlly = d;
                double R = plan[mi].committed ? PR.supportR : PR.supportRUn;
                if (d < R) A += hpW(S[mi].hp);
            }
            for (int mi : c.dockNear)
                if (dist(S[mi].x, S[mi].y, qx, qy) < 8) A += PR.spongeW;
            if (A < E * PR.aggr) {
                sc -= PR.dangerBase + PR.dangerW * (E * PR.aggr - A);
                if (PR.regroupW > 0 && dAlly < 1e8) sc -= PR.regroupW * min(dAlly, 25.0);
            } else if (PR.attackW > 0) {
                for (int ei : c.enInRange) {
                    if (dist(S[ei].x, S[ei].y, qx, qy) <= ATK_R - 0.3) {
                        sc += PR.attackW * (armed(S[ei]) ? 1.0 : 1.5);
                        break;
                    }
                }
            }
        }
    } else if (PR.attackW > 0 && !c.enInRange.empty() && !c.hiding) {
        for (int ei : c.enInRange) {
            if (dist(S[ei].x, S[ei].y, qx, qy) <= ATK_R - 0.3) {
                sc += PR.attackW * 1.5;
                break;
            }
        }
    }
    return sc;
}

static bool tryRam(const Ctx& c) {
    int si = c.si;
    const Ship& s = S[si];
    int n = S.size();
    if (!(s.hp <= PR.ramHp && c.threat)) return false;
    int ramT = -1;
    double best = 1e18;
    for (int i = 0; i < n; i++) {
        const Ship& e = S[i];
        if (e.owner == ME) continue;
        double d = dist(e.x, e.y, s.x, s.y);
        if (d > 7.4) continue;
        bool stationary = !armed(e) || (fabs(enVx[i]) + fabs(enVy[i]) < 0.01);
        if (!stationary) continue;
        double sc = d + (armed(e) ? 0 : -3);
        if (sc < best) best = sc, ramT = i;
    }
    if (ramT < 0) return false;
    const Ship& e = S[ramT];
    double d = dist(e.x, e.y, s.x, s.y);
    double ang = atan2(e.y - s.y, e.x - s.x) * 180 / PI;
    int a0 = (int)lround(ang);
    for (int da = 0; da <= 6; da++) {
        for (int sg = -1; sg <= 1; sg += 2) {
            int A = ((a0 + sg * da) % 360 + 360) % 360;
            for (int th = min(7, (int)ceil(d)); th >= 1; th--) {
                double vx = th * COS_T[A], vy = th * SIN_T[A];
                if (segPointDist(s.x, s.y, s.x + vx, s.y + vy, e.x, e.y) > 0.9) continue;
                if (!moveOK(si, vx, vy, c.nearOwn, c.nearEn, c.nearPl, ramT)) continue;
                plan[si] = {true, vx, vy, 1, th, A, -1};
                return true;
            }
            if (da == 0) break;
        }
    }
    return false;
}

static void planShip(const Ctx& c, bool keepPrev, bool timeLow) {
    int si = c.si;
    const Ship& s = S[si];
    double bestSc = -1e18;
    int bestT = 0, bestA = 0;
    double bvx = 0, bvy = 0;
    if (keepPrev) {
        bestT = plan[si].thrust;
        bestA = plan[si].angle;
        bvx = plan[si].vx;
        bvy = plan[si].vy;
        bestSc = evalPos(c, s.x + bvx, s.y + bvy);
    }
    int nf = myFree.size();
    int angStep = timeLow ? 10 : (nf > 150 ? 4 : (nf > 90 ? 3 : (nf > 45 ? 2 : 1)));
    if (moveOK(si, 0, 0, c.nearOwn, c.nearEn, c.nearPl, -1)) {
        double sc = evalPos(c, s.x, s.y);
        if (sc > bestSc) {
            bestSc = sc;
            bestT = 0;
            bestA = 0;
            bvx = bvy = 0;
        }
    }
    for (int th = 1; th <= 7; th++) {
        for (int ang = 0; ang < 360; ang += angStep) {
            double vx = th * COS_T[ang], vy = th * SIN_T[ang];
            double qx = s.x + vx, qy = s.y + vy;
            if (qx < 1.0 || qy < 1.0 || qx > W - 1.0 || qy > H - 1.0) continue;
            double sc = evalPos(c, qx, qy);
            if (sc <= bestSc) continue;
            if (!moveOK(si, vx, vy, c.nearOwn, c.nearEn, c.nearPl, -1)) continue;
            bestSc = sc;
            bestT = th;
            bestA = ang;
            bvx = vx;
            bvy = vy;
        }
    }
    plan[si].committed = true;
    plan[si].vx = bvx;
    plan[si].vy = bvy;
    plan[si].type = bestT > 0 ? 1 : 0;
    plan[si].thrust = bestT;
    plan[si].angle = bestA;
}

// ------------------------------------------------------------ simulation-based combat refinement
// Engine-faithful one-turn combat: each armed ship fires once, at the first moment an enemy
// is within 6.0, splitting 64 damage among all enemies in range at that moment.
struct SimShip {
    int si;
    bool mine, armedS;
    double x, y, hp;
    double vx[3], vy[3];  // per scenario (mine: same in all)
    double w;             // loss weight
};

static inline bool rangeInterval(double dx, double dy, double wx, double wy, double& tin, double& tout) {
    const double R2 = ATK_R * ATK_R;
    double C = dx * dx + dy * dy - R2;
    double A = wx * wx + wy * wy;
    double B = 2 * (dx * wx + dy * wy);
    if (C <= 0) {
        tin = 0;
        if (A < 1e-12) {
            tout = 1;
            return true;
        }
        double disc = B * B - 4 * A * C;
        double t2 = (-B + sqrt(max(0.0, disc))) / (2 * A);
        tout = min(1.0, t2);
        return true;
    }
    if (A < 1e-12) return false;
    double disc = B * B - 4 * A * C;
    if (disc < 0) return false;
    double sq = sqrt(disc);
    double t1 = (-B - sq) / (2 * A), t2 = (-B + sq) / (2 * A);
    if (t1 > 1 || t2 < 0) return false;
    tin = max(0.0, t1);
    tout = min(1.0, t2);
    return true;
}

struct CombatSim {
    vector<SimShip> sh;
    vector<int> mineIdx, enIdx;
    int nsc = 2;
    // pair intervals per scenario: [sc][i*n+j] (i mine, j enemy) -> tin,tout, valid
    vector<vector<float>> tin, tout;
    vector<vector<char>> ok;
    int n = 0;

    void computePair(int sc, int i, int j) {
        const SimShip& a = sh[i];
        const SimShip& b = sh[j];
        double ti, to;
        bool v = rangeInterval(a.x - b.x, a.y - b.y, a.vx[sc] - b.vx[sc], a.vy[sc] - b.vy[sc], ti, to);
        if (!a.armedS && !b.armedS) v = false;
        int k = i * n + j;
        ok[sc][k] = v;
        tin[sc][k] = (float)ti;
        tout[sc][k] = (float)to;
    }
    void init() {
        n = sh.size();
        tin.assign(nsc, vector<float>(n * n, 0));
        tout.assign(nsc, vector<float>(n * n, 0));
        ok.assign(nsc, vector<char>(n * n, 0));
        for (int sc = 0; sc < nsc; sc++)
            for (int i : mineIdx)
                for (int j : enIdx) computePair(sc, i, j);
    }
    void setMine(int i, double vx, double vy) {
        for (int sc = 0; sc < nsc; sc++) {
            sh[i].vx[sc] = vx;
            sh[i].vy[sc] = vy;
            for (int j : enIdx) computePair(sc, i, j);
        }
    }
    // returns value (enemy loss - lossW * my loss) for scenario sc, in hp units
    vector<double> dmg;
    double run(int sc, double lossW, double killB) {
        dmg.assign(n, 0.0);
        // mine firing
        for (int i : mineIdx) {
            if (!sh[i].armedS) continue;
            float tf = 2;
            for (int j : enIdx) {
                int k = i * n + j;
                if (ok[sc][k] && tin[sc][k] < tf) tf = tin[sc][k];
            }
            if (tf > 1.5f) continue;
            int cnt = 0;
            for (int j : enIdx) {
                int k = i * n + j;
                if (ok[sc][k] && tin[sc][k] <= tf + 1e-5f && tout[sc][k] >= tf - 1e-5f) cnt++;
            }
            double d = 64.0 / cnt;
            for (int j : enIdx) {
                int k = i * n + j;
                if (ok[sc][k] && tin[sc][k] <= tf + 1e-5f && tout[sc][k] >= tf - 1e-5f) dmg[j] += d;
            }
        }
        for (int j : enIdx) {
            if (!sh[j].armedS) continue;
            float tf = 2;
            for (int i : mineIdx) {
                int k = i * n + j;
                if (ok[sc][k] && tin[sc][k] < tf) tf = tin[sc][k];
            }
            if (tf > 1.5f) continue;
            int cnt = 0;
            for (int i : mineIdx) {
                int k = i * n + j;
                if (ok[sc][k] && tin[sc][k] <= tf + 1e-5f && tout[sc][k] >= tf - 1e-5f) cnt++;
            }
            double d = 64.0 / cnt;
            for (int i : mineIdx) {
                int k = i * n + j;
                if (ok[sc][k] && tin[sc][k] <= tf + 1e-5f && tout[sc][k] >= tf - 1e-5f) dmg[i] += d;
            }
        }
        double v = 0;
        for (int i = 0; i < n; i++) {
            if (dmg[i] <= 0) continue;
            double loss = min(dmg[i], sh[i].hp) + (dmg[i] >= sh[i].hp ? killB : 0);
            loss *= sh[i].w;
            if (sh[i].mine)
                v -= lossW * loss;
            else
                v += loss;
        }
        return v;
    }
    double value(double lossW, double killB, double minW) {
        double mn = 1e18, sum = 0;
        for (int sc = 0; sc < nsc; sc++) {
            double v = run(sc, lossW, killB);
            mn = min(mn, v);
            sum += v;
        }
        return minW * mn + (1 - minW) * sum / nsc;
    }
};

static long simStats[2] = {0, 0};
static void refineCombat() {
    int n = S.size();
    // engaged my ships: free, committed with a thrust/stay plan (not docking), enemy armed within 20
    vector<int> eng;
    for (int si : myFree) {
        if (plan[si].type == 2) continue;
        if (asg[si].type == T_HIDE) continue;
        bool e = false;
        for (int ei : enArmed)
            if (dist2(S[ei].x, S[ei].y, S[si].x, S[si].y) < 20 * 20) {
                e = true;
                break;
            }
        if (e) eng.push_back(si);
    }
    if (eng.empty()) return;
    // clusters via union-find over (mine-enemy within 20), (mine-mine within 14)
    vector<int> par(n);
    iota(par.begin(), par.end(), 0);
    function<int(int)> fnd = [&](int x) { return par[x] == x ? x : par[x] = fnd(par[x]); };
    auto uni = [&](int a, int b) { par[fnd(a)] = fnd(b); };
    vector<char> inSet(n, 0);
    for (int si : eng) inSet[si] = 1;
    for (int si : eng) {
        for (int i = 0; i < n; i++) {
            if (S[i].owner == ME) {
                if (i != si && inSet[i] && dist2(S[i].x, S[i].y, S[si].x, S[si].y) < 14 * 14) uni(si, i);
            } else if (dist2(S[i].x, S[i].y, S[si].x, S[si].y) < 20 * 20) {
                uni(si, i);
                inSet[i] = 2;
            }
        }
    }
    // my docked ships near enemies in set can absorb damage
    for (int mi : myDockedV) {
        for (int i = 0; i < n; i++) {
            if (inSet[i] == 2 && armed(S[i]) && dist2(S[i].x, S[i].y, S[mi].x, S[mi].y) < 14 * 14) {
                uni(mi, i);
                inSet[mi] = 3;
                break;
            }
        }
    }
    map<int, vector<int>> clusters;
    for (int i = 0; i < n; i++)
        if (inSet[i]) clusters[fnd(i)].push_back(i);

    for (auto& kv : clusters) {
        if (elapsedMs() > 1100) break;
        const vector<int>& mem = kv.second;
        CombatSim cs;
        cs.nsc = 2;
        vector<int> local(n, -1);
        vector<int> myEng;
        for (int i : mem) {
            const Ship& s = S[i];
            SimShip q;
            q.si = i;
            q.mine = s.owner == ME;
            q.armedS = armed(s);
            q.x = s.x;
            q.y = s.y;
            q.hp = s.hp;
            q.w = armed(s) ? 1.0 : PR.simDockedW;
            if (q.mine) {
                for (int sc = 0; sc < 3; sc++) {
                    q.vx[sc] = plan[i].vx;
                    q.vy[sc] = plan[i].vy;
                }
            } else {
                // scenario 0: stay still; scenario 1: charge nearest of my ships
                q.vx[0] = q.vy[0] = 0;
                q.vx[1] = q.vy[1] = 0;
                if (q.armedS) {
                    double best = 1e18;
                    int bj = -1;
                    for (int j : mem)
                        if (S[j].owner == ME) {
                            double d = dist2(S[j].x, S[j].y, s.x, s.y);
                            if (d < best) best = d, bj = j;
                        }
                    if (bj >= 0) {
                        double d = sqrt(best);
                        double sp = min(7.0, max(0.0, d - 1.5));
                        if (d > 1e-6) {
                            q.vx[1] = (S[bj].x - s.x) / d * sp;
                            q.vy[1] = (S[bj].y - s.y) / d * sp;
                        }
                    }
                }
            }
            local[i] = cs.sh.size();
            if (q.mine)
                cs.mineIdx.push_back(local[i]);
            else
                cs.enIdx.push_back(local[i]);
            if (q.mine && inSet[i] == 1) myEng.push_back(i);
            cs.sh.push_back(q);
        }
        if (myEng.empty() || cs.enIdx.empty()) continue;
        cs.init();
        vector<Ctx> ctxs(myEng.size());
        for (size_t k = 0; k < myEng.size(); k++) buildCtx(myEng[k], ctxs[k]);
        double K = PR.simMicro / 64.0;  // score units per hp
        for (int round = 0; round < (int)PR.simRounds; round++) {
            for (size_t k = 0; k < myEng.size(); k++) {
                if (elapsedMs() > 1300) break;
                int si = myEng[k];
                const Ctx& c = ctxs[k];
                const Ship& s = S[si];
                int li = local[si];
                // current
                double curVx = plan[si].vx, curVy = plan[si].vy;
                cs.setMine(li, curVx, curVy);
                double bestSc = K * cs.value(PR.simLossW, PR.simKillB, PR.simMinW) + evalPos(c, s.x + curVx, s.y + curVy);
                int bT = plan[si].thrust, bA = plan[si].angle;
                double bvx = curVx, bvy = curVy;
                bool changed = false;
                auto tryMove = [&](int th, int ang) {
                    double vx = th * COS_T[ang], vy = th * SIN_T[ang];
                    double qx = s.x + vx, qy = s.y + vy;
                    if (qx < 1.0 || qy < 1.0 || qx > W - 1.0 || qy > H - 1.0) return;
                    if (!moveOK(si, vx, vy, c.nearOwn, c.nearEn, c.nearPl, -1)) return;
                    cs.setMine(li, vx, vy);
                    double sc = K * cs.value(PR.simLossW, PR.simKillB, PR.simMinW) + evalPos(c, qx, qy);
                    if (sc > bestSc + 1e-9) {
                        bestSc = sc;
                        bT = th;
                        bA = ang;
                        bvx = vx;
                        bvy = vy;
                        changed = true;
                    }
                };
                tryMove(0, 0);
                for (int ang = 0; ang < 360; ang += 15)
                    for (int th : {2, 4, 7}) tryMove(th, ang);
                // fine search around best
                int cA = bA, cT = bT;
                for (int da = -6; da <= 6; da += 2)
                    for (int dt = -1; dt <= 1; dt++) {
                        int th = cT + dt;
                        if (th < 1 || th > 7) continue;
                        tryMove(th, ((cA + da) % 360 + 360) % 360);
                    }
                cs.setMine(li, bvx, bvy);
                simStats[0]++;
                if (changed) simStats[1]++;
                if (changed) {
                    plan[si].vx = bvx;
                    plan[si].vy = bvy;
                    plan[si].thrust = bT;
                    plan[si].angle = bA;
                    plan[si].type = bT > 0 ? 1 : 0;
                }
            }
        }
    }
}

static void planMoves() {
    int n = S.size();
    plan.assign(n, Plan());
    for (int mi : myDockedV) plan[mi].committed = true;

    // ---- docking decisions
    vector<char> willDock(n, 0);
    vector<int> dockedNow(P.size(), 0);
    for (int pi = 0; pi < (int)P.size(); pi++) dockedNow[pi] = P[pi].docked.size();
    for (int si : myFree) {
        if (asg[si].type != T_COLONIZE) continue;
        const Ship& s = S[si];
        int pi = asg[si].planet;
        const Planet& pl = P[pi];
        double d = dist(s.x, s.y, pl.x, pl.y);
        if (d <= pl.r + 4.45 && (pl.owner == -1 || pl.owner == ME) && dockedNow[pi] < pl.spots) {
            if (dockSafe(si, willDock)) {
                willDock[si] = 1;
                dockedNow[pi]++;
                plan[si].committed = true;
                plan[si].type = 2;
                plan[si].planet = pl.id;
            } else {
                int bi = nearestEnemyShip(s.x, s.y, true);
                if (bi >= 0) setEnemyGoal(si, bi, T_DEFEND);
            }
        }
    }

    // ---- ordering: ships close to enemies first
    vector<pair<double, int>> order;
    for (int si : myFree) {
        if (plan[si].committed) continue;
        double best = 1e9;
        for (int ei : enArmed) best = min(best, dist(S[ei].x, S[ei].y, S[si].x, S[si].y));
        order.push_back({PR.order > 0 ? -best : best, si});
    }
    sort(order.begin(), order.end());

    // ---- local re-targeting for combat ships
    if (PR.retarget > 0) {
        for (auto& od : order) {
            int si = od.second;
            Assign& a = asg[si];
            if (a.type != T_FIGHT && a.type != T_DEFEND && a.type != T_ATTACK_DOCKED) continue;
            const Ship& s = S[si];
            double best = 1e18;
            int bi = -1;
            for (int i = 0; i < n; i++) {
                const Ship& e = S[i];
                if (e.owner == ME) continue;
                double d = dist(e.x, e.y, s.x, s.y);
                if (d > PR.retarget) continue;
                double sc = d - (armed(e) ? 0 : 4) - 5 * (1 - e.hp / 255.0);
                if (sc < best) best = sc, bi = i;
            }
            if (bi >= 0) setEnemyGoal(si, bi, a.type);
        }
    }

    for (int pass = 0; pass < (int)PR.passes; pass++) {
        for (auto& od : order) {
            int si = od.second;
            double el = elapsedMs();
            if (pass > 0 && el > 900) break;
            if (el > 1700) {  // emergency: keep current plan (stay still in pass 0)
                plan[si].committed = true;
                continue;
            }
            Ctx c;
            buildCtx(si, c);
            if (pass > 0 && !c.threat) continue;
            if (tryRam(c)) continue;
            planShip(c, pass > 0, el > 1200);
        }
    }
    if (PR.simMicro > 0) refineCombat();
}

int main(int argc, char** argv) {
    ios::sync_with_stdio(false);
    for (int a = 0; a < 360; a++) {
        COS_T[a] = cos(a * PI / 180.0);
        SIN_T[a] = sin(a * PI / 180.0);
    }
    string line;
    if (!getline(cin, line)) return 0;
    ME = atoi(line.c_str());
    if (!getline(cin, line)) return 0;
    {
        Tok t(line);
        W = t.i();
        H = t.i();
    }
    MAXTURN = min(300, 100 + (int)sqrt((double)W * H));
    if (!getline(cin, line)) return 0;
    parseMap(line);
    {
        set<int> owners;
        for (auto& s : S) owners.insert(s.owner);
        INIT_PLAYERS = owners.size();
    }
    if (INIT_PLAYERS > 2) loadParams(DEFAULT_4P);
    loadParams(getenv("WYRM_PARAMS"));
    if (INIT_PLAYERS > 2) loadParams(getenv("WYRM_PARAMS4"));
    if (const char* lg = getenv("WYRM_LOG")) {
        string fn = string(lg) + "_" + to_string(ME) + ".log";
        LOGF = fopen(fn.c_str(), "w");
    }
    cout << "Wyrm" << endl;

    while (getline(cin, line)) {
        turnStart = chrono::steady_clock::now();
        TURN++;
        parseMap(line);
        analyze();
        chooseHiders();
        computeAssignments();
        planMoves();
        vector<string> cmds;
        emit(cmds);
        string out;
        for (auto& c : cmds) {
            out += c;
            out += ' ';
        }
        cout << out << endl;
        savePrev();
        logf_("turn %d ms %.1f ships %zu sim %ld/%ld\n", TURN, elapsedMs(), myAll.size(), simStats[1], simStats[0]);
    }
    return 0;
}
