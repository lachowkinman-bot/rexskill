# -*- coding: utf-8 -*-
"""model3d.py — "3D 白模"章:建筑轮廓挤出 + 画家算法透视,平涂光影
输入 OSM 建筑(米制局部坐标);相机 = 目标点 + dist/height/yaw。
地面暗色、江面青蓝带高光、体块白灰、可选朱红/金色高亮块与视线。
"""
import json, os, math
import numpy as np
import cv2

try:
    ROOT
except NameError:
    pass
ROOT = os.environ.get("CITY_INTRO_ROOT", os.path.dirname(os.path.dirname(os.path.abspath(__file__))))
IW, IH = 1920, 1080


class Scene:
    def __init__(self, cname, bb):
        self.cname = cname
        A = os.path.join(ROOT, "cities", cname, "assets")
        self.lon0 = (bb[0] + bb[2]) / 2
        self.lat0 = (bb[1] + bb[3]) / 2
        self.ML = 111320 * math.cos(math.radians(self.lat0))
        self.blgs = []      # (pts Nx2 meters, height)
        p = os.path.join(A, "osm_buildings.json")
        if os.path.exists(p):
            d = json.load(open(p, encoding="utf-8"))
            for e in d.get("elements", []):
                g = e.get("geometry") or []
                if len(g) < 4:
                    continue
                pts = np.array([[(q["lon"] - self.lon0) * self.ML,
                                 (self.lat0 - q["lat"]) * 110540] for q in g], np.float32)
                a0 = abs(cv2.contourArea(pts))
                if a0 < 30 or a0 > 12000:      # 过滤山体误标/巨型面
                    continue
                h = self._height(pts, e.get("tags", {}))
                self.blgs.append((pts, h))
        self.waters = []    # 面状水
        p = os.path.join(A, "osm_water.json")
        if os.path.exists(p):
            d = json.load(open(p, encoding="utf-8"))
            for e in d.get("elements", []):
                g = e.get("geometry") or []
                t = e.get("tags", {})
                if len(g) < 3:
                    continue
                pts = np.array([[(q["lon"] - self.lon0) * self.ML,
                                 (self.lat0 - q["lat"]) * 110540] for q in g], np.float32)
                near = (np.abs(pts).max() < 5200)
                if t.get("natural") == "water":
                    if near:
                        self.waters.append(pts)
                elif t.get("waterway"):
                    w = {"river": 40.0, "canal": 20.0, "stream": 8.0}.get(t.get("waterway"), 8.0)
                    if near:
                        self.waters.append(_thicken(pts, w))
        # 程序化织理(与暗底地图共享同一份米制矩形)
        try:
            import mapbase as _mb
            self.fabric = _mb.fabric_rects(
                os.path.join(ROOT, "cities", cname, "data.json"), A,
                seed=abs(hash(cname)) % 2**31)
        except Exception:
            self.fabric = []
        # 场景原点 = bb 中心;fabric 原点 = data bbox 左上
        d = json.load(open(os.path.join(ROOT, "cities", cname, "data.json"), encoding="utf-8"))
        bb0 = d["bbox"]
        self.ML0 = 111320 * math.cos(math.radians((bb0[1] + bb0[3]) / 2))
        self.ox = (self.lon0 - bb0[0]) * self.ML0
        self.oy = (bb0[3] - self.lat0) * 110540
        self.roads = []
        p = os.path.join(A, "osm_roads.json")
        if os.path.exists(p):
            d = json.load(open(p, encoding="utf-8"))
            for e in d.get("elements", []):
                g = e.get("geometry") or []
                if len(g) < 2:
                    continue
                pts = np.array([[(q["lon"] - self.lon0) * self.ML,
                                 (self.lat0 - q["lat"]) * 110540] for q in g], np.float32)
                if np.abs(pts).max() < 5200:
                    self.roads.append(pts)

    def _height(self, pts, tags):
        if tags.get("height"):
            try:
                return float(str(tags["height"]).replace("m", ""))
            except ValueError:
                pass
        if tags.get("building:levels"):
            try:
                return float(tags["building:levels"]) * 3.2
            except ValueError:
                pass
        a = abs(cv2.contourArea(pts))
        # 大底面 -> 更高(城市感的"高低错落"),少量超高层
        h = 7 + math.sqrt(max(a, 1)) * 0.16
        if a > 2000:
            h *= 1.7
        return min(h, 90)

    def _flat_cache(self, radius):
        if getattr(self, "_fc_rad", None) == radius:
            return self._fc
        ab = self.all_buildings(radius)
        offs = []
        pts_all = []
        pos = 0
        for bi, (pts, h) in enumerate(ab):
            n = len(pts)
            pts_all.append(np.concatenate([pts, np.zeros((n, 1))], 1))
            offs.append((pos, pos + n, bi, h))
            pos += n
        self._fc = (ab, offs, np.concatenate(pts_all, 0).astype(np.float32) if pts_all
                    else np.zeros((0, 3), np.float32))
        self._fc_rad = radius
        return self._fc

    def all_buildings(self, radius=None):
        """真实 + 织理,统一为 (pts, h);radius 过滤场景范围"""
        out = list(self.blgs)
        rng = np.random.default_rng(11)
        rad = radius if radius is not None else 4200.0
        for r in self.fabric:
            fx = r[0][0] - self.ox
            fy = r[0][1] - self.oy
            if fx * fx + fy * fy > rad * rad:
                continue
            pts = np.array([[p[0] - self.ox, p[1] - self.oy] for p in r], np.float32)
            if abs(cv2.contourArea(pts)) < 25:
                continue
            a = abs(cv2.contourArea(pts))
            h = 6 + math.sqrt(a) * 0.14
            if a > 220:
                h *= 1.5
            out.append((pts, min(h, 60)))
        return out

    # ------------------------------------------------ 相机与投影
    def project(self, pts, cam):
        """cam = (tx,ty,dist,height,yaw,pitch) 米制。返回屏幕坐标 + 深度"""
        tx, ty, dist, height, yaw, pitch = cam
        cx = tx - math.cos(yaw) * dist
        cy = ty - math.sin(yaw) * dist
        cz = height
        f = (IW / 2) / math.tan(math.radians(31.0))
        dx = pts[..., 0] - cx
        dy = pts[..., 1] - cy
        dz = (pts[..., 2] if pts.shape[-1] == 3 else np.zeros(pts.shape[0])) - height
        cp, sp = math.cos(pitch), math.sin(pitch)
        cy_, sy_ = math.cos(yaw), math.sin(yaw)
        fwd = (dx * cy_ + dy * sy_) * cp - dz * sp
        up = (dx * cy_ + dy * sy_) * sp + dz * cp
        right = dx * sy_ - dy * cy_
        ok = fwd > 2.0
        x = IW / 2 + f * right / np.where(ok, fwd, 1)
        y = IH / 2 - f * up / np.where(ok, fwd, 1)
        return np.stack([x, y], -1), fwd, ok

    def cam_at(self, tx, ty, dist, height, yaw_deg, pitch_deg):
        return (tx, ty, dist, height, math.radians(yaw_deg), math.radians(pitch_deg))


