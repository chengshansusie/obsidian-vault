# 福倒小镇

Minecraft Java **26.1.2** 雪夜春节小镇，约 350×350 格，247 万方块。

![[南岸.jpg]]

## 设计
- **倒悬福临阁**（地标）：九层金阁从天上倒着长下来，塔尖停在湖面上方。福「倒」即福「到」，它的倒影才是正的。
- **金月**：除夕是朔日，天上没有月亮，小镇便自己挂了一轮。二十四等分的灯位对应二十四节气，最低的几盏没入湖中。
- **湖底的「福」**：从南门进来看是倒的，绕到北岸看是正的，零点钟声响起时点亮。
- 另有通天春联、九曲桥、双螺旋天灯、凝固在空中的弹幕烟花，以及四块主题地（冰灯塔、走马灯、守岁炉、梅影亭）。

## 游玩
解压 `存档/福倒小镇-26.1.2.zip`，把里面的「福倒小镇」文件夹放进 `.minecraft/saves`，用 26.1.2 打开。

| 指令 | 效果 |
|---|---|
| `/function fudao:midnight` | 零点：湖底亮「福」，放约 20 秒烟花 |
| `/function fudao:clear` / `fudao:snow` | 停雪 / 飘雪 |

时间锁在第 4 天午夜（新月）。随机刻已关闭，所以湖不结冰、灯旁的雪不化；调回来会破坏倒影。

## 让大模型改设计
模型只写 `design.json`，不碰代码；写错会收到具体错误并重写。

```bash
pip install numpy pillow nbtlib numba
python bake.py --reports                      # 只需一次，要 Java 25
export OPENAI_API_KEY=...                     # 不要写进文件
export OPENAI_BASE_URL=...                    # 用官方接口可省略
export MODEL=gpt-6.3-astra
python director.py plot NE "装着去年所有愿望的冰雕钟楼"   # NE NW SE SW
python director.py couplet "雪夜、倒影、团圆"
python town.py                                # 生成
python bake.py --accept-eula                  # 烘焙成新存档，输出在 build/
```

`town.py` 需要 GNU Unifont 字体，路径在文件开头的 `FONT`。`render.py` 画预览图，材质目录要从自己的客户端 jar 解出来。
