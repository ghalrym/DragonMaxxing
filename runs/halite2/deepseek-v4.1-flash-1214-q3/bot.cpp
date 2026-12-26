// Halite II bot - "NovaCore"
// C++17, self-contained protocol implementation.
#include <bits/stdc++.h>
using namespace std;

struct Ship {
    int id = 0;
    int owner = -1;
    double x = 0, y = 0;
    int hp = 0;
    int status = 0; // 0 undocked, 1 docking, 2 docked, 3 undocking
    int planet = -1;
    int progress = 0;
};

struct Planet {
    int id = 0;
    double x = 0, y = 0;
    int hp = 0;
    double r = 0;
    int spots = 0;
    int owner = -1;
    int docked = 0;
};

static const double PI = 3.14159265358979323846;
static double COS_TAB[360], SIN_TAB[360];

static inline double sq(double v) { return v * v; }
static inline double dist2(double ax, double ay, double bx, double by) {
    double dx = ax - bx, dy = ay - by;
    return dx * dx + dy * dy;
}
static inline double dist(double ax, double ay, double bx, double by) {
    return sqrt(dist2(ax, ay, bx, by));
}
// squared distance from point p to segment a-b
static inline double pointSegDist2(double ax, double ay, double bx, double by,
                                   double px, double py) {
    double dx = bx - ax, dy = by - ay;
    double l2 = dx * dx + dy * dy;
    if (l2 <= 1e-12) return dist2(ax, ay, px, py);
    double t = ((px - ax) * dx + (py - ay) * dy) / l2;
    if (t < 0) t = 0;
    else if (t > 1) t = 1;
    double cx = ax + t * dx, cy = ay + t * dy;
    return dist2(cx, cy, px, py);
}
// min squared distance between two points moving linearly over t in [0,1]
static inline double movingSegMinDist2(double ax, double ay, double bx, double by,
                                       double cx, double cy, double dx, double dy) {
    double r0x = ax - cx, r0y = ay - cy;
    double vx = (bx - ax) - (dx - cx), vy = (by - ay) - (dy - cy);
    double v2 = vx * vx + vy * vy;
    double t = 0;
    if (v2 > 1e-12) {
        t = -(r0x * vx + r0y * vy) / v2;
        if (t < 0) t = 0;
        else if (t > 1) t = 1;
    }
    double px = r0x + t * vx, py = r0y + t * vy;
    return px * px + py * py;
}

enum TaskType { TASK_NONE = 0, TASK_DOCK = 1, TASK_ATTACK = 2, TASK_HOLD = 3 };
struct Task {
    TaskType type = TASK_NONE;
    int target = -1; // planet index for dock, ship index for attack
    double hx = 0, hy = 0; // hold point
};

