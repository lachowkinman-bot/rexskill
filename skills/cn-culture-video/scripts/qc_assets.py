# -*- coding: utf-8 -*-
"""素材体检：收完素材、渲染之前，把「图不对 / 图不可用」两类问题一次性挑出来。

三类检查：
  1) 宽高比：手卷缩略图常是 1280×51 这类细条，塞进 PaintingPanel 必然出画布或糊成一条线
     → 宽高比 > 8 记 FAIL，> 5 记 WARN
  2) 尺寸：长边 < 900 的图在 1920×1080 画布里必糊 → FAIL；短边 < 900 → WARN
  3) 台账一致性：同一文件在台账里出现多条 / 台账无条目 → FAIL；标题与目录题材关键词对不上 → WARN

★ 主题登记表走**数据文件** `assets/reference/_qa_registry.json`（`topics` 子目录→题材关键词）：
  每支新片只需往 JSON 里加条目，不用改脚本——手维护的代码内表必然过期
  （2026-10-26 实测：脚本内的题材表只有 14 个 shanshui 子目录，新片直接空转，见坑 #32）。

用法：
  python scripts/qc_assets.py <主题> [<主题2> ...]        # 体检
  python scripts/qc_assets.py <主题> --cmd               # 打印可恢复删除命令（不执行）
"""
import io
import glob
import json
import os
import sys
from collections import defaultdict

sys.stdout = io.TextIOWrapper(sys.stdout.buffer, encoding="utf-8")

# 项目根解析：**运行时**求值，且不依赖当前工作目录。
#   优先级：CN_VIDEO_ROOT 环境变量 → 脚本自身位置反推（<root>/scripts/x.py）→ 当前工作目录。
# ★ 坑 #36：以前这些是 import 时的常量，指错根时脚本会扫到 0 张图、
#   打出「0 FAIL」+ 退出码 0 —— 一道硬闸门自己静默失效，比没有闸门更危险。
def resolve_root():
    env = os.environ.get("CN_VIDEO_ROOT")
    if env:
        return os.path.abspath(env)
    here = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
    if os.path.isdir(os.path.join(here, "content")):
        return here
    return os.getcwd()


def set_paths():
    global ROOT, LEDGER, REF, REGISTRY
    ROOT = resolve_root()
    LEDGER = os.path.join(ROOT, "assets", "reference", "_metadata.jsonl")
    REF = os.path.join(ROOT, "assets", "reference")
    REGISTRY = os.path.join(REF, "_qa_registry.json")


set_paths()

# 内置兜底：只覆盖最早的 shanshui 一支，其余主题走 _qa_registry.json
BUILTIN_TOPICS = {
    "北宋李成": ["李成", "寒林", "晴峦", "Li Cheng", "Cold Trees"],
    "北宋范宽": ["范寬", "范宽", "谿山", "溪山", "Fan Kuan", "Fan K'uan", "Travelers Among Mountains"],
    "北宋郭熙": ["郭熙", "早春", "Guo Xi"],
    "南宋李唐": ["李唐", "江山小景", "萬壑", "万壑", "Li Tang"],
    "南宋马远": ["馬遠", "马远", "平遠", "平远", "Twin Pines"],
    "南宋夏圭": ["夏珪", "夏圭", "溪山", "Xia Gui"],
    "董源巨然": ["董源", "巨然", "瀟湘", "潇湘", "Dong Yuan", "Xiao and Xiang"],
    "元四家": ["趙孟頫", "赵孟頫", "黃公望", "黄公望", "鵲華", "鹊华", "富春", "Wang Mengfu", "Huang Gongwang"],
    "千里江山": ["千里江山", "Wang Ximeng"],
    "山水技法": ["Chinese", "Chai Ta-k'un"],
    "手卷": ["手卷", "handscroll", "卷", "scroll", "聘金圖", "聘金图", "Diplomatic Mission"],
    "墨法渲染": ["Ink", "Landschap", "Schildering"],
    "题跋印鉴": ["題", "跋", "印", "colophon", "inscription"],
    "宋画册页": ["album", "Album", "landscape", "Landscape"],
}


def load_registry():
    """读素材质检登记表（数据文件）；读不到就只用内置兜底。"""
    reg = {"topics": {}, "prefixes": {}}
    if os.path.exists(REGISTRY):
        try:
            data = json.load(open(REGISTRY, encoding="utf-8"))
            reg["topics"] = data.get("topics") or {}
            reg["prefixes"] = data.get("prefixes") or {}
        except Exception:
            pass
    return reg


def topic_words(reg, theme, subdir):
    words = (reg["topics"].get(theme) or {}).get(subdir)
    if words:
        return words
    return BUILTIN_TOPICS.get(subdir)


def aspect_fail(ratio):
    return ratio > 8


def aspect_warn(ratio):
    return 5 < ratio <= 8


