"""一个玩家的家：从第一晚的土屋一路长出来，到现在还没盖完。

python home.py --accept-eula --java <java25>        # 官方服务端烘焙成存档，并回读核对
"""
import json, math, re
from cottage import BASE, args, bake
from town import Blueprint

I = []; CMD = []; O = 24
UP = {"n": (0, -1), "s": (0, 1), "w": (-1, 0), "e": (1, 0)}


def put(item, x, y, z, yaw=0, flat=True, s=.45, comp=None): I.append((item, x, y, z, yaw, flat, s, comp))
def q(s): return json.dumps(s, ensure_ascii=False)
def sign(x, y, z, *t): CMD.append(f"data merge block {x} {y + BASE} {z} {{front_text:{{messages:[{','.join(q(i) for i in (list(t) + [''] * 4)[:4])}]}}}}")
def frame(x, y, z, face, item): CMD.append(f'summon minecraft:item_frame {x} {y + BASE} {z} {{Pos:[{x}.5d,{y + BASE}.5d,{z}.5d],block_pos:[I;{x},{y + BASE},{z}],Facing:{dict(n=2, s=3, w=4, e=5)[face]}b,Tags:[home_frame],Item:{{id:"minecraft:{item}",count:1}}}}')
def painting(x, y, z, face, v): CMD.append(f'summon minecraft:painting {x} {y + BASE} {z} {{Pos:[{x}.5d,{y + BASE}.5d,{z}.5d],block_pos:[I;{x},{y + BASE},{z}],facing:{dict(s=0, w=1, n=2, e=3)[face]}b,Tags:[home_frame],variant:"minecraft:{v}"}}')
def pet(kind, x, y, z, yaw, name, extra): CMD.append(f'summon minecraft:{kind} {x} {y + BASE} {z} {{Tags:[home_pet],Owner:[I;1,2,3,4],Sitting:1b,PersistenceRequired:1b,Rotation:[{yaw}f,0f],CustomName:{q(name)},{extra}}}')


def fill(x, y, z, *stuff):
    """箱子里放真东西：(物品, 数量[, 名字])。"""
    it = [f'{{Slot:{i}b,id:"minecraft:{s[0]}",count:{s[1]}' + (f',components:{{"minecraft:custom_name":{q(s[2])}}}' if len(s) > 2 else "") + "}" for i, s in enumerate(stuff)]
    CMD.append(f"data merge block {x} {y + BASE} {z} {{Items:[{','.join(it)}]}}")


DIARY = ["第1天\n\n天黑得太快了。用土垒了个小屋，点了一支火把，抱着木镐坐到天亮。\n\n外面一直有东西在叫。", "第3天\n\n盖了间像样的木屋。全是橡木，因为我只有橡木。\n\n土屋没拆。以后好笑话自己。",
         "第9天\n\n苦力怕把土屋炸了个角。拿圆石补上了。\n\n明明已经不住那儿了，还是跑出去补了。", "第21天\n\n煤球跟我下矿，掉进岩浆里了。\n\n我本来可以让它坐在家里的。", "第22天\n\n在樱花树下给它立了块石头。树苗是从很远的地方背回来的。",
         "第40天\n\n雪地里遇见一只白狗，用了九根骨头。叫它年糕。\n\n以后每次出门前，先让它坐好。", "第58天\n\n大屋盖好了，屋顶拆了三次。\n\n第一把木镐没舍得烧，挂在壁炉上面。", "第63天\n\n来了一只橘猫，一屁股坐在装钻石的箱子上，不让开。\n\n行吧，你是掌柜。",
         "第80天\n\n花房好了。往后每去一个地方，就带一盆花回来。\n\n喇叭学会了苦力怕的嘶嘶声。我差点把花房拆了。", "第100天\n\n过年了。门是新换的，红的。\n\n东边还想盖座观星塔，先立了几根桩子。不急，这儿住得挺好。", "第101天\n\n\n\n\n（空白的本子在床头。）"]


def ground(b):
    n = lambda x, z: math.sin(x*.41 + z*.23) + math.sin(z*.37 - x*.29 + .7)
    for x in range(-O, O):
        for z in range(-O, O):
            if math.hypot(x + .5, z + .5) <= 23.4: b[x, 0, z] = "snow_block"; b[x, 1, z] = f"snow[layers={round(3 + .95*n(x, z))}]"


