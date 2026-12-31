"""一间小屋：除夕夜，奶奶一个人在家，等孩子回来。

料只堆在手摸得到、脚踩得到的地方：门口、灶台、炕桌、窗边。屋顶、山墙、院里的雪都空着。
python cottage.py --accept-eula --java <java25>     # 官方服务端烘焙成存档，并回读核对
"""
import argparse, gzip, json, math, re, shutil, subprocess, time, zlib
from pathlib import Path
import numpy as np
from bake import PROPS, nbt
from town import Blueprint, props, structure

HERE = Path(__file__).parent; R = 19; BASE = 63          # BASE：雪地表面那层方块的世界高度
ITEMS = []                                              # 摆在桌上地上的小物件 (物品, x, y, z, 转角°, 平放?, 大小, 组件)


def put(item, x, y, z, yaw=0, flat=True, s=.45, comp=None): ITEMS.append((item, x, y, z, yaw, flat, s, comp))


def house():
    b = Blueprint(); n = lambda x, z: math.sin(x*.55 + z*.2) + math.sin(z*.47 - x*.31 + 1.3)
    # ---- 雪地：大片空着，只有人走过的地方露出土
    for x in range(-R, R + 1):
        for z in range(-R, R + 1):
            if math.hypot(x, z) <= R + .3: b[x, 0, z] = "snow_block"; b[x, 1, z] = f"snow[layers={round(2.4 + .8*n(x, z))}]"
    walk = [(2, z) for z in range(5, 17)] + [(3, z) for z in (5, 6, 9, 10, 11, 12)] + [(1, 5), (1, 6), (1, 13), (1, 14), (2, 15)] + [(x, 5) for x in range(3, 8)] + [(6, 4), (7, 4), (7, 3), (7, 2), (6, 2), (8, 5)]
    for i, (x, z) in enumerate(walk): b[x, 0, z] = ("dirt_path", "coarse_dirt", "dirt_path", "packed_mud", "dirt_path")[(x*3 + z*7) % 5]; b[x, 1, z] = "air"
    for x, z in walk:                                    # 铲到路边的雪堆
        for i, k in ((1, 0), (-1, 0), (0, 1), (0, -1)):
            p = (x + i, 1, z + k)
            if b.get(p, "").startswith("snow["): b[p] = f"snow[layers={4 + (x + z*2) % 3}]"
    # ---- 墙：石脚、夯土，灰泥掉了的地方露出土砖
    foot = ("cobblestone", "stone", "cobblestone", "mossy_cobblestone", "andesite")
    for x in range(-5, 6):
        for z in range(-3, 4):
            wall = abs(x) == 5 or abs(z) == 3
            b[x, 0, z] = "dirt"; b[x, 1, z] = foot[(x*5 + z*3) % 5] if wall else "spruce_planks" if x < 0 else ("stone_bricks", "polished_andesite", "cracked_stone_bricks")[(x + z*2) % 3]
            for y in range(2, 9): b[x, y, z] = "air"
            if not wall: continue
            for y in (2, 3, 4): b[x, y, z] = "spruce_log[axis=y]" if abs(x) == 5 and abs(z) == 3 else "packed_mud"
            b[x, 5, z] = "spruce_log[axis=x]" if abs(z) == 3 else "packed_mud"
    for p in ((-5, 2, -1), (-5, 2, 0), (-5, 3, -1), (-4, 2, 3), (4, 2, 3), (5, 2, 1), (5, 3, 1), (5, 2, 2), (0, 4, 3), (5, 4, -1)): b[p] = "mud_bricks"
    for y in (2, 3, 4):
        for z in range(-2, 3): b[0, y, z] = "white_terracotta"
    for z in range(-2, 3): b[0, 5, z] = "spruce_log[axis=z]"
    for y in (2, 3): b[0, y, -1] = "air"
    b.box((0, 2, 0), (0, 4, 0), "stripped_spruce_log[axis=y]")
    # ---- 屋顶：一整片厚雪，只有烟囱边上化开，露出瓦
    for x in range(-6, 7):
        for z in range(-4, 5):
            d = 4 - abs(z); y = 5 + (d > 0) + (d > 2)
            b[x, y, z] = "spruce_planks" if abs(x) < 5 and abs(z) < 3 else "deepslate_tiles" if d else "spruce_log[axis=z]" if x % 2 == 0 else "deepslate_tile_slab[type=top]"
            hot = math.hypot(x + 6, z - 1)
            lay = (4, 1, 5, 1, 5)[d] + (n(x, z) > .9)
            if hot > 2.6: b[x, y + 1, z] = f"snow[layers={lay}]"
            elif hot > 1.9: b[x, y + 1, z] = "snow[layers=1]"
    for s in (-5, 5): b.box((s, 6, -1), (s, 6, 1), "spruce_planks")
    # ---- 烟囱：灶火从炕底下穿过去，从这头出来，所以它在炕的那一侧
    b.box((-6, 1, 1), (-6, 8, 1), "bricks"); b[-6, 1, 2] = b[-6, 1, 0] = b[-6, 2, 1] = "mud_bricks"; b[-6, 0, 1] = "dirt"
    b[-6, 9, 1] = "campfire[lit=true,signal_fire=false]"
    for i, k, f in ((1, 0, "east"), (-1, 0, "west"), (0, 1, "south"), (0, -1, "north")): b[-6 + i, 9, 1 + k] = f"dark_oak_trapdoor[facing={f},half=bottom,open=true]"
    # ---- 南窗：下面一排是玻璃，上面还是老式的糊纸木格
    for x in (-4, -3, -2): b[x, 3, 3] = "glass"; b[x, 4, 3] = "white_stained_glass"; b[x, 4, 4] = "oak_trapdoor[facing=south,half=bottom,open=true]"
    b[4, 3, 3] = "glass"; b[4, 3, 4] = "spruce_trapdoor[facing=south,half=top,open=false]"
    # ---- 门口：门没关严，灯亮着
    for x in (1, 3): b.box((x, 2, 3), (x, 4, 3), "stripped_spruce_log[axis=y]"); b[x, 3, 4] = "red_wall_banner[facing=south]"
    b[2, 4, 3] = "spruce_planks"
    for h, y in (("lower", 2), ("upper", 3)): b[2, y, 3] = f"spruce_door[facing=north,half={h},hinge=left,open=true]"
    for x in (1, 2, 3): b[x, 1, 4] = "stone_brick_slab[type=bottom]" if x != 1 else "cobblestone_slab[type=bottom]"      # 有一级是后来补的
    b[2, 4, 4] = "lantern[hanging=true]"
    # ---- 檐下：凳子上冻着柿子，酸菜缸压着石头，梁上挂着辣椒
    for x in (-4, -3, -2): b[x, 1, 4] = "spruce_slab[type=bottom]" if x == -3 else "spruce_trapdoor[facing=south,half=top,open=false]"
    b[-3, 1, 4] = "spruce_trapdoor[facing=south,half=top,open=false]"; b[-4, 2, 4] = "orange_candle[candles=4,lit=false]"; b[-3, 2, 4] = "orange_candle[candles=3,lit=false]"
    b[-1, 1, 4] = "barrel[facing=up]"; b[-1, 2, 4] = "stone_button[face=floor,facing=north]"; b[0, 1, 4] = "decorated_pot"; b[-5, 1, 4] = "snow[layers=2]"
    b[0, 4, 4] = "weeping_vines_plant"; b[0, 3, 4] = "weeping_vines[age=25]"; b[4, 4, 4] = "hanging_roots"
    b[4, 1, 4] = b[5, 1, 4] = "spruce_log[axis=z]"; b[4, 2, 4] = "spruce_log[axis=z]"
    put("wooden_shovel", 5.4, 1.85, 6.6, 335, False, .95)                      # 刚铲完雪，随手插在雪堆里
    # ---- 灶间：东西都围着灶，伸手就够得到
    b[1, 2, 2] = "bricks"; b[1, 3, 2] = "flower_pot"; b[1, 2, 1] = "water_cauldron[level=3]"; b[1, 3, 1] = "bamboo_trapdoor[facing=east,half=bottom,open=false]"
    b[1, 2, 0] = "furnace[facing=east,lit=true]"; b[1, 3, 0] = "bamboo_mosaic_slab[type=bottom]"
    for y, z, m in ((3, 1, "gray"), (4, 1, "gray"), (3, 2, "light_gray"), (4, 2, "light_gray")): b[0, y, z] = f"{m}_terracotta"      # 灶上的墙，年年烟熏出来的
    b[1, 2, -1] = "spruce_log[axis=x]"; b[1, 2, -2] = "spruce_log[axis=x]"; b[1, 3, -2] = "spruce_log[axis=x]"; b[2, 2, -1] = "leaf_litter[segment_amount=2,facing=south]"
    b[4, 2, 2] = "water_cauldron[level=3]"; b[4, 2, -2] = "barrel[facing=up]"; b[4, 3, -2] = "decorated_pot"; b[3, 2, -2] = "crafting_table"; b[4, 2, -1] = "barrel[facing=west]"; b[4, 3, -1] = "potted_lily_of_the_valley"
    b.box((1, 5, -1), (4, 5, -1), "stripped_spruce_log[axis=x]"); b[2, 4, -1] = "lantern[hanging=true]"; b[3, 4, -1] = b[4, 4, -1] = "iron_chain[axis=y]"
    put("cooked_porkchop", 3.5, 3.75, -.5, 345, False, .5); put("cooked_cod", 4.5, 3.7, -.5, 335, False, .5)
    put("carrot", 3.3, 3.02, -1.35, 20, True, .4); put("beetroot", 3.7, 3.02, -1.6, 200, True, .4); put("iron_sword", 3.6, 3.03, -1.2, 80, True, .5)
    for i, (x, z) in enumerate(((1.3, .3), (1.68, .32), (1.33, .7), (1.7, .7))): put("bread", x, 3.52, z, 40*i, True, .3)
    put("leather_boots", 3.4, 2.02, 2.55, 170, True, .5)                     # 地上只有一双鞋
    # ---- 里屋：炕上一桌菜，摆了三副碗筷
    for x in range(-4, 0): b[x, 2, 2] = b[x, 2, 1] = "mud_bricks"
    b[-3, 3, 2] = b[-2, 3, 2] = "birch_slab[type=bottom]"; b[-3, 3, 1] = b[-2, 3, 1] = "red_carpet"; b[-4, 3, 1] = b[-1, 3, 1] = "light_gray_carpet"
    b.box((-4, 5, 1), (-1, 5, 1), "stripped_spruce_log[axis=x]"); b[-2, 4, 1] = "lantern[hanging=true]"; b[-4, 3, 2] = "red_candle[candles=3,lit=true]"
    b[-1, 3, 2] = "red_wool"; b[-1, 4, 2] = "light_blue_carpet"                                                        # 叠好的被子
    put("rabbit_stew", -2.45, 3.52, 2.62, 10, True, .42); put("cooked_cod", -2.02, 3.52, 2.6, 75, True, .42); put("bread", -1.5, 3.52, 2.62, 30, True, .4); put("baked_potato", -1.25, 3.52, 2.75, 0, True, .28)
    for x, z in ((-2.72, 2.25), (-2.1, 2.2), (-1.35, 2.25)): put("bowl", x, 3.52, z, 0, True, .34)
    put("shears", -3.7, 3.09, 1.3, 35, True, .42); put("paper", -3.35, 3.08, 1.6, 10, True, .42); put("red_dye", -3.33, 3.095, 1.58, 0, True, .28)      # 窗花剪到一半
    put("leather_boots", -.5, 3.085, 1.5, 200, True, .5, "red")               # 给孩子的新鞋
    put("poppy", -2.5, 3.5, 2.97, 0, False, .7)                              # 已经贴上的一张
    b[-4, 2, -2] = "barrel[facing=south]"; b[-3, 2, -2] = "barrel[facing=south]"; b[-2, 2, -2] = "bookshelf"; b[-4, 3, -2] = "decorated_pot"; b[-2, 3, -2] = "potted_azure_bluet"
    put("clock", -2.5, 4.3, -1.96, 0, False, .6); put("painting", -1.4, 3.9, -1.96, 0, False, .6)
    b[-2, 2, 0] = "red_carpet"; b[-3, 2, 0] = "red_carpet"
    for y in (2, 3): b[-1, y, 0] = "birch_button[face=wall,facing=west]"     # 门框上量身高的记号，一道比一道高
    # ---- 柴棚
    for x in (6, 7, 8):
        for z in range(-3, 2): b[x, 4, z] = "spruce_slab[type=top]"; b[x, 5, z] = f"snow[layers={(6, 4, 2)[x - 6]}]"; b[x, 1, z] = "snow[layers=1]" if x == 8 and z > -1 else "air"; b[x, 0, z] = "coarse_dirt"
        for z in (-3, -2):
            for y in range(1, (4, 3, 2)[x - 6] - (z == -2 and x == 6)): b[x, y, z] = "spruce_log[axis=z]"
    for z in (-3, 1): b.box((8, 1, z), (8, 3, z), "spruce_fence")
    b[8, 1, 7] = "stripped_spruce_log[axis=y]"; b[8, 0, 7] = b[9, 0, 7] = "coarse_dirt"; b[9, 1, 7] = "spruce_log[axis=x]"; b[7, 1, 7] = "leaf_litter[segment_amount=3,facing=east]"; b[7, 0, 7] = "dirt"; b[8, 1, 6] = "leaf_litter[segment_amount=2,facing=north]"; b[8, 0, 6] = "dirt"
    put("iron_axe", 8.5, 2.3, 7.5, 35, False, .8)
    # ---- 老枣树和秋千：孩子长大走了，座上积着雪
    T = "oak_wood"; b.box((-11, 1, 7), (-11, 7, 7), T); b[-12, 1, 7] = b[-11, 1, 6] = T; b.box((-10, 7, 7), (-6, 7, 7), T + "[axis=x]"); b[-10, 8, 7] = "snow[layers=2]"
    for path in ("wuwuwwuwu", "nuunnunuu", "uuuueeuueeu", "uussuussu"):      # 每个字母是往哪边长一格；越往外越细
        p = [-11, 7, 7]
        for i, c in enumerate(path):
            k, v = {"u": (1, 1), "e": (0, 1), "w": (0, -1), "s": (2, 1), "n": (2, -1)}[c]; p[k] += v; b[tuple(p)] = T + f"[axis={'xyz'[k]}]" if i < 5 else "oak_fence"
            if c != "u" and i < 5 and path[i + 1] != "u": b[p[0], p[1] + 1, p[2]] = "snow[layers=1]"
    for x in (-9, -7): b.box((x, 3, 7), (x, 6, 7), "iron_chain[axis=y]")
    for x in (-9, -8, -7): b[x, 2, 7] = "spruce_slab[type=top]"
    b[-8, 3, 7] = "snow[layers=3]"
    # ---- 篱笆：雪埋了半截，缺了几根；院门开着，门口也留了一盏灯
    for x in range(-13, 14):
        if x in (2, -5, -6, 9): continue
        b[x, 1, 13] = "spruce_fence"
    for z in range(5, 13):
        if z not in (8, 9): b[13, 1, z] = "spruce_fence"
    b[1, 0, 13] = b[3, 0, 13] = "coarse_dirt"; b[2, 1, 13] = "spruce_fence_gate[facing=south,open=true]"; b[1, 2, 13] = "spruce_fence"; b[3, 2, 13] = "spruce_fence"; b[3, 3, 13] = "lantern"; b[1, 1, 13] = b[3, 1, 13] = "spruce_fence"
    return b


