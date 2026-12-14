# -*- coding: utf-8 -*-
"""manual_chain.py — 手动全链: build→qc→voice16→mix_voice (watchdog不可用时的替代)
用法: python engine/manual_chain.py <slug> [<slug> ...]
状态写 engine/manual_state.json
"""
import json, os, subprocess, sys, traceback

ROOT = os.environ.get("CITY_INTRO_ROOT", os.path.dirname(os.path.dirname(os.path.abspath(__file__))))
ENG = os.environ.get("CITY_INTRO_ENGINE", os.path.dirname(os.path.abspath(__file__)))
PY = os.environ.get("CITY_INTRO_PYTHON", sys.executable or "python")
STATE = os.path.join(ROOT, "engine", "manual_state.json")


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


def chain(slug):
    st = {}
    try:
        st = json.load(open(STATE, encoding="utf-8"))
    except Exception:
        pass
    d = json.load(open(os.path.join(ROOT, "cities", slug, "data.json"), encoding="utf-8"))
    final = os.path.join(ROOT, d["out_name"])
    if os.path.exists(final):
        print(f"[manual] {slug}: final exists, skip build", flush=True)
    else:
        print(f"[manual] build {slug}", flush=True)
        ok = sh("build.py", [slug], os.path.join(ROOT, f"build16_{slug}.log"))
        if not ok:
            st[slug] = "build_failed"; json.dump(st, open(STATE, "w", encoding="utf-8"))
            print(f"[manual] {slug} BUILD FAIL", flush=True); return
    st[slug] = "built"; json.dump(st, open(STATE, "w", encoding="utf-8"))
    sh("qc.py", [slug, "--min-duration", "240"], os.path.join(ROOT, f"qc16_{slug}.log"))
    print(f"[manual] voice {slug}", flush=True)
    ok = sh(os.path.join(ROOT, "engine", "voice16.py"), [slug],
            os.path.join(ROOT, f"mix16_{slug}.log"), timeout=3600)
    if ok:
        ok = sh("mix_voice.py", [slug], os.path.join(ROOT, f"mix16_{slug}.log"), timeout=1800)
    st[slug] = "voiced" if ok else "mix_failed"
    json.dump(st, open(STATE, "w", encoding="utf-8"))
    print(f"[manual] {slug} -> {st[slug]}", flush=True)


if __name__ == "__main__":
    for slug in sys.argv[1:]:
        chain(slug)
    print("MANUAL CHAIN DONE", flush=True)
