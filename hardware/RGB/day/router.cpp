// LUMEN 2.0 (v5 · 4HDI-32) negotiated-congestion 4-layer 1+2+1 Type-II HDI router.
// Grid: 0.050 mm (W=680 -> ±17.0 mm, board Ø32.0 mm × 0.80 mm).
// Strict 3/3 mil (0.075/0.075 mm) 1+2+1 Type-II HDI rules (staggered, NO stacked vias):
//   - Track width/clearance: 0.075 mm / 0.075 mm (center-to-center >= 0.150 mm -> d^2 >= 9)
//   - Blind laser microvias F-In1 & In2-B: 0.10 mm drill / 0.22 mm pad (own-net via-in-pad OK!)
//   - Buried mechanical core vias In1-In2: 0.15 mm drill / 0.30 mm pad (under pads OK!)
//   - Through-hole mechanical vias F-B:    0.15 mm drill / 0.30 mm pad (EP thermals + GND stitches)
#include <algorithm>
#include <array>
#include <cmath>
#include <cstdint>
#include <cstdlib>
#include <iostream>
#include <map>
#include <queue>
#include <set>
#include <sstream>
#include <string>
#include <vector>
using namespace std;

constexpr int NL = 4;
constexpr int W = 680, M = W * W, C = W / 2, L = NL * M;
constexpr int VF = 4 * M, VB = 5 * M, VC = 6 * M, VT = 7 * M, S = 8 * M;
inline int X(int i) { return i % W - C; }
inline int Y(int i) { return (i % M) / W - C; }
inline int pt(int x, int y, int z) { return x + C + (y + C) * W + z * M; }

enum ViaKind : uint8_t { V_FIN1 = 0, V_IN2B = 1, V_CORE = 2, V_THRU = 3 };
inline int viaPlane(ViaKind k) {
    static const int p[4] = {VF, VB, VC, VT};
    return p[k];
}
inline int viaFirst(ViaKind k) {
    static const int f[4] = {0, 2, 1, 0};
    return f[k];
}
inline int viaEnd(ViaKind k) {
    static const int e[4] = {2, 4, 3, 4};
    return e[k];
}
inline ViaKind transitionKind(int z1, int z2) {
    if (z1 <= 1 && z2 <= 1) return V_FIN1;
    if (z1 >= 2 && z2 >= 2) return V_IN2B;
    if ((z1 == 1 && z2 == 2) || (z1 == 2 && z2 == 1)) return V_CORE;
    return V_THRU;
}

int owner[S], occ[S], hist[S], seen[L], dist1[L], prev1[L], goal[L], localVia[4][M];
int middle[L];
int polish = 0, serial = 0, stamp = 0, penalty = 0;
double presFac = 60.0;
int clockNet = -1, dataNet = -1, groundNet = -1;

struct ViaUse {
    int v;
    ViaKind kind;
};

struct Net {
    int id = 0;
    vector<int> pads, sites;
    vector<vector<int>> paths;
    vector<ViaUse> vias;
};
map<int, Net> nets;
vector<int> haloTT, haloTM, haloTP, haloMM, haloMP, haloPP;

inline bool cutsCorner(int a, int b, int net) {
    if (abs(b - a) < W - 1 || abs(b - a) > W + 1 || abs(b - a) == W) return false;
    int m = middle[min(a, b) - (abs(b - a) == W - 1)];
    return m && m != net;
}

inline bool viaAllowed(int v, ViaKind k, int netId) {
    int vo = owner[viaPlane(k) + v];
    if (vo != 0 && vo != netId) return false;
    for (int z = viaFirst(k); z < viaEnd(k); z++) {
        int o = owner[v + z * M];
        if (o != 0 && o != netId) return false;
    }
    return true;
}

