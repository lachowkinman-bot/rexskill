# -*- coding: utf-8 -*-
"""许可审计与台账对齐：确保素材库只含项目允许的许可（PD / CC0 / CC BY）。
★ ShareAlike / NC / ND 一律不允许——采集器的许可过滤曾因子串匹配把 CC BY-SA 放进来，
  本脚本用于事后审计与清理。
★ 台账事故教训（手册 §5）：任何触碰共享台账的操作前先备份。本脚本自动备份。

★ 本脚本现在会区分**两种证据强度**（坑 #38）：
    文件级：台账条目有具体许可 + artist + url  → 可逐条回溯
    批次级：许可字段是聚合声明（如「PD / CC0 / CC BY（收集时经 collect 脚本许可过滤核验）」）
            → 只能证明**采集时**过滤过，不能证明**这一张**图可自由使用
  以前只输出「OK」，读起来像「544 张逐张验过」，口径要下调一档。

★ 新增：孤儿图检查（磁盘上有、台账里没有 → 许可不可知），
  以及失败退出码（以前查出违规也返回 0，自动化流水线会判「通过」，坑 #39）。

用法:
    python scripts/audit_license.py                      # 审计（退出码 1 = 有违规）
    python scripts/audit_license.py --cmd                # 打印违规素材的 rm -- 删除命令（不执行）
    python scripts/audit_license.py --sync                # 对齐台账：移除磁盘上已不存在的条目
    python scripts/audit_license.py --theme ciqi          # 限定主题
"""
import json
import sys
import io
import os
import glob
import shutil
import datetime
import collections

sys.stdout = io.TextIOWrapper(sys.stdout.buffer, encoding="utf-8")


def resolve_root():
    """项目根：CN_VIDEO_ROOT → 脚本位置反推 → 当前工作目录。"""
    env = os.environ.get("CN_VIDEO_ROOT")
    if env:
        return os.path.abspath(env)
    here = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
    if os.path.isdir(os.path.join(here, "assets", "reference")):
        return here
    return os.getcwd()


ROOT = resolve_root()
LEDGER = os.path.join(ROOT, "assets", "reference", "_metadata.jsonl")
REF = os.path.join(ROOT, "assets", "reference")

# 项目允许：PD / CC0 / CC BY（需署名）。ShareAlike / NC / ND 一律不允许。
BLOCKED_PATTERNS = ("by-sa", "by-nc", "by-nd", "nc-", "-nd", "fair use", "non-free")
# 批次级聚合声明（不是文件级许可判定）
AGGREGATE_MARK = "（收集时经"


def classify(lic: str) -> str:
    s = (lic or "").lower()
    for p in BLOCKED_PATTERNS:
        if p in s:
            return "BLOCKED"
    if "cc0" in s or "public domain" in s or s.startswith("pd-"):
        return "OK"
    if "cc by" in s:
        return "OK"
    return "UNKNOWN"


def evidence_of(row):
    """证据强度：file-level（可逐条回溯） / batch-level（批次声明）。"""
    lic = row.get("license") or ""
    if AGGREGATE_MARK in lic or "经 collect" in lic:
        return "batch"
    if lic and row.get("artist") and row.get("url"):
        return "file"
    if lic:
        return "file"
    return "none"


