# -*- coding: utf-8 -*-
"""批量渲染每支成片的配套封面页：out/封面/<片名>.png

封面页是 Remotion composition `Culture-cover-<id>`（src/cn-culture/cover.tsx），
单帧 1920×1080，与成片同名（.png ↔ .mp4），便于一一配对。

用法:
    python scripts/render_covers.py                # 全部主题
    python scripts/render_covers.py shanshui ciqi  # 指定主题
    python scripts/render_covers.py --sheet        # 额外生成封面墙联览图
"""
import glob
import io
import json
import os
import re
import subprocess
import sys

sys.stdout = io.TextIOWrapper(sys.stdout.buffer, encoding="utf-8")

ROOT = os.environ.get("CN_VIDEO_ROOT") or os.getcwd()
STUDIO = os.environ.get("CN_VIDEO_STUDIO")
if not STUDIO or not os.path.isdir(STUDIO):
    raise SystemExit("未找到 Remotion 工程：设 CN_VIDEO_STUDIO=<video-studio 路径>")

COVER_DIR = os.path.join(ROOT, "out", "封面")
DATA_DIR = os.path.join(STUDIO, "src", "cn-culture", "data")
REMOTION = os.path.join(STUDIO, "node_modules", ".bin", "remotion.cmd")
if not os.path.exists(REMOTION):
    REMOTION = os.path.join(STUDIO, "node_modules", ".bin", "remotion")


def themes():
    ids = [a for a in sys.argv[1:] if not a.startswith("--")]
    if ids:
        return ids
    out = []
    for p in sorted(glob.glob(os.path.join(DATA_DIR, "*.json"))):
        out.append(os.path.basename(p)[:-5])
    return out


def main():
    want_sheet = "--sheet" in sys.argv
    os.makedirs(COVER_DIR, exist_ok=True)
    made = []
    for vid in themes():
        dj = os.path.join(DATA_DIR, vid + ".json")
        if not os.path.exists(dj):
            print(f"[跳过] 无数据 {vid}")
            continue
        data = json.load(open(dj, encoding="utf-8"))
        base = (data.get("title") or vid).replace("-水墨粉彩", "").replace("/", "")
        # 文件名与成片严格一致（成片名里没有「/」，如「中国道家道教-水墨粉彩.mp4」）
        name = re.sub(r"[/\\:*?\"<>|]", "", data.get("title") or vid)
        out_path = os.path.join(COVER_DIR, name + ".png")
        r = subprocess.run(
            [REMOTION, "still", "src/cn-culture/index.tsx", f"Culture-cover-{vid}", out_path, "--log=error"],
            cwd=STUDIO, capture_output=True, text=True,
        )
        if r.returncode != 0 or not os.path.exists(out_path):
            print(f"[失败] {vid}: {(r.stderr or r.stdout)[-300:]}")
            continue
        size = os.path.getsize(out_path) / 1024
        print(f"[封面] {vid:<14} → out/封面/{name}.png  ({size:.0f} KB)")
        made.append((vid, base, out_path))

    print(f"\n共生成 {len(made)} 张封面 → {COVER_DIR}")
    if want_sheet and made:
        try:
            from PIL import Image, ImageDraw, ImageFont
            CW, CH = 470, 290
            cols = 4
            rows = (len(made) + cols - 1) // cols
            sheet = Image.new("RGB", (cols * CW, rows * (CH + 24)), (246, 244, 238))
            d = ImageDraw.Draw(sheet)
            _windir = os.environ.get("WINDIR") or ""
            _font = os.path.join(_windir, "Fonts", "msyh.ttc") if _windir else ""
            f = ImageFont.truetype(_font, 16) if (_font and os.path.exists(_font)) else ImageFont.load_default()
            for i, (vid, base, p) in enumerate(made):
                x, y = (i % cols) * CW, (i // cols) * (CH + 24)
                im = Image.open(p).convert("RGB")
                im.thumbnail((CW - 12, CH - 12))
                sheet.paste(im, (x + (CW - im.width) // 2, y + (CH - im.height) // 2))
                d.rectangle([x, y, x + CW - 1, y + CH - 1], outline=(190, 186, 176))
                d.text((x + 6, y + CH + 2), base, fill=(40, 36, 32), font=f)
            sp = os.path.join(COVER_DIR, "_封面墙.jpg")
            sheet.save(sp, quality=88)
            print("封面墙:", sp)
        except ImportError:
            print("（未装 PIL，跳过封面墙）")


if __name__ == "__main__":
    main()
