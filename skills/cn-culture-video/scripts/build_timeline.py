# -*- coding: utf-8 -*-
"""构建最终 content/<id>.json：
- 解析素材图片路径（PaintingPanel 页从主题子目录选图，缺图自动回退）
- 用 durations.json 实测旁白时长计算每页时长/起始帧
- 章节卡时长伸缩，使每章首个内容页起点吸附 BGM 节拍/半拍（beatgrid.json）
用法: python build_timeline.py [id ...]
"""
import json
import os
import sys
import io
import glob

sys.stdout = io.TextIOWrapper(sys.stdout.buffer, encoding="utf-8")

def _resolve_root():
    """项目根：CN_VIDEO_ROOT → 脚本位置反推（<root>/scripts/x.py）→ 当前工作目录。
    ★ 不依赖 CWD：闸门脚本在 CWD 变了时会静默扫到别处（坑 #36）。"""
    env = os.environ.get("CN_VIDEO_ROOT")
    if env:
        return os.path.abspath(env)
    here = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
    if os.path.isdir(os.path.join(here, "content")):
        return here
    return os.getcwd()


ROOT = _resolve_root()
FPS = 30

# 每页型的附加秒数（呼吸/留白）
PAD = {
    "TitleInk": 2.2,
    "RootList": 2.2,
    "ThemeCard": 2.6,
    "PaintingPanel": 2.8,
    "QuoteScroll": 2.8,
    "DataGraphic": 3.4,
    "EndCard": 12.0,
}
MIN_DUR = {"TitleInk": 12.0, "PaintingPanel": 8.0, "QuoteScroll": 7.0, "DataGraphic": 10.0, "RootList": 9.0}
BREATH = 1.3  # 章末呼吸


def beatgrid(path):
    if not os.path.exists(path):
        return []
    d = json.load(open(path, encoding="utf-8"))
    return [b for b in (d.get("beat_times") or d.get("beats") or []) if b is not None]


def snap(t, beats, tol=0.30):
    """返回把 t 吸附到最近节拍后的偏移（仅当 |Δ|<=tol），否则 0"""
    if not beats:
        return 0.0
    near = min(beats, key=lambda b: abs(b - t))
    d = near - t
    return d if abs(d) <= tol else 0.0


def pick_images(vid, dirs, used, ref_root):
    """从主题子目录选图：`主题/子目录#N` 指定第 N 张；缺省取第一张未用的。"""
    picked = []
    for d in dirs:
        idx = None
        if "#" in d:
            d, n = d.split("#")
            idx = int(n) - 1
        base = os.path.join(ref_root, d.replace("/", os.sep))
        files = sorted(glob.glob(os.path.join(base, "*.jpg")))
        if not files:
            continue
        if idx is not None and idx < len(files):
            chosen = files[idx]
        else:
            free = [f for f in files if f not in used]
            chosen = (free or files)[0]
        used.add(chosen)
        rel = os.path.relpath(chosen, ROOT).replace("\\", "/")
        picked.append(rel)
    return picked


def theme_pool(vid, ref_root):
    return sorted(glob.glob(os.path.join(ref_root, vid, "*", "*.jpg")))


