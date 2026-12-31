"""近景渲染：直接用客户端 jar 里的官方方块模型与材质，对一小块场景做路径追踪(path tracing)。

python closeup.py build/cottage/scene.json <client.jar> <输出目录> --views front,window --size 960x540 --spp 32
方块取自服务端回读的 scene.json；陶罐、旗帜在 jar 里没有方块模型，用近似的盒子代替。
"""
import argparse, io, json, math, zipfile
from pathlib import Path
import numpy as np
from numba import njit, prange
from PIL import Image

NX, NY, NZ = 48, 26, 48; OX, OY, OZ = 24, 2, 24
FACE = {"down": ((0, 0, 1), (0, 0, 0), (1, 0, 0), (1, 0, 1)), "up": ((0, 1, 0), (0, 1, 1), (1, 1, 1), (1, 1, 0)), "north": ((1, 1, 0), (1, 0, 0), (0, 0, 0), (0, 1, 0)),
        "south": ((0, 1, 1), (0, 0, 1), (1, 0, 1), (1, 1, 1)), "west": ((0, 1, 0), (0, 0, 0), (0, 0, 1), (0, 1, 1)), "east": ((1, 1, 1), (1, 0, 1), (1, 0, 0), (1, 1, 0))}
UV = {"down": lambda a, b: (a[0], 16 - b[2], b[0], 16 - a[2]), "up": lambda a, b: (a[0], a[2], b[0], b[2]), "north": lambda a, b: (16 - b[0], 16 - b[1], 16 - a[0], 16 - a[1]),
      "south": lambda a, b: (a[0], 16 - b[1], b[0], 16 - a[1]), "west": lambda a, b: (a[2], 16 - b[1], b[2], 16 - a[1]), "east": lambda a, b: (16 - b[2], 16 - b[1], 16 - a[2], 16 - a[1])}
#        颜色, 光源强度, 自发光倍率, 光源在格内的位置
LAMP = {"lantern": ((1, .56, .22), 7., 5., (.5, .28, .5)), "red_candle": ((1, .55, .2), 4.5, 3., (.5, .55, .5)), "campfire": ((1, .45, .15), 5., 3., (.5, .5, .5)), "furnace": ((1, .42, .12), 6., 3., None)}
TINT = {"water_cauldron": (.25, .46, .9), "leaf_litter": (.48, .33, .16)}


