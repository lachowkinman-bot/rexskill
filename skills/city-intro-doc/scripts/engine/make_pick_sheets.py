# -*- coding: utf-8 -*-
"""make_pick_sheets.py — 挑片辅助:把 raw 照片拼成 4x4 高清分块表(供视觉模型分析)
用法: python engine/make_pick_sheets.py <slug>
产出: assets/raw/picksheets/sheet_NN.png  每块16张(512px宽),左上大编号+短title
"""
import json, os, sys

import cv2
import numpy as np

ROOT = os.environ.get("CITY_INTRO_ROOT", os.path.dirname(os.path.dirname(os.path.abspath(__file__))))


def imread_u(p):
    d = np.fromfile(p, dtype=np.uint8)
    return cv2.imdecode(d, cv2.IMREAD_COLOR)


def main():
    slug = sys.argv[1]
    A = os.path.join(ROOT, "cities", slug, "assets", "raw")
    out = os.path.join(A, "picksheets")
    os.makedirs(out, exist_ok=True)
    meta = json.load(open(os.path.join(A, "meta.json"), encoding="utf-8"))
    keys = sorted(meta)
    PER, COLS, W = 16, 4, 512
    for si in range(0, len(keys), PER):
        chunk = keys[si:si + PER]
        rows = (len(chunk) + COLS - 1) // COLS
        H = 384
        sheet = np.full((rows * (H + 44) + 8, COLS * (W + 16) + 8, 3), 18, np.uint8)
        for i, k in enumerate(chunk):
            im = imread_u(os.path.join(A, f"{k}.jpg"))
            if im is None:
                im = imread_u(os.path.join(A, "thumbs", f"{k}.jpg"))
                if im is None:
                    continue
            h = int(W * im.shape[0] / im.shape[1])
            if h > H:
                im = im[(h - H) * im.shape[0] // (2 * H):, :]  # 中裁
                h = H
            im = cv2.resize(im, (W, h))
            r, c = divmod(i, COLS)
            y, x = 8 + r * (H + 44), 8 + c * (W + 16)
            sheet[y:y + h, x:x + W] = im
            cv2.rectangle(sheet, (x, y), (x + W, y + h), (70, 70, 70), 1)
            cv2.putText(sheet, k, (x + 4, y + 30), cv2.FONT_HERSHEY_SIMPLEX,
                        1.1, (0, 255, 180), 2)
            t = meta[k].get("title", "")[:38]
            cv2.putText(sheet, t, (x + 4, y + h + 20), cv2.FONT_HERSHEY_SIMPLEX,
                        0.48, (200, 200, 200), 1)
        p = os.path.join(out, f"sheet_{si // PER:02d}.png")
        ok, buf = cv2.imencode(".png", sheet, [cv2.IMWRITE_PNG_COMPRESSION, 5])
        if ok:
            buf.tofile(p)
            print(p, sheet.shape)
    print("sheets done")


if __name__ == "__main__":
    main()