def _thicken(pts, w):
    """线 -> 挤宽多边形"""
    if len(pts) < 2:
        return pts
    out = []
    for i in range(len(pts) - 1):
        x0, y0 = pts[i]; x1, y1 = pts[i + 1]
        L = math.hypot(x1 - x0, y1 - y0) or 1
        ux, uy = (x1 - x0) / L, (y1 - y0) / L
        out.append([x0 - uy * w / 2, y0 + ux * w / 2])
        out.append([x1 - uy * w / 2, y1 + ux * w / 2])
        out.append([x1 + uy * w / 2, y1 - ux * w / 2])
        out.append([x0 + uy * w / 2, y0 - ux * w / 2])
    return np.array(out, np.float32)


GROUND = (16, 19, 23)
WATER_C = (48, 62, 78)
BLD_TOP = (185, 183, 180)
BLD_SIDE = (128, 126, 124)
BLD_SIDE2 = (96, 94, 92)


def render(scene, cam, t=0.0, accents=None, highlight=None, glow_pts=None):
    """渲染一帧 1920×1080 RGB。accents: [(pts_idx, color)] 朱红块;highlight: 金色高亮块集合"""
    img = np.empty((IH, IW, 3), np.uint8)
    img[:] = GROUND
    # 地面网格(极淡)
    for gx in range(0, 10000, 500):
        p1, d1, o1 = scene.project(np.array([[gx, -4000, 0], [gx, 4000, 0]], np.float32), cam)
        p2, d2, o2 = scene.project(np.array([[-4000, gx, 0], [4000, gx, 0]], np.float32), cam)
        if o1.all() and o2.all():
            cv2.line(img, tuple(p1[0].astype(int)), tuple(p1[1].astype(int)), (21, 24, 28), 1, cv2.LINE_AA)
            cv2.line(img, tuple(p2[0].astype(int)), tuple(p2[1].astype(int)), (21, 24, 28), 1, cv2.LINE_AA)
    # 水(地面层)
    for w in scene.waters:
        wp = np.concatenate([w, np.zeros((len(w), 1))], 1).astype(np.float32)
        sp, fwd, ok = scene.project(wp, cam)
        if ok.sum() >= 3:
            poly = sp[ok].astype(np.int32)
            cv2.fillPoly(img, [poly], WATER_C)
            cv2.polylines(img, [poly], True, (58, 74, 92), 1, cv2.LINE_AA)
    # 路(地面层)
    for r in scene.roads:
        rp = np.concatenate([r, np.zeros((len(r), 1))], 1).astype(np.float32)
        sp, fwd, ok = scene.project(rp, cam)
        pts = sp[ok].astype(np.int32)
        if len(pts) >= 2:
            cv2.polylines(img, [pts], False, (30, 33, 37), 2, cv2.LINE_AA)
    # 建筑:深度排序
    radius = max(5200.0, float(cam[2]) * 2.0)
    allb, offs, flat = scene._flat_cache(radius)
    sp0, fwd0, ok0 = scene.project(flat, cam)
    # 每栋楼高度不同:一次性按高度向量投影屋顶
    heights = np.array([h for (_, _, _, h) in offs], np.float32)
    flat_top = flat.copy()
    st = 0
    for (a, b, bi, h) in offs:
        flat_top[a:b, 2] = h
    sp1, fwd1, ok1 = scene.project(flat_top, cam)
    faces = []
    for (a, b, bi, h) in offs:
        o0 = ok0[a:b]
        if o0.sum() < 3:
            continue
        pts = flat[a:b]
        depth = float(np.hypot(pts[:, 0].mean() - cam[0], pts[:, 1].mean() - cam[1]))
        if depth > 5200:
            continue
        faces.append((depth, bi, sp0[a:b], sp1[a:b], o0 & ok1[a:b], h))
    faces.sort(key=lambda q: -q[0])
    # 光照方向(东南光)
    sunx, suny = 0.55, 0.5
    for depth, bi, sp0, sp1, ok, h in faces:
        pts, _h = allb[bi]
        col_top, col_s1, col_s2 = BLD_TOP, BLD_SIDE, BLD_SIDE2
        if highlight and bi in highlight:
            col_top, col_s1, col_s2 = (200, 170, 110), (150, 124, 78), (120, 98, 60)
        # 屏幕包围盒极小的远景块:只画屋顶矩形(省掉逐面填充)
        okx = sp1[ok]
        if len(okx) >= 3:
            bw = okx[:, 0].max() - okx[:, 0].min()
            bh = okx[:, 1].max() - okx[:, 1].min()
            if bw < 3.5 and bh < 3.5:
                cv2.fillPoly(img, [okx.astype(np.int32)], col_top)
                continue
        for i in range(len(pts)):
            j = (i + 1) % len(pts)
            if not (ok[i] and ok[j]):
                continue
            # 侧面:两条边为前后
            sx0, sy0 = sp0[i]; sx1, sy1 = sp0[j]
            tx0, ty0 = sp1[i]; tx1, ty1 = sp1[j]
            quad = np.array([[sx0, sy0], [sx1, sy1], [tx1, ty1], [tx0, ty0]], np.int32)
            ex, ey = pts[j][0] - pts[i][0], pts[j][1] - pts[i][1]
            L = math.hypot(ex, ey) or 1
            nl = (ex / L * sunx + ey / L * suny)
            c = col_s1 if nl > 0 else col_s2
            cv2.fillPoly(img, [quad], c)
        poly = sp1[ok].astype(np.int32)
        if len(poly) >= 3:
            cv2.fillPoly(img, [poly], col_top)
            cv2.polylines(img, [poly], True, tuple(int(q * 0.82) for q in col_top), 1, cv2.LINE_AA)
    # 高亮块(朱红战争/青绿产业)盖在白模上,半透明
    if accents:
        lay = np.zeros_like(img, np.float32)
        m = np.zeros((IH, IW), np.uint8)
        for bi, col in accents:
            pts, h = allb[bi]
            n = len(pts)
            p3 = np.concatenate([pts, np.zeros((n, 1))], 1).astype(np.float32)
            sp1, _, ok1 = scene.project(p3 + [0, 0, h], cam)
            poly = sp1[ok1].astype(np.int32)
            if len(poly) >= 3:
                cv2.fillPoly(lay, [poly], np.array(col, np.float32))
                cv2.fillPoly(m, [poly], 255)
        a = (cv2.GaussianBlur(m, (0, 0), 2.0)[..., None] / 255.0 * 0.62)
        img = np.clip(img.astype(np.float32) * (1 - a) + lay * a, 0, 255).astype(np.uint8)
    # 视线(从一点射出的金/青线)
    if glow_pts:
        for (x, y, col) in glow_pts:
            p3 = np.array([[x, y, 0.5]], np.float32)
            sp, _, ok = scene.project(p3, cam)
            if ok[0]:
                cv2.circle(img, tuple(sp[0].astype(int)), 5, col, -1, cv2.LINE_AA)
    return img


def bgr(rgb):
    return (int(rgb[2]), int(rgb[1]), int(rgb[0]))