void buildHalos() {
    for (int y = -9; y <= 9; y++)
        for (int x = -9; x <= 9; x++) {
            int d = x * x + y * y, off = x + W * y;
            if (d < 9) haloTT.push_back(off);   // track-track >= 3.00g (0.150 mm)
            if (d < 21) haloTM.push_back(off);  // track-micro >= 4.58g (0.229 mm >= 0.2225 mm)
            if (d < 29) haloTP.push_back(off);  // track-thru  >= 5.39g (0.269 mm >= 0.2625 mm)
            if (d < 36) haloMM.push_back(off);  // micro-micro >= 6.00g (0.300 mm)
            if (d < 46) haloMP.push_back(off);  // micro-core/thru >= 6.78g (0.339 mm >= 0.335 mm)
            if (d < 57) haloPP.push_back(off);  // core/thru-core/thru >= 7.55g (0.377 mm >= 0.375 mm)
        }
}

int layerIndex(const string &s) {
    if (s == "F.Cu") return 0;
    if (s == "In1.Cu") return 1;
    if (s == "In2.Cu") return 2;
    return 3;
}

void init() {
    buildHalos();
    for (int v = 0; v < M; v++) {
        int rx = X(v), ry = Y(v), r2 = rx * rx + ry * ry;
        if (r2 > 309 * 309) {
            owner[VF + v] = owner[VB + v] = owner[VC + v] = owner[VT + v] = -1; // vias <= 15.45 mm
        }
        for (int z = 0; z < NL; z++)
            if (r2 > 313 * 313) owner[v + z * M] = -1; // tracks <= 15.65 mm
    }

    string line;
    int thCount = 0;
    while (getline(cin, line)) {
        if (line.empty()) continue;
        istringstream iss(line);
        string tag;
        iss >> tag;
        if (tag == "NET") {
            int id;
            string name;
            iss >> id >> name;
            if (name == "SCK") clockNet = id;
            else if (name == "MOSI") dataNet = id;
            else if (name == "GND") groundNet = id;
        } else if (tag == "THVIA") {
            double x, y, sz, dr;
            string la, lb;
            int id;
            iss >> x >> y >> sz >> dr >> la >> lb >> id;
            ++thCount;
            // Use EXACT floating-point grid coordinates so half-grid EPs (-9.375 mm etc.) have zero rounding error!
            double fx = x * 20.0, fy = y * 20.0;
            int a = layerIndex(la), b = layerIndex(lb);
            bool isThr = (a == 0 && b == 3);
            double rT = (sz * 0.5 + 0.075 + 0.0375) * 20.0 + 0.25; // exact track-via center dist + small safety
            double rM = (sz * 0.5 + 0.11 + 0.075) * 20.0 + 0.25;   // exact micro-via center dist (hole check covered)
            double rMH = (dr * 0.5 + 0.05 + 0.20) * 20.0 + 0.25;   // hole-to-hole >= 0.20 mm
            double rP = (sz * 0.5 + 0.15 + 0.075) * 20.0 + 0.25;   // exact core/thru-via center dist
            double rPH = (dr * 0.5 + 0.075 + 0.20) * 20.0 + 0.25;  // hole-to-hole >= 0.20 mm
            double rMic = max(rM, rMH), rBig = max(rP, rPH);
            int span = (int)ceil(max(rT, max(rMic, rBig))) + 1;
            for (int j = (int)floor(fy - span); j <= (int)ceil(fy + span); j++) {
                for (int i = (int)floor(fx - span); i <= (int)ceil(fx + span); i++) {
                    if (i < -C + 1 || i >= C - 1 || j < -C + 1 || j >= C - 1) continue;
                    double d2 = (i - fx) * (i - fx) + (j - fy) * (j - fy);
                    int v = pt(i, j, 0);
                    if (d2 < rT * rT) {
                        for (int z = a; z <= b; z++) {
                            int idx = v + z * M;
                            if (!owner[idx] || owner[idx] == id) owner[idx] = id;
                            else owner[idx] = -1;
                        }
                    }
                    if (isThr) {
                        if (d2 < rMic * rMic) owner[VF + v] = owner[VB + v] = -1;
                        if (d2 < rBig * rBig) owner[VC + v] = owner[VT + v] = -1;
                    } else {
                        if (d2 < rMic * rMic) owner[VB + v] = -1;
                        if (d2 < rBig * rBig) owner[VC + v] = owner[VT + v] = -1;
                    }
                }
            }
            if (isThr && id == groundNet) {
                nets[id].id = id;
                nets[id].pads.push_back(pt((int)llround(fx), (int)llround(fy), 3));
            }
        } else if (tag == "PAD") {
            int n, z, pin;
            double x, y, w, h;
            string ref;
            iss >> n >> x >> y >> w >> h >> z >> ref >> pin;
            x *= 20.0;
            y *= 20.0;
            w *= 10.0;
            h *= 10.0;
            auto &net = nets[n];
            net.id = n;
            net.pads.push_back(pt((int)llround(x), (int)llround(y), z));
            for (int j = (int)floor(y - h - 6); j <= (int)ceil(y + h + 6); j++) {
                for (int i = (int)floor(x - w - 6); i <= (int)ceil(x + w + 6); i++) {
                    if (i < -C + 1 || i >= C - 1 || j < -C + 1 || j >= C - 1) continue;
                    const double dx = max(0.0, abs(i - x) - w), dy = max(0.0, abs(j - y) - h);
                    const double d2 = dx * dx + dy * dy;
                    const double mx = max(0.0, abs(i + 0.5 - x) - w), my = max(0.0, abs(j + 0.5 - y) - h);
                    if (mx * mx + my * my < 2.25 * 2.25) {
                        int &m = middle[pt(i, j, z)];
                        m = (!m || m == n) ? n : -1;
                    }
                    int v = pt(i, j, 0);
                    if (d2 < 2.25 * 2.25) {
                        int &ov = owner[pt(i, j, z)];
                        ov = (!ov || ov == n) ? n : -1;
                    }
                    // Blind laser microvia-in-pad (0.10/0.22 mm): allow own-net pad,
                    // block < 3.75g from other-net pads on the SAME side.
                    if (d2 < 3.75 * 3.75) {
                        if (z == 0) {
                            int &ov = owner[VF + v];
                            ov = (!ov || ov == n) ? n : -1;
                        } else if (z == 3) {
                            int &ov = owner[VB + v];
                            ov = (!ov || ov == n) ? n : -1;
                        }
                    }
                    // Through-via (0.15/0.30 mm): allow own-net only if clear of other-net pads on BOTH sides.
                    if (d2 < 4.55 * 4.55) {
                        int &ov = owner[VT + v];
                        ov = (!ov || ov == n) ? n : -1;
                    }
                    // Never touch VC (In1-In2 buried core via) in PAD!
                }
            }
        }
    }
    int cF = 0, cB = 0, cC = 0, cT = 0, cFp = 0, cBp = 0;
    for (int v = 0; v < M; v++) {
        if (owner[VF + v] == 0) cF++;
        else if (owner[VF + v] > 0) cFp++;
        if (owner[VB + v] == 0) cB++;
        else if (owner[VB + v] > 0) cBp++;
        if (owner[VC + v] == 0) cC++;
        if (owner[VT + v] == 0) cT++;
    }
    cerr << "Loaded " << nets.size() << " nets, " << thCount
         << " thvias | 4L 1+2+1 HDI vias: F-In1=" << cF << "(pad:" << cFp << ")"
         << " In2-B=" << cB << "(pad:" << cBp << ")"
         << " Core=" << cC << " Thru=" << cT << "\n";
}

