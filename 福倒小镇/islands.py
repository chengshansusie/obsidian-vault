"""环岛彩蛋：六座岛，一岛一事，顺时针连读「愿春归时见月」。

局部坐标：岛前沿的落脚处地面为 y=0，+z 朝向湖心。每座岛先有地形和轮廓，再摆唯一的主角。
"""
import math, random
import numpy as np

LAND, SIGN = (0, 19), (3, 17)        # 落脚点、木牌 (x, z)
ORBIT = 132
# 名, 角度(东=0°, 顺时针), 高度, 朝向 q(0南 1西 2北 3东), 木牌两行
SPEC = [
    ("愿", 60, 148, 2, ("赛钱箱是空的", "愿望倒是挂满了")),
    ("春", 120, 156, 2, ("有一枝", "从来不开")),
    ("归", 180, 164, 3, ("末班车到了", "门还开着")),
    ("时", 240, 172, 0, ("差五分零点", "谁把它停住了")),
    ("见", 300, 180, 0, ("别盯着看", "它也在看你")),
    ("月", 0, 188, 1, ("原来掉在这儿", "年糕还没捣完")),
]
GOLDEN = math.pi*(3 - math.sqrt(5))


def center(i):
    a = math.radians(SPEC[i][1]); return round(ORBIT*math.cos(a)), SPEC[i][2], round(ORBIT*math.sin(a))


def turn(x, z, q):
    for _ in range(q % 4): x, z = -z, x
    return x, z


def smooth(t):
    t = min(1, max(0, t)); return t*t*(3 - 2*t)


class Noise:
    """二维值噪声，0..1；相邻方块取值连续，纹理才会成片而不是撒点。"""
    def __init__(self, seed): self.g = np.random.default_rng(seed).random((64, 64))
    def __call__(self, x, z, cell):
        x, z = x/cell + 31.3, z/cell + 17.7; i, j = math.floor(x), math.floor(z); u, v = smooth(x - i), smooth(z - j); g = self.g
        a, b, c, d = g[i % 64, j % 64], g[(i+1) % 64, j % 64], g[i % 64, (j+1) % 64], g[(i+1) % 64, (j+1) % 64]
        return (a*(1-u) + b*u)*(1-v) + (c*(1-u) + d*u)*v


def rock(n, x, y, z):
    """按层理和成片噪声选石头：上层偏灰，越往下越深。"""
    v = n(x + y*.35, z - y*.35, 4.5) + (n(x, z, 9) - .5)*.6; s = y + 5*n(x, z, 12)
    if s < -16: return "deepslate" if v < .55 else "cobbled_deepslate" if v < .8 else "tuff"
    if s < -6: return "tuff" if v < .4 else "stone" if v < .7 else "cobbled_deepslate"
    return "stone" if v < .5 else "andesite" if v < .72 else "cobblestone" if v < .85 else "tuff"


