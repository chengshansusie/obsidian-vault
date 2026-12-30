"""东方木构通用件：歇山顶、斗拱、鸟居、栏杆。islands.py 与 town.py 共用。"""
import math

SLAB = {"waxed_oxidized_cut_copper": "waxed_oxidized_cut_copper_slab", "waxed_cut_copper": "waxed_cut_copper_slab", "deepslate_tiles": "deepslate_tile_slab", "dark_oak_planks": "dark_oak_slab"}
# 配色：fin 脊端饰物, ridge 正脊, raft 椽子(两色), accent 山花竖条, dou 斗拱四拍(仅木色), bracket 挑出的拱
GILDED = dict(fin="gold_block", ridge="polished_blackstone_bricks", ridge2="polished_blackstone_brick_slab[type=bottom]", raft=("crimson_planks", "stripped_mangrove_log[axis=y]"), accent="red_concrete")
WOODEN = dict(fin="stripped_dark_oak_log[axis=y]", ridge="stripped_dark_oak_log[axis=x]", ridge2="dark_oak_slab[type=bottom]", raft=("mangrove_planks", "dark_oak_planks"), accent="stripped_mangrove_log[axis=y]",
              dou=("dark_oak_planks", "mangrove_planks", "dark_oak_planks", "spruce_planks"), bracket=("mangrove_stairs", "mangrove_planks"))


def xieshan(b, cx, y, cz, hx, hz, over, gable, mat, trim, rise=.52, lift=3.2, snow=None, wall="white_concrete", swap=False, pal=GILDED):
    """歇山顶：前后两坡到顶，两山先出披檐再收成三角山花。屋脊沿 x（swap 时沿 z）。返回屋脊高度。"""
    X, Z = hx + over, hz + over; H = {}; small = Z <= 7
    if small: lift = min(lift, 1.4)
    prof = lambda d: rise*d**1.24
    def at(x, yy, z, s):
        if swap:
            x, z = z, x
            for p, q in (("facing=south", "facing=E"), ("facing=north", "facing=W"), ("axis=x", "axis=Z")): s = s.replace(p, q)
            s = s.replace("=E", "=east").replace("=W", "=west").replace("=Z", "=z")
        b[cx + x, yy, cz + z] = s
    for x in range(-X, X + 1):
        for z in range(-Z, Z + 1):
            dz, dx = Z - abs(z), X - abs(x); d = dz if abs(x) <= gable else min(dz, dx)
            c = (abs(x)/X*abs(z)/Z)**5; H[x, z] = prof(d) + lift*c*max(0, 1 - min(dx, dz)/6)
    top = prof(Z)
    for (x, z), v in H.items():
        t = math.ceil(v - .2) if z == 0 and abs(x) <= gable else math.floor(v*2)/2; yt = int(t); nb = [H.get((x + i, z + k)) for i, k in ((1, 0), (-1, 0), (0, 1), (0, -1))]
        edge = None in nb; low = min([n for n in nb if n is not None])
        if abs(x) == gable + 1: low = v
        lo = min(int(low), yt)
        m = trim if edge or abs(x) == gable else mat
        for k in range(lo, yt): at(x, y + k, z, m)
        if t % 1 and m == mat and mat in SLAB: at(x, y + yt, z, SLAB[mat] + "[type=bottom]"); at(x, y + yt - 1, z, mat)
        else:
            at(x, y + yt, z, m)
            if snow and not edge and snow(x, z): at(x, y + yt + 1, z, f"snow[layers={1 + int(2.9*snow(x, z))}]")
        if not edge and min(X - abs(x), Z - abs(z)) < over:                 # 檐底椽子，一深一浅
            a = x if Z - abs(z) < X - abs(x) else z
            at(x, y + min(lo, yt - 1) - (1 if lo == yt else 0), z, pal["raft"][a % 2 == 0])
    for s in (-1, 1):                                                       # 山花
        for z in range(-Z, Z + 1):
            for k in range(int(prof(X - gable - 1)), int(prof(Z - abs(z)))): at(s*(gable - 1), y + k, z, wall if abs(z) % 3 else pal["accent"])
        at(s*(gable + 1), y + int(top) - 2, 0, pal["fin"]); at(s*gable, y + int(top) - 2, 0, pal["fin"])
    r = y + math.ceil(top - .2) + 1
    for x in range(-gable, gable + 1): at(x, r, 0, pal["ridge"]); at(x, r + 1, 0, pal["ridge2"])
    for s in (-1, 1):                                                       # 吻兽换成卷云金饰
        at(s*gable, r + 1, 0, pal["fin"])
        if not small: at(s*gable, r + 2, 0, pal["fin"]); at(s*(gable - 1), r + 1, 0, pal["fin"]); at(s*(gable + 1), r, 0, pal["fin"])
        for sz in (-1, 1): at(s*X, y + int(H[X, Z]) + (not small), sz*Z, pal["fin"])
    return r


