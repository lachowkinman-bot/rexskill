# -*- coding: utf-8 -*-
"""extract_captions.py — 参考片字幕条提取(拆解用)
原理:字幕亮字掩膜(>195)相邻帧 IoU 变化检测 → 稳定区间 → 每段采样拼版(带时间戳)
用法: python extract_captions.py <参考视频.mp4> <输出目录> [--fps 2] [--crop W:H:X:Y]
产出: <输出目录>/sheet_*.png(每页6条,左上角黄字为时间)
说明: 默认搜索带针对 1080p 底部字幕(W:H:X:Y = 1800:170:60:870);
      若参考片字幕不在该区域,先抽一帧确认后用 --crop 调整。
"""
import argparse, os, subprocess, shutil
import numpy as np
import cv2

ap = argparse.ArgumentParser()
ap.add_argument("src")
ap.add_argument("outdir")
ap.add_argument("--fps", type=int, default=2)
ap.add_argument("--crop", default="1800:170:60:870", help="W:H:X:Y 字幕搜索带(1080p)")
a = ap.parse_args()
os.makedirs(a.outdir, exist_ok=True)
W, H, X, Y = [int(v) for v in a.crop.split(":")]

raw = subprocess.run(["ffmpeg", "-v", "error", "-i", a.src, "-vf",
                      f"fps={a.fps},crop={a.crop},scale=900:-1,format=gray",
                      "-f", "rawvideo", "-pix_fmt", "gray", "-"],
                     capture_output=True).stdout
sh = H * 900 // W
n = len(raw) // (sh * 900)
f = np.frombuffer(raw, np.uint8, count=n * sh * 900).reshape(n, sh, 900).astype(np.float32)
mask = f > 195
cnt = mask.sum(axis=(1, 2))
has_text = cnt > 400
ious = [0.0] + [float((mask[i - 1] & mask[i]).sum() / max(1, (mask[i - 1] | mask[i]).sum()))
                for i in range(1, n)]
seg = []
s = None
for i in range(n):
    ok = has_text[i] and (i == 0 or ious[i] > 0.5)
    if ok and s is None:
        s = i
    elif not ok and s is not None:
        seg.append((s, i))
        s = None
if s is not None:
    seg.append((s, n))
times = []
for a0, b in seg:
    dur = (b - a0) / a.fps
    k = max(1, int(dur / 2.5))
    for j in range(k):
        times.append((a0 + b) / 2 / a.fps + (j - (k - 1) / 2) * min(2.5, dur / k))
times = sorted(set(round(t, 1) for t in times if 1.0 < t < 36000))
print(len(times), "caption samples:", [f"{t:.1f}" for t in times][:20])

# 输出条带:左右各多裁 30px、上下扩 30px 便于连读
crop_out = f"{W + 60}:{H + 60}:{max(0, X - 30)}:{max(0, Y - 30)}"
rows = []
tmp = os.path.join(a.outdir, "_band.png")
for i, t in enumerate(times):
    subprocess.run(["ffmpeg", "-y", "-loglevel", "error", "-ss", f"{t:.2f}", "-i", a.src,
                    "-vf", f"crop={crop_out},scale=960:-1",
                    "-frames:v", "1", tmp], check=True)
    im = cv2.imread(tmp)
    cv2.putText(im, f"t={t:.1f}s", (8, 20), cv2.FONT_HERSHEY_SIMPLEX, 0.55, (0, 255, 255), 2)
    rows.append(np.vstack([im, np.full((10, im.shape[1], 3), 25, np.uint8)]))
for si in range(0, len(rows), 6):
    out = os.path.join(a.outdir, f"sheet_{si // 6 + 1}.png")
    ok, buf = cv2.imencode(".png", np.vstack(rows[si:si + 6]))
    buf.tofile(out)
os.remove(tmp)
print("sheets:", (len(rows) + 5) // 6, "->", a.outdir)
