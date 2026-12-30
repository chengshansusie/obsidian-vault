"""离线预览：体素光线投射 + 彩色光照 + 水面反射。只求看构图，不替代游戏光影。"""
import argparse, math, re
from pathlib import Path
import numpy as np
from numba import njit, prange
from PIL import Image
from town import props

GLOW = {"soul_lantern": (.3, .75, .85), "redstone_lamp": (1, .7, .4), "red_candle": (1, .6, .25), "shroomlight": (1, .55, .22), "ochre_froglight": (1, .8, .42), "pearlescent_froglight": (1, .6, .85), "verdant_froglight": (.6, 1, .6),
        "sea_lantern": (.7, .92, 1), "lantern": (1, .62, .25), "campfire": (1, .5, .2), "end_rod": (1, .92, .8)}


def tables(pal, tex):
    n = len(pal); col = np.zeros((n, 3), np.float32); em = np.zeros((n, 3), np.float32)
    kind = np.ones(n, np.uint8); box = np.tile(np.array([0, 0, 0, 1, 1, 1], np.float32), (n, 1))
    alias = {"smooth_quartz": "quartz_block_bottom", "snow_block": "snow", "snow": "snow", "water": "water_still", "campfire": "campfire_log_lit", "cake": "cake_top", "bamboo": "bamboo_stalk", "grass_block": "moss_block", "redstone_lamp": "redstone_lamp_on", "short_grass": "moss_block", "pink_petals": "pink_petals", "cherry_wood": "cherry_log", "smooth_stone": "smooth_stone", "decorated_pot": "terracotta"}
    for i, s in enumerate(pal):
        if i == 0: kind[0] = 0; continue
        if s.startswith("light["): kind[i] = 0; em[i] = int(s[12:-1])/15*np.array([.8, .7, .55]); continue
        name, p = props(s); base = name
        for a, b in (("quartz_slab", "quartz_block_top"), ("waxed_", ""), ("_slab", ""), ("_stairs", ""), ("_fence", "_planks"), ("_wall_banner", "_wool"), ("_carpet", "_wool"), ("dark_oak_wood", "dark_oak_log")):
            base = base.replace(a, b)
        base = re.sub(r"_wall$", "", base).replace("pale_oak_wood", "pale_oak_log")
        cand = [alias.get(name, base), base, base + "s", base.replace("brick", "bricks"), base.replace("tile", "tiles"), base + "_planks", base + "_top", base + "_side", base + "_front"]
        f = next((tex/f"{c}.png" for c in cand if (tex/f"{c}.png").exists()), None)
        if f is None: print("无材质", s); col[i] = .5
        else:
            a = np.asarray(Image.open(f).convert("RGBA"), np.float32)/255; m = a[..., 3] > .1
            col[i] = (a[..., :3][m]**2.2).mean(0)
        if name == "spruce_leaves": col[i] *= (.38, .6, .38)
        if name == "lily_pad": col[i] *= (.12, .5, .18)
        if name in GLOW: em[i] = GLOW[name]
        if name == "water": kind[i] = 2
        elif "glass" in name: kind[i] = 3
        b = box[i]
        if "_slab" in name: b[:] = (0, .5, 0, 1, 1, 1) if p.get("type") == "top" else (0, 0, 0, 1, .5, 1)
        elif name == "snow": b[4] = int(p["layers"])/8
        elif name in ("lantern", "soul_lantern", "bell", "red_candle"): b[:] = (.3, .0, .3, .7, .6, .7)
        elif name in ("iron_chain", "end_rod"): b[:] = {"x": (0, .42, .42, 1, .58, .58), "z": (.42, .42, 0, .58, .58, 1)}.get(p.get("axis"), (.42, 0, .42, .58, 1, .58))
        elif "fence" in name or name.endswith("_wall"): b[:] = (.33, 0, .33, .67, 1, .67)
        elif "banner" in name: b[:] = (.1, -0., .0, .9, 1, .15)
        elif "carpet" in name or name in ("lily_pad", "pink_petals", "rail"): b[4] = .07
        elif name in ("bamboo", "short_grass", "azure_bluet"): b[:] = (.38, 0, .38, .62, 1 if name == "bamboo" else .5, .62)
        elif name == "lightning_rod":
            b[:] = {"u": (.42, 0, .42, .58, 1, .58), "d": (.42, 0, .42, .58, 1, .58), "n": (.42, .42, 0, .58, .58, 1), "s": (.42, .42, 0, .58, .58, 1)}.get(p["facing"][0], (0, .42, .42, 1, .58, .58))
    return col, em, kind, box


