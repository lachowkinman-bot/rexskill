# -*- coding: utf-8 -*-
"""build.py — 合成编排:分章渲染(并行) → 边界溶解 → 拼接 → 配乐混入 → 校验
用法: python build.py nanping [--from 5] [--only 3,7]
"""
import os, sys, json, subprocess, time
from concurrent.futures import ProcessPoolExecutor, as_completed

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
try:
    ROOT
except NameError:
    pass
ROOT = os.environ.get("CITY_INTRO_ROOT", os.path.dirname(os.path.dirname(os.path.abspath(__file__))))
FPS = 30
XF = 0.8          # 章间溶解时长


def probe_dur(p):
    out = subprocess.run(["ffprobe", "-v", "error", "-show_entries", "format=duration",
                          "-of", "default=nw=1:nk=1", p], capture_output=True, text=True).stdout.strip()
    return float(out) if out else 0.0


def _render_one(args):
    city, idx, total, ticks, series, credit, seg_dir = args
    import render as R
    data = json.load(open(os.path.join(ROOT, "cities", city, "data.json"), encoding="utf-8"))
    ch = [c for c in data["chapters"] if c["idx"] == idx][0]
    out = os.path.join(seg_dir, f"c{idx:02d}.mp4")
    R.render_chapter(city, ch, total, ticks, series, credit, out)
    return out


def _dissolve(a, b, out):
    """A 尾 0.8s 与 B 首 0.8s 交叉溶解 -> out(0.8s)"""
    da = probe_dur(a)
    vf = (f"[0:v]deband=1thr=0.02:2thr=0.02:3thr=0.02:4thr=0.02:range=20:blur=1[a];[1:v]deband=1thr=0.02:2thr=0.02:3thr=0.02:4thr=0.02:range=20:blur=1[b];"
          f"[a][b]xfade=transition=fade:duration={XF}:offset={da - XF:.3f},format=yuv420p")
    cmd = ["ffmpeg", "-y", "-loglevel", "error",
           "-ss", f"{da - XF:.3f}", "-t", f"{XF}", "-i", a,
           "-t", f"{XF}", "-i", b,
           "-filter_complex", vf, "-r", str(FPS),
           "-c:v", "libx264", "-preset", "veryfast", "-crf", "16", out]
    subprocess.run(cmd, check=True)


def build(city, only=None, workers=4):
    data = json.load(open(os.path.join(ROOT, "cities", city, "data.json"), encoding="utf-8"))
    chapters = data["chapters"]
    if only:
        chapters = [c for c in chapters if c["idx"] in only]
    total = sum(c["dur"] for c in data["chapters"])
    # 时间轴刻度(全局)
    ticks = []
    t0 = 0.0
    for c in data["chapters"]:
        if c.get("tick"):
            ticks.append((t0 / total, c["tick"]))
        c["_start"] = t0
        t0 += c["dur"]
    for c in chapters:
        t0 = 0.0
        for cc in data["chapters"]:
            if cc["idx"] == c["idx"]:
                c["_start"] = t0
            t0 += cc["dur"]

    city_dir = os.path.join(ROOT, "cities", city)
    seg_dir = os.path.join(city_dir, "out", "seg")
    os.makedirs(seg_dir, exist_ok=True)
    series = data["series"]
    credit = data["credit"]

    t0 = time.time()
    with ProcessPoolExecutor(max_workers=workers) as ex:
        futs = {ex.submit(_render_one, (city, c["idx"], total, ticks, series, credit, seg_dir)): c
                for c in chapters}
        for fu in as_completed(futs):
            c = futs[fu]
            try:
                fu.result()
                print(f"  seg c{c['idx']:02d} {c['name']} done {time.time()-t0:.0f}s", flush=True)
            except Exception:
                import traceback
                print(f"  seg c{c['idx']:02d} FAILED", flush=True)
                traceback.print_exc()
                return False

    # 全章序列(含未重渲的)
    all_idx = [c["idx"] for c in data["chapters"]]
    segs = {i: os.path.join(seg_dir, f"c{i:02d}.mp4") for i in all_idx}
    for i, p in segs.items():
        if not os.path.exists(p):
            print(f"missing segment c{i:02d}", flush=True)
            return False

    # 边界溶解
    xf_dir = os.path.join(seg_dir, "xf")
    os.makedirs(xf_dir, exist_ok=True)
    for a, b in zip(all_idx, all_idx[1:]):
        out = os.path.join(xf_dir, f"xf_{a:02d}_{b:02d}.mp4")
        if not os.path.exists(out):
            _dissolve(segs[a], segs[b], out)

    # 拼接清单:segA(去尾) + xf + segB(去头)...
    lst = os.path.join(seg_dir, "concat.txt")
    with open(lst, "w", encoding="utf-8") as f:
        for k, i in enumerate(all_idx):
            head_cut = 0 if k == 0 else XF
            tail_cut = 0 if k == len(all_idx) - 1 else XF
            da = probe_dur(segs[i])
            piece = os.path.join(seg_dir, f"p{i:02d}.mp4")
            subprocess.run(["ffmpeg", "-y", "-loglevel", "error", "-i", segs[i],
                            "-ss", f"{head_cut:.3f}", "-t", f"{da - head_cut - tail_cut:.3f}",
                            "-vf", "deband=1thr=0.02:2thr=0.02:3thr=0.02:4thr=0.02:range=20:blur=1", "-c:v", "libx264", "-preset", "veryfast", "-crf", "16",
                            "-r", str(FPS), "-pix_fmt", "yuv420p", piece], check=True)
            f.write(f"file '{piece}'\n")
            if k < len(all_idx) - 1:
                f.write(f"file '{os.path.join(xf_dir, f'xf_{i:02d}_{all_idx[k+1]:02d}.mp4')}'\n")

    out_silent = os.path.join(city_dir, "out", "silent.mp4")
    subprocess.run(["ffmpeg", "-y", "-loglevel", "error", "-f", "concat", "-safe", "0",
                    "-i", lst, "-vf", "deband=1thr=0.02:2thr=0.02:3thr=0.02:4thr=0.02:range=20:blur=1", "-c:v", "libx264", "-preset", "medium", "-crf", "17",
                    "-r", str(FPS), "-pix_fmt", "yuv420p", "-movflags", "+faststart",
                    out_silent], check=True)

    # 配乐
    wall = os.path.join(city_dir, "out", "wall.wav")
    if not os.path.exists(wall):
        import audio
        audio.build_for(city, data["chapters"])
    final = os.path.join(ROOT, data["out_name"])
    subprocess.run(["ffmpeg", "-y", "-loglevel", "error", "-i", out_silent, "-i", wall,
                    "-c:v", "copy", "-c:a", "aac", "-b:a", "192k", "-shortest",
                    "-movflags", "+faststart", final], check=True)

    d = probe_dur(final)
    print(f"[{city}] FINAL {final}  {d:.1f}s", flush=True)
    return True


if __name__ == "__main__":
    city = sys.argv[1]
    only = None
    if "--only" in sys.argv:
        only = [int(x) for x in sys.argv[sys.argv.index("--only") + 1].split(",")]
    build(city, only)
