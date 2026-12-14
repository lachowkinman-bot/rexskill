# -*- coding: utf-8 -*-
"""渲染前预检：在 build_timeline / prepare_render / remotion render 之前验证内容与素材完整性。
把"渲染中途才发现缺素材/映射落空"变成"预检一次全暴露"。

用法:
  python check_content.py <id> [<id2> ...] [--root <项目根>]
  （缺省 ROOT = CN_VIDEO_ROOT 环境变量 或 当前目录）

检查项（FAIL 任何一条则退出码 1，禁止渲染）:
  F  theme 字段齐全；bgm 文件存在；music_credit 非空
  F  页 id 唯一；各页型必填字段齐全（ThemeCard.narration 必须为空串）
  F  images 映射可解析：目录存在且有 jpg；#N 序号在 1..张数 内
  F  同一支片内同一图片文件被两页使用（显式 #N 造成的静默重复）
  F  旁白 mp3 缺失（存在 durations.json 时，比对每页）
  F  facts 页 items 必须正好 4 项且含 value/label
  F  静态排版预检：引文/词根/章节字/图注/图形页标题超长（会撑出画布）→ 见 layout_lint()
  W  引文 >27 字（竖排超 3 列）
  W  旁白总时长不在 300-360s（目标 325-335s）
  W  primary 主题色与已交付 8 支重复；章节数 != 5
★ 渲染后还有第二道闸：scripts/qc_frames.py <成片.mp4> content/<id>.json
  （帧级复核「内容是否出画布/被裁切」——竖排多列的错位只在连续渲染下暴露，静帧测不出）
"""
import json
import sys
import io
import os
import glob

sys.stdout = io.TextIOWrapper(sys.stdout.buffer, encoding="utf-8")

# 已占主题色的**兜底**表（只作补充，真实来源是下面 used_colors() 的运行时推导）。
# ★ 2026-10-26 修：这张手维护的表曾漏掉后 4 支（瓷器史/青铜器/玉器/宋代山水画），
#   撞色闸门对它们形同虚设。根因是手维护必然过期 → 改为从项目实际成片推导。
USED_COLORS = {
    "#2F4B55": "daojia", "#5B3A6E": "ziwei", "#B33A2B": "rujia", "#9A6B2F": "shijia",
    "#3B3234": "zhuzi", "#9C4A2F": "dunhuang", "#2E5648": "shanhaijing", "#2C4E72": "tiangongkaiwu",
    "#3E7484": "ciqi", "#3F6B5C": "qingtong", "#6F7F8C": "yuqi", "#6B5B3E": "shanshui",
}
COLOR_NAMES = {"daojia": "道家", "ziwei": "紫微", "rujia": "儒家", "shijia": "释家",
               "zhuzi": "诸子", "dunhuang": "敦煌", "shanhaijing": "山海经", "tiangongkaiwu": "天工开物",
               "ciqi": "瓷器史", "qingtong": "青铜器", "yuqi": "玉器", "shanshui": "宋代山水画"}


def used_colors(root):
    """已占主题色 = 硬编码兜底 + 项目里所有已交付成片 content/<id>.json 的 primary（运行时推导）。

    手维护的色表必然过期（曾漏 4 支），所以真实来源是项目里的成片本身。
    返回 {色值大写: 主题 id}。
    """
    colors = dict(USED_COLORS)
    for p in glob.glob(os.path.join(root, "content", "*.json")):
        if p.endswith(".src.json"):
            continue
        try:
            d = json.load(open(p, encoding="utf-8"))
        except Exception:
            continue
        c = ((d.get("theme") or {}).get("primary") or "").strip().upper()
        vid = d.get("id") or os.path.basename(p)[:-5]
        if c.startswith("#") and len(c) == 7:
            colors.setdefault(c, vid)
    return colors
THEME_FIELDS = ["primary", "soft", "accent", "seal", "giant", "series", "subtitle", "chapterLabel"]
NEED = {
    "TitleInk": ["narration"],
    "RootList": ["title", "sub", "items"],
    "ThemeCard": ["chapter", "char", "sub"],
    "PaintingPanel": ["images", "caption", "narration"],
    "QuoteScroll": ["quote", "source", "narration"],
    "DataGraphic": ["variant", "title", "narration"],
    "EndCard": ["narration"],
}


def resolve_images(root, vid, spec):
    """返回 (解析出的相对路径列表, 错误信息列表)"""
    errs, resolved = [], []
    for d in spec:
        idx = None
        if "#" in d:
            d, n = d.split("#")
            idx = int(n)
        base = os.path.join(root, "assets", "reference", d.replace("/", os.sep))
        files = sorted(glob.glob(os.path.join(base, "*.jpg")))
        if not files:
            errs.append(f"素材目录为空/不存在: assets/reference/{d}")
            continue
        if idx is not None:
            if idx > len(files):
                errs.append(f"#N 越界: {d}#{idx} 但只有 {len(files)} 张")
            else:
                resolved.append(os.path.relpath(files[idx - 1], root).replace(os.sep, "/"))
        else:
            resolved.append(os.path.relpath(files[0], root).replace(os.sep, "/"))
    return resolved, errs