def dougong(b, cx, y, cz, hx, hz, pal=WOODEN):
    """墙头一圈斗拱：向外挑一格。"""
    for x in range(-hx, hx + 1):
        for z in range(-hz, hz + 1):
            ex, ez = abs(x) == hx, abs(z) == hz
            if not (ex or ez): continue
            a = x if ez else z; b[cx + x, y, cz + z] = pal["dou"][a % 4]
            ox, oz = (0, 1 if z > 0 else -1) if ez else (1 if x > 0 else -1, 0)
            if a % 2 == 0:
                f = {(0, 1): "north", (0, -1): "south", (1, 0): "west", (-1, 0): "east"}[ox, oz]
                b[cx + x + ox, y, cz + z + oz] = f"{pal['bracket'][0]}[facing={f},half=top]"; b[cx + x + ox, y + 1, cz + z + oz] = pal["bracket"][1]


def torii(b, x, y, z, w, h, props=False):
    """鸟居：全木，细柱、双梁，笠木两端起翘。props 时加前后稚儿柱（两部鸟居）。"""
    for s in (-w, w):
        b.box((x + s, y + 1, z), (x + s, y + h, z), "stripped_mangrove_log[axis=y]"); b[x + s, y + 1, z] = "polished_blackstone"
        if props:
            for i, k in ((1, 0), (-1, 0), (0, 1), (0, -1)): b[x + s + i, y + 1, z + k] = "polished_blackstone_slab[type=bottom]"
            for k in (-3, 3): b.box((x + s, y + 1, z + k), (x + s, y + 5, z + k), "mangrove_fence"); b[x + s, y + 1, z + k] = "polished_blackstone"; b[x + s, y + 6, z + k] = "dark_oak_slab[type=bottom]"
            b.box((x + s, y + 4, z - 3), (x + s, y + 4, z + 3), "mangrove_slab[type=top]"); b[x + s, y + 4, z] = "stripped_mangrove_log[axis=y]"
    n = y + h - 3 - (1 if props else 0); b.box((x - w - 2, n, z), (x + w + 2, n, z), "stripped_mangrove_log[axis=x]")
    for s in (-1, 1): b[x + s*(w + 1), n + 1, z] = "mangrove_slab[type=bottom]"
    b.box((x, n + 1, z), (x, y + h, z), "dark_oak_planks" if props else "stripped_mangrove_log[axis=y]")
    L = w + (5 if props else 3)
    for i in range(-L, L + 1):
        c = 2.3*(abs(i)/L)**3 if props else 1.3*(abs(i)/L)**3; t = math.floor(c*2)/2; yy = y + h + 1 + int(t)
        if abs(i) < L: b[x + i, yy, z] = "stripped_mangrove_log[axis=x]"
        if t % 1: b[x + i, yy + 1, z] = "dark_oak_planks"
        else: b[x + i, yy + 1, z] = "dark_oak_slab[type=bottom]"
        if t >= 1: b[x + i, yy, z] = "dark_oak_planks" if abs(i) > w + 2 else "stripped_mangrove_log[axis=x]"
        if props:
            for k in (-1, 1):
                b[x + i, yy + 1, z + k] = "dark_oak_planks" if t % 1 else "dark_oak_slab[type=bottom]"
                if t >= 1: b[x + i, yy, z + k] = "dark_oak_planks"
    if props:                                                               # 注连绳与纸垂
        for i in range(-w + 1, w): b[x + i, n - 1 - (abs(i) < w - 2), z] = "stripped_birch_log[axis=x]"
        for i in (-3, 0, 3): b[x + i, n - 3, z] = "white_wool"; b[x + i, n - 4, z] = "pale_oak_fence"


def rail(b, cells, y, post="stripped_mangrove_log[axis=y]", every=4, bar="crimson_fence", cap=None):
    """朱栏：望柱加柱头，中间是栅栏。"""
    for i, (x, z) in enumerate(cells):
        if i % every == 0: b[x, y, z] = post; b[x, y + 1, z] = cap or ("gold_block" if i % (every*2) == 0 else "red_nether_brick_slab[type=bottom]")
        else: b[x, y, z] = bar