@njit(parallel=True, cache=True)
def light(a, em, kind, box, it):
    X, Y, Z = a.shape; L = np.zeros((X, Y, Z, 3), np.float32)
    for _ in range(it):
        M = L.copy()
        for i in prange(1, X-1):
            for j in range(1, Y-1):
                for k in range(1, Z-1):
                    s = a[i, j, k]; e = em[s]
                    if e[0] > 0:
                        for c in range(3): L[i, j, k, c] = e[c]
                        continue
                    if kind[s] == 1 and box[s, 0] == 0 and box[s, 4] == 1 and box[s, 5] == 1: continue
                    for c in range(3):
                        m = max(M[i-1, j, k, c], M[i+1, j, k, c], M[i, j-1, k, c], M[i, j+1, k, c], M[i, j, k-1, c], M[i, j, k+1, c])
                        L[i, j, k, c] = max(L[i, j, k, c], m*.84 - .004)
    return L


@njit(cache=True)
def sky(d):
    t = max(d[1], 0.); g = (1 - t)**3
    r = np.array([.010 + .05*g, .016 + .035*g, .045 + .075*g])
    u, v = math.floor(d[0]/(abs(d[1]) + .4)*170), math.floor(d[2]/(abs(d[1]) + .4)*170)
    h = math.sin(u*127.1 + v*311.7)*43758.5453; h -= math.floor(h)
    if h > .9965 and d[1] > .02: r += .5*(h - .9965)/.0035
    return r


@njit(cache=True)
def trace(a, L, col, em, kind, box, o, d, tmax, water):
    """返回颜色；遇玻璃着色穿透，遇水返回距离交给上层做反射。"""
    X, Y, Z = a.shape; tint = np.ones(3); p = np.floor(o).astype(np.int64); step = np.zeros(3, np.int64)
    tn = np.empty(3); dt = np.empty(3); t = 0.; ax = 1; hx = np.zeros(3); dims = (X, Y, Z)
    for c in range(3):
        v = d[c] if abs(d[c]) > 1e-9 else 1e-9
        step[c] = 1 if v > 0 else -1; dt[c] = abs(1/v); tn[c] = ((p[c] + (v > 0)) - o[c])/v
    while t < tmax:
        if 0 <= p[0] < X and 0 <= p[1] < Y and 0 <= p[2] < Z:
            s = a[p[0], p[1], p[2]]
            if kind[s] == 2 and water: return hx, t, True, tint
            if kind[s] == 1 or kind[s] == 3:
                b = box[s]; t0 = t - 1e-6; t1 = min(tn[0], tn[1], tn[2]); ba = ax
                for c in range(3):
                    v = d[c] if abs(d[c]) > 1e-9 else 1e-9
                    q0 = (p[c] + b[c] - o[c])/v; q1 = (p[c] + b[c+3] - o[c])/v
                    if q0 > q1: q0, q1 = q1, q0
                    if q0 > t0: t0 = q0; ba = c
                    t1 = min(t1, q1)
                if t0 <= t1 + 1e-6 and t0 > 1e-4:
                    h = o + d*t0; f = (p[0], p[1], p[2])
                    n = [f[0], f[1], f[2]]
                    if b[0] == 0 and b[4] == 1: n[ba] -= step[ba]
                    li = np.full(3, 0.)
                    if 0 <= n[0] < X and 0 <= n[1] < Y and 0 <= n[2] < Z:
                        for c in range(3): li[c] = L[n[0], n[1], n[2], c]
                    sh = 1. if ba == 1 and step[1] < 0 else .5 if ba == 1 else .8 if ba == 2 else .62
                    noise = math.sin(f[0]*12.9 + f[1]*78.2 + f[2]*37.7)*43758.5; noise = .9 + .2*(noise - math.floor(noise))
                    r = np.empty(3); amb = (.045, .06, .11)
                    for c in range(3):
                        r[c] = col[s, c]*noise*sh*(amb[c]*1.5 + 1.9*li[c]**1.6) + em[s, c]*1.25
                        if kind[s] == 3: r[c] = col[s, c]*(.12 + 1.5*li[c])
                    fog = 1 - math.exp(-t0/900.)
                    if kind[s] == 3:
                        for c in range(3): hx[c] += tint[c]*r[c]*.45; tint[c] *= .25 + .6*col[s, c]**.5
                        if tint.max() < .08: return hx, t0, False, tint
                    else:
                        for c in range(3): hx[c] += tint[c]*(r[c]*(1-fog) + (.05, .045, .10)[c]*fog)
                        return hx, t0, False, tint
        elif p[1] < 23 and d[1] < 0:      # 区域外的雪原
            tt = (24 - o[1])/d[1]; fog = 1 - math.exp(-tt/900.)
            for c in range(3): hx[c] += tint[c]*((.06, .08, .14)[c]*(1-fog) + (.05, .045, .10)[c]*fog)
            return hx, tt, False, tint
        ax = 0 if tn[0] < tn[1] and tn[0] < tn[2] else 1 if tn[1] < tn[2] else 2
        t = tn[ax]; tn[ax] += dt[ax]; p[ax] += step[ax]
    k = sky(d)
    for c in range(3): hx[c] += tint[c]*k[c]
    return hx, tmax, False, tint


