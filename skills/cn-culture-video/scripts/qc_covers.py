# -*- coding: utf-8 -*-
"""封面质检：每支成片必须有一张配对封面，且封面本身要站得住。

为什么需要（2026-10-26 eval 实测）：
  旧的质量门 #13 只查「有一张同名 png」——封面渲染失败成纯色、尺寸不对、
  标题与成片对不上、封面比数据旧，全都查不出来。
  这次实测 12/12 封面确实齐备且 1920×1080，但**那是运气好，不是门在管**。

四项判定：
  ① 配对：成片 out/成片/<title>.mp4 ↔ 封面 out/封面/<title>.png，一一对应
  ② 尺寸：1920×1080
  ③ 非纯色：颜色种类足够多（渲染失败/空画面会退化成一块纯色）
  ④ 新鲜度：封面 mtime 不早于该片 data/<id>.json（封面取自 data，数据改了封面就旧了）
     ⚠ 不与成片 mp4 比——封面由 data 渲染，与成片无先后关系

用法:
  python scripts/qc_covers.py              # 全片
  python scripts/qc_covers.py ciqi         # 指定主题
退出码：0 = 全部通过；1 = 有 FAIL
"""
import io
import json
import os
import re
import sys

sys.stdout = io.TextIOWrapper(sys.stdout.buffer, encoding="utf-8")


def resolve_root():
    env = os.environ.get("CN_VIDEO_ROOT")
    if env:
        return os.path.abspath(env)
    here = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
    if os.path.isdir(os.path.join(here, "content")):
        return here
    return os.getcwd()


ROOT = resolve_root()
STUDIO = os.environ.get("CN_VIDEO_STUDIO") or ""  # 未设时封面新鲜度检查自动跳过
FILM_DIR = os.path.join(ROOT, "out", "成片")
COVER_DIR = os.path.join(ROOT, "out", "封面")
W, H = 1920, 1080
MIN_COLORS = 200          # 纯色/近纯色画面会被这条抓住


def check_cover(png):
    """返回 (failures, warnings, info)"""
    fails, warns, info = [], [], {}
    try:
        from PIL import Image
    except ImportError:
        return ["PIL 未安装，无法检查尺寸/纯色"], ["只做了配对检查"], {}
    try:
        im = Image.open(png).convert("RGB")
    except Exception as e:
        return ["封面无法打开：%s" % e], [], {}
    w, h = im.size
    info["size"] = "%d×%d" % (w, h)
    if (w, h) != (W, H):
        fails.append("尺寸 %d×%d（应 %d×%d）" % (w, h, W, H))
    colors = im.resize((160, 90)).getcolors(160 * 90)
    n_colors = len(colors) if colors else 160 * 90
    info["colors"] = n_colors
    if n_colors < MIN_COLORS:
        fails.append("只有 %d 种颜色（<%d）—— 疑似纯色/空画面，渲染多半失败了"
                     % (n_colors, MIN_COLORS))
    elif n_colors < 1000:
        warns.append("只有 %d 种颜色，画面偏简（可能正常，先看一眼）" % n_colors)
    return fails, warns, info


def main():
    ids = [a for a in sys.argv[1:] if not a.startswith("--")]
    cdir = os.path.join(ROOT, "content")
    if not ids:
        ids = sorted(f[:-len(".json")] for f in os.listdir(cdir)
                     if f.endswith(".json") and not f.endswith(".src.json"))
    total = 0
    for vid in ids:
        cj = os.path.join(cdir, vid + ".json")
        if not os.path.exists(cj):
            print(f"== {vid}: ✗ 找不到 content/{vid}.json")
            total += 1
            continue
        data = json.load(open(cj, encoding="utf-8"))
        # 文件名规则与 render_covers.py 保持一致：片名里的 / \ : * ? " < > | 要去掉
        # （成片名如「中国道家道教-水墨粉彩.mp4」，没有斜杠）
        name = re.sub(r"[/\\:*?\"<>|]", "", (data.get("title") or vid).strip())
        film = os.path.join(FILM_DIR, name + ".mp4")
        cover = os.path.join(COVER_DIR, name + ".png")
        fails, warns = [], []
        if not os.path.exists(film):
            fails.append("成片不存在：%s" % os.path.relpath(film, ROOT))
        if not os.path.exists(cover):
            fails.append("封面不存在：%s" % os.path.relpath(cover, ROOT))
        else:
            cf, cw, info = check_cover(cover)
            fails.extend(cf)
            warns.extend(cw)
            # 新鲜度：封面取自 data/<id>.json
            dp = os.path.join(STUDIO, "src", "cn-culture", "data", vid + ".json")
            if os.path.exists(dp) and os.path.getmtime(cover) < os.path.getmtime(dp):
                fails.append("封面早于 data/%s.json —— 数据改了封面没重渲" % vid)
        total += len(fails)
        print(f"== {vid}（{name}）: ✗ {len(fails)} FAIL / ⚠ {len(warns)} WARN")
        for f in fails:
            print("  [FAIL]", f)
        for w in warns:
            print("  [WARN]", w)
    print()
    print("结论:", "存在 FAIL——补渲封面后重跑" if total else "✓ 封面齐备且规格达标")
    return 1 if total else 0


if __name__ == "__main__":
    sys.exit(main())
