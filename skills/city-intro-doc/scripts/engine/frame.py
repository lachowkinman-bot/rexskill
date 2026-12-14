# -*- coding: utf-8 -*-
"""frame.py — 相机:从 mosaic 逐帧裁切出 1920×1080,并给出 lonlat->屏幕映射
相机状态 = (lon, lat, w_m) 中心 + 视野宽度米;fov 固定 16:9。
缓动 = smoothstep;warpAffine 亚像素,保证"每章都有运镜"。
"""
import numpy as np
import cv2

IW, IH = 1920, 1080


def smooth(t):
    t = max(0.0, min(1.0, t))
    return t * t * (3 - 2 * t)


class Cam:
    def __init__(self, a, b=None, ease=smooth, drift=(0.0, 0.0)):
        self.a, self.b = a, (b or a)          # [lon,lat,w_m]
        self.ease = ease
        self.drift = drift                     # 额外平移(米,随 t)

    def at(self, t):
        e = self.ease(t)
        lon = self.a[0] + (self.b[0] - self.a[0]) * e
        lat = self.a[1] + (self.b[1] - self.a[1]) * e
        w = self.a[2] + (self.b[2] - self.a[2]) * e
        return lon, lat, w


class Frame:
    """给定 mosaic + cam(t) 输出 1080p RGB 帧;overlays 用 to_screen"""

    def __init__(self, mosaic):
        self.M = mosaic

    def render(self, cam, t, grain=2.4, vig=0.9):
        lon, lat, w = cam.at(t)
        return self.render_at(lon, lat, w, grain, vig, tdur=None)

    def render_at(self, lon, lat, w, grain=2.4, vig=0.9, t=None, tdur=None):
        M = self.M
        cx, cy, mw = M.px_m(lon, lat, w)
        mh = mw * IH / IW
        # 视野钳制在 mosaic 有效区内:数据层 cam 常指向 bbox 外景点,
        # 若直接越界,REPLICATE 会把边缘像素复制成横向条纹(历史横纹 bug)。
        # 钳制到最近有效区 + CONSTANT 兜底,保证越界章显示真实地图内容。
        if mw >= M.W:
            cx = M.W / 2
        else:
            cx = min(max(cx, mw / 2), M.W - mw / 2)
        if mh >= M.H:
            cy = M.H / 2
        else:
            cy = min(max(cy, mh / 2), M.H - mh / 2)
        # 仿射:mosaic -> 1080p
        s = IW / mw
        Amat = np.array([[s, 0, IW / 2 - s * cx], [0, s, IH / 2 - s * cy]], np.float32)
        border = (10, 13, 16) if M.variant == "dark" else (214, 210, 201)
        img = cv2.warpAffine(M.mosaic, Amat, (IW, IH), flags=cv2.INTER_LINEAR,
                             borderMode=cv2.BORDER_CONSTANT, borderValue=border)
        if grain > 0:
            rng = np.random.default_rng(int((t or 0) * 1e3) % 2147483647)
            noise = rng.normal(0, grain, (IH // 2, IW // 2, 1)).astype(np.float32)
            noise = cv2.resize(noise, (IW, IH), interpolation=cv2.INTER_NEAREST)[..., None]
            img = np.clip(img.astype(np.float32) + noise, 0, 255).astype(np.uint8)
        if vig is not None and vig < 1.0:
            yy, xx = np.mgrid[0:IH, 0:IW].astype(np.float32)
            r = np.hypot((xx - IW / 2) / (IW * 0.62), (yy - IH / 2) / (IH * 0.62))
            v = 1.0 - np.clip(r - 0.5, 0, 1) ** 1.6 * 0.28
            img = np.clip(img.astype(np.float32) * v[..., None], 0, 255).astype(np.uint8)
        self._last_A = Amat
        self._last_lonlat = (lon, lat, w)
        return img

    def to_screen(self, lon, lat):
        """lonlat -> 当前帧屏幕坐标(基于最近一次 render_at 的仿射)"""
        M = self.M
        x, y = M.px(lon, lat)
        A = self._last_A
        return float(A[0, 0] * x + A[0, 2]), float(A[1, 1] * y + A[1, 2])


def meters_to_px(w_m, mosaic):
    return w_m * mosaic.px_per_m
