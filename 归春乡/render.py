"""离线预览：体素光线投射 + 彩色光照 + 水面反射。只求看构图，不替代游戏光影。"""
import argparse, math, re
from pathlib import Path
import numpy as np
from numba import njit, prange
from PIL import Image
from town import props

GLOW = {"soul_lantern": (.3, .75, .85), "redstone_lamp": (1, .7, .4), "red_candle": (1, .6, .25), "shroomlight": (1, .55, .22), "ochre_froglight": (1, .8, .42), "pearlescent_froglight": (1, .6, .85), "verdant_froglight": (.6, 1, .6),
        "sea_lantern": (.7, .92, 1), "lantern": (1, .62, .25), "campfire": (1, .5, .2), "furnace": (.8, .4, .15), "end_rod": (1, .92, .8)}


def load(tex, name):
    f = tex/f"{name}.png"
    if not f.exists(): return None
    a = np.asarray(Image.open(f).convert("RGBA"), np.float32)/255
    a = a[:16, :16].copy()                       # 动画材质只取第一帧
    if a.shape[:2] != (16, 16): return None
    a[..., :3] **= 2.2; return a


WOOD = r"^(spruce|dark_oak|oak|birch|crimson|cherry|pale_oak|mangrove)$"
ALIAS = {"smooth_quartz": "quartz_block_bottom", "snow_block": "snow", "water": "water_still", "campfire": "campfire_log_lit", "bamboo": "bamboo_stalk",
         "grass_block": "grass_block_top", "redstone_lamp": "redstone_lamp_on", "decorated_pot": "terracotta", "end_rod": "white_concrete",
         "lantern": "shroomlight", "soul_lantern": "sea_lantern", "iron_chain": "netherite_block", "bell": "gold_block", "red_candle": "red_concrete", "orange_candle": "orange_concrete", "water_cauldron": "cauldron"}


def dress(a, pal):
    """渲染前的加工：栅栏和矮墙按邻居连起来。"""
    a = a.copy(); pal = list(pal); fam = np.zeros(len(pal), np.uint8)
    for i, s in enumerate(pal):
        n = s.split("[")[0]
        if n.endswith("_fence"): fam[i] = 1
        elif re.search("(cobblestone|brick|blackstone|andesite)_wall$", n): fam[i] = 2
    thin = np.array([bool(re.search("^air|leaf_litter|snow\\[|light|lantern|carpet|leaves|candle|chain|banner|sign|slab|stairs|trapdoor|pot|water|rod|litter|glass", s)) for s in pal])
    link = lambda b, c: (fam[b] > 0) & ((fam[c] == fam[b]) | ((fam[c] == 0) & ~thin[c]))
    X = np.zeros(a.shape, bool); Z = X.copy(); X[1:] |= link(a[1:], a[:-1]); X[:-1] |= link(a[:-1], a[1:]); Z[..., 1:] |= link(a[..., 1:], a[..., :-1]); Z[..., :-1] |= link(a[..., :-1], a[..., 1:])
    out = a.copy()
    for i in np.nonzero(fam)[0]:
        m = a == i
        for t, k in (("x", m & X & ~Z), ("z", m & Z & ~X), ("xz", m & X & Z)):
            if k.any(): out[k] = len(pal); pal.append(pal[i] + "~" + t)
    return out, pal


