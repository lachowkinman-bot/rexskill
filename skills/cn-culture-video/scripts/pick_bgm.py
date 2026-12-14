# -*- coding: utf-8 -*-
"""按元数据从 incompetech 目录挑新曲（避免靠曲名盲试 + 404）。

incompetech 提供机器可读全量目录 incompetech.com/music/royalty-free/pieces.json
（1443 首，含 title/filename/length/bpm/instruments/feel/description），
直链下载形如 incompetech.com/music/royalty-free/mp3-royaltyfree/

用法:
    python scripts/pick_bgm.py                        # 列出候选（自动排除本系列已用曲）
    python scripts/pick_bgm.py --season               # 偏「节气/时序」：柔和、笛箫弦乐、2-5.5 分钟
    python scripts/pick_bgm.py --download "Lotus"     # 下载并 ffprobe 校验（>100KB 且可解析）
    python scripts/pick_bgm.py --list-catalog         # 只打印曲名，不联网下载

★ 为什么需要它：曲名盲试会连续 404（实测 26 个候选里 20 个 404），
  且 incompetech 的目录页是 JS 壳、grep 不到曲名 → 唯一可靠的入口就是 pieces.json。
"""
import argparse
import io
import json
import os
import subprocess
import sys
import urllib.request

sys.stdout = io.TextIOWrapper(sys.stdout.buffer, encoding="utf-8")

PIECES_URL = "https://incompetech.com/music/royalty-free/pieces.json"
MP3_BASE = "https://incompetech.com/music/royalty-free/mp3-royaltyfree/"
UA = {"User-Agent": "ChinaCultureSeries/0.4 (personal non-commercial)"}

# 本系列已用曲（跨机器随项目走，读项目 content/*.src.json 的 music_credit 自动推导 + 兜底表）
FALLBACK_USED = {
    "Folk Chinese", "Wuxia2", "Eastern Thought", "Ishikari Lore",
    "Meditation Impromptu 03", "Asian Drums", "Curse of the Scarab",
    "The Builder", "Danse Morialta", "Temple of the Manes", "Bittersweet", "Water Lily",
}

# 分类关键词
INSTR_KEYS = ["flute", "koto", "guzheng", "erhu", "shakuhachi", "pipa", "celesta", "harp",
              "piano", "strings", "guqin", "zither", "kalimba", "music box", "marimba",
              "violin", "cello", "oboe", "clarinet", "banjo", "guitar"]
FEEL_KEYS = ["calm", "gentle", "peaceful", "reflective", "mellow", "wistful", "dreamy",
             "serene", "light", "hopeful", "warm", "sparse", "intimate"]
SEASON_KEYS = ["season", "spring", "summer", "autumn", "winter", "sun", "rain", "wind",
               "field", "farm", "rice", "bloom", "petal", "leaf", "snow", "frost",
               "garden", "orchard", "harvest", "morning", "evening", "moon"]


def resolve_root():
    env = os.environ.get("CN_VIDEO_ROOT")
    if env and os.path.isdir(env):
        return env
    here = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
    if os.path.isdir(os.path.join(here, "content")):
        return here
    return os.getcwd()


def used_titles(root):
    """已用曲名 = 项目 content/*.src.json 里 music_credit 引用的曲名 + 兜底表。"""
    out = set(FALLBACK_USED)
    cdir = os.path.join(root, "content")
    if os.path.isdir(cdir):
        for fn in os.listdir(cdir):
            if not fn.endswith(".src.json"):
                continue
            try:
                d = json.load(open(os.path.join(cdir, fn), encoding="utf-8"))
            except Exception:
                continue
            mc = d.get("music_credit") or ""
            if '"' in mc:
                out.add(mc.split('"')[1].strip())
    return out


def fetch_catalog(cache=None):
    if cache and os.path.exists(cache):
        return json.load(open(cache, encoding="utf-8"))
    req = urllib.request.Request(PIECES_URL, headers=UA)
    with urllib.request.urlopen(req, timeout=120) as r:
        data = json.loads(r.read().decode("utf-8"))
    if cache:
        try:
            with open(cache, "w", encoding="utf-8", newline="\n") as f:
                json.dump(data, f, ensure_ascii=False)
        except Exception:
            pass
    return data


def secs(t):
    try:
        p = [int(x) for x in str(t).split(":")]
        return p[0] * 3600 + p[1] * 60 + p[2]
    except Exception:
        return 0


