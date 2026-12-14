# -*- coding: utf-8 -*-
"""render.py — 分章渲染:每章 → 一段无声 mp4(30fps,1080p)
模式:opening(亮白模) / map(暗底地图) / photo(实景KenBurns) /
     model3d(白模体块) / contours(等高线) / night(夜光收尾)
UI 四件套逐帧合成;章节入场淡入;字幕交叉淡变。
"""
import os, sys, math, json, subprocess
import numpy as np
import cv2

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
import mapbase, frame, layout, model3d, geo
from layout import IW, IH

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

FPS = 30

PHOTOS = {}
PHOTOMETA = {}


def _photo(cname, key):
    key = layout.resolve(cname, key)
    if key not in PHOTOS:
        p = os.path.join(ROOT, "cities", cname, "assets", "raw", f"{key}.jpg")
        im = imread_u(p)
        if im is None:
            PHOTOS[key] = None
        else:
            im = cv2.cvtColor(im, cv2.COLOR_BGR2RGB)
            h, w = im.shape[:2]
            if max(h, w) > 2400:
                s = 2400 / max(h, w)
                im = cv2.resize(im, (int(w * s), int(h * s)), interpolation=cv2.INTER_AREA)
            PHOTOS[key] = im
    return PHOTOS[key]


def _meta(cname):
    cname_key = cname
    if cname_key not in PHOTOMETA:
        p = os.path.join(ROOT, "cities", cname, "assets", "raw", "meta.json")
        PHOTOMETA[cname_key] = json.load(open(p, encoding="utf-8")) if os.path.exists(p) else {}
    return PHOTOMETA[cname_key]


# ---------------------------------------------------------------- 调色
def grade(img, dark=1.0, desat=0.10, warm=1.0):
    x = img.astype(np.float32) / 255.0
    x = x * (0.94 - 0.10 * dark)
    x = x * x * (3 - 2 * x) * 0.42 + x * 0.58
    lum = x.mean(axis=2, keepdims=True)
    x = x + np.array([0.030, 0.008, -0.026], np.float32) * (lum ** 1.5) * warm
    if desat:
        x = x * (1 - desat) + lum * desat
    return np.clip(x * 255, 0, 255).astype(np.uint8)


def photo_kb(im, t, move="in", amt=0.14):
    """照片 Ken Burns:in=推近 out=拉远 left/right=平移"""
    ih, iw = im.shape[:2]
    # 覆盖 1080p 的窗口
    s0 = max(IW / iw, IH / ih)
    if move == "in":
        k = 1 + amt * (1 - t)
    elif move == "out":
        k = 1 + amt * t
    else:
        k = 1 + amt * 0.35
    win_w, win_h = IW * k, IH * k
    scale = s0 * (IH * k) / (ih * s0) if False else 1.0
    # 窗口在原图像素空间
    wpx, hpx = win_w / s0, win_h / s0
    cx, cy = iw / 2, ih / 2
    if move == "left":
        cx -= (iw - wpx) / 2 * 0.5 * t
    elif move == "right":
        cx += (iw - wpx) / 2 * 0.5 * t
    elif move == "up":
        cy -= (ih - hpx) / 2 * 0.4 * t
    cx = min(max(cx, wpx / 2), iw - wpx / 2)
    cy = min(max(cy, hpx / 2), ih - hpx / 2)
    Amat = np.array([[1 / s0, 0, IW / 2 - cx / s0 * 1.0], [0, 1 / s0, IH / 2 - cy / s0 * 1.0]], np.float32) \
        if False else np.array([[s0, 0, IW / 2 - cx * s0], [0, s0, IH / 2 - cy * s0]], np.float32)
    out = cv2.warpAffine(im, Amat, (IW, IH), flags=cv2.INTER_LINEAR, borderMode=cv2.BORDER_REPLICATE)
    return out


# ---------------------------------------------------------------- 场景缓存
_SCENES = {}
_GEO = {}


def _scene(cname, bb):
    k = (cname, tuple(np.round(bb, 3)))
    if k not in _SCENES:
        _SCENES[k] = model3d.Scene(cname, bb)
    return _SCENES[k]


