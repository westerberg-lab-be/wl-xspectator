// Lays the thin tracks of the lamp's board. layout.py writes what stands on the board, this answers with tracks and vias.
// Two layers are searched (0 = front, 1 = back); the two in between are the ground planes, so a via on LG has arrived.
// A search over (cell, direction) with a price on bends and vias; where a way is shut by other thin tracks, it goes through
// them at a price and those are laid again. KiCad's own rule check judges the result, never this program's word.
//
// Input, one item a line, millimeters:
//   size W H step
//   group NET G              a net's group; gap G1 G2 mm: the least gap between two groups; default group 0
//   poly NET LAYERS KIND n x y ...   copper: LAYERS 1 front, 2 back, 3 both; KIND pad|smd|wide|zone; NET -1: nothing may come here
//   line NET LAYERS w x1 y1 x2 y2    a track laid by hand
//   hole x y d               a drilled hole
//   job NET w A B            join copper of the net: A, B = pad indices for a sense line, -1 -1 = all of the net's pads,
//                            A -2 = take pad A down to the planes
// Output: "seg NET w L x1 y1 x2 y2", "via NET x y", "fail job"
#include <algorithm>
#include <cmath>
#include <cstdint>
#include <cstdio>
#include <deque>
#include <iostream>
#include <map>
#include <queue>
#include <sstream>
#include <string>
#include <vector>
using namespace std;
struct P { double x, y; };
struct Shape { int net, layers; string kind; vector<P> v; double r; int job; int pad; };  // a polygon, or a line of 2 points with radius r
struct Job { int net; double w; int a, b; int fails = 0; bool done = false; };
struct Hole { double x, y, d; int job; };
static const double VIA = 0.6, DRILL = 0.3, EDGE = 1.0, SAFE = 0.006;
double W, H, S; int nx, ny, N;
vector<Shape> shapes; vector<Hole> holes; vector<Job> jobs; map<int, int> group_; map<pair<int, int>, double> gaps;
vector<int> padShape;

double segd(P p, P a, P b) {
  double dx = b.x - a.x, dy = b.y - a.y, l = dx * dx + dy * dy, t = l ? ((p.x - a.x) * dx + (p.y - a.y) * dy) / l : 0;
  t = max(0., min(1., t)); return hypot(p.x - a.x - t * dx, p.y - a.y - t * dy);
}
double dist(const Shape& s, P p) {
  if (s.v.size() == 1) return max(0., hypot(p.x - s.v[0].x, p.y - s.v[0].y) - s.r);
  if (s.v.size() == 2) return max(0., segd(p, s.v[0], s.v[1]) - s.r);
  bool in = false; double d = 1e9; size_t n = s.v.size();
  for (size_t i = 0, j = n - 1; i < n; j = i++) {
    P a = s.v[i], b = s.v[j];
    if ((a.y > p.y) != (b.y > p.y) && p.x < (b.x - a.x) * (p.y - a.y) / (b.y - a.y) + a.x) in = !in;
    d = min(d, segd(p, a, b));
  }
  return in ? 0 : d;
}
double gap(int a, int b) {
  int g = group_.count(a) ? group_[a] : 0, h = group_.count(b) ? group_[b] : 0;
  auto it = gaps.find({min(g, h), max(g, h)}); return it == gaps.end() ? 0.2 : it->second;
}
template <class F> void around(const Shape& s, double r, F f) {
  double x0 = 1e9, x1 = -1e9, y0 = 1e9, y1 = -1e9;
  for (P p : s.v) x0 = min(x0, p.x), x1 = max(x1, p.x), y0 = min(y0, p.y), y1 = max(y1, p.y);
  r += s.r; int i0 = max(0, (int)floor((x0 - r) / S)), i1 = min(nx - 1, (int)ceil((x1 + r) / S)), j0 = max(0, (int)floor((y0 - r) / S)), j1 = min(ny - 1, (int)ceil((y1 + r) / S));
  for (int j = j0; j <= j1; j++) for (int i = i0; i <= i1; i++) f(j * nx + i, dist(s, {i * S, j * S}));
}
vector<uint8_t> hard[2], hardVia, own[2]; vector<float> soft[2], softVia, hist[2];
vector<float> best; vector<int8_t> from;  // by layer, cell, direction
static const int DX[8] = {1, 1, 0, -1, -1, -1, 0, 1}, DY[8] = {0, 1, 1, 1, 0, -1, -1, -1};

