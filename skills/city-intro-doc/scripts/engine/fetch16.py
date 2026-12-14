# -*- coding: utf-8 -*-
"""fetch16.py — 16城素材抓取包装:配置由 data.json + wishlist.json 驱动
用法: python engine/fetch16.py <slug> [<slug> ...]
wishlist.json(cities/<slug>/wishlist.json) 由资料agent交付: {"cats":[], "searches":[]}
"""
import json, os, sys, traceback

ENG = os.environ.get("CITY_INTRO_ENGINE", os.path.dirname(os.path.abspath(__file__)))
os.environ.setdefault("CITY_INTRO_ROOT", os.path.dirname(os.path.dirname(os.path.abspath(__file__))))
sys.path.insert(0, ENG)
os.chdir(ENG)
import fetch_assets as FA  # noqa: E402

ROOT = FA.ROOT


def load_cfg(slug):
    d = json.load(open(os.path.join(ROOT, "cities", slug, "data.json"), encoding="utf-8"))
    wl_path = os.path.join(ROOT, "cities", slug, "wishlist.json")
    wl = {}
    if os.path.exists(wl_path):
        wl = json.load(open(wl_path, encoding="utf-8"))
    else:
        # 兜底:城市英文名检索(资料agent没交wishlist时)
        en = d.get("series", slug).split(" ")[0]
        wl = {"cats": [], "searches": [f"{slug} China skyline", f"{slug} city"]}
        print(f"[{slug}] WARN no wishlist.json, fallback searches", flush=True)
    bb = [round(float(x), 4) for x in d["bbox"]]
    core = [round(float(x), 4) for x in d["core"]]
    dem = [round(float(x), 4) for x in d["dem_bb"]]
    return dict(adcode=str(d["adcode"]), prov=str(d["prov"]),
                bb=tuple(bb), core=tuple(core), dem_bb=tuple(dem),
                cats=wl.get("cats", []), searches=wl.get("searches", []))


def run(slug):
    cfg = FA.CITIES[slug] = load_cfg(slug)
    try:
        FA.fetch_geo(slug, cfg)
    except Exception as e:
        print(f"[{slug}] geo fail: {e}", flush=True)
    for fn in (FA.fetch_osm, FA.fetch_photos, FA.fetch_terrain, FA.fetch_night):
        try:
            fn(slug, cfg)
        except Exception:
            print(f"[{slug}] {fn.__name__} FAILED", flush=True)
            traceback.print_exc()
    FA.contact_sheet(slug)


if __name__ == "__main__":
    for slug in sys.argv[1:]:
        print(f"===== fetch16 {slug} =====", flush=True)
        run(slug)
    print("ALL DONE", flush=True)