void copper(const Net &n, int d) {
    for (int i : n.sites) {
        for (int k : haloTT) occ[i + k] += d;
        int v = i % M, z = i / M;
        if (z <= 1) for (int k : haloTM) occ[VF + v + k] += d;
        if (z >= 2) for (int k : haloTM) occ[VB + v + k] += d;
        if (z == 1 || z == 2) for (int k : haloTP) occ[VC + v + k] += d;
        for (int k : haloTP) occ[VT + v + k] += d;
    }
    for (const auto &vu : n.vias) {
        switch (vu.kind) {
            case V_FIN1:
                for (int k : haloTM) { occ[vu.v + k] += d; occ[vu.v + M + k] += d; }
                for (int k : haloMM) occ[VF + vu.v + k] += d;
                for (int k : haloMP) { occ[VC + vu.v + k] += d; occ[VT + vu.v + k] += d; }
                break;
            case V_IN2B:
                for (int k : haloTM) { occ[vu.v + 2 * M + k] += d; occ[vu.v + 3 * M + k] += d; }
                for (int k : haloMM) occ[VB + vu.v + k] += d;
                for (int k : haloMP) { occ[VC + vu.v + k] += d; occ[VT + vu.v + k] += d; }
                break;
            case V_CORE:
                for (int k : haloTP) { occ[vu.v + M + k] += d; occ[vu.v + 2 * M + k] += d; }
                for (int k : haloMP) { occ[VF + vu.v + k] += d; occ[VB + vu.v + k] += d; }
                for (int k : haloPP) { occ[VC + vu.v + k] += d; occ[VT + vu.v + k] += d; }
                break;
            case V_THRU:
                for (int k : haloTP)
                    for (int z = 0; z < NL; z++) occ[vu.v + z * M + k] += d;
                for (int k : haloMP) { occ[VF + vu.v + k] += d; occ[VB + vu.v + k] += d; }
                for (int k : haloPP) { occ[VC + vu.v + k] += d; occ[VT + vu.v + k] += d; }
                break;
        }
    }
}