struct Path { vector<array<int, 3>> pts; };  // layer, i, j

void maps(const Job& jb, int me) {
  for (int l = 0; l < 2; l++) { hard[l].assign(N, 0); own[l].assign(N, 0); soft[l].assign(N, 0); }
  hardVia.assign(N, 0); softVia.assign(N, 0);
  bool sense = jb.a >= 0 && jb.b >= 0;
  for (auto& s : shapes) {
    if (s.job == me) continue;
    bool same = s.net == jb.net, mine = same;
    if (sense && same) mine = s.pad == jb.a || s.pad == jb.b;  // a sense line touches its two pads and nothing else of its net
    if (mine) {
      if (s.kind == "smd") around(s, VIA / 2 + 0.1, [&](int c, double d) { if (d < VIA / 2 + 0.1) hardVia[c] = 1; });
      continue;
    }
    double g = (same ? 0.25 : s.net < 0 ? 0 : gap(jb.net, s.net)) + SAFE, rt = g + jb.w / 2, rv = g + VIA / 2;
    bool thin = s.job >= 0;
    around(s, max(rt, rv), [&](int c, double d) {
      if (d < rt) for (int l = 0; l < 2; l++) if (s.layers >> l & 1) { if (thin) soft[l][c] += 1; else hard[l][c] = 1; }
      if (d < rv) { if (thin) softVia[c] += 1; else hardVia[c] = 1; }
    });
  }
  for (auto& h : holes) {
    if (h.job == me) continue;
    double r = h.d / 2 + DRILL / 2 + 0.5 + SAFE; Shape s{-1, 3, "", {{h.x, h.y}}, 0, -1, -1};
    around(s, r, [&](int c, double d) { if (d < r) { if (h.job >= 0) softVia[c] += 1; else hardVia[c] = 1; } });
  }
  for (int j = 0; j < ny; j++) for (int i = 0; i < nx; i++) {
    double e = min(min(i * S, W - i * S), min(j * S, H - j * S));
    if (e < EDGE + jb.w / 2 + SAFE) hard[0][j * nx + i] = hard[1][j * nx + i] = 1;
    if (e < EDGE + VIA / 2 + SAFE) hardVia[j * nx + i] = 1;
  }
}

