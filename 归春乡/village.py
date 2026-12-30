"""地上的人间：民居、院子、集市、村口、船。金色只留给天上，这里只有柴米油盐。

局部坐标与 Blueprint 相同，默认朝南(+z)，y=0 是地面。不放村民：人刚走开，茶还热着。
"""
import math
from islands import tube

ROOF = {"spruce_planks": "spruce_slab", "deepslate_tiles": "deepslate_tile_slab", "dark_oak_planks": "dark_oak_slab"}
KINDS = [  # 墙, 墙脚, 柱, 屋面, 层数
    ("packed_mud", "cobblestone", "spruce_log", "spruce_planks", 1),
    ("stone_bricks", "cobblestone", "dark_oak_log", "deepslate_tiles", 1),
    ("spruce_planks", "cobblestone", "stripped_dark_oak_log", "deepslate_tiles", 2),
    ("calcite", "stone_bricks", "calcite", "deepslate_tiles", 2),
]


def gable(b, W, zc, D, y, mat, wall, rng, side=1):
    """两坡悬山顶，屋脊沿 x。雪一片一片地积，靠近烟囱的地方化开。"""
    Z = D + 2; ph = rng.random()*6; slab = ROOF[mat]; hs = {}
    for z in range(-Z, Z + 1):
        d = Z - abs(z); v = .52*d + .035*d*d; t = math.floor(v*2)/2; hs[z] = t; dn = math.floor((.52*(d - 1) + .035*(d - 1)**2)*2)/2 if d else t
        for x in range(-W - side, W + side + 1):
            yt = y - 1 + int(t)
            for k in range(y - 1 + int(min(dn, t)), yt): b[x, k, zc + z] = mat
            if t % 1: b[x, yt, zc + z] = slab + "[type=bottom]"; b[x, yt - 1, zc + z] = mat if d else b.get((x, yt - 1, zc + z), "air")
            else:
                b[x, yt, zc + z] = mat
                if math.sin(x*.6 + ph) + math.sin(z*.8 + x*.3 + ph*2) > -1.2: b[x, yt + 1, zc + z] = f"snow[layers={1 + int(1.5 + 1.5*math.sin(x*.9 + z + ph))}]"
    for s in (-W, W):
        for z in range(-D, D + 1):
            for k in range(y, y - 1 + int(hs[z])): b[s, k, zc + z] = wall
    top = y - 1 + int(hs[0])
    for x in range(-W - side, W + side + 1): b[x, top + 1, zc] = "polished_blackstone_brick_slab[type=bottom]" if mat != "spruce_planks" else "spruce_log[axis=x]"
    return top + 1


def window(b, x, y, z, rng, side=True):
    """一扇两格宽的窗，外面两片木板窗。"""
    g = rng.choice(("yellow_stained_glass", "orange_stained_glass", "white_stained_glass", "yellow_stained_glass"))
    for i in (0, 1):
        for k in (0, 1): b[x + i, y + k, z] = g
    for i, f in ((-1, 0), (2, 0)):
        for k in (0, 1):
            if side and b.get((x + i, y + k, z + 1), "air") == "air": b[x + i, y + k, z + 1] = "spruce_trapdoor[facing=south,half=bottom,open=true]"


# ---------------------------------------------------------------- 院子里的东西：各占约 3×3
def woodpile(b, x, z, r):
    for i in range(-1, 2):
        for k in range(1, 3 + (i == 0)): b[x + i, k, z] = "spruce_log[axis=z]"
        b[x + i, 3 + (i == 0), z] = "snow[layers=2]"
    b[x + 1, 1, z + 1] = "stripped_spruce_log[axis=y]"; b[x + 1, 2, z + 1] = "stripped_spruce_wood"; b[x - 1, 1, z + 1] = "spruce_slab[type=bottom]"; b[x, 1, z + 2] = "leaf_litter[segment_amount=3,facing=south]"        # 劈到一半的柴和木屑