inline int octile(int a, int b) {
    int x = abs(X(a) - X(b)), y = abs(Y(a) - Y(b));
    return 10 * max(x, y) + 4 * min(x, y);
}

struct State {
    int f, g, u;
    bool operator<(const State &b) const {
        if (f != b.f) return f > b.f;
        if (g != b.g) return g < b.g;
        return u > b.u;
    }
};

inline int congestion(int i) { return (occ[i] ? penalty : 0) + hist[i]; }
inline void add(Net &n, int p) {
    if (goal[p] != stamp) n.sites.push_back(p);
    goal[p] = stamp;
}

bool connect(Net &n, int a, int b) {
    if (goal[a] == stamp) return true;
    priority_queue<State> q;
    serial++;
    dist1[a] = 0;
    seen[a] = serial;
    prev1[a] = -1;
    q.push({0, 0, a});
    const bool spi = (n.id == clockNet || n.id == dataNet);
    while (!q.empty()) {
        const int g = q.top().g;
        int u = q.top().u;
        q.pop();
        if (g != dist1[u]) continue;
        if (goal[u] == stamp) {
            vector<int> path;
            while (u != -1) {
                path.push_back(u);
                add(n, u);
                int last = prev1[u];
                if (last != -1 && last / M != u / M) {
                    int v = u % M;
                    ViaKind vk = transitionKind(last / M, u / M);
                    n.vias.push_back({v, vk});
                    if (vk == V_FIN1) {
                        for (int k : haloMM) localVia[V_FIN1][v + k] = stamp;
                        for (int k : haloMP) {
                            localVia[V_CORE][v + k] = stamp;
                            localVia[V_THRU][v + k] = stamp;
                        }
                    } else if (vk == V_IN2B) {
                        for (int k : haloMM) localVia[V_IN2B][v + k] = stamp;
                        for (int k : haloMP) {
                            localVia[V_CORE][v + k] = stamp;
                            localVia[V_THRU][v + k] = stamp;
                        }
                    } else {
                        for (int k : haloMP) {
                            localVia[V_FIN1][v + k] = stamp;
                            localVia[V_IN2B][v + k] = stamp;
                        }
                        for (int k : haloPP) {
                            localVia[V_CORE][v + k] = stamp;
                            localVia[V_THRU][v + k] = stamp;
                        }
                    }
                    for (int z = viaFirst(vk); z < viaEnd(vk); z++) add(n, z * M + v);
                }
                u = last;
            }
            n.paths.push_back(std::move(path));
            return true;
        }
        const int uz = u / M;
        auto relax = [&](int t, int d) {
            if (owner[t] != 0 && owner[t] != n.id) return;
            if (polish && occ[t]) return;
            int tz = t / M;
            if ((polish || penalty < 1800) && tz == uz) {
                if (tz == 1) d += (abs(t - u) == W ? 3 : 0); // HV bias: In1 prefers horizontal
                if (tz == 2) d += (abs(t - u) == 1 ? 3 : 0); // HV bias: In2 prefers vertical
                if (spi && tz != 2) d += 6;
            } else if ((polish || penalty < 1800) && spi) {
                d += 350;
            }
            int ng = g + d + (polish ? 0 : congestion(t));
            if (seen[t] == serial && dist1[t] <= ng) return;
            prev1[t] = u;
            seen[t] = serial;
            dist1[t] = ng;
            int est = octile(t, b) + (tz != b / M ? 180 : 0);
            if (!polish) est = (est * 3) / 2; // 1.5x weighted A*
            else if (goal[t] == stamp) est = 0;
            q.push({ng + est, ng, t});
        };
        for (int k : {1, -1, W, -W, W + 1, W - 1, -W + 1, -W - 1}) {
            if (cutsCorner(u, u + k, n.id)) continue;
            int bend = (prev1[u] >= 0 && u - prev1[u] != k) ? 4 : 0;
            relax(u + k, (abs(k) == 1 || abs(k) == W ? 10 : 14) + bend);
        }
        int v = u % M;
        if (prev1[u] < 0 || prev1[u] / M == uz) {
            auto pathViaClear = [&](ViaKind vk) {
                int vx = X(v), vy = Y(v);
                for (int p = u, steps = 0; p != -1 && steps < 10; steps++) {
                    int last = prev1[p];
                    if (last != -1 && last / M != p / M) {
                        ViaKind pk = transitionKind(last / M, p / M);
                        bool conflict = true;
                        int req2 = 0;
                        if ((vk == V_FIN1 && pk == V_IN2B) || (vk == V_IN2B && pk == V_FIN1)) conflict = false;
                        else if (vk <= V_IN2B && pk <= V_IN2B) req2 = 36;
                        else if (vk <= V_IN2B || pk <= V_IN2B) req2 = 46;
                        else req2 = 57;
                        if (conflict) {
                            int dx = vx - X(p), dy = vy - Y(p);
                            if (dx * dx + dy * dy < req2) return false;
                        }
                    }
                    p = last;
                }
                return true;
            };
            for (int z = 0; z < NL; z++) {
                if (z == uz) continue;
                ViaKind vk = transitionKind(uz, z);
                if (localVia[vk][v] == stamp) continue;
                if (!viaAllowed(v, vk, n.id)) continue;
                if (!pathViaClear(vk)) continue;
                int vp = viaPlane(vk);
                if (polish && occ[vp + v]) continue;
                int base = (vk == V_FIN1 || vk == V_IN2B) ? 170 : (vk == V_CORE ? 210 : 420);
                int vcost = base + (polish ? 0 : congestion(vp + v));
                relax(v + z * M, vcost);
            }
        }
    }
    if (polish) return false;
    cerr << "Blocked net " << n.id << " at " << X(a) / 20.0 << " " << Y(a) / 20.0 << " layer " << a / M << endl;
    exit(2);
}

