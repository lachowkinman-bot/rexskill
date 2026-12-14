# -*- coding: utf-8 -*-
"""环境探测：在任意新电脑上检查本技能流水线所需的一切，给出修复指引。
用法: python env_probe.py
退出码：有 FAIL 项则 1（需先修复才能开工）；仅 WARN 可开工但质量/功能受限。
"""
import os
import sys
import io
import shutil
import subprocess

sys.stdout = io.TextIOWrapper(sys.stdout.buffer, encoding="utf-8")

if any(a in ("-h", "--help") for a in sys.argv[1:]):
    print("用法: python scripts/env_probe.py [--help]")
    print("检查流水线环境（Python 模块、ffmpeg/ffprobe、Node、Remotion 工程、字体、项目根），")
    print("有 FAIL 退出码 1，仅 WARN/全过退出码 0。")
    print("环境变量: CN_VIDEO_ROOT=<内容项目根>  CN_VIDEO_STUDIO=<Remotion工程根>")
    print("          CN_VIDEO_FFMPEG/CN_VIDEO_FFPROBE=<ffmpeg 路径>  CN_VIDEO_PYTHON=<解释器>")
    sys.exit(0)

STUDIO = os.environ.get("CN_VIDEO_STUDIO", "")
ROOT = os.environ.get("CN_VIDEO_ROOT") or os.getcwd()
REMOTION_FILES = ["theme.ts", "parts.tsx", "pages.tsx", "graphics.tsx", "CultureVideo.tsx", "index.tsx"]
FONTS = ["MaShanZheng-Regular.ttf", "NotoSerifSC-Black.otf", "NotoSerifSC-Regular.otf", "LXGWWenKai-Regular.ttf"]

results = []


def add(name, ok, hint, warn=False):
    results.append((name, "PASS" if ok else ("WARN" if warn else "FAIL"), hint))
    return ok


def run(cmd):
    try:
        return subprocess.run(cmd, capture_output=True, text=True, timeout=60).stdout.strip()
    except Exception:
        return ""


def find_tool(kind):
    p = os.environ.get(f"CN_VIDEO_{kind.upper()}")
    if p and os.path.exists(p):
        return p, "env"
    w = shutil.which(kind)
    if w:
        return w, "PATH"
    base = STUDIO
    cand = os.path.join("node_modules", "@remotion", "compositor-win32-x64-msvc", f"{kind}.exe")
    if base and os.path.exists(os.path.join(base, cand)):
        return os.path.join(base, cand), "remotion"
    return None, None


# --- 基础 ---
v = sys.version_info
add(f"Python >=3.10 (当前 {v.major}.{v.minor})", v >= (3, 10), "安装 Python 3.10+ 并加入 PATH")

for mod, hint, warn in [
    ("numpy", "python -m pip install numpy", False),
    ("edge_tts", "python -m pip install -U edge-tts  # 必须 ≥7.3.1，否则 403", False),
    ("librosa", "python -m pip install librosa  # 仅生成节拍网格用", True),
    ("PIL", "python -m pip install pillow  # 联览图/抽帧用", True),
]:
    try:
        m = __import__(mod)
        ver = getattr(m, "__version__", "?")
        extra = ""
        if mod == "edge_tts":
            parts = str(ver).split(".")
            ok = int(parts[0]) > 7 or (int(parts[0]) == 7 and int(parts[1]) >= 3)
            extra = "" if ok else "  # 版本过旧，务必升级！"
            add(f"edge-tts {ver}{extra}", ok, hint, warn=warn)
            continue
        add(f"python 模块 {mod} {ver}", True, hint, warn=warn)
    except Exception:
        add(f"python 模块 {mod}", False, hint, warn=warn)

# cv2（可选，建议独立 venv）
try:
    import cv2  # noqa
    add("cv2 (联览图/抽帧拼图)", True, "")
except Exception:
    add("cv2 (联览图/抽帧拼图)", False,
        "python -m pip install opencv-python  # 或建独立 venv", warn=True)