def displays(items, base=BASE):
    """小物件用 item_display 摆出来，不能捡，也不占格子。"""
    out = []
    for it, x, y, z, yaw, flat, s, comp in items:
        q = "[-0.7071f,0f,0f,0.7071f]" if flat else "[0f,0f,0f,1f]"; c = ",components:{\"minecraft:dyed_color\":12589338}" if comp == "red" else ""
        out.append(f'summon minecraft:item_display {x:.2f} {y + base:.3f} {z:.2f} {{Tags:[cottage],Rotation:[{yaw}f,0f],item:{{id:"minecraft:{it}",count:1{c}}},'
                   f"transformation:{{translation:[0f,0f,0f],left_rotation:{q},right_rotation:[0f,0f,0f,1f],scale:[{s}f,{s}f,{s}f]}}}}")
    return out


def entities(folder):
    """存档里真正存下的实体。"""
    out = []
    for f in sorted(folder.glob("*.mca")):
        raw = f.read_bytes()
        for i in range(1024 if raw else 0):
            loc = int.from_bytes(raw[i*4:i*4+3], "big")*4096
            if loc: n = int.from_bytes(raw[loc:loc+4], "big"); out += nbt(zlib.decompress(raw[loc+5:loc+4+n]))["Entities"]
    return out


def readback(region):
    """把服务端真正存下的方块读回来（栅栏怎么连、楼梯怎么拐都由游戏说了算）。"""
    out = {}
    for rx in (-1, 0):
        for rz in (-1, 0):
            raw = (region/f"r.{rx}.{rz}.mca").read_bytes()
            for i in range(1024):
                loc = int.from_bytes(raw[i*4:i*4+3], "big")*4096; cx, cz = rx*32 + i % 32, rz*32 + i//32
                if not loc or not (-2 <= cx < 2 and -2 <= cz < 2): continue
                n = int.from_bytes(raw[loc:loc+4], "big"); c = nbt(zlib.decompress(raw[loc+5:loc+4+n]))
                for s in c["sections"]:
                    if "block_states" not in s or not 3 <= s["Y"] <= 5: continue
                    p = s["block_states"]["palette"]
                    if "data" not in s["block_states"]: continue
                    w = s["block_states"]["data"].astype(np.uint64); bits = max(4, (len(p) - 1).bit_length()); per = 64//bits
                    v = ((w[:, None] >> (np.arange(per, dtype=np.uint64)*np.uint64(bits))) & np.uint64((1 << bits) - 1)).ravel()[:4096].astype(int)
                    for k in np.nonzero(v)[0] if p[0]["Name"].endswith(":air") else range(4096):
                        e = p[v[k]]
                        if not e["Name"].endswith("air"):
                            k = int(k); out[cx*16 + k % 16, s["Y"]*16 + k//256 - BASE, cz*16 + k//16 % 16] = (e["Name"][10:], e.get("Properties", {}))
    return out


def plain(v):
    """NBT -> 能写进 JSON 的普通类型。"""
    return {k: plain(i) for k, i in v.items()} if isinstance(v, dict) else [plain(i) for i in v] if isinstance(v, (list, np.ndarray)) else v.item() if isinstance(v, np.generic) else list(v) if isinstance(v, bytes) else v


def bake(q, name, b, items, spawn, setup=(), check=(), final=(), files=None, O=20, height=20):
    """方块 b、小物件 items、附加命令 setup -> 官方服务端 -> 核对过的存档。files 是要留在存档里的数据包文件。"""
    pal = ["air"] + sorted({v for v in b.values() if v != "air"}); rep = json.loads((HERE/"blocks.json").read_text())
    for s in pal[1:]:
        n, pr = props(s)
        if "minecraft:" + n not in rep: raise SystemExit(f"没有这种方块: {n}")
        e = rep["minecraft:" + n].get("properties", {}); bad = {k: v for k, v in pr.items() if v not in e.get(k, [])}
        if bad: raise SystemExit(f"不认识: {s} {bad}")
    a = np.zeros((2*O, height, 2*O), np.uint16)
    for (x, y, z), s in b.items(): a[x + O, y, z + O] = pal.index(s)
    print(f"{np.count_nonzero(a):,} 块, {len(pal) - 1} 种状态, 小物件 {len(items)} 件")
    if not q.accept_eula: raise SystemExit("要运行官方服务端：同意 https://aka.ms/MinecraftEULA 后加 --accept-eula")
    W = q.out/"server"; shutil.rmtree(q.out, ignore_errors=True); D = W/"world/datapacks/home/data"; fn = D/"cottage"; (fn/"structure").mkdir(parents=True); (fn/"function").mkdir()
    (D.parent/"pack.mcmeta").write_text(json.dumps({"pack": {"description": name, "min_format": [101, 1], "max_format": [101, 1]}}))
    for p, t in (files or {}).items(): (D/p).parent.mkdir(parents=True, exist_ok=True); (D/p).write_text(t)
    (fn/"structure/house.nbt").write_bytes(structure(a, pal)); pl = f"place template cottage:house {-O} {BASE} {-O}"
    (fn/"function/build.mcfunction").write_text("\n".join([pl, pl, *setup] + displays(items)) + "\n")
    (W/"eula.txt").write_text("eula=true"); (W/"server.properties").write_text(PROPS); log = W/"log.txt"
    s = subprocess.Popen([q.java, "-Xmx3G", "-jar", q.jar.resolve(), "nogui"], cwd=W, stdin=subprocess.PIPE, stdout=log.open("w"), stderr=subprocess.STDOUT, text=True)
    def cmd(*c): s.stdin.write("\n".join(c) + "\n"); s.stdin.flush()
    def wait(rx, t):
        end = time.time() + t
        while not re.search(rx, log.read_text(errors="replace")):
            if s.poll() is not None or time.time() > end: s.kill(); raise SystemExit(f"等不到 {rx}，看 {log}")
            time.sleep(.2)
    wait(r"Done \(", 120)
    cmd("gamerule random_tick_speed 0", "gamerule advance_time false", "gamerule advance_weather false", "gamerule spawn_mobs false", "gamerule fire_spread_radius_around_player 0", "gamerule respawn_radius 0", "time set 18000", f"setworldspawn {spawn}",
        "forceload add -32 -32 31 31"); time.sleep(3)
    cmd("function cottage:build", "say PLACED"); wait("PLACED", 60); time.sleep(1.5)
    cmd("scoreboard objectives add t dummy", "execute store result score #n t if entity @e[tag=cottage]", "scoreboard players get #n t", *check, "say CHECKED"); wait("CHECKED", 30)
    cmd(*final, "scoreboard objectives remove t", "forceload remove all", *([] if files else ['datapack disable "file/home"']), "save-all flush"); wait("Saved the game", 60); cmd("stop"); s.wait(60)
    t = log.read_text(errors="replace"); print("小物件落位:", re.findall(r"#n has (\d+)", t)[-1:], "/", len(items)); print("异常:", [l for l in t.splitlines() if re.search(r"ERROR|HERE\]|Failed|Couldn't|Incorrect|No entity|Unknown|Found no", l)][:8] or "无")
    dim = W/"world/dimensions/minecraft/overworld"; got = readback(dim/"region"); bad = {}
    for k, v in b.items():
        n, pr = props(v); g = got.get(k, ("air", {}))
        if g[0] != n or any(g[1].get(i) != j for i, j in pr.items()): bad.setdefault(f"{v} -> {g[0]} {({i: g[1].get(i) for i in pr})}", []).append(k)
    print(f"回读核对 {len(b):,} 格，不一致 {sum(map(len, bad.values()))}"); [print("  ", k, v[:6]) for k, v in bad.items()]
    E = [plain(e) for e in entities(dim/"entities") if e["id"] != "minecraft:item_display"]
    (q.out/"scene.json").write_text(json.dumps({"blocks": [[*k, *v] for k, v in got.items() if -24 <= min(k[0], k[2]) and max(k[0], k[2]) < 24 and -1 <= k[1] < 24], "items": items, "ents": E, "base": BASE}))
    import nbtlib
    w = W/"world"; shutil.rmtree(w/"datapacks/home/data/cottage"); (w/"session.lock").unlink(missing_ok=True); (w/"level.dat_old").unlink(missing_ok=True)
    if not files: shutil.rmtree(w/"datapacks/home")
    f = nbtlib.load(w/"level.dat"); f["Data"]["LevelName"] = nbtlib.String("归春乡 " + name); f["Data"]["allowCommands"] = nbtlib.Byte(1); f["Data"]["GameType"] = nbtlib.Int(1); f.save()
    shutil.copytree(w, q.out/"存档"/name); print(shutil.make_archive(str(q.out/f"{name}-26.1.2"), "zip", q.out/"存档")); return t, E


def args(out):
    p = argparse.ArgumentParser(); p.add_argument("--java", default="java"); p.add_argument("--accept-eula", action="store_true"); p.add_argument("--jar", type=Path, default=HERE/"build/server/server.jar"); p.add_argument("--out", type=Path, default=HERE/"build"/out)
    return p.parse_args()


if __name__ == "__main__": bake(args("cottage"), "小屋", dict(house()), ITEMS, "2 64 17 180 0")