bool search(const Job& jb, const vector<int>& src, const vector<uint8_t>& goal, bool anyVia, P aim, double slack, bool through, Path& out, bool pathCostly) {
  typedef pair<float, int> Q; priority_queue<Q, vector<Q>, greater<Q>> q;
  size_t M = (size_t)2 * N * 8; best.assign(M, 1e18f); from.assign(M, -1);
  auto h = [&](int c) { if (anyVia) return 0.f; double dx = fabs(c % nx - aim.x / S), dy = fabs(c / nx - aim.y / S); double a = max(dx, dy) + 0.414 * min(dx, dy) - slack / S; return (float)max(0., a); };
  for (int s : src) for (int d = 0; d < 8; d++) { size_t k = (size_t)s * 8 + d; best[k] = 0; from[k] = 9; q.push({h(s % N), (int)k}); }
  const float viaCost = 3.0f / S * 0.6f, bend = 0.4f / S * 0.5f, thr = 12.0f;
  while (!q.empty()) {
    auto [f, k] = q.top(); q.pop(); int d = k % 8, lc = k / 8, l = lc / N, c = lc % N;
    if (f > best[k] + h(c) + 1e-3) continue;
    bool goalHere = anyVia ? (!hardVia[c] && (through || softVia[c] == 0)) : goal[lc];
    if (goalHere && from[k] != 9 || (goalHere && anyVia)) {
      Path p; int kk = k;
      while (true) {
        int ll = kk / 8 / N, cc = kk / 8 % N; p.pts.push_back({ll, cc % nx, cc / nx});
        int fr = from[kk]; if (fr == 9) break;
        if (fr >= 10) kk = ((1 - ll) * N + cc) * 8 + (fr - 10);
        else { int dd = kk % 8; int pc = cc - DX[dd] - DY[dd] * nx; kk = (ll * N + pc) * 8 + fr; }
      }
      reverse(p.pts.begin(), p.pts.end()); out = p; return true;
    }
    int i = c % nx, j = c / nx;
    for (int e = 0; e < 8; e++) {
      int turn = abs(e - d); turn = min(turn, 8 - turn); if (from[k] != 9 && turn > 2) continue;
      int a = i + DX[e], b = j + DY[e]; if (a < 0 || b < 0 || a >= nx || b >= ny) continue;
      int c2 = b * nx + a; if (hard[l][c2]) continue; if (soft[l][c2] > 0 && !through) continue;
      float step = (e & 1) ? 1.41421f : 1.f; bool good = l == 0 ? DY[e] == 0 : DX[e] == 0;
      float w = step * (good ? 1.f : (e & 1) ? 1.1f : 1.25f) + (from[k] == 9 ? 0 : turn * bend);
      if (through) w += soft[l][c2] * thr + (soft[l][c2] > 0 ? hist[l][c2] : 0);
      size_t k2 = ((size_t)l * N + c2) * 8 + e; float g = best[k] + w;
      if (g < best[k2] - 1e-4) { best[k2] = g; from[k2] = d; q.push({g + h(c2), (int)k2}); }
    }
    if (!hardVia[c] && (through || softVia[c] == 0) && !hard[1 - l][c] && (through || soft[1 - l][c] == 0)) {
      float g = best[k] + viaCost + (through ? softVia[c] * thr * 4 : 0);
      for (int e = 0; e < 8; e++) { size_t k2 = ((size_t)(1 - l) * N + c) * 8 + e; if (g < best[k2] - 1e-4) { best[k2] = g; from[k2] = 10 + d; q.push({g + h(c), (int)k2}); } }
    }
  }
  return false;
}

void lay(int me, const Path& p, bool viaAtEnd) {
  Job& jb = jobs[me]; auto at = [&](int k) { return P{p.pts[k][1] * S, p.pts[k][2] * S}; };
  auto via = [&](P c) { shapes.push_back({jb.net, 3, "via", {c}, VIA / 2, me, -1}); holes.push_back({c.x, c.y, DRILL, me}); };
  size_t s = 0;
  for (size_t k = 1; k <= p.pts.size(); k++) {
    bool end = k == p.pts.size(), layer = !end && p.pts[k][0] != p.pts[k - 1][0], turn = false;
    if (!end && !layer && k - 1 > s) turn = (p.pts[k][1] - p.pts[k - 1][1] != p.pts[k - 1][1] - p.pts[k - 2][1]) || (p.pts[k][2] - p.pts[k - 1][2] != p.pts[k - 1][2] - p.pts[k - 2][2]);
    if (end || layer || turn) { if (k - 1 > s) shapes.push_back({jb.net, 1 << p.pts[s][0], "thin", {at(s), at(k - 1)}, jb.w / 2, me, -1}); s = layer ? k : k - 1; }
    if (layer) via(at(k));
  }
  if (viaAtEnd) via(at(p.pts.size() - 1));
}

double shapeGap(const Shape& a, const Shape& b) {  // both are lines or points
  P a0 = a.v[0], a1 = a.v.back(), b0 = b.v[0], b1 = b.v.back();
  auto cr = [](P o, P p, P q) { return (p.x - o.x) * (q.y - o.y) - (p.y - o.y) * (q.x - o.x); };
  if (cr(a0, a1, b0) * cr(a0, a1, b1) < 0 && cr(b0, b1, a0) * cr(b0, b1, a1) < 0) return -1;
  return min(min(segd(a0, b0, b1), segd(a1, b0, b1)), min(segd(b0, a0, a1), segd(b1, a0, a1))) - a.r - b.r;
}
void rip(int j) {
  shapes.erase(remove_if(shapes.begin(), shapes.end(), [&](const Shape& s) { return s.job == j; }), shapes.end());
  holes.erase(remove_if(holes.begin(), holes.end(), [&](const Hole& h) { return h.job == j; }), holes.end());
  jobs[j].done = false;
}

