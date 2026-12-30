"""环岛彩蛋：六座岛，一岛一事，顺时针连读「愿春归时见月」。

局部坐标：y=0 是岛面方块，+z 朝向湖心（也是落脚的一侧）。
"""
import math, random
import numpy as np

R = 17
LAND = (0, 13)                       # 落脚点 (x, z)
# 名, 角度(东=0°, 顺时针), 高度, 朝向 q(0南 1西 2北 3东), 木牌两行
SPEC = [
    ("愿", 60, 130, 2, ("赛钱箱是空的", "愿望倒是挂满了")),
    ("春", 120, 141, 2, ("有一枝", "从来不开")),
    ("归", 180, 151, 3, ("末班车到了", "门还开着")),
    ("时", 240, 161, 0, ("差五分零点", "谁把它停住了")),
    ("见", 300, 172, 0, ("别盯着看", "它也在看你")),
    ("月", 0, 182, 1, ("原来掉在这儿", "年糕还没捣完")),
]


def center(i):
    _, a, y, _, _ = SPEC[i]; a = math.radians(a)
    return round(120*math.cos(a)), y, round(120*math.sin(a))


def turn(x, z, q):
    for _ in range(q % 4): x, z = -z, x
    return x, z


def base(b, seed, split=0):
    """浮岛的石胎：边缘参差，底下收成倒锥，垂几根冰棱。返回岛面范围。"""
    rng = random.Random(seed); ph = [rng.uniform(0, 6.28) for _ in range(4)]; top = set()
    for x in range(-R - 2, R + 3):
        for z in range(-R - 2, R + 3):
            a = math.atan2(z, x)
            edge = R - 1.6 + 1.1*math.sin(3*a + ph[0]) + .8*math.sin(5*a + ph[1]) + .5*math.sin(9*a + ph[2])
            r = math.hypot(x, z)
            if r > edge or (split and abs(x + math.sin(z*.55 + ph[3])*1.2) < split): continue
            top.add((x, z)); f = 1 - r/edge
            deep = 2 + 17*f**.8*(.72 + .28*math.sin(x*.7 + ph[1])*math.cos(z*.6 + ph[2]))
            for y in range(int(deep) + 1):
                b[x, -y, z] = "snow_block" if y < 2 else rng.choice(("stone", "stone", "andesite")) if y < 7 else rng.choice(("deepslate", "deepslate", "stone"))
            if rng.random() < .035:
                for k in range(1, rng.randint(3, 6)): b[x, -int(deep) - k, z] = "packed_ice"
    return top


def snowdust(b, top, seed, keep=lambda x, z: False):
    rng = random.Random(seed)
    for x, z in top:
        if (x, 1, z) not in b and b[x, 0, z] == "snow_block" and not keep(x, z) and rng.random() < .6:
            b[x, 1, z] = f"snow[layers={rng.choice((1, 1, 2, 3))}]"


def path(b, top, x0, x1, z0, z1, seed=1):
    rng = random.Random(seed)
    for x in range(x0, x1 + 1):
        for z in range(z0, z1 + 1):
            if (x, z) in top and rng.random() < .9: b[x, 0, z] = rng.choice(("stone_bricks", "stone_bricks", "cracked_stone_bricks", "mossy_stone_bricks"))


