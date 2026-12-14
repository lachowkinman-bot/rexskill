# -*- coding: utf-8 -*-
"""成片帧级「内容出画布」检查（渲染后必跑）。

为什么必须查成片而不是静帧：竖排多列文字若靠 flex 居中，其内在宽度在「连续帧增量重排」下会失准，
整块文字左移甚至被画布裁切——静帧渲染完全正常，只有成片才暴露（见 pitfall #21）。
所以本脚本直接分析**渲染产物 mp4**。

判定（对每页抽 2 帧：30% / 70% 处）：
  F  内容像素触及画布最外沿（被裁切 / 超出画布）
  F  引文页的竖排引文块未落在画布中部（错位类 bug 未裁切时也能拦下）
  F  画面尺寸不是 1920×1080
  W  大面积内容压入字幕区（y≥926）
  附带打印每页内容外接框，便于人工核对留白

用法:
    python scripts/qc_frames.py <成片.mp4> <content/<id>.json>
    python scripts/qc_frames.py out/成片/中国瓷器史-水墨粉彩.mp4 content/ciqi.json
退出码：0 通过；1 有出画布（必须修完重渲）
"""
import json
import os
import subprocess
import sys
import io
import shutil
import tempfile

sys.stdout = io.TextIOWrapper(sys.stdout.buffer, encoding="utf-8")

W, H = 1920, 1080
EDGE = 2               # 最外沿检查带宽
CORNER = 120           # 四角 HUD 角饰边长
TOP_RIGHT_X = 1520     # 右上章节名起始 x
TOP_RIGHT_Y = 100
CAPTION_Y = 926        # 字幕区上沿
DIFF_TOL = 40          # 判定「非底色」的亮度差
CENTER_TOL = 45        # 引文块中心允许的偏移（修复后实测中心 x≈949）


def find_ffmpeg():
    p = os.environ.get("CN_VIDEO_FFMPEG")
    if p and os.path.exists(p):
        return p
    w = shutil.which("ffmpeg")
    if w:
        return w
    base = os.environ.get("CN_VIDEO_STUDIO")
    if base:
        cand = os.path.join(base, "node_modules", "@remotion", "compositor-win32-x64-msvc", "ffmpeg.exe")
        if os.path.exists(cand):
            return cand
    raise SystemExit("找不到 ffmpeg：装 ffmpeg 或设 CN_VIDEO_FFMPEG / CN_VIDEO_STUDIO")


FF = find_ffmpeg()


def grab(mp4, t, out_png):
    r = subprocess.run([FF, "-y", "-v", "error", "-ss", f"{t:.3f}", "-i", mp4, "-frames:v", "1", out_png],
                       capture_output=True, encoding="utf-8", errors="replace")
    return r.returncode == 0 and os.path.exists(out_png)


