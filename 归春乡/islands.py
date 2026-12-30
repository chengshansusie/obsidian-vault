"""环岛彩蛋：六座岛，一岛一事，顺时针连读「愿春归时见月」。

局部坐标：岛前沿的落脚处地面为 y=0，+z 朝向湖心。每座岛先有地形和轮廓，再摆唯一的主角。
"""
import math, random
import numpy as np
from arch import WOODEN, dougong, rail, torii, xieshan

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


def tube(b, p, q, r0, r1, bend, mat):
    n = int(math.dist(p, q)*1.7) + 1; pts = []
    for i in range(n + 1):
        f = i/n; o = math.sin(f*math.pi); c = [p[k] + (q[k] - p[k])*f + bend[k]*o for k in range(3)]; r = r0 + (r1 - r0)*f; pts.append(c); m = math.ceil(r)
        for dx in range(-m, m + 1):
            for dy in range(-m, m + 1):
                for dz in range(-m, m + 1):
                    if dx*dx + dy*dy + dz*dz <= r*r + .2: b[round(c[0] + dx), round(c[1] + dy), round(c[2] + dz)] = mat
    return pts


# ============================================================ 愿：石阶、鸟居、山上的神社
def wish(b):
    T = 13
    def H(x, z, n):
        edge = 17.5 + 1.5*math.sin(z*.5)
        if z < -3 and abs(x) < edge and z > -26: return T
        side = max(0, abs(x) - edge); hill = T*smooth((10 - z)/14)*smooth((25 - abs(x))/8) - side*.5
        if abs(x) <= 3: hill = T*min(1, max(0, (10 - z)/13))
        elif z > -3: hill = min(T - 2, hill + 3*(n(x, z, 4) - .45)*smooth((abs(x) - 3)/3)*smooth((14 - z)/6))
        return max(hill, 0) + (1.3*(n(x, z, 5) - .4) if abs(x) > 12 and z > 0 else 0)
    s = Isle(b, 1, 29, H); rng, n = s.rng, s.n
    # 石垣：台地的临空面都用石块砌起来，顶上压一圈朱栏
    front = [x for x in range(-17, 18) if abs(x) > 3]
    for (x, z), y in list(s.h.items()):
        if y == T and z < -2:
            low = min(s.h.get((x + i, z + k), -9) for i, k in ((1, 0), (-1, 0), (0, 1), (0, -1)))
            if low < T - 1:
                for k in range(max(low, -3), T + 1): b[x, k, z] = "chiseled_stone_bricks" if k == T else "stone_bricks" if n(x + z, k, 1.8) < .55 else "cobblestone" if n(x + z, k, 1.8) < .8 else "mossy_cobblestone"
                if abs(x) > 3: b[x, T + 1, z] = "stripped_mangrove_log[axis=y]" if (x + z) % 4 == 0 else "mangrove_fence"; b.setdefault((x, T + 2, z), "dark_oak_slab[type=bottom]") if (x + z) % 4 == 0 else None
    # 台地铺地：参道石板，两侧白砂
    for (x, z), y in s.h.items():
        if y == T and z < -3 and abs(x) < 16:
            b[x, T, z] = ("polished_andesite" if (x + z) % 3 else "stone_bricks") if abs(x) <= 2 else "smooth_stone" if abs(x) == 3 else "snow_block"
    s.path([(0, 21), (0, 11)], 2)
    # 石阶与重重鸟居
    for k in range(T):
        z = 10 - k
        for x in range(-2, 3): b[x, k, z] = "stone_bricks"; b[x, k + 1, z] = "stone_brick_stairs[facing=north]"; b[x, k + 2, z] = "air"
        for x in (-3, 3): b[x, k, z] = b[x, k + 1, z] = "stone_bricks"; b[x, k + 2, z] = "stone_brick_slab[type=bottom]"
        if k % 3 == 1:
            for x in (-4, 4): b.box((x, k - 2, z), (x, k + 2, z), "stone_bricks"); b[x, k + 3, z] = "stone_brick_wall"; b[x, k + 4, z] = "lantern"
    torii(b, 0, 0, 14, 7, 13, True)
    for z in (8, 5, 2, -1): torii(b, 0, 10 - z, z, 4, 7)
    # 参道两侧的奉纳幡，红白相间
    for i, x in enumerate((-10, -13, -16, 10, 13, 16)):
        z = 15 - abs(abs(x) - 13)//3; y = s.y(x, z)
        if (x, z) not in s.h: continue
        b.box((x, y + 1, z), (x, y + 9, z), "dark_oak_fence"); c = ("red_wool", "white_wool")[i % 2]
        for k in range(3, 9): b[x + 1, y + k, z] = c
        b[x + 1, y + 9, z] = "dark_oak_fence"
    for x, z in ((-6, 17), (6, 17), (-5, -5), (5, -5)): lantern_post(b, x, s.y(x, z), z)
    # ---- 木头的家：红树木是红，深色橡木是黑，苍白橡木当障子纸。不用金，不用瓦
    y, cz = T, -15; sn = lambda ph: (lambda x, z: max(0, n(x + ph, z - ph, 3.4) - .36)*1.9)
    RED, BLK, WD = "stripped_mangrove_log", "stripped_dark_oak_log", "spruce_planks"
    roof = lambda cx, yy, c, hx, hz, over, gable, **k: xieshan(b, cx, yy, c, hx, hz, over, gable, "dark_oak_planks", "dark_oak_planks", pal=WOODEN, wall="spruce_planks", **k)
    def shoji(x, k, z, dx, dz):                                              # 纸窗：里层透光，外层木格
        b[x, k, z] = "white_stained_glass"; f = {(0, 1): "south", (0, -1): "north", (1, 0): "east", (-1, 0): "west"}[dx, dz]
        b[x + dx, k, z + dz] = f"birch_trapdoor[facing={f},half=bottom,open=true]"
    # 右边是她住的地方：朝院子敞着一扇门，里面有暖桌
    hx0, z0, z1 = 14, -20, -9
    b.box((10, y + 1, z0), (18, y + 1, -7), "cobblestone"); b.box((11, y + 2, z0), (17, y + 2, z1), "bamboo_planks"); b.box((10, y + 2, -8), (18, y + 2, -7), WD)
    for x in range(10, 19): b[x, y + 1, -7] = "dark_oak_log[axis=y]" if x % 4 == 2 else "air"; b[x, y + 1, -8] = "air"
    for x in range(11, 18):
        for z in range(z0, z1 + 1):
            ex, ez = x in (11, 17), z in (z0, z1)
            for k in range(3, 8):
                if not (ex or ez): b[x, y + k, z] = "air"; continue
                post = (ex and ez) or (ez and x in (13, 15) and z == z0) or (ex and (z - z0) % 4 == 0)
                if post: b[x, y + k, z] = f"{BLK}[axis=y]"
                elif k == 7: b[x, y + k, z] = f"{RED}[axis={'x' if ez else 'z'}]"
                elif z == z1 and 13 <= x <= 15: b[x, y + k, z] = "air" if k < 6 else WD
                elif k == 3 or z == z0 or k == 6: b[x, y + k, z] = WD if k == 3 else "spruce_planks"
                else: shoji(x, y + k, z, *((0, 1) if ez else (1 if x > 14 else -1, 0)))
    for x in (12, 16): shoji(x, y + 3, z1, 0, 1)
    for p, m in {(13, 3, -12): "red_wool", (14, 3, -12): "red_wool", (13, 3, -13): "red_wool", (14, 3, -13): "red_wool", (13, 4, -12): "orange_candle[candles=4]", (14, 4, -13): "flower_pot",
                 (12, 3, -12): "red_carpet", (12, 3, -13): "red_carpet", (15, 3, -12): "red_carpet", (15, 3, -13): "red_carpet", (13, 3, -11): "red_carpet", (14, 3, -11): "red_carpet",
                 (12, 3, -19): "furnace[facing=south,lit=true]", (13, 3, -19): "water_cauldron[level=3]", (14, 3, -19): "barrel[facing=south]", (14, 4, -19): "flower_pot", (16, 3, -19): "barrel[facing=up]", (16, 4, -19): "barrel[facing=south]",
                 (16, 3, -16): "white_carpet", (16, 3, -17): "red_carpet", (15, 3, -16): "white_carpet", (15, 3, -17): "red_carpet", (14, 6, -16): "shroomlight", (14, 6, -11): "lantern[hanging=true]", (14, 7, -11): "dark_oak_planks",
                 (16, 3, -8): "flower_pot", (17, 3, -8): "red_carpet", (11, 3, -8): "barrel[facing=up]"}.items(): b[p[0], y + p[1], p[2]] = m
    for x in (10, 18): b.box((x, y + 1, -7), (x, y + 7, -7), f"{RED}[axis=y]")
    b.box((10, y + 7, -7), (18, y + 7, -7), f"{RED}[axis=x]")
    roof(hx0, y + 8, -14, 7, 4, 2, 8, rise=.62, lift=1, snow=sn(9), swap=True)
    # 左边是柴棚：劈好的柴，别人送来的酒
    for x in range(-17, -10):
        for z in range(-18, -11): b[x, y + 1, z] = "cobblestone" if n(x, z, 2) > .5 else "stone_bricks"
        for k in range(2, 6): b[x, y + k, -18] = WD
    for x in (-17, -11):
        for z in (-18, -12): b.box((x, y + 1, z), (x, y + 6, z), f"{BLK}[axis=y]")
        b.box((x, y + 6, -17), (x, y + 6, -13), f"{RED}[axis=z]")
    for z in (-18, -12): b.box((-16, y + 6, z), (-12, y + 6, z), f"{RED}[axis=x]")
    for x in range(-16, -11):
        for k in range(2, 6 - (x == -12) - (x == -16)): b[x, y + k, -17] = "spruce_log[axis=z]"
        if x < -13: b[x, y + 2, -16] = "spruce_log[axis=z]"
    for x, z, m in ((-12, -14, 2), (-12, -13, 1), (-13, -14, 1)):
        for k in range(m): b[x, y + 2 + k, z] = "barrel[facing=up]"
    b[-14, y + 5, -14] = "lantern[hanging=true]"; b.box((-16, y + 6, -14), (-12, y + 6, -14), "stripped_dark_oak_log[axis=x]"); b[-15, y + 2, -13] = "stripped_spruce_log[axis=y]"
    roof(-14, y + 7, -15, 3, 3, 2, 3, rise=.58, lift=1, snow=sn(-9))
    # 晾衣竿：红的白的，都是巫女服
    for x in (-16, -10): b.box((x, y + 1, -9), (x, y + 4, -9), "dark_oak_fence")
    for x in range(-15, -10): b[x, y + 4, -9] = "bamboo_fence"
    for x, c in ((-15, "white"), (-14, "red"), (-12, "red"), (-11, "white")): b[x, y + 3, -9] = f"{c}_wool"
    b[-14, y + 2, -9] = "red_wool"
    # 正中的拜殿
    hx, hz = 7, 4
    b.box((-9, y + 1, cz - 5), (9, y + 1, cz + 5), "cobblestone"); b.box((-9, y + 2, cz - 5), (9, y + 2, cz + 5), WD)
    for x in range(-9, 10):                                                  # 高床：木地板架在短柱上
        b[x, y + 1, cz + 5] = f"{BLK}[axis=y]" if x % 3 == 0 else "air"
    for x in range(-2, 3): b[x, y + 1, cz + 5] = "spruce_planks"; b[x, y + 2, cz + 6] = "spruce_stairs[facing=north]"; b[x, y + 1, cz + 6] = "spruce_planks"; b[x, y + 1, cz + 7] = "spruce_stairs[facing=north]"
    rail(b, [(sx*x, cz + 5) for sx in (-1, 1) for x in range(9, 2, -1)] + [(-9, z) for z in range(cz - 5, cz + 5)], y + 3, f"{RED}[axis=y]", 3, "mangrove_fence", "dark_oak_slab[type=bottom]")
    for x in range(-hx, hx + 1):
        for z in range(-hz, hz + 1):
            ex, ez = abs(x) == hx, abs(z) == hz
            if not (ex or ez): b.box((x, y + 3, cz + z), (x, y + 8, cz + z), "air"); continue
            post = (ex and ez) or (ez and abs(x) in (3, 4) and abs(x) == 3) or (ex and z == 0)
            for k in range(3, 9):
                if post: b[x, y + k, cz + z] = f"{RED}[axis=y]"
                elif k in (7, 8): b[x, y + k, cz + z] = f"{RED if k == 7 else BLK}[axis={'x' if ez else 'z'}]"
                elif ez and z > 0 and abs(x) < 3: b[x, y + k, cz + z] = "air"
                elif k == 3 or z == -hz or ex: b[x, y + k, cz + z] = WD if k < 6 else "dark_oak_planks"
                else: shoji(x, y + k, cz + z, 0, 1)
    for x in (-5, 5): b[x, y + 7, cz] = b[x, y + 4, cz + 1] = "shroomlight"
    # 神座空着：博丽神社供的是谁，连她自己也说不清
    b.box((-2, y + 3, cz - 3), (2, y + 3, cz - 3), "dark_oak_planks"); b.box((-1, y + 4, cz - 3), (1, y + 4, cz - 3), "mangrove_slab[type=bottom]"); b[0, y + 7, cz - 2] = "lantern[hanging=true]"; b.box((0, y + 8, cz - 3), (0, y + 8, cz + 3), "stripped_dark_oak_log[axis=z]")
    for x in (-2, 2): b[x, y + 4, cz - 3] = "red_candle[candles=3,lit=true]"; b[x*2, y + 3, cz - 3] = b[x*2, y + 4, cz - 3] = "dark_oak_fence"; b[x*2, y + 5, cz - 3] = "white_wool"
    dougong(b, 0, y + 9, cz, hx, hz, WOODEN)
    r = roof(0, y + 10, cz, hx, hz, 4, 8, rise=.62, lift=2.2, snow=sn(3))
    for sx in (-8, 8):                                                       # 千木与坚鱼木
        b.line((sx, r + 1, cz - 2), (sx, r + 4, cz + 1), f"{RED}[axis=y]"); b.line((sx, r + 1, cz + 2), (sx, r + 4, cz - 1), f"{RED}[axis=y]"); b[sx, r + 5, cz + 2] = b[sx, r + 5, cz - 2] = f"{BLK}[axis=y]"
    for x in range(-6, 7, 3): b.box((x, r + 2, cz - 1), (x, r + 2, cz + 1), f"{RED}[axis=z]")
    # 门廊：三角的千鸟破风，正中一枚红白阴阳玉
    F = cz + 9
    for x in range(-9, 10):
        v = .56*(9 - abs(x))**1.22 + (.5 if abs(x) == 9 else 0); t = math.floor(v*2)/2; top = y + 8 + int(t); low = y + 8 + int(math.floor(.56*max(0, 8 - abs(x))**1.22))
        for z in range(cz - 1, F + 2):
            front = z == F + 1; m = "dark_oak_planks" if abs(x) < 9 or not front else "mangrove_planks"
            for k in range(min(low, top - 1) + (abs(x) == 9), top + (t % 1 == 0)): b[x, k, z] = m
            if t % 1: b[x, top, z] = m.replace("planks", "slab") + "[type=bottom]"
            elif not front and sn(5)(x, z) > .25 and x: b[x, top + 1, z] = f"snow[layers={1 + int(2.5*sn(5)(x, z))}]"
        for k in range(y + 8, min(low, top - 1)): b[x, k, F] = "dark_oak_planks"
    for z in range(cz - 1, F + 2): b[0, y + 8 + int(.56*9**1.22) + 1, z] = f"{BLK}[axis=z]"
    b[0, y + 8 + int(.56*9**1.22) + 2, F + 1] = f"{RED}[axis=y]"
    for u in range(-3, 4):
        for v in range(-3, 4):
            if math.hypot(u, v) > 3.5: continue
            red = math.hypot(u, v - 1.75) <= 1.75 or (u < 0 and math.hypot(u, v + 1.75) > 1.75)
            if (u, abs(v)) == (0, 2): red = not red                          # 阴中有阳，阳中有阴
            b[u, y + 12 + v, F + 2] = "red_wool" if red else "white_wool"
    for x in (-7, 7): b.box((x, y + 1, F), (x, y + 7, F), f"{RED}[axis=y]"); b[x, y + 1, F] = "polished_blackstone"; b.box((x, y + 7, cz + 5), (x, y + 7, F - 1), f"{RED}[axis=z]")
    b.box((-9, y + 7, F), (9, y + 7, F), f"{RED}[axis=x]"); b[-9, y + 7, F] = b[9, y + 7, F] = f"{BLK}[axis=x]"
    for x in range(-6, 7): b[x, y + (6 if abs(x) > 3 else 5), F] = "stripped_birch_log[axis=x]"
    for x in (-4, -2, 2, 4): k = 5 if abs(x) > 3 else 4; b[x, y + k, F] = "white_wool"; b[x, y + k - 1, F] = "pale_oak_fence"
    for x in (-6, 6): b[x, y + 6, F + 1] = "iron_chain[axis=y]"; b[x, y + 5, F + 1] = "lantern[hanging=true]"; b[x, y + 7, F + 1] = "dark_oak_slab[type=top]"
    for x in (-1, 0, 1): b[x, y + 3, cz + 5] = "barrel[facing=up]"            # 赛钱箱：打得开，是空的
    b[-2, y + 3, cz + 5] = b[2, y + 3, cz + 5] = f"{BLK}[axis=y]"; b[0, y + 8, cz + 6] = "dark_oak_planks"; b[0, y + 7, cz + 6] = "bell[attachment=ceiling]"
    for k in (4, 5, 6): b[0, y + k, cz + 6] = "mangrove_fence" if k % 2 else "pale_oak_fence"        # 铃绪
    for x in (-4, 4):                                                        # 门松
        for k, h_ in ((0, 4), (-1, 3), (1, 2)): b.box((x + k, y + 1, F + 1), (x + k, y + h_, F + 1), "bamboo_block[axis=y]"); b[x + k, y + 1, F + 2] = "spruce_leaves[persistent=true]"
        b[x, y + 1, F + 2] = "red_wool"
    # ---- 山下的手水舍
    hxz = (11, 6); y0 = s.y(*hxz)
    for i in range(-3, 4):
        for k in range(-3, 4):
            for q in range(-3, 1): b[hxz[0] + i, y0 + q, hxz[1] + k] = "stone_bricks"
            for q in range(1, 9): b.pop((hxz[0] + i, y0 + q, hxz[1] + k), None)
    for i in (-2, 2):
        for k in (-2, 2): b.box((hxz[0] + i, y0 + 1, hxz[1] + k), (hxz[0] + i, y0 + 4, hxz[1] + k), f"{BLK}[axis=y]")
    b.box((hxz[0] - 1, y0 + 1, hxz[1] - 1), (hxz[0] + 1, y0 + 1, hxz[1] + 1), "polished_andesite"); b[hxz[0], y0 + 1, hxz[1]] = "water"; b.box((hxz[0] - 1, y0 + 2, hxz[1]), (hxz[0] + 1, y0 + 2, hxz[1]), "bamboo_fence")
    b.box((hxz[0] - 2, y0 + 5, hxz[1] - 2), (hxz[0] + 2, y0 + 5, hxz[1] + 2), f"{RED}[axis=x]"); b[hxz[0], y0 + 5, hxz[1]] = "shroomlight"; roof(hxz[0], y0 + 6, hxz[1], 2, 2, 2, 2, rise=.5, lift=1, snow=sn(1))
    # ---- 绘马架
    z, x0 = -5, -13
    for x in (x0, x0 + 5): b.box((x, y + 1, z), (x, y + 4, z), f"{RED}[axis=y]")
    b.box((x0 - 1, y + 5, z), (x0 + 6, y + 5, z), "dark_oak_slab[type=bottom]"); b.box((x0 + 1, y + 2, z), (x0 + 4, y + 4, z), "stripped_spruce_log[axis=x]")
    for x in range(x0 + 1, x0 + 5):
        for k in (2, 3, 4): b[x, y + k, z + 1] = "spruce_wall_sign[facing=south]" if (x + k) % 3 else "birch_wall_sign[facing=south]"
    # ---- 神木、红梅
    for x, z, h in ((-20, -10, 21), (-19, -18, 17), (19, -19, 19), (21, -8, 14), (-9, -24, 16), (3, -25, 18), (12, -24, 15), (-20, 4, 11), (21, 5, 9), (-13, 9, 8)):
        if (x, z) in s.h: s.pine(x, z, h)
    for x, z in ((-9, 7), (8, 11), (-16, -2)):
        yy = s.y(x, z); tube(b, (x, yy, z), (x + 1, yy + 6, z - 1), .7, .4, (1.2, 0, 0), "dark_oak_wood")
        for i in range(5):
            a = i*GOLDEN; e = (x + 1 + 2.6*math.cos(a), yy + 6 + (i % 3), z - 1 + 2.6*math.sin(a)); tube(b, (x + 1, yy + 5, z - 1), e, .4, .4, (0, 0, 0), "dark_oak_wood")
            for p in range(-2, 3):
                for q in range(-1, 2):
                    for t in range(-2, 3):
                        if p*p + 2*q*q + t*t <= 4.5*rng.uniform(.5, 1.1): b.setdefault((round(e[0]) + p, round(e[1]) + q, round(e[2]) + t), "red_wool" if rng.random() < .12 else "cherry_leaves[persistent=true]")
    for x, z, r_ in ((-12, 12, 2.2), (15, 11, 1.8)): s.boulder(x, s.y(x, z), z, r_)
    for p in ((0, 7, 17), (-3, y + 5, -5), (3, y + 5, -5), (0, 8, 7), (0, 13, 2), (-12, y + 5, -3), (12, y + 5, -3), (0, y + 14, -2), (-9, 5, 15), (9, 5, 16), (-10, y + 14, -6), (10, y + 14, -6)): b.setdefault(p, "light[level=14]")
    s.finish(lambda x, z: s.y(x, z) == T and abs(x) < 4 and z < -3)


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