# ------------------------------------------------------------ 愿：山中小社
def wish(b):
    top = base(b, 1); path(b, top, -1, 1, -4, 14)
    # 鸟居：柱脚是黑的，笠木两端翘起
    for s in (-5, 5):
        b.box((s, 1, 8), (s, 9, 8), "red_concrete"); b[s, 1, 8] = "polished_blackstone"
    b.box((-6, 7, 8), (6, 7, 8), "red_concrete"); b.box((-7, 9, 8), (7, 9, 8), "red_concrete")
    b.box((0, 8, 8), (0, 8, 8), "gold_block")
    b.box((-7, 10, 8), (7, 10, 8), "polished_blackstone_slab[type=bottom]")
    for s in (-1, 1):
        b[s*8, 9, 8] = "red_nether_brick_slab[type=top]"; b[s*8, 10, 8] = "polished_blackstone"; b[s*9, 10, 8] = "polished_blackstone_slab[type=top]"
    # 石灯笼一对
    for s in (-4, 4):
        b[s, 1, 3] = "stone_brick_wall"; b[s, 2, 3] = "lantern"; b[s, 1, 3] = "chiseled_stone_bricks"; b[s, 3, 3] = "stone_brick_slab[type=bottom]"
    # 本殿：架空木台、红柱白墙、人字顶
    b.box((-5, 1, -11), (5, 1, -4), "spruce_slab[type=top]")
    for x in (-5, 0, 5):
        for z in (-11, -4):
            if x: b[x, 1, z] = "stone_bricks"
    b.box((-1, 1, -3), (1, 1, -3), "spruce_stairs[facing=north]")
    b.box((-4, 2, -10), (4, 5, -6), "white_concrete"); b.box((-3, 2, -9), (3, 5, -7), "air")
    for x in (-4, 4):
        for z in (-10, -6): b.box((x, 2, z), (x, 5, z), "red_concrete")
    b.box((-2, 2, -6), (2, 4, -6), "air"); b.box((-2, 5, -6), (2, 5, -6), "red_concrete")
    b[0, 2, -9] = "gold_block"; b[0, 3, -9] = "lantern"
    for x in (-5, 5): b.box((x, 2, -4), (x, 5, -4), "red_concrete")
    b.box((-5, 5, -4), (5, 5, -4), "stripped_birch_log[axis=x]")          # 注连绳
    for x in (-3, 3): b[x, 4, -4] = "end_rod[facing=down]"
    for k in range(5):                                                    # 人字顶与山墙
        for s in (-1, 1):
            zz = -7 + s*(4 - k)
            b.box((-7, 6 + k, zz), (7, 6 + k, zz), f"dark_oak_stairs[facing={'north' if s > 0 else 'south'}]")
            if k:
                b.box((-7, 5 + k, zz), (7, 5 + k, zz), "dark_oak_planks")
                for e in (-4, 4): b.box((e, 6, zz), (e, 5 + k, zz), "white_concrete")
    b.box((-7, 10, -7), (7, 10, -7), "dark_oak_planks"); b.box((-8, 11, -7), (8, 11, -7), "dark_oak_slab[type=bottom]")
    for s in (-7, 7):                                                    # 千木交叉
        b[s, 12, -7] = "gold_block"
    # 赛钱箱（真的可以打开，真的是空的）与铃
    b[0, 2, -4] = "barrel[facing=up]"; b[0, 5, -5] = "red_concrete"; b[0, 4, -5] = "bell[attachment=ceiling,facing=south]"
    # 结愿的红梅：枝头系的不是花，是愿
    b.line((10, 1, 0), (10, 5, 0), "dark_oak_wood"); rng = random.Random(4)
    for e in ((7, 7, 2), (12, 8, -2), (9, 9, -3), (12, 6, 3)):
        b.line((10, 4, 0), e, "dark_oak_wood")
        for d in ((1, 0, 0), (-1, 0, 0), (0, 0, 1), (0, 0, -1), (0, 1, 0)):
            if rng.random() < .8: b.setdefault(tuple(e[k] + d[k] for k in range(3)), "cherry_leaves[persistent=true]")
        b[e[0], e[1] - 1, e[2]] = "iron_chain[axis=y]"; b[e[0], e[1] - 2, e[2]] = "red_wool"      # 每枝只系一条愿
    for p in ((0, 6, 12), (-4, 3, -1), (4, 3, -1)): b[p] = "light[level=13]"
    snowdust(b, top, 1)


