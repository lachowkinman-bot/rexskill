# -*- coding: utf-8 -*-
"""geo.py — 数据抓取层(OSM Overpass / Wikimedia Commons / NASA GIBS / AWS Terrarium / DataV)
全部免费公开渠道;每条素材记录许可元数据;带重试与本地缓存。
"""
import json, os, time, math, urllib.request, urllib.parse, random

UA = "CityIntroSeriesBot/1.0 (documentary reproduction; open-data only)"
_HTTPS = "https://"
CACHE = os.path.join(os.environ.get("CITY_INTRO_ROOT",
      os.path.dirname(os.path.dirname(os.path.abspath(__file__)))), "cache")
os.makedirs(CACHE, exist_ok=True)


_last_api = [0.0]


def _get(url, timeout=60, tries=5, binary=False):
    last = None
    for k in range(tries):
        try:
            # Commons/相关 API 限速:两次请求至少间隔 1.5 s
            gap = time.time() - _last_api[0]
            if "api.php" in url or "wmts" not in url and "s3.amazonaws" not in url:
                if gap < 1.5:
                    time.sleep(1.5 - gap)
            _last_api[0] = time.time()
            req = urllib.request.Request(url, headers={"User-Agent": UA})
            with urllib.request.urlopen(req, timeout=timeout) as r:
                data = r.read()
            return data if binary else json.loads(data.decode("utf-8", "replace"))
        except urllib.error.HTTPError as e:
            last = e
            if e.code == 429:
                time.sleep(20 + 15 * k + random.random() * 5)  # 限速退避
            else:
                time.sleep(2.0 + 2.5 * k + random.random())
        except Exception as e:  # noqa
            last = e
            time.sleep(2.0 + 2.5 * k + random.random())
    raise RuntimeError(f"GET failed {url[:120]}: {last}")


# ---------------------------------------------------------------- Overpass
OVERPASS = [
    _HTTPS + "overpass-api.de/api/interpreter",
    _HTTPS + "overpass.kumi.systems/api/interpreter",
    _HTTPS + "overpass.private.coffee/api/interpreter",
]


def overpass(query, tag):
    """带镜像重试与磁盘缓存的 Overpass 查询;query 用 bbox 占位符 {BB}"""
    path = os.path.join(CACHE, f"osm_{tag}.json")
    if os.path.exists(path):
        return json.load(open(path, encoding="utf-8"))
    q = query.replace("{BB}", "")
    for i, ep in enumerate(OVERPASS):
        for attempt in range(2):
            try:
                req = urllib.request.Request(
                    ep, data=urllib.parse.urlencode({"data": q}).encode(),
                    headers={"User-Agent": UA})
                with urllib.request.urlopen(req, timeout=600) as r:
                    data = json.loads(r.read().decode("utf-8", "replace"))
                json.dump(data, open(path, "w", encoding="utf-8"))
                return data
            except Exception as e:  # noqa
                print(f"  overpass {ep.split('/')[2]} try{attempt}: {type(e).__name__}", flush=True)
                time.sleep(5 + 8 * attempt)
    raise RuntimeError("all overpass endpoints failed")


BB = "{BB}"


def bbox_of(bb):
    return f"({bb[1]},{bb[0]},{bb[3]},{bb[2]})"  # lon/lat -> (S,W,N,E)


def q_buildings(bb):
    return f"""[out:json][timeout:900];(way["building"]{bbox_of(bb)};relation["building"]{bbox_of(bb)};);out geom;"""


def q_water(bb):
    return f"""[out:json][timeout:600];(
way["waterway"~"river|stream|canal"]{bbox_of(bb)};
way["natural"="water"]{bbox_of(bb)};
relation["natural"="water"]{bbox_of(bb)};);out geom;"""


def q_roads(bb):
    return f"""[out:json][timeout:600];(way["highway"~"^(trunk|primary|secondary|motorway)$"]{bbox_of(bb)};way["railway"="rail"]{bbox_of(bb)};);out geom;"""


def q_rings(bb):
    """主干/次干路(画金环用)"""
    return f"""[out:json][timeout:600];(way["highway"~"^(secondary|tertiary)$"]{bbox_of(bb)};);out geom;"""


# ---------------------------------------------------------------- Commons
LIC_OK = ("cc0", "public domain", "cc by 3.0", "cc by 4.0", "cc by 2.0", "cc by 2.5",
          "cc by-sa 3.0", "cc by-sa 4.0", "cc by-sa 2.0", "cc by-sa 2.5", "pd")


def _lic_ok(meta):
    lic = (meta.get("LicenseShortName", {}).get("value", "") or "").lower()
    return any(k in lic for k in LIC_OK)


