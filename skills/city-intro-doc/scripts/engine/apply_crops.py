# -*- coding: utf-8 -*-
"""apply_crops.py — 按挑片agent交付的 crops.json 物理裁剪原图(水印处理)
用法: python engine/apply_crops.py <slug>
原图备份为 <p>_orig.jpg;crops 应用后更新 thumbs;meta.json 记录 cropped 说明。
"""
import json, os, sys

import cv2
import numpy as np

ROOT = os.environ.get("CITY_INTRO_ROOT", os.path.dirname(os.path.dirname(os.path.abspath(__file__))))


def imread_u(p):
    d = np.fromfile(p, dtype=np.uint8)
    return cv2.imdecode(d, cv2.IMREAD_COLOR)


def imwrite_u(p, im):
    ok, buf = cv2.imencode(".jpg", im, [cv2.IMWRITE_JPEG_QUALITY, 92])
    if ok:
        buf.tofile(p)
    return ok


def main():
    slug = sys.argv[1]
    base = os.path.join(ROOT, "cities", slug, "assets", "raw")
    cp = os.path.join(ROOT, "cities", slug, "crops.json")
    if not os.path.exists(cp):
        print("no crops.json"); return
    crops = json.load(open(cp, encoding="utf-8"))
    meta_p = os.path.join(base, "meta.json")
    meta = json.load(open(meta_p, encoding="utf-8")) if os.path.exists(meta_p) else {}
    for key, box in crops.items():
        p = os.path.join(base, f"{key}.jpg")
        if not os.path.exists(p):
            print(f"miss {key}"); continue
        orig = p.replace(".jpg", "_orig.jpg")
        if not os.path.exists(orig):
            os.replace(p, orig)
        im = imread_u(orig)
        if im is None:
            print(f"read fail {orig}"); continue
        h, w = im.shape[:2]
        l, t, r, b = [max(0, min(1, float(x))) for x in box]
        im2 = im[int(t * h):int(b * h), int(l * w):int(r * w)]
        imwrite_u(p, im2)
        th = os.path.join(base, "thumbs", f"{key}.jpg")
        im3 = cv2.resize(im2, (320, max(1, int(320 * im2.shape[0] / im2.shape[1]))))
        imwrite_u(th, im3)
        if key in meta:
            meta[key]["cropped"] = f"watermark crop keep [{l},{t},{r},{b}]"
        print(f"cropped {key}: {w}x{h} -> {im2.shape[1]}x{im2.shape[0]}")
    json.dump(meta, open(meta_p, "w", encoding="utf-8"), ensure_ascii=False, indent=1)
    print("done")


if __name__ == "__main__":
    main()
