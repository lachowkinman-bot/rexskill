# -*- coding: utf-8 -*-
"""make_covers.py — 三城封面页(1920×1080)
系列同版式:夜光城底(合成) + 经纬网 + 金环 + 极细宋体城名 + 定位语 + 关键数字条
输出: cities/<城>/cover.png 与 根目录 封面-<城>.png
"""
import os, sys, json, math
import numpy as np
import cv2

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
import layout
import render as R
from layout import IW, IH, BRASS, BRASS_HI, CAP_W, GRAY

try:
    ROOT
except NameError:
    pass
ROOT = os.environ.get("CITY_INTRO_ROOT", os.path.dirname(os.path.dirname(os.path.abspath(__file__))))

COVERS = {
    "nanping": dict(
        name="福建南平", tag="八 闽 上 游 · 双 溪 合 流",
        en="NANPING · WHERE THE RIVERS MEET",
        cam=(118.185, 26.628, 15000),
        stats=[("196", "建县元年"), ("78.9%", "森林覆盖率"), ("267万", "常住人口")],
    ),
    "jiujiang": dict(
        name="江西九江", tag="三 江 之 口 · 七 省 通 衢",
        en="JIUJIANG · RIVER, LAKE AND MOUNTAIN",
        cam=(116.01, 29.715, 17000),
        stats=[("前201", "柴桑建县"), ("1474m", "庐山汉阳峰"), ("460万", "常住人口")],
    ),
    "shenzhen": dict(
        name="广东深圳", tag="先 锋 之 城 · 向 海 而 生",
        en="SHENZHEN · BORN TOWARD THE SEA",
        cam=(114.015, 22.548, 19000),
        stats=[("1980", "经济特区"), ("32.5岁", "平均年龄"), ("1749万", "常住人口")],
    ),
}


def night_backdrop(cname, bb, cam):
    src = R._night_base(cname, bb, width=4600)
    lon, lat, w_m = cam
    M = None
    import mapbase as _mb
    M = _mb.get_mosaic(cname, "dark")
    cx, cy = M.px(lon, lat)
    s = src.shape[1] / M.W
    cx, cy = cx * s, cy * s
    win_w = w_m * M.px_per_m * s
    zoom = src.shape[1] / win_w
    sc = IW / win_w
    tx = IW / 2 - cx * sc
    ty = IH / 2 - cy * sc
    # 裁切窗钳在源图内,避免边缘复制拉伸
    ty = min(max(ty, (IH - src.shape[0] * sc) if src.shape[0] * sc > IH else 0.0),
             0.0 if src.shape[0] * sc > IH else IH - src.shape[0] * sc)         if src.shape[0] * sc < IH else min(max(ty, IH - src.shape[0] * sc), 0.0)
    if src.shape[0] * sc > IH:
        ty = min(max(ty, IH - src.shape[0] * sc), 0.0)
    else:
        ty = (IH - src.shape[0] * sc) / 2
    if src.shape[1] * sc > IW:
        tx = min(max(tx, IW - src.shape[1] * sc), 0.0)
    else:
        tx = (IW - src.shape[1] * sc) / 2
    Amat = np.array([[sc, 0, tx], [0, sc, ty]], np.float32)
    out = cv2.warpAffine(src, Amat, (IW, IH), flags=cv2.INTER_CUBIC,
                         borderMode=cv2.BORDER_REPLICATE)
    return R.grade(out, desat=0.05, dark=1.0)


