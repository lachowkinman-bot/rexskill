# -*- coding: utf-8 -*-
"""qc.py — 成片与封面自动质检
用法: python qc.py <slug> [--min-duration 240]
输出: PASS/FAIL 清单 + 联系表路径(供人工/模型目检)
"""
import json, math, os, subprocess, sys

ROOT = os.environ.get("CITY_INTRO_ROOT", os.getcwd())
sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))

FPS = 30


def probe(p, entries="format=duration"):
    out = subprocess.run(["ffprobe", "-v", "error", "-show_entries", entries,
                          "-of", "json", p], capture_output=True, text=True).stdout
    return json.loads(out or "{}")


def main():
    slug = sys.argv[1]
    min_dur = 240.0
    if "--min-duration" in sys.argv:
        min_dur = float(sys.argv[sys.argv.index("--min-duration") + 1])
    cdir = os.path.join(ROOT, "cities", slug)
    data = json.load(open(os.path.join(cdir, "data.json"), encoding="utf-8"))
    final = os.path.join(ROOT, data["out_name"])
    checks = []
    ok = lambda name, good, detail="": checks.append((name, good, detail))

    if not os.path.exists(final):
        ok("成片存在", False, final)
        report(checks, cdir)
        return
    fmt = probe(final, "format=duration,bit_rate")["format"]
    dur = float(fmt["duration"])
    ok("时长 ≥ %.0fs" % min_dur, dur >= min_dur, f"{dur:.1f}s")
    st = probe(final, "stream=codec_name,width,height,r_frame_rate,codec_type")["streams"]
    v = [s for s in st if s["codec_type"] == "video"]
    a = [s for s in st if s["codec_type"] == "audio"]
    ok("视频流 1920×1080@30 h264", bool(v) and v[0]["width"] == 1920
       and v[0]["height"] == 1080 and abs(eval(v[0]["r_frame_rate"]) - FPS) < 1
       and v[0]["codec_name"] == "h264", str(v[0] if v else None))
    ok("音轨存在(aac)", bool(a) and a[0]["codec_name"] == "aac", str(a[0] if a else None))

    # 音量
    vol = subprocess.run(["ffmpeg", "-i", final, "-af", "volumedetect", "-vn",
                          "-f", "null", "-"], capture_output=True, text=True).stderr
    import re
    mean = re.search(r"mean_volume: ([-\d.]+) dB", vol)
    peak = re.search(r"max_volume: ([-\d.]+) dB", vol)
    mv = float(mean.group(1)) if mean else 0
    pk = float(peak.group(1)) if peak else 0
    ok("响度:mean 在 -22~-14 dB", -22 <= mv <= -14, f"mean {mv}")
    ok("峰值 ≤ -0.5 dB(无削波)", pk <= -0.5, f"peak {pk}")

    # 旁白覆盖
    man_p = os.path.join(cdir, "vo", "manifest.json")
    if os.path.exists(man_p):
        man = json.load(open(man_p, encoding="utf-8"))
        n_lines = len(man)
        n_caps = sum(len(c.get("captions", [])) for c in data["chapters"])
        ok(f"旁白句数 = 字幕条数({n_caps})", n_lines == n_caps, f"{n_lines}/{n_caps}")
        overs = [k for k, v in man.items() if v["dur"] - v["win"] > 0.5]
        ok("超窗>0.5s 的旁白句 ≤ 2", len(overs) <= 2, str(overs))
    else:
        ok("旁白 manifest 存在", False, man_p)

    # CREDITS
    cr_p = os.path.join(ROOT, "CREDITS.md")
    ok("CREDITS.md 存在", os.path.exists(cr_p), cr_p)
    if os.path.exists(cr_p):
        s = open(cr_p, encoding="utf-8").read()
        missing = []
        picks_p = os.path.join(cdir, "picks.json")
        if os.path.exists(picks_p):
            picks = json.load(open(picks_p, encoding="utf-8"))
            meta_p = os.path.join(cdir, "assets", "raw", "meta.json")
            meta = json.load(open(meta_p, encoding="utf-8")) if os.path.exists(meta_p) else {}
            for k in sorted(set(picks.values())):
                if k in meta and meta[k]["title"][:40] not in s:
                    missing.append(k)
        ok("CREDITS 覆盖全部已用照片", not missing, str(missing))

    # 联系表(网格随时长自适应,短片不留空格)
    sheet = os.path.join(cdir, "out", "qc_contact.png")
    ncells = max(1, int(dur // 4))
    cols = min(6, max(1, int(math.sqrt(ncells * 1.8))))
    rows = max(1, -(-ncells // cols))
    subprocess.run(["ffmpeg", "-y", "-loglevel", "error", "-i", final,
                    "-vf", f"fps=1/4,scale=384:-1,tile={cols}x{rows}",
                    "-frames:v", "1", sheet], check=True)
    ok("联系表已生成(请目检)", True, sheet)

    # 封面
    cov = os.path.join(cdir, "cover.png")
    if os.path.exists(cov):
        ci = probe(cov, "stream=width,height")["streams"][0]
        ok("封面 1920×1080", ci["width"] == 1920 and ci["height"] == 1080,
           f'{ci["width"]}x{ci["height"]}')
    else:
        ok("封面存在", False, cov)

    report(checks, cdir)


def report(checks, cdir):
    print("=" * 56)
    npass = 0
    for name, good, detail in checks:
        mark = "PASS" if good else "FAIL"
        npass += good
        print(f"[{mark}] {name}" + (f"   ({detail})" if detail else ""))
    print(f"= {npass}/{len(checks)} PASS  (联系表: {os.path.join(cdir, 'out', 'qc_contact.png')})")
    sys.exit(0 if npass == len(checks) else 1)


if __name__ == "__main__":
    main()
