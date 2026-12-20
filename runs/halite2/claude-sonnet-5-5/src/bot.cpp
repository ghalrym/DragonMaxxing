// Halite II bot "Wyrmling" -- heuristic economy + swarm combat with collision-aware navigation.
#include <bits/stdc++.h>
using namespace std;
typedef double D;

// ---------------------------------------------------------------- params
static map<string, D> P = {
    {"settle_spot_bonus", 4.0},   // prefer planets with more free spots
    {"danger_radius", 50.0},
    {"contest_w", 0.5},
    {"hyst", 6.0},
    {"dock_bonus", 14.0},         // fighters prefer docked/docking enemy ships
    {"defend_bonus", 25.0},
    {"gate", 1.0},
    {"off_ratio", 0.0},
    {"off_margin", -100.0},
    {"cohere_d", 1000.0},
    {"cohere_slack", 3.0},
    {"cohere_k", 0.7},
    {"engage_r", 16.0},
    {"stand_docked", 3.8},
    {"stand_armed", 3.8},
    {"max_settle_dist", 400.0},
    {"keep_fighters", 0.0},
    {"verbose", 0.0},
    {"settle_safe", 7.0},
    {"leash", 0.0},
    {"rush", 45.0},
    {"rush4", 0.0},
    {"rush_n", 3.0},
    {"rush_dmax", 150.0},
    {"danger_w", 25.0},
    {"kappa", 0.8},
    {"reach", 13.0},
    {"reach_full", 0.0},
    {"reach_early", 50.0},
    {"danger_w_early", 25.0},
    {"kappa_early", 0.4},
    {"early_t", 40.0},
    {"st_w", 0.0},
    {"st_r", 12.0},
    {"st_a", 6.0},
    {"old_gate", 0.0},
    {"settler_combat", 0.0},
};
static D prm(const char* k) { return P[k]; }

struct Ship {
    int id, owner;
    D x, y;
    int hp, status, planet, progress, cd;
};
struct Planet {
    int id;
    D x, y;
    int hp;
    D r;
    int spots, curprod, remprod, owner;
    vector<int> docked;
};

static int W, H, ME, NP;
static int turnNo = 0;
static chrono::steady_clock::time_point turnStart;
static vector<Ship> ships;  // all ships
static vector<Planet> planets;
static vector<int> myShips, enemyShips;

static inline D sq(D a) { return a * a; }
static inline D dist(D ax, D ay, D bx, D by) { return sqrt(sq(ax - bx) + sq(ay - by)); }

struct Pt {
    D x, y;
};

// distance from point c to segment a->b
static D segPointDist(D ax, D ay, D bx, D by, D cx, D cy) {
    D dx = bx - ax, dy = by - ay;
    D l2 = dx * dx + dy * dy;
    if (l2 < 1e-12) return dist(ax, ay, cx, cy);
    D t = ((cx - ax) * dx + (cy - ay) * dy) / l2;
    t = max(0.0, min(1.0, t));
    return dist(ax + t * dx, ay + t * dy, cx, cy);
}
// min distance between two linearly moving points over t in [0,1]
static D minRelDist(D a0x, D a0y, D a1x, D a1y, D b0x, D b0y, D b1x, D b1y) {
    D px = a0x - b0x, py = a0y - b0y;
    D vx = (a1x - a0x) - (b1x - b0x), vy = (a1y - a0y) - (b1y - b0y);
    D v2 = vx * vx + vy * vy;
    D t = 0;
    if (v2 > 1e-12) t = -(px * vx + py * vy) / v2;
    t = max(0.0, min(1.0, t));
    return sqrt(sq(px + t * vx) + sq(py + t * vy));
}