# ------------------------------------------------------------ 春：只有树荫底下是春天
def spring(b):
    top = base(b, 2); rng = random.Random(12)
    def tube(p, q, r0, r1, bend):
        n = int(math.dist(p, q)*1.6); pts = []
        for i in range(n + 1):
            f = i/n; o = math.sin(f*math.pi)
            c = [p[k] + (q[k] - p[k])*f + bend[k]*o for k in range(3)]; r = r0 + (r1 - r0)*f; pts.append(c); m = math.ceil(r)
            for dx in range(-m, m + 1):
                for dy in range(-m, m + 1):
                    for dz in range(-m, m + 1):
                        if dx*dx + dy*dy + dz*dz <= r*r + .2: b[round(c[0] + dx), round(c[1] + dy), round(c[2] + dz)] = "pale_oak_wood"
        return pts
    tube((-1, 0, -4), (1, 13, -5), 2.7, 1.8, (-2.5, 0, 1))
    for a in range(0, 360, 51):                                           # 盘根
        t = math.radians(a + 11); tube((-1, 2, -4), (-1 + 7*math.cos(t), 0, -4 + 7*math.sin(t)), 1.1, .5, (0, .8, 0))
    limbs = [((9, 20, -8), (2, 2, 0)), ((5, 24, -3), (1, 0, 1)), ((10, 17, 2), (0, 3, 2)), ((0, 23, -11), (-1, 1, -1)), ((4, 18, 6), (0, 2, 0)), ((-3, 22, 0), (-1, 1, 1))]
    for e, bend in limbs:
        pts = tube((1, 12, -5), e, 1.4, .5, bend)
        for f in (.55, .8, 1):
            c = pts[int((len(pts) - 1)*f)]; r = rng.uniform(2.9, 4.1) if f > .6 else 2.4
            for dx in range(-5, 6):
                for dy in range(-4, 5):
                    for dz in range(-5, 6):
                        if dx*dx + 1.9*dy*dy + dz*dz <= r*r*rng.uniform(.65, 1.05):
                            p = (round(c[0]) + dx, round(c[1]) + dy, round(c[2]) + dz)
                            b.setdefault(p, "pearlescent_froglight" if rng.random() < .035 else "cherry_leaves[persistent=true]")
    # 不开的那一枝，独自伸向另一边
    pts = tube((0, 11, -5), (-13, 17, 0), 1.3, .5, (0, 3, 1))
    for f, d in ((.5, (-2, 4, -3)), (.7, (-3, 3, 3)), (.85, (-2, -3, 1))):
        c = pts[int((len(pts) - 1)*f)]; tube(c, [c[k] + d[k] for k in range(3)], .5, .4, (0, 0, 0))
    x, y, z = (round(v) for v in pts[-1]); b[x, y - 1, z] = "iron_chain[axis=y]"; b[x, y - 2, z] = "soul_lantern[hanging=true]"
    # 春天有边界：以花荫为界，雪在这里停住
    warm = lambda x, z: math.hypot(x - 4, z + 3) < 9.6 + 1.2*math.sin(4*math.atan2(z + 3, x - 4))
    for x, z in top:
        if warm(x, z) and b.get((x, 0, z)) == "snow_block":
            b[x, 0, z] = "grass_block"; b[x, -1, z] = "dirt"
            if (x, 1, z) not in b:
                k = rng.random()
                s = f"pink_petals[flower_amount={rng.randint(1, 4)},facing={rng.choice(('north', 'south', 'east', 'west'))}]" if k < .45 else "short_grass" if k < .6 else "azure_bluet" if k < .64 else None
                if s: b[x, 1, z] = s
    path(b, top, -1, 1, 8, 14); snowdust(b, top, 2, warm)


