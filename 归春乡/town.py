"""归春乡生成器：design.json -> 体素世界 -> Minecraft 26.1.2 结构数据包。"""
import argparse, gzip, json, math, random, re, shutil, struct
from pathlib import Path
import numpy as np
import arch
import islands
from PIL import Image, ImageDraw, ImageFont

HERE = Path(__file__).parent
HALF, Y0, NY = 176, 40, 240          # x,z ∈ [-176,175]；y ∈ [40,279]
GROUND, WATER, LAKE = 63, 62, 62     # 地面方块高度 / 水面高度 / 湖半径
RING_Y, RING_R, RING_Z = 142, 80, -16
ISLE_Y = 196                         # 倒悬之地的「地面」
FONT = "/usr/share/fonts/truetype/wqy/wqy-zenhei.ttc"
FACES = ["south", "west", "north", "east"]   # 每次顺时针转 90°


def props(state):
    m = re.fullmatch(r"([a-z0-9_]+)(?:\[(.*)\])?", state)
    if not m:
        raise ValueError(f"方块写法不合法: {state}")
    return m[1], dict(p.split("=") for p in m[2].split(",")) if m[2] else {}


def join(name, p):
    return name + ("[" + ",".join(f"{k}={v}" for k, v in sorted(p.items())) + "]" if p else "")


def rot_state(s, q):
    if "[" not in s or q % 4 == 0:
        return s
    n, p = props(s)
    if p.get("facing") in FACES:
        p["facing"] = FACES[(FACES.index(p["facing"]) + q) % 4]
    if q % 2 and p.get("shape") in ("north_south", "east_west"):
        p["shape"] = "east_west" if p["shape"] == "north_south" else "north_south"
    if q % 2 and p.get("axis") in ("x", "z"):
        p["axis"] = "z" if p["axis"] == "x" else "x"
    return join(n, p)


def flip_state(s):
    """上下颠倒一个方块。雪片没法倒着贴，用上半砖的石英代替。"""
    n, p = props(s)
    if n == "snow":
        return "quartz_slab[type=top]"
    sw = {"top": "bottom", "bottom": "top"}
    if p.get("type") in sw: p["type"] = sw[p["type"]]
    if p.get("half") in sw: p["half"] = sw[p["half"]]
    if "hanging" in p: p["hanging"] = "false" if p["hanging"] == "true" else "true"
    return join(n, p)


class Blueprint(dict):
    """局部坐标的小图纸，默认朝南(+z)。"""
    def box(self, a, b, s):
        for x in range(min(a[0], b[0]), max(a[0], b[0]) + 1):
            for y in range(min(a[1], b[1]), max(a[1], b[1]) + 1):
                for z in range(min(a[2], b[2]), max(a[2], b[2]) + 1):
                    self[x, y, z] = s

    def cylinder(self, at, r, h, s, hollow=False):
        for x in range(-r, r + 1):
            for z in range(-r, r + 1):
                d = math.hypot(x, z)
                if d <= r + .3 and not (hollow and d <= r - .8):
                    for y in range(h):
                        self[at[0] + x, at[1] + y, at[2] + z] = s

    def sphere(self, at, r, s, hollow=False):
        for x in range(-r, r + 1):
            for y in range(-r, r + 1):
                for z in range(-r, r + 1):
                    d = math.sqrt(x*x + y*y + z*z)
                    if d <= r + .3 and not (hollow and d <= r - .8):
                        self[at[0] + x, at[1] + y, at[2] + z] = s

    def line(self, a, b, s):
        n = max(abs(b[i] - a[i]) for i in range(3)) or 1
        for t in range(n + 1):
            self[tuple(round(a[i] + (b[i] - a[i]) * t / n) for i in range(3))] = s

    def roof(self, at, half, over, block, trim=None, snow=0.6, octagon=False, rise=1.0, lift_k=2.6,
             cap=None, rng=random):
        """飞檐屋顶：高度是「到檐边距离」的凸函数（越往上越陡），檐角再翘起来。"""
        X, Z = half[0] + over, half[1] + over
        slab = {"deepslate_tiles": "deepslate_tile_slab", "dark_oak_planks": "dark_oak_slab", "waxed_cut_copper": "waxed_cut_copper_slab",
                "red_nether_bricks": "red_nether_brick_slab", "resin_bricks": "resin_brick_slab",
                "waxed_oxidized_cut_copper": "waxed_oxidized_cut_copper_slab"}.get(props(block)[0])
        h = {}; phase = rng.random()*6.28
        for x in range(-X, X + 1):
            for z in range(-Z, Z + 1):
                d = min(X - abs(x), Z - abs(z))
                corner = abs(x) / X * abs(z) / Z
                if octagon:
                    m = max(abs(x), abs(z), (abs(x) + abs(z)) * .7071)
                    d = X - m
                    if d < 0: continue
                    ang = (math.atan2(z, x) + math.pi / 8) % (math.pi / 4) / (math.pi / 4)
                    corner = (2 * abs(ang - .5)) ** 3 * (m / X) ** 4
                    if cap is not None and d > cap: continue
                lift = lift_k * corner ** (1 if octagon else 5)
                h[x, z] = rise * .42 * d ** 1.22 + lift * max(0, 1 - d / 7)
        for (x, z), v in h.items():
            top = math.floor(v * 2) / 2
            lo = min([h.get((x + i, z + j), v) for i, j in ((1, 0), (-1, 0), (0, 1), (0, -1))])
            edge = any((x + i, z + j) not in h for i, j in ((1, 0), (-1, 0), (0, 1), (0, -1)))
            mat = trim if trim and edge else block
            full = slab is None or top % 1 == 0 or mat != block
            yt = int(top)
            for y in range(min(int(lo), yt), yt):
                self[at[0] + x, at[1] + y, at[2] + z] = mat
            p = (at[0] + x, at[1] + yt, at[2] + z)
            if full:
                self[p] = mat
                patch = .5 + .25*math.sin(x*.55 + phase) + .25*math.sin(z*.6 + x*.25 + phase*2)
                if not (trim and edge) and patch < snow*1.05 - .1:
                    self[p[0], p[1] + 1, p[2]] = f"snow[layers={rng.randint(1, 3)}]"
            else:
                self[p] = slab + "[type=bottom]"
                self[p[0], p[1] - 1, p[2]] = mat
        return h


class World:
    def __init__(self):
        self.a = np.zeros((2 * HALF, NY, 2 * HALF), np.uint16)
        self.pal, self.idx = ["air"], {"air": 0}

    def id(self, s):
        if s not in self.idx:
            self.idx[s] = len(self.pal); self.pal.append(s)
        return self.idx[s]

    def set(self, x, y, z, s, keep=False):
        i, j, k = int(x) + HALF, int(y) - Y0, int(z) + HALF
        if 0 <= i < 2*HALF and 0 <= j < NY and 0 <= k < 2*HALF and not (keep and self.a[i, j, k]):
            self.a[i, j, k] = self.id(s)

    def stamp(self, bp, x, y, z, q=0, flip=False, keep=False):
        for (a, b, c), s in bp.items():
            for _ in range(q % 4):
                a, c = -c, a
            s = rot_state(s, q)
            self.set(x + a, y - b if flip else y + b, z + c, flip_state(s) if flip else s, keep)


