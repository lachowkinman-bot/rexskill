# -*- coding: utf-8 -*-
"""旁白字数与时长预估 + 实测校准。
★ 速率口径（2026-10-26 实测校准）：4.15 字/秒 是按「含标点的非空白字符数」算的，
  纯汉字净字会低估时长约 8-10%（标点产生停顿）。本工具同时给出两种口径，
  并可读取 durations.json 的真实 TTS 时长。

用法:
    python scripts/narration_stats.py content/ciqi.src.json            # 预估
    python scripts/narration_stats.py content/ciqi.src.json --actual   # 读 durations.json 实测
"""
import json
import re
import sys
import io
import os

sys.stdout = io.TextIOWrapper(sys.stdout.buffer, encoding="utf-8")

CJK = re.compile(r"[\u4e00-\u9fff0-9]")
NONSPACE = re.compile(r"\S")


def main():
    args = sys.argv[1:]
    assert args, "用法: python scripts/narration_stats.py <src.json> [--rate 4.15] [--actual]"
    rate = 4.15
    if "--rate" in args:
        rate = float(args[args.index("--rate") + 1])
    actual = "--actual" in args
    data = json.load(open(args[0], encoding="utf-8"))
    vid = data.get("id", "")

    durs = {}
    dpath = f"assets/narration/{vid}/durations.json"
    if os.path.exists(dpath):
        durs = json.load(open(dpath, encoding="utf-8")).get("durations", {})

    total, rows = 0, []
    for p in data["pages"]:
        txt = (p.get("narration") or "").strip()
        if not txt:
            continue
        n = len(CJK.findall(txt))          # 净汉字
        c = len(NONSPACE.findall(txt))     # 含标点字符（TTS 计时口径）
        d = durs.get(p["id"], 0.0)
        total += c
        rows.append((p["id"], p["type"], n, c, c / rate, d))
    for pid, typ, n, c, sec, d in rows:
        flag = " ⚠单页过长" if (d > 25 if d else sec > 25) else ""
        real = f"实测 {d:5.1f}s" if d else "        -"
        print(f"  {pid:12s} {typ:13s} 净{n:3d} 字符{c:4d} 预估{sec:6.1f}s  {real}{flag}")
    est = total / rate
    if durs:
        real_total = sum(durs.values())
        print(f"\n全片旁白：{total} 字符（含标点）→ 预估 {est:.1f}s ｜ 实测 TTS {real_total:.1f}s")
        if real_total:
            print(f"实测速率校准：{total / real_total:.2f} 字符/秒（系列基准 4.15）")
            if not (325 <= real_total <= 335):
                need = int((330 - real_total) * (total / real_total))
                print(f"⚠ 实测超出目标带，需调整约 {need:+d} 字符（只改字数偏多的页）")
            else:
                print("✓ 实测在目标带内")
    else:
        print(f"\n全片旁白：{total} 字符（含标点）→ 预估 {est:.1f}s（目标 325-335s）")
        if not (325 <= est <= 335):
            need = int((330 - est) * rate)
            print(f"⚠ 超出目标带，需调整约 {need:+d} 字符（只改字数偏多的页）")
        else:
            print("✓ 在目标带内")


if __name__ == "__main__":
    main()
