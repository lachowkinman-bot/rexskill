#!/usr/bin/env python
# -*- coding: utf-8 -*-
"""制作前确定性预检（纯本地计算，不联网、不写素材）。

两件事，**都是闸门查不出来、但会真出事**的：

1) `quotes` —— 引文竖排断列预演
   忠实复刻 `parts.tsx` 的 `splitVertical()` 与 `QuoteScroll` 的列数规则
   （colLen=9 → columns=ceil(len/9)），逐条报：列数 / 每列字数 / 是否有列以标点开头 /
   是否超 27 字。★ 竖排的列序与断列**只能靠实跑预演**，纸面判断必漏（坑 #21 #25）。
   ⚠ 本模块是 `parts.tsx` 的 **Python 端口**；TS 是唯一真相，改 TS 必须同步改这里，
     改完跑 `selftest` 核对。

2) `colors` —— 选色撞色比对
   `check_content.py` 的撞色闸门**只比 hex 是否完全相等** → 近色会**静默通过**，
   闸门绿灯不等于不撞色。选色必须自己做 ΔRGB / 色相 / 明度比对（坑 #68）。
   本脚本读 `content/*.json` 的已占色（与闸门同一数据源），给出最近邻与风险判定。

用法：
    python scripts/preflight_design.py quotes --src content/<id>.src.json
    python scripts/preflight_design.py colors --cand "#5C2A4E"
    python scripts/preflight_design.py both   --src content/<id>.src.json --cand "#5C2A4E"
    python scripts/preflight_design.py selftest
"""

import argparse
import glob
import json
import math
import os
import sys

# ---------------------------------------------------------------- 项目根

def resolve_root():
    env = os.environ.get("CN_VIDEO_ROOT")
    if env and os.path.isdir(env):
        return env
    here = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
    if os.path.isdir(os.path.join(here, "content")):
        return here
    return os.getcwd()


# ---------------------------------------------------------------- 竖排断列（parts.tsx 端口）

V_PUNCT = "、，。；：？！·…—,.;:?!\"'）)》」』"


def split_vertical(text, columns):
    """parts.tsx `splitVertical` 的 Python 端口（逐字对齐 TS 逻辑）。"""
    n = len(text)
    if columns <= 1 or n == 0:
        return [text]
    per = math.ceil(n / columns)
    lo = max(1, math.floor(per * 0.55))
    hi = math.ceil(per * 1.45)
    out = []
    start = 0
    for _ in range(columns - 1):
        ideal = min(n, start + per)
        best, best_dist = -1, float("inf")
        for p in range(start + 1, n):
            if text[p - 1] in V_PUNCT:
                dist = abs(p - ideal)
                if dist < best_dist:
                    best_dist, best = dist, p
        cut = ideal
        if best > 0 and lo <= best - start <= hi:
            cut = best
        while cut > start + 1 and text[cut] in V_PUNCT:
            cut -= 1
        out.append(text[start:cut])
        start = cut
    out.append(text[start:])
    return [c for c in out if c]


def quote_columns(quote):
    """QuoteScroll 的列数规则（pages.tsx: colLen=9 → columns=ceil(len/9)）。"""
    col_len = 9
    return max(1, math.ceil(len(quote) / col_len))


# ---------------------------------------------------------------- 颜色

def hex_to_rgb(h):
    h = (h or "").strip().lstrip("#")
    if len(h) != 6:
        return None
    try:
        return tuple(int(h[i:i + 2], 16) for i in (0, 2, 4))
    except ValueError:
        return None


def rgb_to_hsl(r, g, b):
    r, g, b = r / 255.0, g / 255.0, b / 255.0
    mx, mn = max(r, g, b), min(r, g, b)
    l = (mx + mn) / 2
    if mx == mn:
        h = s = 0.0
    else:
        d = mx - mn
        s = d / (2 - mx - mn) if l > 0.5 else d / (mx + mn)
        if mx == r:
            h = ((g - b) / d + (6 if g < b else 0))
        elif mx == g:
            h = (b - r) / d + 2
        else:
            h = (r - g) / d + 4
        h *= 60
    return h, s, l


def color_distance(c1, c2):
    a = hex_to_rgb(c1)
    b = hex_to_rgb(c2)
    if not a or not b:
        return None
    dr, dg, db = abs(a[0] - b[0]), abs(a[1] - b[1]), abs(a[2] - b[2])
    h1, s1, l1 = rgb_to_hsl(*a)
    h2, s2, l2 = rgb_to_hsl(*b)
    dh = abs(h1 - h2)
    dh = min(dh, 360 - dh)
    return {
        "dr": dr, "dg": dg, "db": db,
        "dmax": max(dr, dg, db),
        "dh": round(dh, 1),
        "dl": round(abs(l1 - l2) * 100, 1),
        "ds": round(abs(s1 - s2) * 100, 1),
    }