def layout_lint(pages):
    """静态排版预检：按各页型的组件几何提前拦下「会撑出画布/超长」的文案。
    渲染前的第一道闸；渲染后还有 qc_frames.py 帧级复核（两者互补：lint 抓文案，帧检抓渲染态）。
    返回 (FAIL 列表, WARN 列表)"""
    import re
    bad, warn = [], []
    n_cjk = lambda s: len(re.findall(r"[\u4e00-\u9fff0-9A-Za-z]", s or ""))
    for pg in pages:
        pid, typ = pg["id"], pg["type"]
        if typ == "QuoteScroll":
            q = pg.get("quote", "")
            if len(q) > 27:
                bad.append(f"{pid}: 引文 {len(q)} 字 >27（竖排 3 列上限，会撑破版心）")
            if len(q) == 0:
                bad.append(f"{pid}: 引文为空")
        elif typ == "RootList":
            items = pg.get("items") or []
            if not (4 <= len(items) <= 6):
                bad.append(f"{pid}: 词根 {len(items)} 项（系列惯例 5-6 项，超出会挤压）")
            for it in items:
                if len(it.get("label", "")) > 4:
                    bad.append(f"{pid}: label「{it.get('label')}」>4 字（竖排 44px 会超框）")
                if n_cjk(it.get("note", "")) > 14:
                    bad.append(f"{pid}: note「{it.get('note')}」>14 字（会溢出格子）")
        elif typ == "ThemeCard":
            if len(pg.get("char", "")) > 5:
                bad.append(f"{pid}: 章节巨字 >5 字（组件只分 430/330/260 三档）")
            if n_cjk(pg.get("sub", "")) > 10:
                bad.append(f"{pid}: 章节副题 >10 字（竖排超框）")
        elif typ == "PaintingPanel":
            cap = pg.get("caption", "")
            first = cap.split(" · ")[0]
            if n_cjk(first) > 6:
                bad.append(f"{pid}: 图注首段「{first}」>6 字（竖排图注会超框）")
            if n_cjk(cap) > 16:
                warn.append(f"{pid}: 图注 {n_cjk(cap)} 字偏长")
        elif typ == "DataGraphic":
            t, s = n_cjk(pg.get("title", "")), n_cjk(pg.get("sub", ""))
            if t > 8:
                bad.append(f"{pid}: 图形页标题 {t} 字 >8（64px 标题会顶到右画布边）")
            if s > 12:
                warn.append(f"{pid}: 图形页副题 {s} 字偏长")
        elif typ == "TitleInk":
            n = n_cjk(pg.get("narration", ""))
            if not (25 <= n <= 45):
                warn.append(f"{pid}: 片头旁白 {n} 字（惯例 30-40）")
        elif typ == "EndCard":
            n = n_cjk(pg.get("narration", ""))
            if n > 48:
                warn.append(f"{pid}: 片尾旁白 {n} 字偏长（惯例 35）")
    return bad, warn