class Isle:
    def __init__(self, b, seed, R, height, split=None):
        self.b, self.rng, self.n = b, random.Random(seed), Noise(seed); n, rng = self.n, self.rng; self.h = {}
        W = R + 6
        for x in range(-W, W + 1):
            for z in range(-W, W + 1):
                a = math.atan2(z, x); r = math.hypot(x, z)
                edge = R*(.80 + .34*n(6*math.cos(a), 6*math.sin(a), 3.2)) + 1.6*(n(x, z, 2.2) - .5)
                if abs(x) < 6 and z > 0: edge = max(edge, 21.5)
                if r > edge or (split and split(x, z)): continue
                self.h[x, z] = (height(x, z, n), 1 - r/edge)
        spikes = [(rng.uniform(-.55, .55)*R, rng.uniform(-.55, .55)*R, rng.uniform(.28, .5)*R, rng.uniform(11, 24)) for _ in range(7)] + [(0, 0, .8*R, 20)]
        H = {p: math.floor(v[0] + .5) for p, v in self.h.items()}
        for (x, z), (_, f) in self.h.items():
            deep = 2 + 7*f**.6 + max(0, *(D*(1 - math.hypot(x - sx, z - sz)/sr)**1.15 if math.hypot(x - sx, z - sz) < sr else 0 for sx, sz, sr, D in spikes)) + 2.4*(n(x, z, 2) - .5)
            y1 = H[x, z]; drop = max([y1 - H.get((x+i, z+k), y1 - 1) for i, k in ((1, 0), (-1, 0), (0, 1), (0, -1))])
            for y in range(-int(deep), y1 + 1): b[x, y, z] = rock(n, x, y, z)
            if drop < 3 or n(x, z, 3) > .62:
                b[x, y1, z] = "snow_block"
                if n(x, z, 3.5) > .45 and f > 0: b[x, y1 - 1, z] = "snow_block"
        self.h = H; self.used = set()
        for k in range(5):                                             # 伴飞的碎岩
            a = rng.uniform(0, 6.28); r = R*rng.uniform(1.02, 1.2); s = rng.uniform(1.3, 2.9)
            if abs(math.cos(a)*r) < 9 and math.sin(a) > 0: continue
            self.boulder(r*math.cos(a), rng.uniform(-15, 3), r*math.sin(a), s)

    def boulder(self, x, y, z, s, snow=True, mat=None):
        m = math.ceil(s) + 1
        for i in range(-m, m + 1):
            for k in range(-m, m + 1):
                ys = [j for j in range(-m*2, m + 1) if math.sqrt(i*i + (j*(1.25 if j > 0 else .7))**2 + k*k) <= s*(.8 + .4*self.n(x + i + j, z + k - j, 2))]
                for j in ys: self.b.setdefault((round(x) + i, round(y) + j, round(z) + k), "snow_block" if snow and j == ys[-1] else mat or rock(self.n, x + i, j - 4, z + k))

    def y(self, x, z): return self.h.get((round(x), round(z)), 0)

    def path(self, pts, w=1.4):
        """沿折线铺一条被雪半掩的石路，高度跟着地形走。"""
        for (x0, z0), (x1, z1) in zip(pts, pts[1:]):
            n = int(math.dist((x0, z0), (x1, z1))*2) + 1
            for i in range(n + 1):
                cx, cz = x0 + (x1 - x0)*i/n, z0 + (z1 - z0)*i/n
                for x in range(math.floor(cx - w), math.ceil(cx + w) + 1):
                    for z in range(math.floor(cz - w), math.ceil(cz + w) + 1):
                        if (x, z) in self.h and math.hypot(x - cx, z - cz) <= w + .3 and self.n(x, z, 1.7) > .18:
                            v = self.n(x, z, 2.5); self.b[x, self.y(x, z), z] = "stone_bricks" if v < .5 else "polished_andesite" if v < .72 else "mossy_stone_bricks" if v < .85 else "cracked_stone_bricks"; self.used.add((x, z))

    def pine(self, x, z, h):
        y = self.y(x, z); b, rng = self.b, self.rng
        for k in range(1, h + 1): b[x, y + k, z] = "spruce_log"
        lay = 0
        for k in range(max(3, h//5), h + 2):
            lay += 1; f = 1 - (k - 3)/(h - 1); r = (.6 + h*.23*f)*(1 if lay % 3 == 0 else .72 if lay % 3 == 1 else .45)
            for i in range(-6, 7):
                for j in range(-6, 7):
                    if (i or j or k > h) and math.hypot(i, j) <= r + .5*(self.n(x + i*2, z + j*2 + k, 2) - .5):
                        b.setdefault((x + i, y + k, z + j), "spruce_leaves[persistent=true]")
                        if b.get((x + i, y + k + 1, z + j)) is None and self.n(x + i, z + j + k, 2) > .3: b[x + i, y + k + 1, z + j] = f"snow[layers={1 + (lay % 3 == 0)}]"
        b[x, y + h + 2, z] = "spruce_leaves[persistent=true]"; b[x, y + h + 3, z] = "snow[layers=2]"

    def finish(self, bare=lambda x, z: False):
        """最后落雪：厚薄成片，贴着墙根和石头更厚。"""
        b = self.b
        for (x, z), y in self.h.items():
            if b.get((x, y, z)) == "snow_block" and (x, y + 1, z) not in b and not bare(x, z):
                near = sum((x + i, y + 1, z + k) in b and not b[x + i, y + 1, z + k].startswith("snow[") for i, k in ((1, 0), (-1, 0), (0, 1), (0, -1)))
                k = int(4.2*self.n(x, z, 3.2) + near*1.5 - .6)
                if k > 0: b[x, y + 1, z] = f"snow[layers={min(k, 5)}]"


def lantern_post(b, x, y, z):
    """石灯笼：座、柱、火袋、笠、宝珠。"""
    b[x, y + 1, z] = "chiseled_stone_bricks"; b[x, y + 2, z] = "stone_brick_wall"; b[x, y + 3, z] = "lantern"
    for i, k, f in ((1, 0, "west"), (-1, 0, "east"), (0, 1, "north"), (0, -1, "south")): b[x + i, y + 4, z + k] = f"stone_brick_stairs[facing={f}]"
    b[x, y + 4, z] = "stone_bricks"; b[x, y + 5, z] = "stone_brick_wall"


def torii(b, x, y, z, w, h, thick=0):
    for s in (-w, w):
        b.box((x + s - thick, y + 1, z - thick), (x + s + thick, y + h - 1, z + thick), "red_concrete"); b.box((x + s - thick, y + 1, z - thick), (x + s + thick, y + 1 + thick, z + thick), "polished_blackstone")
    t = h - 3 - thick
    b.box((x - w - 1, y + t, z), (x + w + 1, y + t, z), "red_concrete"); b.box((x, y + t + 1, z), (x, y + h - 1, z), "gold_block" if thick else "red_concrete")
    b.box((x - w - 1, y + h, z - thick), (x + w + 1, y + h, z + thick), "red_concrete")
    b.box((x - w - 1, y + h + 1, z - thick), (x + w + 1, y + h + 1, z + thick), "polished_blackstone_slab[type=bottom]")
    for s, f in ((-1, "west"), (1, "east")):                            # 笠木两端起翘
        for k in range(-thick, thick + 1):
            b[x + s*(w + 2), y + h, z + k] = "red_nether_brick_slab[type=top]"; b[x + s*(w + 2), y + h + 1, z + k] = "polished_blackstone"
            b[x + s*(w + 3), y + h + 1, z + k] = "polished_blackstone_slab[type=top]"; b[x + s*(w + 3), y + h + 2, z + k] = "polished_blackstone_slab[type=bottom]"


def tube(b, p, q, r0, r1, bend, mat):
    n = int(math.dist(p, q)*1.7) + 1; pts = []
    for i in range(n + 1):
        f = i/n; o = math.sin(f*math.pi); c = [p[k] + (q[k] - p[k])*f + bend[k]*o for k in range(3)]; r = r0 + (r1 - r0)*f; pts.append(c); m = math.ceil(r)
        for dx in range(-m, m + 1):
            for dy in range(-m, m + 1):
                for dz in range(-m, m + 1):
                    if dx*dx + dy*dy + dz*dz <= r*r + .2: b[round(c[0] + dx), round(c[1] + dy), round(c[2] + dz)] = mat
    return pts


# ============================================================ 愿：石阶、鸟居、山上的小社
def wish(b):
    T = 11
    def H(x, z, n):
        hill = T*smooth((9 - z)/13)*smooth((21 - abs(x))/7)
        if abs(x) <= 3: hill = T*min(1, max(0, (9 - z)/11))
        elif z > -3: hill += 3.2*(n(x, z, 4) - .4)*smooth((abs(x) - 3)/3)*smooth((14 - z)/6)
        if z < -3 and abs(x) < 12: hill = T
        return max(hill, 0) + (1.4*(n(x, z, 5) - .4) if abs(x) > 12 else 0)
    s = Isle(b, 1, 25, H); rng = s.rng
    s.path([(0, 21), (0, 9)], 1.8)
    for k in range(T):                                                    # 石阶与两侧的石栏
        z = 9 - k
        for x in range(-2, 3): b[x, k, z] = "stone_bricks"; b[x, k + 1, z] = "stone_brick_stairs[facing=north]"; b[x, k + 2, z] = "air"
        for x in (-3, 3): b[x, k, z] = "stone_bricks"; b[x, k + 1, z] = "stone_bricks"; b[x, k + 2, z] = "stone_brick_wall" if k % 3 == 0 else "stone_brick_slab[type=bottom]"
    s.path([(0, -2), (0, -9)], 2)
    torii(b, 0, 0, 12, 6, 11, 1); torii(b, 0, 4, 5, 4, 8); torii(b, 0, 8, 1, 4, 8); torii(b, 0, T, -3, 4, 8)
    for x, z in ((-6, 15), (6, 15), (-5, -5), (5, -5)): lantern_post(b, x, s.y(x, z), z)
    # 本殿
    y, cz = T, -14
    b.box((-7, y + 1, cz - 5), (7, y + 1, cz + 5), "spruce_slab[type=top]")
    for x in (-7, -3, 3, 7):
        for z in (cz - 5, cz + 5): b[x, y + 1, z] = "stone_bricks"
    b.box((-7, y + 2, cz + 5), (7, y + 2, cz + 5), "crimson_fence"); b.box((-7, y + 2, cz - 5), (-7, y + 2, cz + 5), "crimson_fence"); b.box((7, y + 2, cz - 5), (7, y + 2, cz + 5), "crimson_fence")
    b.box((-1, y + 2, cz + 5), (1, y + 2, cz + 5), "air"); b.box((-1, y + 1, cz + 6), (1, y + 1, cz + 6), "spruce_stairs[facing=north]")
    b.box((-5, y + 2, cz - 3), (5, y + 6, cz + 3), "white_concrete"); b.box((-4, y + 2, cz - 2), (4, y + 6, cz + 2), "air")
    for x in (-5, -2, 2, 5):
        for z in (cz - 3, cz + 3): b.box((x, y + 2, z), (x, y + 6, z), "red_concrete")
    for z in (cz - 3, cz + 3): b.box((-5, y + 6, z), (5, y + 6, z), "red_concrete")
    for x in (-5, 5): b.box((x, y + 6, cz - 3), (x, y + 6, cz + 3), "red_concrete"); b.box((x, y + 3, cz - 1), (x, y + 4, cz + 1), "yellow_stained_glass")
    b.box((-1, y + 2, cz + 3), (1, y + 5, cz + 3), "air")
    for x in (-4, -3, 3, 4): b.box((x, y + 3, cz + 3), (x, y + 4, cz + 3), "yellow_stained_glass"); b[x, y + 2, cz + 3] = "dark_oak_planks"
    b[0, y + 2, cz - 2] = "gold_block"; b[0, y + 3, cz - 2] = "lantern"; b[-3, y + 5, cz] = b[3, y + 5, cz] = "shroomlight"
    b.roof((0, y + 7, cz), (5, 3), 4, "dark_oak_planks", None, .0, rise=1.25, lift_k=2.4)
    top = max(p[1] for p in b if p[0] == 0 and p[2] == cz)
    b.box((-5, top + 1, cz), (5, top + 1, cz), "polished_blackstone_bricks")
    for x in (-6, 6): b[x, top + 1, cz] = "gold_block"; b.line((x, top + 1, cz - 2), (x, top + 4, cz + 1), "dark_oak_wood"); b.line((x, top + 1, cz + 2), (x, top + 4, cz - 1), "dark_oak_wood")
    for x in (-3, 0, 3): b[x, top + 2, cz] = "stripped_birch_log[axis=z]"
    # 注连绳、纸垂、铃、赛钱箱（打得开，真的是空的）
    b.box((-4, y + 6, cz + 4), (4, y + 6, cz + 4), "stripped_birch_log[axis=x]"); b.box((-1, y + 5, cz + 4), (1, y + 5, cz + 4), "stripped_birch_log[axis=x]")
    for x in (-3, 3): b[x, y + 5, cz + 4] = "end_rod[facing=down]"
    b[0, y + 2, cz + 4] = "barrel[facing=up]"
    # 绘马架：愿望挂满了
    for x in (8, 12): b.box((x, y + 1, -6), (x, y + 4, -6), "dark_oak_log[axis=y]")
    b.box((7, y + 5, -6), (13, y + 5, -6), "dark_oak_slab[type=bottom]"); b.box((9, y + 4, -6), (11, y + 4, -6), "dark_oak_planks"); b.box((9, y + 2, -6), (11, y + 3, -6), "stripped_birch_log[axis=x]")
    for x in range(9, 12):
        for k in (2, 3): b[x, y + k, -5] = "oak_wall_sign[facing=south]" if (x + k) % 3 else "red_wall_banner[facing=south]"
    # 神木环抱：左高右低，后排压阵；其中一棵系着绳
    for x, z, h in ((-13, -9, 19), (-15, -2, 13), (12, -14, 16), (15, -4, 10), (-9, -20, 14), (5, -21, 15), (-14, 7, 9), (14, 6, 8), (-10, 3, 7)):
        if (x, z) in s.h: s.pine(x, z, h)
    for i in range(-1, 2):
        for k in range(-1, 2):
            if i or k: b[-13 + i, s.y(-13, -9) + 3, -9 + k] = "stripped_birch_log[axis=%s]" % ("x" if k else "z")
    for x, z, r in ((9, 9, 2.4), (-9, 11, 1.8), (12, 12, 1.4)): s.boulder(x, s.y(x, z), z, r)
    for p in ((0, 6, 15), (-3, y + 4, -7), (3, y + 4, -7), (0, 9, 7), (10, y + 4, -4)): b[p] = "light[level=14]"
    s.finish()


# ============================================================ 春：垂枝巨樱
def spring(b):
    tx, tz = 1, -5
    warm = lambda x, z, n=Noise(77): math.hypot(x - 6, z - 1) < 13.5 + 6*(n(x, z, 5) - .5)
    stream = lambda z: 8 + 2.5*math.sin(z*.28)
    def H(x, z, n):
        h = 6.5*smooth((15 - math.hypot(x - tx, z - tz))/12) + 2.4*(n(x, z, 6) - .45)*smooth((16 - z)/8)
        if z > -2 and abs(x - stream(z)) < 2.2: h = min(h, 1.6*smooth((10 - z)/9)) - 1
        return h if z < 15 else min(h, 0) if abs(x - stream(z)) < 2.2 else 0
    s = Isle(b, 2, 26, H); rng = s.rng; W = "dark_oak_wood"
    # 春天有边界：花荫底下雪就停了
    for (x, z), y in s.h.items():
        if warm(x, z) and b.get((x, y, z)) == "snow_block": b[x, y, z] = "grass_block" if s.n(x, z, 2.3) < .72 else "moss_block"; b[x, y - 1, z] = "dirt"
        if z > -2 and abs(x - stream(z)) < 2.2: b[x, y, z] = "packed_ice" if s.n(x, z, 2) < .6 else "blue_ice"
    zed = max(z for (x, z) in s.h if abs(x - 8) < 3)                       # 冻住的瀑布，从岛沿挂下去
    for x in range(4, 13):
        zz = max([z for (i, z) in s.h if i == x], default=None)
        if zz and abs(x - stream(zz)) < 3:
            for k in range(int(9 + 13*s.n(x, 0, 1.6))): b[x, s.y(x, zz) - k, zz + 1] = ("blue_ice", "packed_ice", "packed_ice", "snow_block")[int(3.99*s.n(x*3, k, 2.5))]
    # 主干分两股拧上去，盘根抓住岛沿
    base = s.y(tx, tz)
    tube(b, (tx - 2, base - 2, tz), (tx + 1, base + 15, tz - 1), 2.7, 1.6, (-3.2, 0, 1.5), W); tube(b, (tx + 2, base - 2, tz + 1), (tx + 1, base + 15, tz - 1), 2.0, 1.3, (2.8, 0, -2), W)
    for k in range(9):
        a = k*2*math.pi/9 + .3; r = rng.uniform(9, 15); ex, ez = tx + r*math.cos(a), tz + r*math.sin(a)
        tube(b, (tx, base + 3, tz), (ex, s.y(ex, ez) - 1, ez), 1.7, .5, (0, 1.5, 0), W)
    top = (tx + 1, base + 14, tz - 1); clouds = []
    for k, (a, r, dy) in enumerate(((-.15, 17, 6), (.5, 17, 3), (1.1, 15, 4), (1.75, 12, 8), (-.8, 16, 7), (-1.5, 13, 8), (-2.3, 9, 13), (.3, 8, 14), (1.6, 5, 15), (-.9, 7, 16))):
        e = (top[0] + r*math.cos(a), top[1] + dy, top[2] + r*math.sin(a)); pts = tube(b, top, e, 1.6, .5, (0, 3.2, 0), W)
        for f, q in ((.45, 4.2), (.75, 5.8), (1, 6.4)):
            c = pts[int((len(pts) - 1)*f)]; clouds.append((c[0] + rng.uniform(-1, 1), c[1] + 1.5, c[2] + rng.uniform(-1, 1), q*rng.uniform(.85, 1.15)))
        b[round(e[0]), round(e[1]) - 5, round(e[2])] = "light[level=13]"
    clouds.append((top[0] - 1, top[1] + 9, top[2], 7))
    leaf = {}
    for cx, cy, cz, r in clouds:                                          # 扁平的花云，彼此留缝
        m = math.ceil(r) + 2
        for i in range(-m, m + 1):
            for j in range(-4, 5):
                for k in range(-m, m + 1):
                    p = (round(cx) + i, round(cy) + j, round(cz) + k)
                    if i*i + k*k + (j*(2.9 if j < 0 else 1.9))**2 <= (r*(.72 + .56*s.n(p[0] + j, p[2] - j, 2.4)))**2: leaf[p] = 1
    for p in leaf: b.setdefault(p, "cherry_leaves[persistent=true]")
    for (x, y, z) in sorted(leaf):                                        # 垂枝
        if (x, y - 1, z) in leaf or (x, y - 1, z) in b: continue
        q = s.n(x*1.9, z*1.9, 2.1)
        if q > .62 and math.hypot(x - tx, z - tz) > 6 and rng.random() < .5:
            for k in range(1, int(2 + 16*(q - .55)*rng.uniform(.7, 1.6))):
                if (x, y - k, z) in b or y - k < s.y(x, z) + 3: break
                b[x, y - k, z] = "cherry_leaves[persistent=true]" if rng.random() < .93 else "pearlescent_froglight"
    for p in rng.sample(sorted(leaf), 60): b[p] = "pearlescent_froglight"
    # 从来不开的那一枝
    pts = tube(b, (tx, base + 12, tz), (-19, base + 17, 3), 1.6, .5, (0, 4, 2), W)
    for f, d in ((.4, (-3, 6, -4)), (.6, (-4, 5, 3)), (.75, (-3, -4, 3)), (.88, (-3, 4, -2))): c = pts[int((len(pts) - 1)*f)]; tube(b, c, [c[k] + d[k] for k in range(3)], .6, .4, (0, 1, 0), W)
    x, y, z = (round(v) for v in pts[-1])
    for k in range(1, 4): b[x, y - k, z] = "iron_chain[axis=y]"
    b[x, y - 4, z] = "soul_lantern[hanging=true]"
    # 花见的席位：红毡、纸伞、两杯茶
    s.path([(0, 21), (-2, 14), (-6, 9), (-6, 5)], 1.2); y = s.y(-8, 7)
    b.box((-10, y + 1, 6), (-6, y + 1, 8), "spruce_slab[type=top]"); b.box((-10, y + 2, 6), (-6, y + 2, 8), "red_carpet"); b[-7, y + 2, 7] = "flower_pot"; b[-9, y + 2, 7] = "flower_pot"
    b.box((-11, y + 1, 5), (-11, y + 7, 5), "spruce_fence")
    for i in range(-3, 4):
        for k in range(-3, 4):
            r = math.hypot(i, k)
            if r <= 3.4: b[-11 + i, y + (7 if r > 2.2 else 8), 5 + k] = "red_wool" if r <= 2.9 or (i + k) % 2 else "white_wool"
    b[-9, y + 5, 7] = "light[level=13]"
    for x, z in ((-3, 11), (3, 13)): lantern_post(b, x, s.y(x, z), z)
    for x, z, r in ((15, 6, 2.1), (-16, -8, 2.6), (13, 11, 1.4)): s.boulder(x, s.y(x, z), z, r, warm(x, z) is False)
    for (x, z), y in s.h.items():
        if b.get((x, y, z)) in ("grass_block", "moss_block") and (x, y + 1, z) not in b:
            v = s.n(x, z, 2.8)
            if v > .42: b[x, y + 1, z] = f"pink_petals[flower_amount={1 + int(4*min(.99, (v - .42)*2.2))},facing={rng.choice(('north', 'south', 'east', 'west'))}]"
            elif rng.random() < .3: b[x, y + 1, z] = rng.choice(("short_grass", "short_grass", "fern", "azure_bluet"))
    s.finish(warm)


# ============================================================ 归：末班车
def home(b):
    def H(x, z, n):
        hill = 17*smooth((-7 - x)/8)*smooth((13 - z)/8)*smooth((22 + z)/6)*(.75 + .5*n(x, z, 7)); back = 5*smooth((-11 - z)/5)*(.5 + n(x, z, 5))
        if x > -8 and -10 < z < 6: return 0
        return max(hill, back) + (1.6*(n(x, z, 5) - .4) if z > 7 and abs(x) > 5 else 0)
    s = Isle(b, 3, 25, H); rng = s.rng; n = s.n; Z = -5
    # 高架：石拱一跨跨伸出去，最后一跨断在空中
    end = lambda z: 37 + 5*n(z*2, 3, 2)
    for x in range(14, 44):
        for z in range(Z - 4, Z + 5):
            if x > end(z): continue
            u = (x - 14) % 11 - 5.5; arch = 3 + 7*(1 - math.sqrt(max(0, 1 - (u/4.6)**2))) if abs(u) < 4.6 else (19 if x < 32 else 9)
            for k in range(0, int(arch)):
                if (x, -k, z) not in b: b[x, -k, z] = ("stone_bricks", "stone_bricks", "mossy_stone_bricks", "cracked_stone_bricks")[int(3.99*n(x + k, z, 2))] if k != 2 else "polished_andesite"
        for z in (Z - 4, Z + 4):
            if x <= end(z): b[x, 1, z] = "stone_brick_wall"
    for k, (x, y, z, r) in enumerate(((41, -5, -7, 1.5), (45, -2, -3, 1.2), (43, -10, -5, 1), (48, -6, -6, .8))): s.boulder(x, y, z, r, mat="stone_bricks", snow=False)
    # 隧道口
    for x in range(-24, -7):
        for z in range(Z - 5, Z + 6):
            for y in range(1, 13):
                r = math.hypot(z - Z, max(0, y - 6)*1.05)
                if r <= 3.6: b[x, y, z] = "air"
                elif r <= 4.9 and ((x, y, z) in b or x == -8): b[x, y, z] = "stone_bricks" if x < -9 else ("chiseled_stone_bricks" if z == Z else "polished_andesite" if (y + z) % 2 else "stone_bricks")
    # 轨道
    for x in range(-24, 44):
        if x > end(Z) + 3: break
        for z in range(Z - 2, Z + 3):
            if (x, 0, z) in b: b[x, 0, z] = "gravel" if n(x, z, 1.5) > .35 else "andesite"
        if x % 2 == 0:
            for z in (Z - 2, Z - 1, Z, Z + 1, Z + 2): b[x, 0, z] = "spruce_planks"
        elif (x, 0, Z) not in b: b[x, 0, Z] = "spruce_planks"
        b[x, 1, Z] = "rail[shape=east_west]"
    # 电车：后半截还在山里
    A, B = -16, 14
    for x in range(A, B + 1):
        end_ = x == B; body = "white_terracotta"
        for z in range(Z - 2, Z + 3):
            side = abs(z - Z) == 2
            b[x, 2, z] = "polished_blackstone" if side and (x - A) % 9 in (2, 3, 6, 7) else "gray_concrete"
            for y in range(3, 8):
                if not (side or end_ or x == A): b[x, y, z] = "spruce_planks" if y == 3 else "air"; continue
                m = "red_concrete" if y <= 4 else body
                if side and y in (5, 6): m = "light_gray_concrete" if (x - A) % 4 == 0 else "yellow_stained_glass"
                if side and y == 4: m = "red_terracotta"
                if end_ and y in (5, 6): m = "yellow_stained_glass" if not side else body
                if end_ and side: m = "red_concrete" if y <= 4 else body
                b[x, y, z] = m
        for z, f in ((Z - 2, "south"), (Z + 2, "north")): b[x, 8, z] = f"stone_brick_stairs[facing={f}]"
        b.box((x, 8, Z - 1), (x, 8, Z + 1), "light_gray_concrete")
        if n(x, 9, 3) > .35 and x > -8:
            for z in (Z - 1, Z, Z + 1): b[x, 9, z] = "snow[layers=%d]" % (1 + int(3*n(x, z, 2)))
        if (x - A) % 3 == 0 and not end_: b[x, 7, Z] = "ochre_froglight"
        if not end_ and x > A: b[x, 4, Z - 1] = "red_nether_brick_stairs[facing=north]"
    for z in (Z - 1, Z + 1): b[B, 4, z] = "shroomlight"
    b[B, 4, Z] = "red_terracotta"; b[B, 7, Z] = "ochre_froglight"; b[B + 1, 2, Z] = "polished_blackstone_slab[type=bottom]"
    b.box((9, 4, Z + 2), (10, 6, Z + 2), "air")
    b.box((-4, 4, Z + 2), (-3, 6, Z + 2), "air")
    b.line((1, 9, Z), (3, 11, Z), "iron_chain[axis=y]"); b.line((5, 9, Z), (3, 11, Z), "iron_chain[axis=y]"); b.box((3, 11, Z - 1), (3, 11, Z + 1), "iron_chain[axis=z]")
    b[0, 4, Z] = "barrel[facing=up]"; b[0, 5, Z] = "red_wool"; b[1, 4, Z] = "barrel[facing=up]"      # 带给家里的东西
    # 接触网
    for x in (-5, 8, 21, 33):
        zz = Z - 4; b.box((x, 1, zz), (x, 13, zz), "dark_oak_log[axis=y]"); b.box((x, 12, zz), (x, 12, Z + 1), "dark_oak_fence"); b[x, 13, zz] = "snow[layers=2]"
    for x in range(-8, 37): b.setdefault((x, 11 if abs((x + 5) % 13 - 6.5) > 3.6 else 11, Z), "iron_chain[axis=x]")
    # 站台
    b.box((-7, 1, Z + 4), (15, 1, Z + 10), "stone_bricks")
    for x in range(-7, 16):
        for z in range(Z + 4, Z + 11): b[x, 2, z] = "smooth_stone" if z != Z + 5 else "yellow_terracotta"
        b[x, 2, Z + 3] = "smooth_stone_slab[type=top]"
        for z in range(Z + 4, Z + 11): b[x, 0, z] = "stone_bricks"
    for k in range(2): b.box((-2, 2 - k, Z + 11 + k), (2, 2 - k, Z + 11 + k), "stone_brick_stairs[facing=north]"); b.box((-2, 0, Z + 11 + k), (2, 1 - k, Z + 11 + k), "stone_bricks") if k == 0 else None
    # 雨棚：一排红柱，瓦顶，长椅；灯下留了一个空位
    for x in (-6, -1, 4):
        b.box((x, 3, Z + 8), (x, 7, Z + 8), "stripped_mangrove_log[axis=y]"); b[x, 7, Z + 7] = b[x, 7, Z + 9] = "dark_oak_fence"; b[x, 7, Z + 6] = "dark_oak_fence"; b[x, 6, Z + 6] = "lantern[hanging=true]"
    for z, y, f in ((Z + 5, 8, "south"), (Z + 6, 9, "south"), (Z + 10, 8, "north"), (Z + 9, 9, "north")): b.box((-8, y, z), (6, y, z), f"deepslate_tile_stairs[facing={f}]")
    b.box((-8, 8, Z + 6), (6, 8, Z + 9), "dark_oak_planks"); b.box((-8, 9, Z + 7), (6, 9, Z + 8), "deepslate_tiles"); b.box((-8, 10, Z + 7), (6, 10, Z + 8), "deepslate_tile_slab[type=bottom]")
    for x in range(-8, 7):
        for z in (Z + 7, Z + 8):
            if n(x, z, 3) > .4: b[x, 10, z] = "snow_block" if n(x, z, 2) > .7 else "deepslate_tile_slab[type=bottom]"
    for x0 in (-5, 1): b.box((x0, 3, Z + 9), (x0 + 2, 3, Z + 9), "spruce_stairs[facing=south]")
    b[4, 3, Z + 7] = "lantern"
    for x in (-1, 0): b[x, 6, Z + 8] = "white_concrete"; b[x, 5, Z + 8] = "red_concrete"                  # 站名牌
    s.path([(0, 21), (0, Z + 12)], 1.6)
    for x, z, h in ((-17, 9, 11), (-12, 12, 8), (-20, 4, 12), (12, -15, 10), (3, -17, 12), (-3, -15, 8), (-18, -13, 9), (-15, 2, 8)):
        if (x, z) in s.h: s.pine(x, z, h)
    for x in (9, 14):                                                     # 站台灯
        b.box((x, 3, Z + 9), (x, 7, Z + 9), "dark_oak_fence"); b[x, 8, Z + 9] = b[x, 8, Z + 8] = "dark_oak_planks"; b[x, 7, Z + 8] = "lantern[hanging=true]"
    for x in (-3, 4, 11): b[x, 6, Z + 5] = "light[level=13]"
    b[B + 4, 5, Z] = b[B + 9, 4, Z] = "light[level=14]"; b[-6, 6, Z + 1] = "light[level=11]"
    for x, z, r in ((8, 13, 1.7), (-8, 14, 2)): s.boulder(x, s.y(x, z), z, r)
    s.finish()


# ============================================================ 时：断在半空的钟楼
def clock(b):
    cz = -6
    def H(x, z, n):
        r = math.hypot(x, z - cz); return 3*smooth((14.5 - r)/3) + (2.2*(n(x, z, 5) - .45) if r > 15 and z < 14 else 0)
    s = Isle(b, 4, 25, H); rng = s.rng; n = s.n; ox, oz = 2, -1               # 上半截错开的位移
    def brick(x, y, z):
        v = n(x + z*.7 + y*.5, y - x*.3, 2.6)
        return "red_nether_bricks" if v < .5 else "bricks" if v < .68 else "red_terracotta" if v < .85 else "nether_bricks"
    for (x, z), y in s.h.items():                                         # 圆台铺面，像一只埋在雪里的表盘
        r = math.hypot(x, z - cz)
        if r < 14:
            b[x, y, z] = "polished_blackstone_bricks" if 12.4 < r < 13.4 else "stone_bricks" if n(x, z, 2) < .6 else "polished_andesite"
            a = (math.degrees(math.atan2(z - cz, x)) + 15) % 30
            if 9.5 < r < 12 and abs(a - 15) < 4: b[x, y, z] = "gold_block"
    def shell(y0, y1, dx, dz, lo, hi, W=6):
        """方塔筒身；lo/hi 是断口的参差函数。"""
        for x in range(-W, W + 1):
            for z in range(-W, W + 1):
                m = max(abs(x), abs(z)); c = abs(x) == W and abs(z) == W
                if m < W - 1: continue
                for y in range(y0, y1 + 1):
                    if y > hi(x, z) or y < lo(x, z): continue
                    q = abs(x) >= W - 1 and abs(z) >= W - 1
                    if m == W - 1 and not q: continue
                    b[x + dx, y, z + cz + dz] = ("stone_bricks" if y % 3 else "chiseled_stone_bricks") if q else brick(x + dx, y, z)
        for x in (-W - 1, W + 1):                                          # 四角扶壁
            for z in (-W, W):
                for y in range(y0, y1 + 1):
                    if lo(x, z) <= y <= hi(x, z): b[x + dx, y, z + cz + dz] = "stone_bricks"; b[(W if x > 0 else -W) + dx, y, (z + (1 if z > 0 else -1)) + cz + dz] = "stone_bricks"
    band = lambda y, dx, dz, W, m="polished_blackstone_brick": [b.__setitem__((x + dx, y, z + cz + dz), f"{m}_slab[type=bottom]" if max(abs(x), abs(z)) == W else m + "s") for x in range(-W, W + 1) for z in range(-W, W + 1) if W - 1 <= max(abs(x), abs(z)) <= W]
    jag = lambda k: lambda x, z: k + 6*(n(x*1.5 + 40, z*1.5, 3) - .5)
    shell(4, 24, 0, 0, lambda x, z: 0, jag(18)); shell(20, 46, ox, oz, jag(26), lambda x, z: 99); band(4, 0, 0, 8); band(11, 0, 0, 7)
    # 门与高窗
    for x in range(-2, 3):
        for y in range(4, 10):
            r = math.hypot(x, max(0, y - 7)); 
            if r <= 1.6: b[x, y, cz + 6] = b[x, y, cz + 5] = "air"
            elif r <= 2.7: b[x, y, cz + 6] = "stone_bricks"
    def window(face, x0, y0, h, dx, dz):
        for u in (-1, 0, 1):
            for v in range(h):
                if v == h - 1 and u: continue
                p = {0: (x0 + u, 6), 1: (6, x0 + u), 2: (x0 + u, -6), 3: (-6, x0 + u)}[face]; q = {0: (0, -1), 1: (-1, 0), 2: (0, 1), 3: (1, 0)}[face]
                b[p[0] + dx, y0 + v, p[1] + cz + dz] = "orange_stained_glass" if (u or v % 3) else "yellow_stained_glass"; b[p[0] + q[0] + dx, y0 + v, p[1] + q[1] + cz + dz] = "shroomlight" if v % 2 else "ochre_froglight"
    for f in (1, 2, 3): window(f, 0, 5, 5, 0, 0)
    for f in range(4): window(f, -3 if f == 0 else 0, 13, 4, 0, 0)
    window(0, 3, 13, 4, 0, 0)
    # 上半截：四面钟
    Y = 37
    for f in range(4):
        def at(u, v, d): p = {0: (u, 6 + d), 1: (6 + d, -u), 2: (-u, -6 - d), 3: (-6 - d, u)}[f]; return p[0] + ox, Y + v, p[1] + cz + oz
        for u in range(-7, 8):
            for v in range(-7, 8):
                r = math.hypot(u, v)
                if r <= 5.6: b[at(u, v, 1)] = "smooth_quartz" if r > 2.4 else "white_concrete"; b[at(u, v, 0)] = "ochre_froglight" if r < 5 else "stone_bricks"
                elif r <= 6.6: b[at(u, v, 1)] = "gold_block"; b[at(u, v, 2)] = "polished_blackstone" if r > 6.1 else b.get(at(u, v, 2), "air")
                elif r <= 7.3: b[at(u, v, 1)] = "polished_blackstone_bricks"
        for h in range(12):
            a = math.radians(90 - 30*h); u, v = round(4.7*math.cos(a)), round(4.7*math.sin(a)); b[at(u, v, 1)] = "red_concrete" if h == 0 else "black_concrete"
        for k in range(1, 6): a = math.radians(120); b[at(round(k*math.cos(a)), round(k*math.sin(a)), 2)] = "polished_blackstone"
        for k in range(1, 4): b[at(0, k, 2)] = "red_concrete"
        b[at(0, 0, 2)] = "gold_block"; b[at(0, 0, 4)] = "light[level=13]"
    band(45, ox, oz, 8); band(47, ox, oz, 7, "stone_brick")
    # 钟室与尖顶
    for x in (-5, -2, 2, 5):
        for z in (-5, -2, 2, 5):
            if max(abs(x), abs(z)) == 5: b.box((x + ox, 47, z + cz + oz), (x + ox, 53, z + cz + oz), "stone_bricks")
    band(53, ox, oz, 6, "stone_brick"); b.box((ox - 4, 54, cz + oz - 4), (ox + 4, 54, cz + oz + 4), "dark_oak_planks"); b.sphere((ox, 50, cz + oz), 2, "gold_block"); b.box((ox, 52, cz + oz), (ox, 53, cz + oz), "iron_chain[axis=y]")
    b[ox, 48, cz + oz + 3] = "light[level=15]"
    for k in range(20):                                                   # 尖顶外撇内收
        w = 7.6*(1 - k/20)**1.5 + .3
        for x in range(-8, 9):
            for z in range(-8, 9):
                m = max(abs(x), abs(z))
                if m <= w and (m > w - 2 or k == 0): b[x + ox, 54 + k, z + cz + oz] = "deepslate_tiles" if (abs(x) != abs(z)) else "polished_blackstone_bricks"
    b.box((ox, 73, cz + oz), (ox, 76, cz + oz), "gold_block"); b[ox, 77, cz + oz] = "end_rod[facing=up]"
    for sx in (-7, 7):
        for sz in (-7, 7):
            for k in range(6): b[sx + ox, 46 + k, sz + cz + oz] = "stone_bricks" if k < 3 else "deepslate_tiles"
            b[sx + ox, 52, sz + cz + oz] = "gold_block"
    # 断口：砖块飞出一半，停住了
    for i in range(46):
        a = i*GOLDEN; r = 4 + 9*math.sqrt(i/46); y = 21.5 + 7*(n(i, 3, 1.3) - .5) + (r - 6)*.2; x, z = ox/2 + r*math.cos(a), cz + r*math.sin(a); c = rng.uniform(.5, 1.7) if r < 9 else .5
        for u in range(-1, 2):
            for v in range(-1, 2):
                for w in range(-1, 2):
                    if u*u + v*v + w*w <= c*c: b.setdefault((round(x) + u, round(y) + v, round(z) + w), "stone_bricks" if i % 5 == 0 else brick(i, u, v))
    b[1, 21, cz] = "light[level=15]"; b[1, 24, cz + 7] = "light[level=12]"
    # 飞刀绕断口一圈，刀尖一致
    for i in range(28):
        a = 2*math.pi*i/28; x, z = 1 + 14*math.cos(a), cz + 14*math.sin(a); y = 22 + 3*math.sin(2*a)
        f = ("east" if math.sin(a) > 0 else "west") if abs(math.sin(a)) > abs(math.cos(a)) else ("north" if math.cos(a) > 0 else "south")
        b.setdefault((round(x), round(y), round(z)), f"end_rod[facing={f}]")
    # 半埋的齿轮
    def gear(cx, cy, z, r, teeth, slope):
        for u in range(-r - 3, r + 4):
            for v in range(-r - 3, r + 4):
                d = math.hypot(u, v); a = math.atan2(v, u)
                rim = r - 1.7 < d <= r + .2; hub = d < 1.9; tooth = r < d <= r + 2.2 and math.cos(teeth*a) > .15; spoke = d < r and min(abs(u), abs(v)) < .8
                if (rim or hub or tooth or spoke) and not d < .6:
                    for w in (0, 1): b[cx + u, cy + v, round(z + w - u*slope)] = "waxed_exposed_cut_copper" if rim or tooth else "waxed_copper_block"
    gear(-15, 6, 4, 8, 10, .3); gear(15, 3, 6, 5, 8, -.35)
    s.path([(0, 21), (0, 8)], 1.8)
    for x, z in ((-4, 12), (4, 12), (-9, 4), (9, 4)): lantern_post(b, x, s.y(x, z), z)
    for x, z, r in ((17, -8, 2.2), (-18, -8, 2.8), (11, -19, 2)): s.boulder(x, s.y(x, z), z, r)
    for p in ((-9, 8, 5), (9, 8, 5), (0, 9, 5), (-10, 14, -14), (12, 14, -14)): b[p] = "light[level=14]"
    s.finish()


# ============================================================ 见：隙间
def gap(b):
    N = Noise(55); mid = lambda z: 3.2*(N(0, z, 5) - .5)*2
    half = lambda z: 2.6 + 1.6*smooth((6 - z)/10) + 1.2*(N(9, z, 2) - .5)
    def H(x, z, n):                                                        # 裂口两侧的地皮被掀起来
        d = abs(x - mid(z)) - half(z); up = 9*math.exp(-max(0, d)/4.5)*smooth((9 - z)/9)*(.55 + .9*n(x, z, 3.5))
        return up + (1.8*(n(x, z, 5) - .45) if z < 12 else 0)
    s = Isle(b, 5, 26, H, split=lambda x, z: z < 16 and abs(x - mid(z)) < half(z)); n = s.n; rng = s.rng
    cy, HH, zz = 23, 19, -4
    wid = lambda y: 11*max(0, 1 - (abs(y - cy)/HH)**2)**.85
    for y in range(cy - HH, cy + HH + 1):
        for x in range(-13, 14):
            d = wid(y) - abs(x) + 1.6*(n(x*1.3 + 20, y*1.3, 2.5) - .5)
            if d < -.2: continue
            if d < 1.2:
                for w in range(-5, 1): b[x, y, zz + w] = "black_concrete" if w < 0 else "obsidian"
                continue
            k = min(5, int((d - 1.2)/1.15))                                # 一圈圈往里陷：亮紫 -> 深紫 -> 黑
            m = ("magenta_concrete", "purple_concrete", "purple_concrete", "purple_terracotta", "black_concrete", "black_concrete")[k]
            for w in range(-6, 1): b[x, y, zz + w] = "air"
            b[x, y, zz - k] = m; b[x, y, zz - 6] = "black_concrete"
            for w in range(-5, -k): b[x, y, zz + w] = "black_concrete"
    def eye(cx, cy_, a, look):
        c = a*.62
        for u in range(-7, 8):
            for v in range(-5, 6):
                x, y = cx + u, cy_ + v; e = (abs(u)/(a + .3))**2 + (abs(v)/(c + .3))**2
                if wid(y) - abs(x) < 1.8: continue
                if e <= 1.0:
                    r = math.hypot(u - look[0], v - look[1]); m = "white_concrete"
                    if r <= a*.42: m = "red_concrete"
                    if r <= a*.42 and abs(u - look[0]) <= max(.4, a*.1): m = "black_concrete"
                    b[x, y, zz - 2] = m
                elif e <= 1.75 and a > 2: b[x, y, zz - 1] = "black_concrete" if v > 0 else "magenta_concrete"
                if e <= 1.75:
                    for w in range(-5, -2): b[x, y, zz + w] = "black_concrete"
    eye(0, 23, 5, (0, -1)); eye(-3, 31, 3, (1, -1)); eye(3, 14, 3, (-1, 0)); eye(4, 34, 1.6, (0, 0)); eye(-4, 17, 1.6, (0, 0)); eye(-2, 9, 1.6, (0, 0))
    for y0, up in ((cy + HH + 1, 1), (cy - HH - 1, 0)):                      # 蝴蝶结：两瓣鼓起、有褶
        for sx in (-1, 1):
            for u in range(1, 9):
                t = (.8 + u*.62) if u < 7 else (.8 + 6*.62)*(1 - (u - 6)*.32)
                for v in range(-5, 6):
                    if abs(v) <= t:
                        for w in range(0, 2 + (abs(v) < t*.5)): b[sx*u, y0 + v, zz + w - 1] = "red_terracotta" if abs(v) < .5 or (u + abs(v)) % 5 == 0 else "red_wool"
        b.box((-1, y0 - 1, zz - 1), (1, y0 + 1, zz + 2), "red_concrete")
        if up:
            for sx in (-1, 1):
                pts = tube(b, (sx*2, y0 - 2, zz + 1), (sx*13, y0 - 21, zz + 3), 1.1, .7, (sx*3, 0, 1), "red_wool")
    # 碎石和丢失的东西沿对数螺线被吸进去
    for i in range(64):
        t = i/63; a = 5.2*math.pi*t + 1; r = 25*math.exp(-1.25*t); x, y = r*math.cos(a), cy - 2 + r*.82*math.sin(a); z = zz + 13 - 10*t
        if y < s.y(x, z) + 3 or abs(x) < 6 and y < 9 or math.hypot(x/13, (y - cy)/21) < 1.05: continue
        s.boulder(x, y, z, max(.45, 2.0*(1 - t)*rng.uniform(.4, 1.1)), snow=t < .35)
    # 桥：断开的石板，中间几块浮着
    s.path([(0, 21), (0, 16)], 1.6)
    for z in range(1, 17):
        for x in range(-1, 2):
            if n(x*2, z*2, 1.6) > .28 or z > 11: b[x, 0 if z > 9 else 1 if z > 5 else 2, z] = "purple_stained_glass" if z < 6 else "stone_bricks" if n(x, z, 2) < .6 else "cracked_stone_bricks"
    for z in range(zz, 2): b.box((-1, 3, z), (1, 3, z), "purple_stained_glass")
    # 外面世界漏进来的东西：路灯和路牌，都朝裂口歪
    pts = tube(b, (-10, s.y(-10, 11), 11), (-8, s.y(-10, 11) + 11, 9), .4, .4, (0, 0, 0), "gray_concrete"); x, y, z = map(round, pts[-1])
    b.box((x, y, z), (x + 3, y, z), "gray_concrete"); b[x + 3, y - 1, z] = "ochre_froglight"
    pts = tube(b, (15, s.y(15, 9), 9), (13, s.y(15, 9) + 6, 8), .4, .4, (0, 0, 0), "light_gray_concrete"); x, y, z = map(round, pts[-1])
    for v in range(4):
        for u in range(-3 + 0, 4):
            if abs(u) <= v: b[x + u, y + v, z + 1] = "white_concrete" if abs(u) < v and v < 3 else "red_concrete"      # 倒三角「止」
    for p in ((-4, 25, 0), (4, 20, 0), (0, 32, 0), (0, 12, 1), (0, 44, 1), (-7, 34, 2), (7, 34, 2), (0, 5, 5)): b[p] = "light[level=13]"
    for sx in (-5, 5): lantern_post(b, sx, s.y(sx, 17), 17); b[sx, s.y(sx, 17) + 3, 17] = "soul_lantern"
    s.finish()


# ============================================================ 月：真月亮掉在竹林里
def fallen_moon(b):
    c = (0, 12, -7); R = 14
    def H(x, z, n):
        r = math.hypot(x - c[0], z - c[2]) + 2.2*(n(x, z, 4) - .5); h = 5*math.exp(-((r - 16)/2.4)**2)*(.6 + .8*n(x, z, 3)) if r > 12 else -3
        if 12 < r < 14: h = max(h, -3 + (r - 12)*3)
        if abs(x) < 3.5 and z > 3: h = min(h, 0 if z > 8 else -1)
        return h if z < 15 else min(h, .4)
    s = Isle(b, 6, 27, H); rng = s.rng; n = s.n
    crat = []
    for i in range(20):                                                    # 环形山：斐波那契球面布点，大小按幂律
        u = 1 - 2*(i + .5)/20; q = math.sqrt(1 - u*u); a = i*GOLDEN + .9; crat.append((q*math.cos(a), u, q*math.sin(a), 1.6 + 2.6*rng.random()**2))
    crat = [k for k in crat if k[2] < .25] + [(-.55, .38, .74, 5.4), (.62, .02, .78, 3.9), (.42, .62, .66, 2.8), (-.42, -.28, .86, 2.6), (-.02, .86, .5, 2.2), (.16, .3, .94, 1.7)]
    def lunar(x, y, z):
        d = math.sqrt(x*x + y*y + z*z)
        if d < R - 5: return "stone" if d < R - 6 else "calcite"
        if d > R + 1.2: return None
        ux, uy, uz = x/d, y/d, z/d; rr = R + .2; floor = rim = 0
        for a, e, f, g in crat:                                             # 环形山：浅碗、平底、一圈亮缘
            t = R*math.acos(max(-1, min(1, ux*a + uy*e + uz*f)))/g
            if t < 1: rr -= min(1.9, .5 + g*.28)*(1 - t**6); floor = max(floor, 1 - t*.5)
            elif t < 1.28: rim = 1
        if d > rr + .75*(rim and not floor): return None
        if abs(ux*.9 - uy*.35 + .16*math.sin(uy*7) - .12*math.sin(uz*9 + uy*4) - .12) < .032 and uz > 0 and uy < .75: return "ochre_froglight"   # 摔出来的一道裂纹
        if floor: return "andesite" if floor > .72 else "light_gray_concrete"
        if rim: return "white_concrete"
        v = n(ux*9 + uy*4 + 9, uz*9 - uy*6, 4.2) + .1*(n(x + y, z - y, 2) - .5)             # 月海与高地
        return "polished_diorite" if v < .33 else "calcite" if v < .44 else "smooth_quartz" if v < .72 else "white_concrete"
    m = R + 2
    for x in range(-m, m + 1):
        for y in range(-m, m + 1):
            for z in range(-m, m + 1):
                v = lunar(x, y, z)
                if v: b[c[0] + x, c[1] + y, c[2] + z] = v
    # 坑里的石头还烫着
    for (x, z), y in s.h.items():
        r = math.hypot(x - c[0], z - c[2])
        if r < 15 and b.get((x, y, z)) == "snow_block": b[x, y, z] = "polished_diorite" if n(x, z, 2) > .6 else "cobbled_deepslate" if n(x, z, 2) < .35 else "tuff"
    # 竹：长在坑沿外，越靠后越密
    for (x, z), y in sorted(s.h.items()):
        r = math.hypot(x - c[0], z - c[2])
        if r < 17 or (z > -1 and x > -17) or b.get((x, y, z)) != "snow_block": continue
        if n(x, z, 3.5) > .3 and rng.random() < .55:
            h = int(10 + 9*n(x, z, 4)); b[x, y, z] = "podzol"
            for k in range(1, h + 1): b[x, y + k, z] = "bamboo[age=1,stage=1,leaves=%s]" % ("large" if k >= h - 1 else "small" if k >= h - 4 else "none")
            for i, k in ((1, 0), (-1, 0), (0, 1), (0, -1)):                    # 压着雪的竹梢
                if rng.random() < .5: b.setdefault((x + i, y + h - rng.randint(0, 3), z + k), "azalea_leaves[persistent=true]")
    # 没捣完的年糕：石臼、木槌、一屉刚出锅的
    s.path([(0, 21), (0, 11)], 1.5); y = s.y(-6, 13); b.box((-9, y, 11), (-4, y, 15), "spruce_planks")
    for i, k in ((0, 0), (1, 0), (-1, 0), (0, 1), (0, -1)): b[-7 + i, y + 1, 13 + k] = "stripped_oak_log[axis=y]" if i or k else "white_wool"
    b[-7, y + 2, 13] = "snow[layers=3]"; b.line((-7, y + 3, 13), (-4, y + 3, 13), "oak_fence"); b[-7, y + 3, 13] = "stripped_oak_log[axis=y]"; b[-7, y + 4, 13] = "stripped_oak_log[axis=y]"
    b[-5, y + 1, 11] = "barrel[facing=up]"; b[-5, y + 2, 11] = "white_carpet"
    for x, z, r_ in ((13, 11, 1.8), (17, 5, 1.2)): s.boulder(x, s.y(x, z), z, r_, mat="calcite")
    lantern_post(b, 5, s.y(5, 14), 14); b[-9, y + 1, 15] = "lantern"
    for p in ((-9, 16, 13), (4, 10, 13), (4, 24, 9), (-18, 16, -3), (18, 14, 2), (0, 30, -7), (-7, y + 5, 15)): b[p] = "light[level=13]"
    s.finish(lambda x, z: math.hypot(x - c[0], z - c[2]) < 14)


BUILD = [wish, spring, home, clock, gap, fallen_moon]


def place(w, Blueprint):
    w.signs, w.isles = [], []
    for i, (name, _, _, q, words) in enumerate(SPEC):
        b = Blueprint(); BUILD[i](b); cx, cy, cz = center(i)
        for x in range(-2, 5):                                              # 落脚处清空、踩实
            for z in range(LAND[1] - 3, LAND[1] + 2):
                for y in range(1, 5): b.pop((x, y, z), None)
                b[x, 0, z] = b.get((x, 0, z)) if b.get((x, 0, z), "air") not in ("air", "snow_block") else "stone_bricks" if x < 3 else "snow_block"
        b[SIGN[0], 0, SIGN[1]] = "stone_bricks"
        w.stamp(b, cx, cy, cz, q)
        lx, lz = turn(*LAND, q); ox, oz = turn(*SIGN, q)
        w.isles.append(dict(name=name, c=(cx, cy, cz), land=(cx + lx, cy + 1, cz + lz), yaw=(180 + 90*q) % 360, words=words))
        w.signs.append(((cx + ox, cy + 1, cz + oz), 4*q, i))
    return [center(i) for i in range(len(SPEC))]