def occupied_colors(root):
    """已占主题色：与 check_content.py 的撞色闸门同一数据源（content/*.json 的 theme.primary）。"""
    out = []
    for p in sorted(glob.glob(os.path.join(root, "content", "*.json"))):
        if p.endswith(".src.json"):
            continue
        try:
            with open(p, encoding="utf-8") as f:
                d = json.load(f)
        except Exception:
            continue
        c = ((d.get("theme") or {}).get("primary") or "").strip().upper()
        if c.startswith("#") and len(c) == 7:
            out.append((c, d.get("id") or os.path.basename(p)[:-5]))
    return out


# ---------------------------------------------------------------- 报告

def report_quotes(src_path):
    with open(src_path, encoding="utf-8") as f:
        d = json.load(f)
    pages = [p for p in d.get("pages", []) if p.get("type") == "QuoteScroll"]
    if not pages:
        print("（该 src.json 没有 QuoteScroll 页）")
        return 0
    bad = 0
    print(f"{'页 id':12s} {'字':>3s} {'列':>3s}  列长        引文 / 断列结果")
    for p in pages:
        q = p.get("quote", "")
        cols = split_vertical(q, quote_columns(q))
        lens = "/".join(str(len(c)) for c in cols)
        lead = [c[0] for c in cols if c and c[0] in V_PUNCT]
        flags = []
        if len(q) > 27:
            flags.append(("FAIL", f"超 27 字（{len(q)}）"))
        if lead:
            flags.append(("FAIL", "列首有标点：" + "".join(lead)))
        if len(cols) > 3:
            flags.append(("FAIL", f"{len(cols)} 列（竖排会超 3 列）"))
        over = [len(c) for c in cols if len(c) > 9]
        if over:
            flags.append(("FAIL", f"列长超 9 字（{over}）→ 会超出竖排单列上限"))
        # 列长跨度：单列都没超 9 但彼此差很多时，人眼仍会觉得失衡（eval 第二轮实证 8/5/9 漏判）
        if len(cols) > 1:
            lens2 = [len(c) for c in cols]
            spread = max(lens2) - min(lens2)
            if spread >= 4:
                flags.append(("提示", f"列长跨度 {spread}（{'/'.join(str(x) for x in lens2)}）→ 观感失衡，"
                                          f"建议换更短的同义句；预演 + 人工并用"))
        if flags:
            bad += 1
        mark = "✗" if any(lv == "FAIL" for lv, _ in flags) else ("!" if flags else "✓")
        print(f"{mark} {p.get('id',''):10s} {len(q):3d} {len(cols):3d}  {lens:10s}  {q}")
        for i, c in enumerate(cols):
            print(f"{'':18s}第{i + 1}列：{c}")
        if flags:
            print(f"{'':18s}→ " + "；".join(f"【{lv}】{msg}" for lv, msg in flags))
    print(f"\n引文 {len(pages)} 条，问题 {bad} 条")
    return 1 if bad else 0


def report_colors(root, cand):
    occ = occupied_colors(root)
    if not occ:
        print(f"⚠ 在 {root} 下没找到任何已占色（content/*.json 读不到）——"
              f"**根路径没解析对**，比色结果不可信。请设 CN_VIDEO_ROOT=<项目根> 再跑。")
        return 1
    print(f"已占主题色 {len(occ)} 个（数据源 content/*.json，与撞色闸门同源）")
    if not cand:
        print("（未给 --cand，跳过候选比对）")
        return 0
    c = cand.upper()
    if hex_to_rgb(c) is None:
        print(f"候选色 {c} 不是合法 #RRGGBB")
        return 1
    rows = []
    for oc, vid in occ:
        dist = color_distance(c, oc)
        if dist:
            rows.append((dist, oc, vid))
    rows.sort(key=lambda r: (r[0]["dmax"], r[0]["dh"]))
    print(f"\n候选色 {c} 与已占色的最近邻（按最大通道差 Δmax 排序）：")
    print(f"{'Δmax':>5s} {'ΔH':>6s} {'ΔL':>5s} {'ΔS':>5s}  已占色      片")
    for dist, oc, vid in rows[:8]:
        print(f"{dist['dmax']:5d} {dist['dh']:6.1f} {dist['dl']:5.1f} {dist['ds']:5.1f}  {oc}  {vid}")
    nearest = rows[0] if rows else None
    verdict = "✓ 与所有已占色可区分"
    if nearest:
        d = nearest[0]
        if any(c.upper() == oc.upper() for oc, _ in occ):
            verdict = "✗ 与已占色完全相同 —— 闸门会拦"
        elif d["dmax"] < 30:
            verdict = (f"⚠ 最近邻 {nearest[1]}（{nearest[2]}）Δmax={d['dmax']} < 30 —— "
                       f"**撞色闸门只比 hex 完全相等，会静默通过**，需人工换色或改明度/饱和度")
        elif d["dh"] < 14 and d["dl"] < 18:
            verdict = (f"⚠ 最近邻 {nearest[1]}（{nearest[2]}）色相差仅 {d['dh']}°、明度差 {d['dl']} —— "
                       f"闸门同样会静默通过，建议再拉开色相或明度")
    print(f"\n判定：{verdict}")
    return 0