@njit(parallel=True, cache=True)
def shoot(a, L, col, em, kind, box, eye, F, R, U, w, h, fov, ss):
    out = np.zeros((h, w, 3), np.float32); k = math.tan(fov/2)
    for y in prange(h):
        for x in range(w):
            for sy in range(ss):
                for sx in range(ss):
                    u = (2*(x + (sx + .5)/ss)/w - 1)*k*w/h; v = (1 - 2*(y + (sy + .5)/ss)/h)*k
                    d = F + R*u + U*v; d /= math.sqrt((d*d).sum())
                    c, t, wet, ti = trace(a, L, col, em, kind, box, eye, d, 1400., True)
                    if wet:
                        q = eye + d*t; q[1] = 23.0 - .1; e = d.copy(); e[1] = -e[1]
                        e[0] += .006*math.sin(q[0]*1.7 + q[2]*.9); e[2] += .006*math.sin(q[2]*1.3 - q[0]*.6)
                        fr = min(1., .16 + .84*(1 - abs(d[1]))**3)
                        c1, _, _, _ = trace(a, L, col, em, kind, box, q + np.array([0, .12, 0]), e, 900., False)
                        c2, _, _, _ = trace(a, L, col, em, kind, box, q, d, 60., False)
                        c = c + ti*(c1*fr*.95 + c2*(1 - fr)*np.array([.35, .5, .62])*.8)
                    for i in range(3): out[y, x, i] += c[i]/(ss*ss)
    return out


def post(im):
    from PIL import ImageFilter
    b = np.zeros_like(im); hi = np.clip(im - .55, 0, 2)
    s = im.shape[0]/720
    for r, g in ((3, .35), (10, .3), (32, .25)):
        for c in range(3):
            b[..., c] += g*np.asarray(Image.fromarray(hi[..., c]).filter(ImageFilter.GaussianBlur(r*s)) if False else blur(hi[..., c], int(r*s)))
    x = (im + b)*1.25; x = x*(2.51*x + .03)/(x*(2.43*x + .59) + .14)
    return Image.fromarray((np.clip(x, 0, 1)**(1/2.2)*255).astype(np.uint8))


def blur(a, r):
    r = max(1, r)
    for _ in range(3):
        for ax in (0, 1):
            c = np.cumsum(np.pad(a, [(r+1, r) if i == ax else (0, 0) for i in range(2)], mode="edge"), axis=ax, dtype=np.float64)
            n = a.shape[ax]; hi = np.take(c, range(2*r+1, 2*r+1+n), ax); lo = np.take(c, range(0, n), ax); a = (hi - lo)/(2*r+1)
    return a


VIEWS = {"hero": ((14, 92, 122), (0, 128, -10), 80), "aerial": ((190, 235, 235), (0, 110, 0), 62), "top": ((0, 330, 1), (0, 60, 0), 55),
         "bridge": ((3, 67, 60), (0, 118, 0), 88), "street": ((3, 71, 119), (0, 104, 0), 80), "sky": ((18, 96, 150), (0, 142, -10), 88), "gate": ((0, 74, 205), (0, 118, 60), 75),
         "town": ((-58, 88, 58), (-110, 72, 20), 70), "close": ((60, 120, 75), (0, 132, 0), 60), "under": ((22, 66, 40), (0, 140, -4), 85), "lake": ((-14, 80, 72), (0, 96, 0), 100), "north": ((0, 122, -104), (0, 84, 14), 80), "west": ((-90, 100, 100), (30, 118, -30), 75)}

import islands
for _i, _s in enumerate(islands.SPEC):       # 每座岛一个近景机位 i1..i6
    _c = islands.center(_i); _x, _z = islands.turn(*((28, 17) if _i == 2 else (12, 31)), _s[3])
    VIEWS[f"i{_i + 1}"] = ((_c[0] + _x, _c[1] + 13, _c[2] + _z), (_c[0], _c[1] + 10, _c[2]), 64)

if __name__ == "__main__":
    p = argparse.ArgumentParser(); p.add_argument("npz"); p.add_argument("tex", type=Path); p.add_argument("out", type=Path)
    p.add_argument("--views", default="hero,aerial,top"); p.add_argument("--size", default="960x540"); p.add_argument("--ss", type=int, default=1)
    q = p.parse_args(); z = np.load(q.npz); a = z["a"]; T = tables([str(s) for s in z["pal"]], q.tex)
    L = light(a, T[1], T[2], T[3], 16); q.out.mkdir(exist_ok=True, parents=True); W, H = map(int, q.size.split("x"))
    for v in q.views.split(","):
        e, t, f = VIEWS[v]; off = np.array([176., -40., 176.]); e = np.array(e, float) + off + .5; t = np.array(t, float) + off
        F = t - e; F /= np.linalg.norm(F); R = np.cross(F, [0, 1, 0]); R /= np.linalg.norm(R); U = np.cross(R, F)
        im = shoot(a, L, *T, e, F, R, U, W, H, math.radians(f), q.ss); post(im).save(q.out/f"{v}.png"); print(v)
