# -*- coding: utf-8 -*-
"""内容一致性自动检查 + 成片新鲜度检查（把"人要靠眼力发现"的问题交给机器）。

四类内容检查（每支片逐页跑）：
  A. 陈旧音频：`<pageId>.mp3.sha1` 里的文案哈希 == 当前 src.json 文案哈希？（不等 = 改了词没重合成，坑 #29）
  B. 字幕 cue 漂移：`captionCues[].text` 是否等于 `chunkText(narration)`？（不等 = TS/Python 分块规则漂移，坑 #33）
  C. 数观口径：`facts` 的 value 与旁白里念出来的数字是否一致？（坑 #23 四舍五入打架）
  D. 图注/旁白作品名：caption 里的作品名是否出现在 narration 里？（两者不一会导致"画面说 A、嘴里念 B"）

新鲜度检查：
  E. 成片 mp4 的 mtime 是否晚于 `src/cn-culture/*.tsx` 与 `data/<id>.json`？
     早于 = 这支片是用旧组件渲的（引文左移出画布等缺陷仍在成片里，坑 #21）

用法:
  python scripts/check_consistency.py                # 全主题
  python scripts/check_consistency.py shanshui       # 指定主题
退出码：0 = 全部通过；1 = 有 FAIL
"""
import io
import json
import os
import re
import sys

ROOT = os.environ.get("CN_VIDEO_ROOT") or os.getcwd()
STUDIO = os.environ.get("CN_VIDEO_STUDIO") or ""  # 未设时新鲜度检查自动跳过（找不到组件文件即不比）

sys.path.insert(0, os.path.join(ROOT, "scripts"))
from make_narration import chunk_text, text_hash  # noqa: E402

# 中文数字 → 阿拉伯数字（用于数观口径比对）
CN_NUM = {"零": 0, "一": 1, "二": 2, "两": 2, "三": 3, "四": 4, "五": 5, "六": 6,
          "七": 7, "八": 8, "九": 9, "十": 10, "百": 100, "千": 1000, "万": 10000, "亿": 100000000,
          "〇": 0, "○": 0}
CN_RUN = re.compile(r"[零〇○一二两三四五六七八九十百千万亿]+")
# 「两米零六」这类口播尺度的写法：米 + 厘米
METRE_RUN = re.compile(r"([零〇○一二两三四五六七八九十百千万亿]+)米([零〇○一二两三四五六七八九十百千万亿]+)")
# 「六点四」这类小数读法
POINT_RUN = re.compile(r"([零〇○一二两三四五六七八九十百千万亿]+)点([零〇○一二两三四五六七八九十百千万亿]+)")


def cn_run_to_int(s):
    """中文数字串 → 整数（两米零六 → 206；一百三十 → 130；四万五千 → 45000；一九〇〇 → 1900）。"""
    s = s.strip()
    if not s:
        return None
    if s.isdigit():
        return int(s)
    # 逐位读法：「一九〇〇」= 1900（年）、「九九」= 99 —— 2/4 位且无单位字时按数字串读
    if len(s) in (2, 4) and not any(ch in "十百千万亿" for ch in s):
        v = 0
        for ch in s:
            if ch not in CN_NUM:
                return None
            v = v * 10 + CN_NUM[ch]
        return v
    # 万 / 亿 分节：四万五千 → 4*10000 + 5000
    total = 0
    for sec in re.split(r"(万|亿)", s):
        if sec in ("万", "亿"):
            total = (total or 1) * CN_NUM[sec]
            continue
        if not sec:
            continue
        part, cur, unit = 0, 0, 1
        for ch in sec:
            if ch not in CN_NUM:
                # 遇到「余/多/几/上」这类非数字后缀 → 收尾，返回已累计的值
                # （「六万余字」= 60000；「四万五千余」= 45000）
                return total + part + cur if (total or part or cur) else None
            v = CN_NUM[ch]
            if v >= 10:
                unit = v
                part += (cur or 1) * unit
                cur = 0
            else:
                cur = v
        total += part + cur
    return total


