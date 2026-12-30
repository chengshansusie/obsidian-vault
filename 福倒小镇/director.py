"""让大模型当「导演」：它只写 design.json，建造仍由 town.py 完成。只依赖标准库。

环境变量  OPENAI_API_KEY   老师给的 key（不要写进文件）
          OPENAI_BASE_URL  默认 https://api.openai.com/v1；中转或自建服务换成它的地址
          MODEL            默认 gpt-6.3-astra
用法  python director.py plot NE "一座用冰雕成的、装着去年所有愿望的钟楼"
      python director.py couplet "雪夜、倒影、团圆"
"""
import json, os, re, shutil, sys, urllib.error, urllib.request
from pathlib import Path
from town import glyph, props, run_ops

HERE = Path(__file__).parent; DESIGN = HERE/"design.json"
WORLD = "你在为 Minecraft 26.1.2 的雪夜春节小镇「福倒小镇」做设计。地标是一座从天而降、倒着生长的九层金阁，湖中倒影才是正的：福倒即福到。气质是东方幻想，像《东方Project》里的异界。不要动物造型。大胆，不要平庸。只输出一个 JSON 对象。\n"
PLOT = WORLD + """在一块小地上设计一座建筑，输出 {"name": 中文名, "ops": [指令...]}。
坐标以地块中心地面为原点，y 向上，必须满足 |x|,|z|<=10、0<=y<=28。指令按顺序执行，后写的覆盖先写的：
{"op":"box","from":[x,y,z],"to":[x,y,z],"block":b}  {"op":"line","from":[..],"to":[..],"block":b}  {"op":"set","at":[..],"block":b}
{"op":"cylinder","at":[底面圆心],"radius":r,"height":h,"block":b,"hollow":bool}  {"op":"sphere","at":[球心],"radius":r,"block":b,"hollow":bool}
{"op":"roof","at":[檐口中心],"half":[半宽x,半宽z],"overhang":n,"block":b}  飞檐屋顶，half+overhang<=10，高约 4~10 格
block 用原版 ID、不带 minecraft: 前缀，可带状态如 lantern[hanging=true]；挖空用 air。现在是深夜，要有足够的发光方块(shroomlight, ochre_froglight, sea_lantern, lantern)。40~120 条指令，轮廓要有层次。"""
COUPLET = WORLD + """写一副七言春联，输出 {"couplet_right": 上联, "couplet_left": 下联, "banner": 四字横批}。上联末字仄声，下联末字平声，词性相对，不重字，简体，不带标点。"""


def ask(messages):
    base = os.environ.get("OPENAI_BASE_URL", "https://api.openai.com/v1").rstrip("/")
    body = json.dumps({"model": os.environ.get("MODEL", "gpt-6.3-astra"), "messages": messages}).encode()
    r = urllib.request.Request(base + "/chat/completions", body, {"Content-Type": "application/json", "Authorization": "Bearer " + os.environ.get("OPENAI_API_KEY", "")})
    try:
        return json.load(urllib.request.urlopen(r, timeout=600))["choices"][0]["message"]["content"]
    except urllib.error.HTTPError as e:
        sys.exit(f"接口返回 {e.code}: {e.read().decode(errors='replace')[:500]}")


def check_plot(o):
    f = HERE/"blocks.json"
    if not f.exists(): sys.exit("先运行 python bake.py --reports 生成 blocks.json")
    if not isinstance(o.get("ops"), list) or not o["ops"]: raise ValueError("缺少 ops 数组")
    b = run_ops(o["ops"]); known = json.loads(f.read_text())
    for s in set(b.values()):
        n, p = props(s); e = known.get("minecraft:" + n)
        if e is None: raise ValueError(f"26.1.2 没有方块 {n}")
        for k, v in p.items():
            if v not in e.get("properties", {}).get(k, []): raise ValueError(f"{n} 不支持 {k}={v}")
    return {"name": str(o.get("name", "无名")), "ops": o["ops"]}


def check_couplet(o):
    out = {k: o[k] for k in ("couplet_right", "couplet_left", "banner")}
    for (k, v), n in zip(out.items(), (7, 7, 4)):
        if not isinstance(v, str) or not re.fullmatch(r"[\u4e00-\u9fff]{%d}" % n, v): raise ValueError(f"{k} 必须正好 {n} 个汉字")
        for ch in v: glyph(ch)
    return out


def direct(system, user, check, tries=4):
    """模型写错就把具体错误还给它改，这一圈反馈比换更强的模型更管用。"""
    msg = [{"role": "system", "content": system}, {"role": "user", "content": user}]
    for i in range(tries):
        text = ask(msg)
        try:
            m = re.search(r"\{.*\}", text or "", re.S)
            if not m: raise ValueError("没有找到 JSON 对象")
            return check(json.loads(m[0]))
        except (ValueError, KeyError, TypeError, AttributeError) as e:
            print(f"第 {i+1} 稿不合格: {e!r}")
            msg += [{"role": "assistant", "content": text or ""}, {"role": "user", "content": f"校验失败: {e!r}。请改正，并重新输出完整 JSON。"}]
    sys.exit("多次修改仍不合格，design.json 没有改动")


if __name__ == "__main__":
    a = sys.argv[1:]; d = json.loads(DESIGN.read_text())
    if len(a) == 3 and a[0] == "plot" and a[1] in d["plots"]:
        d["plots"][a[1]] = direct(PLOT, a[2], check_plot); done = d["plots"][a[1]]["name"]
    elif len(a) == 2 and a[0] == "couplet":
        c = direct(COUPLET, a[1], check_couplet); d.update(c); done = " / ".join(c.values())
    else: sys.exit(__doc__)
    shutil.copy(DESIGN, HERE/"design.backup.json"); DESIGN.write_text(json.dumps(d, ensure_ascii=False, indent=1)); print("已写入 design.json:", done)
