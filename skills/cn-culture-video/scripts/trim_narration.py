# -*- coding: utf-8 -*-
"""通用旁白修剪：按 {page_id: 新旁白} 批量替换 content/<id>.src.json 的旁白，并回报字数变化。

★ 为什么要有这个（而不是每支片写一个 trim_<主题>.py）：
  历史脚本 trim_narration_v3.py 把替换表**硬编码在脚本里**——每支新片都要新增一份脚本，
  与坑 #32（手维护的表必然过期）同型。本工具改成**数据文件驱动**：
  新片只需写一个 <id>.trim.json，复用本脚本，不新增代码。

用法:
    python scripts/trim_narration.py <id> <trim.json> [--dry-run]
      trim.json 形如 {"page_id": "新的旁白文本", ...}
      （顶层也可写成 {"<id>": {"page_id": "..."}} 的多主题结构）

行为：
  - 只替换 narration 字段，页面结构/字段/顺序一律不动；
  - 改词后**旧 mp3 必须重合成**（make_narration.py 的文案哈希守卫会自动兜住，坑 #29）；
  - 自动打印替换前后的字符数与目标带差值（目标 325-335s，按 4.15 字符/秒折算）。
"""
import io
import json
import os
import sys

sys.stdout = io.TextIOWrapper(sys.stdout.buffer, encoding="utf-8")

RATE = 4.15
TARGET = (325.0, 335.0)


def resolve_root():
    env = os.environ.get("CN_VIDEO_ROOT")
    if env and os.path.isdir(env):
        return env
    here = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
    if os.path.isdir(os.path.join(here, "content")):
        return here
    return os.getcwd()


def chars(text):
    return sum(1 for c in (text or "") if not c.isspace())


def load_trims(path, vid):
    raw = json.load(open(path, encoding="utf-8"))
    # 兼容两种形状：{"page": "..."} 或 {"<id>": {"page": "..."}}
    if vid in raw and isinstance(raw[vid], dict):
        return raw[vid]
    if all(isinstance(v, str) for v in raw.values()):
        return raw
    # 多主题结构里找唯一匹配
    hits = [v for k, v in raw.items() if isinstance(v, dict) and k == vid]
    if len(hits) == 1:
        return hits[0]
    raise SystemExit("无法从 %s 解析出 %s 的替换表" % (path, vid))


def main():
    args = [a for a in sys.argv[1:]]
    dry = "--dry-run" in args
    args = [a for a in args if not a.startswith("--")]
    if len(args) < 2:
        raise SystemExit("用法: python scripts/trim_narration.py <id> <trim.json> [--dry-run]")
    vid, tpath = args[0], args[1]
    root = resolve_root()
    src = os.path.join(root, "content", "%s.src.json" % vid)
    if not os.path.exists(src):
        raise SystemExit("找不到 %s" % src)

    trims = load_trims(tpath, vid)
    data = json.load(open(src, encoding="utf-8"))

    before = sum(chars(p.get("narration")) for p in data["pages"])
    n = 0
    missing = []
    for p in data["pages"]:
        if p["id"] in trims:
            old = p.get("narration") or ""
            new = trims[p["id"]]
            if old != new:
                p["narration"] = new
                n += 1
        elif p["id"] in [k for k in trims]:
            missing.append(p["id"])
    after = sum(chars(p.get("narration")) for p in data["pages"])
    unknown = [k for k in trims if k not in {p["id"] for p in data["pages"]}]

    print("== %s ==" % vid)
    print("替换 %d 页" % n)
    if unknown:
        print("⚠ 替换表里的 page_id 在 src.json 里不存在: %s" % unknown)
    est_b, est_a = before / RATE, after / RATE
    print("全片旁白 %d → %d 字符（%+.0f）" % (before, after, after - before))
    print("预估时长 %.1fs → %.1fs" % (est_b, est_a))
    if TARGET[0] <= est_a <= TARGET[1]:
        print("✓ 在目标带 %.0f-%.0fs 内" % TARGET)
    else:
        need = int((sum(TARGET) / 2 - est_a) * RATE)
        print("⚠ 仍超目标带 %d-%.0fs，需再调约 %+d 字符" % (TARGET[0], TARGET[1], need))
    if dry:
        print("（--dry-run：未写盘）")
        return 0

    with open(src, "w", encoding="utf-8", newline="\n") as f:
        json.dump(data, f, ensure_ascii=False, indent=1)
    print("已写回 %s" % src)
    print("★ 下一步：跑 make_narration.py（文案哈希守卫会自动重合成改动过的页，坑 #29）")
    return 0


if __name__ == "__main__":
    sys.exit(main())
