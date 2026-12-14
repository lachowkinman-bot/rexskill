# -*- coding: utf-8 -*-
"""公版素材收集：Wikimedia Commons + Met Museum Open Access → assets/reference/<主题>/

只收 Public Domain / CC0（Commons 另收 CC BY 并在台账标注署名要求）。
产出：assets/reference/_metadata.jsonl 台账（file/theme/subdir/query/title/url/page/license/artist/source）。

★ 配置化用法（新片必用，v3.4 起）：
    python scripts/collect_materials.py --config jieqi.themes.json --dry-run   # 先看计划，不联网
    python scripts/collect_materials.py --config jieqi.themes.json             # 真收
    python scripts/collect_materials.py --config jieqi.themes.json --only jieqi --no-met

配置文件格式：
{
  "cap": 6,             # 每个子目录最多收几张
  "min_width": 900,     # 低于此宽度不要（太小进不了画框，见坑 #27）
  "thumb_width": 1280,  # 下载缩略图宽度——1920 极易触发 Commons 429（坑 #3）
  "sleep": 2.2,         # 每张下载后的间隔秒（限流纪律）
  "out": "assets/reference",
  "themes": {
    "<主题id>": [
      {"query": "检索词", "subdir": "子目录名", "met": "Met 兜底检索词 或 null"}
    ]
  }
}

不带 --config 时走内置旧主题表（向后兼容，新片请一律用配置文件）。
"""
import argparse
import http.client
import json
import sys
import io
import os
import re
import time
import urllib.parse
import urllib.request

sys.stdout = io.TextIOWrapper(sys.stdout.buffer, encoding="utf-8")

API = "https://commons.wikimedia.org/w/api.php"
MET = "https://collectionapi.metmuseum.org/public/collection/v1"
MET_SEARCH = "https://collectionapi.metmuseum.org/public/collection/v1.1/search"  # v1/search 已于 2026-10-01 下线
UA = {"User-Agent": "ChinaCultureSeries/0.4 (personal non-commercial PD material collection)"}

# 项目根：CN_VIDEO_ROOT → 脚本自身位置反推（<root>/scripts/x.py）→ 当前工作目录（坑 #36）
def resolve_root():
    env = os.environ.get("CN_VIDEO_ROOT")
    if env and os.path.isdir(env):
        return env
    here = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
    if os.path.isdir(os.path.join(here, "content")):
        return here
    return os.getcwd()


ROOT = resolve_root()
OUT = os.path.join(ROOT, "assets", "reference")
META = os.path.join(OUT, "_metadata.jsonl")

# 内置旧主题（向后兼容；新片请用 --config）
LEGACY_THEMES = {
    "daojia": [
        ("Laozi Tang dynasty painting", "老子"), ("Zhuangzi butterfly painting", "庄子"),
        ("Taijitu yin yang symbol", "太极"), ("Bagua Eight Trigrams diagram", "八卦"),
        ("Wudang Mountains temple complex", "武当山"), ("Mount Qingcheng Taoist temple", "青城山"),
        ("Yongle Palace mural Chaoyuan", "永乐宫壁画"), ("Daoist immortal painting Ming", "神仙画"),
        ("Chinese painting crane pine", "仙鹤"), ("Xuanwu Zhenwu painting", "真武"),
        ("Mount Tai Taishan summit", "泰山"), ("Daoist temple interior China", "道观"),
    ],
    "ziwei": [
        ("Dunhuang star chart", "敦煌星图"), ("Chinese star map planisphere ancient", "古星图"),
        ("Purple Forbidden enclosure Xuanwu", "紫微垣"), ("Armillary sphere ancient Chinese", "浑仪"),
        ("Beijing Ancient Observatory armillary", "古观象台"), ("Su Song star map", "苏颂星图"),
        ("Twenty-Eight Mansions lunar Chinese", "二十八宿"), ("Luopan compass Chinese", "罗盘"),
        ("Cheonsang Yeolcha Bunyajido star map", "浑天全图"), ("Chinese constellation map Ming", "明代星图"),
        ("Ancient Chinese astronomy book page", "天文古籍"), ("Sundial gnomon Chinese guibiao", "圭表"),
    ],
    "rujia": [
        ("Confucius portrait Wu Daozi", "孔子像"), ("Confucius Temple Qufu Dacheng", "曲阜孔庙"),
        ("Yonghe Temple academy lecture painting", "书院讲学"), ("Yuelu Academy gate", "岳麓书院"),
        ("Imperial examination cell China", "科举号舍"), ("Mencius statue Zoucheng", "孟子"),
        ("Xunzi portrait", "荀子"), ("Ritual bronze ding Zhou dynasty", "青铜礼器"),
        ("Analects printed page Chinese", "论语古籍"), ("Guozijian Beijing archway", "国子监"),
        ("Chinese scholar painting Song dynasty", "文人画"), ("Stone tablet stele Confucius", "碑刻"),
    ],
    "shijia": [
        ("Seated Buddha Gandhara", "犍陀罗佛"), ("Longmen Grottoes Vairocana", "龙门大佛"),
        ("Yungang Grottoes Buddha cave", "云冈石窟"), ("Mogao Caves Dunhuang mural", "敦煌壁画"),
        ("White Horse Temple Luoyang", "白马寺"), ("Bodhidharma painting Zen", "达摩"),
        ("Guanyin painting Song dynasty", "观音画"), ("Diamond Sutra manuscript Dunhuang", "金刚经卷"),
        ("Chinese pagoda Song dynasty", "佛塔"), ("Flying Apsara Dunhuang", "飞天"),
        ("Buddha statue Longmen close", "造像特写"), ("Buddhist temple hall China mountain", "寺院"),
    ],
    "zhuzi": [
        ("Mozi portrait", "墨子"), ("Han Feizi portrait", "韩非子"), ("Sun Tzu The Art of War bamboo", "孙子兵法"),
        ("Bamboo slips manuscript Warring States", "竹简"), ("Warring States period map China", "战国地图"),
        ("Warring States bronze chariot", "战国车马"), ("Guodian Chu slips", "楚简"),
        ("Warring States bronze inscription ding", "金文"), ("Qin Shi Huang terracotta army", "秦俑"),
        ("Chinese ink brush writing set", "文房"), ("Warring States silk manuscript Chu", "帛书"),
        ("Zenghouyi bells Marquis Yi", "编钟"),
    ],
}