// the net's copper as cells, in joined pieces; the pieces that hold a pad (or a zone or hand track) are the ones to join
vector<vector<int>> pieces(const Job& jb, int me) {
  bool sense = jb.a >= 0 && jb.b >= 0; vector<uint8_t> cu(2 * N, 0), both(N, 0);
  for (auto& s : shapes) {
    if (s.net != jb.net) continue; if (sense && s.pad != jb.a && s.pad != jb.b) continue;
    if (jb.b == -2 && s.pad != jb.a) continue;
    double in = s.kind == "zone" ? -0.4 : -0.05;
    around(s, 0, [&](int c, double d) {
      if (d > 0) return;
      if (s.v.size() > 2 && in < 0) { P p{(c % nx) * S, (c / nx) * S}; double e = 1e9; for (size_t i = 0, j = s.v.size() - 1; i < s.v.size(); j = i++) e = min(e, segd(p, s.v[i], s.v[j])); if (e < -in) return; }
      for (int l = 0; l < 2; l++) if (s.layers >> l & 1) cu[l * N + c] = 1;
      if (s.layers == 3) both[c] = 1;
    });
  }
  vector<vector<int>> out; vector<uint8_t> seen(2 * N, 0);
  for (int k = 0; k < 2 * N; k++) if (cu[k] && !seen[k]) {
    vector<int> g{k}; seen[k] = 1;
    for (size_t q = 0; q < g.size(); q++) {
      int l = g[q] / N, c = g[q] % N, i = c % nx, j = c / nx;
      for (int e = 0; e < 8; e++) { int a = i + DX[e], b = j + DY[e]; if (a < 0 || b < 0 || a >= nx || b >= ny) continue; int m = l * N + b * nx + a; if (cu[m] && !seen[m]) seen[m] = 1, g.push_back(m); }
      if (both[c]) { int m = (1 - l) * N + c; if (cu[m] && !seen[m]) seen[m] = 1, g.push_back(m); }
    }
    out.push_back(g);
  }
  return out;
}

bool run(int me, bool through) {
  Job& jb = jobs[me]; bool down = jb.b == -2;
  maps(jb, me);
  for (int guard = 0; guard < 60; guard++) {
    auto pc = pieces(jb, me);
    if (down) { if (pc.empty()) return false; } else if (pc.size() < 2) return true;
    size_t k = 0; if (!down) for (size_t i = 0; i < pc.size(); i++) if (pc[i].size() < pc[k].size()) k = i;  // the smallest piece looks for the others
    vector<int> src; for (int c : pc[k]) if (!hard[c / N][c % N] && (through || soft[c / N][c % N] == 0)) src.push_back(c);
    if (src.empty()) return false;
    vector<uint8_t> goal; P aim{0, 0}; double slack = 0;
    if (!down) {
      goal.assign(2 * N, 0); double x0 = 1e9, x1 = -1e9, y0 = 1e9, y1 = -1e9;
      for (size_t i = 0; i < pc.size(); i++) if (i != k) for (int c : pc[i]) { goal[c] = 1; int cc = c % N; double x = cc % nx * S, y = cc / nx * S; x0 = min(x0, x), x1 = max(x1, x), y0 = min(y0, y), y1 = max(y1, y); }
      aim = {(x0 + x1) / 2, (y0 + y1) / 2}; slack = 1.5 * max(x1 - x0, y1 - y0);
    }
    Path p; if (!search(jb, src, goal, down, aim, slack, through, p, false)) return false;
    size_t before = shapes.size(); lay(me, p, down);
    if (through) {
      vector<int> hit;
      for (size_t a = before; a < shapes.size(); a++) for (size_t b = 0; b < before; b++) {
        if (shapes[b].job < 0 || shapes[b].job == me || shapes[b].net == jb.net && !(shapes[a].kind == "via" && shapes[b].kind == "via") || !(shapes[a].layers & shapes[b].layers)) continue;
        double g = shapes[b].net == jb.net ? 0.2 + 2 * 0.0 : gap(jb.net, shapes[b].net); if (shapes[a].kind == "via" && shapes[b].kind == "via") g = max(g, 0.2);
        if (shapeGap(shapes[a], shapes[b]) < g) { hit.push_back(shapes[b].job); around(shapes[b], 0.3, [&](int c, double d) { if (d < 0.3) for (int l = 0; l < 2; l++) hist[l][c] += 6; }); }
      }
      sort(hit.begin(), hit.end()); hit.erase(unique(hit.begin(), hit.end()), hit.end());
      for (int j : hit) rip(j);
    }
    if (down || (jb.a >= 0 && jb.b >= 0)) return true;
    if (through) maps(jb, me);
  }
  return false;
}

