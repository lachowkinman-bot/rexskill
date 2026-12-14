# -*- coding: utf-8 -*-
"""emit_credits.py — 从 assets/raw/meta.json 生成 CREDITS.md(许可与作者清单)"""
import os, sys, json
try:
    ROOT
except NameError:
    pass
ROOT = os.environ.get("CITY_INTRO_ROOT", os.path.dirname(os.path.dirname(os.path.abspath(__file__))))

HDR = """# CREDITS — 城市介绍系列

本系列全部画面由代码渲染;使用的公开数据与素材如下。图片仅使用
Wikimedia Commons 上以公有领域 / CC0 / CC BY / CC BY-SA 授权的文件,
作者与许可逐条列明;若有遗漏请告知,我们会立即补正。

## 数据

| 数据 | 来源 | 许可 |
|---|---|---|
| 建筑 / 水系 / 道路 | © OpenStreetMap contributors | ODbL(部分小城街区为程序化示意,已在片尾注明) |
| 城市夜光(片尾) | 依据 OSM 建筑密度程序化合成 | 原创渲染 |
| 地形高程 | AWS Terrain Tiles (Terrarium) | CC0 / 公开数据 |
| 行政边界 | DataV.GeoAtlas(阿里云) | 公开数据 |
| 配乐 | 原创程序化氛围声床(engine/audio.py) | 无第三方权利 |
| 旁白 | Microsoft Edge TTS · zh-CN-YunxiNeural(合成语音) | 按 Azure 语音服务条款使用 |

"""


def for_city(cname):
    A = os.path.join(ROOT, "cities", cname, "assets", "raw")
    mp = os.path.join(A, "meta.json")
    if not os.path.exists(mp):
        return f"## {cname}\n\n(无照片素材)\n"
    meta = json.load(open(mp, encoding="utf-8"))
    used = set()
    dp = os.path.join(ROOT, "cities", cname, "picks.json")
    if os.path.exists(dp):
        picks = json.load(open(dp, encoding="utf-8"))
        used = {v for v in picks.values() if isinstance(v, str)}
    lines = [f"## {cname} · 图片素材\n"]
    for k in sorted(meta):
        if used and k not in used:
            continue
        m = meta[k]
        lines.append(f"- `{k}` {m['title']} — {m['artist'] or '未知作者'} · {m['license']} · {m['page']}")
    return "\n".join(lines) + "\n"


if __name__ == "__main__":
    import glob
    out = [HDR]
    cities = sorted(os.path.basename(os.path.dirname(p))
                    for p in glob.glob(os.path.join(ROOT, "cities", "*", "data.json")))
    for c in cities:
        out.append(for_city(c))
    txt = "\n".join(out)
    open(os.path.join(ROOT, "CREDITS.md"), "w", encoding="utf-8").write(txt)
    print("CREDITS.md written,", len(txt), "chars")
