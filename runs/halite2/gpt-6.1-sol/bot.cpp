#include <bits/stdc++.h>
using namespace std;
struct V {
  double x = 0, y = 0;
  V operator+(V b) const { return {x + b.x, y + b.y}; }
  V operator-(V b) const { return {x - b.x, y - b.y}; }
  V operator*(double k) const { return {x * k, y * k}; }
};
double dot(V a, V b) { return a.x * b.x + a.y * b.y; }
double norm(V a) { return sqrt(dot(a, a)); }
double dist(V a, V b) { return norm(a - b); }
V unit(V a) {
  double n = norm(a);
  return n > 1e-9 ? a * (1 / n) : V{1, 0};
}
double seg(V p, V a, V b) {
  V v = b - a;
  double t = dot(v, v) > 1e-12 ? clamp(dot(p - a, v) / dot(v, v), 0., 1.) : 0;
  return dist(p, a + v * t);
}
struct Ship {
  int id, owner, hp, status, planet;
  V p, v;
};
struct Planet {
  int id, hp, spots, owner, n;
  double r;
  V p;
};
int me, W, H, turn = 0, players, rushOwner = -1;
vector<Ship> s;
vector<Planet> ps;
vector<int> ours, enemies;
vector<V> motion;
vector<bool> done;
double cs[360], sn[360];
void parse(string line) {
  istringstream in(line);
  s.clear();
  ps.clear();
  ours.clear();
  enemies.clear();
  in >> players;
  for (int i = 0; i < players; i++) {
    int p, n;
    in >> p >> n;
    while (n--) {
      Ship a;
      int progress, cool;
      in >> a.id >> a.p.x >> a.p.y >> a.hp >> a.v.x >> a.v.y >> a.status >>
          a.planet >> progress >> cool;
      a.owner = p;
      s.push_back(a);
      if (p == me)
        ours.push_back(s.size() - 1);
      else
        enemies.push_back(s.size() - 1);
    }
  }
  int n;
  in >> n;
  while (n--) {
    Planet p;
    int prod, remaining, owned;
    in >> p.id >> p.p.x >> p.p.y >> p.hp >> p.r >> p.spots >> prod >>
        remaining >> owned >> p.owner >> p.n;
    if (!owned)
      p.owner = -1;
    for (int j = 0; j < p.n; j++) {
      int a;
      in >> a;
    }
    ps.push_back(p);
  }
  motion.assign(s.size(), {});
  done.assign(s.size(), false);
}
V waypoint(V a, V target) {
  double best = 1e9;
  int block = -1;
  for (int i = 0; i < (int)ps.size(); i++) {
    auto &p = ps[i];
    double r = p.r + 0.85;
    if (dist(target, p.p) < r)
      continue;
    if (seg(p.p, a, target) < r && dist(a, p.p) > p.r + .51) {
      double d = dist(a, p.p);
      if (d < best) {
        best = d;
        block = i;
      }
    }
  }
  if (block < 0)
    return target;
  auto &p = ps[block];
  V base = unit(p.p - a);
  double angle = asin(min(.999, (p.r + 1.1) / max(p.r + 1.11, best))) + .09;
  V left{base.x * cos(angle) - base.y * sin(angle),
         base.x * sin(angle) + base.y * cos(angle)};
  V right{base.x * cos(angle) + base.y * sin(angle),
          -base.x * sin(angle) + base.y * cos(angle)};
  double len =
      min(20., max(8., sqrt(max(0., best * best - (p.r + 1) * (p.r + 1)))));
  V l = a + left * len, r = a + right * len;
  double ls = dist(l, target), rs = dist(r, target);
  for (auto &q : ps)
    if (q.id != p.id) {
      if (seg(q.p, a, l) < q.r + 1)
        ls += 30;
      if (seg(q.p, a, r) < q.r + 1)
        rs += 30;
    }
  return ls < rs ? l : r;
}
struct Cmd {
  int speed = 0, angle = 0;
  V v;
};
Cmd navigate(int idx, V target, bool combat, bool retreat) {
  auto &a = s[idx];
  V way = waypoint(a.p, target);
  double heading = atan2(way.y - a.p.y, way.x - a.p.x) * 180 / M_PI;
  int base = ((int)round(heading) + 360) % 360;
  vector<int> near;
  for (int j = 0; j < (int)s.size(); j++)
    if (j != idx && dist(a.p, s[j].p) < 30)
      near.push_back(j);
  vector<int> np;
  for (int j = 0; j < (int)ps.size(); j++)
    if (dist(a.p, ps[j].p) < ps[j].r + 9)
      np.push_back(j);
  double best = -1e100;
  Cmd result;
  int step = (ours.size() > 180 ? 10 : 5);
  for (int speed : {7, 6, 5, 4, 3, 2, 1, 0}) {
    for (int off = 0; off < 360; off += step) {
      if (speed == 0 && off > 0)
        break;
      int angle = (base + off) % 360;
      V v{cs[angle] * speed, sn[angle] * speed}, end = a.p + v;
      if (end.x < .6 || end.x > W - .6 || end.y < .6 || end.y > H - .6)
        continue;
      bool clear = true;
      for (int k : np)
        if (seg(ps[k].p, a.p, end) < ps[k].r + .58) {
          clear = false;
          break;
        }
      if (!clear)
        continue;
      double danger = 0, damage = 0, cohesion = 0;
      for (int j : near) {
        auto &b = s[j];
        V bv = b.owner == me ? motion[j] : V{};
        if (seg({0, 0}, a.p - b.p, a.p - b.p + v - bv) < 1.07) {
          clear = false;
          break;
        }
        if (combat && b.owner != me) {
          double d = dist(end, b.p);
          if (b.status == 0) {
            if (d < 12)
              danger += max(0., (12 - d) / 7);
            if (d < 5)
              damage += 1.;
          } else if (d < 5)
            damage += 1.4;
        }
        if (combat && b.owner == me && b.status == 0) {
          double d = dist(end, b.p + motion[j]);
          if (d < 12)
            cohesion += max(0., (12 - d) / 12);
        }
      }
      if (!clear)
        continue;
      double score =
          -dist(end, way) - .015 * abs(remainder(angle - base, 360.));
      if (combat) {
        score += damage * (retreat ? 1 : 2.0);
        if (retreat)
          score -= danger * 5;
        else
          score -= max(0., danger - cohesion - 1) * 3.;
      }
      if (score > best) {
        best = score;
        result = {speed, angle, v};
      }
    }
  }
  return result;
}
string play() {
  bool rushing = turn < 30 && rushOwner >= 0;
  bool targetAlive = false;
  for (int j : enemies)
    if (s[j].owner == rushOwner)
      targetAlive = true;
  rushing = rushing && targetAlive;
  auto start = chrono::steady_clock::now();
  vector<int> reserved(ps.size(), 0);
  unordered_map<int, int> assigned;
  vector<double> enemyDist(ps.size(), 1e9), allyDist(ps.size(), 1e9);
  for (int p = 0; p < (int)ps.size(); p++) {
    for (int j : enemies)
      if (s[j].status == 0)
        enemyDist[p] = min(enemyDist[p], dist(s[j].p, ps[p].p) - ps[p].r);
    for (int j : ours)
      if (s[j].status == 0)
        allyDist[p] = min(allyDist[p], dist(s[j].p, ps[p].p) - ps[p].r);
  }
  vector<int> order;
  for (int i : ours)
    if (s[i].status == 0)
      order.push_back(i);
  sort(order.begin(), order.end(), [&](int a, int b) {
    auto nearE = [&](int i) {
      double d = 1e9;
      for (int j : enemies)
        d = min(d, dist(s[i].p, s[j].p));
      return d;
    };
    return nearE(a) < nearE(b);
  });
  stringstream out;
  for (int i : order) {
    auto &a = s[i];
    double nearest = 1e9;
    int e = -1;
    int localE = 0, localA = 0;
    V enemyCenter{};
    for (int j : enemies) {
      double d = dist(a.p, s[j].p);
      double val = d + (s[j].status == 0 ? 0 : -9) + assigned[s[j].id] * 3;
      if (val < nearest) {
        nearest = val;
        e = j;
      }
      if (s[j].status == 0 && d < 23) {
        localE++;
        enemyCenter = enemyCenter + s[j].p;
      }
    }
    for (int j : ours)
      if (s[j].status == 0 && dist(a.p, s[j].p) < 22)
        localA++;
    bool retreat = localE > localA + 0 && localE > 1 && a.hp > 64;
    bool fighting = localE > 0;
    V target = a.p;
    int chosen = -1;
    double best = 1e9;
    // Fill nearby safe production capacity. Protect ships from committing
    // during an attack.
    for (int p = 0; p < (int)ps.size(); p++) {
      auto &b = ps[p];
      if (rushing)
        continue;
      if (b.owner != -1 && b.owner != me)
        continue;
      if (b.n + reserved[p] >= b.spots)
        continue;
      double d = max(0., dist(a.p, b.p) - b.r - 3);
      if (enemyDist[p] < 22 && (enemyDist[p] < d + 12 || localE > 0))
        continue;
      double score =
          d + reserved[p] * 2 + (b.n == 0 ? 0 : 2) +
          (enemyDist[p] < 40 ? 12
                             : 0); // favor economic growth over long attacks
      if (score < best) {
        best = score;
        chosen = p;
      }
    }
    bool defend = false;
    double defenseScore = 1e9;
    int defenderTarget = -1;
    for (int j : enemies)
      if (s[j].status == 0) {
        double threat = 1e9;
        for (auto &p : ps)
          if (p.owner == me)
            threat = min(threat, dist(s[j].p, p.p) - p.r);
        double d = dist(a.p, s[j].p);
        if (threat < 30 && d < 65 && d + assigned[s[j].id] * 5 < defenseScore) {
          defenseScore = d + assigned[s[j].id] * 5;
          defenderTarget = j;
        }
      }
    if (defenderTarget >= 0 && (defenseScore < best + 18 || fighting)) {
      e = defenderTarget;
      defend = true;
    }
    if (rushing) {
      double rd = 1e9;
      for (int j : enemies)
        if (s[j].owner == rushOwner) {
          double d = dist(a.p, s[j].p) + (s[j].status == 0 ? 0 : -12) +
                     assigned[s[j].id] * 2;
          if (d < rd) {
            rd = d;
            e = j;
          }
        }
    }
    bool attack =
        e >= 0 && (chosen < 0 || nearest < best * .78 || fighting || defend);
    if (retreat && fighting) {
      V away = unit(a.p - enemyCenter * (1. / localE));
      target = a.p + away * 18; // regroup toward nearby friendly fighters
      V group{};
      int n = 0;
      for (int j : ours)
        if (j != i && s[j].status == 0 && dist(a.p, s[j].p) < 45) {
          group = group + s[j].p;
          n++;
        }
      if (n)
        target = target * .7 + (group * (1. / n)) * .3;
    } else if (attack) {
      auto &b = s[e];
      double gap = b.status == 0 ? 4.0 : 3.8;
      target = b.p + unit(a.p - b.p) * gap;
      assigned[b.id]++;
    } else if (chosen >= 0) {
      auto &b = ps[chosen];
      reserved[chosen]++;
      if (dist(a.p, b.p) <= b.r + 3.95) {
        out << "d " << a.id << " " << b.id << " ";
        done[i] = true;
        continue;
      }
      target = b.p + unit(a.p - b.p) * (b.r + 3.0);
    } else if (e >= 0)
      target = s[e].p;
    if (chrono::duration<double>(chrono::steady_clock::now() - start).count() >
        1.5) {
      done[i] = true;
      continue;
    }
    Cmd c = navigate(i, target, fighting || attack, retreat);
    motion[i] = c.v;
    done[i] = true;
    if (c.speed)
      out << "t " << a.id << " " << c.speed << " " << c.angle << " ";
  }
  turn++;
  return out.str();
}
int main() {
  ios::sync_with_stdio(false);
  cin.tie(nullptr);
  for (int i = 0; i < 360; i++) {
    cs[i] = cos(i * M_PI / 180);
    sn[i] = sin(i * M_PI / 180);
  }
  string line;
  if (!(cin >> me >> W >> H))
    return 0;
  getline(cin, line);
  if (!getline(cin, line))
    return 0;
  parse(line);
  double initialEnemy = 1e9;
  for (int i : ours)
    for (int j : enemies)
      if (dist(s[i].p, s[j].p) < initialEnemy) {
        initialEnemy = dist(s[i].p, s[j].p);
        rushOwner = s[j].owner;
      }
  if (players != 2 || initialEnemy > 100)
    rushOwner = -1;
  cout << "Asterion" << endl;
  while (getline(cin, line)) {
    if (line.empty())
      break;
    parse(line);
    cout << play() << endl;
  }
  return 0;
}
