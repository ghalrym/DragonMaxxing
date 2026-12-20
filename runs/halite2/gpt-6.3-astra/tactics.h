// The engine adds both hull radii to the five-unit weapon reach.
// Combat starts at a center separation of six, or 13 with a full thrust.
// Optimize a group of ships against several plausible enemy maneuvers.
// A shot goes to the first enemy crossing the weapon radius. Ships already
// inside the radius at the beginning of a turn divide the shot equally.
namespace tactics {
constexpr int limit = 9, scenarios = 12;
struct Unit {
    V p, v;
    int hp;
    bool fixed;
    double time, damage, share;
    bool crash;
    bool doomed = false;
    void reset() {
        time = 2;
        damage = share = 0;
        crash = false;
    }
    void see(double t) {
        if (fixed)
            return;
        if (t < time) {
            time = t;
            share = 1;
        } else if (t == time)
            share++;
    }
    double loss() const {
        if (crash)
            return hp + 77;
        return damage >= hp - .00001 ? hp + 77 : damage;
    }
};

struct Skirmish {
    vector<int> blue, red;
    Unit us[limit], them[limit];
    V forecast[scenarios][limit], desired[limit];
    double times[limit][limit];
    int n, m;
    void prepare() {
        n = blue.size();
        m = red.size();
        for (int i = 0; i < n; i++) {
            auto &s = ships[blue[i]];
            us[i] = {s.p, s.v, s.hp, bool(s.status || s.colony >= 0), 2, 0, 0, false};
            desired[i] = s.v;
        }
        for (int j = 0; j < m; j++) {
            auto &s = ships[red[j]];
            them[j] = {s.p, {}, s.hp, bool(s.status), 2, 0, 0, false};
            V to;
            double best = 1e6;
            for (int i = 0; i < n; i++) {
                double d = dist(s.p, us[i].p);
                if (d < best) {
                    best = d;
                    to = us[i].p - s.p;
                }
            }
            for (int k = 0; k < scenarios; k++) {
                V v;
                if (!s.status) {
                    double a = to.angle();
                    if (k == 1)
                        v = polar(a) * min(7., best);
                    if (k == 2)
                        v = polar(a) * clamp(best - 4.5, 0., 7.);
                    if (k == 3)
                        v = s.last;
                    if (k == 4 || k == 5)
                        v = polar(a + (k == 4 ? 1 : -1) * (best < 8 ? 1.25 : .32)) * 7;
                    if (k == 6)
                        v = polar(a) * clamp(best - 12., -7., 7.);
                    if (k == 7)
                        v = polar(a) * clamp(best - 2., 0., 7.);
                    if (k >= 8) {
                        double sign = (k % 2 == 0 ? 1 : -1);
                        v = polar(a + sign * (best < 7 ? .91 : .46)) * min(7., max(2., best - 2.5));
                        if (k >= 10)
                            v = polar(a + sign * (best < 7 ? 1.8 : .22)) * min(7., best);
                    }
                    // Keep a predicted charge from sending an entire
                    // enemy squad through a single point.
                    auto clear = [&](V w) {
                        for (auto &b : worlds)
                            if (approach(s.p - b.p, w) < sq(b.r + .5))
                                return false;
                        for (int l = 0; l < m; l++)
                            if (l != j) {
                                V sep = s.p - ships[red[l]].p;
                                V rel = l < j ? w - forecast[k][l] : w;
                                if (approach(sep, rel) < 1.001)
                                    return false;
                            }
                        return true;
                    };
                    if (!clear(v)) {
                        double angle = v.angle(), speed = v.len();
                        v = {};
                        for (double off : {.22, -.22, .45, -.45, .75, -.75, 1., -1.}) {
                            V w = polar(angle + off) * speed;
                            if (clear(w)) {
                                v = w;
                                break;
                            }
                        }
                    }
                }
                forecast[k][j] = v;
            }
        }
        // Resolve guaranteed opening damage before extrapolating future hits.
        simulate(0);
        for (int i = 0; i < n; i++) {
            double damage = 0;
            for (int j = 0; j < m; j++)
                if (!them[j].fixed && times[i][j] == 0)
                    damage += 64 / them[j].share;
            us[i].doomed = damage + .00001 >= us[i].hp;
        }
        for (int j = 0; j < m; j++) {
            double damage = 0;
            for (int i = 0; i < n; i++)
                if (!us[i].fixed && times[i][j] == 0)
                    damage += 64 / us[i].share;
            them[j].doomed = damage + .00001 >= them[j].hp;
        }
    }
    double simulate(int k) {
        for (int j = 0; j < m; j++) {
            them[j].reset();
            them[j].v = forecast[k][j];
        }
        for (int i = 0; i < n; i++) {
            Unit &a = us[i];
            a.reset();
            for (int j = 0; j < m; j++) {
                Unit &b = them[j];
                V r = a.p - b.p, v = a.v - b.v;
                double t = 3;
                if ((a.doomed || b.doomed) && r.sq() >= 36) {
                    times[i][j] = t;
                    continue;
                }
                if (approach(r, v) < 36) {
                    if (r.sq() < 36)
                        t = 0;
                    else {
                        double q = -r.dot(v);
                        t = (q - sqrt(max(0., q * q - v.sq() * (r.sq() - 36)))) / v.sq();
                    }
                    a.see(t);
                    b.see(t);
                    if (!a.doomed && !b.doomed && approach(r, v) < 1)
                        a.crash = b.crash = true;
                }
                times[i][j] = t;
            }
        }
        for (int i = 0; i < n; i++)
            for (int j = 0; j < m; j++) {
                Unit &a = us[i], &b = them[j];
                double t = times[i][j];
                if (a.time == t)
                    b.damage += 64 / a.share;
                if (b.time == t)
                    a.damage += 64 / b.share;
            }
        double val = 0;
        for (int i = 0; i < n; i++) {
            Unit &a = us[i];
            val -= a.loss() * (a.fixed ? .85 : 1.);
            if (a.crash)
                val -= max(0, a.hp - 100) * .66;
            if (a.crash || a.damage >= a.hp || a.fixed)
                continue;
            double d = 1e5;
            for (int j = 0; j < m; j++) {
                Unit &b = them[j];
                if (!b.crash && b.damage < b.hp)
                    d = min(d, (a.p + a.v - b.p - b.v).sq());
            }
            val += d < 35.9 ? 24 : d < 169 ? 6 : 0;
        }
        for (int j = 0; j < m; j++) {
            Unit &b = them[j];
            val += b.loss() * (b.fixed ? .87 : 1.);
            if (b.crash || b.damage >= b.hp || b.fixed)
                continue;
            double d = 1e5;
            for (int i = 0; i < n; i++) {
                Unit &a = us[i];
                if (!a.crash && a.damage < a.hp)
                    d = min(d, (a.p + a.v - b.p - b.v).sq());
            }
            val -= d < 36 ? 24 : d < 169 ? 6 : 0;
        }
        return val;
    }
    double evaluate() {
        double total = 0, worst = 1e8;
        for (int k = 0; k < scenarios; k++) {
            double v = simulate(k);
            total += v;
            worst = min(worst, v);
        }
        double score = total / scenarios + .12 * worst;
        for (int i = 0; i < n; i++) {
            if (us[i].fixed || us[i].doomed)
                continue;
            V p = us[i].p + us[i].v;
            double gap = 10;
            for (int l = 0; l < n; l++)
                if (i != l && !us[l].fixed)
                    gap = min(gap, dist(p, us[l].p + us[l].v));
            for (int j = 0; j < m; j++)
                if (!them[j].fixed) {
                    double d = dist(p, them[j].p);
                    if (d < 6 && us[i].hp >= 120)
                        score -= 2. * (6 - d);
                    if (us[i].hp >= 115 && !them[j].doomed) {
                        V r = us[i].p - them[j].p;
                        double sep = sqrt(approach(r, us[i].v - r.unit() * min(7., r.len())));
                        score -= max(0., 2.4 - sep) * 4.5;
                    }
                }
            score -= 4.3 * max(0., gap - 1.45) + 1.17 * dist(us[i].v, desired[i]);
        }
        for (int j = 0; j < m; j++)
            if (!them[j].fixed && !them[j].doomed) {
                double d = 1e6;
                for (int i = 0; i < n; i++)
                    if (!us[i].doomed)
                        d = min(d, dist(us[i].p + us[i].v, them[j].p));
                if (d < 13 && d > 6)
                    score -= 5;
            }
        return score;
    }
    void optimize() {
        prepare();
        double best = evaluate();
        for (int pass = 0; pass < 2; pass++)
            for (int i = 0; i < n; i++) {
                if (us[i].fixed || us[i].doomed)
                    continue;
                auto &s = ships[blue[i]];
                vector<Obstacle> rocks;
                for (auto &b : worlds)
                    if (dist(b.p, s.p) < b.r + 7.6)
                        rocks.push_back({s.p - b.p, {}, sq(b.r + .502)});
                for (int j : ours)
                    if (j != blue[i] && dist(ships[j].p, s.p) < 15.1)
                        rocks.push_back({s.p - ships[j].p, ships[j].v, 1.00401});
                for (int j : targets)
                    if (dist(ships[j].p, s.p) < 8.01)
                        rocks.push_back({s.p - ships[j].p, {}, 1.00401});
                auto test = [&](int speed, int angle) {
                    V v = moves[speed][angle], p = s.p + v;
                    if (p.x < .51 || p.x > W - .51 || p.y < .51 || p.y > H - .51)
                        return;
                    for (auto &o : rocks)
                        if (approach(o.r, v - o.v) < o.size2)
                            return;
                    us[i].v = v;
                    double value = evaluate();
                    if (value > best) {
                        best = value;
                        s.v = v;
                        s.speed = speed;
                        s.angle = angle;
                    }
                };
                test(0, 0);
                for (int speed : {3, 5, 7})
                    for (int a = pass * 10; a < 360; a += 20)
                        test(speed, a);
                int a0 = s.angle, v0 = s.speed;
                for (int v = max(1, v0 - 1); v <= min(7, v0 + 1); v++)
                    for (int off = -8; off <= 8; off += 4)
                        test(v, (a0 + 360 + off) % 360);
                us[i].v = s.v;
            }
    }
};

void coordinate() {
    if (escapeMode)
        return;
    vector<bool> seen(ships.size());
    for (int i : fleet) {
        if (seen[i] || ships[i].danger >= 20 || ships[i].colony >= 0)
            continue;
        if (Clock::now() - start > chrono::milliseconds(800))
            return;
        Skirmish g;
        g.blue.push_back(i);
        seen[i] = true;
        for (size_t a = 0; a < g.blue.size(); a++) {
            auto &s = ships[g.blue[a]];
            for (int j : foes) {
                auto &e = ships[j];
                if (seen[j] || dist(s.p, e.p) > (e.status ? 13 : 20))
                    continue;
                seen[j] = true;
                g.red.push_back(j);
                for (int l : ours)
                    if (!seen[l] && dist(e.p, ships[l].p) < (ships[l].status ? 13 : 20)) {
                        g.blue.push_back(l);
                        seen[l] = true;
                    }
            }
        }
        if (g.red.size() <= limit && g.blue.size() <= limit && !g.red.empty())
            g.optimize();
    }
}
} // namespace tactics