def jars(b, x, z, r):
    for i, k in ((-1, 0), (0, 0), (0, 1)): b[x + i, 1, z + k] = "decorated_pot"
    b[x + 1, 1, z] = "barrel[facing=up]"; b[x + 1, 2, z] = "snow[layers=1]"; b[x + 1, 1, z + 1] = "water_cauldron[level=3]"

def snowman(b, x, z, r):
    b[x, 1, z] = "snow_block"; b[x, 2, z] = "white_wool"; b[x, 3, z] = "carved_pumpkin[facing=south]"      # 两块都用雪会召唤出真的雪傀儡; b[x - 1, 2, z] = b[x + 1, 2, z] = "spruce_fence"
    b[x + 1, 1, z + 1] = "snow[layers=5]"; b[x - 1, 1, z + 2] = "snow[layers=4]"; b[x, 0, z + 2] = b[x + 1, 0, z + 2] = "gravel"; b[x - 1, 1, z - 1] = "red_carpet"     # 滚雪球露出的地，落下的围巾

def laundry(b, x, z, r):
    for i in (-2, 2): b.box((x + i, 1, z), (x + i, 3, z), "spruce_fence")
    for i in (-1, 0, 1): b[x + i, 3, z] = "bamboo_fence"
    for i, c in zip((-1, 0, 1), r.sample(("white", "light_blue", "brown", "red", "blue", "gray"), 3)): b[x + i, 2, z] = f"{c}_wool"

def table(b, x, z, r):
    b[x, 1, z] = "spruce_slab[type=top]"; b[x + 1, 1, z] = "spruce_slab[type=top]"
    b[x, 2, z] = r.choice(("cake", "flower_pot", "red_candle[candles=2,lit=true]")); b[x + 1, 2, z] = "flower_pot"
    b[x - 1, 1, z] = "spruce_stairs[facing=west]"; b[x + 2, 1, z] = "spruce_stairs[facing=east]"

def cart(b, x, z, r):
    for i in range(-1, 2):
        for k in (0, 1): b[x + i, 1, z + k] = "spruce_slab[type=top]"
        b[x + i, 1, z + 2] = b[x + i, 1, z - 1] = "dark_oak_trapdoor[facing=%s,half=bottom,open=true]" % "south" if i == 0 else "air"
    b[x - 1, 2, z] = b[x, 2, z] = b[x, 2, z + 1] = "hay_block[axis=x]"; b[x - 1, 3, z] = "snow[layers=2]"; b[x + 1, 2, z] = "barrel[facing=up]"
    b[x + 2, 1, z] = b[x + 2, 1, z + 1] = "spruce_fence"

def well(b, x, z, r):
    for i in range(-1, 2):
        for k in range(-1, 2): b[x + i, 0, z + k] = "stone_bricks"; b[x + i, 1, z + k] = "cobblestone" if i or k else "water"
    for i in (-1, 1): b.box((x + i, 2, z), (x + i, 3, z), "spruce_fence")
    for i in range(-1, 2):
        for k in (-1, 0, 1): b[x + i, 4, z + k] = "spruce_slab[type=bottom]" if k else "spruce_planks"
        b[x + i, 5, z] = "snow[layers=2]"
    b[x, 3, z] = "iron_chain[axis=y]"

def coop(b, x, z, r):                                                         # 菜窖和腌菜
    for i in range(-1, 2): b[x + i, 1, z] = "hay_block[axis=x]"; b[x + i, 2, z] = "snow[layers=2]" if i else "hay_block[axis=x]"
    b[x, 3, z] = "snow[layers=3]"; b[x, 1, z + 1] = "composter[level=4]"; b[x - 1, 1, z + 1] = "pumpkin"

def plum(b, x, z, r):
    """院里一株梅，枝上系着红。"""
    b.line((x, 1, z), (x + 1, 5, z), "dark_oak_wood")
    for e in ((x + 3, 6, z - 1), (x - 1, 7, z + 1), (x + 1, 7, z - 2)):
        b.line((x + 1, 5, z), e, "dark_oak_wood")
        for i in range(-1, 2):
            for j in range(0, 2):
                for k in range(-1, 2):
                    if abs(i) + j + abs(k) < 3 and r.random() < .75: b.setdefault((e[0] + i, e[1] + j, e[2] + k), "cherry_leaves[persistent=true]")
    b[x - 1, 6, z + 1] = "iron_chain[axis=y]"; b[x - 1, 5, z + 1] = "lantern[hanging=true]"