bool route(Net &n) {
    ++stamp;
    n.sites.clear();
    n.paths.clear();
    n.vias.clear();
    auto pads = n.pads;
    add(n, pads[0]);
    for (int i = 1; i < (int)pads.size(); i++) {
        int d = 1e8, idx = -1, b = -1;
        for (int j = i; j < (int)pads.size(); j++)
            for (int k = 0; k < i; k++) {
                int c = octile(pads[j], pads[k]) + (pads[j] / M != pads[k] / M ? 260 : 0);
                if (c < d) {
                    d = c;
                    idx = j;
                    b = pads[k];
                }
            }
        swap(pads[i], pads[idx]);
        if (!connect(n, pads[i], b)) return false;
    }
    return true;
}

int conflicts(Net &n, bool bump) {
    int count = 0;
    for (int i : n.sites) {
        if (occ[i] > 0) {
            ++count;
            if (bump) hist[i] += 25;
        }
    }
    for (const auto &vu : n.vias) {
        int vp = viaPlane(vu.kind);
        if (occ[vp + vu.v] > 0) {
            ++count;
            if (bump) hist[vp + vu.v] += 60;
        }
    }
    return count;
}

void emit() {
    static const char *layers[] = {"F.Cu", "In1.Cu", "In2.Cu", "B.Cu"};
    auto xy = [](int u) { cout << 100.0 + X(u) / 20.0 << " " << 100.0 + Y(u) / 20.0; };
    cout.precision(9);
    for (auto &[id, n] : nets) {
        set<pair<int, int>> emittedVias;
        for (const auto &vu : n.vias) {
            if (!emittedVias.insert({vu.v, (int)vu.kind}).second) continue;
            if (vu.kind == V_FIN1) {
                cout << "(via micro(at "; xy(vu.v);
                cout << ")(size 0.22)(drill 0.10)(layers \"F.Cu\" \"In1.Cu\")(net " << id << "))\n";
            } else if (vu.kind == V_IN2B) {
                cout << "(via micro(at "; xy(vu.v);
                cout << ")(size 0.22)(drill 0.10)(layers \"In2.Cu\" \"B.Cu\")(net " << id << "))\n";
            } else if (vu.kind == V_CORE) {
                cout << "(via blind(at "; xy(vu.v);
                cout << ")(size 0.30)(drill 0.15)(layers \"In1.Cu\" \"In2.Cu\")(net " << id << "))\n";
            } else {
                cout << "(via(at "; xy(vu.v);
                cout << ")(size 0.30)(drill 0.15)(layers \"F.Cu\" \"B.Cu\")(net " << id << "))\n";
            }
        }
        set<pair<int, int>> emitted;
        for (auto &path : n.paths) {
            int start = path[0];
            for (size_t i = 1; i < path.size(); i++) {
                int a = path[i - 1], b = path[i];
                if (a / M != b / M) {
                    start = b;
                    continue;
                }
                bool endRun = (i + 1 == path.size() || path[i + 1] / M != b / M || path[i + 1] - b != b - a);
                if (endRun) {
                    auto key = minmax(start, b);
                    if (emitted.insert(key).second) {
                        cout << "(segment(start ";
                        xy(start);
                        cout << ")(end ";
                        xy(b);
                        cout << ")(width 0.075)(layer \"" << layers[b / M] << "\")(net " << id << "))\n";
                    }
                    start = b;
                }
            }
        }
    }
}