def score(track, mode):
    ins = (track.get("instruments") or "").lower()
    feel = (track.get("feel") or "").lower()
    desc = (track.get("description") or "").lower()
    s = 0
    s += sum(1 for k in INSTR_KEYS if k in ins)
    s += sum(1 for k in FEEL_KEYS if k in feel)
    if mode == "season":
        s += 2 * sum(1 for k in SEASON_KEYS if k in (ins + " " + feel + " " + desc))
        # 二十四节气要「有呼吸、不喧宾夺主」：太吵的编配扣分
        if any(k in ins for k in ("drum", "bass", "synth", "guitar")):
            s -= 1
    return s


def ffprobe(path):
    exe = os.environ.get("CN_VIDEO_FFPROBE") or "ffprobe"
    try:
        out = subprocess.run([exe, "-v", "error", "-show_entries", "format=duration",
                              "-of", "json", path], capture_output=True, text=True,
                             encoding="utf-8", errors="replace", timeout=60).stdout
        return float(json.loads(out)["format"]["duration"])
    except Exception:
        return None


def download(title, catalog, root):
    t = next((x for x in catalog if x["title"] == title), None)
    if not t:
        print("目录里没有这首：%s" % title)
        return 1
    url = MP3_BASE + urllib.request.quote(t["filename"])
    dst_dir = os.path.join(root, "assets", "music", "candidates")
    os.makedirs(dst_dir, exist_ok=True)
    slug = t["filename"].rsplit(".", 1)[0].lower().replace(" ", "-").replace("'", "")
    dst = os.path.join(dst_dir, "km-%s.mp3" % slug)
    if os.path.exists(dst) and os.path.getsize(dst) > 100000:
        print("已存在：%s" % dst)
        return 0
    print("下载 %s ← %s" % (dst, url))
    req = urllib.request.Request(url, headers=UA)
    with urllib.request.urlopen(req, timeout=600) as r, open(dst, "wb") as f:
        while True:
            chunk = r.read(262144)
            if not chunk:
                break
            f.write(chunk)
    size = os.path.getsize(dst)
    if size < 100000:
        print("✗ 文件过小（%d B）——多半是错误页，已删除" % size)
        os.remove(dst)
        return 1
    dur = ffprobe(dst)
    print("✓ %s  %.1f MB  %s" % (dst, size / 1048576.0, ("%.1fs" % dur) if dur else "时长未知"))
    return 0


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--season", action="store_true", help="偏节气/时序的筛选模式")
    ap.add_argument("--download", help="下载指定曲名（须与目录 title 完全一致）")
    ap.add_argument("--list-catalog", action="store_true", help="打印全部曲名后退出")
    ap.add_argument("--top", type=int, default=20)
    ap.add_argument("--root", help="项目根")
    args = ap.parse_args()

    root = args.root or resolve_root()
    cache = os.path.join(root, "assets", "music", "_incompetech_pieces.json")
    try:
        catalog = fetch_catalog(cache)
    except Exception as e:
        print("目录拉取失败：%s" % e)
        return 2

    if args.list_catalog:
        for t in sorted(catalog, key=lambda x: x["title"]):
            print("%-42s %-10s bpm=%-5s %s" % (t["title"], t.get("length"), t.get("bpm"), t.get("feel")))
        return 0

    if args.download:
        return download(args.download, catalog, root)

    used = used_titles(root)
    cands = []
    for t in catalog:
        if t["title"] in used:
            continue
        L = secs(t.get("length"))
        if not (100 <= L <= 360):
            continue
        sc = score(t, "season" if args.season else "general")
        if sc > 0:
            cands.append((sc, t))
    cands.sort(key=lambda x: (-x[0], x[1]["title"]))
    print("目录 %d 首；已用 %d 首；候选 %d 首\n" % (len(catalog), len(used), len(cands)))
    for sc, t in cands[:args.top]:
        print("%3d | %-38s | %-9s | bpm %-5s | %s" % (sc, t["title"], t.get("length"), t.get("bpm"), t.get("feel")))
        print("      乐器: %s" % t.get("instruments"))
        d = (t.get("description") or "")[:88]
        if d:
            print("      说明: %s" % d)
    return 0


if __name__ == "__main__":
    sys.exit(main())