// ---------------------------------------------------------------- IO
static bool readState() {
    string line;
    if (!getline(cin, line)) return false;
    stringstream ss(line);
    int np;
    ss >> np;
    NP = np;
    ships.clear();
    planets.clear();
    myShips.clear();
    enemyShips.clear();
    for (int i = 0; i < np; i++) {
        int pid, ns;
        ss >> pid >> ns;
        for (int j = 0; j < ns; j++) {
            Ship s;
            D vx, vy;
            s.owner = pid;
            ss >> s.id >> s.x >> s.y >> s.hp >> vx >> vy >> s.status >> s.planet >> s.progress >> s.cd;
            ships.push_back(s);
        }
    }
    int npl;
    ss >> npl;
    for (int i = 0; i < npl; i++) {
        Planet p;
        int owned, owner, nd;
        ss >> p.id >> p.x >> p.y >> p.hp >> p.r >> p.spots >> p.curprod >> p.remprod >> owned >> owner >> nd;
        p.owner = owned ? owner : -1;
        p.docked.resize(nd);
        for (int k = 0; k < nd; k++) ss >> p.docked[k];
        planets.push_back(p);
    }
    for (int i = 0; i < (int)ships.size(); i++) {
        if (ships[i].owner == ME)
            myShips.push_back(i);
        else
            enemyShips.push_back(i);
    }
    return true;
}

// ---------------------------------------------------------------- navigation
struct Traj {
    D sx, sy, ex, ey;
    bool valid;
};
static vector<Traj> trajOf;  // indexed by index in ships[]
static map<int, int> shipIndexById;  // my ships

static D planetClear = 0.5 + 0.3;

// find blocking planet on segment (inflated). returns index or -1 (nearest along segment)
static int blockingPlanet(D ax, D ay, D bx, D by, D extra, int ignore = -1) {
    int best = -1;
    D bestT = 1e18;
    for (int i = 0; i < (int)planets.size(); i++) {
        if (i == ignore) continue;
        const Planet& p = planets[i];
        D R = p.r + planetClear + extra;
        D d = segPointDist(ax, ay, bx, by, p.x, p.y);
        if (d < R) {
            D t = dist(ax, ay, p.x, p.y);
            if (t < bestT) {
                bestT = t;
                best = i;
            }
        }
    }
    return best;
}

static Pt firstWaypoint(D ax, D ay, D gx, D gy, int depth, D& totalLen);

// tangent point of circle (c,R) seen from a. side = +1/-1
static bool tangentPoint(D ax, D ay, D cx, D cy, D R, int side, Pt& out) {
    D d = dist(ax, ay, cx, cy);
    if (d <= R + 1e-6) return false;
    D base = atan2(ay - cy, ax - cx);
    D ang = acos(R / d);
    D t = base + side * ang;
    out.x = cx + R * cos(t);
    out.y = cy + R * sin(t);
    return true;
}

static Pt firstWaypoint(D ax, D ay, D gx, D gy, int depth, D& totalLen) {
    int bi = blockingPlanet(ax, ay, gx, gy, 0.3);
    if (bi < 0 || depth > 4) {
        totalLen = dist(ax, ay, gx, gy);
        return {gx, gy};
    }
    const Planet& p = planets[bi];
    D R = p.r + planetClear + 0.7;
    D d = dist(ax, ay, p.x, p.y);
    if (d <= R + 0.2) {
        // too close: step radially outward then continue
        D dx = ax - p.x, dy = ay - p.y;
        D n = max(1e-6, sqrt(dx * dx + dy * dy));
        Pt w = {p.x + dx / n * (R + 2.5), p.y + dy / n * (R + 2.5)};
        D l2;
        firstWaypoint(w.x, w.y, gx, gy, depth + 1, l2);
        totalLen = dist(ax, ay, w.x, w.y) + l2;
        return w;
    }
    // if goal inside inflated circle, just go straight
    if (dist(gx, gy, p.x, p.y) < R) {
        totalLen = dist(ax, ay, gx, gy);
        return {gx, gy};
    }
    Pt best = {gx, gy};
    D bestLen = 1e18;
    for (int side = -1; side <= 1; side += 2) {
        Pt t;
        if (!tangentPoint(ax, ay, p.x, p.y, R, side, t)) continue;
        // push the waypoint a bit along tangent direction so we pass it
        D l2;
        firstWaypoint(t.x, t.y, gx, gy, depth + 1, l2);
        D len = dist(ax, ay, t.x, t.y) + l2;
        // arc approx: fine
        if (len < bestLen) {
            bestLen = len;
            best = t;
        }
    }
    totalLen = bestLen;
    return best;
}