def tables(pal, tex):
    """每个方块状态：三面材质(顶/侧/底)、发光、种类、最多两个包围盒、是否挡光。"""
    n = len(pal); T = np.ones((n, 3, 16, 16, 4), np.float32); em = np.zeros((n, 3), np.float32)
    kind = np.ones(n, np.uint8); box = np.zeros((n, 2, 6), np.float32); box[:, :, 3:] = 1; nb = np.ones(n, np.uint8)
    opaque = np.ones(n, np.uint8); axis = np.ones(n, np.uint8); miss = set()
    for i, s in enumerate(pal):
        if i == 0: kind[0] = opaque[0] = 0; continue
        if s.startswith("light["): kind[i] = opaque[i] = 0; em[i] = int(s[12:-1])/15*np.array([.8, .7, .55]); continue
        s, _, con = s.partition("~"); name, p = props(s); q = name.replace("waxed_", "").replace("_wall_banner", "_wool").replace("_carpet", "_wool")
        q = q.replace("quartz_slab", "quartz_block").replace("quartz_stairs", "quartz_block")
        q = re.sub("_(slab|stairs|fence|wall|wall_sign)$", "", q); q = re.sub("_wood$", "_log", q)
        c = [ALIAS.get(name, q), q, q + "s", q.replace("brick", "bricks"), q.replace("tile", "tiles"), q + "_planks"]
        def pick(*suf):
            for x in c:
                for u in suf:
                    a = load(tex, x + u)
                    if a is not None: return a
        side = pick("_side", "_front", "", "_top"); top = pick("_top", "", "_side"); bot = pick("_bottom", "_top", "", "_side")
        if name.endswith("_wood"): top = bot = side
        if name == "grass_block": top = load(tex, "grass_block_top"); side = load(tex, "grass_block_side")
        if side is None: miss.add(name); side = top = bot = np.full((16, 16, 4), .5, np.float32)
        T[i, 0], T[i, 1], T[i, 2] = top, side, bot
        tint = {"spruce_leaves": (.12, .3, .14), "lily_pad": (.03, .22, .05), "grass_block": (.22, .5, .2), "short_grass": (.22, .5, .2)}.get(name)
        if tint is not None:
            for f in ((0,) if name == "grass_block" else (0, 1, 2)): T[i, f, ..., :3] *= tint
        if name in GLOW: em[i] = GLOW[name]
        thin = False; b = box[i, 0]
        if name == "water": kind[i] = 2; thin = True
        elif "glass" in name: kind[i] = 3; thin = True; T[i, ..., 3] = 1
        if "_slab" in name: b[:] = (0, .5, 0, 1, 1, 1) if p.get("type") == "top" else (0, 0, 0, 1, .5, 1); thin = True
        elif "_stairs" in name:
            up = p.get("half") == "top"; b[:] = (0, .5, 0, 1, 1, 1) if up else (0, 0, 0, 1, .5, 1); nb[i] = 2; thin = True
            y0, y1 = (0, .5) if up else (.5, 1)
            box[i, 1] = {"north": (0, y0, 0, 1, y1, .5), "south": (0, y0, .5, 1, y1, 1), "west": (0, y0, 0, .5, y1, 1), "east": (.5, y0, 0, 1, y1, 1)}[p.get("facing", "north")]
        elif "_trapdoor" in name:
            if p.get("open") == "true": b[:] = {"south": (0, 0, 0, 1, 1, .19), "north": (0, 0, .81, 1, 1, 1), "east": (0, 0, 0, .19, 1, 1), "west": (.81, 0, 0, 1, 1, 1)}[p["facing"]]
            else: b[4] = .19
            thin = True
        elif "candle" in name or name == "flower_pot": b[:] = (.31, 0, .31, .69, .4, .69); thin = True
        elif "wall_sign" in name: b[:] = (0, .28, 0, 1, .78, .12); thin = True
        elif name == "snow": b[4] = int(p["layers"])/8; thin = True
        elif name in ("lantern", "soul_lantern", "bell", "red_candle"): b[:] = (.31, 0, .31, .69, .56, .69); thin = True
        elif name in ("iron_chain", "end_rod"):
            k = p.get("axis") or {"u": "y", "d": "y", "n": "z", "s": "z"}.get(p.get("facing", "up")[0], "x")
            b[:] = {"x": (0, .43, .43, 1, .57, .57), "z": (.43, .43, 0, .57, .57, 1), "y": (.43, 0, .43, .57, 1, .57)}[k]; thin = True
        elif "fence" in name or name.endswith("_wall"):
            f = "fence" in name; h, g, lo, hi = (.38, .43, .4, .95) if f else (.25, .31, 0, .85); thin = True; post = (h, 0, h, 1 - h, 1, 1 - h); rx, rz = (0, lo, g, 1, hi, 1 - g), (g, lo, 0, 1 - g, hi, 1)
            b[:] = post
            if con == "x": nb[i] = 2; box[i, 1] = rx
            if con == "z": nb[i] = 2; box[i, 1] = rz
            if con == "xz": nb[i] = 2; b[:] = rx; box[i, 1] = rz
        elif name.endswith("_door"):
            b[:] = {"north": (0, 0, .81, 1, 1, 1), "south": (0, 0, 0, 1, 1, .19), "east": (0, 0, 0, .19, 1, 1), "west": (.81, 0, 0, 1, 1, 1)}[p["facing"]]; thin = True
            T[i] = load(tex, f"{name}_{'top' if p['half'] == 'upper' else 'bottom'}")
        elif name == "decorated_pot": b[:] = (.1, 0, .1, .9, 1, .9); thin = True
        elif name == "campfire": b[4] = .45; thin = True
        elif "banner" in name: b[:] = {"south": (.1, 0, 0, .9, .9, .1), "north": (.1, 0, .9, .9, .9, 1), "east": (0, 0, .1, .1, .9, .9), "west": (.9, 0, .1, 1, .9, .9)}[p["facing"]]; thin = True
        elif "carpet" in name or name in ("leaf_litter", "lily_pad", "pink_petals", "rail"): b[4] = .06; thin = True
        elif name == "bamboo": b[:] = (.4, 0, .4, .6, 1, .6); thin = True
        elif name in ("short_grass", "azure_bluet", "fern"): b[:] = (.2, 0, .2, .8, .7, .8); thin = True
        elif name == "cake": b[:] = (.06, 0, .06, .94, .5, .94); thin = True
        elif "leaves" in name: thin = True
        opaque[i] = not thin
        axis[i] = "xyz".index(p.get("axis", "y"))
    if miss: print("无材质:", sorted(miss))
    return T, em, kind, box, nb, opaque, axis