bool tryPolish(vector<int> &ids, bool expand = false) {
    vector<int> bad;
    vector<pair<int, int>> hot;
    for (int i : ids) {
        auto &n = nets[i];
        copper(n, -1);
        if (conflicts(n, false)) {
            bad.push_back(i);
            for (int s : n.sites)
                if (occ[s] > 0) hot.push_back({X(s), Y(s)});
            for (const auto &vu : n.vias)
                if (occ[viaPlane(vu.kind) + vu.v] > 0) hot.push_back({X(vu.v), Y(vu.v)});
        }
        copper(n, 1);
    }
    if (bad.empty()) return true;
    if (expand && !hot.empty()) {
        set<int> grp(bad.begin(), bad.end());
        for (int i : ids) {
            if (grp.count(i)) continue;
            bool near = false;
            for (int s : nets[i].sites) {
                int sx = X(s), sy = Y(s);
                for (auto &[hx, hy] : hot)
                    if (abs(sx - hx) <= 14 && abs(sy - hy) <= 14) { near = true; break; }
                if (near) break;
            }
            if (!near) {
                for (const auto &vu : nets[i].vias) {
                    int sx = X(vu.v), sy = Y(vu.v);
                    for (auto &[hx, hy] : hot)
                        if (abs(sx - hx) <= 14 && abs(sy - hy) <= 14) { near = true; break; }
                    if (near) break;
                }
            }
            if (near) grp.insert(i);
            if ((int)grp.size() >= (int)bad.size() + 16) break;
        }
        bad.assign(grp.begin(), grp.end());
    }
    auto saved = nets;
    for (int attempt = 0; attempt < min(6, max(2, (int)bad.size())); attempt++) {
        vector<int> order = bad;
        if (attempt == 1) reverse(order.begin(), order.end());
        else if (attempt > 1) rotate(order.begin(), order.begin() + (attempt % order.size()), order.end());
        fill(occ, occ + S, 0);
        nets = saved;
        for (int i : ids) copper(nets[i], 1);
        for (int i : order) copper(nets[i], -1);
        polish = 1;
        bool ok = true;
        for (int i : order) {
            if (!route(nets[i])) { ok = false; break; }
            copper(nets[i], 1);
        }
        polish = 0;
        if (ok) return true;
    }
    fill(occ, occ + S, 0);
    nets = std::move(saved);
    for (int i : ids) copper(nets[i], 1);
    return false;
}