struct MoveRes {
    int speed, angle;
    D ex, ey;
};

static vector<int> nearAllies, nearEnemies, nearPlanets;

// Choose best (speed,angle) for ship si going toward goal using cost function parameters.
// mode 0: reach point (cost = |end-goal|), mode 1: reach distance 'stand' from goal point (cost = ||end-goal|-stand|)
// mode 2: reach dock zone of planet 'zp'
struct NavReq {
    int si;
    D gx, gy;
    int mode;
    D stand;
    int zp;
    bool avoidEnemies;  // penalise ending near enemies
    D enemyPenaltyRadius;
    int maxSpeed = 7;
    bool combat = false;
};

static MoveRes navigate(const NavReq& rq) {
    const Ship& s = ships[rq.si];
    // waypoint
    D gx = rq.gx, gy = rq.gy;
    D tl;
    Pt wp = firstWaypoint(s.x, s.y, gx, gy, 0, tl);
    bool direct = (fabs(wp.x - gx) < 1e-9 && fabs(wp.y - gy) < 1e-9);
    // gather nearby obstacles
    nearAllies.clear();
    nearEnemies.clear();
    nearPlanets.clear();
    const D RR = 7 + 2.5;
    for (int i : myShips) {
        if (i == rq.si) continue;
        const Traj& t = trajOf[i];
        if (dist(s.x, s.y, t.sx, t.sy) < RR + 8 || dist(s.x, s.y, t.ex, t.ey) < RR + 3) nearAllies.push_back(i);
    }
    for (int i : enemyShips) {
        if (dist(s.x, s.y, ships[i].x, ships[i].y) < RR + 9) nearEnemies.push_back(i);
    }
    for (int i = 0; i < (int)planets.size(); i++) {
        if (dist(s.x, s.y, planets[i].x, planets[i].y) < RR + planets[i].r + 2) nearPlanets.push_back(i);
    }
    struct CE { D x, y, w; };
    static vector<CE> ceList, cfList, caList;
    ceList.clear();
    cfList.clear();
    caList.clear();
    const D listR = max(32.0, max(prm("reach"), prm("reach_early")) + 8.0);
    if (rq.combat) {
        for (int i : enemyShips)
            if (ships[i].status == 0 && dist(s.x, s.y, ships[i].x, ships[i].y) < listR) ceList.push_back({ships[i].x, ships[i].y, ships[i].hp / 255.0});
        for (int i : myShips)
            if (i != rq.si && ships[i].status == 0 && dist(s.x, s.y, ships[i].x, ships[i].y) < listR) cfList.push_back({trajOf[i].ex, trajOf[i].ey, ships[i].hp / 255.0});
        if (prm("st_w") > 0)
            for (int i : myShips)
                if (i != rq.si && dist(s.x, s.y, ships[i].x, ships[i].y) < listR) caList.push_back({trajOf[i].ex, trajOf[i].ey, 1.0});
    }
    const D reachR = (turnNo <= prm("early_t") ? prm("reach_early") : prm("reach")), dW = (turnNo <= prm("early_t") ? prm("danger_w_early") : prm("danger_w")), kap = (turnNo <= prm("early_t") ? prm("kappa_early") : prm("kappa"));
    struct Cn {
        D cost;
        int sp, a;
        D ex, ey;
    };
    static vector<Cn> cn;
    cn.clear();
    const D reach2 = reachR * reachR;
    const D stW = prm("st_w"), stR2 = sq(prm("st_r")), stA2 = sq(prm("st_a"));
    const D fullR = min(reachR - 0.01, prm("reach_full") > 0 ? prm("reach_full") : reachR - 0.01);
    const D full2 = fullR * fullR;
    const D fadeInv = 1.0 / max(1e-6, reachR - fullR);
    // squared-threshold helpers
    auto evalCand = [&](int sp, int a, Cn& out) -> bool {
        D rad = a * M_PI / 180.0;
        D ex = s.x + sp * cos(rad), ey = s.y + sp * sin(rad);
        if (ex < 0.6 || ey < 0.6 || ex > W - 0.6 || ey > H - 0.6) return false;
        D cost;
        if (rq.mode == 2) {
            const Planet& p = planets[rq.zp];
            D dd = dist(ex, ey, p.x, p.y) - (p.r + 4.0);
            if (direct) cost = max(0.0, dd);
            else cost = dist(ex, ey, wp.x, wp.y);
        } else if (rq.mode == 0) {
            cost = dist(ex, ey, wp.x, wp.y);
        } else {
            if (direct) cost = fabs(dist(ex, ey, gx, gy) - rq.stand);
            else cost = dist(ex, ey, wp.x, wp.y);
        }
        for (int ei : nearEnemies) {
            const Ship& e = ships[ei];
            if (segPointDist(s.x, s.y, ex, ey, e.x, e.y) < 1.3) cost += 40;
            if (rq.avoidEnemies && e.status == 0) {
                D de = dist(ex, ey, e.x, e.y);
                if (de < rq.enemyPenaltyRadius) cost += (rq.enemyPenaltyRadius - de) * 3.0;
            }
        }
        cost += (7 - sp) * 1e-3;
        if (rq.combat && !ceList.empty()) {
            D ne = 0;
            for (const CE& c : ceList) {
                D d2 = sq(ex - c.x) + sq(ey - c.y);
                if (d2 < reach2) ne += c.w * (d2 < full2 ? 1.0 : (reachR - sqrt(d2)) * fadeInv);
            }
            if (ne > 0) {
                D sf = s.hp / 255.0;
                for (const CE& c : cfList) {
                    D d2 = sq(ex - c.x) + sq(ey - c.y);
                    if (d2 < reach2) sf += c.w * (d2 < full2 ? 1.0 : (reachR - sqrt(d2)) * fadeInv);
                }
                D excess = ne - kap * sf;
                if (excess > 0) cost += dW * excess;
            }
            if (stW > 0) {
                int nE = 0;
                for (const CE& c : ceList)
                    if (sq(ex - c.x) + sq(ey - c.y) < stR2) nE++;
                if (nE > 0) {
                    int nt = 1;
                    for (const CE& c : caList)
                        if (sq(ex - c.x) + sq(ey - c.y) < stA2) nt++;
                    cost += stW * (double)nE / nt;
                }
            }
        }
        out = {cost, sp, a, ex, ey};
        return true;
    };
    int maxSp = min(7, rq.maxSpeed);
    {
        Cn c;
        if (evalCand(0, 0, c)) cn.push_back(c);
    }
    const int STEP = 4;
    for (int sp = maxSp; sp >= 1; sp--)
        for (int a = 0; a < 360; a += STEP) {
            Cn c;
            if (evalCand(sp, a, c)) cn.push_back(c);
        }
    // refine around the best few coarse candidates
    {
        vector<Cn> top = cn;
        int K = min<int>(10, top.size());
        partial_sort(top.begin(), top.begin() + K, top.end(), [](const Cn& l, const Cn& r) { return l.cost < r.cost; });
        for (int k = 0; k < K; k++) {
            if (top[k].sp == 0) continue;
            for (int da = -STEP + 1; da < STEP; da++) {
                if (da == 0) continue;
                int a = ((top[k].a + da) % 360 + 360) % 360;
                Cn c;
                if (evalCand(top[k].sp, a, c)) cn.push_back(c);
            }
        }
    }
    sort(cn.begin(), cn.end(), [](const Cn& l, const Cn& r) { return l.cost < r.cost; });
    MoveRes best = {0, 0, s.x, s.y};
    for (const Cn& c : cn) {
        bool ok = true;
        for (int pi : nearPlanets) {
            const Planet& p = planets[pi];
            if (segPointDist(s.x, s.y, c.ex, c.ey, p.x, p.y) < p.r + planetClear) {
                ok = false;
                break;
            }
        }
        if (!ok) continue;
        for (int ai : nearAllies) {
            const Traj& t = trajOf[ai];
            if (minRelDist(s.x, s.y, c.ex, c.ey, t.sx, t.sy, t.ex, t.ey) < 1.0 + 0.2) {
                ok = false;
                break;
            }
        }
        if (!ok) continue;
        best = {c.sp, c.a, c.ex, c.ey};
        break;
    }
    return best;
}