def cover(cname):
    cfg = globals().get("cover_cfg") or cfg_for(cname)
    data = json.load(open(os.path.join(ROOT, "cities", cname, "data.json"), encoding="utf-8"))
    base = night_backdrop(cname, data["bbox"], cfg["cam"])
    # 暗化衬字
    veil = np.zeros((IH, IW, 3), np.float32)
    veil[:] = (6, 7, 9)
    yy, xx = np.mgrid[0:IH, 0:IW].astype(np.float32)
    r = np.hypot((xx - IW / 2) / (IW * 0.75), (yy - IH * 0.44) / (IH * 0.72))
    a = np.clip(0.62 - 0.5 * np.clip(1.25 - r, 0, 1) ** 1.4, 0.18, 0.62)[..., None]
    base = np.clip(base.astype(np.float32) * (1 - a) + veil * a, 0, 255).astype(np.uint8)

    cx, cy = IW // 2, 430
    # 金环(衬在题字后,双重)
    layout.golden_ring(base, None, cx, cy - 20, 300, 0.0, width=2, glow=22, sweep=2 * math.pi)
    layout.golden_ring(base, None, cx, cy - 20, 218, 0.0, width=1, glow=10, sweep=2 * math.pi, color=(120, 104, 70))
    # 系列标(左上)
    layout.top_bar(base, "城市介绍系列 · 白模复现",
                   "CITY INTRO SERIES · CODE-RENDERED WHITE MODEL")
    # 定位语
    t0 = layout.text_img(cfg["tag"], 30, BRASS_HI, weight="Medium", spacing=10)
    layout.paste(base, t0, cx - t0.shape[1] // 2, cy - 250)
    # 城名(极细宋体,超大)
    t1 = layout.text_img(cfg["name"], 190, (235, 231, 222), path=layout.F_SERIF,
                         weight="Light", spacing=30)
    sh = layout.text_img(cfg["name"], 190, (0, 0, 0), path=layout.F_SERIF,
                         weight="Light", spacing=30)
    layout.paste(base, sh, cx - t1.shape[1] // 2, cy - 150 + 4, alpha=0.55)
    layout.paste(base, t1, cx - t1.shape[1] // 2, cy - 150)
    # 英文
    t2 = layout.text_img(cfg["en"], 17, (176, 172, 162), path=layout.F_MONO, spacing=6)
    layout.paste(base, t2, cx - t2.shape[1] // 2, cy + 130)
    # 分隔细线
    lw = 420
    cv2.line(base, (cx - lw // 2, cy + 185), (cx + lw // 2, cy + 185), BRASS, 1, cv2.LINE_AA)
    # 关键数字条
    n = len(cfg["stats"])
    gap = 340
    x0 = cx - gap * (n - 1) / 2
    for i, (num, lab) in enumerate(cfg["stats"]):
        x = x0 + i * gap
        na = layout.text_img(num, 52, BRASS_HI, weight="Light", spacing=2)
        la = layout.text_img(lab, 17, GRAY, spacing=2)
        layout.paste(base, na, x - na.shape[1] // 2, cy + 225)
        layout.paste(base, la, x - la.shape[1] // 2, cy + 305)
        if i < n - 1:
            cv2.circle(base, (int(x + gap / 2), cy + 248), 2, (90, 84, 70), -1, cv2.LINE_AA)
    # 底部时长/章数小字
    meta = json.load(open(os.path.join(ROOT, "cities", cname, "data.json"), encoding="utf-8"))
    total = sum(c["dur"] for c in meta["chapters"])
    mm, ss = divmod(int(round(total - 0.8 * 2 - 1.6 * max(0, len(meta["chapters"]) - 2)
                                    + (len(meta["chapters"]) - 1) * 26 / 30.0)), 60)
    t3 = layout.text_img(f"{meta['name']} · {len(meta['chapters'])} 章 · {mm}:{ss:02d}",
                         15, (110, 110, 106), spacing=3)
    layout.paste(base, t3, cx - t3.shape[1] // 2, IH - 64)
    # 颗粒
    rng = np.random.default_rng(11)
    g = rng.normal(0, 2.4, (IH // 2, IW // 2, 1)).astype(np.float32)
    g = cv2.resize(g, (IW, IH), interpolation=cv2.INTER_NEAREST)[..., None]
    base = np.clip(base.astype(np.float32) + g, 0, 255).astype(np.uint8)
    return base


def cfg_for(cname):
    """COVERS 有覆盖用覆盖;否则从 data.json 推导(可移植默认)"""
    data = json.load(open(os.path.join(ROOT, "cities", cname, "data.json"), encoding="utf-8"))
    bb = data["bbox"]
    clon, clat = (bb[0] + bb[2]) / 2, (bb[1] + bb[3]) / 2
    end = next((c for c in data["chapters"] if c.get("end")), {})
    tag = (end.get("end", {}).get("sub") or "").replace("  ", " ").strip()
    en = (end.get("end", {}).get("en") or data["name"].upper()).strip()
    # 数字条:开场数字 + 含 万/% 的章节数字 + 末组,凑不齐用章名
    picks = []
    chs = [c for c in data["chapters"] if c.get("num")]
    if chs:
        picks.append((chs[0]["num"], chs[0]["sub"]))
        mid = [c for c in chs[1:-1] if any(t in c["num"] for t in ("万", "%", "m", "岁"))]
        if mid:
            picks.append((mid[0]["num"], mid[0]["sub"]))
        if len(chs) > 1:
            picks.append((chs[-1]["num"], chs[-1]["sub"]))
    picks = (picks + [("—", "TODO")] * 3)[:3]
    cfg = dict(name=data["name"], tag=tag or data.get("series", ""), en=en,
               cam=(clon, clat, 16000), stats=picks)
    cfg.update(COVERS.get(cname, {}))
    return cfg


if __name__ == "__main__":
    which = sys.argv[1] if len(sys.argv) > 1 else "all"
    if which == "all":
        import glob as _g
        names = [os.path.basename(os.path.dirname(p))
                 for p in _g.glob(os.path.join(ROOT, "cities", "*", "data.json"))]
    else:
        names = [which]
    for cname in names:
        globals()["cover_cfg"] = cfg_for(cname)
        img = cover(cname)
        ok, buf = cv2.imencode(".png", cv2.cvtColor(img, cv2.COLOR_RGB2BGR))
        buf.tofile(os.path.join(ROOT, "cities", cname, "cover.png"))
        ok2, buf2 = cv2.imencode(".png", cv2.cvtColor(img, cv2.COLOR_RGB2BGR))
        nm = globals()["cover_cfg"]["name"]
        buf2.tofile(os.path.join(ROOT, f"封面-{nm}.png"))
        print(f"[{cname}] cover -> cities/{cname}/cover.png + 封面-{nm}.png")
