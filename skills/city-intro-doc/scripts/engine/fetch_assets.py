# -*- coding: utf-8 -*-
"""fetch_assets.py — 三城素材抓取(全部公开渠道,记录许可)
用法: python fetch_assets.py nanping|jiujiang|shenzhen|all
产出:
  cities/<c>/assets/osm_buildings.json / osm_water.json / osm_roads.json / osm_rings.json
  cities/<c>/assets/raw/*.jpg          (Commons 照片, ≤2400px)
  cities/<c>/assets/raw/meta.json      (许可元数据)
  cities/<c>/assets/raw/thumbs/*.jpg   (联系表用小图)
  cache/terrarium|night tiles, cache/geo_*.json
"""
import os, sys, json, time, traceback
import cv2
import numpy as np

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
import geo

try:
    ROOT
except NameError:
    pass
ROOT = os.environ.get("CITY_INTRO_ROOT", os.path.dirname(os.path.dirname(os.path.abspath(__file__))))

def imread_u(path):
    """cv2.imread 的中文路径安全版(BGR)"""
    try:
        import numpy as _np
        data = _np.fromfile(path, dtype=_np.uint8)
        return cv2.imdecode(data, cv2.IMREAD_COLOR)
    except Exception:
        return None


CITIES = {
    "nanping": dict(
        adcode="350700", prov="350000",
        # 延平城区(两江汇流)核心
        bb=(118.10, 26.55, 118.28, 26.68),          # lon0,lat0,lon1,lat1
        core=(118.14, 26.585, 118.21, 26.63),
        dem_bb=(117.9, 26.4, 118.6, 26.95),
        cats=["Yanping District", "Nanping", "Jian'ou", "Wuyishan City",
              "Min River"],
        searches=["Nanping Fujian skyline", "Yanping Nanping", "Nanping city Fujian",
                  "Jian'ou Fujian", "Wuyishan mountains", "Min River Fujian",
                  "Shuangxi tower Jianning", "Jiufeng mountain Nanping",
                  "Jian ware", "Jian pottery bowl", "Zhu Xi portrait", "Wuyi Mountains",
                  "Wuyi Nine-Bend Stream", "Wuyi rock tea", "bamboo forest China",
                  "Chengcun Han city Wuyishan", "Fujian ancient book Song", "Wuyishan peak"],
    ),
    "jiujiang": dict(
        adcode="360400", prov="360000",
        bb=(115.90, 29.62, 116.10, 29.80),
        core=(115.96, 29.70, 116.04, 29.75),
        dem_bb=(115.5, 29.25, 116.4, 29.85),
        cats=["Jiujiang", "Xunyang District", "Lushan", "Poyang Lake",
              "Lushan Quaternary National Geopark"],
        searches=["Jiujiang city", "Jiujiang Yangtze", "Lushan waterfall",
                  "Lushan Jiujiang", "Poyang Lake", "Xunyang tower",
                  "Pipaling Jiujiang", "Yangtze River Jiujiang bridge",
                  "Bai Juyi", "Donglin Temple", "White Deer Grotto Academy",
                  "Kuling Lushan", "Lushan fog clouds", "Poyang Lake birds",
                  "Jiujiang 1900", "Jiujiang bridge night", "Lushan tea"],
    ),
    "shenzhen": dict(
        adcode="440300", prov="440000",
        bb=(113.80, 22.47, 114.20, 22.65),
        core=(113.90, 22.52, 114.12, 22.58),
        dem_bb=(113.6, 22.3, 114.5, 22.85),
        cats=["Shenzhen", "Skyline of Shenzhen", "Shenzhen Bay",
              "Dapeng Fortress", "Nantou (Shenzhen)", "Futian District",
              "Luohu District"],
        searches=["Shenzhen skyline", "Shenzhen Futian CBD", "Shenzhen Luohu",
                  "Shenzhen Bay bridge", "Dapeng fortress", "Shenzhen river",
                  "Shenzhen park green", "Shenzhen night skyline",
                  "Ping An Finance Centre", "Shenzhen mangrove", "Yantian Port",
                  "Shenzhen park", "Shenzhen street crowd", "Nantou ancient city",
                  "Shenzhen Bay", "Qianhai Shenzhen", "Shenzhen Lianhuashan"],
    ),
}


def fetch_osm(cname, cfg):
    A = os.path.join(ROOT, "cities", cname, "assets"); os.makedirs(A, exist_ok=True)
    for tag, q in (("osm_buildings", geo.q_buildings(cfg["bb"])),
                   ("osm_water", geo.q_water(cfg["bb"])),
                   ("osm_roads", geo.q_roads(cfg["bb"]))):
        p = os.path.join(A, f"{tag}.json")
        if os.path.exists(p):
            print(f"[{cname}] {tag} cached", flush=True); continue
        print(f"[{cname}] overpass {tag} ...", flush=True)
        t0 = time.time()
        d = geo.overpass(q, f"{cname}_{tag}")
        n = len(d.get("elements", []))
        json.dump(d, open(p, "w", encoding="utf-8"))
        print(f"[{cname}] {tag}: {n} elements in {time.time()-t0:.0f}s", flush=True)


