# -*- coding: utf-8 -*-
"""mix16.py — 批量旁白+混音队列
用法: python engine/mix16.py [slug ...]  # 无参=全部(成片存在的城)
每城: voice16.py <slug> (TTS,缓存) → mix_voice.py <slug> (闪避混音mux)
"""
import os, subprocess, sys

ROOT = os.environ.get("CITY_INTRO_ROOT", os.path.dirname(os.path.dirname(os.path.abspath(__file__))))
ENG = os.environ.get("CITY_INTRO_ENGINE", os.path.dirname(os.path.abspath(__file__)))
PY = os.environ.get("CITY_INTRO_PYTHON", sys.executable or "python")
NEW = ["fuzhou", "xiamen", "nanchang", "jingdezhen", "wuyuan", "jinggangshan",
       "jiangan", "guangzhou", "dongguan", "huizhou", "shunde", "fangchenggang",
       "changsha", "hongkong", "macao", "linquan"]


def run(slug):
    env = dict(os.environ, CITY_INTRO_ROOT=ROOT, PYTHONIOENCODING="utf-8")
    for script, args in ((os.path.join(ROOT, "engine", "voice16.py"), [slug]),
                         ("mix_voice.py", [slug])):
        log = open(os.path.join(ROOT, f"mix16_{slug}.log"), "w", encoding="utf-8")
        r = subprocess.run([PY, script] + args, cwd=ENG, env=env,
                           stdout=log, stderr=subprocess.STDOUT, text=True)
        log.close()
        if r.returncode != 0:
            print(f"[{slug}] {os.path.basename(script)} FAIL (mix16_{slug}.log)", flush=True)
            return False
    print(f"[{slug}] voice+mix ok", flush=True)
    return True


if __name__ == "__main__":
    args = sys.argv[1:]
    slugs = args or [s for s in NEW
                     if os.path.exists(os.path.join(ROOT, "cities", s, "data.json"))]
    ok = [s for s in slugs if run(s)]
    print(f"MIX BATCH DONE ok={len(ok)}/{len(slugs)}", flush=True)
