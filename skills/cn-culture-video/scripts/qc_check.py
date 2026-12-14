# -*- coding: utf-8 -*-
"""成片 QC：时长/分辨率/帧率/编解码规格 + 黑帧/静音检测 + 抽帧网格。

★ 本系列规格（docs/02）：1920×1080@30fps、片长 6:30–7:05（390–425s）、h264+aac。
  旧的时长下限写死 240s（4:00），比系列规格宽 150 秒——4 支偏短的片照样打「✓」。
  现在默认按系列规格判定，可用 --min-sec/--max-sec 覆盖。

★ ffmpeg 定位三级回退：CN_VIDEO_FFMPEG/CN_VIDEO_FFPROBE → PATH → CN_VIDEO_STUDIO。
  旧版写死 Remotion 内置那份的绝对路径，换机器/换 studio 路径就先挂（坑 #37）。

用法:
    python scripts/qc_check.py <成片.mp4> [--grid] [--min-sec 390] [--max-sec 425]
退出码：0 = 通过；1 = 有 FAIL 项
"""
import json
import os
import shutil
import subprocess
import sys
import io

sys.stdout = io.TextIOWrapper(sys.stdout.buffer, encoding="utf-8")

ROOT = os.environ.get("CN_VIDEO_ROOT") or os.getcwd()
SPEC_W, SPEC_H, SPEC_FPS = 1920, 1080, 30.0
SPEC_MIN, SPEC_MAX = 390.0, 425.0          # 6:30 – 7:05
SPEC_VCODEC, SPEC_ACODEC = "h264", "aac"


def _which(env_key, name, studio_rel):
    """三级回退定位可执行文件：环境变量 → PATH → Remotion 内置。"""
    p = os.environ.get(env_key)
    if p and os.path.exists(p):
        return p, "env:" + env_key
    w = shutil.which(name)
    if w:
        return w, "PATH"
    base = os.environ.get("CN_VIDEO_STUDIO")
    if base:
        cand = os.path.join(base, studio_rel)
        if os.path.exists(cand):
            return cand, "studio"
    return None, "未找到"


def find_ffmpeg():
    p, how = _which("CN_VIDEO_FFMPEG", "ffmpeg",
                    os.path.join("node_modules", "@remotion", "compositor-win32-x64-msvc", "ffmpeg.exe"))
    return p, how


def find_ffprobe():
    p, how = _which("CN_VIDEO_FFPROBE", "ffprobe",
                    os.path.join("node_modules", "@remotion", "compositor-win32-x64-msvc", "ffprobe.exe"))
    return p, how


def probe(FP, path):
    # ⚠️ 必须显式 utf-8：ffprobe 输出含文件元数据里的中文名，Windows 默认 GBK 解码会 UnicodeDecodeError
    out = subprocess.run([FP, "-v", "error", "-show_format", "-show_streams", "-of", "json", path],
                         capture_output=True, encoding="utf-8", errors="replace").stdout
    return json.loads(out)


def scan_black_silence(FF, path):
    """黑帧/静音检测。返回 (黑帧段数, 静音段数, 说明)。
    滤镜不存在（Remotion 内置那份是精简构建）时返回说明，**不假装查过了**。"""
    cmd = [FF, "-hide_banner", "-nostats", "-i", path,
           "-vf", "blackdetect=d=0.6:pix_th=0.10", "-af", "silencedetect=n=-45dB:d=1.2",
           "-f", "null", "-"]
    r = subprocess.run(cmd, capture_output=True, encoding="utf-8", errors="replace")
    err = r.stderr or ""
    if r.returncode != 0 and ("No such filter" in err or "Unrecognized option" in err
                              or "Invalid argument" in err or "Unknown" in err):
        return None, None, "跳过：当前 ffmpeg 不支持 blackdetect/silencedetect（精简构建），需用完整版 ffmpeg"
    n_black = err.count("black_start:")
    n_silence = err.count("silence_start:")
    return n_black, n_silence, "已执行（blackdetect d=0.6s / silencedetect -45dB 1.2s）"