def check(root, vid):
    bad, warn = [], []
    sp = os.path.join(root, "content", f"{vid}.src.json")
    if not os.path.exists(sp):
        return [f"content/{vid}.src.json 不存在"], []
    data = json.load(open(sp, encoding="utf-8"))

    # theme / bgm / credit
    th = data.get("theme", {})
    for k in THEME_FIELDS:
        if not th.get(k):
            bad.append(f"theme.{k} 缺失")
    p = (th.get("primary") or "").upper()
    uc = used_colors(root)
    if p in uc and uc[p] != vid:
        other = uc[p]
        warn.append(f"主题色 {p} 已被《{COLOR_NAMES.get(other, other)}》占用")
    bgm = data.get("bgm", "")
    if not bgm or not os.path.exists(os.path.join(root, bgm.replace("/", os.sep))):
        bad.append(f"BGM 文件不存在: {bgm}")
    if not data.get("music_credit"):
        bad.append("music_credit 为空（CC BY 必须片内署名）")

    # 页结构
    pages = data.get("pages", [])
    ids = [pg["id"] for pg in pages]
    dup = {i for i in ids if ids.count(i) > 1}
    if dup:
        bad.append(f"页 id 重复: {dup}")
    chapters = {pg.get("chapter") for pg in pages if pg["type"] == "ThemeCard"}
    if len(chapters) != 5:
        warn.append(f"章节数={len(chapters)}（系列惯例 5 章）")
    types = {pg["type"] for pg in pages}
    for t, need in NEED.items():
        if t in types:
            for pg in pages:
                if pg["type"] == t:
                    for k in need:
                        v = pg.get(k)
                        if v is None or v == "" and k != "narration":
                            bad.append(f"{pg['id']}: {t} 缺字段 {k}")
    for pg in pages:
        if pg["type"] == "ThemeCard" and (pg.get("narration") or "") != "":
            bad.append(f"{pg['id']}: ThemeCard.narration 必须为空串（时长由卡片吸收）")
        if pg["type"] == "QuoteScroll" and len(pg.get("quote", "")) > 27:
            warn.append(f"{pg['id']}: 引文 {len(pg['quote'])} 字 >27（竖排超 3 列）")
        if pg["type"] == "DataGraphic" and pg.get("variant") == "facts":
            items = pg.get("items") or []
            if len(items) != 4 or any(not it.get("value") or not it.get("label") for it in items):
                bad.append(f"{pg['id']}: facts 页需 4 项且每项含 value/label")

    # 静态排版预检（防出画布的第一道闸）
    lint_bad, lint_warn = layout_lint(pages)
    bad += lint_bad
    warn += lint_warn

    # 素材映射 + 重复用图
    seen = {}
    for pg in pages:
        if pg["type"] != "PaintingPanel":
            continue
        if not pg.get("images"):
            bad.append(f"{pg['id']}: images 为空")
            continue
        resolved, errs = resolve_images(root, vid, pg["images"])
        bad += [f"{pg['id']}: {e}" for e in errs]
        for r in resolved:
            if r in seen and seen[r] != pg["id"]:
                bad.append(f"图片重复使用: {r} 同时用于 {seen[r]} 与 {pg['id']}（显式 #N 撞图）")
            seen[r] = pg["id"]

    # 素材宽高比：手卷整卷缩略图常是 1280×51 的细条，塞进画框必糊或出画布
    try:
        from PIL import Image
    except ImportError:
        Image = None
    if Image is not None:
        for pg in pages:
            if pg["type"] != "PaintingPanel":
                continue
            resolved, _ = resolve_images(root, vid, pg.get("images", []))
            for rel in resolved:
                try:
                    w, h = Image.open(os.path.join(root, rel.replace("/", os.sep))).size
                except Exception:
                    continue
                ratio = max(w, h) / max(1, min(w, h))
                if ratio > 8:
                    bad.append(f"{pg['id']}: 素材宽高比 {ratio:.1f}:1（{rel}）——手卷整卷缩略图不可用，请换局部图")
                elif ratio > 5:
                    warn.append(f"{pg['id']}: 素材宽高比 {ratio:.1f}:1（{rel}）——画面偏窄")

    # 旁白
    dur_path = os.path.join(root, "assets", "narration", vid, "durations.json")
    if os.path.exists(dur_path):
        durs = json.load(open(dur_path, encoding="utf-8"))["durations"]
        total = 0.0
        for pg in pages:
            txt = (pg.get("narration") or "").strip()
            if txt:
                mp3 = os.path.join(root, "assets", "narration", vid, pg["id"] + ".mp3")
                if not os.path.exists(mp3):
                    bad.append(f"旁白 mp3 缺失: {pg['id']}（改词后需删除旧 mp3 重跑 make_narration）")
                else:
                    total += durs.get(pg["id"], 0.0)
        if total and not (300 <= total <= 360):
            warn.append(f"旁白总时长 {total:.0f}s，超出 300-360s 带（目标 325-335）")
    else:
        warn.append("assets/narration/<id>/durations.json 不存在（Step 4 未跑）")
    return bad, warn


def main():
    args = [a for a in sys.argv[1:]]
    root = os.environ.get("CN_VIDEO_ROOT") or os.getcwd()
    if "--root" in args:
        i = args.index("--root")
        root = args[i + 1]
        args = args[:i] + args[i + 2:]
    assert args, "用法: python check_content.py <id> [...] [--root <项目根>]"
    any_bad = False
    for vid in args:
        bad, warn = check(root, vid)
        print(f"== {vid}: {'✗ ' + str(len(bad)) + ' FAIL' if bad else '✓ 素材/内容预检通过'}"
              f"{'，' + str(len(warn)) + ' WARN' if warn else ''}")
        for b in bad:
            print(f"  [FAIL] {b}")
        for w in warn:
            print(f"  [WARN] {w}")
        any_bad = any_bad or bool(bad)
    print("结论:", "存在 FAIL——修复后重跑本预检，再进入 build_timeline/渲染" if any_bad else "可进入 build_timeline → prepare_render → 渲染")
    sys.exit(1 if any_bad else 0)


if __name__ == "__main__":
    main()
