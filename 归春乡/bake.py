"""用官方 26.1.2 服务端把 build/ 烘焙成可直接游玩的存档，并逐方块回读核对。

python bake.py --reports                 # 只生成 blocks.json（方块校验表）
python bake.py --accept-eula             # 烘焙存档；该参数表示你同意 https://aka.ms/MinecraftEULA
"""
import argparse, io, json, re, shutil, struct, subprocess, sys, time, urllib.request, zlib, gzip
from pathlib import Path
import numpy as np
from town import HALF, Y0, NY, props

HERE = Path(__file__).parent
URL = "https://piston-meta.mojang.com/v1/packages/895e3cb889ec35a202e0ff6aa20e909154895a35/26.1.2.json"
PROPS = r"""level-type=minecraft\:flat
generator-settings={"layers"\:[{"block"\:"minecraft\:bedrock","height"\:1},{"block"\:"minecraft\:stone","height"\:122},{"block"\:"minecraft\:dirt","height"\:4},{"block"\:"minecraft\:snow_block","height"\:1}],"biome"\:"minecraft\:snowy_plains","features"\:false,"lakes"\:false,"structure_overrides"\:[]}
generate-structures=false
gamemode=creative
difficulty=peaceful
online-mode=false
server-ip=127.0.0.1
server-port=25599
view-distance=4
simulation-distance=4
max-tick-time=-1
"""


def nbt(b):
    """最小 NBT 读取器。"""
    f = io.BytesIO(b); rd = lambda n: f.read(n); u = lambda s: struct.unpack(">" + s, rd(struct.calcsize(">" + s)))[0]
    st = lambda: rd(u("H")).decode("utf8", "replace")
    def val(t):
        if t <= 6: return u("xbhiqfd"[t])
        if t == 7: return rd(u("i"))
        if t == 8: return st()
        if t == 9:
            k, n = u("b"), u("i"); return [val(k) for _ in range(n)]
        if t == 10:
            d = {}
            while (k := u("b")): name = st(); d[name] = val(k)
            return d
        n = u("i"); return np.frombuffer(rd(n*(4 if t == 11 else 8)), ">i4" if t == 11 else ">i8")
    u("b"); st(); return val(10)


def verify(region, npz):
    z = np.load(npz); a, pal = z["a"], [str(s) for s in z["pal"]]
    want = [props(s) for s in pal]; bad = {}; seen = 0
    for rx in (-1, 0):
        for rz in (-1, 0):
            raw = (region/f"r.{rx}.{rz}.mca").read_bytes()
            for i in range(1024):
                loc = int.from_bytes(raw[i*4:i*4+3], "big")*4096
                cx, cz = rx*32 + i % 32, rz*32 + i//32
                if not loc or not (-11 <= cx < 11 and -11 <= cz < 11): continue
                n = int.from_bytes(raw[loc:loc+4], "big"); t = raw[loc+4]; d = raw[loc+5:loc+4+n]
                c = nbt(zlib.decompress(d) if t == 2 else gzip.decompress(d) if t == 1 else d)
                for s in c["sections"]:
                    y = s["Y"]*16 - Y0 + 0
                    if "block_states" not in s: continue
                    p = s["block_states"]["palette"]
                    if "data" in s["block_states"]:
                        w = s["block_states"]["data"].astype(np.uint64); bits = max(4, (len(p) - 1).bit_length()); per = 64//bits
                        v = ((w[:, None] >> (np.arange(per, dtype=np.uint64)*np.uint64(bits))) & np.uint64((1 << bits) - 1)).ravel()[:4096].astype(int)
                    else: v = np.zeros(4096, int)
                    v = v.reshape(16, 16, 16).transpose(2, 0, 1)      # y,z,x -> x,y,z
                    lo, hi = max(0, y), min(NY, y + 16)
                    if lo >= hi: continue
                    v = v[:, lo - y:hi - y]; e = a[cx*16+HALF:cx*16+HALF+16, lo:hi, cz*16+HALF:cz*16+HALF+16]
                    m = e > 0; seen += int(m.sum())
                    for eid, vid in {*zip(e[m].tolist(), v[m].tolist())}:
                        name, pr = want[eid]; g = p[vid]; gp = g.get("Properties", {})
                        if g["Name"] != "minecraft:" + name or any(gp.get(k) != q for k, q in pr.items()):
                            k = f"{pal[eid]} -> {g['Name'][10:]}"; bad[k] = bad.get(k, 0) + int(((e == eid) & (v == vid)).sum())
    return int(np.count_nonzero(a)), seen, bad