# ------------------------------------------------------------ 归：末班车
def home(b):
    top = base(b, 3); rng = random.Random(5)
    # 轨道从虚空里来：越靠岛外，枕木越稀
    for x in range(-12, 31):
        out = max(0, x - 14)
        for z in range(-7, -2):
            if (x, z) in top: b[x, 0, z] = "gravel"
        if x < 24 or rng.random() < .55:
            if (x, -5) not in top: b[x, 0, -5] = "spruce_planks"
            if x % 2 == 0 and out < 12:
                for z in (-7, -6, -4, -3): b[x, 0, z] = "spruce_slab[type=top]"
            b[x, 1, -5] = "rail[shape=east_west]"
    b.box((-13, 1, -7), (-13, 1, -3), "red_concrete"); b[-13, 1, -5] = "white_concrete"; b[-13, 2, -5] = "ochre_froglight"   # 车挡
    # 站台
    b.box((-9, 1, -1), (13, 1, 5), "smooth_stone")
    for x in range(-9, 14):
        for z in range(-1, 6):
            if (x, z) not in top: del b[x, 1, z]
        if (x, 1, 0) in b: b[x, 1, 0] = "yellow_terracotta"
    b.box((-2, 1, 6), (2, 1, 6), "smooth_stone_slab[type=bottom]"); path(b, top, -1, 1, 7, 14)
    # 电车：米黄腰身、红裙，一头还在岛外
    L0, L1 = -4, 17
    b.box((L0, 2, -7), (L1, 2, -3), "red_concrete"); b.box((L0, 3, -7), (L1, 6, -3), "white_terracotta")
    b.box((L0, 7, -7), (L1, 7, -3), "light_gray_concrete"); b.box((L0 + 1, 8, -6), (L1 - 1, 8, -4), "smooth_stone_slab[type=bottom]")
    b.box((L0 + 1, 3, -6), (L1 - 1, 6, -4), "air"); b.box((L0 + 1, 2, -6), (L1 - 1, 2, -4), "spruce_planks")
    b.box((L0, 3, -7), (L1, 3, -3), "red_concrete"); b.box((L0 + 1, 3, -6), (L1 - 1, 3, -4), "air")
    for x in range(L0 + 1, L1):
        door = x in (1, 2, 12, 13)
        for z in (-7, -3):
            if door and z == -3: b.box((x, 3, z), (x, 5, z), "air")
            elif x % 5 not in (0,): b.box((x, 4, z), (x, 5, z), "yellow_stained_glass")
        if not door:
            b[x, 3, -6] = "red_nether_brick_stairs[facing=north]"
        if x % 4 == 0: b[x, 6, -5] = "ochre_froglight"
    for x in (L0, L1):
        b.box((x, 4, -6), (x, 5, -4), "yellow_stained_glass"); b[x, 6, -5] = "gold_block"
        for z in (-7, -3): b[x, 3, z] = "red_concrete"
    b[L0, 3, -6] = b[L0, 3, -4] = "shroomlight"
    for x in (L0 + 2, L0 + 3, L1 - 3, L1 - 2): b[x, 1, -7] = b[x, 1, -3] = "polished_blackstone"
    for x in (-1, 5, 11): b[x, 5, -1] = "light[level=12]"
    # 座位上的行李：给家里带的东西
    b[5, 4, -6] = "air"; b[5, 3, -5] = "barrel[facing=up]"; b[5, 4, -5] = "red_wool"; b[8, 3, -5] = "cake"
    # 候车亭与一盏等人的灯
    for x in (-8, -4): b.box((x, 2, 4), (x, 5, 4), "dark_oak_log[axis=y]")
    b.box((-9, 6, 1), (-3, 6, 5), "dark_oak_slab[type=bottom]"); b.box((-7, 2, 4), (-5, 2, 4), "spruce_stairs[facing=south]")
    b.box((-7, 3, 5), (-5, 5, 5), "dark_oak_planks"); b[-6, 5, 3] = "lantern[hanging=true]"
    b.box((9, 2, 4), (9, 5, 4), "spruce_fence"); b[9, 6, 4] = "spruce_planks"; b[8, 6, 4] = "spruce_fence"; b[8, 5, 4] = "lantern[hanging=true]"
    snowdust(b, top, 3)


