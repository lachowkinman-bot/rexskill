# -*- coding: utf-8 -*-
"""rebuild_photos.py — picks键修复后的photo章重渲+重拼+重混
用法: python engine/rebuild_photos.py <slug> [<slug> ...]
每城: 找受影响章(photo模式或含cards)+缺失段 → build.py --only → mix_voice
串行逐城。日志: rebuild_<slug>.log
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


def rebuild(slug):
    d = json.load(open(os.path.join(ROOT, "cities", slug, "data.json"), encoding="utf-8"))
    affected, missing = [], []
    for c in d["chapters"]:
        if c["mode"] == "photo" or c.get("cards"):
            affected.append(c["idx"])
        seg = os.path.join(ROOT, "cities", slug, "out", "seg", f"c{c['idx']:02d}.mp4")
        if not os.path.exists(seg):
            missing.append(c["idx"])
    idxs = sorted(set(affected) | set(missing))
    print(f"[rebuild] {slug}: affected={len(affected)} missing={missing} -> rerender {len(idxs)} segs", flush=True)
    ok = sh("build.py", [slug, "--only", ",".join(map(str, idxs))],
            os.path.join(ROOT, f"rebuild_{slug}.log"))
    if not ok:
        print(f"[rebuild] {slug} BUILD FAIL", flush=True)
        return False
    vo = os.path.join(ROOT, "cities", slug, "vo", "manifest.json")
    if os.path.exists(vo):
        ok = sh("mix_voice.py", [slug], os.path.join(ROOT, f"rebuild_{slug}.log"), timeout=1800)
    print(f"[rebuild] {slug} -> {'ok' if ok else 'MIX FAIL'}", flush=True)
    return ok


if __name__ == "__main__":
    for slug in sys.argv[1:]:
        rebuild(slug)
    print("REBUILD DONE", flush=True)