class Pack:
    def __init__(self, jar):
        self.z = zipfile.ZipFile(jar); self.names = set(self.z.namelist()); self.tex = []; self.id = {}; self.cache = {}

    def json(self, p): return json.loads(self.z.read(f"assets/minecraft/{p}.json"))

    def texture(self, name, tint=None, over=None):
        k = (name, tint, over)
        if k not in self.id:
            im = np.asarray(Image.open(io.BytesIO(self.z.read(f"assets/minecraft/textures/{name}.png"))).convert("RGBA"), np.float32)[:16, :16].copy()/255
            im[..., :3] **= 2.2
            if tint: im[..., :3] *= tint
            if over: o = np.asarray(Image.open(io.BytesIO(self.z.read(f"assets/minecraft/textures/{over}.png"))).convert("RGBA"), np.float32)[:16, :16]/255; m = o[..., 3:] > .5; im = np.where(m, np.concatenate([o[..., :3]**2.2, o[..., 3:]], 2), im)
            self.id[k] = len(self.tex); self.tex.append(im)
        return self.id[k]

    def model(self, name):
        name = name.split(":")[-1]
        if name not in self.cache:
            m = self.json(f"models/{name}"); t, e = {}, None
            if "parent" in m and not m["parent"].split(":")[-1].startswith("builtin"): t, e = self.model(m["parent"])
            t = {**t, **{k: (v["sprite"] if isinstance(v, dict) else v) for k, v in m.get("textures", {}).items()}}
            self.cache[name] = (t, m.get("elements", e))
        return self.cache[name]

    def quads(self, state, pr):
        """一个方块状态 -> 若干带贴图的矩形。"""
        if state == "decorated_pot": return self.boxes([((1, 0, 1), (15, 13, 15)), ((5, 13, 5), (11, 16, 11))], "block/terracotta")
        if state.endswith("wall_banner"): f = {"south": ((1, -14, 0), (15, 14, 1.2))}[pr["facing"]]; return self.boxes([f], "block/red_wool")
        bs = self.json(f"blockstates/{state}"); out = []
        ok = lambda c: all(str(pr.get(k, "")) in str(v).split("|") for k, v in c.items())
        def when(w): return any(map(when, w["OR"])) if "OR" in w else all(map(when, w["AND"])) if "AND" in w else ok(w)
        if "variants" in bs: use = [next(v for k, v in bs["variants"].items() if ok(dict(p.split("=") for p in k.split(",") if p)))]
        else: use = [p["apply"] for p in bs["multipart"] if "when" not in p or when(p["when"])]
        for v in use: v = v[0] if isinstance(v, list) else v; out += self.bake(*self.model(v["model"]), v.get("x", 0), v.get("y", 0), TINT.get(state))
        return out

    def boxes(self, bx, tex): return self.bake({"t": tex}, [{"from": a, "to": b, "faces": {f: {"texture": "#t"} for f in FACE}} for a, b in bx], 0, 0, None)

    def bake(self, tx, elements, rx, ry, tint):
        out = []
        for e in elements or []:
            a, b = np.array(e["from"], float), np.array(e["to"], float)
            for f, d in e["faces"].items():
                t = d["texture"]
                while t.startswith("#"): t = tx[t[1:]]
                t = self.texture(t.split(":")[-1], tint if "tintindex" in d else None); u = d.get("uv") or UV[f](a, b)
                P = [np.where(np.array(c), b, a)/16 for c in FACE[f]]; q = [(u[0], u[1]), (u[0], u[3]), (u[2], u[3]), (u[2], u[1])]; r = d.get("rotation", 0)//90; q = [np.array(q[(i + r) % 4], float) for i in range(4)]
                if "rotation" in e and "axis" in e["rotation"]:
                    ro = e["rotation"]; o = np.array(ro["origin"], float)/16; k = "xyz".index(ro["axis"]); th = math.radians(ro["angle"]); i, j = (k + 1) % 3, (k + 2) % 3; c, s = math.cos(th), math.sin(th); sc = 1/c if ro.get("rescale") else 1
                    for n, p in enumerate(P): p = p - o; g = p.copy(); g[i], g[j] = (c*p[i] - s*p[j])*sc, (s*p[i] + c*p[j])*sc; P[n] = g + o
                for n, p in enumerate(P):
                    p = p - .5
                    for _ in range(rx//90): p = np.array([p[0], p[2], -p[1]])
                    for _ in range(ry//90): p = np.array([-p[2], p[1], p[0]])
                    P[n] = p + .5
                out.append((P[0], P[3] - P[0], P[1] - P[0], q[0]/16, (q[3] - q[0])/16, (q[1] - q[0])/16, t))
        return out

    def item(self, name, x, y, z, yaw, flat, s, comp):
        """平放或竖着的小物件：一片带透明的贴图，正反各一面。"""
        if name.startswith("leather_boots"): t = self.texture("item/leather_boots", (.45, .012, .02) if comp == "red" else (.35, .13, .05), "item/leather_boots_overlay")
        else: n = {"clock": "clock_00"}.get(name, name); t = self.texture(f"item/{n}" if f"assets/minecraft/textures/item/{n}.png" in self.names else f"block/{n}")
        c, n = math.cos(math.radians(yaw)), math.sin(math.radians(yaw)); R = np.array([c, 0, n]); U = np.array([n, 0, -c]) if flat else np.array([0, 1., 0]); N = np.cross(R, U)
        o = np.array([x, y, z]); return [(o - R*s/2 + U*s/2 + N*k*s/32, R*s, -U*s, np.zeros(2), np.array([1., 0]), np.array([0, 1.]), t) for k in (-1, 1)]


def scene(path, jar, cut=None):
    P = Pack(jar); D = json.loads(Path(path).read_text()); G = np.zeros((NX, NY, NZ), np.int32); Q = []; span = [(0, 0, 0)]; ids = {}; lamps = []; full = np.zeros((NX, NY, NZ), bool); st = {}
    for x, y, z, n, pr in D["blocks"]:
        if not (0 <= x + OX < NX and 0 <= y + OY < NY and 0 <= z + OZ < NZ) or (cut and cut(x, y, z)): continue
        st[x, y, z] = (n, tuple(sorted(pr.items())))
    extra = {}
    for it in D["items"]:
        for q in P.item(*it):                                   # 跨格的小物件登记到它碰到的每一格
            c = np.array([q[0], q[0] + q[1], q[0] + q[2], q[0] + q[1] + q[2]]); lo, hi = np.floor(c.min(0) - 1e-6).astype(int), np.floor(c.max(0) + 1e-6).astype(int)
            for i in range(lo[0], hi[0] + 1):
                for j in range(lo[1], hi[1] + 1):
                    for k in range(lo[2], hi[2] + 1): extra.setdefault((i, j, k), []).append((q[0] - (i, j, k), *q[1:]))
    for (x, y, z), (n, pr) in list(st.items()):
        if n.endswith("wall_banner"): extra.setdefault((x, y - 1, z), []).extend((q[0] + (0, 1, 0), *q[1:]) for q in P.quads(n, dict(pr)))      # 旗帜垂到下一格
    for c in {*st, *extra}:
        s = st.get(c, ("", ())); k = (s, c if c in extra else None)
        if k not in ids:
            qs = (P.quads(s[0], dict(s[1])) if s[0] else []) + extra.get(c, []); lit = dict(s[1]).get("lit") != "false" and s[0] in LAMP; a = len(Q)
            Q += [(*q, LAMP[s[0]][2] if lit and (s[0] != "furnace" or "front" in str([z for z, i in P.id.items() if i == q[6]])) else 0.) for q in qs]; ids[k] = len(span); span.append((a, len(Q), 0))
        i = (c[0] + OX, c[1] + OY, c[2] + OZ)
        if not all(0 <= v < m for v, m in zip(i, G.shape)): continue
        G[i] = ids[k]; pr = dict(s[1])
        if s[0] in LAMP and pr.get("lit") != "false":
            col, pw, _, off = LAMP[s[0]]
            if off is None: d = {"east": (1.12, .35, .5), "west": (-.12, .35, .5), "south": (.5, .35, 1.12), "north": (.5, .35, -.12)}[pr["facing"]]; off = d
            lamps.append([i[0] + off[0], i[1] + off[1], i[2] + off[2], *(np.array(col)*pw)])
    f = lambda k: np.array([q[k] for q in Q], np.float64); return G, np.array([s[:2] for s in span], np.int32), f(0), f(1), f(2), f(3), f(4), f(5), np.array([q[6] for q in Q], np.int32), f(7), np.array(P.tex, np.float32), np.array(lamps, np.float64)


@njit(fastmath=True, cache=True)
def cast(o0, o1, o2, d0, d1, d2, far, S, sc0, sc1, sc2, out):
    """沿格子前进求最近交点。out: t, 矩形号, 颜色rgb, 透明度。sc: 忽略哪一格（灯自己的外壳）。"""
    G, sp, P, EU, EV, U0, DU, DV, TX, EM, T, _ = S
    d0 = d0 if abs(d0) > 1e-9 else 1e-9; d1 = d1 if abs(d1) > 1e-9 else 1e-9; d2 = d2 if abs(d2) > 1e-9 else 1e-9
    t = 0.; a, b = -1e18, 1e18                                    # 先走到场景盒子里
    for o, d, n in ((o0, d0, NX), (o1, d1, NY), (o2, d2, NZ)):
        u, v = -o/d, (n - o)/d
        if u > v: u, v = v, u
        a = max(a, u); b = min(b, v)
    if b <= max(a, 0.): return False
    t = max(a, 0.) + 1e-7; x = min(NX - 1, max(0, int(math.floor(o0 + d0*t)))); y = min(NY - 1, max(0, int(math.floor(o1 + d1*t)))); z = min(NZ - 1, max(0, int(math.floor(o2 + d2*t))))
    sx = 1 if d0 > 0 else -1; sy = 1 if d1 > 0 else -1; sz = 1 if d2 > 0 else -1
    tx = ((x + (sx > 0)) - o0)/d0; ty = ((y + (sy > 0)) - o1)/d1; tz = ((z + (sz > 0)) - o2)/d2
    while t < far:
        te = min(tx, ty, tz); g = G[x, y, z]
        if g and not (x == sc0 and y == sc1 and z == sc2):
            best = min(te + 1e-5, far); hit = -1; r0 = o0 - x; r1 = o1 - y; r2 = o2 - z
            for i in range(sp[g, 0], sp[g, 1]):
                n0 = EU[i, 1]*EV[i, 2] - EU[i, 2]*EV[i, 1]; n1 = EU[i, 2]*EV[i, 0] - EU[i, 0]*EV[i, 2]; n2 = EU[i, 0]*EV[i, 1] - EU[i, 1]*EV[i, 0]
                dn = d0*n0 + d1*n1 + d2*n2
                if abs(dn) < 1e-12: continue
                h = ((P[i, 0] - r0)*n0 + (P[i, 1] - r1)*n1 + (P[i, 2] - r2)*n2)/dn
                if h <= 2e-4 or h >= best or h < t - 1e-4: continue
                q0 = r0 + d0*h - P[i, 0]; q1 = r1 + d1*h - P[i, 1]; q2 = r2 + d2*h - P[i, 2]
                u = (q0*EU[i, 0] + q1*EU[i, 1] + q2*EU[i, 2])/(EU[i, 0]**2 + EU[i, 1]**2 + EU[i, 2]**2 + 1e-12); v = (q0*EV[i, 0] + q1*EV[i, 1] + q2*EV[i, 2])/(EV[i, 0]**2 + EV[i, 1]**2 + EV[i, 2]**2 + 1e-12)
                if u < 0 or u > 1 or v < 0 or v > 1: continue
                c = int((U0[i, 0] + DU[i, 0]*u + DV[i, 0]*v)*16*.99999) & 15; r = int((U0[i, 1] + DU[i, 1]*u + DV[i, 1]*v)*16*.99999) & 15; k = TX[i]
                if T[k, r, c, 3] < .1: continue
                best = h; hit = i; out[2] = T[k, r, c, 0]; out[3] = T[k, r, c, 1]; out[4] = T[k, r, c, 2]; out[5] = T[k, r, c, 3]
            if hit >= 0: out[0] = best; out[1] = hit; return True
        if te == tx: x += sx; t = tx; tx += sx/d0
        elif te == ty: y += sy; t = ty; ty += sy/d1
        else: z += sz; t = tz; tz += sz/d2
        if x < 0 or y < 0 or z < 0 or x >= NX or y >= NY or z >= NZ: return False
    return False


@njit(fastmath=True, cache=True)
def sky(d0, d1, d2, first, c):
    """没有月亮的雪夜：地平线微亮，头顶深蓝。场景外是一望无际的雪。"""
    if d1 < 0: g = min(1., -d1*3); c[0], c[1], c[2] = .030 - .012*g, .040 - .014*g, .078 - .02*g; return
    g = (1 - d1)**4; c[0], c[1], c[2] = .012 + .022*g, .019 + .024*g, .050 + .034*g
    if first and d1 > .04:
        a = math.floor(math.atan2(d2, d0)*150); b = math.floor(d1*190); h = math.sin(a*127.1 + b*311.7)*43758.5453; h -= math.floor(h)
        if h > .9968: k = .35*(h - .9968)/.0032; c[0] += k; c[1] += k; c[2] += k


@njit(parallel=True, fastmath=True, cache=True)
def render(S, E, F, Rr, Up, W, H, fov, spp):
    Pq, EU, EV, EM, L = S[2], S[3], S[4], S[9], S[11]; I = np.zeros((H, W, 3)); A = np.zeros((H, W, 3)); N = np.zeros((H, W, 3)); Z = np.zeros((H, W)); Em = np.zeros((H, W, 3)); Gl = np.zeros((H, W)); k = math.tan(fov/2); nl = len(L)
    for j in prange(H):
        out = np.zeros(6); sh = np.zeros(6); c = np.zeros(3); th = np.zeros(3); wl = np.zeros(nl); np.random.seed(j*7919 + 13)
        for i in range(W):
            for s in range(spp):
                u = ((i + np.random.random())/W*2 - 1)*k*W/H; v = (1 - (j + np.random.random())/H*2)*k
                d0 = F[0] + Rr[0]*u + Up[0]*v; d1 = F[1] + Rr[1]*u + Up[1]*v; d2 = F[2] + Rr[2]*u + Up[2]*v; q = 1/math.sqrt(d0*d0 + d1*d1 + d2*d2); d0 *= q; d1 *= q; d2 *= q
                o0, o1, o2 = E[0], E[1], E[2]; th[:] = 1.; bounce = 0; seen = False; a0 = a1 = a2 = 1.; r0 = r1 = r2 = 0.
                for step in range(10):
                    if not cast(o0, o1, o2, d0, d1, d2, 1e9, S, -1, -1, -1, out):
                        sky(d0, d1, d2, not seen, c)
                        if not seen: Em[j, i, 0] += c[0]*th[0]; Em[j, i, 1] += c[1]*th[1]; Em[j, i, 2] += c[2]*th[2]; Z[j, i] += 1e3
                        else: r0 += th[0]*c[0]; r1 += th[1]*c[1]; r2 += th[2]*c[2]
                        break
                    h = out[0]; m = int(out[1]); p0 = o0 + d0*h; p1 = o1 + d1*h; p2 = o2 + d2*h; al_ = out[5]
                    if al_ < .95 and np.random.random() > al_:          # 玻璃：大多直接穿过去，染一点色
                        if not seen: Gl[j, i] += 1.
                        for q_ in range(3): th[q_] *= 1 - al_ + al_*out[2 + q_]
                        o0 = p0 + d0*3e-4; o1 = p1 + d1*3e-4; o2 = p2 + d2*3e-4; continue
                    n0 = EU[m, 1]*EV[m, 2] - EU[m, 2]*EV[m, 1]; n1 = EU[m, 2]*EV[m, 0] - EU[m, 0]*EV[m, 2]; n2 = EU[m, 0]*EV[m, 1] - EU[m, 1]*EV[m, 0]; q = 1/math.sqrt(n0*n0 + n1*n1 + n2*n2)
                    if n0*d0 + n1*d1 + n2*d2 > 0: q = -q
                    n0 *= q; n1 *= q; n2 *= q
                    if al_ < .95 and np.random.random() < .6: n0 = -n0; n1 = -n1; n2 = -n2      # 窗纸会透光
                    if not seen:
                        seen = True; a0, a1, a2 = out[2]*th[0] + .02, out[3]*th[1] + .02, out[4]*th[2] + .02; A[j, i, 0] += a0; A[j, i, 1] += a1; A[j, i, 2] += a2; N[j, i, 0] += n0; N[j, i, 1] += n1; N[j, i, 2] += n2; Z[j, i] += h
                        e = EM[m]
                        if e > 0:
                            for q_ in range(3): Em[j, i, q_] += e*out[2 + q_]**1.6*th[q_]
                    for q_ in range(3): th[q_] *= out[2 + q_]
                    o0 = p0 + n0*6e-4; o1 = p1 + n1*6e-4; o2 = p2 + n2*6e-4; tot = 0.          # 按贡献挑一盏灯
                    for l in range(nl):
                        x0 = L[l, 0] - o0; x1 = L[l, 1] - o1; x2 = L[l, 2] - o2; dd = x0*x0 + x1*x1 + x2*x2; cs = max(0., (x0*n0 + x1*n1 + x2*n2)/math.sqrt(dd)); wl[l] = (cs + .02)*L[l, 3]/(dd + .15); tot += wl[l]
                    r = np.random.random()*tot; l = 0
                    while l < nl - 1 and r > wl[l]: r -= wl[l]; l += 1
                    x0 = L[l, 0] + (np.random.random() - .5)*.3 - o0; x1 = L[l, 1] + (np.random.random() - .5)*.3 - o1; x2 = L[l, 2] + (np.random.random() - .5)*.3 - o2; dd = x0*x0 + x1*x1 + x2*x2; di = math.sqrt(dd); cs = (x0*n0 + x1*n1 + x2*n2)/di
                    if cs > 0:
                        t0 = t1 = t2 = 1.; g0, g1, g2 = o0, o1, o2; left = di; ok = True
                        for _ in range(6):
                            if not cast(g0, g1, g2, x0/di, x1/di, x2/di, left - 1e-3, S, int(L[l, 0]), int(L[l, 1]), int(L[l, 2]), sh): break
                            if sh[5] >= .95: ok = False; break
                            t0 *= 1 - sh[5] + sh[5]*sh[2]*.7; t1 *= 1 - sh[5] + sh[5]*sh[3]*.7; t2 *= 1 - sh[5] + sh[5]*sh[4]*.7; g = sh[0] + 3e-4; g0 += x0/di*g; g1 += x1/di*g; g2 += x2/di*g; left -= g
                            if left <= 0: break
                        if ok: w = min(cs/(dd + .15)/(wl[l]/tot)/math.pi, 40.); r0 += th[0]*L[l, 3]*w*t0; r1 += th[1]*L[l, 4]*w*t1; r2 += th[2]*L[l, 5]*w*t2
                    bounce += 1
                    if bounce >= 4: break
                    y = np.random.random()*2 - 1; ph = np.random.random()*2*math.pi; q = math.sqrt(1 - y*y); d0 = n0 + q*math.cos(ph)*.999; d1 = n1 + y*.999; d2 = n2 + q*math.sin(ph)*.999; q = 1/math.sqrt(d0*d0 + d1*d1 + d2*d2 + 1e-12); d0 *= q; d1 *= q; d2 *= q
                if seen: I[j, i, 0] += min(r0/a0, 30.); I[j, i, 1] += min(r1/a1, 30.); I[j, i, 2] += min(r2/a2, 30.)
    return I/spp, A/spp, N/spp, Z/spp, Em/spp, Gl/spp


@njit(parallel=True, fastmath=True, cache=True)
def smooth(I, A, N, Z, step, sig):
    """保边滤波：只在同一平面、同样材质明暗的邻居之间抹噪点。"""
    H, W, _ = I.shape; O = np.zeros_like(I)
    for j in prange(H):
        for i in range(W):
            s0 = s1 = s2 = w = 0.; lm = I[j, i, 0] + I[j, i, 1] + I[j, i, 2]
            for b in range(-2, 3):
                for a in range(-2, 3):
                    y, x = j + b*step, i + a*step
                    if y < 0 or x < 0 or y >= H or x >= W: continue
                    dn = N[j, i, 0]*N[y, x, 0] + N[j, i, 1]*N[y, x, 1] + N[j, i, 2]*N[y, x, 2]; dz = abs(Z[j, i] - Z[y, x])/(Z[j, i]*.012*step*max(abs(a), abs(b), 1) + 1e-3); dl = abs(lm - I[y, x, 0] - I[y, x, 1] - I[y, x, 2])/(sig*(lm + .05))
                    k = max(dn, 0.)**24*math.exp(-dz - dl - (a*a + b*b)/4.); s0 += k*I[y, x, 0]; s1 += k*I[y, x, 1]; s2 += k*I[y, x, 2]; w += k
            if w > 1e-6: O[j, i, 0] = s0/w; O[j, i, 1] = s1/w; O[j, i, 2] = s2/w
            else: O[j, i, 0] = I[j, i, 0]; O[j, i, 1] = I[j, i, 1]; O[j, i, 2] = I[j, i, 2]
    return O


def even(x, m):
    """半透明的窗纸是随机穿透算出来的，颗粒重；只在窗纸范围内取 5x5 平均。"""
    s = np.zeros_like(x); w = np.zeros(m.shape)
    for a in range(-2, 3):
        for b in range(-2, 3): r = np.roll(m, (a, b), (0, 1)); s += np.roll(x, (a, b), (0, 1))*r[..., None]; w += r
    return np.where(m[..., None], s/np.maximum(w, 1)[..., None], x)


def look(v):
    e, t, f = v[:3]; o = np.array([OX, OY, OZ]); e, t = np.array(e, float) + o, np.array(t, float) + o; F = t - e; F /= np.linalg.norm(F); R = np.cross(F, [0, 1, 0]); R /= np.linalg.norm(R); return e, F, R, np.cross(R, F), math.radians(f)


# 机位（眼睛, 看向, 视角, 剖切, 曝光）；剖切用来掀开屋顶看里面
roof = lambda x, y, z: y >= 5 and -7 < x < 7 and abs(z) < 5 or (z >= 3 and y >= 2 and -6 < x < 6)
VIEWS = {"front": ((8, 3.7, 15.6), (-2.2, 4.2, 2), 56, None, 1.6), "gate": ((1.6, 2.7, 18.4), (.4, 3.7, 3), 60, None, 1.6), "door": ((5.4, 3.2, 9.4), (1, 2.9, 3.2), 58, None, 1.3), "window": ((-1.6, 3.8, 7.4), (-2.9, 3.2, 2.4), 54, None, 1.1),
         "plan": ((-.2, 13.5, 11.5), (.3, 2.4, .4), 46, roof, 1.3), "kang": ((-.9, 4.75, -1.75), (-2.9, 3., 2.1), 80, None, 1.), "stove": ((4.3, 4.2, 2.4), (.9, 2.7, -.4), 84, None, .95), "swing": ((-14.5, 3., 14.5), (-6.5, 5.4, 4.5), 74, None, 1.8), "table": ((-2.95, 4.9, .3), (-2.3, 3.3, 2.45), 62, None, .95)}


def main():
    p = argparse.ArgumentParser(); p.add_argument("scene"); p.add_argument("jar"); p.add_argument("out", type=Path); p.add_argument("--views", default="front"); p.add_argument("--size", default="960x540"); p.add_argument("--spp", type=int, default=24)
    from render import blur
    q = p.parse_args(); W, H = map(int, q.size.split("x")); q.out.mkdir(parents=True, exist_ok=True); C = {}
    for v in q.views.split(","):
        V = VIEWS[v]; S = C.get(V[3]) or C.setdefault(V[3], scene(q.scene, q.jar, V[3])); e, F, R, U, f = look(V); I, A, N, Z, Em, Gl = render(S, e, F, R, U, W, H, f, q.spp)
        for k in range(4): I = smooth(I, A, N, Z, 2**k, (1.2, .8, .5, .35)[k])
        x = even((I*A + Em)*V[4]*1.6, Gl > .1); hi = np.clip(x - .8, 0, 3); s = H/720
        for r, g in ((3, .16), (12, .12), (40, .09)):
            for c in range(3): x[..., c] += g*blur(hi[..., c].astype(np.float32), max(1, int(r*s)))
        x = x*(2.51*x + .03)/(x*(2.43*x + .59) + .14); Image.fromarray((np.clip(x, 0, 1)**(1/2.2)*255).astype(np.uint8)).save(q.out/f"{v}.png"); print(v, flush=True)


if __name__ == "__main__": main()
