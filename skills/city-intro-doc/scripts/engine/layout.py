# -*- coding: utf-8 -*-
"""layout.py — 版式四件套(合肥拆解 §3 像素规格)+ 覆盖层(金环/标记/路线/边界)
全部在 1920×1080 RGB 上合成。UI 元素缓存为 RGBA 位图。
"""
import os, math, json
import numpy as np
import cv2
from PIL import Image, ImageDraw, ImageFont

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

IW, IH = 1920, 1080

BRASS = (168, 146, 92)
BRASS_HI = (200, 180, 138)
CAP_W = (240, 236, 228)
GRAY = (138, 138, 134)
GRAY_D = (85, 83, 78)
CARD_BG = (16, 16, 16)
CARD_EDGE = (58, 58, 56)
PURPLE = (150, 90, 200)
TEAL = (80, 190, 190)

def _font_dir():
    cands = [os.environ.get("CITY_INTRO_FONTS", "")]
    windir = os.environ.get("WINDIR") or os.environ.get("SystemRoot")
    if windir:
        cands.append(os.path.join(windir, "Fonts"))
    cands += [os.path.expanduser("~/.fonts"), "/usr/share/fonts/truetype/noto",
              "/usr/share/fonts"]
    for c in cands:
        if c and os.path.exists(os.path.join(c, "NotoSansSC-VF.ttf")):
            return c
    return cands[0] or os.path.expanduser("~/.fonts")


_FD = _font_dir()
F_SANS = os.path.join(_FD, "NotoSansSC-VF.ttf")
F_SERIF = os.path.join(_FD, "NotoSerifSC-VF.ttf")
F_MONO = os.path.join(_FD, "consola.ttf")
F_ITAL = os.path.join(_FD, "segoeuii.ttf")

_FC = {}


def font(path, size, weight=None):
    k = (path, size, weight)
    if k not in _FC:
        f = ImageFont.truetype(path, size)
        if weight:
            try:
                f.set_variation_by_name(weight)
            except Exception:
                pass
        _FC[k] = f
    return _FC[k]


_TXT = {}


