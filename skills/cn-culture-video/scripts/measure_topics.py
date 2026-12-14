# -*- coding: utf-8 -*-
"""未制作主题的公开版权素材**实测**（选题打分用；不靠清单上的「厚实度」预估）。

★ 本工具的三个关键修正（都是实测踩出来的，别退回旧口径）：
  ① **去重**：不同检索词会命中同一张图，直接相加会重复计数 → 按文件标题去重。
  ② **上限**：单词 limit=50/200 都会撞顶，真实池子更大 → limit 可配，
     报告里标「撞顶」提示该主题真实量更高。
  ③ **许可 + 尺寸**：只算 PD / PD-art / PD-old / CC0 / CC BY（排除 NC/ND/SA），
     且宽度 ≥900px（更小的进不了 1620×770 画框）——这才是采集器真正能收进来的量。

★ Met 的 total **不能用来排序**：Met 搜索是全文匹配，实测
  "Chinese costume" 前 8 条里有 Rubens 肖像与欧洲裙装，"Chinese embroidery"
  前排是欧洲祭披，"court lady Chinese painting" 前排全是日本浮世绘。
  → 本工具的 Met 部分只做**二次印证**（拉前 N 个对象看 department/title），
    排序以 Commons 去重可用数为准。

用法:
    python scripts/measure_topics.py                     # 默认候选集
    python scripts/measure_topics.py --only sisu banhua  # 只测指定主题
    python scripts/measure_topics.py --limit 500 --met-objects
"""
import argparse
import io
import json
import os
import re
import sys
import time
import urllib.parse
import urllib.request

sys.stdout = io.TextIOWrapper(sys.stdout.buffer, encoding="utf-8")

API = "https://commons.wikimedia.org/w/api.php"
MET_BASE = "https://collectionapi.metmuseum.org/public/collection"
MET_SEARCH = MET_BASE + "/v1.1/search"
UA = {"User-Agent": "ChinaCultureSeries/0.4 (personal non-commercial PD material survey)"}

OK_LIC = re.compile(r"public domain|pd-old|pd-art|cc0|cc by(?!-(nc|nd|sa))", re.I)
BAD_LIC = re.compile(r"\bnc\b|\bnd\b|fair use|non-free|by-sa|sharealike|share alike", re.I)
MIN_WIDTH = 900

# 同名异物黑名单（实测）：这些词会撞上与中国题材无关的图，命中即剔
NOISE = re.compile(
    r"panoramio|Abukazemov|Bonobo|Kesi Ghat|Kelkit|DPLA|"
    r"HOLBEIN|Holbein|Toucan|Flying Dutchman|San Marino|Old Master|"
    r"Joseon|Joseon|Koryo|Meiji|Taisho|Showa", re.I)

# 主题 → (名称, Commons 检索词组, Met 检索词)
DEFAULT_TOPICS = {
    "sisu":      ("丝绣缂丝", ["缂丝", "刻丝", "kesi", "Chinese silk tapestry", "顾绣", "云锦"], "kesi tapestry Chinese"),
    "zhongyi":   ("中医本草", ["本草纲目", "Chinese materia medica", "针灸 图", "药性 图"], "Chinese materia medica"),
    "banhua":    ("明清版画年画", ["十竹斋", "年画", "芥子园画谱", "套色版画"], "Chinese woodcut print"),
    "nonggeng":  ("农耕文明", ["耕织图", "齐民要术", "农书 刻本", "插秧 图"], "Chinese agricultural print"),
    "qiqi":      ("漆器珐琅", ["漆器", "剔红", "珐琅 景泰蓝", "螺钿 漆"], "Chinese lacquer cloisonne"),
    "fushi":     ("历代服饰", ["服饰", "补子", "冠服", "仕女 服装"], "Chinese court robe Ming"),
    "guqin":     ("古琴", ["古琴", "减字谱", "琴谱", "古琴 铭"], "guqin zither"),
    "mingzhu":   ("四大名著", ["红楼梦图咏", "三国演义 绣像", "水浒传 插图"], "Chinese novel illustration"),
    "renwu":     ("唐宋人物画仕女", ["捣练图", "仕女图", "宫廷 仕女"], "Chinese court painting"),
    "shufa":     ("书法名帖", ["自叙帖", "祭侄文稿", "书法 拓片"], "Chinese calligraphy rubbing"),
    "tianwen":   ("古代天文", ["星图 中国", "浑仪", "苏州石刻天文图"], "Chinese star chart armillary"),
    "jieri":     ("传统节日", ["年画 春节", "元宵 节俗", "社火 图"], "Chinese New Year print"),
    "bianzhong": ("编钟雅乐", ["曾侯乙编钟", "编钟", "楚乐 图"], "Chinese chime bells bianzhong"),
    "wenrenhua": ("写意文人画", ["八大山人", "扬州八怪", "花鸟 写意"], "Chinese literati painting"),
    "kunqu":     ("昆曲京剧", ["京剧 戏单", "昆曲", "戏曲 画"], "Chinese opera print"),
    "piying":    ("皮影木偶", ["皮影", "shadow puppet China", "木偶 戏"], "Chinese shadow puppet"),
    "changcheng": ("长城古都", ["长城 老照片", "明代 城图", "都城 图"], "Great Wall of China"),
    "bingfa":    ("兵法武备", ["武经总要", "火器 铳", "阵法 图"], "Chinese military book woodblock"),
    "menshen":   ("门神财神灶王", ["门神 年画", "灶王爷", "钟馗 画"], "Chinese door god print"),
    "mingjiaju": ("明式家具", ["黄花梨 椅", "明式家具", "家具 图"], "Chinese hardwood furniture"),
}