def cn_pair_to_int(s):
    """小数位读法：五八 → 58；九 → 9；零六 → 6（补零写法）。
    ★ 不能用 cn_run_to_int：「五八」在整数读法里是 5+8=8，但它在这里是 0.58 m。"""
    if not s:
        return None
    if any(ch in "十百千万亿" for ch in s):
        return cn_run_to_int(s)
    v = 0
    for ch in s:
        if ch not in CN_NUM:
            return None
        v = v * 10 + CN_NUM[ch]
    return v


def cn_to_int(s):
    """兼容旧接口：单一中文数字串转整数。"""
    return cn_run_to_int(s)


def numbers_in_narration(text):
    """抽出旁白里出现的所有数值（阿拉伯数字 + 中文数字 + 「X米Y」复合写法）。"""
    out = set()
    for m in re.findall(r"\d+(?:\.\d+)?", text):
        out.add(float(m))
    # 先处理「两米零六」「十一米九」「一米五八」这类复合写法（米前 + 米后）
    # ★ 中文「X米Y」有三种读法，不能只按一种算（否则数观口径检查会误报）：
    #   零X（补零）→ 厘米位：两米零六 = 206 cm
    #   单字 X     → 米的小数位：十一米九 = 11.9 m = 1190 cm
    #   两位 X     → 厘米位：一米五八 = 1.58 m = 158 cm
    #   三个读法都放进候选集，数观 value 按单位对上任意一个即可。
    for m, cm in METRE_RUN.findall(text):
        mm = cn_run_to_int(m)
        cc = cn_pair_to_int(cm) if cm else None
        if mm is None:
            continue
        if cm.startswith("零"):          # 零X = 厘米位
            tail = cc or 0
            out.add(mm * 100.0 + tail)
            out.add(mm + tail / 100.0)
        elif len(cm) == 1:               # 单字 = 米的小数位
            tail = cc or 0
            out.add(mm * 100.0 + tail * 10)
            out.add(mm + tail / 10.0)
        else:                            # 两位 = 厘米位（1.58 m → 158 cm）
            tail = cc or 0
            out.add(mm * 100.0 + tail)
            out.add(mm + tail / 100.0)
    # 小数读法：「六点四」→ 6.4
    for m, frac in POINT_RUN.findall(text):
        mm = cn_run_to_int(m)
        ff = cn_pair_to_int(frac)
        if mm is None or ff is None:
            continue
        out.add(mm + ff / 10.0)
    # 再处理剩余的孤立中文数字
    rest = METRE_RUN.sub(" ", POINT_RUN.sub(" ", text))
    for run in CN_RUN.findall(rest):
        v = cn_run_to_int(run)
        if v is not None:
            out.add(float(v))
    return out