def spruce(b, x, z, h):
    for y in range(1, h): b[x, y, z] = "spruce_log[axis=y]"
    b[x, 0, z] = "dirt"
    for y in range(3, h + 2):
        r = (h + 1 - y)*.42 + .3 if (h - y) % 2 == 0 else (h + 1 - y)*.42 - .7
        if y > h: r = 0
        for i in range(-4, 5):
            for k in range(-4, 5):
                if math.hypot(i, k) <= max(r, 0) + .2 and b.get((x + i, y, z + k), "air")[:6] in ("air", "snow[l"): b[x + i, y, z + k] = "spruce_leaves[persistent=true]"
    for (i, y, k), v in list(b.items()):                        # 每层枝叶上压一点雪
        if v.startswith("spruce_leaves") and abs(i - x) < 5 and abs(k - z) < 5 and (i, y + 1, k) not in b: b[i, y + 1, k] = f"snow[layers={1 + (i*3 + k*5 + y) % 3}]"


def shell(b):
    """大屋：石脚、白灰墙、深色木架，陡屋顶。"""
    base = ("stone_bricks", "cobblestone", "stone_bricks", "andesite", "stone_bricks", "mossy_stone_bricks")
    for x in range(-4, 5):
        for z in range(-4, 5):
            edge = abs(x) == 4 or abs(z) == 4; post = abs(x) == 4 and abs(z) == 4; b[x, 0, z] = "dirt"
            b[x, 1, z] = base[(x*5 + z*3) % 6] if edge else "spruce_planks"
            for y in range(2, 12): b[x, y, z] = "air"
            for y in range(2, 6): b[x, y, z] = "spruce_log[axis=y]" if post else base[(x + z*3) % 6] if edge and y == 2 else "calcite" if edge else "air"
            b[x, 6, z] = "spruce_log[axis=x]" if abs(z) == 4 else "spruce_log[axis=z]" if abs(x) == 4 else "spruce_planks"
            if edge: b[x, 7, z] = "spruce_log[axis=y]" if post else "calcite"
    for z in (-4, 4):
        for y in range(8, 12):
            for x in range(y - 11, 12 - y): b[x, y, z] = "calcite"
        for x in (-2, 2): b.box((x, 7, z), (x, 9, z), "stripped_spruce_log[axis=y]")
    for x in range(-5, 6):
        for z in range(-5, 6):
            y = 12 - abs(x); f = "east" if x < 0 else "west"
            if abs(z) == 5 or abs(x) == 5: b[x, y, z] = f"spruce_stairs[facing={f},half=bottom]" if x else "spruce_slab[type=bottom]"
            else:
                b[x, y, z] = "spruce_planks"; d = math.hypot(x, z + 5)
                if d > 2.4: b[x, y + 1, z] = f"snow[layers={(5 if x else 6) - (d < 3.5)*3 - (abs(z) == 4)}]"
    for x in range(-3, 4):
        for z in (-3, -2, -1, 0, 1, 2, 3):
            for y in range(7, 12 - abs(x)): b[x, y, z] = "air"
    # 朝南的大窗；床就在窗下
    for x in (-1, 0, 1): b[x, 8, 4] = b[x, 9, 4] = "glass_pane"; b[x, 7, 4] = "stripped_spruce_log[axis=x]"
    b[0, 10, 4] = "glass_pane"
    for x in (-1, 0, 1): b[x, 7, 5] = "spruce_trapdoor[facing=south,half=top,open=false]"
    for x, c in ((-1, "potted_poppy"), (1, "potted_azure_bluet")): b[x, 8, 5] = c
    b[0, 8, 5] = "snow[layers=1]"


