# -*- coding: utf-8 -*-
"""台北故宫典藏开放资料采集器（National Palace Museum, Taipei — Open Data）。

许可（故宮網站資料開放宣告）：
  · 100萬像素「低階」圖檔 → CC0（公眾領域貢獻宣告），**免署名**
  · 600萬像素「中階」圖檔 → CC BY 4.0，**需署名**：
      <品名> 國立故宮博物院，臺北，CC BY 4.0 @ www.npm.gov.tw

数据源（按优先级）：
  1. 官方 Open Data JSON：odapi.npm.gov.tw/data/open/api/v1/digitalCollection/<category>.json
     字段：identifier(文物統一編號) name(品名) category(分類) size(尺寸) era(時代)
           desc(說明) url(文物網址) imageUrl_s(圖示) imageUrl_m(長邊600px圖檔)
  2. 單品詳情頁 / IIIF：digitalarchive.npm.gov.tw/Collection/Detail/<id>?dep=P
  3. data.gov.tw 資料集（可達；托管数据集描述与 odapi 链接）

★ 先跑 --probe：部分部署（機房 IP）會被 Cloudflare 擋，此時本腳本會明確報出
  哪個端點不可達、錯誤碼、以及可行的解法（換網路／設代理），而不是靜默失敗。

用法:
    python scripts/collect_npm.py --probe
    python scripts/collect_npm.py --config npm.themes.json --only shanshui
    python scripts/collect_npm.py --config npm.themes.json --only shanshui --proxy <代理地址>

配置格式（npm.themes.json）:
    {
      "out": "assets/reference",
      "cap": 6,
      "sleep": 1.5,
      "tier": "m",            // "m"=600萬像素(需署名) / "s"=100萬像素(免署名)
      "themes": {
        "shanshui": [
          { "subdir": "北宋郭熙", "category": "paintings", "keyword": "早春圖" },
          { "subdir": "北宋范寬", "category": "paintings", "keyword": "谿山行旅圖" }
        ]
      }
    }
"""
import json
import os
import re
import sys
import io
import time
import argparse
import urllib.parse
import urllib.request

sys.stdout = io.TextIOWrapper(sys.stdout.buffer, encoding="utf-8")

ODAPI = "https://odapi.npm.gov.tw/data/open/api/v1/digitalCollection/{cat}.json"
DETAIL = "https://digitalarchive.npm.gov.tw/Collection/Detail/{id}?dep=P"
DATA_GOV = "https://data.gov.tw/api/v2/rest/dataset/{id}"

UA = {"User-Agent": "ChinaCultureSeries/1.0 (personal non-commercial PD material collection; polite crawler)"}

CC0 = "CC0 (國立故宮博物院 100萬像素低階圖檔，免署名)"
CC_BY = "CC BY 4.0 (國立故宮博物院 600萬像素中階圖檔，需署名)"


def build_opener(proxy=None):
    handlers = []
    if proxy:
        handlers.append(urllib.request.ProxyHandler({"http": proxy, "https": proxy}))
    else:
        handlers.append(urllib.request.ProxyHandler({}))
    return urllib.request.build_opener(*handlers)


def fetch(url, opener, timeout=45, retries=3):
    last = None
    for a in range(retries):
        try:
            req = urllib.request.Request(url, headers=UA)
            with opener.open(req, timeout=timeout) as r:
                return r.read()
        except Exception as e:  # noqa: BLE001
            last = e
            time.sleep(1.5 * (a + 1))
    raise last


def probe(proxy=None):
    """檢查各資料源端點可達性——本機被 Cloudflare 擋時，這裡要說清楚。"""
    opener = build_opener(proxy)
    targets = [
        ("primary", "Open Data JSON（主）", ODAPI.format(cat="paintings")),
        ("primary", "典藏詳情／IIIF", DETAIL.format(id=13997)),
        ("mirror", "data.gov.tw（鏡像說明）", DATA_GOV.format(id=169548)),
    ]
    print("== 台北故宮資料源可達性探測 ==" + (f"（經代理 {proxy}）" if proxy else ""))
    primary_ok = False
    mirror_ok = False
    for kind, name, url in targets:
        try:
            b = fetch(url, opener, timeout=30, retries=1)
            print(f"  ✓ {name:<22} 可達（{len(b)} bytes）  {url}")
            if kind == "primary":
                primary_ok = True
            else:
                mirror_ok = True
        except Exception as e:  # noqa: BLE001
            print(f"  ✗ {name:<22} 不可達：{type(e).__name__}: {e}")
    if primary_ok:
        print("\n  ▶ 主資料源可達，可以執行採集。")
        return True
    if mirror_ok:
        print(
            "\n  ▶ 僅 data.gov.tw 可達：它只托管「資料集描述 + 指向 odapi 的連結」，**不含圖檔本體**，\n"
            "    因此本機仍無法下載圖片。解法：① 換家用網路；② 設 --proxy；"
            "③ 該主題改走 Commons/Met 途徑。"
        )
    else:
        print(
            "\n  ▶ 全部不可達：多半是出口 IP 被 Cloudflare 攔截（機房/datacenter IP 常見）。\n"
            "    解法：① 換家用網路執行；② 設 --proxy（本機代理 host:port）；"
            "③ 改用 Commons/Met 途徑（scripts/collect_materials.py）。"
        )
    return False