# ------------------------------------------------------------ 时：绯红钟楼
def clock(b):
    top = base(b, 4); rng = random.Random(9)
    brick = lambda: rng.choice(("red_nether_bricks",)*5 + ("nether_bricks",))
    H = 24
    for y in range(1, H + 1):
        for x in range(-7, 8):
            for z in range(-11, -1):
                sx, sz = abs(x) == 7, z in (-11, -2)
                if not (sx or sz): continue
                b[x, y, z] = "polished_blackstone_bricks" if sx and sz else brick()
    for x in (-7, 7):
        for z in (-11, -2):
            b.box((x, 1, z), (x, H + 3, z), "polished_blackstone_bricks"); b[x, H + 4, z] = "gold_block"
    for y in (5, H): b.box((-8, y, -12), (8, y, -1), "polished_blackstone_brick_slab[type=bottom]"); b.box((-6, y, -10), (6, y, -3), "air")
    b.box((-6, H + 1, -10), (6, H + 1, -3), "deepslate_tiles")
    for k in range(1, 9):                                                 # 尖顶
        w = 7 - k*.8; d = 4.5 - k*.52
        for x in range(-7, 8):
            for z in range(-11, -1):
                if abs(x) <= w and abs(z + 6.5) <= d: b[x, H + 1 + k, z] = "deepslate_tiles"
    b.box((0, H + 9, -7), (0, H + 12, -6), "gold_block"); b.box((0, H + 9, -6), (0, H + 12, -6), "air")
    # 门洞与窗
    for x in (-4, 0, 4): b.box((x, 6, -2), (x, 6, -2), "red_nether_bricks")
    b.box((-1, 1, -2), (1, 4, -2), "air"); b[-1, 4, -2] = b[1, 4, -2] = "red_nether_bricks"
    for z in (-8, -5):
        for x in (-7, 7): b.box((x, 9, z), (x, 13, z), "orange_stained_glass"); b.box((x - (1 if x > 0 else -1), 9, z), (x - (1 if x > 0 else -1), 13, z), "shroomlight")
    # 钟面 R=7：十二个刻度，子时用金
    cy, r = 15, 7.4
    for x in range(-8, 9):
        for y in range(-8, 9):
            d = math.hypot(x, y)
            if d <= r - 1: b[x, cy + y, -1] = "smooth_quartz"
            elif d <= r + .35: b[x, cy + y, -1] = "gold_block"; b[x, cy + y, 0] = "polished_blackstone" if d > r - .4 else b.get((x, cy + y, 0), "air")
    for h in range(12):
        a = math.radians(90 - 30*h); x, y = round(5.4*math.cos(a)), round(5.4*math.sin(a))
        b[x, cy + y, -1] = "ochre_froglight" if h % 3 else "shroomlight"
    b.line((0, cy, 0), (round(5.6*math.cos(math.radians(120))), cy + 5, 0), "black_concrete")      # 分针 55
    b.line((0, cy, 0), (0, cy + 3, 0), "red_concrete"); b[0, cy, 0] = "gold_block"                  # 时针将至子
    for x, y, z in ((-9, 7, 2), (9, 7, 2), (0, 29, 2)): b[x, y, z] = "light[level=13]"
    # 停在半空的飞刀：全都指着同一个点
    G = math.pi*(3 - math.sqrt(5)); n = 0
    for i in range(24):
        u = .15 + .8*(i + .5)/24; q = math.sqrt(1 - u*u); rr = 9.5
        x, y, z = q*math.cos(G*i)*rr, u*rr + 3, q*math.sin(G*i)*rr + 6
        if z < 1 or abs(x) > 14: continue
        v = (-x, 4 - y, 6 - z); m = max(range(3), key=lambda k: abs(v[k]))
        f = (("west", "east"), ("down", "up"), ("north", "south"))[m][v[m] > 0]
        p = (round(x), round(y), round(z))
        if p[1] > 1 and p not in b: b[p] = f"end_rod[facing={f}]"; n += 1
    path(b, top, -1, 1, -1, 14)
    for s in (-3, 3): b[s, 1, 1] = "polished_blackstone_wall"; b[s, 2, 1] = "lantern"
    snowdust(b, top, 4)