def main():
    p = argparse.ArgumentParser(); p.add_argument("--java", default="java", help="Java 25"); p.add_argument("--reports", action="store_true")
    p.add_argument("--accept-eula", action="store_true"); p.add_argument("--build", type=Path, default=HERE/"build"); p.add_argument("--work", type=Path, default=HERE/"build/server")
    q = p.parse_args(); W = q.work.resolve(); W.mkdir(parents=True, exist_ok=True); jar = W/"server.jar"
    if not jar.exists(): urllib.request.urlretrieve(json.load(urllib.request.urlopen(URL))["downloads"]["server"]["url"], jar)
    if q.reports:
        subprocess.run([q.java, "-DbundlerMainClass=net.minecraft.data.Main", "-jar", jar, "--reports"], cwd=W, check=True, stdout=subprocess.DEVNULL)
        shutil.copy(W/"generated/reports/blocks.json", HERE/"blocks.json"); print("已生成 blocks.json"); return
    if not q.accept_eula: sys.exit("烘焙要运行官方服务端：读过 https://aka.ms/MinecraftEULA 并同意后，加上 --accept-eula")
    shutil.rmtree(W/"world", ignore_errors=True); (W/"world/datapacks").mkdir(parents=True)
    for d in ("chun", "chun_build"): shutil.copytree(q.build/d, W/"world/datapacks"/d)
    (W/"eula.txt").write_text("eula=true"); (W/"server.properties").write_text(PROPS); log = W/"log.txt"
    s = subprocess.Popen([q.java, "-Xmx6G", "-jar", jar, "nogui"], cwd=W, stdin=subprocess.PIPE, stdout=log.open("w"), stderr=subprocess.STDOUT, text=True)
    def cmd(*a): s.stdin.write("\n".join(a) + "\n"); s.stdin.flush()
    def wait(rx, t):
        end = time.time() + t
        while not re.search(rx, log.read_text(errors="replace")):
            if s.poll() is not None or time.time() > end: s.kill(); sys.exit(f"等不到 {rx}，看 {log}")
            time.sleep(.3)
    wait(r"Done \(", 120)
    cmd("gamerule random_tick_speed 0", "gamerule advance_time false", "gamerule advance_weather false", "gamerule spawn_mobs false",
        "gamerule fire_spread_radius_around_player 0", "gamerule respawn_radius 0", "weather clear", "time set 114000", "setworldspawn 0 64 160 180 -12")   # 第 4 天午夜：新月
    for x in (-176, 0):
        for z in (-176, 0): cmd(f"forceload add {x} {z} {x+175} {z+175}")
    g = Path(q.build/"world.npz"); a = np.load(g)["a"]; pal = [str(v) for v in np.load(g)["pal"]]
    fx, fz = next((x, z) for x in range(-40, 40) for z in range(-40, 40) if pal[a[x+HALF, 58-Y0, z+HALF]] == "gold_block")
    time.sleep(6); cmd("function chun:build", "say PLACED"); wait("PLACED", 200)
    cmd("function chun:midnight", f"execute if block {fx} 58 {fz} minecraft:ochre_froglight run say FU_ON"); wait("FU_ON", 20)
    for _ in range(40):                          # 火箭只活一两秒，只看一眼会漏
        cmd("execute if entity @e[type=minecraft:firework_rocket] run say ROCKETS"); time.sleep(.5)
        if "ROCKETS" in log.read_text(errors="replace"): break
    wait("ROCKETS", 1)
    for _ in range(80):
        cmd(f"execute if score show chun matches 0 if block {fx} 58 {fz} minecraft:gold_block run say FU_OFF"); time.sleep(.5)
        if "FU_OFF" in log.read_text(errors="replace"): break
    wait("FU_OFF", 1)
    test_egg(cmd, wait, log)
    cmd("kill @e[type=!minecraft:player]", 'datapack disable "file/chun_build"', "forceload remove all", "save-all flush"); wait("Saved the game", 90); cmd("stop"); s.wait(60)
    err = [l for l in log.read_text(errors="replace").splitlines() if re.search(r"ERROR|HERE\]|Failed|Couldn't|Unknown|Incomplete|Incorrect", l)]
    print("日志异常:", err or "无")
    total, seen, bad = verify(W/"world/dimensions/minecraft/overworld/region", g)
    print(f"回读核对: 设计 {total:,} 块, 已核对 {seen:,} 块, 不一致 {sum(bad.values())}"); [print("  ", v, k) for k, v in sorted(bad.items(), key=lambda t: -t[1])[:15]]
    finish(W/"world", q.build)