# ============================================================ 归：蒸汽机车拉着绿皮车厢
def home(b):
    Z = -7
    def H(x, z, n):
        hill = 21*smooth((-9 - x)/9)*smooth((9 - z)/9)*smooth((27 + z)/7)*(.75 + .5*n(x, z, 7)); back = 6*smooth((-14 - z)/5)*(.5 + n(x, z, 5))
        if x > -10 and -14 < z < 14: return 0
        return max(hill, back) + (1.6*(n(x, z, 5) - .4) if z > 8 and abs(x) > 6 else 0)
    s = Isle(b, 3, 28, H); rng, n = s.rng, s.n
    cyl = lambda x, cy, cz, r, mat, r0=-1: [b.__setitem__((x, cy + v, cz + w), mat) for v in range(-r - 1, r + 2) for w in range(-r - 1, r + 2) if r0 < math.hypot(v, w) <= r + .35]
    # 石拱高架
    end = lambda z: 45 + 5*n(z*2, 3, 2)
    for x in range(15, 52):
        for z in range(Z - 5, Z + 6):
            if x > end(z): continue
            u = (x - 15) % 12 - 6; arch = 3 + 8*(1 - math.sqrt(max(0, 1 - (u/4.8)**2))) if abs(u) < 4.8 else (22 if x < 38 else 11)
            face = abs(z - Z) == 5
            for k in range(0, int(arch)):
                if (x, -k, z) in b: continue
                ringstone = abs(u) < 5.6 and k >= int(arch) - 1
                b[x, -k, z] = "polished_andesite" if k == 1 and face else "chiseled_stone_bricks" if ringstone and face else ("stone_bricks", "stone_bricks", "mossy_stone_bricks", "cracked_stone_bricks")[int(3.99*n(x + k, z, 2))]
            if face: b[x, 1, z] = "stone_bricks" if x % 6 == 3 else "stone_brick_wall"; b.setdefault((x, 2, z), "lantern") if x % 12 == 3 else None
    for x, y, z, r in ((52, -4, -9, 1.7), (56, -1, -5, 1.3), (54, -9, -7, 1.1), (60, -5, -8, .8)): s.boulder(x, y, z, r, mat="stone_bricks", snow=False)
    # 隧道
    for x in range(-28, -11):
        for z in range(Z - 7, Z + 8):
            for y in range(1, 17):
                r = math.hypot(z - Z, max(0, y - 7)*1.0)
                if r <= 4.7: b[x, y, z] = "air"
                elif r <= 6.1 and ((x, y, z) in b or x == -12): b[x, y, z] = "stone_bricks" if x < -12 else "chiseled_stone_bricks" if z == Z else "polished_andesite" if (y + z) % 2 else "stone_bricks"
    b[-12, 14, Z] = "gold_block"; b[-11, 14, Z] = "lantern[hanging=true]"; b[-11, 15, Z] = "stone_bricks"
    # 道床：双轨、枕木、道砟
    for x in range(-28, 52):
        if x > end(Z) + 2: break
        for z in range(Z - 4, Z + 5):
            if (x, 0, z) in b: b[x, 0, z] = "gravel" if n(x, z, 1.4) > .4 else "andesite" if n(x, z, 1.4) > .2 else "cobblestone"
            b.pop((x, 1, z), None)
        if x % 2 == 0: b.box((x, 0, Z - 4), (x, 0, Z + 4), "dark_oak_planks")
        for z in (Z - 2, Z + 2): b[x, 1, z] = "polished_blackstone_slab[type=bottom]"; b.setdefault((x, 0, z), "dark_oak_planks")
    # ---- 车轮：红辐条、白轮箍
    def wheel(cx, r, side, red=True):
        z = Z + side*3; cy = r + 1
        for u in range(-r, r + 1):
            for v in range(-r, r + 1):
                d = math.hypot(u, v)
                if d > r + .35: continue
                m = "black_concrete" if red and abs(u) == 1 and abs(v) == 1 else "red_concrete" if red or d > .5 else "light_gray_concrete"
                b[cx + u, cy + v, z] = m
        b[cx, cy, z] = "light_gray_concrete"
    # ---- 绿皮车厢：半截还在隧道里
    A, B = -26, 2
    for x in range(A, B + 1):
        for z in range(Z - 3, Z + 4):
            side, cap = abs(z - Z) == 3, x in (A, B)
            b[x, 3, z] = "polished_blackstone" if side else "spruce_planks"
            for y in range(4, 10):
                if not (side or cap): b[x, y, z] = "air"; continue
                w = (x - A) % 4
                m = "green_concrete" if y in (4, 5) else "green_terracotta"
                if y == 5: m = "yellow_terracotta" if not cap else m
                if y == 9: m = "yellow_concrete"
                if side and y in (6, 7, 8): m = "green_concrete" if w == 0 else "yellow_stained_glass" if y < 8 else "yellow_stained_glass"
                if side and y == 7 and w == 2 and (x//4) % 2: m = "red_stained_glass"                                     # 窗花
                if cap and abs(z - Z) <= 1 and y < 9: m = "dark_oak_planks" if y < 7 else "yellow_stained_glass"
                b[x, y, z] = m
            q = abs(z - Z); b[x, 10, z] = "light_gray_concrete" if q < 3 else "stone_slab[type=bottom]"
            if q < 2: b[x, 11, z] = "smooth_stone_slab[type=bottom]"
            if q < 2 and x > -12 and n(x, z, 3) > .35: b[x, 11, z] = "snow[layers=%d]" % (3 + int(4*n(x, z, 2)))
        if not (x - A) % 4 == 0 and A < x < B:
            for z, f in ((Z - 2, "north"), (Z + 2, "south")): b[x, 4, z] = "green_wool" if (x - A) % 4 == 2 else f"spruce_stairs[facing={'west' if (x - A) % 4 == 1 else 'east'}]"
        if (x - A) % 4 == 2 and x < B: b[x, 9, Z] = "ochre_froglight"; b[x, 5, Z - 2] = rng.choice(("red_carpet", "cake", "flower_pot")); b[x, 8, Z - 2] = "barrel[facing=south]"
        if (x - A) % 7 == 3: b[x, 11, Z] = "polished_blackstone"
    for x in (-23, -20, -4, -1):
        for sd in (-1, 1): wheel(x, 1, sd, False)
    b.box((-9, 4, Z + 3), (-8, 7, Z + 3), "air"); b.box((-9, 8, Z + 3), (-8, 8, Z + 3), "green_concrete"); b.box((-10, 2, Z + 3), (-10, 2, Z + 3), "polished_blackstone")
    for x in (3,): b.box((x, 3, Z), (x, 3, Z), "polished_blackstone")
    # ---- 煤水车
    for x in range(4, 12):
        for z in range(Z - 3, Z + 4):
            side = abs(z - Z) == 3 or x in (4, 11)
            for y in range(3, 9):
                b[x, y, z] = ("red_concrete" if y == 3 else "gold_block" if y == 7 and side else "black_concrete") if side or y < 7 else "coal_block"
            if not side: b[x, 8, z] = "coal_block"; b[x, 9, z] = "coal_block" if n(x, z, 1.7) > .45 else "air"
    for x in (6, 9):
        for sd in (-1, 1): wheel(x, 1, sd, False)
    # ---- 机车
    b.box((12, 3, Z - 2), (38, 4, Z + 2), "black_concrete"); b.box((12, 6, Z - 3), (38, 6, Z + 3), "polished_blackstone")
    for z in (Z - 3, Z + 3): b.box((12, 6, z), (38, 6, z), "red_concrete")
    for sd in (-1, 1):
        for x in (17, 23, 29): wheel(x, 2, sd)
        for x in (34, 38): wheel(x, 1, sd)
        b.box((17, 3, Z + sd*4), (32, 3, Z + sd*4), "smooth_stone_slab[type=top]")                                                   # 连杆
        b.box((31, 4, Z + sd*3), (35, 5, Z + sd*3), "black_concrete"); b.box((31, 5, Z + sd*4), (35, 5, Z + sd*4), "red_concrete"); b.box((32, 4, Z + sd*4), (34, 4, Z + sd*4), "polished_blackstone"); b[35, 4, Z + sd*4] = "gold_block"
    for x in range(19, 40):                                                                                                    # 锅炉
        m = "waxed_cut_copper" if x in (22, 33) else "black_concrete" if x > 35 else "black_concrete"
        cyl(x, 10, Z, 3, m)
    cyl(40, 10, Z, 2, "gray_concrete"); cyl(40, 10, Z, 3, "waxed_cut_copper", 2.35); cyl(41, 10, Z, 1, "red_concrete"); b[42, 10, Z] = "gold_block"     # 烟箱门与圆牌
    b[38, 14, Z] = b[39, 14, Z] = "black_concrete"; b.box((40, 14, Z), (40, 15, Z), "black_concrete"); b[41, 15, Z] = "shroomlight"; b[41, 14, Z] = b[40, 16, Z] = "polished_blackstone_slab[type=bottom]"
    for k in (-1, 1): b[40, 15, Z + k] = "gold_block"
    cyl_v = lambda cx, y0, y1, r, mat: [b.__setitem__((cx + i, y, Z + k), mat) for y in range(y0, y1 + 1) for i in range(-r, r + 1) for k in range(-r, r + 1) if math.hypot(i, k) <= r + .3]
    cyl_v(36, 14, 17, 1, "black_concrete"); cyl_v(36, 18, 18, 1, "gold_block"); cyl_v(36, 19, 19, 1, "black_concrete"); b[36, 19, Z] = "campfire[signal_fire=true,lit=true]"; b[36, 18, Z] = "hay_block"
    cyl_v(31, 14, 15, 1, "waxed_cut_copper"); b[31, 16, Z] = "gold_block"; cyl_v(26, 14, 15, 1, "waxed_cut_copper"); b[26, 16, Z] = "gold_block"; b[23, 14, Z] = "gold_block"; b[23, 15, Z] = "lightning_rod[facing=up]"
    for sd in (-1, 1):                                                                                                         # 扶手与前灯
        for x in range(20, 39): b.setdefault((x, 11, Z + sd*4), "iron_chain[axis=x]") if x % 6 else b.__setitem__((x, 11, Z + sd*4), "gold_block")
        b[40, 7, Z + sd*2] = "ochre_froglight"; b[39, 7, Z + sd*2] = "black_concrete"
    b.box((39, 3, Z - 3), (40, 5, Z + 3), "red_concrete"); b.box((40, 5, Z - 3), (40, 5, Z + 3), "gold_block")
    for k in range(4):                                                                                                         # 排障器：V 字形，底下最尖
        for q in range(-4, 5):
            reach = round((4 - k)*(1 - abs(q)/5.5)); y = 1 + k
            for x in range(41, 41 + reach): b[x, y, Z + q] = "red_concrete" if q % 2 == 0 else "red_nether_bricks"
            if reach: b[41 + reach, y, Z + q] = "red_nether_brick_stairs[facing=west]"
    for x in range(12, 19):                                                                                                    # 司机室
        for z in range(Z - 4, Z + 5):
            side, cap = abs(z - Z) == 4, x == 18
            for y in range(6, 14):
                if side or cap: b[x, y, z] = "black_concrete" if y < 9 or y == 13 or x in (12, 18) or (cap and abs(z - Z) in (0, 4)) else "yellow_stained_glass"
                elif y > 6: b[x, y, z] = "air"
            if side: b[x, 9, z] = "gold_block"
            q = abs(z - Z); b[x, 14 + (q < 3), z] = "green_concrete" if q < 3 else "green_terracotta"; b[x, 14, z] = "green_concrete"
    b.box((11, 14, Z - 4), (11, 14, Z + 4), "green_terracotta"); b[15, 13, Z] = "shroomlight"; b[17, 8, Z] = "shroomlight"; b[17, 7, Z] = "furnace[facing=west,lit=true]"
    b.box((17, 9, Z - 4), (17, 9, Z - 4), "gold_block")
    # ---- 站台
    P0, P1 = Z + 5, Z + 11
    for x in range(-11, 15):
        for z in range(P0, P1 + 1):
            for k in range(0, 3): b[x, k, z] = "stone_bricks" if z == P0 or n(x, k, 2) < .7 else "mossy_stone_bricks"
            b[x, 3, z] = "yellow_terracotta" if z == P0 + 1 else "smooth_stone" if z == P0 else "polished_andesite" if (x//2 + z//2) % 2 else "stone_bricks"
        b[x, 3, P0 - 1] = "smooth_stone_slab[type=top]" if x < 4 else b.get((x, 3, P0 - 1), "air")
    # 雨棚：铸铁柱、瓦顶、成排的红灯笼
    for x in (-9, -4, 1):
        b.box((x, 4, P0 + 3), (x, 9, P0 + 3), "dark_oak_log[axis=y]"); b[x, 4, P0 + 3] = "gold_block"
        for k in (1, 2): b[x, 9, P0 + 3 - k] = b[x, 9, P0 + 3 + k] = "dark_oak_fence"; b[x, 8, P0 + 3 - 1] = b[x, 8, P0 + 4] = "dark_oak_fence"
    for x in range(-11, 4):
        for z in range(P0, P1 + 1):
            q = abs(z - (P0 + 3)); b[x, 11 - q//2, z] = "deepslate_tiles"
            if q % 2 == 0 and q: b[x, 11 - q//2, z] = f"deepslate_tile_stairs[facing={'south' if z < P0 + 3 else 'north'}]"
            if n(x, z, 3.2) > .5: b.setdefault((x, 12 - q//2, z), "snow[layers=%d]" % (1 + int(3*n(x, z, 2)))) if q % 2 or q == 0 else None
        if x % 3 == 0: b[x, 8, P0 + 1] = "red_wool"; b[x, 9, P0 + 1] = "iron_chain[axis=y]"; b[x, 7, P0 + 1] = "lantern[hanging=true]"
    for x in (-7, -2): b.box((x, 4, P0 + 4), (x + 2, 4, P0 + 4), "spruce_stairs[facing=south]"); b.box((x, 4, P0 + 2), (x + 2, 4, P0 + 2), "spruce_stairs[facing=north]")
    # 行李小山：过年回家谁不是大包小包
    for (x, z), pile in {(5, P0 + 4): ("barrel[facing=up]", "red_wool", "brown_wool"), (6, P0 + 4): ("brown_wool", "chest[facing=west]"), (5, P0 + 5): ("hay_block", "barrel[facing=south]"), (6, P0 + 5): ("red_wool",), (7, P0 + 5): ("barrel[facing=up]",), (-1, P0 + 5): ("chest[facing=north]",)}.items():
        for k, m in enumerate(pile): b[x, 4 + k, z] = m
    for x in (9, 13): b.box((x, 4, P0 + 3), (x, 8, P0 + 3), "dark_oak_fence"); b[x, 4, P0 + 3] = "polished_blackstone"; b.box((x - 1, 9, P0 + 3), (x + 1, 9, P0 + 3), "dark_oak_slab[type=bottom]"); b[x - 1, 8, P0 + 3] = b[x + 1, 8, P0 + 3] = "lantern[hanging=true]"
    # ---- 站房：青砖红柱，中间是检票的门洞，山墙上一口钟
    X0, X1, Z0, Z1 = -9, 5, P1 + 1, P1 + 7; c = -2
    for x in range(X0, X1 + 1):
        for z in range(Z0, Z1 + 1):
            for k in range(0, 4): b[x, k, z] = "stone_bricks"
            b[x, 3, z] = "polished_andesite" if (x + z) % 2 else "smooth_stone"
            e = x in (X0, X1) or z in (Z0, Z1); pil = (x in (X0, X1) and z in (Z0, Z1)) or (z in (Z0, Z1) and x in (c - 3, c + 3))
            for y in range(4, 11):
                if not e: b[x, y, z] = "air"; continue
                m = "red_concrete" if pil else "polished_andesite" if y == 4 else "gold_block" if y == 10 and (x + z) % 3 == 0 else "red_nether_bricks" if y == 10 else "bricks" if n(x + z, y, 2) < .7 else "stone_bricks"
                if not pil and y in (6, 7, 8) and ((z in (Z0, Z1) and x in (X0 + 2, X0 + 3, X1 - 2, X1 - 3)) or (x in (X0, X1) and Z0 + 2 <= z <= Z1 - 2)): m = "yellow_stained_glass"
                b[x, y, z] = m
    for z in (Z0, Z1):
        for x in range(c - 2, c + 3):
            for y in range(4, 9):
                if math.hypot(x - c, max(0, y - 6)) <= 2.3: b[x, y, z] = "air"
                else: b[x, y, z] = "chiseled_stone_bricks"
    for x in (c - 5, c + 5): b[x, 9, Z0 + 3] = "shroomlight"
    b[c, 9, Z0 + 3] = "lantern[hanging=true]"; b[c, 10, Z0 + 3] = "spruce_planks"; b[c - 1, 4, Z0 + 3] = b[c + 1, 4, Z0 + 3] = "iron_bars"; b[c - 5, 4, Z0 + 3] = "red_wool"; b.box((X0 + 1, 4, Z0 + 1), (X0 + 1, 4, Z1 - 1), "spruce_stairs[facing=west]")
    b.box((X1 - 1, 4, Z0 + 2), (X1 - 1, 6, Z1 - 2), "bookshelf")
    sn = lambda x, z: max(0, n(x + 7, z, 3.4) - .4)*1.6
    r = xieshan(b, c, 11, (Z0 + Z1)//2, 7, 3, 3, 7, "deepslate_tiles", "polished_blackstone_bricks", pal=WOODEN, rise=.6, lift=2.4, snow=sn)
    for u in range(-3, 4):                                                                                                     # 钟楼小山墙
        for v in range(0, 8):
            z = Z1 + 1
            if abs(u) <= 3 - max(0, v - 4): b.box((c + u, 11 + v, z - 3), (c + u, 11 + v, z), "bricks" if abs(u) < 3 - max(0, v - 4) else "red_concrete")
            d = math.hypot(u, v - 3)
            if d <= 2.3: b[c + u, 11 + v, z + 1] = "white_concrete" if d < 1.6 else "gold_block"
    b[c, 14, Z1 + 2] = b[c, 15, Z1 + 2] = b[c - 1, 14, Z1 + 2] = "black_concrete"; b[c, 19, Z1 - 1] = "gold_block"; b[c, 14, Z1 + 4] = "light[level=12]"
    for x in (c - 3, c + 3): b[x, 9, Z1 + 1] = "red_wool"; b[x, 8, Z1 + 1] = "shroomlight"; b[x, 7, Z1 + 1] = "red_wool"; b[x, 6, Z1 + 1] = "gold_block"
    for k in range(4):                                                                                                         # 站房前的台阶
        z = Z1 + 1 + k
        for x in range(c - 2, c + 3):
            b.box((x, 0, z), (x, 3 - k, z), "stone_bricks"); b[x, 3 - k, z] = "stone_brick_stairs[facing=north]"
    s.path([(0, 21), (c, 17)], 1.6)
    # ---- 水塔、臂板信号机、沿线的电杆
    wx, wz = 9, Z - 11
    for i in (-2, 2):
        for k in (-2, 2): b.box((wx + i, 0, wz + k), (wx + i, 8, wz + k), "dark_oak_log[axis=y]")
    for q in (3, 6): b.box((wx - 2, q, wz - 2), (wx + 2, q, wz - 2), "dark_oak_fence"); b.box((wx - 2, q, wz + 2), (wx + 2, q, wz + 2), "dark_oak_fence")
    for y in range(9, 15): b.cylinder((wx, y, wz), 3, 1, "waxed_exposed_cut_copper" if y in (9, 12) else "spruce_planks")
    for k in range(4): b.cylinder((wx, 15 + k, wz), max(0, 4 - k - (k > 2)), 1, "deepslate_tiles")
    b[wx, 19, wz] = "gold_block"; b.line((wx, 11, wz + 3), (wx, 11, wz + 9), "waxed_cut_copper"); b.box((wx, 10, wz + 9), (wx, 10, wz + 9), "iron_chain[axis=y]"); b[wx, 5, wz] = "lantern"
    b.box((18, 1, Z + 5), (18, 12, Z + 5), "dark_oak_log[axis=y]"); b.box((19, 11, Z + 5), (21, 11, Z + 5), "red_concrete"); b[22, 11, Z + 5] = "white_concrete"; b[18, 10, Z + 5] = "verdant_froglight"; b[18, 13, Z + 5] = "gold_block"
    pole = [x for x in (-6, 8, 22, 34, 46)]
    for x in pole:
        z = Z - 5; b.box((x, 1, z), (x, 14, z), "spruce_log")
        for y in (11, 13): b.box((x, y, z - 2), (x, y, z + 2), "spruce_fence"); b[x, y, z] = "spruce_log"
    for x0, x1 in zip(pole, pole[1:]):
        for x in range(x0, x1 + 1):
            f = (x - x0)/(x1 - x0); sag = round(5*f*(1 - f))
            for zz in (Z - 7, Z - 3): b.setdefault((x, 14 - sag, zz), "iron_chain[axis=x]")
    for x, z, h in ((-19, 8, 14), (-14, 12, 10), (-23, 1, 13), (17, -19, 12), (2, -22, 15), (-5, -19, 11), (-20, -17, 12), (19, -15, 9), (-15, 17, 7), (-24, -7, 9)):
        if (x, z) in s.h: s.pine(x, z, h)
    for x in (-8, -3, 3, 8, 13): b[x, 7, P0 + 2] = "light[level=12]"
    for p in ((20, 5, Z + 6), (30, 5, Z + 6), (38, 8, Z + 6), (45, 10, Z), (30, 16, Z + 3), (24, 15, Z - 5), (8, 11, Z + 5), (-11, 9, Z), (c, 6, Z1 + 4)): b.setdefault(p, "light[level=14]")
    for x, z, r_ in ((14, 14, 1.9), (-10, 18, 1.8)): s.boulder(x, s.y(x, z), z, r_)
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
    def gear(cx, cy, z, r, teeth):
        for u in range(-r - 2, r + 3):
            for v in range(-r - 2, r + 3):
                d = math.hypot(u, v); a = math.atan2(v, u)
                tooth = r < d <= r + 2.1 and math.cos(teeth*a) > 0; rim = r - 2 < d <= r + .3; hub = 1 < d < 2.5; spoke = 1 < d < r and abs(math.sin(a*3)) < 1.1/max(d, 1)
                if tooth or rim or hub or spoke:
                    for w in (0, 1): b[cx + u, cy + v, z + w] = "gold_block" if hub else "waxed_cut_copper" if rim or tooth else "waxed_copper_block"
    gear(-16, 7, 2, 7, 10); gear(-7, 3, 9, 3, 6); gear(16, 5, 3, 5, 8)
    s.path([(0, 21), (0, 8)], 1.8)
    for x, z in ((-3, 13), (4, 12), (9, 4)): lantern_post(b, x, s.y(x, z), z)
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
