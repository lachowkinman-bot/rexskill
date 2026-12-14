# -*- coding: utf-8 -*-
"""把 Remotion 工程的组件快照同步到技能包 assets/remotion-cn-culture/。

每支新片都会新增程序化变体/组件，回流时必须同步技能快照，否则技能包里的
示例代码与真实工程脱节。用法：

  python scripts/sync_skill_snapshot.py --project "<Remotion工程>/src/cn-culture" \
      --skill "<技能目录>/assets/remotion-cn-culture"

默认只报告差异；加 --write 才会真正写入技能包。
"""
import argparse
import io
import os
import sys

sys.stdout = io.TextIOWrapper(sys.stdout.buffer, encoding="utf-8")

# 只同步代码与文档，data/*.json 由各篇脚本产出，不进技能包
SYNC_FILES = [
    "theme.ts",
    "parts.tsx",
    "pages.tsx",
    "graphics.tsx",
    "cover.tsx",
    "CultureVideo.tsx",
    "index.tsx",
]


def read_norm(path):
    """按 UTF-8 读入并统一换行符。

    ★ 为什么不用 filecmp 逐字节比：工程侧可能是 CRLF、技能包侧必须 LF
      （坑 #35：CRLF 会让 lint 的 frontmatter 解析失败）——**内容一样但字节不同**，
      逐字节比会一直误报「差异」，让人以为两边真的漂移了。
      比「归一化后的内容」才是这个工具要回答的问题：渲染风格有没有漂移。
    """
    with open(path, "rb") as f:
        return f.read().replace(b"\r\n", b"\n")


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--project", required=True, help="工程组件目录（如 <STUDIO>/src/cn-culture）")
    ap.add_argument("--skill", required=True, help="技能包快照目录，如 .../cn-culture-video/assets/remotion-cn-culture")
    ap.add_argument("--write", action="store_true", help="真正写入技能包（默认只报告）")
    args = ap.parse_args()

    changed, same, missing, only_eol = [], [], [], []
    for name in SYNC_FILES:
        src = os.path.join(args.project, name)
        dst = os.path.join(args.skill, name)
        if not os.path.exists(src):
            print(f"[跳过] 工程侧不存在 {name}")
            continue
        if not os.path.exists(dst):
            missing.append(name)
            continue
        a, b = read_norm(src), read_norm(dst)
        if a == b:
            # 内容一致：只有换行符不同也算一致（写技能包时统一落 LF）
            with open(src, "rb") as f:
                raw = f.read()
            (same if raw == open(dst, "rb").read() else only_eol).append(name)
        else:
            changed.append(name)

    for name in changed + missing:
        print(f"[差异] {name}")
    if only_eol:
        print(f"[仅换行符不同·内容一致] {', '.join(only_eol)}")
    print(f"[一致] {len(same)} 个：{', '.join(same) if same else '（无）'}")

    if not args.write:
        print("\n仅报告模式。加 --write 才会同步到技能包。")
        return

    for name in changed + missing + only_eol:
        src = os.path.join(args.project, name)
        dst = os.path.join(args.skill, name)
        os.makedirs(os.path.dirname(dst), exist_ok=True)
        # 技能包侧统一落 LF（Windows 上用文本模式写会变 CRLF，坑 #35）
        with open(dst, "wb") as f:
            f.write(read_norm(src))
        print(f"[已同步] {name}  ({os.path.getsize(dst)} bytes, LF)")

    print(f"\n技能包快照已同步：{len(changed) + len(missing) + len(only_eol)} 个文件更新。")


if __name__ == "__main__":
    main()