OK_LIC = re.compile(r"public domain|pd-old|pd-art|cc0|cc by(?!-(nc|nd|sa))", re.I)
BAD_LIC = re.compile(r"nc|nd|fair use|non-free|by-sa|sharealike|share alike", re.I)
TITLE_BLOCK = re.compile(r"(map of the world|logo|coat of arms|flag of|postage stamp)", re.I)

DEFAULTS = {"cap": 6, "min_width": 900, "thumb_width": 1280, "sleep": 2.2, "out": "assets/reference"}


# --- 全局节流：Commons 对高频 API 调用会回 429（坑 #3），检索与下载共用一个节流器 ---
_API_INTERVAL = 3.0   # 两次 API 调用之间的最小间隔（秒）
_last_api = [0.0]


def _throttle():
    wait = _API_INTERVAL - (time.time() - _last_api[0])
    if wait > 0:
        time.sleep(wait)
    _last_api[0] = time.time()


def api(url, params, retries=6):
    """统一 API 入口：全局节流 + 429 退避 + **网络层错误重试**。

    ★ 网络层错误（URLError / OSError / http.client.*）必须重试：
      实测一轮收集中途出现大量 "<urlopen error [Errno 2] No such file or directory>"，
      那**不是**「文件不存在」，而是连接层瞬断——不重试会让后面所有子目录整片空缺，
      且台账里只留下前面几个子目录，看起来像「素材难找」，实际是网络抖了一下。
    """
    params = dict(params, format="json")
    last_err = None
    for a in range(retries):
        try:
            _throttle()
            req = urllib.request.Request(url + "?" + urllib.parse.urlencode(params), headers=UA)
            with urllib.request.urlopen(req, timeout=40) as r:
                return json.loads(r.read().decode("utf-8"))
        except urllib.error.HTTPError as e:
            if e.code == 429 and a < retries - 1:
                w = 25 * (a + 1)
                print(f"  [API限流] 等 {w}s…")
                time.sleep(w)
                continue
            raise
        except (urllib.error.URLError, OSError, http.client.HTTPException) as e:
            last_err = e
            if a < retries - 1:
                w = 8 * (a + 1)
                print(f"  [网络抖动] {type(e).__name__}: {e} → 等 {w}s 重试")
                time.sleep(w)
                continue
            raise
    raise last_err


def commons_search(query, limit=14, min_width=900, thumb_width=1280):
    data = api(API, {
        "action": "query", "generator": "search",
        "gsrsearch": f"filetype:bitmap {query}", "gsrlimit": limit, "gsrnamespace": 6,
        "prop": "imageinfo", "iiprop": "url|extmetadata|size", "iiurlwidth": thumb_width,
    })
    pages = (data.get("query") or {}).get("pages", {})
    out = []
    for p in sorted(pages.values(), key=lambda x: x.get("index", 99)):
        title = p.get("title", "?")
        ii = (p.get("imageinfo") or [{}])[0]
        em = ii.get("extmetadata", {})
        lic = em.get("LicenseShortName", {}).get("value", "?")
        if ii.get("width", 0) < min_width:
            continue
        if BAD_LIC.search(lic) or not OK_LIC.search(lic):
            continue
        if TITLE_BLOCK.search(title):
            continue
        out.append({
            "title": title,
            "url": ii.get("thumburl") or ii.get("url"),
            "page": "https://commons.wikimedia.org/wiki/" + urllib.parse.quote(title.replace(" ", "_")),
            "license": lic,
            "artist": re.sub(r"<[^>]+>", "", em.get("Artist", {}).get("value", "?"))[:100],
            "w": ii.get("width"), "h": ii.get("height"),
            "source": "wikimedia",
        })
    return out