def commons_search(query, limit=40, want=24):
    """返回许可合格的候选 [{title,url,thumb,license,artist,desc,date,w,h}]"""
    q = urllib.parse.quote(f"{query} filetype:bitmap")
    url = (_HTTPS + "commons.wikimedia.org/w/api.php?action=query&format=json"
           f"&generator=search&gsrsearch={q}&gsrnamespace=6&gsrlimit={limit}"
           "&prop=imageinfo&iiprop=url|size|extmetadata&iiurlwidth=2400")
    d = _get(url, timeout=90)
    pages = (d.get("query") or {}).get("pages") or {}
    out = []
    for p in pages.values():
        ii = (p.get("imageinfo") or [{}])[0]
        em = ii.get("extmetadata") or {}
        if not ii.get("thumburl") or ii.get("width", 0) < 1200:
            continue
        if not _lic_ok(em):
            continue
        artist = em.get("Artist", {}).get("value", "")
        import re
        artist = re.sub(r"<[^>]+>", "", artist).strip()
        desc = re.sub(r"<[^>]+>", "", em.get("ImageDescription", {}).get("value", "")).strip()[:120]
        out.append(dict(title=p.get("title", ""), url=ii.get("url"),
                        thumb=ii.get("thumburl"), w=ii.get("width"), h=ii.get("height"),
                        license=em.get("LicenseShortName", {}).get("value", ""),
                        artist=artist, desc=desc,
                        date=(em.get("DateTimeOriginal", {}).get("value", "") or "")[:10]))
    out.sort(key=lambda r: -r["w"])
    return out[:want]


def commons_category(cat, limit=60):
    cat = urllib.parse.quote(cat)
    url = (_HTTPS + "commons.wikimedia.org/w/api.php?action=query&format=json"
           f"&generator=categorymembers&gcmtitle=Category:{cat}&gcmtype=file"
           f"&gcmlimit={limit}&prop=imageinfo&iiprop=url|size|extmetadata&iiurlwidth=2400")
    try:
        d = _get(url, timeout=90)
    except Exception:
        return []
    pages = (d.get("query") or {}).get("pages") or {}
    out = []
    import re
    for p in pages.values():
        ii = (p.get("imageinfo") or [{}])[0]
        em = ii.get("extmetadata") or {}
        if not ii.get("thumburl") or ii.get("width", 0) < 1200:
            continue
        if not _lic_ok(em):
            continue
        artist = re.sub(r"<[^>]+>", "", em.get("Artist", {}).get("value", "")).strip()
        out.append(dict(title=p.get("title", ""), url=ii.get("url"),
                        thumb=ii.get("thumburl"), w=ii.get("width"), h=ii.get("height"),
                        license=em.get("LicenseShortName", {}).get("value", ""),
                        artist=artist, desc="",
                        date=(em.get("DateTimeOriginal", {}).get("value", "") or "")[:10]))
    out.sort(key=lambda r: -r["w"])
    return out


def download(url, path):
    if os.path.exists(path) and os.path.getsize(path) > 10000:
        return
    data = _get(url, timeout=180, binary=True)
    with open(path, "wb") as f:
        f.write(data)


# ---------------------------------------------------------------- tiles
def merc_xy(lon, lat, z):
    n = 2 ** z
    x = (lon + 180.0) / 360.0 * n
    y = (1.0 - math.log(math.tan(math.radians(lat)) + 1 / math.cos(math.radians(lat))) / math.pi) / 2 * n
    return x, y


def fetch_tile(url_base, z, x, y, tag, ext="png"):
    d = os.path.join(CACHE, tag, f"{z}")
    os.makedirs(d, exist_ok=True)
    p = os.path.join(d, f"{x}_{y}.{ext}")
    if os.path.exists(p) and os.path.getsize(p) > 100:
        return p
    url = url_base.format(z=z, x=x, y=y)
    try:
        data = _get(url, timeout=45, tries=3, binary=True)
        with open(p, "wb") as f:
            f.write(data)
        return p
    except Exception:
        return None


def terrarium_tile(z, x, y):
    return fetch_tile(_HTTPS + "s3.amazonaws.com/elevation-tiles-prod/terrarium/{z}/{x}/{y}.png",
                      z, x, y, "terrarium")


def night_tile(z, x, y):
    # GIBS VIIRS Black Marble (PD), GoogleMapsCompatible_Level8 -> z<=8
    return fetch_tile(_HTTPS + "gibs.earthdata.nasa.gov/wmts/epsg3857/best/VIIRS_Black_Marble/"
                      "default/2016-01-01/GoogleMapsCompatible_Level8/{z}/{y}/{x}.png", z, x, y, "night")


def geojson_area(adcode, tag):
    """DataV GeoAtlas 行政边界(公开)。adcode 如 350700=南平, 350000=福建"""
    d = os.path.join(CACHE, f"geo_{tag}.json")
    if os.path.exists(d):
        return json.load(open(d, encoding="utf-8"))
    url = f"{_HTTPS}geo.datav.aliyun.com/areas_v3/bound/{adcode}.json"
    data = _get(url, timeout=60)
    json.dump(data, open(d, "w", encoding="utf-8"))
    return data