def _throttle(interval):
    global _last
    w = interval - (time.time() - _last)
    if w > 0:
        time.sleep(w)
    _last = time.time()


_last = 0.0


def commons_api(params, retries=6, interval=2.2):
    global _last
    params = dict(params, format="json")
    for a in range(retries):
        try:
            _throttle(interval)
            url = API + "?" + urllib.parse.urlencode(params)
            req = urllib.request.Request(url, headers=UA)
            with urllib.request.urlopen(req, timeout=60) as r:
                return json.loads(r.read().decode("utf-8"))
        except urllib.error.HTTPError as e:
            if e.code == 429:
                w = 30 * (a + 1)
                print("   [429] 等 %ds…" % w, flush=True)
                time.sleep(w)
                continue
            raise
        except Exception:
            time.sleep(6 * (a + 1))
    raise RuntimeError("Commons API 失败")


def met_api(url):
    req = urllib.request.Request(url, headers=UA)
    with urllib.request.urlopen(req, timeout=40) as r:
        return json.loads(r.read().decode("utf-8"))


def commons_probe(query, limit, interval):
    """返回 (去重可用集合, 撞顶?)"""
    d = commons_api({
        "action": "query", "generator": "search",
        "gsrsearch": "filetype:bitmap " + query, "gsrlimit": limit, "gsrnamespace": 6,
        "prop": "imageinfo", "iiprop": "extmetadata|size",
    }, interval=interval)
    pages = (d.get("query") or {}).get("pages", {})
    good = set()
    for p in pages.values():
        ii = (p.get("imageinfo") or [{}])[0]
        em = ii.get("extmetadata", {})
        lic = em.get("LicenseShortName", {}).get("value", "?")
        title = p.get("title", "")
        if BAD_LIC.search(lic) or not OK_LIC.search(lic):
            continue
        if (ii.get("width") or 0) < MIN_WIDTH:
            continue
        if NOISE.search(title):
            continue
        good.add(title)
    return good, len(pages) >= limit - 5


def met_probe(query, n_objects=0):
    try:
        d = met_api(MET_SEARCH + "?" + urllib.parse.urlencode(
            {"q": query, "hasImages": "true", "isPublicDomain": "true"}))
    except Exception:
        return {"total": None, "样本": []}
    out = {"total": d.get("total") or 0, "样本": []}
    for oid in (d.get("objectIDs") or [])[:n_objects]:
        try:
            o = met_api(MET_BASE + "/v1/objects/%s" % oid)
        except Exception:
            continue
        out["样本"].append({
            "id": oid, "title": o.get("title"), "dept": o.get("department"),
            "artist": o.get("artistDisplayName"),
            "有图": bool(o.get("primaryImage") or o.get("primaryImageSmall")),
        })
        time.sleep(0.3)
    return out


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--only", help="只测这些主题（逗号分隔）")
    ap.add_argument("--limit", type=int, default=300, help="单词检索上限（撞顶说明真实更多）")
    ap.add_argument("--met-objects", action="store_true", help="同时拉 Met 前 6 个对象做二次印证")
    ap.add_argument("--out", help="报告 JSON 路径")
    args = ap.parse_args()

    topics = DEFAULT_TOPICS
    if args.only:
        keys = args.only.split(",")
        topics = {k: DEFAULT_TOPICS[k] for k in keys if k in DEFAULT_TOPICS}

    report = {}
    rows = []
    for cid, (name, queries, met_q) in topics.items():
        uniq = set()
        per_q, saturated = [], False
        for q in queries:
            try:
                g, sat = commons_probe(q, args.limit, 2.2)
            except Exception as e:
                per_q.append("%s:ERR(%s)" % (q, str(e)[:30]))
                continue
            uniq |= g
            saturated = saturated or sat
            per_q.append("%s:%d" % (q, len(g)))
        met = met_probe(met_q, 6 if args.met_objects else 0)
        report[cid] = {"名称": name, "Commons去重可用": len(uniq), "撞顶": saturated,
                       "逐词": per_q, "Met": met}
        rows.append((cid, name, len(uniq), saturated, met.get("total")))
        print("%-11s %-13s 去重可用 %-5d %s | Met total=%s" % (
            cid, name, len(uniq), "（撞顶·真实更多）" if saturated else "", met.get("total")), flush=True)

    rows.sort(key=lambda r: -r[2])
    print("\n=== 按「Commons 去重实际可用」排序（Met total 仅二次印证）===")
    for cid, name, n, sat, mt in rows:
        print("%-11s %-14s %-5d %s" % (cid, name, n, "（撞顶）" if sat else ""))
    if args.out:
        with open(args.out, "w", encoding="utf-8", newline="\n") as f:
            json.dump(report, f, ensure_ascii=False, indent=1)
        print("\n报告 →", args.out)


if __name__ == "__main__":
    main()
