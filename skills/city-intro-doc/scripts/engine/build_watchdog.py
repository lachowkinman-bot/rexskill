# -*- coding: utf-8 -*-
"""build_watchdog.py — 渲染流水线调度(fetch完成+picks就绪 → build→qc→voice→mix)
每 90s 扫描;一次只跑一个城的 build(CPU 密集);voice+mix 在该城 build 后自动接续。
状态: engine/build_state.json  slug -> queued|building|built|voiced|failed
完成条件: <out_name> 成片存在 且 *_纯音乐版.mp4 存在
"""
import json, os, subprocess, sys, time

ROOT = os.environ.get("CITY_INTRO_ROOT", os.path.dirname(os.path.dirname(os.path.abspath(__file__))))
ENG = os.environ.get("CITY_INTRO_ENGINE", os.path.dirname(os.path.abspath(__file__)))
PY = os.environ.get("CITY_INTRO_PYTHON", sys.executable or "python")
NEW = ["fuzhou", "xiamen", "nanchang", "jingdezhen", "wuyuan", "jinggangshan",
       "jiangan", "guangzhou", "dongguan", "huizhou", "shunde", "fangchenggang",
       "changsha", "hongkong", "macao", "linquan", "nanping", "jiujiang", "shenzhen"]
STATE = os.path.join(ROOT, "engine", "build_state.json")


def data_ready(slug):
    dj = os.path.join(ROOT, "cities", slug, "data.json")
    if not os.path.exists(dj):
        return False
    d = json.load(open(dj, encoding="utf-8"))
    chs = d.get("chapters", [])
    return len(chs) >= 26 and not any("TODO" in json.dumps(c, ensure_ascii=False) for c in chs)


def fetch_ready(slug):
    a = os.path.join(ROOT, "cities", slug, "assets")
    return os.path.exists(os.path.join(a, "osm_buildings.json"))


def picks_ready(slug):
    return os.path.exists(os.path.join(ROOT, "cities", slug, "picks.json"))


def final_ok(slug):
    """v2 批:只认成片(不再要求 *_纯音乐版.mp4 存在),且 ffprobe 可读、时长≥240s。
    2026-10-26 沉淀(pitfalls 27):中断可能留下 moov 缺失半成品,文件存在≠可读。"""
    d = json.load(open(os.path.join(ROOT, "cities", slug, "data.json"), encoding="utf-8"))
    out = os.path.join(ROOT, d["out_name"])
    if not os.path.exists(out):
        return False
    try:
        r = subprocess.run(["ffprobe", "-v", "error", "-show_entries", "format=duration",
                            "-of", "default=nw=1:nk=1", out], capture_output=True, text=True,
                           timeout=60)
        return r.returncode == 0 and float(r.stdout.strip()) >= 240
    except Exception:
        return False


def load_state():
    try:
        return json.load(open(STATE, encoding="utf-8"))
    except Exception:
        return {}


def save_state(st):
    json.dump(st, open(STATE, "w", encoding="utf-8"), ensure_ascii=False, indent=1)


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


def process(slug, st):
    st[slug] = "building"; save_state(st)
    print(f"[build_wd] build {slug}", flush=True)
    ok = sh("build.py", [slug], os.path.join(ROOT, f"build16_{slug}.log"))
    if not ok:
        st[f"{slug}#fails"] = st.get(f"{slug}#fails", 0) + 1
        st[slug] = "failed"; save_state(st)
        print(f"[build_wd] {slug} BUILD FAIL", flush=True)
        return
    st[slug] = "built"; save_state(st)
    sh("qc.py", [slug, "--min-duration", "240"], os.path.join(ROOT, f"qc16_{slug}.log"))
    print(f"[build_wd] voice {slug}", flush=True)
    ok = sh(os.path.join(ROOT, "engine", "voice16.py"), [slug],
            os.path.join(ROOT, f"mix16_{slug}.log"), timeout=3600)
    if ok:
        ok = sh("mix_voice.py", [slug], os.path.join(ROOT, f"mix16_{slug}.log"), timeout=1800)
    if not ok:
        st[f"{slug}#fails"] = st.get(f"{slug}#fails", 0) + 1
    st[slug] = "voiced" if ok else "mix_failed"; save_state(st)
    print(f"[build_wd] {slug} -> {st[slug]}", flush=True)
    # v2 批:成片不含纯音乐版。mix_voice 会把无旁白成片备份为 *_纯音乐版.mp4,
    # 此处在其生成后删除,只保留混音成片。
    if ok:
        try:
            _d = json.load(open(os.path.join(ROOT, "cities", slug, "data.json"),
                                encoding="utf-8"))
            _pure = os.path.join(ROOT, _d["out_name"].replace(".mp4", "_纯音乐版.mp4"))
            if os.path.exists(_pure):
                os.remove(_pure)
                print(f"[build_wd] removed pure-music {os.path.basename(_pure)}", flush=True)
        except Exception as _e:
            print(f"[build_wd] pure-music remove warn: {_e}", flush=True)


def main():
    st = load_state()
    while True:
        for slug in NEW:
            if final_ok(slug):
                if st.get(slug) != "voiced":
                    st[slug] = "voiced"; save_state(st)
                continue
            cur = st.get(slug)
            fails = st.get(f"{slug}#fails", 0)
            if cur == "building":
                continue
            if cur in ("voiced",):
                continue
            if fails >= 2:
                continue
            if data_ready(slug) and fetch_ready(slug) and picks_ready(slug):
                process(slug, st)
        if all(final_ok(s) for s in NEW):
            print("[build_wd] ALL DONE", flush=True)
            break
        time.sleep(90)


if __name__ == "__main__":
    main()
