# -*- coding: utf-8 -*-
"""mapbase.py — 从 OSM 数据渲染"暗底白模"地图(合肥拆解版式 §3.6)
约定:所有图像数组一律 **RGB** 顺序;cv2 需要的 BGR 由 B() 反转。
暗版:黑底 + 白模 #b6b4b4 + 水 #273b49 + 路暗灰;亮版:米白白描。
输出静态 mosaic + lonlat->px 映射,供相机逐帧裁切。
"""
import json, os, math
import numpy as np
import cv2

try:
    ROOT
except NameError:
    pass
ROOT = os.environ.get("CITY_INTRO_ROOT", os.path.dirname(os.path.dirname(os.path.abspath(__file__))))

COL = dict(
    dark=dict(bg=(10, 13, 16), bld=(182, 180, 178), bld_j=(0.80, 1.10),
              water=(39, 59, 73), river=(47, 66, 84), road=(40, 44, 48), rail=(30, 33, 36)),
    light=dict(bg=(214, 210, 201), bld=(150, 148, 145), bld_j=(0.88, 1.06),
               water=(146, 160, 170), river=(138, 152, 163), road=(186, 183, 176), rail=(174, 171, 165)),
)



def fabric_rects(data_json_path, assets_dir, seed, px_per_m=None, dens_boost=1.0):
    """沿路网生成街区织理(米制,原点 = data bbox 左上角)。缓存 fabric_m.json。
    返回 list of 4x2 [[x,y],...] 米制矩形。供暗底地图与 3D 场景共享。"""
    import json as _json
    p_cache = os.path.join(assets_dir, "fabric_m.json")
    if os.path.exists(p_cache):
        try:
            return _json.load(open(p_cache, encoding="utf-8"))
        except Exception:
            try:
                os.remove(p_cache)
            except OSError:
                pass
    d = _json.load(open(data_json_path, encoding="utf-8"))
    bb = d["bbox"]
    lat0 = (bb[1] + bb[3]) / 2
    ML = 111320 * math.cos(math.radians(lat0))
    rng = np.random.default_rng(seed)

    def to_m(lon, lat):
        return (lon - bb[0]) * ML, (bb[3] - lat) * 110540

    W_m = (bb[2] - bb[0]) * ML
    H_m = (bb[3] - bb[1]) * 110540
    # 水掩膜(8 m/px)
    sc = 1.0 / 8.0
    wmask = np.zeros((int(H_m * sc) + 1, int(W_m * sc) + 1), np.uint8)
    pw = os.path.join(assets_dir, "osm_water.json")
    if os.path.exists(pw):
        wd = _json.load(open(pw, encoding="utf-8"))
        for e in wd.get("elements", []):
            g = e.get("geometry") or []
            t = e.get("tags", {})
            if len(g) < 3:
                continue
            pts = np.array([[to_m(q["lon"], q["lat"])[0] * sc, to_m(q["lon"], q["lat"])[1] * sc]
                             for q in g], np.float32)
            if t.get("natural") == "water" and (e.get("type") == "relation" or
                    (len(pts) > 2 and np.allclose(pts[0], pts[-1], atol=1.0))):
                cv2.fillPoly(wmask, [pts.astype(np.int32)], 255)
            elif t.get("waterway"):
                w = {"river": 60.0, "canal": 24.0, "stream": 10.0}.get(t.get("waterway"), 10.0)
                cv2.polylines(wmask, [pts.astype(np.int32)], False, 255,
                              max(2, int(w * sc * 2)))
    road_files = [os.path.join(assets_dir, "osm_roads.json"),
                  os.path.join(assets_dir, "osm_roads_all.json")]
    rd = {"elements": []}
    for rf in road_files:
        if os.path.exists(rf):
            d2 = _json.load(open(rf, encoding="utf-8"))
            rd["elements"].extend(d2.get("elements", []))
    if not rd["elements"]:
        return []
    rects = []
    for e in rd["elements"]:
        if e.get("tags", {}).get("railway") == "rail":
            continue
        g = e.get("geometry") or []
        if len(g) < 2:
            continue
        hw = e.get("tags", {}).get("highway", "")
        dens = (0.9 if hw in ("primary", "secondary") else 0.55) * dens_boost
        road = [to_m(q["lon"], q["lat"]) for q in g]
        for (x0, y0), (x1, y1) in zip(road, road[1:]):
            L = math.hypot(x1 - x0, y1 - y0)
            if L < 1:
                continue
            ux, uy = (x1 - x0) / L, (y1 - y0) / L
            s = 0.0
            while s < L:
                for side, row in ((1, 0), (-1, 0), (1, 1), (-1, 1)):
                    if rng.random() >= dens * (1.0 if row == 0 else 0.55):
                        continue
                    off = side * rng.uniform(10, 30) + row * side * rng.uniform(22, 44)
                    cx = x0 + ux * s - uy * off
                    cy = y0 + uy * s + ux * off
                    if not (0 <= cx < W_m and 0 <= cy < H_m):
                        continue
                    ix, iy = int(cx * sc), int(cy * sc)
                    if wmask[min(iy, wmask.shape[0] - 1), min(ix, wmask.shape[1] - 1)]:
                        continue
                    w = rng.uniform(9, 38)
                    h = rng.uniform(8, 26)
                    th = math.atan2(uy, ux) + rng.uniform(-0.22, 0.22)
                    ca, sa = math.cos(th), math.sin(th)
                    rects.append([[cx + ca * w/2 - sa * h/2, cy + sa * w/2 + ca * h/2],
                                  [cx - ca * w/2 - sa * h/2, cy - sa * w/2 + ca * h/2],
                                  [cx - ca * w/2 + sa * h/2, cy - sa * w/2 - ca * h/2],
                                  [cx + ca * w/2 + sa * h/2, cy + sa * w/2 - ca * h/2]])
                s += rng.uniform(11, 26)
    # --- 道路密度栅格:路网密处补成片街区(城市体量) ---
    cell = 130.0
    gw, gh = int(W_m / cell) + 2, int(H_m / cell) + 2
    grid = np.zeros((gh, gw), np.float32)
    for e in rd["elements"]:
        if e.get("tags", {}).get("railway") == "rail":
            continue
        g = e.get("geometry") or []
        pts = np.array([to_m(q["lon"], q["lat"]) for q in g], np.float32)
        for (x0, y0), (x1, y1) in zip(pts, pts[1:]):
            n = max(2, int(math.hypot(x1 - x0, y1 - y0) / 40))
            for k in range(n + 1):
                xx = min(max(x0 + (x1 - x0) * k / n, 0.0), W_m - 0.01)
                yy = min(max(y0 + (y1 - y0) * k / n, 0.0), H_m - 0.01)
                grid[int(yy / cell), int(xx / cell)] += 1.0
    grid = cv2.GaussianBlur(grid, (0, 0), 2.2)
    thr = max(1.2, float(np.percentile(grid[grid > 0], 62))) if (grid > 0).any() else 1e9
    occ = np.zeros((gh, gw), np.uint8)
    for r in rects:
        cx, cy = r[0][0], r[0][1]
        occ[int(cy / cell), int(cx / cell)] = 1
    for gy in range(gh):
        for gx in range(gw):
            if grid[gy, gx] < thr or occ[gy, gx]:
                continue
            cx, cy = (gx + rng.uniform(0.15, 0.85)) * cell, (gy + rng.uniform(0.15, 0.85)) * cell
            ix, iy = int(cx * sc), int(cy * sc)
            if wmask[min(iy, wmask.shape[0] - 1), min(ix, wmask.shape[1] - 1)]:
                continue
            for _ in range(rng.integers(2, 7)):
                w = rng.uniform(10, 42)
                h = rng.uniform(9, 30)
                th = rng.choice([0.0, math.pi / 2]) + rng.uniform(-0.2, 0.2)
                ox_ = cx + rng.uniform(-48, 48)
                oy_ = cy + rng.uniform(-48, 48)
                ca, sa = math.cos(th), math.sin(th)
                rects.append([[ox_ + ca * w/2 - sa * h/2, oy_ + sa * w/2 + ca * h/2],
                              [ox_ - ca * w/2 - sa * h/2, oy_ - sa * w/2 + ca * h/2],
                              [ox_ - ca * w/2 + sa * h/2, oy_ - sa * w/2 - ca * h/2],
                              [ox_ + ca * w/2 + sa * h/2, oy_ + sa * w/2 - ca * h/2]])
    _tmp = p_cache + f".tmp{os.getpid()}"
    try:
        with open(_tmp, "w") as _f:
            _json.dump(rects, _f)
        os.replace(_tmp, p_cache)
    except OSError:
        # 并发 worker 已写好缓存或目标被占用;直接用本进程结果
        try:
            os.remove(_tmp)
        except OSError:
            pass
    return rects