def test_egg(cmd, wait, log):
    """没有客户端，就让盔甲架替玩家走一遍六座岛。"""
    import islands
    A = "execute as @e[tag=probe] at @s"; O = "#chun_ok"
    cmd("summon minecraft:armor_stand 0 70 0 {Tags:[probe],NoGravity:1b}")
    for i in range(6):
        x, y, z = islands.center(i); n = i + 1
        cmd(f"{A} run function chun:go{n}",
            f"{A} if entity @s[x={x},y={y},z={z},distance=..36] unless block ~ ~-1 ~ minecraft:air if block ~ ~ ~ minecraft:air if block ~ ~1 ~ minecraft:air run say LAND{n}",
            f"{A} run function chun:see{n}")
        lx, lz = islands.turn(*islands.SIGN, islands.SPEC[i][3]); cmd(f"execute if data block {x+lx} {y+1} {z+lz} front_text.messages[0].text run say SIGN{n}")
    x, y, z = islands.center(4)
    cmd("execute if score @e[tag=probe,limit=1] chun matches 6 run say COUNT6",
        f"tp @e[tag=probe] {x+.5} {y+4} {z+.5}", f"execute if entity @e[tag=probe,x={x-6},y={y+3},z={z-6},dx=12,dy=30,dz=6] run say GAPBOX",
        "execute if data block 3 64 7 front_text.messages[0].click_event run say START",
        "function chun:moon", "time query minecraft:moon", "function chun:reset", "time query minecraft:moon", "say EGG_DONE")
    wait("EGG_DONE", 20); t = log.read_text(errors="replace")
    miss = [k for k in [f"LAND{n}" for n in range(1, 7)] + [f"SIGN{n}" for n in range(1, 7)] + ["COUNT6", "GAPBOX", "START"] if f"] {k}\n" not in t]
    print("彩蛋链路:", f"未通过 {miss}" if miss else "15 项全过")


def finish(world, out):
    import nbtlib
    shutil.rmtree(world/"datapacks/chun_build"); (world/"session.lock").unlink(missing_ok=True); (world/"level.dat_old").unlink(missing_ok=True)
    f = nbtlib.load(world/"level.dat"); d = f["Data"]
    d["LevelName"] = nbtlib.String("归春乡"); d["allowCommands"] = nbtlib.Byte(1); d["GameType"] = nbtlib.Int(1); f.save()
    print({k: str(d[k])[:90] for k in d if k in ("LevelName", "allowCommands", "GameType", "spawn", "DataPacks", "Version")})
    dst = out/"存档/归春乡"; shutil.rmtree(dst.parent, ignore_errors=True); shutil.copytree(world, dst)
    z = shutil.make_archive(str(out/"归春乡-26.1.2"), "zip", dst.parent); print(z, f"{Path(z).stat().st_size/1e6:.1f} MB")


if __name__ == "__main__": main()