def anvil(b, x, z, r):
    b[x, 1, z] = "anvil[facing=east]"; b[x - 1, 1, z] = "furnace[facing=south,lit=true]"; b[x - 1, 2, z] = "cobblestone_wall"; b[x + 1, 1, z] = "grindstone[face=floor,facing=south]"; b[x - 1, 1, z + 1] = "water_cauldron[level=3]"

YARD = [woodpile, jars, snowman, laundry, table, cart, well, coop, plum, anvil]


def home(b, kind, W, D, rng, yard=True):
    """一户人家：屋在后，院在前。占地 x±(W+2)，z±(D+3)。"""
    wall, foot, post, mat, floors = KINDS[kind]; F = D - 3; B = -D - 3; zc = -3; P = D + 3
    b.box((-W - 2, -9, B - 1), (W + 2, -1, P), "cobblestone"); b.box((-W - 2, 0, B - 1), (W + 2, 0, P), "snow_block"); b.box((-W - 2, 1, B - 1), (W + 2, 18, P), "air")
    for f in range(floors):
        y = 5*f; b.box((-W, y, B), (W, y, F), "spruce_planks")
        for x in range(-W, W + 1):
            for z in range(B, F + 1):
                ex, ez = abs(x) == W, z in (B, F)
                if not (ex or ez): continue
                for k in range(1, 5):
                    m = foot if k == 1 and f == 0 else wall
                    if kind != 3 and ((ex and ez) or (ez and abs(x) == 2 and W > 4)): m = post + "[axis=y]"
                    elif k == 4 and kind != 3: m = f"{post}[axis={'x' if ez else 'z'}]"
                    b[x, y + k, z] = m
        for x in (-W + 1, W - 2):
            if f or abs(x) > 1: window(b, x, y + 2, F, rng)
        if f: window(b, 0, y + 2, F, rng)
        window(b, -1 if W % 2 else 0, y + 2, B, rng, False)
        for x in range(-W + 2, W - 1, 4): b[x, y + 4, zc] = "shroomlight"
    if kind == 2:                                                             # 二楼的木廊，晾着腊肉和玉米
        b.box((-W, 5, F + 1), (W, 5, F + 2), "spruce_planks")
        for x in range(-W, W + 1): b[x, 6, F + 2] = "spruce_fence"
        for x in (-W, W): b.box((x, 1, F + 2), (x, 9, F + 2), post + "[axis=y]"); b[x, 6, F + 1] = "spruce_fence"
        for x in range(-W + 1, W, 2): b[x, 9, F + 2] = "spruce_fence"; b[x, 8, F + 2] = rng.choice(("mangrove_fence", "bamboo_fence", "lantern[hanging=true]"))
    y = 5*floors; ridge = gable(b, W, zc, D, y, mat, wall, rng, 0 if kind == 3 else 1)
    if kind == 3:                                                             # 马头墙：山墙高过屋面，一级一级跌落，防火也好看
        for s in (-W - 1, W + 1):
            for z in range(-D - 1, D + 2):
                h = ridge + 1 - 2*((abs(z) + 1)//3); b.box((s, 1, zc + z), (s, h, zc + z), "calcite"); b[s, 1, zc + z] = foot; b[s, h + 1, zc + z] = "deepslate_tiles" if (abs(z) + 1) % 3 == 1 and z else "deepslate_tile_slab[type=bottom]"
    # 门、门边两条红纸、一对灯笼
    d = rng.choice(("spruce_door", "dark_oak_door", "mangrove_door")); op = "true" if rng.random() < .3 else "false"
    b[0, 1, F] = f"{d}[facing=north,half=lower,hinge=left,open={op}]"; b[0, 2, F] = f"{d}[facing=north,half=upper,hinge=left,open={op}]"; b[0, 0, F + 1] = "stone_bricks"
    for s in (-1, 1): b.box((s, 1, F), (s, 3, F), post + "[axis=y]" if kind != 3 else "stone_bricks"); b[s, 2, F + 1] = "red_wall_banner[facing=south]"
    b[0, 3, F] = "dark_oak_planks"; hang = 4
    for s in (-2, 2): b[s, hang, F + 1] = "lantern[hanging=true]" if (s, hang + 1, F + 1) in b and not b[s, hang + 1, F + 1].startswith(("air", "snow")) else "air"
    if kind == 3:                                                             # 门头的小披檐
        for x in range(-2, 3): b[x, 4, F + 1] = "deepslate_tiles"; b[x, 4, F + 2] = "deepslate_tile_slab[type=bottom]"; b[x, 5, F + 1] = "snow[layers=2]"
        for x in (-2, 2): b[x, 3, F + 1] = "lantern[hanging=true]"
    # 檐下挂的：红的是辣椒腊肉，黄的是玉米
    if kind < 2:
        for x in range(-W + 1, W):
            if abs(x) > 2 and rng.random() < .6 and not b.get((x, 5, F + 1), "air").startswith("air"): b[x, 4, F + 1] = rng.choice(("mangrove_fence", "bamboo_fence", "red_nether_brick_wall"))
    # 烟囱：柴火埋在烟道口，进游戏会冒烟
    cx = rng.choice((-1, 1))*(W - 1); cz = zc - 1
    b.box((cx, 1, cz), (cx, ridge, cz), "bricks" if kind != 0 else "cobblestone"); b[cx, 1, cz + 1] = "furnace[facing=south,lit=true]"; b[cx, ridge + 1, cz] = "campfire[lit=true,signal_fire=false]"; b[cx, ridge + 2, cz] = "brick_slab[type=bottom]"
    # 屋里：一桌年夜饭、灶台、床铺、粮食
    for x in (-1, 0, 1): b[x, 1, zc - 1] = "dark_oak_slab[type=top]"
    b[-1, 2, zc - 1] = "cake"; b[0, 2, zc - 1] = "red_candle[candles=3,lit=true]"; b[1, 2, zc - 1] = "flower_pot"
    for x in (-1, 1): b[x, 1, zc - 2] = "spruce_stairs[facing=south]"
    b[-cx, 1, B + 1] = "white_wool"; b[-cx, 1, B + 2] = "red_wool"; b[-cx, 1, F - 1] = "barrel[facing=up]"; b[cx, 1, F - 1] = "decorated_pot"
    if not yard: return b
    # 院子
    fence = ("spruce_fence", "cobblestone_wall", "spruce_fence", "stone_brick_wall")[kind]
    for x in range(-W - 2, W + 3):
        if abs(x) > 1: b[x, 1, P] = fence
    for z in range(F + 1, P): b[-W - 2, 1, z] = b[W + 2, 1, z] = fence
    for s in (-2, 2): b[s, 2, P] = "lantern" if s > 0 else "snow[layers=1]" if "wall" not in fence else "air"
    for z in range(F + 1, P + 1):
        for x in (-1, 0, 1):
            if x == 0 or rng.random() < .55: b[x, 0, z] = rng.choice(("dirt_path", "dirt_path", "gravel", "coarse_dirt"))
            if rng.random() < .22: b[x, 1, z] = "red_carpet"                    # 门前的鞭炮屑
    slots = [-(W + 3)//2 - 1, (W + 3)//2 + 1]; last = None
    for x in slots:
        f = rng.choice([p for p in YARD if p is not last and (W > 4 or p not in (laundry, cart))]); last = f; f(b, x, F + 3, rng)
    return b


# ---------------------------------------------------------------- 集市
def stall(b, what, rng):
    """摊位，朝 +z 卖东西。x±3，z -2..3。"""
    c1, c2 = {"food": ("brown", "white"), "lamp": ("red", "white"), "steam": ("white", "light_gray"), "print": ("red", "brown"), "cloth": ("blue", "white"), "veg": ("green", "white"), "pot": ("brown", "orange"), "fish": ("cyan", "white")}[what]
    b.box((-3, -6, -2), (3, 0, 2), "cobblestone"); b.box((-3, 1, -2), (3, 6, 3), "air")
    for x in (-3, 3): b.box((x, 1, -2), (x, 4, -2), "spruce_fence"); b.box((x, 1, 1), (x, 3, 1), "spruce_fence")
    for x in range(-3, 4):
        c = c1 if x % 2 else c2; b[x, 5, -2] = f"{c}_wool"; b[x, 5, -1] = f"{c}_wool"; b[x, 4, 0] = b[x, 4, 1] = f"{c}_wool"; b[x, 3, 2] = f"{c}_wool" if x % 2 else "air"
        if rng.random() < .5: b[x, 6, -1] = "snow[layers=2]"
        if abs(x) < 3: b[x, 1, 1] = "spruce_slab[type=top]" if x % 2 else "barrel[facing=up]"
    put = lambda items: [b.__setitem__((x, 2, 1), m) for x, m in zip(range(-2, 3), items)]
    if what == "food": put(("cake", "red_candle[candles=4]", "hay_block", "red_candle[candles=3]", "flower_pot")); b[0, 3, 1] = "red_candle[candles=4]"
    if what == "lamp":
        for x in (-2, 0, 2): b[x, 3, 1] = "iron_chain[axis=y]"; b[x, 2, 1] = "lantern[hanging=true]"
        for x in (-1, 1): b[x, 3, 0] = "shroomlight"; b[x, 2, 1] = "red_wool"
    if what == "steam":
        for x in (-2, -1, 1): b[x, 2, 1] = "bamboo_mosaic"; b[x, 3, 1] = "bamboo_mosaic_slab[type=bottom]"
        b[2, 1, 0] = "campfire[lit=true,signal_fire=false]"; b[2, 2, 0] = "water_cauldron[level=3]"; b[2, 2, 1] = "flower_pot"
    if what == "print":
        b.box((-3, 1, -2), (3, 4, -2), "spruce_planks"); put(("red_carpet", "white_carpet", "red_carpet", "flower_pot", "red_carpet"))
        for x in range(-2, 3): b[x, 4, -1] = ("red" if x % 2 == 0 else "orange") + "_wall_banner[facing=south]"
    if what == "cloth": put(("red_wool", "light_blue_wool", "white_wool", "blue_wool", "pink_wool")); b[-2, 1, -1] = "loom[facing=south]"
    if what == "veg": put(("melon", "pumpkin", "flower_pot", "moss_block", "pumpkin")); b[-2, 1, 2] = "composter[level=6]"; b[2, 1, 2] = "hay_block[axis=x]"
    if what == "pot": put(("decorated_pot", "flower_pot", "decorated_pot", "flower_pot", "decorated_pot")); b[-3, 1, 2] = b[3, 1, 2] = "decorated_pot"
    if what == "fish": put(("light_gray_wool", "water_cauldron[level=3]", "light_gray_wool", "flower_pot", "prismarine")); b[2, 1, 2] = "water_cauldron[level=3]"
    b[0, 3, 0] = "lantern[hanging=true]"
    return b


def bonfire(b, rng):
    """守岁的火堆，一圈圆木当凳子。"""
    b.cylinder((0, -8, 0), 5, 9, "cobblestone"); b.cylinder((0, 1, 0), 5, 8, "air"); b.cylinder((0, 0, 0), 5, 1, "coarse_dirt")
    for x in (-1, 0, 1):
        for z in (-1, 0, 1): b[x, 1, z] = "campfire[lit=true,signal_fire=true]" if x == 0 or z == 0 else "cobblestone"
    b[0, 0, 0] = "hay_block"; b[0, 2, 0] = "campfire[lit=true,signal_fire=true]"
    for x in (-1, 0, 1): b[x, 1, 4] = b[x, 1, -4] = "stripped_spruce_log[axis=x]"; b[4, 1, x] = b[-4, 1, x] = "stripped_spruce_log[axis=z]"
    b[1, 2, 4] = b[4, 2, -1] = b[-4, 2, 0] = "flower_pot"; b[-1, 2, -4] = "red_carpet"; b[3, 1, 3] = "barrel[facing=up]"; b[3, 2, 3] = "cake"; b[-3, 1, 3] = b[-3, 1, 2] = "spruce_log[axis=x]"
    return b


def boat(b, rng):
    """乌篷船，船头一盏灯。沿 x 方向，y=0 贴着水面。"""
    for x in range(-5, 6):
        w = 1 if abs(x) < 4 else 0
        for z in range(-w - 1, w + 2):
            e = abs(z) == w + 1 or abs(x) == 5
            if abs(x) == 5 and abs(z) > 0: continue
            b[x, 0, z] = "dark_oak_planks" if e else "spruce_slab[type=bottom]"
            if abs(x) >= 4 and e: b[x, 1, z] = "dark_oak_slab[type=bottom]"
    for x in range(-2, 3):
        for z in (-2, 2): b[x, 1, z] = "stripped_dark_oak_log[axis=x]"
        for z in (-1, 0, 1): b[x, 3 if z == 0 else 2, z] = "stripped_dark_oak_log[axis=x]" if x % 2 else "black_terracotta"
        b[x, 3, 0] = "dark_oak_slab[type=bottom]"; b[x, 2, 0] = "black_terracotta"
    b[4, 1, 0] = "spruce_fence"; b[4, 2, 0] = "spruce_fence"; b[4, 3, 0] = "lantern"; b[0, 1, 0] = "air"; b[-1, 1, 1] = "barrel[facing=up]"
    return b


# ---------------------------------------------------------------- 村口
def entrance(w, B, rng, ground):
    """一道旧木寨门，两段矮石墙，一棵系满红布的老树，一间看门人的小屋。"""
    b = B()
    log, beam = "stripped_spruce_log[axis=y]", "stripped_spruce_log[axis=x]"
    for s in (-1, 1):
        for x, h in ((8, 13), (13, 9)):
            b.box((s*x - 1, -6, -1), (s*x + 1, 0, 1), "cobblestone"); b[s*x, 1, 0] = "cobblestone"
            for i, k in ((1, 0), (-1, 0), (0, 1), (0, -1)): b[s*x + i, 1, k] = "cobblestone_wall"
            b.box((s*x, 2, 0), (s*x, h, 0), log)
            b.line((s*x, 5, 2), (s*x, 2, 3), "spruce_fence"); b.line((s*x, 5, -2), (s*x, 2, -3), "spruce_fence")
        b.box((s*9, 8, 0), (s*14, 8, 0), beam); b.box((s*9, 6, 0), (s*12, 6, 0), "spruce_fence")
        b[s*7, 10, 0] = "spruce_stairs[facing=%s,half=top]" % ("east" if s > 0 else "west")
    b.box((-9, 11, 0), (9, 11, 0), beam); b.box((-9, 13, 0), (9, 13, 0), beam)
    for x in range(-7, 8): b[x, 12, 0] = "spruce_planks" if abs(x) < 4 else "spruce_fence"
    def cover(cx, half, y, Z):
        ph = rng.random()*6
        for x in range(cx - half, cx + half + 1):
            for z in range(-Z, Z + 1):
                t = (Z - abs(z))*.75; t = math.floor(t*2)/2; yt = y + int(t)
                if t % 1: b[x, yt, z] = "spruce_slab[type=bottom]"; b[x, yt - 1, z] = "spruce_planks" if abs(z) < Z else "air"
                else:
                    b[x, yt, z] = "spruce_planks"
                    if math.sin(x*.7 + ph) + math.sin(z + x*.3) > -.5: b[x, yt + 1, z] = f"snow[layers={2 + (x*7 + z*3) % 3}]"
            b[x, y + int(Z*.75) + 1, 0] = "spruce_log[axis=x]"
    cover(0, 11, 14, 4); cover(-12, 3, 10, 3); cover(12, 3, 10, 3)
    for x, y in ((-5, 10), (5, 10), (-11, 7), (11, 7)):                       # 朴素的红灯笼
        b[x, y, 0] = "iron_chain[axis=y]"; b[x, y - 1, 0] = "mangrove_planks"; b[x, y - 2, 0] = "shroomlight"; b[x, y - 3, 0] = "mangrove_slab[type=top]"
        for i, k, f in ((1, 0, "east"), (-1, 0, "west"), (0, 1, "south"), (0, -1, "north")): b[x + i, y - 2, k] = f"mangrove_trapdoor[facing={f},half=bottom,open=true]"
    for s in (-1, 1): b[s*8, 6, 1] = "red_wall_banner[facing=south]"
    # 矮石墙，年头久了，高低不齐
    for s in (-1, 1):
        for x in range(14, 33):
            h = 3 + round(.8*math.sin(x*.7 + s)); b.box((s*x, -6, -1), (s*x, h, 1), "cobblestone")
            for k in range(1, h + 1):
                for z in (-1, 1): b[s*x, k, z] = rng.choice(("cobblestone", "stone_bricks", "mossy_cobblestone", "cobblestone", "andesite"))
            b.box((s*x, h + 1, -1), (s*x, h + 1, 1), "cobblestone_slab[type=bottom]"); b[s*x, h + 1, 0] = "snow_block"
    # 老树：没有叶子，全是红布条和灯
    T = (19, 9); ends = [(25, 15, 6), (13, 16, 12), (20, 19, 13), (17, 17, 3), (27, 12, 13), (22, 21, 8), (12, 13, 7)]
    tube(b, (T[0], -2, T[1]), (T[0] + 1, 9, T[1]), 1.9, 1.2, (1.5, 0, .5), "dark_oak_wood")
    for e in ends:
        tube(b, (T[0] + 1, 8, T[1]), e, 1, .4, (0, 1.5, 0), "dark_oak_wood")
        for i, k in ((2, 1), (-2, 1), (0, 3)): b.line(e, (e[0] + i, e[1] + 2, e[2] + k - 1), "dark_oak_fence")
    for n, (x, y, z) in enumerate([p for p, m in list(b.items()) if m.startswith("dark_oak_wood") and p[1] > 9 and p[2] > 1]):
        if n % 5 == 0 and (x, y - 1, z) not in b:
            m = ("mangrove_fence", "lantern", "mangrove_fence")[n//5 % 3]
            if m == "lantern": b[x, y - 1, z] = "iron_chain[axis=y]"; b[x, y - 2, z] = "lantern[hanging=true]"
            else: b[x, y - 1, z] = b[x, y - 2, z] = m
    for x, y, z in ends: b.setdefault((x, y + 1, z), "snow[layers=2]")
    b[19, 1, 13] = "stone_brick_wall"; b[19, 2, 13] = "smooth_stone_slab[type=bottom]"
    for x, z, yaw in ((17, 13, 270), (21, 13, 90)): b[x, 1, z] = "stone_brick_stairs[facing=%s]" % ("west" if x < 19 else "east")
    # 告示板、柴车、路边的石灯
    for x in (-16, -12): b.box((x, 1, 8), (x, 4, 8), "spruce_fence")
    b.box((-15, 2, 8), (-13, 3, 8), "spruce_planks"); b.box((-16, 5, 8), (-12, 5, 8), "spruce_slab[type=bottom]"); b[-14, 4, 8] = "spruce_fence"
    for x, k in ((-15, 3), (-14, 2), (-13, 3)): b[x, k, 9] = "birch_wall_sign[facing=south]"
    c = B(); cart(c, 0, 0, rng); [b.__setitem__((x + 10, y, z + 9), m) for (x, y, z), m in c.items()]
    for s in (-1, 1):
        for z in (12, 24, 34): b.box((s*8, 1, z), (s*8, 3, z), "spruce_fence"); b[s*8, 4, z] = "lantern"
    w.stamp(b, 0, ground, 134)
    h = B(); home(h, 0, 4, 3, rng, False); woodpile(h, 3, 2, rng); w.stamp(h, -23, ground, 147, 3)