int main() {
    ios::sync_with_stdio(false);
    cin.tie(nullptr);

    for (int a = 0; a < 360; ++a) {
        double rad = a * PI / 180.0;
        COS_TAB[a] = cos(rad);
        SIN_TAB[a] = sin(rad);
    }

    int myId = -1;
    int W = 0, H = 0;
    if (!(cin >> myId)) return 0;
    if (!(cin >> W >> H)) return 0;
    // Send bot name immediately (engine allows 60s for initialization).
    cout << "NovaCore" << '\n' << flush;

    const string BOT_NAME = "NovaCore";
    bool debug = false;
    const char* dbgEnv = getenv("HALITE_DEBUG");
    if (dbgEnv && dbgEnv[0] == '1') debug = true;
    FILE* dbgFile = nullptr;
    if (debug) {
        string fn = to_string(myId) + "_NovaCore_debug.log";
        dbgFile = fopen(fn.c_str(), "w");
    }
    auto logmsg = [&](const string& s) {
        if (dbgFile) { fprintf(dbgFile, "%s\n", s.c_str()); fflush(dbgFile); }
    };

    int lastNumPlayers = 0;
    auto readState = [&](vector<Ship>& ships, vector<Planet>& planets) -> bool {
        int numPlayers = 0;
        if (!(cin >> numPlayers)) return false;
        lastNumPlayers = numPlayers;
        ships.clear();
        for (int pi = 0; pi < numPlayers; ++pi) {
            int pid = 0, nships = 0;
            cin >> pid >> nships;
            for (int k = 0; k < nships; ++k) {
                Ship s;
                double velx = 0, vely = 0;
                int cooldown = 0;
                cin >> s.id >> s.x >> s.y >> s.hp >> velx >> vely
                    >> s.status >> s.planet >> s.progress >> cooldown;
                s.owner = pid;
                ships.push_back(s);
            }
        }
        int numPlanets = 0;
        if (!(cin >> numPlanets)) return false;
        planets.assign(numPlanets, Planet());
        for (int k = 0; k < numPlanets; ++k) {
            Planet p;
            int owned = 0, ownerToken = 0, curProd = 0, remProd = 0;
            cin >> p.id >> p.x >> p.y >> p.hp >> p.r >> p.spots
                >> curProd >> remProd >> owned >> ownerToken >> p.docked;
            p.owner = owned ? ownerToken : -1;
            for (int j = 0; j < p.docked; ++j) {
                int dummy = 0;
                cin >> dummy;
            }
            planets[k] = p;
        }
        return true;
    };

    // The engine sends one initial map state before real turn 1 begins.
    {
        vector<Ship> initShips;
        vector<Planet> initPlanets;
        if (!readState(initShips, initPlanets)) return 0;
    }
    int gamePlayers = lastNumPlayers;

    int turnNo = 0;
    double maxTurnMs = 0.0;
    long long totalMs = 0;

    while (true) {
        vector<Ship> ships;
        vector<Planet> planets;
        if (!readState(ships, planets)) break;

        auto tStart = chrono::steady_clock::now();
        ++turnNo;
        if (debug) logmsg("START turn " + to_string(turnNo) + " N=" + to_string((int)ships.size()) + " P=" + to_string((int)planets.size()));
        int N = (int)ships.size();
        int P = (int)planets.size();

        vector<int> myShips, myUndocked, enemyShips;
        for (int i = 0; i < N; ++i) {
            if (ships[i].owner == myId) {
                myShips.push_back(i);
                if (ships[i].status == 0) myUndocked.push_back(i);
            } else {
                enemyShips.push_back(i);
            }
        }

        // ---------- task assignment ----------
        vector<Task> tasks(N);
        vector<int> remCap(P, 0);
        vector<char> neutralClaimed(P, 0);
        for (int p = 0; p < P; ++p) {
            if (planets[p].owner == myId) {
                remCap[p] = max(0, planets[p].spots - planets[p].docked);
            } else if (planets[p].owner == -1) {
                remCap[p] = max(0, planets[p].spots - planets[p].docked);
            }
        }

        // Precompute nearest enemy undocked ship distance to each planet
        vector<double> nearEnemy(P, 1e18);
        for (int p = 0; p < P; ++p) {
            if (planets[p].owner != -1) continue;
            for (int e : enemyShips) {
                if (ships[e].status != 0) continue;
                double d = dist(planets[p].x, planets[p].y, ships[e].x, ships[e].y);
                if (d < nearEnemy[p]) nearEnemy[p] = d;
            }
        }

        int myDockedCount = 0;
        int enemyDockedCount = 0;
        for (int i = 0; i < N; ++i) {
            if (ships[i].status == 2) {
                if (ships[i].owner == myId) myDockedCount++;
                else enemyDockedCount++;
            }
        }
        int neutralCount = 0;
        for (int p = 0; p < P; ++p) if (planets[p].owner == -1) neutralCount++;
        bool stalled = (turnNo > 30 && myDockedCount <= 4 && enemyDockedCount <= 4 && neutralCount >= 2);

        // ---------- defense of owned planets ----------
        vector<int> threats;
        for (int e : enemyShips) {
            if (ships[e].status != 0) continue;
            bool th = false;
            for (int p = 0; p < P; ++p) {
                if (planets[p].owner != myId) continue;
                if (dist(ships[e].x, ships[e].y, planets[p].x, planets[p].y) <= planets[p].r + 22.0) {
                    th = true;
                    break;
                }
            }
            if (th) threats.push_back(e);
        }
        if (!threats.empty()) {
            // Sort threats by proximity to our closest planet
            sort(threats.begin(), threats.end(), [&](int a, int b) {
                double da = 1e18, db = 1e18;
                for (int p = 0; p < P; ++p) if (planets[p].owner == myId) {
                    da = min(da, dist(ships[a].x, ships[a].y, planets[p].x, planets[p].y) - planets[p].r);
                    db = min(db, dist(ships[b].x, ships[b].y, planets[p].x, planets[p].y) - planets[p].r);
                }
                return da < db;
            });
            // First pass: one defender per threat
            for (int e : threats) {
                int best = -1; double bd = 32.0;
                for (int i : myUndocked) {
                    if (tasks[i].type != TASK_NONE) continue;
                    double d = dist(ships[i].x, ships[i].y, ships[e].x, ships[e].y);
                    if (d < bd) { bd = d; best = i; }
                }
                if (best >= 0) {
                    tasks[best].type = TASK_ATTACK;
                    tasks[best].target = e;
                }
            }
            // Second pass: extra defender for high-health threats
            for (int e : threats) {
                if (ships[e].hp <= 191) continue;
                int cnt = 0;
                for (int i : myUndocked) if (tasks[i].type == TASK_ATTACK && tasks[i].target == e) ++cnt;
                if (cnt >= 2) continue;
                int best = -1; double bd = 32.0;
                for (int i : myUndocked) {
                    if (tasks[i].type != TASK_NONE) continue;
                    double d = dist(ships[i].x, ships[i].y, ships[e].x, ships[e].y);
                    if (d < bd) { bd = d; best = i; }
                }
                if (best >= 0) {
                    tasks[best].type = TASK_ATTACK;
                    tasks[best].target = e;
                }
            }
        }

        // ---------- immediate docking ----------
        for (int i : myUndocked) {
            if (tasks[i].type != TASK_NONE) continue;
            int bestP = -1;
            double bestScore = -1e18;
            for (int p = 0; p < P; ++p) {
                if (remCap[p] <= 0) continue;
                if (!(planets[p].owner == myId || planets[p].owner == -1)) continue;
                double d = dist(ships[i].x, ships[i].y, planets[p].x, planets[p].y);
                if (d <= planets[p].r + 4.45) {
                    double val = (planets[p].owner == -1) ? (1.5 + 0.18 * planets[p].spots)
                                                          : (1.0 + 0.01 * planets[p].spots);
                    if (val > bestScore) { bestScore = val; bestP = p; }
                }
            }
            if (bestP >= 0) {
                tasks[i].type = TASK_DOCK;
                tasks[i].target = bestP;
                remCap[bestP]--;
                if (planets[bestP].owner == -1) neutralClaimed[bestP] = 1;
            }
        }

        // ---------- economic assignment (slots + greedy matching) ----------
        struct Slot { int p; double val; bool used; };
        vector<Slot> slots;
        slots.reserve(512);
        for (int p = 0; p < P; ++p) {
            if (remCap[p] <= 0) continue;
            if (planets[p].owner == myId) {
                for (int k = 0; k < remCap[p]; ++k) slots.push_back({p, 1.15, false});
            } else if (planets[p].owner == -1) {
                int start = 0;
                if (!neutralClaimed[p]) {
                    slots.push_back({p, 1.6 + 0.18 * planets[p].spots, false});
                    start = 1;
                }
                for (int k = start; k < remCap[p]; ++k) slots.push_back({p, 0.80, false});
            }
        }

        // Strategy selection:
        //  - 2-player: aggressive early rush (dock only opportunistically via immediate docking),
        //    switching back to expansion if the economy stalls at a low docked count.
        //  - 4-player: full economic expansion.
        bool aggressiveMode = (gamePlayers <= 2 && !stalled);
        vector<int> econShips;
        if (!aggressiveMode) {
            for (int i : myUndocked) if (tasks[i].type == TASK_NONE) econShips.push_back(i);
        }

        if (!slots.empty() && !econShips.empty()) {
            struct Pair { float score; int ship; int slot; };
            vector<Pair> pairs;
            pairs.reserve(econShips.size() * slots.size());
            for (int i : econShips) {
                for (int s = 0; s < (int)slots.size(); ++s) {
                    int p = slots[s].p;
                    double dc = dist(ships[i].x, ships[i].y, planets[p].x, planets[p].y);
                    double travel = dc - (planets[p].r + 3.0);
                    if (travel < 0) travel = 0;
                    double score = slots[s].val / (travel + 20.0);
                    if (planets[p].owner == -1 && nearEnemy[p] < planets[p].r + 15.0) {
                        if (nearEnemy[p] + 3.0 < dc) score *= 0.25;
                        else score *= 0.72;
                    }
                    pairs.push_back({(float)score, i, s});
                }
            }
            sort(pairs.begin(), pairs.end(), [](const Pair& a, const Pair& b) {
                return a.score > b.score;
            });
            for (const Pair& pr : pairs) {
                if (tasks[pr.ship].type != TASK_NONE) continue;
                if (slots[pr.slot].used) continue;
                slots[pr.slot].used = true;
                tasks[pr.ship].type = TASK_DOCK;
                tasks[pr.ship].target = slots[pr.slot].p;
                remCap[slots[pr.slot].p]--;
            }
        }

        // ---------- offense assignment for remaining undocked ships ----------
        vector<int> military;
        for (int i : myUndocked) if (tasks[i].type == TASK_NONE) military.push_back(i);
        if (!military.empty()) {
            // Map planet id -> index
            unordered_map<int,int> planetById;
            planetById.reserve(P*2);
            for (int p = 0; p < P; ++p) planetById[planets[p].id] = p;

            // Precompute target stats for enemy ships
            vector<int> defCount(N, 0);
            vector<int> enemyNearCount(N, 0);
            vector<int> friendlyNearCount(N, 0);
            vector<int> targetPlanetIdx(N, -1);
            for (int e : enemyShips) {
                int dc = 0, en = 0, fr = 0;
                int pidx = -1;
                if (ships[e].planet >= 0) {
                    auto it = planetById.find(ships[e].planet);
                    if (it != planetById.end()) pidx = it->second;
                }
                targetPlanetIdx[e] = pidx;
                double supportR = 20.0;
                if (pidx >= 0) supportR = max(22.0, 2.0 * planets[pidx].r + 18.0);
                double sr2 = supportR * supportR;
                for (int e2 : enemyShips) {
                    if (ships[e2].status != 0) continue;
                    double d2 = dist2(ships[e].x, ships[e].y, ships[e2].x, ships[e2].y);
                    if (d2 <= 14.0 * 14.0) dc++;
                    if (d2 <= 20.0 * 20.0) en++;
                }
                for (int m : military) {
                    double d2 = dist2(ships[e].x, ships[e].y, ships[m].x, ships[m].y);
                    if (d2 <= sr2) fr++;
                }
                defCount[e] = dc;
                enemyNearCount[e] = en;
                friendlyNearCount[e] = fr;
            }

            for (int i : military) {
                int bestT = -1;
                double bestScore = 0.0;
                for (int e : enemyShips) {
                    const Ship& t = ships[e];
                    double d = dist(ships[i].x, ships[i].y, t.x, t.y);
                    double val = 0.0;
                    if (t.status != 0) {
                        val = 100.0 + (255 - t.hp) * 0.4;
                        int pidx = targetPlanetIdx[e];
                        if (pidx >= 0) {
                            val += 10.0 + 5.0 * planets[pidx].spots;
                            if (planets[pidx].owner != -1 && planets[pidx].docked <= 1) val += 35.0;
                        }
                        int def = defCount[e];
                        if (def > 0) {
                            if (friendlyNearCount[e] < def + 1) continue; // insufficient force, stage instead
                            val /= (1.0 + 0.35 * def);
                        }
                    } else {
                        if (t.hp <= 64) val = 90.0;
                        else if (t.hp <= 127) val = 45.0;
                        if (enemyNearCount[e] >= 1 &&
                            friendlyNearCount[e] >= 2 * enemyNearCount[e]) {
                            val = max(val, 25.0);
                        }
                        if (val <= 0.0) continue;
                    }
                    double score = val / (d + 15.0);
                    if (score > bestScore) { bestScore = score; bestT = e; }
                }
                if (bestT >= 0) {
                    tasks[i].type = TASK_ATTACK;
                    tasks[i].target = bestT;
                } else {
                    // Stage near nearest enemy planet (outside weapon range) to regroup.
                    int bestP = -1; double bd = 1e18;
                    for (int p = 0; p < P; ++p) {
                        if (planets[p].owner == myId || planets[p].owner == -1) continue;
                        double d = dist(ships[i].x, ships[i].y, planets[p].x, planets[p].y);
                        if (d < bd) { bd = d; bestP = p; }
                    }
                    if (bestP >= 0) {
                        // Consistent staging point: on the side facing our nearest owned planet.
                        int nearMine = -1; double md = 1e18;
                        for (int pp = 0; pp < P; ++pp) {
                            if (planets[pp].owner != myId) continue;
                            double dd = dist2(planets[pp].x, planets[pp].y, planets[bestP].x, planets[bestP].y);
                            if (dd < md) { md = dd; nearMine = pp; }
                        }
                        double dirx, diry;
                        if (nearMine >= 0) {
                            dirx = planets[nearMine].x - planets[bestP].x;
                            diry = planets[nearMine].y - planets[bestP].y;
                        } else {
                            dirx = W * 0.5 - planets[bestP].x;
                            diry = H * 0.5 - planets[bestP].y;
                        }
                        double dl = sqrt(dirx * dirx + diry * diry);
                        if (dl < 1e-6) { dirx = 1; diry = 0; dl = 1; }
                        double rr = planets[bestP].r + 15.0;
                        tasks[i].type = TASK_HOLD;
                        tasks[i].hx = planets[bestP].x + rr * dirx / dl;
                        tasks[i].hy = planets[bestP].y + rr * diry / dl;
                    } else if (!enemyShips.empty()) {
                        int ne = -1; double nd = 1e18;
                        for (int e : enemyShips) {
                            double d = dist(ships[i].x, ships[i].y, ships[e].x, ships[e].y);
                            if (d < nd) { nd = d; ne = e; }
                        }
                        tasks[i].type = TASK_ATTACK;
                        tasks[i].target = ne;
                    } else {
                        tasks[i].type = TASK_HOLD;
                        tasks[i].hx = ships[i].x;
                        tasks[i].hy = ships[i].y;
                    }
                }
            }
        }

        // ---------- movement planning & command output ----------
        vector<char> hasPlanned(N, 0);
        vector<double> plannedX(N, 0), plannedY(N, 0);
        for (int i : myShips) {
            if (ships[i].status != 0) {
                hasPlanned[i] = 1;
                plannedX[i] = ships[i].x;
                plannedY[i] = ships[i].y;
            }
        }

        // precompute nearby ship indices for each of my undocked ships (within 16)
        vector<vector<int>> nearby(N);
        for (int i : myUndocked) {
            for (int j = 0; j < N; ++j) {
                if (j == i) continue;
                if (dist2(ships[i].x, ships[i].y, ships[j].x, ships[j].y) <= 16.0 * 16.0) {
                    nearby[i].push_back(j);
                }
            }
        }

        ostringstream out;
        // First, resolve immediate dock commands
        vector<int> movers;
        for (int i : myUndocked) {
            if (tasks[i].type == TASK_DOCK) {
                int p = tasks[i].target;
                const Planet& pl = planets[p];
                double d = dist(ships[i].x, ships[i].y, pl.x, pl.y);
                if (d <= pl.r + 4.45) {
                    out << "d " << ships[i].id << " " << pl.id << " ";
                    hasPlanned[i] = 1;
                    plannedX[i] = ships[i].x;
                    plannedY[i] = ships[i].y;
                    continue;
                }
            }
            movers.push_back(i);
        }

        const double FRIENDLY_R2 = 1.10 * 1.10;
        const double ENEMY_COLL_R2 = 1.05 * 1.05;
        const double AURA_R2 = 5.0 * 5.0;

        // Precompute offsets list (5 degree resolution, both directions)
        vector<int> offsets;
        offsets.reserve(73);
        offsets.push_back(0);
        for (int k = 1; k <= 36; ++k) {
            offsets.push_back(5 * k);
            offsets.push_back(-5 * k);
        }

        for (int i : movers) {
            const Ship& me = ships[i];
            Task task = tasks[i];

            // Determine desired target point and role
            double tx = me.x, ty = me.y;
            double desiredDist = 0.0;
            bool isAttackShip = false;
            bool isDock = false;
            int targetShip = -1;
            if (task.type == TASK_DOCK) {
                isDock = true;
                const Planet& pl = planets[task.target];
                double ang = atan2(me.y - pl.y, me.x - pl.x);
                double rr = pl.r + 3.0;
                tx = pl.x + rr * cos(ang);
                ty = pl.y + rr * sin(ang);
            } else if (task.type == TASK_ATTACK) {
                isAttackShip = true;
                targetShip = task.target;
                const Ship& t = ships[targetShip];
                tx = t.x; ty = t.y;
                desiredDist = 4.0;
            } else if (task.type == TASK_HOLD) {
                tx = task.hx; ty = task.hy;
            }

            double baseAngRad = atan2(ty - me.y, tx - me.x);
            if (isAttackShip && dist(me.x, me.y, tx, ty) < 1e-6) baseAngRad = 0;
            int baseDeg = (int)llround(baseAngRad * 180.0 / PI);
            baseDeg = ((baseDeg % 360) + 360) % 360;

            double bestScore = -1e30;
            int bestAngle = baseDeg;
            int bestSpeed = 0;

            // evaluate speed 0 and all other candidates
            for (int oi = -1; oi < (int)offsets.size(); ++oi) {
                int ang;
                if (oi == -1) ang = baseDeg;
                else {
                    ang = baseDeg + offsets[oi];
                    ang = ((ang % 360) + 360) % 360;
                }
                double ux = COS_TAB[ang], uy = SIN_TAB[ang];
                int maxSp = (oi == -1) ? 0 : 7;
                for (int sp = 0; sp <= maxSp; ++sp) {
                    if (oi == -1 && sp != 0) continue;
                    double nx = me.x + ux * sp;
                    double ny = me.y + uy * sp;
                    // bounds
                    if (nx < 0.45 || nx > W - 0.45 || ny < 0.45 || ny > H - 0.45) continue;
                    // planet collision check
                    bool bad = false;
                    for (int p = 0; p < P; ++p) {
                        double rr = planets[p].r + 0.68;
                        if (pointSegDist2(me.x, me.y, nx, ny, planets[p].x, planets[p].y) <= rr * rr) {
                            bad = true; break;
                        }
                    }
                    if (bad) continue;

                    double score = 0.0;
                    if (isDock) {
                        double dd = dist(nx, ny, tx, ty);
                        score = -10.0 * dd;
                    } else if (isAttackShip) {
                        double dd = dist(nx, ny, tx, ty);
                        score = -8.0 * fabs(dd - desiredDist);
                    } else {
                        double dd = dist(nx, ny, tx, ty);
                        score = -5.0 * dd;
                    }

                    // nearby ships: collision, local combat balance and enemy aura
                    int support = 0;
                    int extraAura = 0;
                    int extraEndAura = 0;
                    bool targetInAura = false;
                    for (int j : nearby[i]) {
                        const Ship& o = ships[j];
                        if (o.owner == myId) {
                            if (hasPlanned[j]) {
                                double d2 = movingSegMinDist2(me.x, me.y, nx, ny,
                                                              o.x, o.y, plannedX[j], plannedY[j]);
                                if (d2 < FRIENDLY_R2) score -= 30000.0;
                            } else {
                                double d2 = pointSegDist2(me.x, me.y, nx, ny, o.x, o.y);
                                if (d2 < FRIENDLY_R2) score -= 20000.0;
                            }
                            if (o.status == 0) {
                                double ox = hasPlanned[j] ? plannedX[j] : o.x;
                                double oy = hasPlanned[j] ? plannedY[j] : o.y;
                                if (dist2(nx, ny, ox, oy) <= 7.0 * 7.0) support++;
                            }
                        } else {
                            double dseg2 = pointSegDist2(me.x, me.y, nx, ny, o.x, o.y);
                            // ship-ship collision
                            if (dseg2 <= ENEMY_COLL_R2) { bad = true; break; }
                            // enemy attack aura (only undocked ships can fire)
                            if (o.status == 0 && dseg2 <= AURA_R2) {
                                bool isTarget = isAttackShip && j == targetShip;
                                if (isTarget) {
                                    targetInAura = true;
                                } else {
                                    extraAura++;
                                    if (dist2(nx, ny, o.x, o.y) <= AURA_R2) extraEndAura++;
                                }
                            }
                        }
                    }
                    if (bad) continue;
                    if (isDock) {
                        score -= 500.0 * (extraAura + (targetInAura ? 1 : 0));
                        if (extraEndAura > 0) score -= 220.0 * extraEndAura;
                    } else if (isAttackShip) {
                        int totalThreat = extraAura + (targetInAura ? 1 : 0);
                        int effective = support + 1;
                        if (totalThreat > 0) {
                            if (effective > totalThreat) score -= extraAura * 8.0;
                            else score -= extraAura * 120.0;
                        }
                        if (extraEndAura > 0) {
                            score -= extraEndAura * ((effective > totalThreat) ? 10.0 : 150.0);
                        }
                    } else {
                        // HOLD/staging: avoid enemy auras strongly
                        score -= 300.0 * extraAura;
                        if (extraEndAura > 0) score -= 100.0 * extraEndAura;
                    }

                    if (score > bestScore) {
                        bestScore = score;
                        bestAngle = ang;
                        bestSpeed = sp;
                    }
                }
            }

            // Commit planned position and command
            double nx = me.x + COS_TAB[bestAngle] * bestSpeed;
            double ny = me.y + SIN_TAB[bestAngle] * bestSpeed;
            hasPlanned[i] = 1;
            plannedX[i] = nx;
            plannedY[i] = ny;
            if (bestSpeed > 0) {
                out << "t " << me.id << " " << bestSpeed << " " << bestAngle << " ";
            }
        }

        if (debug && (turnNo % 20 == 0)) {
            int myDock=0, myUndock=0, myPlanets=0, neu=0, enePlanets=0, eneShips=0, eneDock=0, zeroOwned=0;
            for (int si=0; si<N; ++si) {
                if (ships[si].owner==myId) { if (ships[si].status==0) myUndock++; else myDock++; }
                else { eneShips++; if (ships[si].status!=0) eneDock++; }
            }
            for (int pp=0; pp<P; ++pp) {
                if (planets[pp].owner==myId) myPlanets++;
                else if (planets[pp].owner==-1) neu++;
                else enePlanets++;
                if (planets[pp].owner>=0 && planets[pp].docked==0) zeroOwned++;
            }
            logmsg("STAT turn="+to_string(turnNo)+" myUndock="+to_string(myUndock)+" myDock="+to_string(myDock)+" myP="+to_string(myPlanets)+" neutral="+to_string(neu)+" enemyP="+to_string(enePlanets)+" enemyShips="+to_string(eneShips)+" enemyDock="+to_string(eneDock)+" zeroOwned="+to_string(zeroOwned));
        }
        out << '\n';
        if (debug) logmsg("CMD turn " + to_string(turnNo) + ": " + out.str());
        cout << out.str() << flush;

        auto tEnd = chrono::steady_clock::now();
        double ms = chrono::duration<double, milli>(tEnd - tStart).count();
        totalMs += (long long)ms;
        if (ms > maxTurnMs) maxTurnMs = ms;
        if (debug && (turnNo % 25 == 0 || ms > 200.0)) {
            logmsg("turn " + to_string(turnNo) + " ms=" + to_string(ms) +
                   " ships=" + to_string(myUndocked.size()) + "/" + to_string(myShips.size()) +
                   " maxms=" + to_string(maxTurnMs));
        }
    }

    if (dbgFile) {
        logmsg("FINAL turns=" + to_string(turnNo) + " maxms=" + to_string(maxTurnMs) +
               " avgms=" + to_string(turnNo ? totalMs / turnNo : 0));
        fclose(dbgFile);
    }
    return 0;
}