def main():
    args = [a for a in sys.argv[1:] if not a.startswith("--")]
    path = args[0] if args else None
    if not path:
        print("用法: python scripts/qc_check.py <成片.mp4> [--grid] [--min-sec N] [--max-sec N]")
        return 2
    grid = "--grid" in sys.argv
    min_sec = SPEC_MIN
    max_sec = SPEC_MAX
    for i, a in enumerate(sys.argv):
        if a == "--min-sec" and i + 1 < len(sys.argv):
            min_sec = float(sys.argv[i + 1])
        if a == "--max-sec" and i + 1 < len(sys.argv):
            max_sec = float(sys.argv[i + 1])

    FP, fphow = find_ffprobe()
    FF, ffhow = find_ffmpeg()
    if not FP:
        print("✗ 找不到 ffprobe：设 CN_VIDEO_FFPROBE / CN_VIDEO_STUDIO，或把 ffprobe 放进 PATH")
        return 2

    d = probe(FP, path)
    v = next(s for s in d["streams"] if s["codec_type"] == "video")
    a = next(s for s in d["streams"] if s["codec_type"] == "audio")
    dur = float(d["format"]["duration"])
    mins, secs = int(dur // 60), dur % 60
    fps = eval(v["avg_frame_rate"]) if v.get("avg_frame_rate") else 0.0

    fails, warns = [], []

    def chk(cond, ok_msg, fail_msg, hard=True):
        if cond:
            print("  " + ok_msg)
        else:
            print("  " + fail_msg)
            (fails if hard else warns).append(fail_msg.strip())

    print(f"文件: {os.path.basename(path)}")
    print(f"ffprobe: {fphow} · ffmpeg: {ffhow}")
    print("规格判定：")
    chk(min_sec <= dur <= max_sec,
        f"✓ 时长 {mins}:{secs:04.1f}（{dur:.1f}s）在 {min_sec:.0f}–{max_sec:.0f}s 内",
        f"✗ 时长 {mins}:{secs:04.1f}（{dur:.1f}s）不在 {min_sec:.0f}–{max_sec:.0f}s 内")
    chk((v["width"], v["height"]) == (SPEC_W, SPEC_H),
        f"✓ 分辨率 {v['width']}×{v['height']}",
        f"✗ 分辨率 {v['width']}×{v['height']}（应 {SPEC_W}×{SPEC_H}）")
    chk(abs(fps - SPEC_FPS) < 0.5, f"✓ 帧率 {fps:.2f}fps", f"✗ 帧率 {fps:.2f}fps（应 {SPEC_FPS:.0f}）")
    chk(v["codec_name"] == SPEC_VCODEC,
        f"✓ 视频编码 {v['codec_name']}", f"⚠ 视频编码 {v['codec_name']}（应 {SPEC_VCODEC}）", hard=False)
    chk(a["codec_name"] == SPEC_ACODEC,
        f"✓ 音频编码 {a['codec_name']} {a['sample_rate']}Hz {a['channels']}ch",
        f"⚠ 音频编码 {a['codec_name']} {a['sample_rate']}Hz {a['channels']}ch（应 {SPEC_ACODEC}）", hard=False)

    print("黑帧/静音：")
    if FF:
        nb, ns, note = scan_black_silence(FF, path)
        if nb is None:
            print(f"  ⚠ {note}")
            warns.append("黑帧/静音未检测")
        else:
            chk(nb == 0, f"✓ 无黑帧段（{note}）", f"✗ 检测到 {nb} 段黑帧（{note}）")
            chk(ns == 0, f"✓ 无静音段", f"⚠ 检测到 {ns} 段静音（可能是结尾留白，人工确认）", hard=False)
    else:
        print("  ⚠ 找不到 ffmpeg，黑帧/静音未检测")
        warns.append("黑帧/静音未检测")

    if grid:
        base = os.path.splitext(os.path.basename(path))[0]
        outdir = os.path.join(ROOT, "out", "质检", "通用")
        os.makedirs(outdir, exist_ok=True)
        if not FF:
            print("  ⚠ 找不到 ffmpeg，抽帧跳过")
        else:
            for t in [10, dur / 2, max(0, dur - 30)]:
                subprocess.run([FF, "-y", "-v", "error", "-ss", str(t), "-i", path, "-frames:v", "1",
                                os.path.join(outdir, f"qc_{base}_{int(t)}.jpg")])
            print(f"  抽帧 3 张 → {outdir}/qc_{base}_*.jpg")

    print()
    if fails:
        print("结论: ✗ 有 FAIL 项——必须修复后重渲")
        return 1
    print("结论: ✓ 成片规格通过" + (f"（{len(warns)} 项提示）" if warns else ""))
    return 0


if __name__ == "__main__":
    sys.exit(main())