def main():
    args = sys.argv[1:]
    want_cmd = "--cmd" in args
    want_sync = "--sync" in args
    theme = None
    if "--theme" in args:
        theme = args[args.index("--theme") + 1]
    if not os.path.exists(LEDGER):
        print(f"✗ 找不到台账 {LEDGER}")
        print("  → 设 CN_VIDEO_ROOT=<内容项目根>，或在本项目根目录下运行")
        return 2

    rows = [json.loads(l) for l in open(LEDGER, encoding="utf-8") if l.strip()]
    cnt = collections.Counter()
    per_theme = collections.defaultdict(collections.Counter)
    bad = []
    ev = collections.Counter()
    for r in rows:
        t = r.get("theme", "?")
        st = classify(r.get("license", ""))
        cnt[st] += 1
        per_theme[t][st] += 1
        ev[evidence_of(r)] += 1
        if st in ("BLOCKED", "UNKNOWN") and (theme is None or t == theme):
            bad.append(r)

    print("== 许可分布（全库）==")
    for k, v in cnt.most_common():
        print(f"  {v:4d}  {k}")
    print("\n== 分主题 ==")
    for t in sorted(per_theme):
        c = per_theme[t]
        print(f"  {t:15s} 共{sum(c.values()):4d}  合格{c['OK']:4d}  禁止{c['BLOCKED']:3d}  未知{c['UNKNOWN']:3d}")

    print("\n== 证据强度（口径要下调一档，别把「审计绿」读成「逐张验过」）==")
    print(f"  {ev['file']:4d}  文件级：具体许可 + artist + url，可逐条回溯")
    print(f"  {ev['batch']:4d}  批次级：许可字段是采集期聚合声明，只能证明采集时过滤过")
    if ev["batch"]:
        print("  ⚠ 批次级条目若要用于成片，应回源逐张核对许可与作者")
    if ev["file"]:
        ccby = [r for r in rows if "cc by" in (r.get("license") or "").lower()
                and evidence_of(r) == "file"]
        if ccby:
            print(f"\n== 需署名的 CC BY 素材（文件级）{len(ccby)} 张 ==")
            for r in ccby[:20]:
                print(f"  {r.get('file')}  |  {r.get('artist')}  |  {r.get('license')}")
            if len(ccby) > 20:
                print(f"  ... 另有 {len(ccby) - 20} 张")

    # 孤儿图：磁盘上有、台账里没有 → 许可不可知
    on_disk = set()
    for ext in ("*.jpg", "*.jpeg", "*.png", "*.webp"):
        for p in glob.glob(os.path.join(REF, "**", ext), recursive=True):
            on_disk.add(os.path.normpath(p))
    in_ledger = set(os.path.normpath(os.path.join(ROOT, (r.get("file") or "").replace("/", os.sep)))
                    for r in rows)
    orphans = sorted(on_disk - in_ledger)
    print(f"\n== 孤儿图（磁盘有、台账无 → 许可不可知）{len(orphans)} 张 ==")
    for p in orphans[:20]:
        print("  " + os.path.relpath(p, ROOT))
    if len(orphans) > 20:
        print(f"  ... 另有 {len(orphans) - 20} 张")

    if bad:
        print(f"\n== 许可不允许/未知的 {len(bad)} 条 ==")
        for r in bad[:80]:
            print(f"  {r.get('file')}  |  {r.get('license')}  |  {str(r.get('title'))[:64]}")
        if len(bad) > 80:
            print(f"  ... 另有 {len(bad) - 80} 条")

    if want_cmd:
        paths = [r.get("file", "").replace("/", "\\") for r in bad if r.get("file")]
        if not paths:
            print("\n无需删除。")
            return 0
        print("\n== 请执行下面这条命令完成删除（可恢复删除通道）==")
        print('rm -- "' + '" "'.join(paths) + '"')
        return 0

    if want_sync:
        stamp = datetime.date.today().isoformat()
        bak = os.path.join(REF, f"_metadata.jsonl.bak-{stamp}-sync")
        shutil.copy2(LEDGER, bak)
        print(f"\n台账已备份 → {bak}")
        keep, drop = [], []
        for r in rows:
            p = r.get("file", "").replace("/", os.sep)
            (keep if p and os.path.exists(os.path.join(ROOT, p)) else drop).append(r)
        if drop:
            with open(LEDGER, "w", encoding="utf-8", newline="\n") as fh:
                for r in keep:
                    fh.write(json.dumps(r, ensure_ascii=False) + "\n")
        print(f"台账 {len(rows)} → {len(keep)} 条（移除 {len(drop)} 条磁盘已不存在的记录）")
        for r in drop[:20]:
            print("  - " + r.get("file", "?"))
        if len(drop) > 20:
            print(f"  ... 另有 {len(drop) - 20} 条")
        return 0

    print()
    if bad:
        print(f"✗ 有 {len(bad)} 条许可不允许/未知 —— 必须剔除后重采")
    else:
        print("✓ 无违规许可素材")
    if orphans:
        print(f"✗ 有 {len(orphans)} 张孤儿图（许可不可知）—— 入库前必须补台账条目")
    # 有孤儿图也算不通过：许可不可知的素材不能留在库里
    return 1 if (bad or orphans) else 0


if __name__ == "__main__":
    sys.exit(main())