def hearth(b):
    st = ("cobblestone", "stone_bricks", "andesite", "cobblestone", "mossy_cobblestone")
    for x in range(-2, 3):
        for y in range(1, 8): b[x, y, -5] = st[(x*3 + y*2) % 5]
        for y in range(2, 6): b[x, y, -4] = st[(x + y*3) % 5]
    for y in range(8, 15):
        for x in ((-1, 0, 1) if y < 10 else (0,)): b[x, y, -5] = st[(x*2 + y) % 5]
    for x in (-1, 0, 1): b[x, 0, -5] = "dirt"
    b[0, 2, -4] = "campfire[lit=true,facing=south,signal_fire=false]"; b[0, 3, -4] = "air"; b[0, 1, -4] = "bricks"; b[0, 2, -5] = b[0, 3, -5] = "bricks"
    for x in (-1, 1): b[x, 2, -4] = b[x, 3, -4] = "bricks"
    b[0, 4, -4] = "chiseled_stone_bricks"; b[0, 15, -5] = "campfire[lit=true,signal_fire=false]"
    for k, f in ((( 1, 0), "east"), ((-1, 0), "west"), ((0, 1), "south"), ((0, -1), "north")): b[k[0], 15, -5 + k[1]] = f"spruce_trapdoor[facing={f},half=bottom,open=true]"
    # 壁炉架：不是钻石镐，是第一把木镐
    for x in range(-2, 3): b[x, 4, -3] = "spruce_slab[type=top]"
    b[-2, 5, -3] = "white_candle[candles=3,lit=true]"; b[-1, 5, -3] = "potted_oxeye_daisy"; b[2, 5, -3] = "white_candle[candles=2,lit=true]"; frame(0, 5, -3, "s", "wooden_pickaxe")
    b[-2, 2, -3] = "spruce_log[axis=x]"; b[-2, 3, -3] = "air"


def living(b):
    for x in range(-1, 2):
        for z in range(-2, 2): b[x, 2, z] = "red_carpet" if z in (-1, 0) else "white_carpet"
    b[-3, 2, -2] = b[-3, 2, -1] = "spruce_stairs[facing=west,half=bottom]"; b.box((-3, 2, -3), (-3, 4, -3), "bookshelf"); b[-3, 5, -3] = "decorated_pot"
    # 飘窗：垫子、看了一半的书
    for x in (-3, -2, -1):
        b[x, 1, 5] = "stone_bricks"; b[x, 0, 5] = "dirt"; b[x, 2, 5] = "spruce_planks"; b[x, 3, 5] = b[x, 4, 5] = "glass"; b[x, 5, 5] = "spruce_slab[type=top]"; b[x, 6, 5] = "snow[layers=3]"
        b[x, 2, 4] = "spruce_planks"; b[x, 3, 4] = {-3: "red_carpet", -2: "white_carpet", -1: "white_carpet"}[x]; b[x, 4, 4] = "air"
    put("book", -1.45, 3.09, 4.45, 25, True, .4)
    # 门、门廊
    b[1, 5, 4] = b[2, 5, 4] = b[3, 5, 4] = "calcite"; b[2, 4, 4] = "spruce_log[axis=x]"
    for h, y in (("lower", 2), ("upper", 3)): b[2, y, 4] = f"mangrove_door[facing=north,half={h},hinge=left,open=false]"
    for x in range(0, 5):
        for z in (5, 6, 7): b[x, 0, z] = "dirt"; b[x, 1, z] = "spruce_planks"; b[x, 5, z] = "spruce_log[axis=x]" if z == 6 else "spruce_slab[type=top]"; b[x, 6, z] = f"snow[layers={10 - z - (x == 4)}]"
        for z in (5, 6): b[x, 2, z] = "air"
    for x in (0, 4): b.box((x, 2, 7), (x, 4, 7), "spruce_fence"); b[x, 2, 6] = "spruce_fence"
    for x in (1, 2, 3): b[x, 1, 8] = "stone_brick_slab[type=bottom]"; b[x, 0, 8] = "dirt"
    b[1, 4, 6] = "lantern[hanging=true]"; b[4, 2, 5] = "barrel[facing=up]"; b[4, 3, 5] = "potted_fern"
    put("leather_boots", .5, 2.02, 5.55, 170, True, .5)
    # 日记摊在门边的讲台上
    b[0, 2, 3] = "lectern[facing=north,has_book=true]"
    CMD.append(f'data merge block 0 {2 + BASE} 3 {{Book:{{id:"minecraft:written_book",count:1,components:{{"minecraft:written_book_content":{{title:"住在这里",author:"我",pages:[{",".join(q(p) for p in DIARY)}]}}}}}},Page:0}}')
    # 楼梯；底下一格不浪费，全塞了桶
    for i, z in enumerate((1, 0, -1, -2, -3)):
        b[3, 2 + i, z] = "spruce_stairs[facing=north,half=bottom]"; b[3, 6, z] = "air" if i < 4 else b[3, 6, z]
        for y in range(2, 2 + i): b[3, y, z] = "barrel[facing=west]" if y < 4 else "spruce_planks"
    fill(3, 2, 0, ("lantern", 12), ("red_carpet", 7), ("red_dye", 5), ("paper", 23)); fill(3, 2, -1, ("firework_rocket", 48, "零点放"), ("gunpowder", 19))
    b[-1, 5, 1] = "lantern[hanging=true]"
    put("bowl", 1.85, 2.02, -2.4, 0, True, .45); put("bone", 1.9, 2.04, -2.35, 40, True, .38)                         # 年糕的碗