int main() {
  string ln;
  while (getline(cin, ln)) {
    istringstream f(ln); string t; f >> t;
    if (t == "size") { f >> W >> H >> S; nx = (int)round(W / S) + 1; ny = (int)round(H / S) + 1; N = nx * ny; }
    else if (t == "group") { int n, g; f >> n >> g; group_[n] = g; }
    else if (t == "gap") { int a, b; double g; f >> a >> b >> g; gaps[{min(a, b), max(a, b)}] = g; }
    else if (t == "poly") { Shape s; int n; f >> s.net >> s.layers >> s.kind >> n; s.v.resize(n); for (auto& p : s.v) f >> p.x >> p.y; s.r = 0; s.job = -1; s.pad = -1; if (s.kind == "pad" || s.kind == "smd") { s.pad = padShape.size(); padShape.push_back(shapes.size()); } shapes.push_back(s); }
    else if (t == "line") { Shape s; double w; s.v.resize(2); f >> s.net >> s.layers >> w >> s.v[0].x >> s.v[0].y >> s.v[1].x >> s.v[1].y; s.r = w / 2; s.kind = "wide"; s.job = -1; s.pad = -1; shapes.push_back(s); }
    else if (t == "hole") { Hole h; f >> h.x >> h.y >> h.d; h.job = -1; holes.push_back(h); }
    else if (t == "job") { Job j; f >> j.net >> j.w >> j.a >> j.b; jobs.push_back(j); }
  }
  for (int l = 0; l < 2; l++) hist[l].assign(N, 0);
  deque<int> todo; for (size_t i = 0; i < jobs.size(); i++) todo.push_back(i);
  int passes = 0; vector<int> dead;
  while (!todo.empty() && passes++ < (int)jobs.size() * 25) {
    int j = todo.front(); todo.pop_front(); if (jobs[j].done) continue;
    rip(j);
    vector<uint8_t> was; for (auto& x : jobs) was.push_back(x.done);
    bool ok = run(j, false);
    if (!ok) { rip(j); ok = run(j, true); jobs[j].fails++; }
    if (!ok) { rip(j); dead.push_back(j); fprintf(stderr, "no way at all: job %d net %d a %d b %d\n", j, jobs[j].net, jobs[j].a, jobs[j].b); continue; }
    jobs[j].done = true;
    for (size_t i = 0; i < jobs.size(); i++) if (was[i] && !jobs[i].done && (int)i != j) todo.push_back(i);
  }
  int open = 0; for (size_t i = 0; i < jobs.size(); i++) if (!jobs[i].done) { open++; printf("fail %zu\n", i); }
  for (auto& s : shapes) if (s.job >= 0) {
    if (s.kind == "via") printf("via %d %.3f %.3f\n", s.net, s.v[0].x, s.v[0].y);
    else printf("seg %d %.3f %d %.3f %.3f %.3f %.3f\n", s.net, 2 * s.r, s.layers == 1 ? 0 : 1, s.v[0].x, s.v[0].y, s.v[1].x, s.v[1].y);
  }
  fprintf(stderr, "%zu jobs, %d open, %d passes\n", jobs.size(), open, passes);
  return open ? 1 : 0;
}
