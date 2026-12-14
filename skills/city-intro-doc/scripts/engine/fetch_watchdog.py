# -*- coding: utf-8 -*-
"""fetch_watchdog.py — 滚动素材抓取调度
每 60s 扫描: wishlist.json 已交付 且 (osm_buildings.json 缺 或 meta.json 照片<10张)
且该城未在跑 → 启动 fetch16.py, 最多 2 个并发 fetch 进程。
写状态到 engine/fetch_state.json; 日志 append 到 fetch16_<slug>.log
Ctrl-C 或所有城完成即退出。
"""
import json, os, subprocess, sys, time

ROOT = os.environ.get("CITY_INTRO_ROOT", os.path.dirname(os.path.dirname(os.path.abspath(__file__))))
ENG = os.environ.get("CITY_INTRO_ENGINE", os.path.dirname(os.path.abspath(__file__)))
PY = os.environ.get("CITY_INTRO_PYTHON", sys.executable or "python")
NEW = ["fuzhou", "xiamen", "nanchang", "jingdezhen", "wuyuan", "jinggangshan",
       "jiangan", "guangzhou", "dongguan", "huizhou", "shunde", "fangchenggang",
       "changsha", "hongkong", "macao", "linquan"]
STATE = os.path.join(ENG, "fetch_state.json")
MAXPAR = 2


def city_done(slug):
    a = os.path.join(ROOT, "cities", slug, "assets")
    osm = os.path.join(a, "osm_buildings.json")
    meta = os.path.join(a, "raw", "meta.json")
    if not os.path.exists(osm):
        return False
    if os.path.exists(meta):
        try:
            n = len(json.load(open(meta, encoding="utf-8")))
        except Exception:
            n = 0
        return n >= 10
    return False


def city_ready(slug):
    return os.path.exists(os.path.join(ROOT, "cities", slug, "wishlist.json"))


def load_state():
    try:
        return json.load(open(STATE, encoding="utf-8"))
    except Exception:
        return {}


def save_state(st):
    json.dump(st, open(STATE, "w", encoding="utf-8"), ensure_ascii=False, indent=1)


def main():
    st = load_state()  # slug -> "running"|"done"|"retry"|"failed"
    procs = {}
    t0 = {}
    while True:
        # reap / timeout
        for slug in list(procs):
            if procs[slug].poll() is not None:
                code = procs[slug].returncode
                osm_ok = os.path.exists(os.path.join(
                    ROOT, "cities", slug, "assets", "osm_buildings.json"))
                if code == 0 and osm_ok:
                    st[slug] = "done"
                    print(f"[watchdog] {slug} fetch finished code={code}", flush=True)
                else:
                    st[slug] = "retry" if st.get(slug) != "retry" else "failed"
                    print(f"[watchdog] {slug} fetch incomplete code={code} state={st[slug]}", flush=True)
                del procs[slug]
                save_state(st)
            elif time.time() - t0[slug] > 2400:
                procs[slug].kill()
                st[slug] = "retry" if st.get(slug) != "retry" else "failed"
                print(f"[watchdog] {slug} fetch TIMEOUT(40min) killed", flush=True)
                del procs[slug]
                save_state(st)
        # dispatch
        running = len(procs) + sum(1 for s in NEW if st.get(s) == "running")
        for slug in NEW:
            if running >= MAXPAR:
                break
            if st.get(slug) in ("done", "running"):
                continue
            if st.get(slug) == "failed":
                continue
            if city_done(slug):
                st[slug] = "done"; save_state(st); continue
            if not city_ready(slug):
                continue
            log = open(os.path.join(ROOT, f"fetch16_{slug}.log"), "a", encoding="utf-8")
            env = dict(os.environ, CITY_INTRO_ROOT=ROOT,
                       PYTHONIOENCODING="utf-8")
            procs[slug] = subprocess.Popen(
                [PY, os.path.join(ENG, "fetch16.py"), slug],
                stdout=log, stderr=subprocess.STDOUT, env=env)
            t0[slug] = time.time()
            st[slug] = "running"
            running += 1
            print(f"[watchdog] launched fetch {slug}", flush=True)
            save_state(st)
        if all(st.get(s) in ("done", "failed") for s in NEW):
            print("[watchdog] ALL DONE", flush=True)
            break
        time.sleep(60)


if __name__ == "__main__":
    main()