def text_img(s, px, color, path=F_SANS, weight=None, spacing=0, italic=False):
    """渲染文字 -> RGBA numpy;letterspacing=额外像素"""
    key = (s, px, color, path, weight, spacing, italic)
    if key in _TXT:
        return _TXT[key]
    f = font(path, px, weight)
    # 逐字排(支持字距);行高
    ws = []
    for ch in s:
        bb = f.getbbox(ch)
        ws.append(f.getlength(ch))
    total = int(sum(ws) + spacing * max(0, len(s) - 1)) + px
    h = int(px * 1.55)
    img = Image.new("RGBA", (total, h), (0, 0, 0, 0))
    d = ImageDraw.Draw(img)
    x = px // 2
    for ch in s:
        d.text((x, px * 0.12), ch, font=f, fill=color + (255,),
               stroke_width=min(4, max(1, px // 14)), stroke_fill=(8, 8, 8, 255))
        x += f.getlength(ch) + spacing
    a = np.asarray(img).copy()
    if italic:
        # 斜切
        sh = 0.22
        nh, nw = a.shape[0], a.shape[1] + int(sh * a.shape[0])
        sh_i = np.zeros((nh, nw, 4), np.uint8)
        for r in range(nh):
            off = int((nh - r) * sh)
            sh_i[r, off:off + a.shape[1]] = a[r]
        a = sh_i
    _TXT[key] = a
    return a


def paste(dst, rgba, x, y, alpha=1.0):
    h, w = rgba.shape[:2]
    x, y = int(x), int(y)
    x0, y0 = max(0, x), max(0, y)
    x1, y1 = min(dst.shape[1], x + w), min(dst.shape[0], y + h)
    if x1 <= x0 or y1 <= y0:
        return
    sub = rgba[y0 - y:y1 - y, x0 - x:x1 - x]
    a = (sub[..., 3:4].astype(np.float32) / 255.0) * alpha
    if dst.shape[2] == 4:
        da = dst[y0:y1, x0:x1, 3:4].astype(np.float32) / 255.0
        oa = a + da * (1 - a)
        dst[y0:y1, x0:x1, :3] = ((sub[..., :3].astype(np.float32) * a +
                                  dst[y0:y1, x0:x1, :3].astype(np.float32) * da * (1 - a)) /
                                 np.maximum(oa, 1e-6)).astype(np.uint8)
        dst[y0:y1, x0:x1, 3:4] = (oa * 255).astype(np.uint8)
    else:
        dst[y0:y1, x0:x1] = (dst[y0:y1, x0:x1].astype(np.float32) * (1 - a) +
                             sub[..., :3].astype(np.float32) * a).astype(np.uint8)


def put_text(base, s, x, y, px, color, **kw):
    a = text_img(s, px, color, **kw)
    paste(base, a, x, y)
    return a.shape[1], a.shape[0]


def fit_cover(img, w, h):
    ih, iw = img.shape[:2]
    s = max(w / iw, h / ih)
    nw, nh = int(iw * s + 0.5), int(ih * s + 0.5)
    im = cv2.resize(img, (nw, nh), interpolation=cv2.INTER_AREA if s < 1 else cv2.INTER_LINEAR)
    x = (nw - w) // 2; y = (nh - h) // 2
    return im[y:y + h, x:x + w]


# ---------------------------------------------------------------- 章节块
def chapter_block(base, idx, name, en, num, sub, suben, appear=1.0):
    """左锚:x≈76,块顶 y≈216;appear 0..1 入场"""
    a = appear
    def al(v):
        return max(0.0, min(1.0, v * a))
    y = 216
    put_text(base, f"{idx:02d}", 76, y, 24, BRASS_HI, path=F_MONO, weight="bold" if False else None)
    w_idx = text_img(f"{idx:02d}", 24, BRASS_HI, path=F_MONO).shape[1]
    put_text(base, name, 76 + w_idx + 14, y - 3, 26, CAP_W, weight="Bold")
    put_text(base, en.upper(), 77, y + 34, 13, GRAY, path=F_MONO, spacing=3)
    if num:
        yy = y + 58
        big = text_img(num, 118, (222, 220, 216), weight="Thin", spacing=4)
        paste(base, big, 70, yy + (1 - a) * 14)
        yy += big.shape[0] + 6
    else:
        yy = y + 58 + 118 + 10
    if sub:
        w2, h2 = put_text(base, sub, 76, yy, 32, CAP_W, weight="Bold")
        put_text(base, suben, 77, yy + h2 + 8, 17, GRAY, italic=True)
    # 数字下划线(黄铜,时间系统)
    if num:
        lw = min(320, text_img(num, 118, CAP_W, weight="Thin").shape[1])
        cv2.rectangle(base, (76, yy - 14), (76 + int(lw * 0.9), yy - 12), BRASS, -1)


# ---------------------------------------------------------------- 双联卡
def render_card(img_key, chip, chip_en, index, cn, en, src, cname, crops=None):
    """526×354 RGBA"""
    W, H = 526, 354
    card = np.zeros((H, W, 4), np.uint8)
    card[..., :3] = CARD_BG
    card[..., 3] = 232
    cv2.rectangle(card, (0, 0), (W - 1, H - 1), CARD_EDGE, 1)
    # 标签芯片
    chip_w = 74
    cv2.rectangle(card, (10, 10), (10 + chip_w, 42), BRASS, 1)
    chip_a = text_img(chip, 19, BRASS_HI, weight="Bold")
    paste(card, chip_a, 10 + (chip_w - chip_a.shape[1]) // 2, 14)
    put_text(card, index, W - 12, 18, 12, GRAY, path=F_MONO, align_r=True) if False else None
    ia = text_img(index, 12, GRAY, path=F_MONO, spacing=2)
    paste(card, ia, W - 12 - ia.shape[1], 20)
    # 图区
    im = _load_asset(cname, img_key)
    if im is not None:
        l, t, r, b = (crops or (0, 0, 0, 0))
        hh, ww = im.shape[:2]
        im = im[int(hh * t):int(hh * (1 - b)), int(ww * l):int(ww * (1 - r))]
        tile = fit_cover(im, 506, 210)
        if chip_en == "ARCHIVE":
            g = tile.mean(axis=2, keepdims=True)
            tile = (tile * 0.25 + g * 0.75).astype(np.uint8)  # 历史卡黑白
            tile = (tile * 0.92 + 6).astype(np.uint8)
        card[46:256, 10:516, :3] = tile
        cv2.rectangle(card, (10, 46), (515, 255), (30, 30, 30), 1)
    # 文本
    y = 268
    cn_a = text_img(cn[:22], 26, CAP_W, weight="Bold")
    paste(card, cn_a, 14, y)
    y += cn_a.shape[0] - 2
    if en:
        en_a = text_img(en[:46], 14, GRAY, italic=True)
        paste(card, en_a, 15, y)
        y += en_a.shape[0] - 2
    if src:
        s_a = text_img(src[:60], 11, GRAY_D, path=F_MONO)
        paste(card, s_a, 14, H - s_a.shape[0] - 8)
    return card


_PICKS = {}


def resolve(cname, key):
    """@intent -> picks.json 里的实际素材号"""
    if not key or not key.startswith("@"):
        return key
    if cname not in _PICKS:
        p = os.path.join(ROOT, "cities", cname, "picks.json")
        _PICKS[cname] = json.load(open(p, encoding="utf-8")) if os.path.exists(p) else {}
    return _PICKS[cname].get(key[1:])


_ASSETS = {}


def _load_asset(cname, key):
    import json as _json
    if not key:
        return None
    key = resolve(cname, key)
    ck = (cname, key)
    if ck in _ASSETS:
        return _ASSETS[ck]
    p = os.path.join(ROOT, "cities", cname, "assets", "raw", f"{key}.jpg")
    if not os.path.exists(p):
        return None
    im = imread_u(p)
    if im is None:
        return None
    im = cv2.cvtColor(im, cv2.COLOR_BGR2RGB)
    _ASSETS[ck] = im
    return im


# ---------------------------------------------------------------- 字幕
def captions(base, cn, en, alpha=1.0):
    """底部双语,居中;cn 自动断行(≤30字)"""
    lines = _wrap_cn(cn, 30)
    ys = 872 if len(lines) == 1 else 852
    for i, ln in enumerate(lines):
        a = text_img(ln, 35, CAP_W, weight="Bold")
        x = (IW - a.shape[1]) // 2
        sh = text_img(ln, 35, (0, 0, 0), weight="Bold")
        paste(base, sh, x, ys + i * 50 + 2, alpha=0.6 * alpha)
        paste(base, a, x, ys + i * 50, alpha=alpha)
    if en:
        ea = text_img(en, 16, GRAY, italic=True)
        x = (IW - ea.shape[1]) // 2
        paste(base, ea, x, 1000, alpha=alpha)


def _wrap_cn(s, n):
    s = s.strip()
    out = []
    while len(s) > n:
        cut = n
        for p in ("；", ";", "，", ",", ":", ":", "、", " ", "。"):
            j = s.rfind(p, int(n * 0.55), n + 2)
            if j > 0:
                cut = j + 1
                break
        out.append(s[:cut])
        s = s[cut:]
    if s:
        out.append(s)
    return out


# ---------------------------------------------------------------- 时间轴
def timeline(base, frac, ticks):
    """ticks: [(frac, label)]  游标=影片进度"""
    x0, x1, y = 140, 1780, 58
    cv2.line(base, (x0, y), (x1, y), GRAY_D, 1)
    xf = x0 + (x1 - x0) * frac
    cv2.line(base, (x0, y), (int(xf), y), BRASS, 1)
    for tf, lab in ticks:
        tx = int(x0 + (x1 - x0) * tf)
        passed = tf <= frac + 1e-6
        col = BRASS if passed else GRAY_D
        cv2.circle(base, (tx, y), 3, col, -1)
        if lab:
            path = F_MONO if all(ord(c) < 128 for c in lab) else F_SANS
            a = text_img(lab, 13, col if passed else GRAY_D, path=path)
            paste(base, a, tx - a.shape[1] // 2, y + 10)
    cv2.circle(base, (int(xf), y), 5, BRASS_HI, -1)
    cv2.circle(base, (int(xf), y), 7, (0, 0, 0), 1)


# ---------------------------------------------------------------- 顶栏
def top_bar(base, series, credit):
    a = text_img(series, 17, CAP_W, weight="Bold")
    paste(base, a, 76, 26)
    b = text_img(credit, 11, GRAY_D, path=F_MONO, spacing=1)
    paste(base, b, 77, 52)
    # 顶部渐隐黑条,贴 #333334 气质
    grad = np.zeros((74, IW, 4), np.uint8)
    grad[..., :3] = 8
    grad[..., 3] = (np.linspace(150, 0, 74)[:, None] * np.ones((1, IW))).astype(np.uint8)
    paste(base, grad, 0, 0)


# ---------------------------------------------------------------- 覆盖层
def golden_ring(base, f, cx, cy, r, t, width=3, glow=14, sweep=2 * math.pi, phase=0.0, color=BRASS):
    """金环:多层模糊辉光 + 实心;随 t 呼吸/绘制"""
    pulse = 0.9 + 0.1 * math.sin(t * 1.4 + phase)
    rr = r * pulse
    lay = np.zeros((IH, IW, 3), np.float32)
    col = np.array(color, np.float32)
    def ct(v):
        return (float(v[0]), float(v[1]), float(v[2]))
    for wmul, amul, blur in ((5.0, 0.18, glow), (2.4, 0.35, 5), (1.0, 1.0, 0)):
        ccol = ct(col * amul)
        if sweep < 2 * math.pi:
            pts = [[int(cx + rr * math.cos(-s)), int(cy + rr * math.sin(-s))]
                   for s in np.linspace(0, sweep, 90)]
            cv2.polylines(lay, [np.array(pts, np.int32)], False, ccol,
                          max(1, int(width * wmul)), cv2.LINE_AA)
        else:
            cv2.ellipse(lay, (int(cx), int(cy)), (int(rr), int(rr * 0.86)), 0, 0, 360,
                        ccol, max(1, int(width * wmul)), cv2.LINE_AA)
        if blur:
            lay = cv2.GaussianBlur(lay, (0, 0), blur)
    base[:] = np.clip(base.astype(np.float32) + lay, 0, 255).astype(np.uint8)


def marker(base, f, x, y, label, en="", side=1, t=0.0):
    """金点 + 引线 + 标签芯片"""
    a = min(1.0, t * 2.2)
    cv2.circle(base, (int(x), int(y)), 4, BRASS_HI, -1)
    cv2.circle(base, (int(x), int(y)), 4, (0, 0, 0), 1)
    lx = x + 26 * side * a
    ly = y - 26 * a
    cv2.line(base, (int(x), int(y)), (int(lx), int(ly)), BRASS, 1, cv2.LINE_AA)
    la = text_img(label, 18, CAP_W, weight="Bold")
    ea = text_img(en, 11, GRAY, path=F_MONO) if en else None
    w = max(la.shape[1], ea.shape[1] if ea is not None else 0) + 20
    h = 44 if ea is not None else 34
    px = int(lx + (6 if side > 0 else -w - 6))
    py = int(ly - h - 4)
    py = max(8, min(IH - h - 8, py))
    px = max(8, min(IW - w - 8, px))
    chip = np.zeros((h, w, 4), np.uint8)
    chip[..., :3] = 12
    chip[..., 3] = 210
    cv2.rectangle(chip, (0, 0), (w - 1, h - 1), (60, 58, 52), 1)
    paste(chip, la, 10, 6)
    if ea is not None:
        paste(chip, ea, 10, 6 + la.shape[0] - 4)
    if a >= 0.98:
        paste(base, chip, px, py)


def route(base, f, pts, t, color=BRASS, width=2):
    """路线:随 t 画完;虚线黄金"""
    n = max(2, int(len(pts) * min(1.0, t)))
    pp = np.array(pts, np.int32)[:n]
    if len(pp) >= 2:
        cv2.polylines(base, [pp], False, color, width, cv2.LINE_AA)


def B_(rgb):
    return (int(rgb[2]), int(rgb[1]), int(rgb[0]))


def boundary(base, f, M, geojson, color=PURPLE, t=1.0, width=2):
    """行政边界(GeoJSON lonlat)画到当前帧"""
    total = 0
    segs = []
    for feat in geojson.get("features", []):
        g = feat.get("geometry") or {}
        polys = [g["coordinates"]] if g.get("type") == "Polygon" else g.get("coordinates", [])
        for poly in polys:
            for ring in poly[:1]:
                sp = [f.to_screen(lo, la) for lo, la in ring]
                segs.append(sp)
                total += len(sp)
    draw_n = int(total * min(1.0, t)) + 1
    c = 0
    for sp in segs:
        if c >= draw_n:
            break
        k = min(len(sp), draw_n - c)
        pts = np.array([[int(x), int(y)] for x, y in sp[:k]], np.int32)
        cv2.polylines(base, [pts], False, color, width, cv2.LINE_AA)
        c += k


# ---------------------------------------------------------------- 结尾页
def end_title(base, title, sub, en, sources, alpha=1.0):
    a = text_img(title, 118, (232, 228, 220), path=F_SERIF, weight="Light", spacing=26)
    x = (IW - a.shape[1]) // 2
    sh = text_img(title, 118, (0, 0, 0), path=F_SERIF, weight="Light", spacing=26)
    paste(base, sh, x, 380 + 3, alpha=0.5 * alpha)
    paste(base, a, x, 380, alpha=alpha)
    s1 = text_img(sub, 26, CAP_W, weight="Medium", spacing=14)
    paste(base, s1, (IW - s1.shape[1]) // 2, 560, alpha=alpha)
    s2 = text_img(en, 15, GRAY, path=F_MONO, spacing=6)
    paste(base, s2, (IW - s2.shape[1]) // 2, 620, alpha=alpha)
    y = 700
    for ln in sources:
        path = F_MONO if all(ord(c) < 128 for c in ln) else F_SANS
        sl = text_img(ln, 13, (110, 110, 106), path=path)
        paste(base, sl, (IW - sl.shape[1]) // 2, y, alpha=alpha)
        y += 26