# ------------------------------------------------------------ 见：隙间
def gap(b):
    top = base(b, 5, split=2.2); cy, H = 15, 12
    wid = lambda y: 7.6*max(0, 1 - (abs(y - cy)/H)**2)**.75
    for y in range(cy - H, cy + H + 1):
        w = wid(y)
        for x in range(-9, 10):
            d = w - abs(x)
            if d < 0: continue
            if d < 1.1:                                                   # 裂口的唇：外黑内紫
                b[x, y, 0] = b[x, y, -1] = "black_concrete"; b[x, y, -2] = b[x, y, -3] = "black_concrete"
            else:
                b[x, y, -3] = "black_concrete"; b[x, y, -2] = "magenta_concrete" if d < 2.1 else "purple_concrete"
                b[x, y, -1] = b[x, y, 0] = "air"
    # 眼睛只要几只，但要看得清：眼白、红瞳、黑瞳孔；视线都垂向来人
    def eye(x, y, a, c):
        for dx in range(-5, 6):
            for dy in range(-3, 4):
                if abs(dy) <= c*(1 - (dx/(a + .4))**2) + .3 and abs(dx) <= a and abs(x + dx) < wid(y + dy) - 1: b[x + dx, y + dy, -2] = "white_concrete"
        if a > 3:
            b.box((x - 1, y - 1, -2), (x + 1, y + 1, -2), "red_concrete"); b.box((x, y - 1, -2), (x, y, -2), "black_concrete")
        else: b[x, y, -2] = "red_concrete"
    eye(0, 15, 4, 2); eye(-2, 20, 2, 1); eye(3, 19, 1, .6); eye(2, 10, 2, 1); eye(-3, 10, 1, .6); eye(1, 23, 1, .6); eye(0, 6, 1, .6)
    for x, y in ((-3, 17), (3, 12), (0, 21), (0, 8)): b[x, y, 1] = "light[level=11]"
    for y0, s in ((cy + H + 1, 1), (cy - H - 1, -1)):                      # 两端的红蝴蝶结
        for x in range(1, 7):
            for dy in range(-3, 4):
                if abs(dy) <= .4 + x*.5 and not (x == 6 and dy == 0):
                    for sx in (-1, 1): b[sx*x, y0 + dy, 0] = "red_wool" if abs(dy) < x*.5 - .4 or x < 3 else "red_concrete"
        b.box((-1, y0 - 1, 0), (1, y0 + 1, 1), "red_concrete")
        if s > 0:                                                         # 飘带
            for sx in (-1, 1): b.line((sx*2, y0 - 2, 1), (sx*6, y0 - 9, 1), "red_wool"); b.line((sx*3, y0 - 2, 1), (sx*7, y0 - 9, 1), "red_wool")
        b[0, y0 + 2*s, 2] = "light[level=12]"
    # 被隙间吞进来的路牌，歪着
    b.line((-9, 1, 6), (-10, 6, 6), "light_gray_concrete"); b.sphere((-10, 8, 6), 1, "red_concrete"); b[-10, 8, 7] = "white_concrete"; b[-11, 8, 7] = b[-9, 8, 7] = "white_concrete"
    b.box((-1, 0, 7), (1, 0, 14), "stone_bricks"); b.box((-1, 0, 2), (1, 0, 6), "purple_stained_glass")
    for s in (-4, 4): b[s, 1, 9] = "polished_blackstone_wall"; b[s, 2, 9] = "soul_lantern"
    snowdust(b, top, 5)