def load_category(opener, category):
    url = ODAPI.format(cat=category)
    raw = fetch(url, opener)
    data = json.loads(raw.decode("utf-8-sig"))
    # 兼容多种外层结构：{"data":[...]} / [...] / {"result":[...]}
    if isinstance(data, dict):
        for k in ("data", "result", "items", "list"):
            if isinstance(data.get(k), list):
                return data[k]
        return []
    return data if isinstance(data, list) else []


def pick_image(rec, tier):
    for k in (("imageUrl_m", "imageUrl_s") if tier == "m" else ("imageUrl_s", "imageUrl_m")):
        v = (rec.get(k) or "").strip()
        if v.startswith("http"):
            return v, ("m" if k == "imageUrl_m" else "s")
    return None, None


def attribution(rec, tier):
    name = (rec.get("name") or "").strip()
    return f"{name}。國立故宮博物院，臺北，CC BY 4.0 @ www.npm.gov.tw" if tier == "m" else ""


def rel_to_root(path, root):
    """相对项目根的路径；跨盘符时 relpath 会抛 ValueError，退回绝对路径。"""
    try:
        return os.path.relpath(path, root).replace("\\", "/")
    except ValueError:
        return os.path.abspath(path).replace("\\", "/")


def collect(theme, items, cfg, proxy=None):
    opener = build_opener(proxy)
    out_dir = cfg.get("out", "assets/reference")
    cap = int(cfg.get("cap", 6))
    sleep = float(cfg.get("sleep", 1.5))
    tier = cfg.get("tier", "m")
    root = os.path.abspath(cfg.get("root") or os.path.join(out_dir, "..", ".."))
    meta_path = os.path.join(out_dir, "_metadata.jsonl")
    ledger = []
    if os.path.exists(meta_path):
        with open(meta_path, encoding="utf-8") as f:
            ledger = [json.loads(l) for l in f if l.strip()]
    have = {os.path.normpath(r["file"]) for r in ledger}

    total_new = 0
    for item in items:
        subdir, category = item["subdir"], item["category"]
        kw = item.get("keyword")
        d = os.path.join(out_dir, theme, subdir)
        os.makedirs(d, exist_ok=True)
        print(f"[{theme}/{subdir}] 拉取 category={category} keyword={kw or '-'}")
        try:
            recs = load_category(opener, category)
        except Exception as e:  # noqa: BLE001
            print(f"  [不可達] {type(e).__name__}: {e}")
            continue
        if kw:
            pat = re.compile(re.escape(kw), re.I)
            hits = [r for r in recs if pat.search(json.dumps(r, ensure_ascii=False))]
            recs = hits or recs
        got = len([f for f in os.listdir(d) if f.endswith(".jpg")])
        for rec in recs:
            if got >= cap:
                break
            url, size = pick_image(rec, tier)
            if not url:
                continue
            ident = (rec.get("identifier") or "").strip() or "NA"
            fname = f"{subdir}_{got+1:02d}_{ident}.jpg"
            fpath = os.path.join(d, fname)
            if os.path.normpath(fpath) in have:
                got += 1
                continue
            try:
                blob = fetch(url, opener, timeout=90, retries=2)
                if len(blob) < 8000:
                    continue
                with open(fpath, "wb") as f:
                    f.write(blob)
            except Exception as e:  # noqa: BLE001
                print(f"  [下載失敗] {str(url)[:80]}: {e}")
                continue
            ledger.append({
                "file": rel_to_root(fpath, root),
                "title": (rec.get("name") or "")[:120],
                "url": url,
                "page": rec.get("url") or DETAIL.format(id=ident),
                "license": CC_BY if size == "m" else CC0,
                "artist": (rec.get("artist") or rec.get("author") or "國立故宮博物院")[:100],
                "source": "npm",
                "theme": theme,
                "subdir": subdir,
                "query": f"npm:{category}:{kw or ''}",
                "attribution": attribution(rec, tier),
                "identifier": ident,
                "era": (rec.get("era") or "")[:40],
                "size": (rec.get("size") or "")[:40],
            })
            have.add(os.path.normpath(fpath))
            got += 1
            total_new += 1
            time.sleep(sleep)
        print(f"[{theme}/{subdir}] 现有 {got} 张")

    if total_new:
        with open(meta_path, "w", encoding="utf-8") as f:
            for r in ledger:
                f.write(json.dumps(r, ensure_ascii=False) + "\n")
    print(f"新增 {total_new} 张，台账 {len(ledger)} 条 → {meta_path}")
    print("★ 下一步：人工核验（联览图 + 台账逐条），CC BY 图档须在片内/台账保留署名串")


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--config")
    ap.add_argument("--only", action="append", default=[])
    ap.add_argument("--probe", action="store_true", help="只做可達性探測")
    ap.add_argument("--proxy", help="HTTP 代理地址（host:port）")
    args = ap.parse_args()

    if args.probe or not args.config:
        probe(args.proxy)
        if args.probe:
            return
    if not args.config:
        ap.error("需要 --config（--probe 可单独使用）")

    cfg = json.load(open(args.config, encoding="utf-8"))
    for theme, items in cfg["themes"].items():
        if args.only and theme not in args.only:
            continue
        collect(theme, items, cfg, args.proxy)


if __name__ == "__main__":
    main()