class Mosaic:
    def __init__(self, cname, variant="dark", size=(4800, 3300)):
        d = json.load(open(os.path.join(ROOT, "cities", cname, "data.json"), encoding="utf-8"))
        bb = d["bbox"]
        self.cname, self.variant = cname, variant
        self.W, self.H = size
        self.clat = (bb[1] + bb[3]) / 2
        self.mlon, self.mlat = bb[0], bb[3]
        self.px_per_m = self.W / ((bb[2] - bb[0]) * 111320 * math.cos(math.radians(self.clat)))
        c = COL[variant]
        self.img = np.empty((self.H, self.W, 3), np.uint8)
        self.img[:] = c["bg"]
        A = os.path.join(ROOT, "cities", cname, "assets")
        self._water(A, c)
        self._roads(A, c)
        polys = self._buildings(A, c)
        self.n_bld = len(polys)
        self.n_synth = 0
        if len(polys) < 900:      # 小城 OSM 建筑稀疏 -> 沿路网程序化补全(片尾注明)
            rects = fabric_rects(os.path.join(ROOT, "cities", cname, "data.json"), A,
                                 seed=abs(hash(cname)) % 2**31)
            fpolys = [np.array([[x * self.px_per_m, y * self.px_per_m] for x, y in r], np.int32)
                      for r in rects]
            if fpolys:
                fmask = np.zeros((self.H, self.W), np.uint8)
                cv2.fillPoly(fmask, fpolys, 255)
                base = np.array(c["bld"], np.float32) * 0.97
                self.img[fmask > 0] = np.clip(base, 0, 255).astype(np.uint8)
            self.n_synth = len(fpolys)
        self.mosaic = self.img

    def px(self, lon, lat):
        x = (lon - self.mlon) * 111320 * math.cos(math.radians(self.clat)) * self.px_per_m
        y = (self.mlat - lat) * 110540 * self.px_per_m
        return x, y

    def px_m(self, lon, lat, w_m):
        cx, cy = self.px(lon, lat)
        return cx, cy, w_m * self.px_per_m

    def _x(self, lon):
        return self.px(lon, 0.0)[0]

    def _y(self, lat):
        return self.px(0.0, lat)[1]

    # ---------- 图层
    def _water(self, A, c):
        p = os.path.join(A, "osm_water.json")
        if not os.path.exists(p):
            return
        d = json.load(open(p, encoding="utf-8"))
        pol, lin = [], []
        for e in d.get("elements", []):
            g = e.get("geometry") or []
            t = e.get("tags", {})
            if len(g) < 3:
                continue
            pts = np.array([[self._x(q["lon"]), self._y(q["lat"])] for q in g], np.float32)
            if t.get("natural") == "water":
                closed = e.get("type") == "relation" or (len(pts) > 2 and np.allclose(pts[0], pts[-1], atol=1.0))
                if closed:
                    pol.append(pts)
                else:
                    lin.append((pts, 9.0))
            elif t.get("waterway"):
                w = {"river": 120.0, "canal": 30.0, "stream": 8.0}.get(t.get("waterway"), 8.0)
                lin.append((pts, w))
        if pol:
            mask = np.zeros((self.H, self.W), np.uint8)
            cv2.fillPoly(mask, [q.astype(np.int32) for q in pol], 255)
            self.img[mask > 0] = c["water"]
        for pts, w in lin:
            cv2.polylines(self.img, [pts.astype(np.int32)], False, c["river"],
                          max(1, int(w * self.px_per_m)), cv2.LINE_AA)

    def _roads(self, A, c):
        p = os.path.join(A, "osm_roads.json")
        if not os.path.exists(p):
            return
        d = json.load(open(p, encoding="utf-8"))
        for e in d.get("elements", []):
            g = e.get("geometry") or []
            if len(g) < 2:
                continue
            rail = e.get("tags", {}).get("railway") == "rail"
            col = c["rail"] if rail else c["road"]
            w = (3.0 if rail else 5.5) * self.px_per_m
            pts = np.array([[self._x(q["lon"]), self._y(q["lat"])] for q in g], np.int32)
            cv2.polylines(self.img, [pts], False, col, max(1, int(w)), cv2.LINE_AA)

    def _buildings(self, A, c):
        p = os.path.join(A, "osm_buildings.json")
        if not os.path.exists(p):
            print("WARN no buildings json", p)
            return []
        d = json.load(open(p, encoding="utf-8"))
        rng = np.random.default_rng(7)
        polys, area = [], []
        for e in d.get("elements", []):
            g = e.get("geometry") or []
            if len(g) < 4:
                continue
            pts = np.array([[self._x(q["lon"]), self._y(q["lat"])] for q in g], np.float32)
            a = cv2.contourArea(pts)
            if a < 0.5:
                continue
            polys.append(pts.astype(np.int32))
            area.append(a)
        if polys:
            mask = np.zeros((self.H, self.W), np.uint8)
            cv2.fillPoly(mask, polys, 255)
            base = np.array(c["bld"], np.float32)
            self.img[mask > 0] = base.astype(np.uint8)
            gs = 64
            for gy in range(0, self.H, gs):
                for gx in range(0, self.W, gs):
                    sub = mask[gy:gy + gs, gx:gx + gs]
                    if sub.any():
                        f = rng.uniform(*c["bld_j"])
                        self.img[gy:gy + gs, gx:gx + gs][sub > 0] = np.clip(base * f, 0, 255).astype(np.uint8)
        return polys


_MOSAICS = {}


def get_mosaic(cname, variant="dark"):
    key = (cname, variant)
    if key not in _MOSAICS:
        _MOSAICS[key] = Mosaic(cname, variant)
    return _MOSAICS[key]