def main():
    ids = sys.argv[1:]
    ref_root = os.path.join(ROOT, "assets", "reference")
    for src in sorted(glob.glob(os.path.join(ROOT, "content", "*.src.json"))):
        vid = os.path.basename(src).replace(".src.json", "")
        if ids and vid not in ids:
            continue
        data = json.load(open(src, encoding="utf-8"))
        durs = json.load(open(os.path.join(ROOT, "assets", "narration", vid, "durations.json"), encoding="utf-8"))["durations"]
        bgm_grid = beatgrid(os.path.join(ROOT, "ref-analysis", f"beatgrid-{vid}.json"))
        used, pool = set(), set(theme_pool(vid, ref_root))

        pages, t = [], 0.0
        pending_snap = None  # (page_index_to_stretch, content_page_start_time)
        chapter_has_breath = False
        n_cues = 0
        for page in data["pages"]:
            ptype = page["type"]
            nd = durs.get(page["id"], 0.0)
            # 字幕时序（真实语音节奏）：make_narration 落盘的 <pageId>.cues.json
            # 没有则回退到 CaptionBar 的均匀分配（老片兼容）
            extra = {}
            cpath = os.path.join(ROOT, "assets", "narration", vid, page["id"] + ".cues.json")
            if os.path.exists(cpath):
                try:
                    cs = json.load(open(cpath, encoding="utf-8")).get("chunks") or []
                    if cs:
                        extra["captionCues"] = cs
                        n_cues += 1
                except Exception:
                    pass
            if ptype == "ThemeCard":
                dur = PAD["ThemeCard"]
                # 记录：本章首个内容页开始时应吸附节拍 → 由卡片伸缩吸收
                pending_snap = len(pages)
                dur_extra = 0.0
            else:
                dur = nd + PAD.get(ptype, 1.0)
                dur = max(dur, MIN_DUR.get(ptype, 0.0))
                dur_extra = 0.0

            pages.append({**page, **extra, "narrDur": nd, "t0": round(t, 3), "dur": round(dur, 3), "snapExtra": 0.0})
            t += dur

        # 章末呼吸：在每个 EndCard 之前的最后一个内容页后加呼吸
        # 简化：在每个 ThemeCard 前插呼吸页（片头之后除外）
        out_pages = []
        for i, p in enumerate(pages):
            if p["type"] == "ThemeCard" and out_pages and out_pages[-1]["type"] != "TitleInk":
                out_pages.append({"id": p["id"] + "-breath", "type": "BreathGap", "t0": out_pages[-1]["t0"] + out_pages[-1]["dur"], "dur": BREATH, "narrDur": 0.0, "snapExtra": 0.0})
            out_pages.append(p)
        pages = out_pages

        # 重算 t0
        t = 0.0
        for p in pages:
            p["t0"] = round(t, 3)
            t += p["dur"]
        total = t

        # 节拍吸附：内容页（ThemeCard 的下一页）起点吸附最近节拍，偏移记到前一张卡片
        for i, p in enumerate(pages):
            if p["type"] == "ThemeCard" and i + 1 < len(pages) and pages[i + 1]["type"] != "BreathGap":
                nxt = pages[i + 1]
                delta = snap(nxt["t0"], bgm_grid, tol=0.30)
                if abs(delta) > 0.005:
                    p["snapExtra"] = round(delta, 3)
                    p["dur"] = round(p["dur"] + delta, 3)  # 卡片伸缩吸收偏移，避免页间重叠
                    for q in pages[i + 1:]:
                        q["t0"] = round(q["t0"] + delta, 3)
                    total += delta

        # 解析图片
        for p in pages:
            if p["type"] == "PaintingPanel":
                imgs = pick_images(vid, p.get("images", []), used, ref_root)
                if not imgs and pool:
                    f = (pool - used).pop() if (pool - used) else pool[0]
                    used.add(f)
                    imgs = [os.path.relpath(f, ROOT).replace("\\", "/")]
                p["resolvedImages"] = imgs

        # 帧号
        for p in pages:
            p["startFrame"] = int(round(p["t0"] * FPS))
            p["frames"] = max(1, int(round(p["dur"] * FPS)))

        out = {
            "id": vid,
            "title": data["title"],
            "theme": data["theme"],
            "bgm": data["bgm"],
            "music_credit": data["music_credit"],
            "fps": FPS,
            "totalSec": round(total, 2),
            "totalFrames": int(round(total * FPS)),
            "pages": pages,
        }
        dst = os.path.join(ROOT, "content", f"{vid}.json")
        json.dump(out, open(dst, "w", encoding="utf-8"), ensure_ascii=False, indent=1)
        narr_total = sum(p["narrDur"] for p in pages)
        print(f"[{vid}] 总长 {total:.1f}s ({int(total//60)}:{int(total%60):02d})  旁白 {narr_total:.1f}s  {len(pages)} 页  字幕时序 cue {n_cues} 页 → {dst}")


if __name__ == "__main__":
    main()
