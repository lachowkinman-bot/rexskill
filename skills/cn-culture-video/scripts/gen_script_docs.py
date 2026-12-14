# -*- coding: utf-8 -*-
"""从 content/<id>.src.json 生成 docs/04-剧本分镜/<片>.md（旁白全文/引文/素材映射）"""
import glob
import json
import os
import sys
import io

sys.stdout = io.TextIOWrapper(sys.stdout.buffer, encoding="utf-8")

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))

def title_of(vid):
    """片名优先取 content/<id>.json 的 title（去 -水墨粉彩 后缀），
    退回 src.json，再退回 id —— 不再依赖手维护的 TITLES 字典（它必然过期）。"""
    for fn in (f"{vid}.json", f"{vid}.src.json"):
        p = os.path.join(ROOT, "content", fn)
        if os.path.exists(p):
            try:
                t = json.load(open(p, encoding="utf-8")).get("title") or ""
                if t:
                    return t.replace("-水墨粉彩", "")
            except Exception:
                pass
    return vid




def main():
    ids = sys.argv[1:] or sorted(
        os.path.basename(p)[: -len(".src.json")] for p in glob.glob(os.path.join(ROOT, "content", "*.src.json"))
    )
    for vid in ids:
        data = json.load(open(os.path.join(ROOT, "content", f"{vid}.src.json"), encoding="utf-8"))
        th = data["theme"]
        lines = [
            f"# {title_of(vid)} · 剧本分镜",
            "",
            f"- 主色：{th['primary']}（{th['subtitle']}）· 印章：{th['seal']} · 巨字：{th['giant']}",
            f"- BGM：`{data['bgm']}`",
            f"- 署名：{data['music_credit']}",
            "",
            "| # | 页型 | 标题/引文 | 素材 | 旁白 |",
            "|---|---|---|---|---|",
        ]
        for i, p in enumerate(data["pages"], 1):
            t = p["type"]
            head = t
            mid = ""
            mat = ""
            if t in ("TitleInk",):
                mid = th["giant"]
            elif t == "ThemeCard":
                mid = f"{p['chapter']} · {p['char']}（{p['sub']}）"
            elif t == "PaintingPanel":
                mid = p.get("caption", "")
                mat = "、".join(p.get("images", []))
            elif t == "QuoteScroll":
                mid = f"「{p.get('quote','')}」—{p.get('source','')}"
            elif t in ("RootList", "DataGraphic"):
                mid = f"{p.get('title','')}（{p.get('sub','')}）"
                if p.get("variant"):
                    mid += f" [{p['variant']}]"
            narr = (p.get("narration") or "").replace("|", "／")
            lines.append(f"| {i} | {head} | {mid} | {mat} | {narr} |")
        out = os.path.join(ROOT, "docs", "04-剧本分镜", f"{title_of(vid)}.md")
        os.makedirs(os.path.dirname(out), exist_ok=True)
        with open(out, "w", encoding="utf-8") as f:
            f.write("\n".join(lines) + "\n")
        print(f"[{vid}] → {out}")


if __name__ == "__main__":
    main()