def met_search(query, limit=6):
    try:
        d = api(MET_SEARCH, {"q": query, "hasImages": "true", "isPublicDomain": "true"})
        ids = (d.get("objectIDs") or [])[:limit]
    except Exception as e:
        print(f"  [met失败] {query}: {e}")
        return []
    out = []
    for oid in ids:
        try:
            o = api(MET + f"/objects/{oid}", {})
        except Exception:
            continue
        img = o.get("primaryImageSmall") or o.get("primaryImage")
        if not img:
            continue
        out.append({
            "title": o.get("title", "?"),
            "url": img,
            "page": o.get("objectURL", ""),
            "license": "Public domain (Met Open Access CC0)",
            "artist": (o.get("artistDisplayName") or "未知")[:100],
            "w": None, "h": None,
            "source": "met",
        })
        time.sleep(0.15)
    return out


def download(url, path, retries=4):
    for attempt in range(retries):
        try:
            req = urllib.request.Request(url, headers=UA)
            with urllib.request.urlopen(req, timeout=120) as r, open(path, "wb") as f:
                while True:
                    chunk = r.read(262144)
                    if not chunk:
                        break
                    f.write(chunk)
            if os.path.getsize(path) > 30000:
                return True
            os.remove(path)
            return False
        except urllib.error.HTTPError as e:
            if e.code == 429 and attempt < retries - 1:
                w = 25 * (attempt + 1)
                print(f"  [下载限流] 等 {w}s…")
                time.sleep(w)
                continue
            if os.path.exists(path):
                os.remove(path)
            raise
        except (urllib.error.URLError, OSError, http.client.HTTPException) as e:
            # 连接层瞬断（IncompleteRead / Errno 2）——重试，别把整张图判死
            if os.path.exists(path):
                try:
                    os.remove(path)
                except OSError:
                    pass
            if attempt < retries - 1:
                w = 8 * (attempt + 1)
                print(f"  [下载抖动] {type(e).__name__}: {e} → 等 {w}s 重试")
                time.sleep(w)
                continue
            raise


def load_plan(args):
    """→ (plan, cfg)；plan = [(topic, query, subdir, met_query_or_None)]"""
    if args.config:
        with open(args.config, encoding="utf-8") as f:
            cfg = json.load(f)
        base = dict(DEFAULTS)
        base.update({k: v for k, v in cfg.items() if k != "themes"})
        if args.cap:
            base["cap"] = args.cap
        topics = cfg.get("themes") or {}
        plan = []
        for topic, items in topics.items():
            for it in items:
                plan.append((topic, it["query"], it["subdir"], it.get("met")))
        return plan, base

    # 旧主题表：把 (query, subdir) 视作无 met 的条目
    topics = args.only.split(",") if args.only else list(LEGACY_THEMES)
    plan = []
    for topic in topics:
        for query, subdir in LEGACY_THEMES.get(topic, []):
            plan.append((topic, query, subdir, None))
    return plan, dict(DEFAULTS)


