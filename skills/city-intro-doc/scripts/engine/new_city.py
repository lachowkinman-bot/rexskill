# -*- coding: utf-8 -*-
"""new_city.py — 新城脚手架
从 DataV 行政边界自动计算 bbox/core/dem_bb,生成 data.json 章节骨架(待填文案)与素材抓取配置。
用法:
  python new_city.py <slug> --name 福建南平 --adcode 350700 --prov 350000 \
      --tag "八闽上游 · 双溪合流" --en "NANPING · WHERE THE RIVERS MEET" \
      --out "城市介绍-福建南平.mp4" [--lon 118.19 --lat 26.62]
slug: 小写拼音目录名(如 nanping);--lon/--lat 指定城区中心(默认行政边界质心)
"""
import argparse, json, math, os, sys

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
import geo


def bbox_of_geojson(d):
    xs, ys = [], []
    for f in d.get("features", []):
        g = f.get("geometry") or {}
        polys = [g["coordinates"]] if g.get("type") == "Polygon" else g.get("coordinates", [])
        for poly in polys:
            for ring in poly:
                for lon, lat in ring:
                    xs.append(lon); ys.append(lat)
    if not xs:
        return None
    return min(xs), min(ys), max(xs), max(ys)


def centroid(d):
    bb = bbox_of_geojson(d)
    if not bb:
        return None
    return (bb[0] + bb[2]) / 2, (bb[1] + bb[3]) / 2


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("slug")
    ap.add_argument("--name", required=True, help="如 福建南平")
    ap.add_argument("--adcode", required=True)
    ap.add_argument("--prov", required=True, help="省 adcode")
    ap.add_argument("--tag", default="")
    ap.add_argument("--en", default="")
    ap.add_argument("--out", default=None)
    ap.add_argument("--lon", type=float, default=None)
    ap.add_argument("--lat", type=float, default=None)
    a = ap.parse_args()

    gj = geo.geojson_area(a.adcode, f"{a.slug}_city")
    clon, clat = (a.lon, a.lat) if (a.lon and a.lat) else centroid(gj)
    clon, clat = round(clon, 4), round(clat, 4)

    bbox = [round(clon - 0.09, 4), round(clat - 0.065, 4),
            round(clon + 0.09, 4), round(clat + 0.065, 4)]
    core = [round(clon - 0.05, 4), round(clat - 0.0275, 4),
            round(clon + 0.05, 4), round(clat + 0.0275, 4)]
    dem = [round(clon - 0.35, 4), round(clat - 0.325, 4),
           round(clon + 0.35, 4), round(clat + 0.325, 4)]

    def ch(idx, id_, name, en, num, sub, suben, dur, mode):
        return {"idx": idx, "id": id_, "name": name, "en": en, "num": num,
                "sub": sub, "suben": suben, "dur": dur, "mode": mode,
                "captions": [[0.6, dur - 0.4, "TODO:一句说人话的字幕(≤33字)", "TODO: English line"]]}

    data = {
        "name": a.name,
        "series": f"{a.name.split('市')[-1] if a.name.endswith('市') else a.name[2:]} · TODO定位 · 白模复现",
        "credit": f"{a.name} · buildings: © OpenStreetMap contributors (partly procedural) · CC photos: Wikimedia Commons",
        "bbox": bbox, "core": core, "dem_bb": dem,
        "adcode": a.adcode, "prov": a.prov,
        "out_name": a.out or f"城市介绍-{a.name}.mp4",
        "chapters": [
            {"idx": 0, "id": "baimiao", "name": "白描", "en": "THE CITY",
             "num": "TODO标志性数字", "sub": "TODO副题", "suben": "TODO",
             "dur": 11, "mode": "opening",
             "cam": [[clon, clat, 26000], [clon, clat, 15000]],
             "captions": [[0.6, 5.4, "TODO:这是<城>。……(点题)", "TODO"],
                          [5.4, 10.4, "TODO:一句悬念或反差", "TODO"]]},
            {"idx": 1, "id": "deming", "name": "得名", "en": "THE NAME",
             "num": "TODO年代", "sub": "TODO得名缘由", "suben": "TODO",
             "dur": 10, "mode": "map",
             "cam": [[clon, clat, 20000], [clon, clat, 11000]],
             "tick": "TODO朝代",
             "rings": [{"lon": clon, "lat": clat, "r_m": 1500, "sweep": 6.28}],
             "markers": [{"lon": clon, "lat": clat, "label": "TODO地标", "en": "TODO", "side": 1}],
             "cards": {
                 "archive": {"img": "@antique", "cn": "TODO", "en": "TODO",
                             "src": "Public domain · Wikimedia Commons"},
                 "live": {"img": "@oldtown", "cn": "TODO · 今天", "en": "TODO",
                          "src": "CC · Wikimedia Commons"}},
             "captions": [[0.6, 5.2, "TODO:得名典故(引古籍最佳)", "TODO"],
                          [5.2, 9.6, "TODO:一句收束", "TODO"]]},
        ],
    }
    # 中段模板(模型按 content-guide 填满 24~28 章后自行重排 idx)
    beats = [
        ("早期史", "EARLY AGE", "map"), ("定型", "THE PREFECTURE", "map"),
        ("人物", "A PERSON", "photo"), ("文脉/物产", "CULTURE", "photo"),
        ("山", "THE MOUNTAIN", "contours"), ("水", "THE WATER", "map"),
        ("近代事件", "TURNING POINT", "photo"), ("交通", "THE LINE", "map"),
        ("生长", "GROWTH", "model3d"), ("产业", "INDUSTRY", "photo"),
        ("大数字·面积", "THE LAND", "map"), ("大数字·人口", "THE PEOPLE", "map"),
        ("收束", "CONFLUENCE", "model3d"),
    ]
    idx = 2
    for (nm, en, mode) in beats:
        c = ch(idx, f"b{idx}", nm, en, "TODO", "TODO", "TODO", 9, mode)
        if mode == "contours":
            c["dem_bb"] = dem; c["levels"] = 15
            c["grings"] = [{"x": 960, "y": 540, "r": 200, "phase": 0.5}]
        if mode == "model3d":
            c["bb"] = core
            c["cam3d"] = [[0, 0, 3400, 1500, 8, 40], [0, 0, 2000, 900, 2, 33]]
        data["chapters"].append(c)
        idx += 1
    data["chapters"].append({
        "idx": idx, "id": "ending", "name": "TODO四字题", "en": "TODO · THE END",
        "num": "", "sub": "", "suben": "", "dur": 16, "mode": "night",
        "end": {"title": "TODO四字", "sub": "T O D O · 定 位 语",
                "en": a.en.upper(),
                "sources": [
                    "地图 / 建筑 / 水系: © OpenStreetMap contributors (ODbL) · 部分街区为程序化示意",
                    "图片: Wikimedia Commons(仅 CC BY / CC BY-SA / 公有领域,作者见 CREDITS.md)",
                    "夜光: 依据 OSM 建筑密度合成 · 高程: AWS Terrain Tiles(CC0)",
                    "音乐: 原创程序化氛围声床 · 旁白: 微软 Edge TTS · 画面由代码渲染(白模复现系列)",
                ]},
        "captions": []})

    d = os.path.join(os.environ.get("CITY_INTRO_ROOT", os.getcwd()), "cities", a.slug)
    os.makedirs(d, exist_ok=True)
    out = os.path.join(d, "data.json")
    if os.path.exists(out):
        print("data.json 已存在,不覆盖:", out)
        return
    json.dump(data, open(out, "w", encoding="utf-8"), ensure_ascii=False, indent=1)
    print(f"scaffold -> {out}")
    print(f"bbox={bbox} core={core}")
    print("下一步:按 content-guide 填满章节(总时长≥262s),再跑 fetch_assets.py")


if __name__ == "__main__":
    main()