@njit(parallel=True, cache=True)
def light(a, em, opaque, it):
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
                    if opaque[s]: continue
                    for c in range(3):
                        m = max(M[i-1, j, k, c], M[i+1, j, k, c], M[i, j-1, k, c], M[i, j+1, k, c], M[i, j, k-1, c], M[i, j, k+1, c])
                        L[i, j, k, c] = max(L[i, j, k, c], m*.86 - .004)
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
def shade(a, L, opaque, n, ax, u, v, li):
    """面上四格双线性取光：角落里被挡住的格子不贡献，自然得到环境光遮蔽。返回开阔度。"""
    dims = a.shape; ua, va = ((2, 1), (0, 2), (0, 1))[ax]
    su = 1 if u > .5 else -1; sv = 1 if v > .5 else -1; fu = abs(u - .5); fv = abs(v - .5); op = 0.
    li[:] = 0
    for i in range(2):
        for j in range(2):
            w = (fu if i else 1 - fu)*(fv if j else 1 - fv); q0, q1, q2 = n
            q = [q0, q1, q2]; q[ua] += su*i; q[va] += sv*j
            if not (0 <= q[0] < dims[0] and 0 <= q[1] < dims[1] and 0 <= q[2] < dims[2]): op += w; continue
            if opaque[a[q[0], q[1], q[2]]]: op += w*.25; continue
            op += w
            for c in range(3): li[c] += w*L[q[0], q[1], q[2], c]
    return op