// ---------------------------------------------------------------- strategy
static string outbuf;
static void cmdThrust(int id, int sp, int a) {
    outbuf += "t " + to_string(id) + " " + to_string(sp) + " " + to_string(a) + " ";
}
static void cmdDock(int id, int pl) { outbuf += "d " + to_string(id) + " " + to_string(pl) + " "; }

static void setTraj(int si, D ex, D ey) {
    trajOf[si].ex = ex;
    trajOf[si].ey = ey;
}

static void playTurn() {
    int n = ships.size();
    trajOf.assign(n, Traj());
    for (int i = 0; i < n; i++) trajOf[i] = {ships[i].x, ships[i].y, ships[i].x, ships[i].y, true};

    // ---- planet bookkeeping
    int NPl = planets.size();
    vector<int> planetIdx(NPl + 100, -1);
    for (int i = 0; i < NPl; i++) {
        if (planets[i].id >= (int)planetIdx.size()) planetIdx.resize(planets[i].id + 10, -1);
        planetIdx[planets[i].id] = i;
    }
    vector<int> assigned(NPl, 0);

    vector<int> free_;  // my undocked ships (index into ships)
    for (int i : myShips)
        if (ships[i].status == 0) free_.push_back(i);

    // armed enemy list
    vector<int> armedEnemies;
    for (int i : enemyShips)
        if (ships[i].status == 0) armedEnemies.push_back(i);

    // my base positions (docked ships)
    vector<int> myDocked;
    for (int i : myShips)
        if (ships[i].status != 0) myDocked.push_back(i);

    // ---- settle assignment
    // candidate planets
    struct Cand {
        D cost;
        int si, pi;
    };
    vector<Cand> cands;
    D DR = prm("danger_radius");
    vector<D> planetDanger(NPl, 0), planetGuard(NPl, 0);
    for (int pi = 0; pi < NPl; pi++) {
        const Planet& p = planets[pi];
        for (int e : armedEnemies)
            if (dist(ships[e].x, ships[e].y, p.x, p.y) < DR + p.r) planetDanger[pi] += 1;
        for (int f : free_)
            if (dist(ships[f].x, ships[f].y, p.x, p.y) < DR + p.r) planetGuard[pi] += 1;
    }
    vector<int> cap(NPl, 0);
    for (int pi = 0; pi < NPl; pi++) {
        const Planet& p = planets[pi];
        if (p.owner == -1 || p.owner == ME) cap[pi] = p.spots - (int)p.docked.size();
        else cap[pi] = 0;
    }
    // distance from planet to nearest enemy / mine
    vector<D> dEnemy(NPl, 1e9), dMine(NPl, 1e9);
    for (int pi = 0; pi < NPl; pi++) {
        for (int e : enemyShips) dEnemy[pi] = min(dEnemy[pi], dist(ships[e].x, ships[e].y, planets[pi].x, planets[pi].y));
        for (int m : myShips) dMine[pi] = min(dMine[pi], dist(ships[m].x, ships[m].y, planets[pi].x, planets[pi].y));
    }
    map<int, int> prevTarget;  // static memory
    static map<int, int> memTarget;
    for (int f : free_) {
        const Ship& s = ships[f];
        for (int pi = 0; pi < NPl; pi++) {
            if (cap[pi] <= 0) continue;
            const Planet& p = planets[pi];
            D d = max(0.0, dist(s.x, s.y, p.x, p.y) - (p.r + 4.0));
            if (d > prm("max_settle_dist")) continue;
            // danger: don't go if enemies outnumber us nearby
            if (planetDanger[pi] > 0 && planetDanger[pi] > planetGuard[pi]) continue;
            if (prm("settle_safe") > 0 && planetDanger[pi] > 0) {
                // docking ships are helpless: require clear local superiority from the *other* free ships
                D selfNear = (dist(s.x, s.y, p.x, p.y) < DR + p.r) ? 1.0 : 0.0;
                if (planetGuard[pi] - selfNear < prm("settle_safe") * planetDanger[pi]) continue;
            }
            D cost = d - prm("settle_spot_bonus") * min(cap[pi], 4);
            D contested = dEnemy[pi] - dMine[pi];
            if (contested < 0) cost += -contested * prm("contest_w");
            auto it = memTarget.find(s.id);
            if (it != memTarget.end() && it->second == p.id) cost -= prm("hyst");
            cands.push_back({cost, f, pi});
        }
    }
    int enemyDockedCnt = 0;
    for (int e : enemyShips)
        if (ships[e].status != 0) enemyDockedCnt++;
    // initial enemy distance (computed on turn 1)
    static D initEnemyDist = 0;
    if (turnNo == 1) {
        D bd = 1e9;
        for (int e : enemyShips) bd = min(bd, dist(ships[e].x, ships[e].y, ships[myShips[0]].x, ships[myShips[0]].y));
        initEnemyDist = bd;
    }
    bool rushOn = (NP == 2 || prm("rush4") > 0) && turnNo <= prm("rush") && (turnNo <= 12 || enemyDockedCnt > 0) && initEnemyDist <= prm("rush_dmax");
    if (rushOn) {
        // rush: first rush_n initial ships do not settle
        int rn = (int)prm("rush_n");
        vector<Cand> keep;
        for (auto& c : cands) {
            int id = ships[c.si].id;
            bool isRusher = (id >= 3 * ME && id < 3 * ME + rn);
            if (!isRusher) keep.push_back(c);
        }
        cands.swap(keep);
    }
    sort(cands.begin(), cands.end(), [](const Cand& a, const Cand& b) { return a.cost < b.cost; });
    map<int, int> settleOf;  // ship index -> planet index
    for (auto& c : cands) {
        if (settleOf.count(c.si)) continue;
        if (cap[c.pi] <= 0) continue;
        cap[c.pi]--;
        settleOf[c.si] = c.pi;
    }
    // keep some fighters if threatened: if enemies near my planets and few fighters, release settlers farthest... (v1: skip)

    memTarget.clear();
    for (auto& kv : settleOf) memTarget[ships[kv.first].id] = planets[kv.second].id;

    // ---- order of processing & navigation
    vector<int> fighters;
    struct Job {
        int si;
        NavReq rq;
        bool dockNow;
        int dockPlanet;
        D prio;
    };
    vector<Job> jobs;

    for (int f : free_) {
        const Ship& s = ships[f];
        auto it = settleOf.find(f);
        if (it != settleOf.end()) {
            int pi = it->second;
            const Planet& p = planets[pi];
            D dd = dist(s.x, s.y, p.x, p.y);
            if (dd <= p.r + 4.0 + 0.5 - 0.05) {
                // dock now
                jobs.push_back({f, {}, true, p.id, -1e9});
                continue;
            }
            NavReq rq;
            rq.si = f;
            rq.mode = 2;
            rq.zp = pi;
            // goal point: point at distance r+3.5 from planet centre toward ship
            D ux = (s.x - p.x) / dd, uy = (s.y - p.y) / dd;
            rq.gx = p.x + ux * (p.r + 3.5);
            rq.gy = p.y + uy * (p.r + 3.5);
            rq.stand = 0;
            rq.avoidEnemies = false;
            rq.enemyPenaltyRadius = 0;
            rq.combat = prm("settler_combat") > 0.5;
            jobs.push_back({f, rq, false, -1, dd - p.r});
        } else {
            fighters.push_back(f);
        }
    }

    // ---- fighters
    map<int, int> armedBy;
    for (int e : armedEnemies) armedBy[ships[e].owner]++;
    int Fm = fighters.size();
    // blob centroid (robust)
    D bcx = 0, bcy = 0;
    if (Fm) {
        for (int g : fighters) {
            bcx += ships[g].x;
            bcy += ships[g].y;
        }
        bcx /= Fm;
        bcy /= Fm;
        for (int it = 0; it < 3; it++) {
            D sx = 0, sy = 0;
            int c = 0;
            for (int g : fighters)
                if (dist(ships[g].x, ships[g].y, bcx, bcy) < 40) {
                    sx += ships[g].x;
                    sy += ships[g].y;
                    c++;
                }
            if (c) {
                bcx = sx / c;
                bcy = sy / c;
            }
        }
    }
    // home point
    D hx = 0, hy = 0;
    {
        int c = 0;
        for (int m : myDocked) {
            hx += ships[m].x;
            hy += ships[m].y;
            c++;
        }
        if (c) {
            hx /= c;
            hy /= c;
        } else {
            hx = bcx;
            hy = bcy;
        }
    }
    for (int f : fighters) {
        const Ship& s = ships[f];
        int bestE = -1;
        D bestScore = 1e18;
        bool bestDefend = false;
        for (int e : enemyShips) {
            const Ship& en = ships[e];
            D d = dist(s.x, s.y, en.x, en.y);
            D score = d;
            if (en.status != 0) score -= prm("dock_bonus");
            bool defend = false;
            for (int m : myDocked) {
                if (dist(en.x, en.y, ships[m].x, ships[m].y) < 18.0) {
                    defend = true;
                    break;
                }
            }
            if (defend) score -= prm("defend_bonus");
            else if (prm("leash") > 0) continue;
            if (score < bestScore) {
                bestScore = score;
                bestE = e;
                bestDefend = defend;
            }
        }
        if (bestE < 0) {
            NavReq rq;
            rq.si = f; rq.gx = (prm("leash") > 0) ? hx : s.x; rq.gy = (prm("leash") > 0) ? hy : s.y; rq.mode = 1; rq.stand = 6.0; rq.zp = -1; rq.avoidEnemies = false; rq.enemyPenaltyRadius = 0;
            jobs.push_back({f, rq, false, -1, 1e8});
            continue;
        }
        const Ship& en = ships[bestE];
        int q = en.owner;
        int E = 0;  // armed enemies near target
        for (int e : armedEnemies)
            if (dist(ships[e].x, ships[e].y, en.x, en.y) < prm("engage_r")) E++;
        int Fl = 0;  // my fighters near me / target
        for (int g : fighters)
            if (dist(ships[g].x, ships[g].y, s.x, s.y) < 18 || dist(ships[g].x, ships[g].y, en.x, en.y) < 18) Fl++;
        D dEn = dist(s.x, s.y, en.x, en.y);
        bool globalOk = Fm >= prm("off_ratio") * armedBy[q] + prm("off_margin");
        bool localOk = (Fl >= E * prm("gate")) || dEn < 8;
        bool attack;
        if (bestDefend) attack = (Fl >= E * prm("gate") * 0.7) || dEn < 8 || Fm >= E;
        else attack = globalOk && localOk;
        bool newMode = prm("old_gate") < 0.5;
        if (newMode) attack = true;
        NavReq rq;
        rq.combat = newMode;
        rq.si = f;
        rq.zp = -1;
        if (attack) {
            rq.gx = en.x;
            rq.gy = en.y;
            rq.mode = 1;
            rq.stand = (en.status != 0) ? prm("stand_docked") : prm("stand_armed");
            rq.avoidEnemies = false;
            rq.enemyPenaltyRadius = 0;
            // cohesion: don't run ahead of neighbours when far from target
            if (dEn > prm("cohere_d")) {
                D ux = (en.x - s.x) / dEn, uy = (en.y - s.y) / dEn;
                D sum = 0;
                int c = 0;
                for (int g : fighters) {
                    if (g == f) continue;
                    D dg = dist(ships[g].x, ships[g].y, s.x, s.y);
                    if (dg < 20) {
                        sum += (ships[g].x - s.x) * ux + (ships[g].y - s.y) * uy;
                        c++;
                    }
                }
                if (c >= 2) {
                    D meanAhead = sum / c;  // positive: neighbours are ahead of me
                    if (meanAhead < -prm("cohere_slack")) {
                        D lead = -meanAhead - prm("cohere_slack");
                        rq.maxSpeed = max(1, (int)floor(7 - lead * prm("cohere_k")));
                    }
                }
            }
        } else {
            // rally toward blob centroid (or home if blob is us alone)
            D tx = bcx, ty = bcy;
            if (Fm < 4) {
                tx = hx;
                ty = hy;
            }
            rq.gx = tx;
            rq.gy = ty;
            rq.mode = 1;
            rq.stand = 3.0;
            rq.avoidEnemies = true;
            rq.enemyPenaltyRadius = 13.0;
        }
        jobs.push_back({f, rq, false, -1, dEn});
    }

    sort(jobs.begin(), jobs.end(), [](const Job& a, const Job& b) { return a.prio < b.prio; });
    for (auto& j : jobs) {
        const Ship& s = ships[j.si];
        if (j.dockNow) {
            cmdDock(s.id, j.dockPlanet);
            continue;
        }
        if (chrono::duration<double>(chrono::steady_clock::now() - turnStart).count() > 1.3) continue;  // out of time: stay put
        MoveRes m = navigate(j.rq);
        setTraj(j.si, m.ex, m.ey);
        if (m.speed > 0) cmdThrust(s.id, m.speed, m.angle);
    }
}