def glyph(ch, size=78):
    im = Image.new("L", (size*2, size*2)); d = ImageDraw.Draw(im)
    d.text((size, size), ch, 255, font=ImageFont.truetype(FONT, size), anchor="mm")
    a = np.array(im) > 110
    if not a.any(): raise ValueError(f"字体里没有这个字: {ch}")
    ys, xs = np.nonzero(a); return a[ys.min():ys.max() + 1, xs.min():xs.max() + 1]


# ---------------------------------------------------------------- 地形
def noise2(n, cell, rng):
    g = rng.random((n // cell + 3, n // cell + 3))
    t = np.arange(n) / cell; i = t.astype(int); f = t - i; f = f*f*(3 - 2*f)
    A = g[i][:, i]; B = g[i + 1][:, i]; C = g[i][:, i + 1]; D = g[i + 1][:, i + 1]
    fx, fz = f[:, None], f[None]
    return A*(1-fx)*(1-fz) + B*fx*(1-fz) + C*(1-fx)*fz + D*fx*fz


def terrain(w, seed):
    rng = np.random.default_rng(seed)
    c = np.arange(-HALF, HALF)
    X, Z = np.meshgrid(c, c, indexing="ij")
    r = np.hypot(X, Z)
    n = noise2(2*HALF, 34, rng)*.6 + noise2(2*HALF, 13, rng)*.28 + noise2(2*HALF, 5, rng)*.12
    town = np.clip((r - 78) / 6, 0, 8)
    bump = np.clip((r - 126) / 24, 0, 1) * np.clip((175 - r) / 24, 0, 1)
    bump = bump * bump * (3 - 2*bump)
    mount = bump * (14 + 104 * n ** 1.25)
    # 正南留一道谷口给大牌坊
    gap = np.clip((np.abs(X) - 30) / 22, 0, 1); gap[Z < 0] = 1
    fade = np.clip((174 - r) / 34, 0, 1)
    H = GROUND + (town * np.where(gap < 1, np.maximum(gap, np.clip((126 - r) / 20, 0, 1)), 1)) * np.where(r > 140, fade, 1) + mount * gap
    H[r > 175] = GROUND
    ang = np.arctan2(Z, X)
    street = (np.abs(r - 73.5) < 5.5) | (np.abs(r - 104) < 2.6)
    for q in range(8):
        t = q * math.pi / 4
        along = X*math.cos(t) + Z*math.sin(t); off = np.abs(-X*math.sin(t) + Z*math.cos(t))
        street |= (off < (5.5 if q == 2 else 2.6)) & (along > 62) & (along < (176 if q == 2 else 126))
    sb, st, ds = w.id("snow_block"), w.id("stone"), w.id("deepslate")
    path = [w.id(s) for s in ("stone_bricks", "polished_andesite", "stone_bricks", "cracked_stone_bricks")]
    slab = w.id("stone_brick_slab[type=bottom]")
    gx, gz = np.gradient(H); steep = np.hypot(gx, gz)
    pick = rng.integers(0, 4, r.shape); lay = rng.integers(1, 4, r.shape)
    floor = w.id("black_concrete")
    for i in range(2*HALF):
        for k in range(2*HALF):
            if r[i, k] < LAKE:
                w.a[i, 58 - Y0, k] = floor
                w.a[i, 59 - Y0:WATER - Y0 + 1, k] = w.id("water")
                continue
            if r[i, k] > 175.5: continue
            h = int(H[i, k]); rock = steep[i, k] > 1.15
            w.a[i, 59 - Y0:h - Y0, k] = ds if rock and pick[i, k] == 0 else st
            top = h - Y0
            if street[i, k]:
                w.a[i, top, k] = path[pick[i, k]]
                if H[i, k] - h >= .5: w.a[i, top + 1, k] = slab
            elif rock:
                w.a[i, top, k] = st
            else:
                w.a[i, top - 1:top + 1, k] = sb
                if lay[i, k] < 3: w.a[i, top + 1, k] = w.id(f"snow[layers={lay[i, k]}]")
    return H, street


def lakebed(w, ch):
    """湖底巨字。从南门进来的人看到的是倒的——福倒了。"""
    g = glyph(ch)[::-1, ::-1]
    for z, x in zip(*np.nonzero(g)): w.set(x - g.shape[1]//2, 58, z - g.shape[0]//2, "gold_block")
    for t in range(1440):
        a = t * math.pi / 720
        for r in (57, 58): w.set(round(r*math.cos(a)), 58, round(r*math.sin(a)), "gold_block")


# ---------------------------------------------------------------- 倒悬福临阁
TIER = [26, 23, 20, 17, 14, 12, 10, 8, 6]


def tower(rng):
    """正着造一座九重阁，最后整体翻转。"""
    b = Blueprint(); y = 0
    b.cylinder((0, 0, 0), 31, 2, "polished_blackstone_bricks")
    b.cylinder((0, 2, 0), 29, 1, "gold_block")
    y = 3
    for t in range(9):
        R = TIER[t]; hb = 7 if t < 3 else 6 if t < 6 else 5
        for x in range(-R - 3, R + 4):
            for z in range(-R - 3, R + 4):
                m = max(abs(x), abs(z), (abs(x) + abs(z)) * .7071)
                ang = math.atan2(z, x)
                near = abs((ang + math.pi/8) % (math.pi/4) - math.pi/8)   # 离面中心的角度
                if m <= R + 2.5:
                    b[x, y, z] = "gold_block" if m > R + 1.6 else "red_concrete"
                    if m > R + 1.6: b[x, y + 1, z] = "crimson_fence"
                if R - 1 < m <= R:
                    pillar = near > math.pi/8 - 1.3 / R or abs(near - .19) * R < .55
                    for q in range(1, hb):
                        if pillar: s = "red_concrete" if q < hb - 1 else "gold_block"
                        elif q in (1, hb - 1): s = "red_nether_bricks"
                        else: s = "orange_stained_glass" if (q + round(near*R)) % 3 else "yellow_stained_glass"
                        b[x, y + q, z] = s
                elif R - 2 < m <= R - 1:
                    for q in range(1, hb): b[x, y + q, z] = "ochre_froglight" if q % 2 else "shroomlight"
        nxt = TIER[min(t + 1, 8)]
        over = 10 if t < 4 else 9 if t < 7 else 8
        b.roof((0, y + hb, 0), (R, R), over, "waxed_cut_copper", "gold_block", snow=0,
               octagon=True, rise=.5, lift_k=6.5, cap=R + over - nxt + 2 if t < 8 else None, rng=rng)
        # 八条屋脊嵌灯线：翻过来以后正好朝着地面的人
        for q in range(8):
            a = math.pi/8 + q*math.pi/4
            for i in range((R + 1)*2, int((R + over)/math.cos(math.pi/8)*2)):
                px, pz = round(i/2*math.cos(a)), round(i/2*math.sin(a))
                ys = [Y for Y in range(y + hb, y + hb + 14) if b.get((px, Y, pz), "").startswith(("waxed", "gold"))]
                if ys: b[px, ys[-1], pz] = "ochre_froglight"
        # 八角宫灯
        for q in range(8):
            a = math.pi/8 + q*math.pi/4; rr = (R + over - .6) / math.cos(math.pi/8) - 1.2
            px, pz = round(rr*math.cos(a)), round(rr*math.sin(a))
            ys = [Y for Y in range(y + hb - 1, y + hb + 6) if (px, Y, pz) in b]
            if ys:
                yy = ys[0] - 1
                b[px, yy, pz] = "iron_chain[axis=y]"
                for i, s in enumerate(("gold_block", "red_stained_glass", "shroomlight", "gold_block")):
                    b[px, yy - 1 - i, pz] = s
        y += hb + (5 if t < 6 else 4)
    # 塔刹：相轮层层收束，最后化成一滴光
    y += 1
    for i, r in enumerate((5, 4, 3, 4, 3, 2, 3, 2, 1)):
        b.cylinder((0, y + i, 0), r, 1, "gold_block" if i % 3 else "ochre_froglight")
    b.box((0, y + 9, 0), (0, y + 13, 0), "gold_block")
    b.sphere((0, y + 14, 0), 1, "sea_lantern")
    return b, y + 15


def landmark(w, rng):
    b, h = tower(rng)
    # 倒悬之地：底面是倒长的雪松与灯，顶面反而成了一座正立的雪山
    R = 46; nr = np.random.default_rng(5)
    n = noise2(128, 11, nr)*.7 + noise2(128, 5, nr)*.3
    for x in range(-R - 4, R + 5):
        for z in range(-R - 4, R + 5):
            rr = math.hypot(x, z) + (n[x + 60, z + 60] - .5) * 9
            if rr < R:
                e = 1 - rr / R
                top = 3 + 78 * e ** 1.5 * (.45 + 1.1 * n[x + 60, z + 60])
                for y in range(int(top) + 1):
                    s = "stone" if y < top - 2 or n[x+60, z+60] < .4 else "snow_block"
                    w.set(x, ISLE_Y + y, z, s if y else "snow_block")
    for _ in range(26):
        a, r = rng.random()*2*math.pi, rng.uniform(37, 41)
        w.stamp(spruce(rng.randint(6, 9), rng), round(r*math.cos(a)), ISLE_Y - 1, round(r*math.sin(a)), flip=True, keep=True)
    w.stamp(b, 0, ISLE_Y - 1, 0, flip=True)
    return ISLE_Y - 1 - h


def moon(w, rng):
    """除夕是朔日，天上没有月亮。于是小镇自己挂了一轮：二十四盏灯＝二十四节气。"""
    c = np.arange(-RING_R - 6, RING_R + 7)
    for x in c:
        for y in c:
            r = math.hypot(x, y)
            for z in range(-3, 4):
                t = math.hypot(r - RING_R, z)
                if t <= 3.1:
                    inner = r < RING_R - 1 and abs(z) <= 1
                    s = "ochre_froglight" if inner or abs(z) == 0 else "gold_block"
                    w.set(x, RING_Y + y, RING_Z + z, s)
            if abs(r - RING_R + 8) < .75 and (math.degrees(math.atan2(y, x)) % 15) > 4:
                w.set(x, RING_Y + y, RING_Z, "shroomlight")
    for k in range(24):
        a = 2*math.pi*k/24
        x, y = round((RING_R)*math.cos(a)), round(RING_Y + RING_R*math.sin(a))
        if y < 70: continue
        r = 5 if k % 6 == 0 else 4
        ball = Blueprint(); ball.sphere((0, 0, 0), r, "red_stained_glass", True)
        ball.sphere((0, 0, 0), r - 2, "shroomlight")
        for i in range(-r, r + 1):          # 灯笼的竹骨
            q = round(math.sqrt(r*r - i*i))
            for p in ((q, i, 0), (-q, i, 0), (0, i, q), (0, i, -q)): ball[p] = "red_concrete"
        ball.cylinder((0, r, 0), 2, 1, "gold_block"); ball.cylinder((0, -r, 0), 2, 1, "gold_block")
        ball.box((0, -r - 5, 0), (0, -r - 1, 0), "red_wool")
        w.stamp(ball, x, y, RING_Z)
    # 一枝老梅沿着月轮攀上去
    for side, a0, a1 in ((1, -78, 28), (-1, -78, 62)):
        for i in range(260):
            f = i / 259; a = math.radians(a0 + (a1 - a0)*f)
            rr = RING_R + 5 + 3*math.sin(f*17); th = 2.6*(1 - f) + .6
            X, Y, Z = side*rr*math.cos(a), RING_Y + rr*math.sin(a), RING_Z + 3*math.cos(f*13)
            for dx in range(-3, 4):
                for dy in range(-3, 4):
                    for dz in range(-3, 4):
                        if dx*dx + dy*dy + dz*dz <= th*th and Y + dy > 60:
                            w.set(round(X + dx), round(Y + dy), round(Z + dz), "dark_oak_wood")
            if i % 9 == 4 and f > .12:
                L = rng.uniform(4, 11); t = rng.uniform(-1, 1)
                ex, ey, ez = X + side*L*math.cos(a + t), Y + L*math.sin(a + t), Z + rng.uniform(-6, 6)
                tw = Blueprint(); tw.line(tuple(map(round, (X, Y, Z))), tuple(map(round, (ex, ey, ez))), "dark_oak_wood")
                w.stamp(tw, 0, 0, 0, keep=True)
                blossom(w, ex, ey, ez, rng.uniform(2.2, 4.2), rng)


def blossom(w, x, y, z, r, rng):
    R = math.ceil(r)
    for a in range(-R, R + 1):
        for b in range(-R, R + 1):
            for c in range(-R, R + 1):
                if a*a + 1.5*b*b + c*c <= r*r*rng.uniform(.6, 1.1):
                    q = rng.random()
                    w.set(round(x) + a, round(y) + b, round(z) + c,
                          "pearlescent_froglight" if q < .05 else "pink_wool" if q < .15 else "cherry_leaves[persistent=true]", True)


def sky(w, d, rng, isles):
    lamp = Blueprint()
    lamp.box((-1, 0, -1), (1, 3, 1), "orange_stained_glass"); lamp.box((0, 0, 0), (0, 2, 0), "shroomlight")
    lamp.box((-1, 3, -1), (1, 3, 1), "red_stained_glass")
    for k in range(76):                      # 双螺旋天灯：旧岁一股，新岁一股
        f = (k // 2) / 37; a = f*4.2*math.pi + (k % 2)*math.pi
        r = 52 - 10*f + 3*math.sin(9*f)
        w.stamp(lamp, round(r*math.cos(a)), round(70 + 172*f), round(r*math.sin(a)), keep=True)
    for _ in range(40):                      # 散灯要少，并且让开六座岛
        a, r = rng.random()*2*math.pi, rng.uniform(70, 165)
        p = round(r*math.cos(a)), rng.randint(125, 255), round(r*math.sin(a))
        if all(math.hypot(p[0] - c[0], p[2] - c[2]) > 40 or not -34 < p[1] - c[1] < 82 for c in isles): w.stamp(lamp, *p, keep=True)
    G = math.pi*(3 - math.sqrt(5))           # 黄金角：让弹幕均匀铺满球面
    for fw in d["fireworks"]:
        X, Y, Z = fw["pos"]; R = fw["radius"]; core, tail = fw["colors"]; pts = []
        if fw["pattern"] == "sphere":
            N = 110
            for i in range(N):
                u = 1 - 2*(i + .5)/N; q = math.sqrt(1 - u*u)
                pts.append((q*math.cos(G*i), u, q*math.sin(G*i)))
        elif fw["pattern"] == "rose":
            for i in range(200):
                t = 2*math.pi*i/200; q = .35 + .65*abs(math.cos(fw.get("petals", 5)*t/2))
                pts.append((q*math.cos(t), q*math.sin(t), .25*math.sin(3*t)))
        else:
            for k, tilt in enumerate((.0, 1.05, 2.1)):
                for i in range(54):
                    t = 2*math.pi*i/54; x, y, z = math.cos(t), .35*math.sin(t), math.sin(t)
                    pts.append((x*math.cos(tilt) - y*math.sin(tilt), x*math.sin(tilt) + y*math.cos(tilt), z))
        for i, (x, y, z) in enumerate(pts):
            for f, s in ((1, core), (.9, tail), (.8, tail), (.55, core if i % 3 == 0 else None), (.3, core if i % 5 == 0 else None)):
                if s: w.set(round(X + R*f*x), round(Y + R*f*y - 2*f*f), round(Z + R*f*z), s, True)


# ---------------------------------------------------------------- 小镇
def spruce(h, rng):
    b = Blueprint(); b.box((0, 0, 0), (0, h, 0), "spruce_log")
    for y in range(2, h + 2):
        r = (h + 2 - y) * .42 * (1 if y % 2 else .65)
        for x in range(-4, 5):
            for z in range(-4, 5):
                if x*x + z*z <= r*r + .4 and (x or z or y > h):
                    b[x, y, z] = "spruce_leaves[persistent=true]"
                    if (x, y + 1, z) not in b and rng.random() < .75: b[x, y + 1, z] = "snow[layers=2]"
    b[0, h + 2, 0] = "snow_block"
    return b


def house(W, D, floors, rng, shop=False):
    b = Blueprint(); wall = rng.choice(["white_terracotta", "smooth_quartz", "calcite", "white_concrete"])
    b.box((-W - 1, -9, -D - 1), (W + 1, 0, D + 1), "stone_bricks")
    b.box((-W, 1, -D), (W, 14 + 6*floors, D), "air")
    y = 0
    for f in range(floors):
        w_, d_ = W - f*2, D - f*2
        for x in range(-w_, w_ + 1):
            for z in range(-d_, d_ + 1):
                b[x, y, z] = "spruce_planks"
                ex, ez = abs(x) == w_, abs(z) == d_
                if not (ex or ez): continue
                pil = (ex and ez) or (ez and (x + w_) % 4 == 0) or (ex and (z + d_) % 4 == 0)
                for q in range(1, 6):
                    if pil: s = "stripped_mangrove_log[axis=y]"
                    elif q == 5: s = "red_nether_bricks"
                    elif q == 1: s = "dark_oak_planks"
                    elif q in (2, 3, 4) and (ez and (z > 0 or f)) : s = "yellow_stained_glass" if q != 4 else "orange_stained_glass"
                    elif q == 3 and ex: s = "yellow_stained_glass"
                    else: s = wall
                    b[x, y + q, z] = s
        for x in range(-w_ + 2, w_ - 1, 4):
            b[x, y + 5, 0] = "shroomlight"; b[x, y + 5, d_ - 2] = "shroomlight"
        if f == 0:
            b.box((-1, 1, D), (1, 4, D), "air") if W % 4 else b.box((-1, 1, D), (1, 3, D), "air")
            b[0, 5 if W % 4 else 4, D + 1] = "red_wall_banner[facing=south]"
            for s in (-2, 2):
                b[s, 4, D + 1] = "red_wall_banner[facing=south]"; b[s, 3, D] = "red_concrete"; b[s, 2, D] = "red_concrete"; b[s, 1, D] = "red_concrete"; b[s, 4, D] = "red_concrete"
            b[0, 0, D + 2] = "stone_brick_slab[type=top]"
        last = f == floors - 1
        over = 3
        X, Z = w_ + over, d_ + over
        if last:
            h = b.roof((0, y + 6, 0), (w_, d_), over, "deepslate_tiles", None, .8, rise=1.3, rng=rng)
            m = max(h.values()); ry = y + 7 + int(m)
            L = max(0, X - Z)
            b.box((-L - 1, ry, 0), (L + 1, ry, 0), "polished_blackstone_bricks")
            for s in (-1, 1): b[s*(L + 2), ry, 0] = "polished_blackstone_bricks"; b[s*(L + 2), ry + 1, 0] = "gold_block"
        else:
            b.roof((0, y + 5, 0), (w_, d_), over, "deepslate_tiles", None, .8, rise=.55, rng=rng)
            y2 = y + 6
            b.box((-w_ + 2, y2, -d_ + 2), (w_ - 2, y2 + 6, d_ - 2), "air")
        for sx in (-1, 1):                    # 檐角灯笼
            for sz in (-1, 1):
                x, z = sx*(X - 1), sz*(Z - 1)
                ys = [q for q in range(y + 5, y + 11) if (x, q, z) in b and not b[x, q, z].startswith(("snow", "air"))]
                if ys:
                    b[x, ys[0] - 1, z] = "iron_chain[axis=y]"; b[x, ys[0] - 2, z] = "lantern[hanging=true]"
        y += 6
    # 屋里：一桌年夜饭，椅子拉开着；靠墙是年货
    for x in (-1, 0, 1): b[x, 1, -D + 2] = "dark_oak_slab[type=top]"
    b[0, 2, -D + 2] = "red_candle[candles=3,lit=true]"; b[-1, 2, -D + 2] = "cake"
    b[-2, 1, -D + 2] = "spruce_stairs[facing=west]"; b[2, 1, -D + 2] = "spruce_stairs[facing=east]"
    b[-W + 1, 1, -D + 1] = "barrel[facing=up]"; b[W - 1, 1, -D + 1] = rng.choice(["decorated_pot", "bookshelf", "red_wool"])
    if shop:                                  # 年货摊
        for x in range(-W, W + 1):
            for z in range(D + 1, D + 4):
                b[x, 5 if z < D + 3 else 4, z] = "red_wool" if x % 2 else "yellow_wool"
        b.box((-W, -9, D + 2), (W, 0, D + 3), "stone_bricks"); b.box((-W, 1, D + 2), (W, 3, D + 3), "air")
        for x in (-W, W): b.box((x, 1, D + 3), (x, 3, D + 3), "spruce_fence")
        for x in range(-W + 1, W, 2):
            if abs(x) > 1: b[x, 1, D + 2] = rng.choice(["barrel", "melon", "hay_block", "pumpkin", "red_wool", "cake"])
    return b


def garland(w, p, q, y0, y1, sag=4):
    n = int(max(abs(p[0]-q[0]), abs(p[1]-q[1]))) or 1
    ax = "x" if abs(p[0]-q[0]) >= abs(p[1]-q[1]) else "z"
    for i in range(n + 1):
        f = i/n; x, z = round(p[0]+(q[0]-p[0])*f), round(p[1]+(q[1]-p[1])*f)
        y = round(y0 + (y1-y0)*f - sag*4*f*(1-f))
        w.set(x, y, z, f"iron_chain[axis={ax}]", True)
        if i % 3 == 1:
            w.set(x, y, z, "red_wool"); w.set(x, y - 1, z, "lantern[hanging=true]", True)


def gate(w, rng):
    """五楼六柱的彩绘牌楼：没有字，靠斗拱、彩画和层层屋檐说话。"""
    b = Blueprint(); ph = rng.random()*9; sn = lambda x, z: max(0, .5 + .5*math.sin(x*.45 + ph)*math.cos(z*.8 + x*.2) - .35)
    def bay(cx, half, beam, over):
        """一间：上下两道彩画额枋，中间镂空花板，上面斗拱托屋顶。"""
        for x in range(-half, half + 1):
            f = abs(x)/half
            for y, k in ((beam, 0), (beam + 6, 1)):
                m = "gold_block" if abs(x) == half or .55 < f < .62 else "blue_concrete" if f < .55 and (x + k) % 6 else "gold_block" if f < .55 else "cyan_concrete"
                b.box((cx + x, y, -1), (cx + x, y, 1), "gold_block"); b.box((cx + x, y + 1, -1), (cx + x, y + 1, 1), m); b.box((cx + x, y + 2, -1), (cx + x, y + 2, 1), "gold_block" if abs(x) % 4 == 0 else "blue_terracotta" if f < .6 else "green_terracotta")
            for y in range(beam + 3, beam + 6): b[cx + x, y, 0] = "gold_block" if (x + y) % 3 == 0 else "red_stained_glass" if (x - y) % 3 else "gold_block"
            for s_ in (-1, 1): b[cx + x, beam + 4, s_] = "air"
        arch.dougong(b, cx, beam + 9, 0, half, 1); arch.dougong(b, cx, beam + 11, 0, half + 1, 2)
        for x in range(-half, half + 1): b.box((cx + x, beam + 10, -1), (cx + x, beam + 10, 1), "red_concrete")
        return arch.xieshan(b, cx, beam + 12, 0, half + 1, 2, over, half + 1, "waxed_cut_copper", "gold_block", rise=.62, lift=3.4, snow=sn, wall="red_concrete")
    cols = ((9, 24), (24, 17), (37, 11))
    for x, h in cols:
        for s in (-1, 1):
            b.box((s*x - 2, -6, -3), (s*x + 2, 1, 3), "polished_diorite"); b.box((s*x - 2, 2, -3), (s*x + 2, 2, 3), "chiseled_stone_bricks"); b.box((s*x - 1, 3, -2), (s*x + 1, 4, 2), "polished_diorite")   # 夹杆石
            b.box((s*x - 1, 5, -1), (s*x + 1, h + 9, 1), "red_concrete")
            for k in (-1, 1):
                b[s*x + k, 5, 2] = b[s*x + k, 5, -2] = "gold_block"
                for y in range(6, h - 2): b[s*x + k, y, -1] = b[s*x + k, y, 1] = "red_nether_bricks" if y % 6 else "gold_block"      # 柱棱
    bay(-30, 6, 11, 4); bay(30, 6, 11, 4); bay(-16, 7, 17, 4); bay(16, 7, 17, 4); r = bay(0, 9, 24, 5)
    # 正脊当中的宝珠与火焰，檐下一排大红宫灯
    b.sphere((0, r + 4, 0), 2, "ochre_froglight"); b.box((0, r + 7, 0), (0, r + 8, 0), "gold_block")
    for s in (-1, 1): b[s*3, r + 3, 0] = b[s*3, r + 4, 0] = b[s*4, r + 2, 0] = "gold_block"
    for x, y, q in ((0, 17, 3), (-5, 19, 2), (5, 19, 2), (-16, 11, 2), (16, 11, 2), (-30, 6, 2), (30, 6, 2)):
        b.sphere((x, y, 0), q, "red_stained_glass", True); b.sphere((x, y, 0), q - 1, "shroomlight"); b[x, y + q, 0] = b[x, y - q, 0] = "gold_block"
        for i in range(-q, q + 1): k = round(math.sqrt(q*q - i*i)); b[x + k, y + i, 0] = b[x - k, y + i, 0] = b[x, y + i, k] = b[x, y + i, -k] = "red_concrete"
        for y2 in range(y + q + 1, y + 9):
            if (x, y2, 0) in b: break
            b[x, y2, 0] = "iron_chain[axis=y]"
        for k in range(1, q + 2): b[x, y - q - k, 0] = "red_wool"
    for x, y in ((0, 34), (-16, 27), (16, 27), (-30, 21), (30, 21), (-9, 14), (9, 14)):
        for z in (-5, 5): b.setdefault((x, y, z), "light[level=13]")
    w.stamp(b, 0, GROUND + 1, 134)


def knot(u, v):
    """中国结：斜置的编织方格，外圈八个耳翼。"""
    a, c = u + v, u - v; m = max(abs(a), abs(c))
    if m <= 8: return (a % 4 == 0) != (c % 4 == 0) or m == 8 or (a % 4 == 0 and (c//4) % 2 == 0)
    for i in range(8):
        t = i*math.pi/4; q = 6.6 if i % 2 == 0 else 6.2; e = math.hypot(u - q*math.cos(t)*1.12, v - q*math.sin(t)*1.12)
        if 1.1 < e <= 2.3: return True
    return False


def plum(u, v):
    r = math.hypot(u, v); a = math.atan2(v, u) + math.pi/2
    return abs(r - 7.2*(.62 + .38*abs(math.cos(2.5*a)))) < .95 or r < 1.6 or (2.4 < r < 4.6 and abs(math.sin(2.5*a)) > .93)


def cloud(u, v):
    """如意云头：左右两个回卷。"""
    for s in (-1, 1):
        x, y = u*s - 3.6, v - .6; r = math.hypot(x, y); a = math.atan2(y, x)
        if r < 4.2 and abs(r - (1 + .52*((a + math.pi) % (2*math.pi)))) < .62: return True
    return abs(v - 5.2 + .13*u*u*.5) < .8 and abs(u) < 5 or abs(v + 5) < .7 and abs(u) < 7


def scroll(w, x0, z0, H=124):
    """通天织锦：暗红地，回纹金边，结、梅、云三种团花交替。"""
    b = Blueprint(); y0 = 82; W = 12
    for y in range(H + 1):
        for x in range(-W, W + 1):
            e = min(W - abs(x), y, H - y); t = (y if W - abs(x) < min(y, H - y) else x) % 6
            fret = e in (1, 2, 3) and ((e == 1) or (e == 3 and t in (0, 1, 2, 3)) or (e == 2 and t in (0, 3)))
            m = "red_concrete" if (x//2 + y//2) % 2 else "red_terracotta" if e > 4 else "red_concrete"
            if e == 0: m = "gold_block"
            elif fret: m = "ochre_froglight" if e == 1 and t == 0 else "gold_block"
            b[x, y, 0] = m
    n = 5; step = (H - 8)/n
    for i in range(n):
        cy = round(H - 4 - step*(i + .5)); f = (knot, plum, cloud)[i % 3]
        for u in range(-9, 10):
            for v in range(-10, 11):
                if abs(u) <= 8 and f(u, v): b[u, cy + v, 0] = "ochre_froglight" if f is not knot or (u + v) % 3 else "gold_block"
        if i < n - 1:
            yy = round(cy - step/2)
            for u in range(-6, 7): b[u, yy, 0] = "gold_block" if u % 2 == 0 or abs(u) < 2 else b[u, yy, 0]
    for y in (-2, H + 2):
        b.box((-W - 3, y - 1, -1), (W + 3, y + 1, 1), "stripped_dark_oak_log[axis=x]")
        for s in (-1, 1): b.box((s*(W + 3), y - 2, -2), (s*(W + 5), y + 2, 2), "gold_block"); b.sphere((s*(W + 7), y, 0), 1, "red_concrete")
    for x in range(-W, W + 1, 3):                                       # 流苏
        for k in range(5 + 3*(x % 2) + (6 if x == 0 else 0)): b[x, -4 - k, 0] = "gold_block" if k == 0 else "red_wool"
    w.stamp(b, x0, y0, z0)


def run_ops(ops):
    """执行地块 DSL（模型写的就是这个）。范围 21×21×26，超界直接报错。"""
    b = Blueprint(); pt = lambda v: tuple(int(i) for i in v)
    for i, o in enumerate(ops):
        try:
            k, s = o["op"], o["block"]; props(s)
            if k == "box": b.box(pt(o["from"]), pt(o["to"]), s)
            elif k == "line": b.line(pt(o["from"]), pt(o["to"]), s)
            elif k == "set": b[pt(o["at"])] = s
            elif k in ("cylinder", "sphere") and not 0 < int(o["radius"]) <= 12: raise ValueError("radius 需在 1..12")
            elif k == "cylinder": b.cylinder(pt(o["at"]), int(o["radius"]), min(26, int(o["height"])), s, o.get("hollow", False))
            elif k == "sphere": b.sphere(pt(o["at"]), int(o["radius"]), s, o.get("hollow", False))
            elif k == "roof":
                if max(o["half"]) + int(o["overhang"]) > 10: raise ValueError("half+overhang 不能超过 10")
                b.roof(pt(o["at"]), pt(o["half"]), int(o["overhang"]), s, None, .5, rng=random.Random(i))
            else: raise ValueError(f"未知 op {k}")
            if len(b) > 21*21*32: raise ValueError("方块太多")
        except (KeyError, TypeError, IndexError) as e:
            raise ValueError(f"第 {i} 条指令缺字段或类型不对: {e!r}") from e
        except ValueError as e:
            raise ValueError(f"第 {i} 条指令: {e}") from e
    bad = [p for p in b if abs(p[0]) > 10 or abs(p[2]) > 10 or not 0 <= p[1] <= 28]
    if bad: raise ValueError(f"超出地块范围(|x|,|z|<=10, 0<=y<=28)，例如 {bad[0]}")
    return b


def town(w, d, H, street, rng):
    ht = lambda x, z: int(H[int(x) + HALF, int(z) + HALF])
    used = np.zeros_like(street); used |= street
    c = np.arange(-HALF, HALF); X, Z = np.meshgrid(c, c, indexing="ij")
    def claim(x, z, a, b_, test=True):
        s = np.s_[x - a + HALF:x + a + 1 + HALF, z - b_ + HALF:z + b_ + 1 + HALF]
        if test and used[s].any(): return False
        used[s] = True; return True
    plots = {"NE": (1, -1), "NW": (-1, -1), "SE": (1, 1), "SW": (-1, 1)}
    for name, (sx, sz) in plots.items():      # 斜街尽头四块地，留给模型设计
        x, z = sx*82, sz*82; claim(x, z, 11, 11, False); y = ht(x, z)
        base = Blueprint(); base.box((-11, -10, -11), (11, 0, 11), "stone_bricks"); base.box((-11, 1, -11), (11, 30, 11), "air")
        for a in (-11, 11):
            for b_ in range(-11, 12, 11):
                if b_: base[a, 1, b_] = "stone_brick_wall"; base[a, 2, b_] = "lantern"
        w.stamp(base, x, y, z)
        if name in d["plots"]: w.stamp(run_ops(d["plots"][name]["ops"]), x, y + 1, z)
    # 北祠堂、东钟楼、西戏台
    big = [(0, -116, 14, 8, 3, 0), (116, 0, 9, 9, 3, 1), (-116, 0, 12, 8, 2, 3)]
    for x, z, a, b_, f, q in big:
        r = (b_, a) if q % 2 else (a, b_)
        claim(x, z, r[0] + 4, r[1] + 4, False)
        w.stamp(house(a, b_, f, rng), x, ht(x, z) + 1, z, {0: 0, 1: 1, 3: 3}[q])
    count = 0
    for _ in range(9000):
        a = rng.random()*2*math.pi; r = rng.uniform(84, 124)
        x, z = round(r*math.cos(a)), round(r*math.sin(a))
        W, D = rng.choice([(4, 3), (5, 4), (6, 4), (6, 5), (8, 5)])
        q = (0 if z < 0 else 2) if abs(z) > abs(x) else (3 if x > 0 else 1)
        # 朝向湖心：北侧朝南、东侧朝西……
        q = {0: 0, 2: 2, 3: 1, 1: 3}[q]
        ew = q % 2
        if not claim(x, z, (D if ew else W) + 3, (W if ew else D) + 3): continue
        w.stamp(house(W, D, rng.choice([1, 1, 2, 2, 3]) if W > 4 else 1, rng, rng.random() < .35), x, ht(x, z), z, q)
        count += 1
    # 湖岸：灯柱、串灯、红梅
    N = 40; posts = []
    for k in range(N):
        a = 2*math.pi*(k + .5)/N; x, z = round(66*math.cos(a)), round(66*math.sin(a))
        for y in range(1, 7): w.set(x, GROUND + y, z, "stripped_mangrove_log[axis=y]" if y < 6 else "gold_block")
        posts.append((x, z))
    for k in range(N):
        if k != N//4 - 1 + 0 or True: garland(w, posts[k], posts[(k + 1) % N], GROUND + 6, GROUND + 6, 1.4)
    for k in range(20):
        a = 2*math.pi*k/20 + .08; x, z = round(77*math.cos(a)), round(77*math.sin(a))
        if abs(x) < 9 and z > 0: continue
        y = ht(x, z); t = Blueprint(); e = (rng.randint(-2, 2), 6, rng.randint(-2, 2)); t.line((0, 0, 0), e, "dark_oak_wood")
        w.stamp(t, x, y + 1, z); blossom(w, x + e[0], y + 8, z + e[2], 3.6, rng); blossom(w, x + e[0] + 2, y + 6, z + e[2] - 2, 2.4, rng)
    for q in range(8):                        # 街道上空的灯河
        t = q*math.pi/4
        for r in range(84, 126, 9):
            o = 7 if q == 2 else 4
            p1 = (r*math.cos(t) - o*math.sin(t), r*math.sin(t) + o*math.cos(t)); p2 = (r*math.cos(t) + o*math.sin(t), r*math.sin(t) - o*math.cos(t))
            y = ht(r*math.cos(t), r*math.sin(t)) + 9
            for p in (p1, p2):
                for yy in range(ht(*map(round, p)) + 1, y + 1): w.set(round(p[0]), yy, round(p[1]), "stripped_mangrove_log[axis=y]", True)
            garland(w, tuple(map(round, p1)), tuple(map(round, p2)), y, y, 1.5)
    # 山上的雪松
    trees = 0
    for _ in range(2600):
        a = rng.random()*2*math.pi; r = rng.uniform(80, 168); x, z = round(r*math.cos(a)), round(r*math.sin(a))
        if z > 0 and abs(x) < 46 and r > 118: continue
        if used[x - 3 + HALF:x + 4 + HALF, z - 3 + HALF:z + 4 + HALF].any(): continue
        used[x - 2 + HALF:x + 3 + HALF, z - 2 + HALF:z + 3 + HALF] = True
        w.stamp(spruce(rng.randint(6, 13), rng), x, ht(x, z) + 1, z, keep=True); trees += 1
    # 九曲桥：走一步拐一步，正好每一折都换个角度看倒影
    pts = [(0, 63), (0, 56), (9, 56), (9, 47), (-9, 47), (-9, 37), (9, 37), (9, 27), (-9, 27), (-9, 18), (0, 18), (0, 8)]
    deck = set()
    for (x1, z1), (x2, z2) in zip(pts, pts[1:]):
        for x in range(min(x1, x2) - 1, max(x1, x2) + 2):
            for z in range(min(z1, z2) - 1, max(z1, z2) + 2): deck.add((x, z))
    for x in range(-9, 10):
        for z in range(-9, 10):
            if math.hypot(x, z) <= 9.3: deck.add((x, z))
    for x, z in deck:
        plaza = math.hypot(x, z) <= 9.3
        w.set(x, GROUND, z, ("gold_block" if math.hypot(x, z) > 8.3 else "red_nether_bricks") if plaza else "spruce_planks")
        if not plaza:
            for i, k in ((1, 0), (-1, 0), (0, 1), (0, -1)):
                p = (x + i, z + k)
                if p not in deck and math.hypot(*p) < 62:
                    w.set(*(p[0], GROUND, p[1]), "red_nether_bricks"); w.set(p[0], GROUND + 1, p[1], "crimson_fence")
                    if (p[0] + p[1]) % 6 == 0: w.set(p[0], GROUND + 2, p[1], "lantern")
    # 湖心：接住那一滴光
    w.set(0, GROUND, 0, "sea_lantern")
    for q in range(8):
        a = q*math.pi/4 + math.pi/8; x, z = round(7*math.cos(a)), round(7*math.sin(a))
        w.set(x, GROUND + 1, z, "polished_blackstone_wall"); w.set(x, GROUND + 2, z, "lantern")
    # 河灯
    for k in range(90):
        r = 14 + 44*math.sqrt((k + .5)/90); a = k*math.pi*(3 - math.sqrt(5)); x, z = round(r*math.cos(a)), round(r*math.sin(a))
        if (x, z) in deck or w.a[x + HALF, GROUND - Y0, z + HALF]: continue
        w.set(x, GROUND, z, "pink_carpet" if k % 3 else "lily_pad", True)
        if k % 3 == 0: continue
        w.set(x, GROUND, z, "shroomlight" if k % 3 == 1 else "pearlescent_froglight")
        w.set(x, GROUND + 1, z, "pink_carpet")
    return count, trees


def build(d):
    rng = random.Random(d.get("seed", 26)); w = World()
    H, street = terrain(w, d.get("seed", 26)); lakebed(w, d["lake_char"])
    moon(w, rng); tip = landmark(w, rng); n = town(w, d, H, street, rng)
    gate(w, rng); scroll(w, 118, -72); scroll(w, -118, -72)
    isles = islands.place(w, Blueprint)
    sky(w, d, rng, isles)
    for y in range(GROUND + 1, tip): w.set(0, y, 0, "end_rod[facing=up]", True)
    print(f"房屋 {n[0]}+3 座, 雪松 {n[1]} 棵, 塔尖 y={tip}, 方块 {np.count_nonzero(w.a):,}, 状态 {len(w.pal)} 种")
    return w


def validate(w, path):
    """拿官方 blocks.json 逐个核对方块名与属性值。"""
    rep = json.loads(Path(path).read_text()); bad = []
    for s in w.pal:
        n, p = props(s); e = rep.get("minecraft:" + n)
        if e is None: bad.append(s); continue
        ok = e.get("properties", {})
        bad += [f"{s}: {k}={v}" for k, v in p.items() if v not in ok.get(k, [])]
    if bad: raise ValueError("26.1.2 不认识的方块: " + "; ".join(bad))


# ---------------------------------------------------------------- 导出
def nbt_str(s): e = s.encode(); return struct.pack(">H", len(e)) + e
def tag(t, name): return bytes([t]) + nbt_str(name)
def ints(name, v): return tag(9, name) + b"\x03" + struct.pack(">i", len(v)) + struct.pack(f">{len(v)}i", *v)


def structure(a, pal):
    ids = np.unique(a); ids = ids[ids > 0]; remap = np.zeros(len(pal), np.int32); remap[ids] = np.arange(len(ids))
    out = b"\x0a" + nbt_str("") + tag(3, "DataVersion") + struct.pack(">i", 4790) + ints("size", a.shape)
    out += tag(9, "palette") + b"\x0a" + struct.pack(">i", len(ids))
    for i in ids:
        n, p = props(pal[i]); out += tag(8, "Name") + nbt_str("minecraft:" + n)
        if p: out += tag(10, "Properties") + b"".join(tag(8, k) + nbt_str(v) for k, v in p.items()) + b"\0"
        out += b"\0"
    P = np.argwhere(a > 0)
    head = tag(9, "pos") + b"\x03" + struct.pack(">i", 3); mid = tag(3, "state")
    dt = np.dtype([("h", f"S{len(head)}"), ("p", ">i4", 3), ("m", f"S{len(mid)}"), ("s", ">i4"), ("e", "u1")])
    # numpy 的 S 类型读出会去尾零，但底层字节保持原样
    rec = np.zeros(len(P), dt); rec["h"] = head; rec["p"] = P; rec["m"] = mid; rec["s"] = remap[a[a > 0]]
    out += tag(9, "blocks") + b"\x0a" + struct.pack(">i", len(P)) + rec.tobytes()
    return gzip.compress(out + tag(9, "entities") + b"\x0a" + struct.pack(">i", 0) + b"\0", 6)


def pack(root):
    root.mkdir(parents=True)
    (root/"pack.mcmeta").write_text(json.dumps({"pack": {"description": "归春乡", "min_format": [101, 1], "max_format": [101, 1]}}, ensure_ascii=False))
    fn = root/"data/chun/function"; fn.mkdir(parents=True)
    tg = root/"data/minecraft/tags/function"; tg.mkdir(parents=True)
    (tg/"load.json").write_text('{"values":["chun:load"]}'); (tg/"tick.json").write_text('{"values":["chun:tick"]}')
    return fn


START = (3, GROUND + 1, 7)                    # 湖心台上的第一块木牌


def sign(pos, rot, l1, l2, hint, cmd):
    t = lambda s, c, e="": '{text:"%s",color:"%s"%s}' % (s, c, e)
    ev = ',click_event:{action:"run_command",command:"%s"}' % cmd if cmd else ""
    msg = ",".join([t(l1, "white", ev), t(l2, "white"), t("", "white"), t(hint, "gold")])
    return "setblock %d %d %d minecraft:spruce_sign[rotation=%d]{is_waxed:1b,front_text:{has_glowing_text:1b,color:\"black\",messages:[%s]}}" % (*pos, rot, msg)


def egg(w):
    """六岛彩蛋：到过就记下一个字；六字集齐，真的月亮回到天上。"""
    F = {}; I = w.isles; tick = []
    for i, s in enumerate(I):
        n = i + 1; x, y, z = s["land"]
        F[f"go{n}"] = [f"tp @s {x} {y} {z} {s['yaw']} -8", "execute at @s run playsound minecraft:block.amethyst_block.chime master @s ~ ~ ~ 1 0.8"]
        F[f"see{n}"] = [f"tag @s add chun.{n}", "title @s times 10 40 20", 'title @s subtitle ""',
                        'title @s title {"text":"%s","color":"gold"}' % s["name"], "function chun:count"]
        x, y, z = s["c"]
        tick.append(f"execute positioned {x} {y} {z} as @a[distance=..36,tag=!chun.{n}] at @s run function chun:see{n}")
    F["go0"] = [f"tp @s 0 {GROUND + 1} 6 180 -20"]
    x, y, z = I[4]["c"]                       # 隙间在南北朝向的岛上，贴近裂口就会被带走
    tick.append(f"execute as @a[x={x - 6},y={y + 3},z={z - 6},dx=12,dy=30,dz=6] run function chun:go6")
    F["count"] = ["scoreboard players set @s chun 0"] + [f"execute if entity @s[tag=chun.{n}] run scoreboard players add @s chun 1" for n in range(1, 7)]
    F["count"] += ['title @s actionbar ["",' + ",".join('{"text":"%s"}' % "·" for _ in ()) + '{"score":{"name":"@s","objective":"chun"},"color":"gold"},{"text":" / 6"}]',
                   "execute if score @s chun matches 6 run schedule function chun:moon 80t"]
    F["moon"] = ["time set 18000", "title @a times 20 100 40", 'title @a subtitle {"text":"抬头看","color":"gray"}',
                 'title @a title {"text":"%s","color":"gold"}' % "".join(s["name"] for s in I), "execute as @a at @s run playsound minecraft:block.bell.resonate master @s ~ ~ ~ 1 0.7"]
    F["reset"] = [f"tag @a remove chun.{n}" for n in range(1, 7)] + ["time set 114000"]
    return F, tick


def signs(w):
    out = [sign(START, 0, "旧岁散成了", "六座岛", "点一下 · 去看", "function chun:go1")]
    for pos, rot, i in w.signs:
        hint, cmd = ("走进去", "") if i == 4 else ("点一下 · 回湖心", "function chun:go0") if i == 5 else ("点一下 · 往前", f"function chun:go{i + 2}")
        out.append(sign(pos, rot, *w.isles[i]["words"], hint, cmd))
    return out


def functions(fn, w):
    F = {
     "load": ["scoreboard objectives add chun dummy", "execute unless score snow chun matches 0..1 run scoreboard players set snow chun 1"],
     "tick": ["execute if score snow chun matches 1 at @a run particle minecraft:snowflake ~ ~10 ~ 22 9 22 0.01 14 force",
              "particle minecraft:end_rod 0 72 0 5 5 5 0.015 1 force",       # 塔下的雪是往上飘的
              "execute if score show chun matches 1.. run function chun:show"],
     "snow": ["scoreboard players set snow chun 1"], "clear": ["scoreboard players set snow chun 0"],
     "midnight": ["scoreboard players set show chun 400", 'title @a title {"text":"归春","color":"gold","bold":true}',
                  'title @a subtitle {"text":"低头看湖","color":"red"}', "fill -40 58 -40 40 58 40 minecraft:ochre_froglight replace minecraft:gold_block",
                  "execute at @a run playsound minecraft:block.bell.use master @a ~ ~ ~ 2 0.6"],
     "show": ["scoreboard players remove show chun 1",
              "execute if score show chun matches 0 run fill -40 58 -40 40 58 40 minecraft:gold_block replace minecraft:ochre_froglight"],
    }
    rng = random.Random(8); cols = [16733525, 16766720, 16738740, 5636095, 16777215]
    for i in range(20):
        a = rng.random()*2*math.pi; r = rng.uniform(66, 100); x, z = round(r*math.cos(a)), round(r*math.sin(a))
        c = rng.sample(cols, 2); sh = rng.choice(["large_ball", "burst", "star", "small_ball"])
        for t in (400 - i*10, 200 - i*10):
            F["show"].append(f"execute if score show chun matches {t - 1} run summon minecraft:firework_rocket {x} 80 {z} {{LifeTime:{rng.randint(28, 44)},FireworksItem:{{id:\"minecraft:firework_rocket\",count:1,components:{{\"minecraft:fireworks\":{{explosions:[{{shape:\"{sh}\",colors:[I;{c[0]}],fade_colors:[I;{c[1]}],has_trail:true,has_twinkle:true}}]}}}}}}}}")
    E, t = egg(w); F.update(E); F["tick"] += t
    for k, v in F.items(): (fn/f"{k}.mcfunction").write_text("\n".join(v) + "\n")


def export(w, out):
    shutil.rmtree(out, ignore_errors=True)
    functions(pack(out/"chun"), w)                 # 随存档走的互动包
    fn = pack(out/"chun_build")                  # 只在烘焙存档时用
    shutil.rmtree(out/"chun_build/data/minecraft")
    st = out/"chun_build/data/chun/structure"; st.mkdir(parents=True); place = []
    for y in range(NY - 48, -1, -48):
        for x in range(0, 2*HALF, 48):
            for z in range(0, 2*HALF, 48):
                a = w.a[x:x+48, y:y+48, z:z+48]
                if a.any():
                    n = f"p{x//48}_{y//48}_{z//48}"; (st/f"{n}.nbt").write_bytes(structure(a, w.pal))
                    place.append(f"place template chun:{n} {x - HALF} {y + Y0} {z - HALF}")
    # 放两遍：第一遍时灯笼的挂点可能还在隔壁没放下的结构里
    (fn/"build.mcfunction").write_text("\n".join(place * 2 + signs(w)) + "\n")
    np.savez_compressed(out/"world.npz", a=w.a, pal=np.array(w.pal))
    print(f"结构 {len(place)} 块 -> {out}")


if __name__ == "__main__":
    p = argparse.ArgumentParser(); p.add_argument("--design", default=HERE/"design.json"); p.add_argument("--out", type=Path, default=HERE/"build")
    p.add_argument("--blocks", default=HERE/"blocks.json", help="官方 --reports 生成的 blocks.json")
    a = p.parse_args(); w = build(json.loads(Path(a.design).read_text()))
    if Path(a.blocks).exists(): validate(w, a.blocks)
    else: print("! 没有 blocks.json，跳过方块校验")
    export(w, a.out)
