# -*- coding: utf-8 -*-
"""下载 4 个 OFL 授权字体到 Remotion 工程 public/culture-fonts/（跨平台，Windows 可用）。

全部 SIL OFL 1.1 授权（可自由使用/再分发，保留许可即可）。
文件名必须与 theme.ts 中的引用一致。

用法:
    python scripts/fetch_fonts.py
    CN_VIDEO_STUDIO=<Remotion工程路径> python scripts/fetch_fonts.py
"""
import io
import os
import sys
import urllib.request

sys.stdout = io.TextIOWrapper(sys.stdout.buffer, encoding="utf-8")

STUDIO = os.environ.get("CN_VIDEO_STUDIO")
if not STUDIO:
    raise SystemExit("请设 CN_VIDEO_STUDIO=<Remotion工程路径>")
DIR = os.path.join(STUDIO, "public", "culture-fonts")
os.makedirs(DIR, exist_ok=True)

UA = {"User-Agent": "cn-culture-video/1.0 (font fetch; OFL fonts)"}

FONTS = [
    (
        "MaShanZheng-Regular.ttf",
        "https://raw.githubusercontent.com/google/fonts/main/ofl/mashanzheng/MaShanZheng-Regular.ttf",
        "https://fonts.google.com/specimen/Ma+Shan+Zheng",
    ),
    (
        "NotoSerifSC-Black.otf",
        "https://github.com/notofonts/noto-cjk/raw/main/Serif/OTF/SimplifiedChinese/NotoSerifSC-Black.otf",
        "https://github.com/notofonts/noto-cjk/tree/main/Serif/OTF/SimplifiedChinese",
    ),
    (
        "NotoSerifSC-Regular.otf",
        "https://github.com/notofonts/noto-cjk/raw/main/Serif/OTF/SimplifiedChinese/NotoSerifSC-Regular.otf",
        "https://github.com/notofonts/noto-cjk/tree/main/Serif/OTF/SimplifiedChinese",
    ),
    (
        "LXGWWenKai-Regular.ttf",
        "https://github.com/lxgw/LxgwWenKai/releases/download/v1.510/LXGWWenKai-Regular.ttf",
        "https://github.com/lxgw/LxgwWenKai/releases",
    ),
]

ok = True
for name, url, manual in FONTS:
    dst = os.path.join(DIR, name)
    if os.path.exists(dst) and os.path.getsize(dst) > 100000:
        print(f"[已存在] {name}")
        continue
    print(f"[下载] {name}")
    try:
        req = urllib.request.Request(url, headers=UA)
        with urllib.request.urlopen(req, timeout=90) as r:
            blob = r.read()
        if len(blob) < 100000:
            raise RuntimeError(f"文件过小({len(blob)}B)，可能是错误页")
        with open(dst, "wb") as f:
            f.write(blob)
        print(f"        → {name}  {len(blob)//1024} KB")
    except Exception as e:  # noqa: BLE001
        ok = False
        print(f"  !! 失败 {name}: {e}")
        print(f"     手动下载: {manual}")

print("----")
for n, _, _ in FONTS:
    p = os.path.join(DIR, n)
    print(f"  {'✓' if os.path.exists(p) else '✗'} {n}")
print("完成。缺哪个字体就按上面的手动链接补齐（文件名必须与 theme.ts 中引用一致）。")
sys.exit(0 if ok else 1)
