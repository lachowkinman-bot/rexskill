# -*- coding: utf-8 -*-
"""素材联览图：把一个主题目录的全部 jpg 拼成带标签的网格图，供人工核验错图/水印。
★ Windows 中文路径必须 imdecode/imencode（cv2.imread 读不了中文路径）。
用法: python contact_sheet.py <主题目录|glob模式> <输出.jpg> [列数=6]
建议: 用装了 opencv-python 的解释器运行（主解释器没有 cv2 时：python -m pip install opencv-python）
"""
import sys
import io
import glob
import os

sys.stdout = io.TextIOWrapper(sys.stdout.buffer, encoding="utf-8")

import numpy as np
import cv2


def imread_cn(p):
    return cv2.imdecode(np.fromfile(p, dtype=np.uint8), cv2.IMREAD_COLOR)


def main():
    src, out = sys.argv[1], sys.argv[2]
    cols = int(sys.argv[3]) if len(sys.argv) > 3 else 6
    files = sorted(glob.glob(src) if ("*" in src or "?" in src) else glob.glob(os.path.join(src, "*", "*.jpg")))
    assert files, f"没有找到图片: {src}"
    cw, ch = 300, 220
    rows = (len(files) + cols - 1) // cols
    canvas = np.full((rows * ch, cols * cw, 3), 235, np.uint8)
    shown = 0
    for i, f in enumerate(files):
        try:
            img = imread_cn(f)
        except Exception:
            img = None
        if img is None:
            # ★ 不能直接崩：采集过程中可能存在**正在写入的半截文件**或 0 字节坏文件，
            #   一张坏图就让整张联览图出不来（实测 44 张里 1 张就崩）。
            #   跳过 + 打印文件名，让核验继续；坏文件由 qc_assets.py 按尺寸规则拦下。
            print(f"  [读不了，跳过] {f}")
            continue
        h, w = img.shape[:2]
        s = min(cw / w, (ch - 30) / h)
        img = cv2.resize(img, (int(w * s), int(h * s)))
        y, x = (i // cols) * ch, (i % cols) * cw
        canvas[y:y + img.shape[0], x:x + img.shape[1]] = img
        label = os.path.relpath(f, os.path.dirname(f)).encode("ascii", "ignore").decode() or f"#{i+1}"
        cv2.putText(canvas, label, (x + 4, y + img.shape[0] + 18), cv2.FONT_HERSHEY_SIMPLEX, 0.4, (40, 40, 40), 1, cv2.LINE_AA)
        shown += 1
    ok, buf = cv2.imencode(".jpg", canvas, [cv2.IMWRITE_JPEG_QUALITY, 85])
    assert ok
    buf.tofile(out)
    print(f"{out}: {shown}/{len(files)} 张，{canvas.shape[1]}x{canvas.shape[0]}")
    print("★ 用 Read/看图工具打开本图逐格核验：错图（现代照/拼图/同名异物/黑底PNG）记下文件名删除并清台账")


if __name__ == "__main__":
    main()