# ------------------------------------------------------------ 月：真月亮掉在竹林里
def fallen_moon(b):
    top = base(b, 6); rng = random.Random(21); c = (1, 4, -4); r = 7
    crater = [(3, 6, -1, 2.6), (-3, 7, 1, 2.0), (1, 9, 1, 1.7), (5, 3, 1, 1.8), (-4, 3, 2, 1.8)]
    for x, z in top:                                                      # 砸出来的坑沿
        d = math.hypot(x - c[0], z - c[2])
        if 7.2 < d < 9.4 and not (abs(x) < 2 and z > 0): b[x, 1, z] = "snow_block" if rng.random() < .7 else "stone"; 
        elif 6 < d < 11 and rng.random() < .16 and z < 9: b[x, 0, z] = "stone"
    for dx in range(-r, r + 1):
        for dy in range(-r, r + 1):
            for dz in range(-r, r + 1):
                d = math.sqrt(dx*dx + dy*dy + dz*dz)
                if d > r + .3 or c[1] + dy < -2: continue
                p = (c[0] + dx, c[1] + dy, c[2] + dz)
                pit = any(math.dist(p, (c[0] + a, c[1] + e - 4, c[2] + f + 5)) < g for a, e, f, g in crater)
                if pit and d > r - .9: b[p] = "air"; continue
                b[p] = "end_stone" if pit else "sea_lantern" if d <= r - 1 and d > r - 3 else rng.choice(("smooth_quartz", "bone_block", "white_concrete", "calcite", "sea_lantern", "smooth_quartz"))
    # 竹
    cells = [t for t in top if math.hypot(t[0] - c[0], t[1] - c[2]) > 10 and math.hypot(*t) < 14.8 and not (abs(t[0]) < 5 and t[1] > 5)]
    for x, z in cells:
        if rng.random() < .42:
            h = rng.randint(8, 14); b[x, 0, z] = "podzol"
            for y in range(1, h + 1): b[x, y, z] = "bamboo[age=1,stage=1,leaves=%s]" % ("large" if y >= h - 1 else "small" if y >= h - 4 else "none")
    # 没捣完的年糕
    b[-3, 1, 9] = "stripped_oak_log[axis=y]"; b[-3, 2, 9] = "snow[layers=3]"
    b.box((-4, 1, 9), (-4, 3, 9), "oak_fence"); b[-3, 3, 9] = "stripped_oak_log[axis=x]"
    b[-3, 1, 11] = "spruce_slab[type=bottom]"
    b[4, 1, 10] = "stone_brick_wall"; b[4, 2, 10] = "lantern"
    path(b, top, -1, 1, 9, 14); snowdust(b, top, 6)


BUILD = [wish, spring, home, clock, gap, fallen_moon]


def place(w, Blueprint):
    w.signs, w.isles = [], []
    for i, (name, _, _, q, words) in enumerate(SPEC):
        b = Blueprint(); BUILD[i](b); cx, cy, cz = center(i)
        sx, sz = LAND[0] + 3, LAND[1] - 2
        for y in range(1, 4): b.pop((sx, y, sz), None)
        for x in range(-1, 2):
            for z in range(LAND[1] - 1, LAND[1] + 2):
                for y in range(1, 4): b.pop((x, y, z), None)
                b.setdefault((x, 0, z), "stone_bricks")
        b[sx, 0, sz] = "stone_bricks"
        w.stamp(b, cx, cy, cz, q)
        lx, lz = turn(*LAND, q); ox, oz = turn(sx, sz, q)
        w.isles.append(dict(name=name, c=(cx, cy, cz), land=(cx + lx, cy + 1, cz + lz), yaw=(180 + 90*q) % 360, words=words))
        w.signs.append(((cx + ox, cy + 1, cz + oz), 4*q, i))
    return [center(i) for i in range(6)]
