# -*- coding: utf-8 -*-
"""署名义务检查：CC BY 素材必须在成片里能查到作者署名。

为什么需要（本项目实测，2026-10-26）：
  `audit_license.py` 只判**许可类型**能不能用，**完全不管署名有没有履行**。
  台账里 16 条是文件级 CC BY（其余 306 条只是采集期聚合声明），
  其中 3 张真的进了成片（瓷器史 ×2、玉器 ×1）——
  片尾只有一句集合级署名「数据与图片：Wikimedia Commons / Met Open Access 公版」，
  **没有点出这 3 张的作者**，而 CC BY 明确要求署名。

判定（每支片）：
  ① 成片实际用到的图（content json 的 images/resolvedImages ∩ 台账）
  ② 台账里是**文件级** CC BY 的 → 必须署名：片内 credit（image_credit / music_credit）
     里要能查到作者名 + 许可标识（如 "CC BY 4.0"）
  ③ 台账是**批次级**聚合声明的 → 只提示证据强度不足，不判 FAIL
  ④ BGM：music_credit 必须非空且带许可标识
  ⑤ 台账里作者名缺失（"anonymous" / 空 / "?"）的 → 提示无法署名，需回源补作者

用法:
  python scripts/check_attribution.py              # 全主题
  python scripts/check_attribution.py ciqi yuqi    # 指定主题
退出码：0 = 通过；1 = 有 FAIL

★ 已知例外机制：已交付成片若暂不重渲（如用户决定「旧片不补齐」），
  在 `assets/reference/_attribution_exceptions.json` 里登记该片 + 原因 + 日期，
  闸门会把它的署名缺口降级为 WARN 并打印原因——**例外要显式登记，不许静默放过**。
"""
import json
import os
import re
import sys
import io

sys.stdout = io.TextIOWrapper(sys.stdout.buffer, encoding="utf-8")


def resolve_root():
    env = os.environ.get("CN_VIDEO_ROOT")
    if env:
        return os.path.abspath(env)
    here = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
    if os.path.isdir(os.path.join(here, "content")):
        return here
    return os.getcwd()


ROOT = resolve_root()
LEDGER = os.path.join(ROOT, "assets", "reference", "_metadata.jsonl")
EXCEPTIONS = os.path.join(ROOT, "assets", "reference", "_attribution_exceptions.json")
AGGREGATE_MARK = "（收集时经"
CCBY_RE = re.compile(r"cc[\s-]?by(?![-\s]*sa)", re.I)
LICENSE_MARK = re.compile(r"CC[\s-]?BY\s*\d(\.\d)?", re.I)


def load_exceptions():
    """已登记的例外：vid → {reason, date, images}"""
    out = {}
    if not os.path.exists(EXCEPTIONS):
        return out
    try:
        d = json.load(open(EXCEPTIONS, encoding="utf-8"))
    except Exception:
        return out
    for e in d.get("exceptions") or []:
        if e.get("vid"):
            out[e["vid"]] = e
    return out


EXCEPTIONS_MAP = load_exceptions()


def load_ledger():
    by_file = {}
    if not os.path.exists(LEDGER):
        return by_file
    for line in open(LEDGER, encoding="utf-8"):
        line = line.strip()
        if not line:
            continue
        r = json.loads(line)
        lic = r.get("license") or ""
        p = os.path.normpath(os.path.join(ROOT, (r.get("file") or "").replace("/", os.sep)))
        by_file[p] = {
            "license": lic,
            "artist": (r.get("artist") or "").strip(),
            "batch": (AGGREGATE_MARK in lic) or ("经 collect" in lic),
            "title": r.get("title") or "",
        }
    return by_file


def used_images(data):
    out = set()
    for pg in data.get("pages", []):
        for key in ("resolvedImages", "images"):
            for im in pg.get(key) or []:
                if not im:
                    continue
                out.add(os.path.normpath(os.path.join(ROOT, str(im).replace("/", os.sep))))
    return out


def credits_of(data):
    """片内可查到的全部署名文本（顶层 image_credit + 各页 image_credit，通常写在片尾页）。"""
    parts = [data.get("music_credit") or "", data.get("image_credit") or ""]
    for pg in data.get("pages", []):
        if pg.get("image_credit"):
            parts.append(pg["image_credit"])
    return " ".join(parts)


def norm(s):
    return re.sub(r"\s+", "", (s or "")).lower()


def check_theme(vid, ledger):
    fails, warns = [], []
    cj = os.path.join(ROOT, "content", vid + ".json")
    if not os.path.exists(cj):
        return fails, warns
    data = json.load(open(cj, encoding="utf-8"))
    credit = credits_of(data)
    ncredit = norm(credit)

    # ④ BGM 署名
    mc = (data.get("music_credit") or "").strip()
    if not mc:
        fails.append("%s：music_credit 为空 —— BGM 是 CC BY，片尾必须署名" % vid)
    elif not LICENSE_MARK.search(mc) and "cc by" not in mc.lower():
        warns.append("%s：music_credit 没有许可标识，确认署名是否完整" % vid)

    used = used_images(data)
    hit_ccby, hit_batch, miss_author = [], 0, []
    exc = EXCEPTIONS_MAP.get(vid)
    for p in sorted(used):
        e = ledger.get(p)
        if not e:
            continue
        if e["batch"]:
            hit_batch += 1
            continue
        if not CCBY_RE.search(e["license"]):
            continue
        hit_ccby.append((p, e))
        artist = e["artist"]
        if not artist or artist in ("?", "-") or artist.lower().startswith("anonymous"):
            miss_author.append((p, e))
            continue
        if norm(artist) not in ncredit:
            msg = ("CC BY 素材未署名 —— %s（作者 %s，许可 %s）"
                   % (os.path.relpath(p, ROOT), artist, e["license"]))
            if exc:
                warns.append("%s：%s —— **已知例外**（%s；登记于 %s）"
                             % (vid, msg, exc.get("reason", "已登记例外"),
                                exc.get("date", "未标日期")))
            else:
                fails.append("%s：%s" % (vid, msg))
        elif not LICENSE_MARK.search(credit):
            fails.append("%s：署名里有作者但没有许可标识（应写明 CC BY x.x）" % vid)

    if hit_ccby:
        print(f"  {vid}：文件级 CC BY 入片 {len(hit_ccby)} 张 "
              f"（台账批次级声明另有 {hit_batch} 张，不判 FAIL）")
    if miss_author:
        for p, e in miss_author:
            warns.append("%s：CC BY 素材台账里没有作者名（%r）—— 无法署名，需回源补作者：%s"
                         % (vid, e["artist"], os.path.relpath(p, ROOT)))
    return fails, warns


def main():
    ids = [a for a in sys.argv[1:] if not a.startswith("--")]
    ledger = load_ledger()
    if not ledger:
        print("✗ 台账为空或读不到：", LEDGER)
        return 2
    if not ids:
        cdir = os.path.join(ROOT, "content")
        ids = sorted(f[:-len(".json")] for f in os.listdir(cdir)
                     if f.endswith(".json") and not f.endswith(".src.json"))
    total = 0
    for vid in ids:
        fails, warns = check_theme(vid, ledger)
        total += len(fails)
        print(f"== {vid}: ✗ {len(fails)} FAIL / ⚠ {len(warns)} WARN")
        for f in fails:
            print("  [FAIL]", f)
        for w in warns:
            print("  [WARN]", w)
    print()
    print("结论:", "存在 FAIL——补片内署名（content json 的 image_credit）后重渲" if total
          else "✓ 署名义务已履行")
    return 1 if total else 0


if __name__ == "__main__":
    sys.exit(main())