def _geojson(cname, tag):
    if tag not in _GEO:
        try:
            _GEO[tag] = geo.geojson_area(_adcode(cname), tag)
        except Exception:
            _GEO[tag] = {"features": []}
    return _GEO[tag]


_ADC = {}


def _adcode(cname):
    if not _ADC:
        for cn in ("nanping", "jiujiang", "shenzhen"):
            d = os.path.join(ROOT, "cities", cn, "data.json")
            if os.path.exists(d):
                _ADC[cn] = json.load(open(d, encoding="utf-8"))["adcode"]
    return _ADC.get(cname)


# ---------------------------------------------------------------- 等高线
_DEM = {}


def _contours(cname, bb, levels=14, blur=0.0):
    """Terrarium 高程 -> 等高线 + 山体阴影层(缓存)"""
    k = (cname, tuple(np.round(bb, 3)))
    if k in _DEM:
        return _DEM[k]
    z = 11
    x0, y0 = geo.merc_xy(bb[0], bb[3], z)
    x1, y1 = geo.merc_xy(bb[2], bb[1], z)
    tiles = {}
    for x in range(int(x0), int(x1) + 1):
        for y in range(int(y0), int(y1) + 1):
            p = geo.terrarium_tile(z, x, y)
            if p:
                tiles[(x, y)] = p
    if not tiles:
        _DEM[k] = None
        return None
    im = None
    for p0 in sorted(tiles.values()):
        t0 = imread_u(p0)
        if t0 is not None and t0.shape[0] >= 256 and t0.shape[1] >= 256:
            im = t0
            break
    if im is None:
        _DEM[k] = None
        return None
    tw = im.shape[1]
    W = (int(x1) - int(x0) + 1) * tw
    H = W * IH // IW
    big = np.zeros((H, W, 3), np.uint8)
    tw2 = im.shape[1]
    for (tx, ty), p in tiles.items():
        t = imread_u(p)
        if t is None or t.shape[0] < tw2 or t.shape[1] < tw2:
            continue
        yy0 = (ty - int(y0)) * tw2
        xx0 = (tx - int(x0)) * tw2
        y1c, x1c = min(H, yy0 + tw2), min(W, xx0 + tw2)
        if yy0 < H and xx0 < W:
            big[yy0:y1c, xx0:x1c] = t[0:y1c - yy0, 0:x1c - xx0]
    e = big.astype(np.float32)
    dem = e[..., 2] * 256 + e[..., 1] + e[..., 0] / 256 - 32768  # imread 是 BGR
    # 裁到 bbox 对应像素
    fx0 = (x0 - int(x0)) * tw2; fx1 = fx0 + (x1 - x0) * tw2
    fy0 = (y0 - int(y0)) * tw2; fy1 = fy0 + (y1 - y0) * tw2
    # 保持 16:9
    cw = int(min(W - fx0, fx1))
    ch = int(cw * IH / IW)
    dem = dem[int(fy0):int(fy0) + ch, int(fx0):int(fx0) + cw]
    dem = cv2.resize(dem, (IW, IH), interpolation=cv2.INTER_CUBIC)
    dem = cv2.GaussianBlur(dem, (0, 0), blur if blur else 4.0)
    vmin, vmax = np.percentile(dem, 2), np.percentile(dem, 99)
    canvas = np.full((IH, IW, 3), 12, np.uint8)
    gx = cv2.Sobel(dem, cv2.CV_32F, 1, 0, ksize=3)
    gy = cv2.Sobel(dem, cv2.CV_32F, 0, 1, ksize=3)
    shade = np.clip(np.sqrt(gx * gx + gy * gy) * 0.02, 0, 1)
    canvas[..., 0] = (16 + shade * 9).astype(np.uint8)
    canvas[..., 1] = (18 + shade * 12).astype(np.uint8)
    canvas[..., 2] = (17 + shade * 9).astype(np.uint8)
    lv = np.linspace(vmin + (vmax - vmin) * 0.10, vmax * 0.99, levels)
    bw = max(2.0, (vmax - vmin) * 0.007)
    for i, L in enumerate(lv):
        m = ((dem > L - bw / 2) & (dem <= L + bw / 2)).astype(np.uint8) * 255
        m = cv2.morphologyEx(m, cv2.MORPH_CLOSE, np.ones((5, 5), np.uint8))
        m = cv2.dilate(m, np.ones((2, 2), np.uint8))
        col = (int(52 + 30 * i / levels), int(96 + 52 * i / levels), int(70 + 40 * i / levels))
        ys, xs = np.nonzero(m)
        canvas[ys, xs] = col
    major = ((dem > lv[len(lv) * 2 // 3]) & (dem <= lv[len(lv) * 2 // 3] + 1)).astype(np.uint8) * 255
    _DEM[k] = canvas
    return canvas


# ---------------------------------------------------------------- 夜光收尾底(离线合成)
_NIGHT = {}


def _night_base(cname, bb, width=2200):
    """GIBS 不可达时:用建筑密度合成"城市夜灯"(暖光点 + 冷底 + 经纬网)"""
    k = (cname, "n", width)
    if k in _NIGHT:
        return _NIGHT[k]
    import mapbase as _mb, random
    d = json.load(open(os.path.join(ROOT, "cities", cname, "data.json"), encoding="utf-8"))
    M = _mb.get_mosaic(cname, "dark")
    pxm = M.px_per_m
    W, H = width, width * IH // IW
    img = np.zeros((H, W, 3), np.uint8)
    img[:] = (7, 9, 12)
    # 经纬网格(每 0.02°)
    grid = np.zeros((H, W, 3), np.uint8)
    for lon10 in range(int(bb[0] * 50), int(bb[2] * 50) + 1):
        x = int((lon10 / 50 - bb[0]) * 111320 * math.cos(math.radians(M.clat)) * pxm * (W / M.W))
        if 0 <= x < W:
            cv2.line(grid, (x, 0), (x, H), (16, 18, 22), 1)
    for lat10 in range(int(bb[1] * 50), int(bb[3] * 50) + 1):
        y = int(H - (lat10 / 50 - bb[1]) * 110540 * pxm * (W / M.W))
        if 0 <= y < H:
            cv2.line(grid, (0, y), (W, y), (16, 18, 22), 1)
    img = cv2.add(img, grid)
    # 密度光斑:建筑掩膜 -> 距离场 -> 光晕
    mask = (M.mosaic[..., 0] > 90).astype(np.uint8) * 255
    mh, mw = mask.shape
    mask_s = cv2.resize(mask, (W, H), interpolation=cv2.INTER_AREA)
    dens = cv2.GaussianBlur(mask_s.astype(np.float32) / 255.0, (0, 0), 3.2)
    dens = np.clip(dens * 1.9, 0, 1)
    base_col = np.zeros((H, W, 3), np.float32)
    base_col[..., 0] = dens * 88
    base_col[..., 1] = dens * 72
    base_col[..., 2] = dens * 46
    img = np.clip(img.astype(np.float32) + base_col, 0, 255).astype(np.uint8)
    # 灯点:高密度区撒小点(城市灯火的"颗粒")
    ys, xs = np.nonzero(dens > 0.22)
    rng = np.random.default_rng(5)
    if len(ys) > 0:
        p = (dens[ys, xs] ** 2.2)
        idx = rng.choice(len(ys), size=min(len(ys), 9000), replace=False,
                         p=p / p.sum())
        for i in idx:
            y, x = ys[i], xs[i]
            b = int(rng.uniform(90, 235) * min(1.0, dens[y, x] + 0.25))
            cv2.circle(img, (int(x), int(y)), 0 if rng.random() < 0.75 else 1,
                       (b, int(b * 0.84), int(b * 0.58)), -1, cv2.LINE_AA)
    glow = cv2.GaussianBlur(img.astype(np.float32), (0, 0), 2.4)
    img = np.clip(img.astype(np.float32) * 0.82 + glow * 0.42, 0, 255).astype(np.uint8)
    _NIGHT[k] = img
    return img


# ---------------------------------------------------------------- UI 组装
def _card_imgs(cname, ch):
    cards = ch.get("cards")
    if not cards:
        return None
    idx = ch["idx"]
    out = []
    spec = [("archive", f"ARCHIVE · {idx*2:02d}", "历史"),
            ("live", f"LIVE VIEW · {idx*2+1:02d}", "今天")]
    for key, index, chip in spec:
        c = cards.get(key)
        if not c:
            continue
        out.append(layout.render_card(c.get("img"), chip, index.split(" ·")[0], index,
                                      c.get("cn", ""), c.get("en", ""),
                                      c.get("src", ""), cname, c.get("crop")))
    return out


def compose_ui(base, ch, t, ch_start, total, ticks, series, credit, city):
    n = len(base)
    a_in = min(1.0, t / 0.5)
    layout.top_bar(base, series, credit)
    # 章节:入场 pop
    pop = 0.92 + 0.08 * min(1.0, t / 0.5)
    layout.chapter_block(base, ch["idx"], ch["name"], ch.get("en", ""), ch.get("num"),
                         ch.get("sub", ""), ch.get("suben", ""), appear=a_in)
    cards = _card_imgs(city, ch)
    if cards:
        for i, card in enumerate(cards):
            aa = min(1.0, max(0.0, (t - 0.3 - i * 0.18) / 0.5))
            if aa > 0:
                layout.paste(base, card, 1326, 128 + i * 362, alpha=aa)
    # 字幕
    for (t0, t1, cn, en) in ch.get("captions", []):
        if t0 <= t < t1 + 0.45:
            al = min(1.0, (t - t0) / 0.4) * min(1.0, (t1 + 0.45 - t) / 0.4)
            if al > 0:
                layout.captions(base, cn, en, alpha=max(0.0, min(1.0, al)))
    # 时间轴(全局)
    g = (ch_start + t) / total
    layout.timeline(base, g, ticks)


# ---------------------------------------------------------------- 各模式
def render_chapter(city, ch, total, ticks, series, credit, out_path):
    dur = ch["dur"]
    n = int(dur * FPS)
    mode = ch.get("mode", "map")
    city_dir = os.path.join(ROOT, "cities", city)
    data = json.load(open(os.path.join(city_dir, "data.json"), encoding="utf-8"))
    bb = data["bbox"]

    if mode in ("map", "opening"):
        M = mapbase.get_mosaic(city, "light" if mode == "opening" else "dark")
        F = frame.Frame(M)
        cam = frame.Cam(ch["cam"][0], ch["cam"][1]) if len(ch["cam"]) > 1 else frame.Cam(ch["cam"][0])
    elif mode == "photo":
        im = _photo(city, ch["photo"])
        if im is None:
            print(f"WARN photo {ch['photo']} missing -> dark map fallback", flush=True)
            _M = mapbase.get_mosaic(city, "dark")
            im = _M.mosaic[::2, ::2]  # 降采样整幅作底
    elif mode == "model3d":
        sc = _scene(city, ch.get("bb", data["core"]))
    elif mode == "contours":
        base = _contours(city, ch.get("dem_bb", data["dem_bb"]), levels=ch.get("levels", 14))
        if base is None:
            print(f"WARN no dem for {city} ch{ch['idx']}", flush=True)
            base = np.full((IH, IW, 3), 14, np.uint8)
    elif mode == "night":
        night_src = _night_base(city, bb)
        import mapbase as _mb2
        F2 = frame.Frame(_mb2.get_mosaic(city, "dark"))

    rings = ch.get("rings", [])
    markers = ch.get("markers", [])
    routes = ch.get("routes", [])
    boundary_city = ch.get("boundary")

    vw = cv2.VideoWriter(out_path, cv2.VideoWriter_fourcc(*"avc1"), FPS, (IW, IH))
    if not vw.isOpened():
        vw = cv2.VideoWriter(out_path, cv2.VideoWriter_fourcc(*"mp4v"), FPS, (IW, IH))
        if not vw.isOpened():
            raise RuntimeError("VideoWriter failed")

    for i in range(n):
        t = i / FPS
        if mode in ("map", "opening"):
            base = F.render(cam, t, grain=0)
            base = base  # mosaic 已含纹理
            w_now = cam.at(t)[2]
            for rg in rings:
                x, y = F.to_screen(rg["lon"], rg["lat"])
                r = rg["r_m"] / w_now * IW
                if -IH < y < 2 * IH and r > 2:
                    layout.golden_ring(base, F, x, y, r, t, phase=rg.get("phase", 0),
                                       sweep=rg.get("sweep", 2 * math.pi), width=rg.get("w", 3))
            for mk in markers:
                x, y = F.to_screen(mk["lon"], mk["lat"])
                if 0 < x < IW and 0 < y < IH:
                    layout.marker(base, F, x, y, mk.get("label", ""), mk.get("en", ""),
                                  mk.get("side", 1), t=t - mk.get("t0", 0.6))
            for rt in routes:
                pts = [F.to_screen(lon, lat) for lon, lat in rt["pts"]]
                layout.route(base, F, pts, t - rt.get("t0", 0.4), color=rt.get("color", layout.BRASS),
                             width=rt.get("w", 2))
            if boundary_city:
                gj = _geojson(city, f"{city}_city")
                if boundary_city == "prov":
                    gj = _geojson(city, f"{city}_prov")
                layout.boundary(base, F, M, gj, color=layout.PURPLE, t=min(1.0, t / 2.5))
            base = grade(base, dark=0.0 if mode == "opening" else 1.0)
        elif mode == "photo":
            base = photo_kb(im, t, ch.get("move", "in"), ch.get("amt", 0.16))
            base = grade(base, dark=1.0, desat=0.16)
        elif mode == "model3d":
            c0, c1 = ch["cam3d"][0], ch["cam3d"][1]
            e = frame.smooth(t / dur)
            cam = sc.cam_at(
                c0[0] + (c1[0] - c0[0]) * e, c0[1] + (c1[1] - c0[1]) * e,
                c0[2] + (c1[2] - c0[2]) * e, c0[3] + (c1[3] - c0[3]) * e,
                c0[4] + (c1[4] - c0[4]) * e, c0[5] + (c1[5] - c0[5]) * e)
            base = model3d.render(sc, cam,
                                  accents=ch.get("accents"), highlight=ch.get("highlight"),
                                  glow_pts=ch.get("glow_pts"))
            base = grade(base, desat=0.04)
        elif mode == "contours":
            base = base.copy()
            for rg in ch.get("grings", []):
                layout.golden_ring(base, None, rg["x"], rg["y"], rg["r"], t,
                                   phase=rg.get("phase", 0), sweep=rg.get("sweep", 2 * math.pi))
            base = grade(base, desat=0.0)
        elif mode == "night":
            k = min(1.0, t / dur)
            zoom = 1.0 + 1.6 * frame.smooth(k)
            win_w = night_src.shape[1] / zoom
            cx = night_src.shape[1] / 2
            cy = night_src.shape[0] / 2 * (1.0 - 0.06 * frame.smooth(k))
            sc = IW / win_w
            Amat = np.array([[sc, 0, IW / 2 - cx * sc], [0, sc, IH / 2 - cy * sc]], np.float32)
            base = cv2.warpAffine(night_src, Amat, (IW, IH), borderMode=cv2.BORDER_REPLICATE)
            F2._last_A = Amat
            try:
                gj = _geojson(city, f"{city}_city")
                layout.boundary(base, F2, None, gj, color=layout.PURPLE, t=min(1.0, t / 3.0), width=2)
            except Exception:
                pass
            base = grade(base, desat=0.05, dark=1.0)

        # 结尾页元素
        if mode == "night" and ch.get("end"):
            ea = min(1.0, max(0.0, (t - ch.get("title_at", 1.2)) / 1.4))
            if ea > 0:
                layout.end_title(base, ch["end"]["title"], ch["end"]["sub"],
                                 ch["end"]["en"], ch["end"]["sources"], alpha=ea)

        compose_ui(base, ch, t, ch.get("_start", 0), total, ticks, series, credit, city)
        # 颗粒(全画面,含 UI,模拟参考片噪点)
        rng = np.random.default_rng(i * 7919)
        g2 = rng.normal(0, 2.6, (IH // 2, IW // 2, 1)).astype(np.float32)
        g2 = cv2.resize(g2, (IW, IH), interpolation=cv2.INTER_NEAREST)[..., None]
        base = np.clip(base.astype(np.float32) + g2, 0, 255).astype(np.uint8)
        # 章首淡入
        if i < 3:
            base = (base * (0.4 + 0.2 * i)).astype(np.uint8)
        vw.write(cv2.cvtColor(base, cv2.COLOR_RGB2BGR))
    vw.release()
    return out_path