@njit(cache=True)
def trace(a, L, T, em, kind, box, nb, opaque, axis, o, d, tmax, water):
    X, Y, Z = a.shape; tint = np.ones(3); p = np.floor(o).astype(np.int64); step = np.zeros(3, np.int64); li = np.zeros(3)
    tn = np.empty(3); dt = np.empty(3); t = 0.; hx = np.zeros(3); last = 0
    amb = (.075, .095, .16); haze = (.05, .045, .10)
    for c in range(3):
        v = d[c] if abs(d[c]) > 1e-9 else 1e-9
        step[c] = 1 if v > 0 else -1; dt[c] = abs(1/v); tn[c] = ((p[c] + (v > 0)) - o[c])/v
    while t < tmax:
        if 0 <= p[0] < X and 0 <= p[1] < Y and 0 <= p[2] < Z:
            s = a[p[0], p[1], p[2]]
            if kind[s] == 2 and water: return hx, t, True, tint
            if kind[s] == 1 or (kind[s] == 3 and last != s):
                bt = 1e18; ba = 0; te = min(tn[0], tn[1], tn[2])
                for m in range(nb[s]):
                    b = box[s, m]; t0 = t - 1e-6; t1 = te; ax = -1; far = -1e18
                    for c in range(3):
                        v = d[c] if abs(d[c]) > 1e-9 else 1e-9
                        q0 = (p[c] + b[c] - o[c])/v; q1 = (p[c] + b[c+3] - o[c])/v
                        if q0 > q1: q0, q1 = q1, q0
                        if q0 > far: far = q0; ax = c
                        t0 = max(t0, q0); t1 = min(t1, q1)
                    if t0 <= t1 + 1e-6 and t0 > 1e-4 and t0 < bt: bt = t0; ba = ax
                if bt < 1e17:
                    h = o + d*bt; u0 = min(max(h[0] - p[0], 0.), .9999); u1 = min(max(h[1] - p[1], 0.), .9999); u2 = min(max(h[2] - p[2], 0.), .9999)
                    u, v = (u2, u1) if ba == 0 else (u0, u2) if ba == 1 else (u0, u1)
                    face = (0 if step[1] < 0 else 2) if ba == axis[s] == 1 else 0 if ba == axis[s] else 1
                    tu, tv = int(u*16), int((v if ba == 1 else 1 - v)*15.999)
                    if axis[s] == 0 and ba != 0: tu, tv = tv, tu
                    if axis[s] == 2 and ba == 0: tu, tv = tv, tu
                    px = T[s, face, tv, tu]
                    if px[3] > .4:
                        n = [p[0], p[1], p[2]]
                        if opaque[s]: n[ba] -= step[ba]
                        op = shade(a, L, opaque, (n[0], n[1], n[2]), ba, u, v, li)
                        sh = 1. if ba == 1 and step[1] < 0 else .5 if ba == 1 else .78 if ba == 2 else .6
                        fog = 1 - math.exp(-bt/1100.)
                        if kind[s] == 3:
                            for c in range(3): hx[c] += tint[c]*px[c]*(.12 + 1.5*li[c])*.5; tint[c] *= .25 + .6*px[c]**.5
                            last = s
                            if tint.max() < .08: return hx, bt, False, tint
                        else:
                            for c in range(3):
                                r = px[c]*sh*(amb[c]*1.5*op + 1.9*li[c]**1.5)
                                if em[s, 0] > 0: r = px[c]*.55 + em[s, c]*.95
                                hx[c] += tint[c]*(r*(1 - fog) + haze[c]*fog)
                            return hx, bt, False, tint
            elif kind[s] != 3: last = 0
        elif p[1] < 24 and d[1] < 0:              # 区域外的雪原
            tt = (24 - o[1])/d[1]; fog = 1 - math.exp(-tt/1100.)
            for c in range(3): hx[c] += tint[c]*(amb[c]*1.42*(1 - fog) + haze[c]*fog)
            return hx, tt, False, tint
        k = 0 if tn[0] < tn[1] and tn[0] < tn[2] else 1 if tn[1] < tn[2] else 2
        t = tn[k]; tn[k] += dt[k]; p[k] += step[k]
    k = sky(d)
    for c in range(3): hx[c] += tint[c]*k[c]
    return hx, tmax, False, tint


@njit(parallel=True, cache=True)
def shoot(a, L, T, em, kind, box, nb, opaque, axis, eye, F, R, U, w, h, fov, ss):
    out = np.zeros((h, w, 3), np.float32); k = math.tan(fov/2)
    for y in prange(h):
        for x in range(w):
            for sy in range(ss):
                for sx in range(ss):
                    u = (2*(x + (sx + .5)/ss)/w - 1)*k*w/h; v = (1 - 2*(y + (sy + .5)/ss)/h)*k
                    d = F + R*u + U*v; d /= math.sqrt((d*d).sum())
                    c, t, wet, ti = trace(a, L, T, em, kind, box, nb, opaque, axis, eye, d, 1400., True)
                    if wet:
                        q = eye + d*t; q[1] = 23.0 - .1; e = d.copy(); e[1] = -e[1]
                        e[0] += .006*math.sin(q[0]*1.7 + q[2]*.9); e[2] += .006*math.sin(q[2]*1.3 - q[0]*.6)
                        fr = min(1., .16 + .84*(1 - abs(d[1]))**3)
                        c1, _, _, _ = trace(a, L, T, em, kind, box, nb, opaque, axis, q + np.array([0, .12, 0]), e, 900., False)
                        c2, _, _, _ = trace(a, L, T, em, kind, box, nb, opaque, axis, q, d, 60., False)
                        c = c + ti*(c1*fr*.95 + c2*(1 - fr)*np.array([.35, .5, .62])*.8)
                    for i in range(3): out[y, x, i] += c[i]/(ss*ss)
    return out


