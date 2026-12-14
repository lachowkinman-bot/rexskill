# -*- coding: utf-8 -*-
"""归档 out/：把「成片」与「质检产物」分开放，并把质检产物按主题归类。

问题（2026-10-26 用户提出）：out/ 根下 144 个文件混在一起——12 支正片 mp4、
131 张 QC 抽帧/联览图、1 段 QC 试片 mp4，全平铺在一层，找片子要靠肉眼扫。

归档后：
    out/
    ├─ 成片/            交付用正片 mp4
    └─ 质检/            质检产物
        ├─ <主题>/       按文件名前缀自动归类（瓷器史/青铜器/玉器/…）
        ├─ 通用/         无主题前缀的历史产物
        └─ 排查/         一次性排查脚本与实验产物

★ 项目根取 CN_VIDEO_ROOT 环境变量，或当前工作目录（须在项目根运行）。
用法：
    python <技能>/scripts/organize_out.py --dry-run      # 只预览映射，不动文件
    python <技能>/scripts/organize_out.py                # 执行归档
"""
import io
import json
import os
import re
import sys

sys.stdout = io.TextIOWrapper(sys.stdout.buffer, encoding="utf-8")

ROOT = os.environ.get("CN_VIDEO_ROOT") or os.getcwd()
OUT = os.path.join(ROOT, "out")
FILMS = os.path.join(OUT, "成片")
QC = os.path.join(OUT, "质检")

# 文件名前缀 → 主题目录（长前缀在前，先匹配到的生效）
THEME_MAP = [
    (r"^_qc_ss\d+_", "宋代山水画"),
    (r"^_qc_ss_", "宋代山水画"),
    (r"^_qc_shanshui_", "宋代山水画"),
    (r"^_qc_qt2?_", "青铜器"),
    (r"^_qc_yq2?_", "玉器"),
    (r"^_qc_yuqi_", "玉器"),
    (r"^_qc_ciqi_", "瓷器史"),
    (r"^_qc_dh_", "敦煌壁画"),
    (r"^_qc_dunhuang_", "敦煌壁画"),
    (r"^_qc_shanhaijing_", "山海经神兽"),
    (r"^_qc_tiangongkaiwu_", "天工开物"),
]

# 一次性排查产物：整目录搬过去，不拆
DIR_MAP = {
    "_qc_fix": "排查",
    "_qc_ss_frames": os.path.join("宋代山水画", "抽帧"),
}

IMG_EXT = (".jpg", ".jpeg", ".png", ".webp")


REGISTRY = os.path.join(ROOT, "assets", "reference", "_qa_registry.json")


def load_prefixes():
    """质检产物前缀 → 主题。优先读数据文件 _qa_registry.json（每支新片加一条即可），
    读不到再退回内置表——手维护的代码内表必然过期（曾只覆盖 shanshui）。"""
    out = dict(THEME_MAP)
    if os.path.exists(REGISTRY):
        try:
            data = json.load(open(REGISTRY, encoding="utf-8"))
            for k, v in (data.get("prefixes") or {}).items():
                out.setdefault(k, v)
        except Exception:
            pass
    return out


def theme_of(name, prefixes=None):
    prefixes = prefixes if prefixes is not None else load_prefixes()
    for pat, theme in prefixes.items():
        if re.match(pat, name):
            return theme
    return "通用"


def main():
    dry = "--dry-run" in sys.argv
    if not os.path.isdir(OUT):
        print(f"找不到 {OUT}（项目根 = {ROOT}，请设 CN_VIDEO_ROOT 或在项目根运行）")
        return 1

    os.makedirs(FILMS, exist_ok=True)
    os.makedirs(QC, exist_ok=True)

    moves = []
    prefixes = load_prefixes()
    for name in sorted(os.listdir(OUT)):
        src = os.path.join(OUT, name)
        if os.path.isdir(src):
            sub = DIR_MAP.get(name)
            if sub:
                moves.append((src, os.path.join(QC, sub, name)))
            continue
        base, ext = os.path.splitext(name)
        if ext.lower() == ".mp4":
            # 正片 = 中文片名；`_qc_` 开头的是试片段，不算成片
            dst = os.path.join(QC, "通用", name) if base.startswith("_qc_") else os.path.join(FILMS, name)
            moves.append((src, dst))
        elif ext.lower() in IMG_EXT:
            moves.append((src, os.path.join(QC, theme_of(name, prefixes), name)))
        else:
            moves.append((src, os.path.join(QC, "通用", name)))

    seen, uniq = set(), []
    for s, d in moves:
        if (s, d) in seen:
            continue
        seen.add((s, d))
        uniq.append((s, d))

    print(f"待归档 {len(uniq)} 项" + ("（dry-run，未执行）" if dry else ""))
    for s, d in uniq:
        print("  %s  →  %s" % (os.path.relpath(s, ROOT).replace("\\", "/"),
                                os.path.relpath(d, ROOT).replace("\\", "/")))

    if dry:
        return 0

    for s, d in uniq:
        os.makedirs(os.path.dirname(d), exist_ok=True)
        if os.path.exists(d):
            print(f"  [跳过] 目标已存在：{d}")
            continue
        os.replace(s, d)

    print()
    for root, dirs, files in os.walk(OUT):
        if not files:
            continue
        rel = os.path.relpath(root, ROOT).replace("\\", "/")
        size = sum(os.path.getsize(os.path.join(root, f)) for f in files) / 1024 / 1024
        print("  %-28s %4d 个  %8.1f MB" % (rel, len(files), size))
    return 0


if __name__ == "__main__":
    sys.exit(main())
