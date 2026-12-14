# -*- coding: utf-8 -*-
"""成片抽帧复核：按 content/<id>.json 的页时序抽取关键页帧并拼成联览图。
用法:
  python extract_frames.py <成片.mp4> <content/<id>.json> <输出前缀> [每页取1帧]
  python extract_frames.py <成片.mp4> <content/<id>.json> <输出前缀> --pages id1,id2,...
缺省自动挑：每章卡/每章首个内容页/全部 DataGraphic/引文页/片头尾，约 10-14 帧。
输出: <前缀>_N_<页id>.jpg + <前缀>_sheet.jpg（3 列联览图，用看图工具目检）
"""
import sys
import io
import os
import json
import glob
import subprocess

sys.stdout = io.TextIOWrapper(sys.stdout.buffer, encoding="utf-8")


def find_ffmpeg():
    import shutil
    p = os.environ.get("CN_VIDEO_FFMPEG")
    if p and os.path.exists(p):
        return p
    w = shutil.which("ffmpeg")
    if w:
        return w
    base = os.environ.get("CN_VIDEO_STUDIO")
    cand = os.path.join("node_modules", "@remotion", "compositor-win32-x64-msvc", "ffmpeg.exe")
    if base and os.path.exists(os.path.join(base, cand)):
        return os.path.join(base, cand)
    raise SystemExit("找不到 ffmpeg：安装或设 CN_VIDEO_FFMPEG / CN_VIDEO_STUDIO")


def pick_pages(pages):
    out, seen_ch = [], set()
    for p in pages:
        t = p["type"]
        if t in ("TitleInk", "EndCard"):
            out.append(p)
        elif t == "ThemeCard":
            out.append(p)
            seen_ch.add(p.get("chapter"))
        elif t == "BreathGap":
            continue
        elif t == "DataGraphic":
            out.append(p)
        elif t == "QuoteScroll":
            out.append(p)
        elif t == "PaintingPanel" and len(out) < 40:
            # 每章首个内容页
            if not any(q["id"].endswith(p["id"][-3:]) for q in out):
                out.append(p)
    return out[:14]


def main():
    video, cj, prefix = sys.argv[1], sys.argv[2], sys.argv[3]
    rest = sys.argv[4:]
    only = None
    if "--pages" in rest:
        only = rest[rest.index("--pages") + 1].split(",")
    data = json.load(open(cj, encoding="utf-8"))
    pages = [p for p in data["pages"] if p.get("type") != "BreathGap"]
    if only:
        pages = [p for p in data["pages"] if p["id"] in only]
    else:
        pages = pick_pages(pages)
    assert pages, "没有可抽取的页"
    ff = find_ffmpeg()
    frames = []
    for p in pages:
        t = p["t0"] + min(p["dur"] * 0.62, max(p["dur"] - 0.5, 0.5))
        f = f"{prefix}_{p['id']}.jpg"
        r = subprocess.run([ff, "-y", "-ss", str(max(t, 0.5)), "-i", video, "-frames:v", "1", "-q:v", "3", f],
                           capture_output=True)
        if os.path.exists(f) and os.path.getsize(f) > 5000:
            frames.append((p["id"], f))
            print(f"  {p['id']:14s} t={t:6.1f}s")
        else:
            print(f"  [抽帧失败] {p['id']}")
    # 拼联览图（cv2 可选）
    try:
        import numpy as np
        import cv2

        def imread_cn(pp):
            return cv2.imdecode(np.fromfile(pp, dtype=np.uint8), cv2.IMREAD_COLOR)

        cols, cw, ch = 3, 640, 400
        rows = (len(frames) + cols - 1) // cols
        canvas = np.full((rows * ch, cols * cw, 3), 230, np.uint8)
        for i, (pid, f) in enumerate(frames):
            img = imread_cn(f)
            if img is None:
                continue
            img = cv2.resize(img, (cw, ch - 30))
            y, x = (i // cols) * ch, (i % cols) * cw
            canvas[y:y + ch - 30, x:x + cw] = img
            cv2.putText(canvas, pid, (x + 8, y + ch - 12), cv2.FONT_HERSHEY_SIMPLEX, 0.7, (30, 30, 30), 2, cv2.LINE_AA)
        ok, buf = cv2.imencode(".jpg", canvas, [cv2.IMWRITE_JPEG_QUALITY, 82])
        buf.tofile(prefix + "_sheet.jpg")
        print(f"联览图 → {prefix}_sheet.jpg")
    except ImportError:
        print("（无 cv2，跳过联览图；单帧 jpg 已输出）")
    print("★ 目检要点：字幕不压正文(y≥926)/图形不出安全区/图注与图相符/数观清晰/片尾署名/无错图黑帧")


if __name__ == "__main__":
    main()