def cabin(b):
    """老屋：第三天盖的，全是橡木。后来成了厨房和仓库。"""
    top = {-3: 5, -2: 6, -1: 7, 0: 8, 1: 8, 2: 7, 3: 6, 4: 5}
    for x in range(-12, -4):
        for z in range(-2, 4):
            edge = x == -12 or z in (-2, 3); post = x in (-12, -5) and z in (-2, 3); b[x, 0, z] = "dirt"; b[x, 1, z] = "cobblestone" if edge else "oak_planks"
            for y in range(2, top[z]): b[x, y, z] = ("oak_log[axis=y]" if post and y < 6 else "cobblestone" if y == 2 else "oak_planks") if edge else "air"
    for x in range(-13, -4):
        for z, y in top.items():
            if x == -13 or z in (-3, 4): b[x, y, z] = f"oak_stairs[facing={'south' if z < 1 else 'north'},half=bottom]"
            else: b[x, y, z] = "oak_planks"; b[x, y + 1, z] = f"snow[layers={(4, 5, 4, 3)[(x*3 + z) % 4]}]"
    for y in (2, 3, 4):
        for z in (0, 1): b[-4, y, z] = "air"
    b[-4, 5, 0] = b[-4, 5, 1] = "stripped_spruce_log[axis=z]"
    b[-6, 2, 3] = b[-6, 3, 3] = "birch_planks"                                                                         # 老门洞，用桦木堵上了
    for x in (-11, -10, -9, -8): b[x, 3, 3] = "glass_pane" if x in (-10, -9) else b[x, 3, 3]; b[x, 4, 3] = b[x, 3, 3] if x in (-10, -9) else "oak_planks"
    # 仓库：一列一种，标签挂在上头；最后一列谁也说不清装了什么
    cat = [("cobblestone", [("cobblestone", 64)]*9 + [("deepslate", 64)]*4 + [("granite", 41), ("diorite", 37)]), ("oak_log", [("oak_log", 64)]*4 + [("spruce_log", 64)]*3 + [("cherry_log", 22), ("birch_planks", 6, "堵门剩的")]),
           ("iron_ingot", [("iron_ingot", 53), ("copper_ingot", 64), ("gold_ingot", 17), ("coal", 64), ("coal", 30), ("redstone", 44)]), ("bread", [("bread", 31), ("cooked_porkchop", 18), ("baked_potato", 40), ("golden_carrot", 9), ("pumpkin_pie", 5)]),
           ("bone", [("bone", 27, "年糕的"), ("cod", 12, "掌柜的"), ("wheat_seeds", 33, "喇叭的"), ("name_tag", 1), ("lead", 2)]),
           ("poisonous_potato", [("poisonous_potato", 7), ("rotten_flesh", 43, "先留着"), ("string", 5), ("stick", 1), ("wooden_hoe", 1), ("dead_bush", 1, "挺好看的"), ("egg", 3), ("flint", 28), ("leather_helmet", 1), ("spider_eye", 4), ("dirt", 64, "土屋的土"), ("clay_ball", 11), ("saddle", 1, "以后养马")])]
    for i, (lab, st) in enumerate(cat):
        x = -11 + i; b[x, 2, -1] = b[x, 3, -1] = "barrel[facing=south]"; frame(x, 4, -1, "s", lab); fill(x, 2, -1, *st); fill(x, 3, -1, *st[:len(st)//2 + 1])
    for (z, y), t in {(0, 3): "iron_pickaxe", (1, 3): "diamond_pickaxe", (0, 4): "bow", (1, 4): "elytra"}.items(): frame(-11, y, z, "e", t)
    b[-11, 2, 2] = "smoker[facing=north,lit=true]"; b[-10, 2, 2] = "chest[facing=north,type=single]"; b[-9, 2, 2] = "crafting_table"; b[-8, 2, 2] = "furnace[facing=north,lit=false]"; b[-7, 2, 2] = "water_cauldron[level=3]"; b[-11, 3, 2] = "potted_red_mushroom"; b[-8, 3, 2] = "white_candle[candles=1,lit=true]"
    fill(-10, 2, 2, ("diamond", 14), ("emerald", 9), ("name_tag", 1, "煤球"), ("music_disc_cat", 1))
    b.box((-8, 5, -1), (-8, 5, 2), "oak_log[axis=z]"); b[-8, 4, 0] = "lantern[hanging=true]"
    put("cod", -9.25, 3.02, 2.45, 30, True, .4)
    b.box((-14, 1, 1), (-14, 2, 2), "oak_log[axis=x]"); b[-14, 1, 3] = "oak_log[axis=x]"; b[-14, 0, 1] = b[-14, 0, 2] = b[-14, 0, 3] = "dirt"


def greenhouse(b):
    top = {0: 5, 1: 6, 2: 7, 3: 6, 4: 5}
    for x in range(5, 11):
        for z in range(0, 5):
            edge = x == 10 or z in (0, 4); b[x, 0, z] = "dirt"; b[x, 1, z] = "stone_bricks" if edge else "gravel"
            for y in range(2, top[z]): b[x, y, z] = ("stripped_spruce_log[axis=y]" if (z in (0, 4) and x in (5, 10)) or (x == 10 and z == 2) else "glass") if edge else "air"
            b[x, top[z], z] = "stripped_spruce_log[axis=x]" if z == 2 else "spruce_planks" if x in (5, 10) else "glass"
    for x in range(5, 10):
        for z, crops in ((1, ("carrots[age=7]", "carrots[age=5]", None, "barrel[facing=up]", None)), (3, ("wheat[age=7]", "wheat[age=7]", None, "beetroots[age=3]", None))):
            c = crops[x - 5]; b[x, 1, z] = "water" if c is None and x == 7 else "farmland[moisture=7]" if c and "barrel" not in c else "stone_bricks"
            if c: b[x, 2, z] = c
    b[5, 7, 2] = "spruce_stairs[facing=west,half=bottom]"
    b.box((4, 2, 2), (4, 3, 2), "air"); b[4, 4, 2] = "spruce_log[axis=z]"
    for h, y in (("lower", 2), ("upper", 3)): b[4, y, 2] = f"spruce_door[facing=east,half={h},hinge=right,open=true]"
    # 每去一个地方，带一盆花回来
    for z in (1, 2, 3): b[9, 2, z] = "spruce_planks"
    for z, c in ((1, "potted_cactus"), (2, "potted_blue_orchid"), (3, "potted_crimson_fungus")): b[9, 3, z] = c
    b[7, 2, 3] = "spruce_trapdoor[facing=north,half=bottom,open=false]"; b[7, 3, 3] = "potted_cherry_sapling"; b[7, 6, 2] = "lantern[hanging=true]"


def loft(b):
    b[0, 7, 3] = "red_bed[facing=south,part=head,occupied=false]"; b[0, 7, 2] = "red_bed[facing=south,part=foot,occupied=false]"
    b[1, 7, 3] = "barrel[facing=up]"; b[1, 8, 3] = "white_candle[candles=2,lit=true]"; fill(1, 7, 3, ("writable_book", 1, "接着写"), ("feather", 1), ("cookie", 6), ("clock", 1)); b[-1, 7, 3] = "spruce_planks"; b[-1, 8, 3] = "potted_pink_tulip"
    b[0, 7, 1] = "white_carpet"; b[-1, 7, 1] = b[-1, 7, 2] = "white_carpet"; b[1, 7, 1] = b[1, 7, 2] = "white_carpet"
    for z in (-3, -2, -1): b[-3, 7, z] = "bookshelf"
    b[-3, 8, -2] = "bookshelf"; b[-1, 7, -2] = "enchanting_table"; b[-3, 7, 1] = "chest[facing=east,type=single]"; fill(-3, 7, 1, ("leather_chestplate", 1, "第一件衣服"), ("filled_map", 1), ("spyglass", 1), ("poppy", 1, "煤球叼来的"))
    for z in (-1, 0, 1): b[2, 7, z] = "spruce_fence"
    b[-1, 10, -1] = b[0, 10, -1] = b[1, 10, -1] = "stripped_spruce_log[axis=x]"; b[0, 9, -1] = "lantern[hanging=true]"
    painting(0, 8, -3, "s", "wanderer")


def yard(b):
    # 路：从院门弯过来
    walk = {}
    for z in range(8, 23):
        c = round(2 + 1.8*math.sin((z - 8)*.33))
        for x in range(c - 1, c + 2): walk[x, z] = 1
    for x, z in walk:
        if math.hypot(x, z) > 22.6: continue
        if (x, 1, z) in b and not b[x, 1, z].startswith("snow"): continue
        b[x, 0, z] = ("dirt_path", "gravel", "dirt_path", "coarse_dirt", "cobblestone")[(x*3 + z*7) % 5]; b[x, 1, z] = "air"
    for x, z in walk:
        for i, k in UP.values():
            if b.get((x + i, 1, z + k), "").startswith("snow["): b[x + i, 1, z + k] = f"snow[layers={4 + (x + 2*z) % 3}]"
    for x, z in ((6, 12), (-1, 17)): b.box((x, 1, z), (x, 2, z), "spruce_fence"); b[x, 3, z] = "lantern"; b[x, 0, z] = "dirt"
    # 第一晚的土屋：缺角是苦力怕炸的，用圆石补过
    for x in range(11, 16):
        for z in range(10, 15):
            edge = x in (11, 15) or z in (10, 14); b[x, 0, z] = "dirt"
            for y in (1, 2): b[x, y, z] = "dirt" if edge else "air"
            b[x, 3, z] = "grass_block[snowy=true]"; b[x, 4, z] = f"snow[layers={3 + (x*z) % 3}]"
    for p in ((15, 1, 14), (15, 2, 14), (14, 1, 14), (15, 1, 13), (15, 3, 14)): b[p] = "cobblestone"
    b[12, 1, 14] = "oak_door[facing=north,half=lower,hinge=left,open=true]"; b[12, 2, 14] = "oak_door[facing=north,half=upper,hinge=left,open=true]"
    b[13, 2, 14] = "dirt"; b[14, 2, 15] = "wall_torch[facing=south]"; b[13, 2, 15] = "oak_wall_sign[facing=south]"; sign(13, 2, 15, "", "第一晚", "住在这里", "")
    b[14, 1, 11] = "crafting_table"; b[13, 1, 11] = "furnace[facing=south,lit=false]"; b[12, 2, 11] = "wall_torch[facing=south]"
    for z in (15, 16, 17): b[12, 0, z] = "coarse_dirt"; b[12, 1, z] = "snow[layers=1]"
    # 樱花树，和树下的煤球
    X, Z = -11, 12; b.box((X, 0, Z), (X, 0, Z), "dirt"); b.box((X, 1, Z), (X, 5, Z), "cherry_log[axis=y]"); b[X - 1, 4, Z] = "cherry_log[axis=x]"; b[X - 2, 4, Z] = "cherry_log[axis=x]"; b.box((X - 3, 4, Z), (X - 3, 6, Z), "cherry_log[axis=y]"); b[X + 1, 5, Z] = "cherry_log[axis=x]"; b.box((X + 2, 5, Z), (X + 2, 7, Z), "cherry_log[axis=y]"); b[X, 5, Z - 1] = "cherry_log[axis=z]"; b.box((X, 5, Z - 2), (X, 7, Z - 2), "cherry_log[axis=y]")
    for cx, cy, cz, r in ((X - 3, 7, Z, 2.6), (X + 2, 8, Z, 2.9), (X, 8, Z - 2, 2.8), (X, 8, Z + 1, 2.3)):
        for i in range(-3, 4):
            for j in range(-1, 3):
                for k in range(-3, 4):
                    if (i*i + k*k)/r**2 + (j/2)**2 < 1.02 and (cx + i, cy + j, cz + k) not in b: b[cx + i, cy + j, cz + k] = "cherry_leaves[persistent=true]"
    for (x, y, z), v in list(b.items()):
        if v.startswith("cherry_leaves"):
            if (x, y + 1, z) not in b and (x*7 + z*3 + y) % 4: b[x, y + 1, z] = f"snow[layers={1 + (x + z) % 2}]"
            if (x, y - 1, z) not in b and (x*5 + z*11) % 6 == 0: b[x, y - 1, z] = "cherry_leaves[persistent=true]"
    b[-8, 0, 14] = b[-8, 0, 15] = "podzol"; b[-8, 1, 14] = "mossy_cobblestone"; b[-8, 1, 15] = "poppy"; b[-9, 1, 14] = "red_candle[candles=1,lit=true]"; b[-7, 1, 14] = "spruce_sign[rotation=1]"; sign(-7, 1, 14, "煤球", "", "很勇敢", "")
    for x, z in ((-9, 14), (-7, 14), (-7, 15), (-9, 15)): b[x, 0, z] = "podzol"; b[x, 1, z] = b[x, 1, z] if z == 14 else "pink_petals[flower_amount=3,facing=north]"
    put("bone", -7.5, 2.02, 14.5, 35, True, .5)
    for x in range(-11, -5):
        for z in range(13, 18):
            if b[x, 1, z].startswith("snow["): b[x, 1, z] = f"snow[layers={1 if abs(x + 8) < 2 and z < 17 else 2}]"
    # 还没盖的观星塔
    for x in range(14, 19):
        for z in range(-6, -1):
            if x in (14, 18) or z in (-6, -2): b[x, 1, z] = "cobblestone" if (x*3 + z*5) % 7 < 4 else "air"; b[x, 0, z] = "coarse_dirt"
    for x, z in ((14, -6), (18, -6), (18, -2)): b.box((x, 1, z), (x, 3 if x == 18 else 2, z), "spruce_log[axis=y]")
    b[14, 1, -2] = "cobblestone"; b.box((16, 1, -4), (16, 4, -4), "scaffolding[bottom=false,distance=0]"); b[13, 1, -3] = "barrel[facing=up]"; b[13, 0, -3] = "dirt"; fill(13, 1, -3, ("amethyst_shard", 6), ("copper_ingot", 4), ("spyglass", 1)); b[13, 1, -1] = "spruce_sign[rotation=0]"; b[13, 0, -1] = "dirt"; sign(13, 1, -1, "观星塔", "", "（先欠着）", "")
    for x, z, h in ((-17, -9, 11), (-9, -15, 13), (9, -14, 12), (19, 4, 9), (-20, 3, 8)): spruce(b, x, z, h)


def home():
    b = Blueprint(); ground(b); shell(b); hearth(b); cabin(b); living(b); greenhouse(b); loft(b); yard(b)
    pet("wolf", .4, 2.07, -1.0, 15, "年糕", 'variant:"minecraft:snowy",CollarColor:14b'); pet("cat", -9.5, 2.9, 2.5, 212, "掌柜", 'variant:"minecraft:red",CollarColor:4b'); pet("parrot", 8.5, 3.0, 1.5, 60, "喇叭", "Variant:0")
    return b


PACK = {"minecraft/tags/function/tick.json": json.dumps({"values": ["home:tick"]}),
        "home/function/tick.mcfunction": "# 第一个进来的人就是这家的主人；宠物都加载好了才认人\nexecute unless data storage home:owner id as @p store result storage home:owner n int 1 if entity @e[tag=home_pet]\nexecute unless data storage home:owner id if data storage home:owner {n:3} as @p run function home:adopt\n",
        "home/function/adopt.mcfunction": 'data modify storage home:owner id set from entity @s UUID\nexecute as @e[tag=home_pet] run data modify entity @s Owner set from storage home:owner id\ntitle @s actionbar "年糕抬起头，尾巴拍了两下地板。"\n'}


def main():
    a = args("home"); b = {k: v for k, v in home().items() if -O <= min(k[0], k[2]) and max(k[0], k[2]) < O}
    test = ["summon minecraft:marker 0 70 0 {Tags:[guest],UUID:[I;11,22,33,44]}", "execute as @e[tag=guest] run function home:adopt", *(f"data get entity @e[type={k},limit=1] Owner" for k in ("wolf", "cat", "parrot"))]
    back = ["kill @e[tag=guest]", "execute as @e[tag=home_pet] run data modify entity @s Owner set value [I;1,2,3,4]", "data remove storage home:owner id", "gamerule random_tick_speed 3", "gamerule advance_time true", "gamerule advance_weather true", "time set 12300"]
    log, E = bake(a, "玩家的家", b, I, "2 64 20 180 0", CMD, test, back, PACK, O, 24)
    n = {}
    for e in E: n[e["id"][10:]] = n.get(e["id"][10:], 0) + 1
    print("实体:", n, "应有画框", sum("item_frame" in c for c in CMD), "画", sum("minecraft:painting" in c for c in CMD)); print("认主测试:", re.findall(r"entity data: (\[I; ?11, ?22, ?33, ?44\])", log))
    print("宠物:", [(e["id"][10:], e.get("CustomName"), e.get("Sitting"), e.get("Owner"), [round(v, 2) for v in e["Pos"]]) for e in E if "Sitting" in e])


if __name__ == "__main__": main()