def post(im):
    b = np.zeros_like(im); hi = np.clip(im - .7, 0, 2)
    s = im.shape[0]/720
    for r, g in ((3, .22), (10, .18), (32, .14)):
        for c in range(3):
            b[..., c] += g*blur(hi[..., c], int(r*s))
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
         "bridge": ((3, 67, 60), (0, 118, 0), 88), "street": ((3, 71, 119), (0, 104, 0), 80), "far": ((30, 150, 240), (0, 140, 0), 70), "sky": ((18, 96, 150), (0, 142, -10), 88), "gate": ((-6, 70, 172), (3, 78, 120), 80),
         "town": ((-58, 88, 58), (-110, 72, 20), 70), "close": ((60, 120, 75), (0, 132, 0), 60), "under": ((22, 66, 40), (0, 140, -4), 85), "lake": ((-14, 80, 72), (0, 96, 0), 100), "north": ((0, 122, -104), (0, 84, 14), 80), "west": ((-90, 100, 100), (30, 118, -30), 75)}

import islands
for _i, _s in enumerate(islands.SPEC):       # 每座岛一个近景机位 i1..i6
    _c = islands.center(_i); _x, _z = islands.turn(*((14, 45), (-16, 54), (54, 34), (-22, 50), (16, 50), (12, 48))[_i], _s[3])
    VIEWS[f"i{_i + 1}"] = ((_c[0] + _x, _c[1] + (24, 14, 16, 20, 18, 18)[_i], _c[2] + _z), (_c[0], _c[1] + (9, 13, 4, 26, 19, 10)[_i], _c[2]), (58, 64, 64, 78, 68, 60)[_i])

def local(i, e, t, f):                          # 以某座岛的局部坐标摆机位
    c = islands.center(i); q_ = islands.SPEC[i][3]; g = lambda p: (c[0] + islands.turn(p[0], p[2], q_)[0], c[1] + p[1], c[2] + islands.turn(p[0], p[2], q_)[1])
    return g(e), g(t), f


VIEWS.update({"train": local(2, (47, 12, 22), (18, 7, -6), 62), "train2": local(2, (62, 5, 9), (28, 8, -6), 55), "station": local(2, (-1, 9, 40), (0, 8, 0), 72),
              "shrine": local(0, (15, 25, 24), (0, 19, -12), 66), "shrine2": local(0, (-7, 21, -1), (3, 20, -14), 88), "market": ((2, 74, 109), (-1, 72, 84), 80), "fire": ((8, 74, -100), (0, 68, -89), 80), "boats": ((66, 73, 34), (40, 64, 14), 72), "shrine3": local(0, (0, 29, 5), (0, 23, -15), 75), "home": local(0, (15, 20, 5), (13, 16, -12), 70), "platform": local(2, (11, 7, 1), (-12, 7, -4), 85)})

if __name__ == "__main__":
    p = argparse.ArgumentParser(); p.add_argument("npz"); p.add_argument("tex", type=Path); p.add_argument("out", type=Path)
    p.add_argument("--views", default="hero,aerial,top"); p.add_argument("--size", default="960x540"); p.add_argument("--ss", type=int, default=1)
    q = p.parse_args(); z = np.load(q.npz); a, pal = dress(z["a"], [str(s) for s in z["pal"]]); T = tables(pal, q.tex)
    L = light(a, T[1], T[5], 16); q.out.mkdir(exist_ok=True, parents=True); W, H = map(int, q.size.split("x"))
    for v in q.views.split(","):
        if v.startswith("door"):                  # door0、door1……站在某户院门外看进去
            x, y, k, dx, dz = z["doors"][int(v[4:])]; VIEWS[v] = ((x + 5*dx + 5*dz, y + 6, k + 5*dz + 5*dx), (x - 5*dx, y + 2, k - 5*dz), 78)
        e, t, f = VIEWS[v]; off = np.array([176., -40., 176.]); e = np.array(e, float) + off + .5; t = np.array(t, float) + off
        F = t - e; F /= np.linalg.norm(F); R = np.cross(F, [0, 1, 0]); R /= np.linalg.norm(R); U = np.cross(R, F)
        im = shoot(a, L, *T, e, F, R, U, W, H, math.radians(f), q.ss); post(im).save(q.out/f"{v}.png"); print(v)