int main() {
    cout.precision(10);
    init();
    vector<int> ids;
    for (auto &[i, n] : nets)
        if (n.pads.size() > 1) ids.push_back(i);
    int bestTotal = 1e9, stuck = 0;
    for (int iter = 0; iter < 300; iter++) {
        penalty = (int)min(presFac, 4000.0);
        presFac *= 1.12;
        int total = 0, changed = 0, vias = 0;
        for (int i : ids) {
            auto &n = nets[i];
            copper(n, -1);
            if (iter == 0 || conflicts(n, false)) {
                route(n);
                changed++;
            }
            copper(n, 1);
        }
        vector<pair<int, int>> topC;
        for (int i : ids) {
            auto &n = nets[i];
            copper(n, -1);
            int c = conflicts(n, true);
            if (c) topC.push_back({c, i});
            total += c;
            vias += (int)n.vias.size();
            copper(n, 1);
        }
        sort(topC.rbegin(), topC.rend());
        if (total < bestTotal) { bestTotal = total; stuck = 0; }
        else stuck++;
        if (iter < 15 || iter % 5 == 0 || total <= 30) {
            cerr << iter << " p=" << penalty << " rerouted " << changed << " conflicts " << total << " vias " << vias;
            if ((iter % 10 == 0 || total <= 30) && !topC.empty()) {
                cerr << " top=[";
                for (int k = 0; k < min(5, (int)topC.size()); k++)
                    cerr << (k ? "," : "") << topC[k].second << ":" << topC[k].first;
                cerr << "]";
            }
            cerr << endl;
        }
        if (!total) {
            emit();
            return 0;
        }
        if (iter == 180) {
            static const char *ln[] = {"F.Cu", "In1.Cu", "In2.Cu", "B.Cu"};
            static const char *vn[] = {"V_FIN1", "V_IN2B", "V_CORE", "V_THRU"};
            cerr << "HOT CELLS @iter 180:\n";
            int printed = 0;
            for (int i : ids) {
                copper(nets[i], -1);
                for (int s : nets[i].sites) {
                    if (occ[s] > 0 && printed < 25) {
                        cerr << "  net=" << i << " track (" << X(s) / 20.0 << ", " << Y(s) / 20.0 << ") " << ln[s / M] << "\n";
                        printed++;
                    }
                }
                for (const auto &vu : nets[i].vias) {
                    if (occ[viaPlane(vu.kind) + vu.v] > 0 && printed < 25) {
                        cerr << "  net=" << i << " via (" << X(vu.v) / 20.0 << ", " << Y(vu.v) / 20.0 << ") " << vn[vu.kind] << "\n";
                        printed++;
                    }
                }
                copper(nets[i], 1);
            }
        }
        if ((total <= 12 || (total <= 25 && iter % 4 == 0)) && tryPolish(ids, false)) {
            cerr << "Converged via exact polish at iter " << iter << " (expand=0)\n";
            emit();
            return 0;
        }
        if (total <= 25 && stuck >= 2 && stuck % 2 == 0 && tryPolish(ids, true)) {
            cerr << "Converged via exact polish at iter " << iter << " (expand=1)\n";
            emit();
            return 0;
        }
        if (total <= 30 && stuck >= 3) {
            // Collect hot cells (tracks AND vias) from conflicting nets
            vector<pair<int, int>> hot;
            for (int i : ids) {
                copper(nets[i], -1);
                for (int s : nets[i].sites)
                    if (occ[s] > 0) hot.push_back({X(s), Y(s)});
                for (const auto &vu : nets[i].vias)
                    if (occ[viaPlane(vu.kind) + vu.v] > 0) hot.push_back({X(vu.v), Y(vu.v)});
                copper(nets[i], 1);
            }
            // Decay history by 50% within ±16 cells of hot cells across all 8 planes
            for (auto &[hx, hy] : hot) {
                int x1 = max(-C + 1, hx - 16), x2 = min(C - 2, hx + 16);
                int y1 = max(-C + 1, hy - 16), y2 = min(C - 2, hy + 16);
                for (int y = y1; y <= y2; y++) {
                    int row = (y + C) * W + C;
                    for (int x = x1; x <= x2; x++) {
                        int base = row + x;
                        for (int pl = 0; pl < 8; pl++)
                            hist[base + pl * M] /= 2;
                    }
                }
            }
            // Rip ALL nets touching ±16 cells around hot cells, rotate order, and re-route
            vector<int> grp;
            for (int i : ids) {
                bool near = false;
                for (int s : nets[i].sites) {
                    int sx = X(s), sy = Y(s);
                    for (auto &[hx, hy] : hot)
                        if (abs(sx - hx) <= 16 && abs(sy - hy) <= 16) { near = true; break; }
                    if (near) break;
                }
                if (!near) {
                    for (const auto &vu : nets[i].vias) {
                        int sx = X(vu.v), sy = Y(vu.v);
                        for (auto &[hx, hy] : hot)
                            if (abs(sx - hx) <= 16 && abs(sy - hy) <= 16) { near = true; break; }
                        if (near) break;
                    }
                }
                if (near) grp.push_back(i);
            }
            if (!grp.empty()) {
                cerr << "  [unlock iter=" << iter << " stuck=" << stuck << " grp=" << grp.size() << " hot=" << hot.size() << "]\n";
                for (int i : grp) copper(nets[i], -1);
                rotate(grp.begin(), grp.begin() + ((iter * 7) % grp.size()), grp.end());
                for (int i : grp) {
                    route(nets[i]);
                    copper(nets[i], 1);
                }
            }
            stuck = 0;
            bestTotal = total + 10;
        }
        if (iter >= 100 && iter % 40 == 0 && total > 40)
            for (int j = 0; j < S; j++) hist[j] = (hist[j] * 9) / 10;
        if (total <= 30)
            rotate(ids.begin(), ids.begin() + (17 % ids.size()), ids.end());
        else
            reverse(ids.begin(), ids.end());
    }
    cerr << "Did not converge in 300 iterations\n";
    return 1;
}