def main():
    ap = argparse.ArgumentParser(description="公版素材收集（配置化）")
    ap.add_argument("--config", help="主题配置文件 JSON（推荐）")
    ap.add_argument("--only", help="只收这些主题，逗号分隔")
    ap.add_argument("--dry-run", action="store_true", help="只打印计划，不联网")
    ap.add_argument("--no-met", action="store_true", help="禁用 Met 兜底（宁缺毋错，坑 #24）")
    ap.add_argument("--cap", type=int, help="覆盖每子目录上限张数")
    ap.add_argument("--root", help="覆盖项目根（默认 CN_VIDEO_ROOT → 脚本位置 → CWD）")
    args = ap.parse_args()

    global ROOT, OUT, META
    if args.root:
        ROOT = args.root
    OUT = os.path.join(ROOT, "assets", "reference")
    META = os.path.join(OUT, "_metadata.jsonl")

    plan, cfg = load_plan(args)
    if args.only:
        keep = set(args.only.split(","))
        plan = [p for p in plan if p[0] in keep]
    if not plan:
        print("没有可执行的收集计划（检查 --config / --only）")
        return 1

    cap = int(cfg["cap"])
    min_width = int(cfg["min_width"])
    thumb_width = int(cfg["thumb_width"])
    sleep = float(cfg["sleep"])

    # --- 计划预览 ---
    print("=" * 72)
    print(f"项目根 : {ROOT}")
    print(f"素材库 : {OUT}")
    print(f"参数   : cap={cap} min_width={min_width} thumb_width={thumb_width} sleep={sleep}s "
          f"met={'关' if args.no_met else '开'}")
    topics = []
    for t, q, s, m in plan:
        if t not in topics:
            topics.append(t)
    print(f"主题   : {', '.join(topics)}")
    subs = {}
    for t, q, s, m in plan:
        subs.setdefault((t, s), []).append((q, m))
    print(f"子目录 : {len(subs)} 个")
    for (t, s), qs in subs.items():
        d = os.path.join(OUT, t, s)
        cur = len([f for f in os.listdir(d) if f.endswith(".jpg")]) if os.path.isdir(d) else 0
        qtxt = " | ".join(q for q, _ in qs)
        mtxt = " | ".join(m for _, m in qs if m) or "无"
        print(f"  · {t}/{s}  现有 {cur} 张 → 计划补到 {cap} 张")
        print(f"      query: {qtxt}")
        print(f"      met  : {mtxt}")
    print("=" * 72)

    if args.dry_run:
        print("（--dry-run：仅计划，未联网）")
        return 0

    ledger = []
    if os.path.exists(META):
        with open(META, encoding="utf-8") as f:
            ledger = [json.loads(l) for l in f if l.strip()]
    have = {os.path.normpath(r["file"]) for r in ledger}
    used_titles = {}
    for r in ledger:
        used_titles.setdefault(r.get("theme"), set()).add(r.get("title"))

    total_new = 0
    per_topic = {}
    for topic, query, subdir, met_q in plan:
        d = os.path.join(OUT, topic, subdir)
        os.makedirs(d, exist_ok=True)
        got = len([f for f in os.listdir(d) if f.endswith(".jpg")])
        if got >= cap:
            continue
        titles = used_titles.setdefault(topic, set())
        results = []
        try:
            results = commons_search(query, min_width=min_width, thumb_width=thumb_width)
        except Exception as e:
            print(f"[commons失败] {query}: {e}")
        for r in results:
            if got >= cap:
                break
            if r["title"] in titles:
                continue
            fname = f"{subdir}_{got+1:02d}.jpg"
            fpath = os.path.join(d, fname)
            if os.path.normpath(os.path.relpath(fpath, ROOT).replace("\\", "/")) in have:
                got += 1
                continue
            try:
                if not download(r["url"], fpath):
                    continue
            except Exception as e:
                print(f"  [失败] {r['title'][:40]}: {e}")
                continue
            rel = os.path.relpath(fpath, ROOT).replace("\\", "/")
            ledger.append({**r, "file": rel, "theme": topic, "subdir": subdir, "query": query})
            have.add(os.path.normpath(rel))
            titles.add(r["title"])
            got += 1
            total_new += 1
            per_topic[topic] = per_topic.get(topic, 0) + 1
            time.sleep(sleep)

        # Met 兜底：只在 Commons 不足时触发（此时检索词质量最差，见坑 #24）
        if got < 2 and met_q and not args.no_met:
            met_results = met_search(met_q, limit=3)
            for r in met_results:
                if got >= cap:
                    break
                if r["title"] in titles:
                    continue
                fname = f"{subdir}_{got+1:02d}.jpg"
                fpath = os.path.join(d, fname)
                try:
                    if not download(r["url"], fpath):
                        continue
                except Exception as e:
                    print(f"  [met失败dl] {r['title'][:40]}: {e}")
                    continue
                rel = os.path.relpath(fpath, ROOT).replace("\\", "/")
                ledger.append({**r, "file": rel, "theme": topic, "subdir": subdir, "query": query})
                have.add(os.path.normpath(rel))
                titles.add(r["title"])
                got += 1
                total_new += 1
                per_topic[topic] = per_topic.get(topic, 0) + 1
                time.sleep(0.2)

        print(f"[{topic}/{subdir}] {got} 张 ← {query}")
        # ★ 坑 #19：台账**每个子目录完成就落盘**，中断不再全丢
        with open(META, "w", encoding="utf-8", newline="\n") as f:
            for item in ledger:
                f.write(json.dumps(item, ensure_ascii=False) + "\n")
        time.sleep(0.8)

    print(f"\n新增 {total_new} 张：{per_topic}，台账 {len(ledger)} 条 → {META}")
    return 0


if __name__ == "__main__":
    sys.exit(main())
