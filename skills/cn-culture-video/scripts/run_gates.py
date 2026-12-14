# -*- coding: utf-8 -*-
"""全闸门 runner：把质量门里可机器判的部分一次跑完，出一张总表。

为什么需要：每道闸门都有退出码了，但**没人会手动挨个跑十几条命令**——
漏跑一道就等于那道门不存在（实测旧片 8/12 出画布、11/12 字幕不同步，
根因都是「修复落地后没人回头跑闸门、也没人重渲」）。

★ 失败要分级，否则闸门会变成噪声、全红就没人看了：
  【阻塞】     本次交付的片子（不在 _legacy_films.json 里）出了问题 → 退出码 1
  【历史遗留】 已交付且冻结的旧片的既有问题 → 如实显示，**不阻塞**新片交付
  素材体检另分两级（坑 #38 提出的口径）：
  【入库门】  素材库里 FAIL 的图（收素材阶段就该拦住）
  【交付门】  FAIL 的图**真的进了成片** → 这才是交付阻塞项
  → 判定「是否入片」用 content/<id>.json 的 images/resolvedImages ∩ FAIL 列表。

用法:
  python scripts/run_gates.py            # 全跑
  python scripts/run_gates.py --quick    # 跳过耗时的 qc_assets 素材体检
退出码：0 = 无阻塞项；1 = 有阻塞项；2 = 环境不对
"""
import io
import json
import os
import re
import subprocess
import sys
import time

sys.stdout = io.TextIOWrapper(sys.stdout.buffer, encoding="utf-8")

ROOT = os.environ.get("CN_VIDEO_ROOT") or os.getcwd()
SCRIPTS = os.path.join(ROOT, "scripts")
LEGACY_FILE = os.path.join(ROOT, "assets", "reference", "_legacy_films.json")
QUICK = "--quick" in sys.argv
FAIL_RE = re.compile(r"^\s*\[FAIL\]\s*(.+?)\s*$")


def legacy_films():
    if not os.path.exists(LEGACY_FILE):
        return set()
    try:
        d = json.load(open(LEGACY_FILE, encoding="utf-8"))
        return set(d.get("films") or [])
    except Exception:
        return set()


LEGACY = legacy_films()


def script_path(name):
    p = os.path.join(SCRIPTS, name)
    if os.path.exists(p):
        return p
    return os.path.join(os.path.dirname(os.path.abspath(__file__)), name)


def run(name, args, timeout=1800):
    """跑一个闸门 → (name, returncode, 失败明细列表, 耗时)"""
    t0 = time.time()
    p = script_path(args[0])
    if not os.path.exists(p):
        print(f"[SKIP] {name}: 找不到 {args[0]}")
        return name, None, [], 0.0
    env = dict(os.environ)
    env.setdefault("CN_VIDEO_ROOT", ROOT)
    try:
        r = subprocess.run([sys.executable, p] + args[1:], capture_output=True, text=True,
                           encoding="utf-8", errors="replace", env=env, timeout=timeout)
    except subprocess.TimeoutExpired:
        print(f"[TIMEOUT] {name}")
        return name, 1, ["超时"], time.time() - t0
    out = (r.stdout or "") + (r.stderr or "")
    fails = []
    for line in out.splitlines():
        m = FAIL_RE.match(line)
        if m:
            fails.append(m.group(1))
    return name, r.returncode, fails, time.time() - t0


def used_images(vid):
    """该片真正用到的图（content json 的 images/resolvedImages）"""
    p = os.path.join(ROOT, "content", vid + ".json")
    if not os.path.exists(p):
        return set()
    try:
        d = json.load(open(p, encoding="utf-8"))
    except Exception:
        return set()
    out = set()
    for pg in d.get("pages", []):
        for key in ("resolvedImages", "images"):
            for im in pg.get(key) or []:
                if im:
                    out.add(os.path.normpath(os.path.join(ROOT, str(im).replace("/", os.sep))))
    return out


def report(name, rc, fails, level="阻塞"):
    tag = {"阻塞": "FAIL", "历史遗留": "遗留", "入库门": "入库", "交付门": "交付"}[level]
    print(f"[{tag}] {name}  ({rc})")
    for f in fails[:6]:
        print("        " + f[:150])
    if len(fails) > 6:
        print(f"        …… 另有 {len(fails) - 6} 条")


def main():
    themes = sorted(f[:-len(".src.json")] for f in os.listdir(os.path.join(ROOT, "content"))
                    if f.endswith(".src.json"))
    blocking, legacy_items = [], []

    # —— 全局闸门（不分片）——
    for name, args in (("env_probe", ["env_probe.py"]),
                       ("分块一致性+接线审计", ["test_chunk_consistency.py"]),
                       ("内容一致性+新鲜度", ["check_consistency.py"]),
                       ("许可审计", ["audit_license.py"]),
                       ("署名义务", ["check_attribution.py"])):
        n, rc, fails, dt = run(name, args)
        if rc == 0:
            print(f"[PASS] {name}  ({dt:.0f}s)")
        else:
            report(name, rc, fails)
            blocking.append((name, rc))

    # —— 封面质检 ——
    n, rc, fails, dt = run("封面质检", ["qc_covers.py"])
    if rc == 0:
        print(f"[PASS] {n}  ({dt:.0f}s)")
    else:
        legacy_covers = [f for f in fails if any(v in f for v in LEGACY)]
        block_covers = [f for f in fails if f not in legacy_covers]
        if legacy_covers:
            legacy_items.append((n, legacy_covers))
            report(n, 1, legacy_covers, "历史遗留")
        if block_covers:
            report(n + "（本次交付）", 1, block_covers)
            blocking.append((n, 1))

    # —— 素材体检（分入库门 / 交付门）——
    if not QUICK:
        for t in themes:
            n, rc, fails, dt = run(f"素材体检 {t}", ["qc_assets.py", t])
            if rc == 0:
                print(f"[PASS] {n}  ({dt:.0f}s)")
                continue
            used = used_images(t)
            in_film = [f for f in fails
                       if os.path.normpath(os.path.join(ROOT, f)) in used]
            lib_only = [f for f in fails if f not in in_film]
            if t in LEGACY:
                legacy_items.append((n, fails))
                report(n, 1, fails, "历史遗留")
                continue
            if in_film:
                report(n + "（交付门）", 1, in_film, "交付门")
                blocking.append((n, 1))
            else:
                legacy_items.append((n + "（入库门，未入片）", lib_only))
                report(n, 1, lib_only, "入库门")

    # —— 内容预检 ——
    for t in themes:
        n, rc, fails, dt = run(f"内容预检 {t}", ["check_content.py", t])
        if rc == 0:
            print(f"[PASS] {n}  ({dt:.0f}s)")
            continue
        if t in LEGACY:
            legacy_items.append((n, fails))
            report(n, 1, fails, "历史遗留")
        else:
            report(n, 1, fails)
            blocking.append((n, 1))

    print()
    print("=" * 60)
    print(f"阻塞项 {len(blocking)} · 历史遗留 {len(legacy_items)}")
    for name, rc in blocking:
        print(f"  ✗ [阻塞] {name}")
    for name, fails in legacy_items:
        print(f"  · [遗留] {name}（{len(fails)} 条，已交付旧片，按决定不改动）")
    print("=" * 60)
    if blocking:
        print("结论: ✗ 有阻塞项——先修再交付")
        return 1
    print("结论: ✓ 无阻塞项" + (f"（另有 {len(legacy_items)} 组历史遗留，不阻塞）" if legacy_items else ""))
    return 0


if __name__ == "__main__":
    sys.exit(main())