# --- ffmpeg / ffprobe ---
for kind in ["ffmpeg", "ffprobe"]:
    p, via = find_tool(kind)
    if p:
        add(f"{kind} ({via}: {p})", True, "")
    else:
        add(kind, False,
            f"安装 ffmpeg（含 ffprobe），或设 CN_VIDEO_{kind.upper()}=完整路径；"
            f"若已有 Remotion 工程，设 CN_VIDEO_STUDIO 即可自动复用其内置 compositor")

# --- Node / Remotion ---
node = shutil.which("node")
add("Node.js", bool(node), "安装 Node.js 18+（Remotion 需要）")
if STUDIO and os.path.isdir(STUDIO):
    pkg = os.path.join(STUDIO, "package.json")
    add(f"Remotion 工程 CN_VIDEO_STUDIO={STUDIO}", os.path.exists(pkg), "目录里应有 package.json")
    rem_bin = os.path.join(STUDIO, "node_modules", ".bin", "remotion")
    add("Remotion CLI（node_modules/.bin/remotion）", os.path.exists(rem_bin),
        f"cd {STUDIO} && npm install  # 还需 remotion @remotion/cli react react-dom")
    src = os.path.join(STUDIO, "src", "cn-culture")
    missing = [f for f in REMOTION_FILES if not os.path.exists(os.path.join(src, f))]
    add("cn-culture 组件源码", not missing,
        "把本技能 assets/remotion-cn-culture/ 的 8 个文件拷到 <STUDIO>/src/cn-culture/"
        + (f"（缺 {missing}）" if missing else ""))
    fdir = os.path.join(STUDIO, "public", "culture-fonts")
    fmiss = [f for f in FONTS if not os.path.exists(os.path.join(fdir, f))]
    add("字体 culture-fonts（4 个 OFL）", not fmiss,
        "运行 scripts/fetch_fonts.py 下载到 <STUDIO>/public/culture-fonts/"
        + (f"（缺 {fmiss}）" if fmiss else ""))
else:
    add("CN_VIDEO_STUDIO 未设置", False,
        "export CN_VIDEO_STUDIO=<Remotion 工程绝对路径>；还没有工程则先创建：见 references/env-bootstrap.md §2")

# --- 项目根（内容/素材） ---
if os.environ.get("CN_VIDEO_ROOT") or os.path.basename(os.getcwd()) not in ("", os.sep):
    has_content = os.path.isdir(os.path.join(ROOT, "content")) and os.path.isdir(os.path.join(ROOT, "assets", "reference"))
    add(f"项目根 content/+assets/（{ROOT}）", has_content,
        "新建项目根：mkdir -p content assets/reference assets/music/candidates assets/narration；"
        "或 CN_VIDEO_ROOT 指向已有项目")
bgm_dir = os.path.join(ROOT, "assets", "music", "candidates")
n_bgm = len([f for f in os.listdir(bgm_dir) if f.endswith(".mp3")]) if os.path.isdir(bgm_dir) else 0
add(f"BGM 曲库（assets/music/candidates，现 {n_bgm} 首）", n_bgm >= 1,
    "从 incompetech.com/PeriTune 下载 CC BY 4.0 曲目（下载后用 ffprobe 验证，3329B=失败页）；"
    "或从旧机拷贝曲库", warn=True)

print("=" * 72)
w = max(len(n) for n, s, h in results)
for name, status, hint in results:
    mark = {"PASS": "✓", "WARN": "!", "FAIL": "✗"}[status]
    print(f"[{mark}] {status:4s} {name}")
    if status != "PASS" and hint:
        print(f"        └─ 修复: {hint}")
fails = sum(1 for _, s, _ in results if s == "FAIL")
print("=" * 72)
print(f"结论: {len(results)-fails}/{len(results)} 项通过, {fails} 项 FAIL")
print("运行约定：在项目根目录执行各脚本，或 export CN_VIDEO_ROOT=<项目根>; export CN_VIDEO_STUDIO=<Remotion工程>")
sys.exit(1 if fails else 0)