int main() {
    ios::sync_with_stdio(false);
    cin.tie(nullptr);
    if (const char* e = getenv("H2P")) {
        string str = e;
        stringstream ss(str);
        string tok;
        while (getline(ss, tok, ',')) {
            auto eq = tok.find('=');
            if (eq == string::npos) continue;
            P[tok.substr(0, eq)] = atof(tok.substr(eq + 1).c_str());
        }
    }
    string line;
    getline(cin, line);
    ME = atoi(line.c_str());
    getline(cin, line);
    {
        stringstream ss(line);
        ss >> W >> H;
    }
    // first state
    if (!readState()) return 0;
    cout << "Wyrmling" << endl;
    while (true) {
        if (!readState()) break;
        auto t0 = chrono::steady_clock::now();
        turnStart = t0;
        outbuf.clear();
        turnNo++;
        playTurn();
        cout << outbuf << "\n" << flush;
        if (prm("verbose") > 0) {
            auto t1 = chrono::steady_clock::now();
            static FILE* lf = fopen(getenv("H2LOG") ? getenv("H2LOG") : "/dev/null", "a");
            if (lf) {
                fprintf(lf, "turn %d %.1fms\n", turnNo, chrono::duration<double, milli>(t1 - t0).count());
                fflush(lf);
            }
        }
    }
    return 0;
}