def check_theme(vid, out_dir):
    fails, warns = [], []
    src_p = os.path.join(ROOT, "content", vid + ".src.json")
    cj_p = os.path.join(ROOT, "content", vid + ".json")
    if not os.path.exists(src_p):
        return fails, warns
    src = json.load(open(src_p, encoding="utf-8"))
    cj = json.load(open(cj_p, encoding="utf-8")) if os.path.exists(cj_p) else {"pages": []}
    cues_by_id = {p["id"]: p.get("captionCues") for p in cj.get("pages", [])}
    narr_dir = os.path.join(ROOT, "assets", "narration", vid)

    for pg in src.get("pages", []):
        pid = pg.get("id")
        text = (pg.get("narration") or "").strip()
        if not text:
            continue
        # A. 陈旧音频
        mp3 = os.path.join(narr_dir, pid + ".mp3")
        hpath = mp3 + ".sha1"
        if os.path.exists(hpath):
            cur = open(hpath, encoding="utf-8").read().strip()
            if cur != text_hash(text):
                fails.append("%s：mp3.sha1 与当前文案不符 —— 改了词但音频没重合成（坑 #29）" % pid)
        elif os.path.exists(mp3):
            warns.append("%s：mp3 无 .sha1，无法证明音频与文案一致（坑 #29）" % pid)

        # B. 字幕 cue 漂移
        cues = cues_by_id.get(pid)
        if cues:
            want = chunk_text(text, 20)
            got = [c.get("text", "") for c in cues]
            if got != want:
                fails.append("%s：captionCues 的分块与当前文案不一致 —— TS/Python 分块规则漂移（坑 #33）" % pid)

        # C. 数观口径：卡上的数值必须在旁白里能找到对应说法（允许中文数字/米制换算）
        if pg.get("type") == "DataGraphic" and pg.get("variant") == "facts":
            said = numbers_in_narration(text)
            for it in pg.get("items") or []:
                v = str(it.get("value", "")).strip()
                if not v or not re.match(r"^\d+(\.\d+)?$", v):
                    continue
                num = float(v)
                # ★ 量级要对齐：数观写「6.4 万字」而旁白说「六万余字」，
                #   裸比 6.4 vs 60000 必然对不上——按 unit 里的 万/千/亿 一起比。
                unit = (it.get("unit") or "")
                scales = [1.0]
                if "万" in unit:
                    scales.append(10000.0)
                if "千" in unit:
                    scales.append(1000.0)
                if "亿" in unit:
                    scales.append(1e8)
                hit = any(abs(num * sc - s) <= max(1.0, num * sc * 0.12)
                          for sc in scales for s in said)
                if not hit:
                    warns.append("%s：数观值 %s 在旁白里找不到对应口播说法（坑 #23）" % (pid, v))

        # D. 图注作品名 vs 旁白：只查带书名号的作品名（描述性图注不算）
        cap = (pg.get("caption") or "").strip()
        if cap and pg.get("type") == "PaintingPanel" and "《" in cap:
            for name in re.findall(r"《([^》]+)》", cap):
                if name not in text:
                    warns.append("%s：图注作品名《%s》未出现在旁白里（画面说 A、嘴里念 B）" % (pid, name))

    # E. 成片新鲜度
    film = None
    fdir = os.path.join(out_dir, "成片")
    if os.path.isdir(fdir):
        title = (src.get("title") or "").replace("-水墨粉彩", "")
        for f in os.listdir(fdir):
            if not f.endswith(".mp4"):
                continue
            stem = f[:-4].replace("-水墨粉彩", "")
            if stem and stem in title:
                film = os.path.join(fdir, f)
                break
            if vid in f:
                film = os.path.join(fdir, f)
                break
    if film:
        ft = os.path.getmtime(film)
        newer = []
        # 只比影响「成片画面」的组件：cover.tsx / index.tsx 只管封面页与 composition 注册，
        # 它们变了不代表成片内容旧了（否则每加一张封面就误报一次）。
        for rel in ("src/cn-culture/parts.tsx", "src/cn-culture/pages.tsx",
                    "src/cn-culture/theme.ts", "src/cn-culture/graphics.tsx"):
            p = os.path.join(STUDIO, rel.replace("/", os.sep))
            if os.path.exists(p) and os.path.getmtime(p) > ft:
                newer.append(os.path.basename(p))
        dp = os.path.join(STUDIO, "src", "cn-culture", "data", vid + ".json")
        if os.path.exists(dp) and os.path.getmtime(dp) > ft:
            newer.append("data/%s.json" % vid)
        if newer:
            warns.append("成片 %s 早于 %s —— 这支片是用旧组件渲的，修复尚未落到成片（坑 #21）"
                         % (os.path.basename(film), "、".join(newer)))
    return fails, warns


def main():
    ids = [a for a in sys.argv[1:] if not a.startswith("--")]
    if not ids:
        cdir = os.path.join(ROOT, "content")
        ids = []
        for p in sorted(glob.glob(os.path.join(cdir, "*.src.json"))):
            ids.append(os.path.basename(p)[: -len(".src.json")])
    out_dir = os.path.join(ROOT, "out")
    total = 0
    for vid in ids:
        fails, warns = check_theme(vid, out_dir)
        total += len(fails)
        print(f"== {vid}: ✗ {len(fails)} FAIL / ⚠ {len(warns)} WARN")
        for f in fails:
            print("  [FAIL]", f)
        for w in warns:
            print("  [WARN]", w)
    print()
    print("结论:", "存在 FAIL——先修再交付" if total else "✓ 一致性检查通过")
    sys.exit(1 if total else 0)


if __name__ == "__main__":
    import glob  # noqa: E402
    main()