# ---------------------------------------------------------------- 自检

def selftest():
    """端口自检：对照手算结果，TS 改动后必须重跑。"""
    ok = True
    # split_vertical("遗我一端绮，裁为合欢被", 2) → ["遗我一端绮，", "裁为合欢被"]
    got = split_vertical("遗我一端绮，裁为合欢被", 2)
    want = ["遗我一端绮，", "裁为合欢被"]
    if got != want:
        print(f"✗ split_vertical 端口与手算不符：{got} != {want}")
        ok = False
    else:
        print("✓ split_vertical 手算用例一致")
    # 不变量：任何列都不以标点开头
    samples = [
        "治世之音安以乐，其政和；乱世之音怨以怒，其政乖",
        "滚滚长江东逝水，浪花淘尽英雄",
        "四海之内皆兄弟也",
        "假作真时真亦假，无为有处有还无",
        "灵根育孕源流出，心性修持大道生",
    ]
    for s in samples:
        cols = split_vertical(s, quote_columns(s))
        lead = [c[0] for c in cols if c and c[0] in V_PUNCT]
        if lead:
            print(f"✗ 列首有标点：{s} → {cols}")
            ok = False
    if ok:
        print(f"✓ {len(samples)} 条引文均无列首标点")
    # 颜色距离自检：黛紫 #4C4470 与紫檀 #5B3A6E 的最大通道差只有 15（明度差 2.4）
    # → 这是一对**近色**，而撞色闸门只比 hex 完全相等 → 会静默通过（坑 #68 的实例）
    d = color_distance("#4C4470", "#5B3A6E")
    if not d or d["dmax"] != 15 or d["dl"] > 5:
        print(f"✗ 颜色距离异常：{d}")
        ok = False
    else:
        print(f"✓ 颜色距离自检通过（黛紫 vs 紫檀 Δmax={d['dmax']} ΔL={d['dl']} → 近色，需人工判断）")
    # 明显可分的对照
    d2 = color_distance("#4C4470", "#E3DFD2")
    if not d2 or d2["dmax"] < 100:
        print(f"✗ 对照色距离异常：{d2}")
        ok = False
    else:
        print(f"✓ 对照色距离自检通过（黛紫 vs 纸色 Δmax={d2['dmax']}）")
    print("\n" + ("自检全部通过" if ok else "自检有失败项"))
    return 0 if ok else 1


# ---------------------------------------------------------------- CLI

def main():
    ap = argparse.ArgumentParser(description="制作前确定性预检（引文断列 + 选色撞色）")
    ap.add_argument("mode", choices=["quotes", "colors", "both", "selftest"])
    ap.add_argument("--src", help="content/<id>.src.json")
    ap.add_argument("--cand", help="候选主色 #RRGGBB")
    ap.add_argument("--root", default=None, help="项目根（默认 CN_VIDEO_ROOT → 脚本上级 → CWD）")
    args = ap.parse_args()

    if args.mode == "selftest":
        return selftest()

    root = args.root or resolve_root()
    rc = 0
    if args.mode in ("quotes", "both"):
        if not args.src:
            print("quotes 需要 --src content/<id>.src.json")
            return 2
        print("=== 引文竖排断列预演 ===")
        rc |= report_quotes(args.src)
    if args.mode in ("colors", "both"):
        print("\n=== 选色撞色比对 ===")
        rc |= report_colors(root, args.cand)
    return rc


if __name__ == "__main__":
    sys.exit(main())