def analyze(png, page_type=None):
    """返回 (问题列表, 外接框)"""
    from PIL import Image
    import numpy as np

    img = Image.open(png).convert("L")
    if img.size != (W, H):
        return [(f"画面尺寸 {img.size[0]}×{img.size[1]} ≠ {W}×{H}", 0)], None
    a = np.asarray(img).astype(int)
    vals, counts = np.unique(a // 4, return_counts=True)
    bg = int(vals[counts.argmax()] * 4 + 2)
    mask = np.abs(a - bg) > DIFF_TOL
    # 排除 HUD 区：四角角饰、右上章节名、底部 credit/进度条
    m = mask.copy()
    m[:CORNER, :CORNER] = False
    m[:CORNER, W - CORNER:] = False
    m[H - 150:, :] = False
    m[:TOP_RIGHT_Y, TOP_RIGHT_X:] = False
    ys, xs = np.nonzero(m)
    bbox = (int(xs.min()), int(ys.min()), int(xs.max()), int(ys.max())) if len(xs) else None
    issues = []
    # 最外沿（被裁切 / 出画布）——底部是进度条整条跳过
    if m[CORNER:H - 150, 0:EDGE].any():
        issues.append(("左", "内容触及/超出左画布边", int(m[CORNER:H - 150, 0:EDGE].sum())))
    if m[CORNER:H - 150, W - EDGE:W].any():
        issues.append(("右", "内容触及/超出右画布边", int(m[CORNER:H - 150, W - EDGE:W].sum())))
    if m[0:EDGE, CORNER:TOP_RIGHT_X].any():
        issues.append(("上", "内容触及/超出上画布边", int(m[0:EDGE, CORNER:TOP_RIGHT_X].sum())))
    # 正文压入字幕区：字幕自身在画面中下部居中，正文压入表现为大面积暗像素
    band = m[CAPTION_Y - 6:CAPTION_Y + 4, CORNER:W - CORNER]
    cnt = int(band.sum())
    if cnt > 2500:
        issues.append(("下", f"大面积内容压入字幕区（y≥{CAPTION_Y}）", cnt))
    # 引文块居中判据：竖排列必须落在画布中部。错位类 bug 未必已裁切，但一定不居中——
    #   这条能在「还没被裁」时就拦下。
    if page_type == "QuoteScroll":
        col_band = mask[170:800, 0:1450]          # 排除右侧出处款与小印
        xs2 = np.nonzero(col_band.sum(axis=0) > 0)[0]
        if len(xs2):
            groups, s, prev = [], int(xs2[0]), int(xs2[0])
            for x in xs2[1:]:
                if x - prev > 14:
                    groups.append((s, prev))
                    s = int(x)
                prev = int(x)
            groups.append((s, prev))
            left, right = groups[0][0], groups[-1][1]
            centre = (left + right) / 2
            if abs(centre - W / 2) > CENTER_TOL:
                issues.append(("中", f"引文块未居中（中心 x={centre:.0f}，应为 {W // 2}）", int(right - left)))
    return issues, bbox


def main():
    args = sys.argv[1:]
    assert len(args) >= 2, "用法: python scripts/qc_frames.py <成片.mp4> <content/<id>.json>"
    mp4, cj = args[0], args[1]
    data = json.load(open(cj, encoding="utf-8"))
    tmp = tempfile.mkdtemp(prefix="qcframes_")
    fails, warns, n = [], [], 0
    try:
        for p in data["pages"]:
            if p.get("type") == "BreathGap":
                continue
            t0, dur = float(p.get("t0", 0)), float(p.get("dur", 1))
            for frac in (0.3, 0.7):
                t = t0 + dur * frac
                png = os.path.join(tmp, f"{p['id']}_{int(frac*100)}.png")
                if not grab(mp4, t, png):
                    warns.append((p["id"], f"抽帧失败 t={t:.1f}s"))
                    continue
                n += 1
                issues, bbox = analyze(png, p.get("type"))
                if bbox:
                    l, tp, r, b = bbox
                    extra = f" bbox=({l},{tp})-({r},{b})"
                else:
                    extra = ""
                if issues:
                    for e, msg, cnt in issues:
                        if e == "下":
                            warns.append((p["id"], f"{msg} ({cnt}px)"))
                        else:
                            fails.append((p["id"], p.get("type"), f"{e}边 {msg} ({cnt}px)"))
                    print(f"  ✗ {p['id']:<12} {p.get('type'):<13} " +
                          " | ".join(f"{e}边:{msg}" for e, msg, _ in issues) + extra)
                else:
                    print(f"  ✓ {p['id']:<12} {p.get('type'):<13} t={t:6.1f}s{extra}")
    finally:
        shutil.rmtree(tmp, ignore_errors=True)

    print(f"\n共检 {n} 帧（{len(data['pages'])} 页）")
    for pid, msg in warns:
        print(f"  [WARN] {pid}: {msg}")
    if fails:
        print(f"✗ {len(fails)} 处内容出画布 —— 必须修复后重渲整片：")
        for pid, typ, msg in fails:
            print(f"  - {pid} ({typ}) {msg}")
        sys.exit(1)
    print("✓ 全部页面内容在画布内（无出画布/裁切/错位）")


if __name__ == "__main__":
    main()
