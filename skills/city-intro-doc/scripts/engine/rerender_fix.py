# -*- coding: utf-8 -*-
"""rerender_fix.py — 越界横纹修复一键重渲(2026-10-26 沉淀)
流程: build.py --only <越界章> → voice16.py(vo缓存复用) → mix_voice.py →
      删 *_纯音乐版.mp4(v2 不含纯音乐版) → ffprobe 验证成片可读。
用法: python engine/rerender_fix.py <slug> --only 0,1,3,12
"""
import json, os, subprocess, sys

ROOT = os.environ.get("CITY_INTRO_ROOT", os.path.dirname(os.path.dirname(os.path.abspath(__file__))))
ENG = os.environ.get("CITY_INTRO_ENGINE", os.path.dirname(os.path.abspath(__file__)))
PY = os.environ.get("CITY_INTRO_PYTHON", sys.executable or "python")


def sh(script, args, logfile, cwd=ENG, timeout=None):
    log = open(logfile, "a", encoding="utf-8")
    env = dict(os.environ, CITY_INTRO_ROOT=ROOT, PYTHONIOENCODING="utf-8")
    try:
        r = subprocess.run([PY, script] + args, cwd=cwd, env=env,
                           stdout=log, stderr=subprocess.STDOUT, timeout=timeout)
        return r.returncode == 0
    except subprocess.TimeoutExpired:
        print(f"TIMEOUT {script} {args}", flush=True)
        return False
    finally:
        log.close()


def main():
    slug = sys.argv[1]
    only = sys.argv[sys.argv.index("--only") + 1] if "--only" in sys.argv else ""
    d = json.load(open(os.path.join(ROOT, "cities", slug, "data.json"), encoding="utf-8"))
    out = os.path.join(ROOT, d["out_name"])
    pure = out.replace(".mp4", "_纯音乐版.mp4")

    if only:
        print(f"[rf] build {slug} --only {only}", flush=True)
        if not sh("build.py", [slug, "--only", only], os.path.join(ROOT, f"rf16_{slug}.log"),
                  timeout=3600):
            print(f"[rf] {slug} BUILD FAIL", flush=True); sys.exit(2)
    else:
        print(f"[rf] build {slug} (full)", flush=True)
        if not sh("build.py", [slug], os.path.join(ROOT, f"rf16_{slug}.log"), timeout=3600):
            print(f"[rf] {slug} BUILD FAIL", flush=True); sys.exit(2)

    print(f"[rf] voice {slug}", flush=True)
    ok = sh(os.path.join(ROOT, "engine", "voice16.py"), [slug],
            os.path.join(ROOT, f"rf16_{slug}.log"), timeout=3600)
    if ok:
        ok = sh("mix_voice.py", [slug], os.path.join(ROOT, f"rf16_{slug}.log"), timeout=1800)
    if not ok:
        print(f"[rf] {slug} VOICE/MIX FAIL", flush=True); sys.exit(3)
    if os.path.exists(pure):
        os.remove(pure)
        print(f"[rf] removed pure-music {os.path.basename(pure)}", flush=True)
    dur = subprocess.run(["ffprobe", "-v", "error", "-show_entries", "format=duration",
                          "-of", "default=nw=1:nk=1", out], capture_output=True, text=True)
    if dur.returncode != 0 or not dur.stdout.strip():
        print(f"[rf] {slug} FINAL CORRUPT (moov missing) — rerun mix_voice.py", flush=True)
        sys.exit(4)
    print(f"[rf] {slug} OK {float(dur.stdout.strip()):.1f}s", flush=True)


if __name__ == "__main__":
    main()