def check_theme(theme, want_cmd=False, reg=None):
    reg = reg if reg is not None else load_registry()
    rows = []
    if os.path.exists(LEDGER):
        for line in open(LEDGER, encoding="utf-8"):
            line = line.strip()
            if not line:
                continue
            d = json.loads(line)
            if d.get("theme") == theme:
                rows.append(d)
    by_file = defaultdict(list)
    for r in rows:
        # 台账里的 file 是相对项目根的路径，这里统一成绝对路径再比对
        by_file[os.path.normpath(os.path.join(ROOT, r.get("file", "")))].append(r)

    files = sorted(glob.glob(os.path.join(REF, theme, "*", "*.jpg")))
    bad, warn, ok = [], [], 0
    try:
        from PIL import Image
    except ImportError:
        Image = None

    for f in files:
        rel = f.replace(os.sep, "/")
        subdir = os.path.basename(os.path.dirname(f))
        w = h = 0
        if Image is not None:
            try:
                w, h = Image.open(f).size
            except Exception:
                w = h = 0
        ratio = (max(w, h) / max(1, min(w, h))) if w and h else 0
        entries = by_file.get(os.path.normpath(f), [])
        titles = [e.get("title", "") for e in entries]
        title = titles[0] if titles else ""

        reasons = []
        if not entries:
            reasons.append("台账无条目")
        elif len(entries) > 1:
            reasons.append(f"台账重复 {len(entries)} 条")
        if ratio and aspect_fail(ratio):
            reasons.append(f"宽高比 {ratio:.1f}:1（>8:1，手卷整卷缩略图不可用）")
        if Image is not None and max(w, h) < 900:
            reasons.append(f"尺寸 {w}x{h}（长边 <900，放进画框必糊）")

        if reasons:
            bad.append((rel, reasons, title))
            continue

        w_reasons = []
        if ratio and aspect_warn(ratio):
            w_reasons.append(f"宽高比 {ratio:.1f}:1（>5:1，画面会偏窄）")
        elif Image is not None and min(w, h) < 900:
            w_reasons.append(f"尺寸 {w}x{h}（短边 <900，略糊）")
        words = topic_words(reg, theme, subdir)
        if words and title and not any(wd.lower() in title.lower() for wd in words):
            w_reasons.append(f"标题与目录题材不符：{title[:46]}")
        elif not words and title:
            w_reasons.append(f"子目录「{subdir}」未登记题材关键词 → 该子目录的题材相符检查无效")
        if w_reasons:
            warn.append((rel, w_reasons, title))
        else:
            ok += 1

    # 主题级空转检查：台账条目没有 title 时，「标题与目录题材相符」整支都判不了
    # （2026-10-25 台账事故后有 8 支是批量重建的，只有 note/subdir/source 三个粗字段）
    if rows and not any((r.get("title") or "").strip() for r in rows):
        note = (rows[0].get("note") or "").strip()
        warn.append((theme + "/", [
            "该主题台账条目没有 title 字段 → 「标题与目录题材相符」检查对整支无效"
            + ("（台账记录：" + note[:40] + "…）" if note else "")], ""))

    return files, bad, warn, ok


def require_project_root():
    """自检：项目根必须同时有 content/ 与台账文件，否则这道闸门就是空转。"""
    missing = []
    if not os.path.isdir(os.path.join(ROOT, "content")):
        missing.append(os.path.join(ROOT, "content"))
    if not os.path.exists(LEDGER):
        missing.append(LEDGER)
    if missing:
        print("✗ 项目根不对，质检无法进行（坑 #36：闸门空转会伪装成「0 FAIL 通过」）")
        for m in missing:
            print("   · 缺少:", m)
        print("   → 设 CN_VIDEO_ROOT=<内容项目根>，或在本项目根目录下运行")
        sys.exit(2)


def main():
    args = [a for a in sys.argv[1:] if not a.startswith("--")]
    want_cmd = "--cmd" in sys.argv
    assert args, "用法: python scripts/qc_assets.py <主题> [...] [--cmd]"
    set_paths()
    require_project_root()
    reg = load_registry()
    total_bad = 0
    empty = 0
    for theme in args:
        files, bad, warn, ok = check_theme(theme, want_cmd, reg)
        print(f"== {theme}: {len(files)} 张 → ✗ {len(bad)} FAIL / ⚠ {len(warn)} WARN / ✓ {ok}")
        if not files:
            print(f"  [FAIL] 主题目录为空或不存在：{os.path.join(REF, theme)}")
            print("         · 扫不到图 ≠ 素材没问题，是主题名/路径写错了（坑 #36）")
            empty += 1
        for rel, reasons, title in bad:
            print(f"  [FAIL] {rel}")
            for r in reasons:
                print(f"         · {r}")
            if title:
                print(f"         · 台账标题：{title[:60]}")
        for rel, reasons, title in warn:
            print(f"  [WARN] {rel}  {'; '.join(reasons)}")
        if bad and want_cmd:
            print("\n  可恢复删除命令：")
            print('  rm -- "' + '" "'.join(rel for rel, _, _ in bad) + '"')
        total_bad += len(bad)
    print("\n结论:", "存在 FAIL——先剔除或补收，再进入 build_timeline" if total_bad else "素材可用")
    sys.exit(1 if (total_bad or empty) else 0)


if __name__ == "__main__":
    main()
