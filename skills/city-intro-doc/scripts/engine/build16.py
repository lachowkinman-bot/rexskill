# -*- coding: utf-8 -*-
"""build16.py — 逐城渲染+质检队列(城间串行,章内并行由 build.py 自带)
用法: python engine/build16.py [slug ...]   # 无参=全部就绪的城(有picks.json且data非骨架)
日志: 根目录 build16_<slug>.log
"""
import json, os, subprocess, sys

ROOT = os.environ.get("CITY_INTRO_ROOT", os.path.dirname(os.path.dirname(os.path.abspath(__file__))))
ENG = os.environ.get("CITY_INTRO_ENGINE", os.path.dirname(os.path.abspath(__file__)))
PY = os.environ.get("CITY_INTRO_PYTHON", sys.executable or "python")
NEW = ["fuzhou", "xiamen", "nanchang", "jingdezhen", "wuyuan", "jinggangshan",
       "jiangan", "guangzhou", "dongguan", "huizhou", "shunde", "fangchenggang",
       "changsha", "hongkong", "macao", "linquan"]


def ready(slug):
    dj = os.path.join(ROOT, "cities", slug, "data.json")
    pk = os.path.join(ROOT, "cities", slug, "picks.json")
    if not (os.path.exists(dj) and os.path.exists(pk)):
        return False
    d = json.load(open(dj, encoding="utf-8"))
    chs = d.get("chapters", [])
    if len(chs) < 26:
        return False
    todo = any("TODO" in json.dumps(c, ensure_ascii=False) for c in chs)
    return not todo


def run(slug, do_qc=True):
    env = dict(os.environ, CITY_INTRO_ROOT=ROOT)
    log = open(os.path.join(ROOT, f"build16_{slug}.log"), "w", encoding="utf-8")
    r = subprocess.run([PY, "build.py", slug], cwd=ENG, env=env,
                       stdout=log, stderr=subprocess.STDOUT, text=True)
    log.close()
    if r.returncode != 0:
        print(f"[{slug}] BUILD FAIL (see build16_{slug}.log)", flush=True)
        return False
    print(f"[{slug}] build ok", flush=True)
    if do_qc:
        q = subprocess.run([PY, "qc.py", slug, "--min-duration", "240"], cwd=ENG, env=env,
                           capture_output=True, text=True, encoding="utf-8", errors="replace")
        tail = (q.stdout or q.stderr).strip().splitlines()
        verdict = [l for l in tail if l.startswith(("PASS", "FAIL"))] or tail[-3:]
        print(f"[{slug}] qc: " + " | ".join(verdict), flush=True)
    return True


if __name__ == "__main__":
    args = sys.argv[1:]
    slugs = args or [s for s in NEW if ready(s)]
    print("queue:", slugs, flush=True)
    ok = [s for s in slugs if run(s)]
    print(f"BATCH DONE ok={len(ok)}/{len(slugs)}", flush=True)