def fetch_photos(cname, cfg):
    A = os.path.join(ROOT, "cities", cname, "assets", "raw")
    os.makedirs(os.path.join(A, "thumbs"), exist_ok=True)
    meta_path = os.path.join(A, "meta.json")
    meta = json.load(open(meta_path, encoding="utf-8")) if os.path.exists(meta_path) else {}
    seen = {m["title"] for m in meta.values()}
    cands = {}
    for cat in cfg["cats"]:
        for r in geo.commons_category(cat):
            cands[r["title"]] = r
    for q in cfg["searches"]:
        for r in geo.commons_search(q):
            cands[r["title"]] = r
    rank = [r for t, r in cands.items() if t not in seen and r["w"] >= 1400]
    rank.sort(key=lambda r: -r["w"])
    n0 = len(meta)
    for i, r in enumerate(rank):
        key = f"p{n0+i:03d}"
        try:
            geo.download(r["thumb"], os.path.join(A, f"{key}.jpg"))
            thumb_p = os.path.join(A, "thumbs", f"{key}.jpg")
            geo.download(r["thumb"].replace("/2400px-", "/320px-"), thumb_p)
            meta[key] = dict(title=r["title"], license=r["license"], artist=r["artist"],
                             date=r["date"], desc=r["desc"], url=r["url"],
                             page=("https://commons.wikimedia.org/wiki/") +
                                  r["title"].replace(" ", "_"),
                             w=r["w"], h=r["h"])
            json.dump(meta, open(meta_path, "w", encoding="utf-8"),
                      ensure_ascii=False, indent=1)
            if (i + 1) % 8 == 0:
                print(f"[{cname}] photos {i+1}/{len(rank)}", flush=True)
        except Exception as e:
            print(f"[{cname}] photo fail {r['title'][:50]}: {e}", flush=True)
        if i > 150:
            break
    json.dump(meta, open(meta_path, "w", encoding="utf-8"), ensure_ascii=False, indent=1)
    print(f"[{cname}] photos total {len(meta)}", flush=True)


def fetch_terrain(cname, cfg):
    from geo import merc_xy, terrarium_tile
    lon0, lat0, lon1, lat1 = cfg["dem_bb"]
    for z in (10,):
        x0, y0 = merc_xy(lon0, lat0, z); x1, y1 = merc_xy(lon1, lat1, z)
        for x in range(int(x0), int(x1) + 1):
            for y in range(int(y0), int(y1) + 1):
                terrarium_tile(z, x, y)
        print(f"[{cname}] terrarium z{z} ok", flush=True)


def fetch_night(cname, cfg):
    from geo import merc_xy, night_tile
    lon0, lat0, lon1, lat1 = cfg["bb"]
    for z in (7,):
        x0, y0 = merc_xy(lon0, lat0, z); x1, y1 = merc_xy(lon1, lat1, z)
        for x in range(int(x0), int(x1) + 1):
            for y in range(int(y0), int(y1) + 1):
                night_tile(z, x, y)
    print(f"[{cname}] night ok", flush=True)


def fetch_geo(cname, cfg):
    geo.geojson_area(cfg["adcode"], f"{cname}_city")
    geo.geojson_area(cfg["prov"], f"{cname}_prov")


def contact_sheet(cname):
    """缩略图联系表,供人工挑片与水印检查"""
    import cv2, numpy as np
    A = os.path.join(ROOT, "cities", cname, "assets", "raw")
    mp = os.path.join(A, "meta.json")
    if not os.path.exists(mp):
        print(f"[{cname}] no meta yet", flush=True); return
    meta = json.load(open(mp, encoding="utf-8"))
    keys = sorted(meta)
    cols, cw = 6, 320
    rows = (len(keys) + cols - 1) // cols
    sheet = np.full((rows * 260, cols * cw, 3), 24, np.uint8)
    for i, k in enumerate(keys):
        p = os.path.join(A, "thumbs", f"{k}.jpg")
        im = imread_u(p)
        if im is None:
            continue
        h = int(200 * im.shape[0] / im.shape[1])
        im = cv2.resize(im, (200, h))
        if h > 230:
            im = im[:230]
        r, c = divmod(i, cols)
        y, x = r * 260 + 24, c * cw + 8
        sheet[y:y + im.shape[0], x:x + im.shape[1]] = im
        cv2.putText(sheet, f"{k} {meta[k]['license'][:14]}", (x, y - 6),
                    cv2.FONT_HERSHEY_SIMPLEX, 0.45, (0, 255, 255), 1)
    out = os.path.join(A, f"contact_{cname}.png")
    ok, buf = cv2.imencode(".png", sheet)
    if ok:
        buf.tofile(out)
    print(f"[{cname}] contact -> {out}", flush=True)


def main():
    which = sys.argv[1] if len(sys.argv) > 1 else "all"
    names = list(CITIES) if which == "all" else [which]
    for cname in names:
        cfg = CITIES[cname]
        try:
            fetch_geo(cname, cfg)
        except Exception as e:
            print(f"[{cname}] geo fail: {e}", flush=True)
        for fn in (fetch_osm, fetch_photos, fetch_terrain, fetch_night):
            try:
                fn(cname, cfg)
            except Exception:
                print(f"[{cname}] {fn.__name__} FAILED", flush=True)
                traceback.print_exc()
        contact_sheet(cname)
    print("ALL DONE", flush=True)


if __name__ == "__main__":
    main()
