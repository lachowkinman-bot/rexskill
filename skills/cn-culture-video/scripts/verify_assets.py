# -*- coding: utf-8 -*-
"""素材核验助手：把某主题的台账条目按「联览图格子顺序」导出成可读清单。
配合 contact_sheet.py 使用：联览图第 N 格 ↔ 本清单第 N 行，标题/许可/来源一一对应。

用法:
    python scripts/verify_assets.py <主题id> [--out ref-analysis/_<id>_ledger_view.txt]

输出（每行一条）:
    #01 | 主题/子目录/文件.jpg | Commons 标题 | 许可 | 来源
"""
import json
import sys
import io
import glob
import os

sys.stdout = io.TextIOWrapper(sys.stdout.buffer, encoding="utf-8")


def main():
    args = sys.argv[1:]
    assert args, "用法: python scripts/verify_assets.py <主题id> [--out <路径>]"
    theme = args[0]
    out_path = f"ref-analysis/_{theme}_ledger_view.txt"
    if "--out" in args:
        out_path = args[args.index("--out") + 1]

    ledger_path = "assets/reference/_metadata.jsonl"
    rows = [json.loads(l) for l in open(ledger_path, encoding="utf-8") if l.strip()]
    by_file = {os.path.normpath(r["file"]): r for r in rows}

    files = sorted(glob.glob(f"assets/reference/{theme}/*/*.jpg"))
    if not files:
        print(f"没有找到图片: assets/reference/{theme}")
        sys.exit(1)

    lines, missing = [], []
    for i, f in enumerate(files, 1):
        key = os.path.normpath(f)
        r = by_file.get(key)
        if not r:
            missing.append(f)
            lines.append(f"#{i:02d} | {f} | ⚠ 台账无此条目（需补登记） | - | -")
            continue
        lines.append(
            f"#{i:02d} | {r.get('file', '?')} | {r.get('title', '?')[:100]} | "
            f"{r.get('license', '?')} | {r.get('source', '?')}"
        )

    os.makedirs(os.path.dirname(out_path) or ".", exist_ok=True)
    with open(out_path, "w", encoding="utf-8") as fh:
        fh.write("\n".join(lines))

    print(f"{out_path}: {len(files)} 张（联览图列数 6 → 第 N 格对应第 N 行）")
    if missing:
        print(f"⚠ {len(missing)} 张图片在台账中无条目，须补登记：")
        for m in missing:
            print("   " + m)
    else:
        print("✓ 台账与磁盘一致，无孤立文件")


if __name__ == "__main__":
    main()
