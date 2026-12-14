# -*- coding: utf-8 -*-
"""字幕分块一致性测试 + 字幕接线静态审计（防"第三处实现"复发）。

为什么需要（坑 #31 / #33 的配套）：字幕块的分法决定 captionCues 的字符区间归属。
规则一旦不一致，字幕与语音的时间戳会静默错位——**不报错、不失败**，
只在成片上表现为「字幕跳着走」，排查成本极高。

本脚本三段：
  ① 规则一致性：直接从 theme.ts 里抽出 chunkText 的函数体，转成 JS 交给 node 真实执行，
     与 Python 侧 chunk_text 在同一批真实文案上逐条比对。
  ② 接线审计 A（唯一实现）：cn-culture 组件目录里，字幕分块**只允许 theme.ts 一处**。
     历史上 graphics.tsx 曾内联第三套规则（阈值 20/24），表现为 45/45 个 DataGraphic 页
     分块全不一致，而且不报错——静态扫描一眼就能看出来。
  ③ 接线审计 B（CaptionBar 必须透传 cues）：任何 <CaptionBar> 少了 cues=，
     该页型就永远退回「整页均分」回退，字幕与语音对不上（同样静默）。
  ④ 语料护栏：真实旁白语料少于 10 条 → 直接退出码 1，不许用兜底样例冒充真实语料。

用法: python scripts/test_chunk_consistency.py [--studio <Remotion工程>]
退出码：0 = 全部通过；1 = 有 FAIL；2 = 环境/执行错误
"""
import io
import json
import os
import re
import subprocess
import sys
import tempfile

# 项目根：技能包里没有 content/，必须指向内容项目（CN_VIDEO_ROOT 或当前目录）
ROOT = os.environ.get("CN_VIDEO_ROOT") or os.getcwd()
STUDIO = os.environ.get("CN_VIDEO_STUDIO") or ""  # 未设时回退到本技能包 assets 副本（见下方 THEME_TS）
sys.path.insert(0, os.path.join(ROOT, "scripts"))
# make_narration 在 import 时会把 stdout 换成 UTF-8 包装器（不要再包一层，否则旧包装器被 GC 会关掉缓冲）
from make_narration import chunk_text  # noqa: E402

# 技能包自带的组件副本：也要扫，否则模板里藏着第三套实现而项目侧看不出来
SKILL_COPY = os.path.join(os.path.dirname(os.path.dirname(os.path.abspath(__file__))),
                          "assets", "remotion-cn-culture")
_studio_theme = os.path.join(STUDIO, "src", "cn-culture", "theme.ts") if STUDIO else ""
THEME_TS = _studio_theme if (_studio_theme and os.path.exists(_studio_theme)) else os.path.join(SKILL_COPY, "theme.ts")

# 承载「字幕分块结果」的变量名（出现在这些名字上的定义必须来自 chunkText）
CHUNK_VARS = ("chunks", "subChunks", "cueChunks", "captionChunks")
MIN_CORPUS = 10


def extract_ts_chunk_text(path):
    """从 theme.ts 抽出 chunkText 的函数体，转成可执行 JS。"""
    s = open(path, encoding="utf-8").read()
    m = re.search(r"export function chunkText\((.*?)\)\s*:\s*string\[\]\s*\{(.*?)\n\}", s, re.S)
    if not m:
        raise SystemExit("在 %s 里找不到 chunkText 函数" % path)
    args = m.group(1)
    body = m.group(2)
    # 去类型标注：text: string -> text ; maxLen = 20 -> maxLen = 20
    args = re.sub(r"(\w+)\s*:\s*string", r"\1", args)
    # 函数体里的 TS 标注也要去掉，否则 node 直接语法错误
    body = re.sub(r":\s*string\[\]", "", body)
    body = re.sub(r":\s*(string|number|boolean)\b", "", body)
    body = re.sub(r"\bas\s+[A-Za-z_][\w\[\]]*", "", body)
    return "function chunkText(%s) {%s\n}" % (args, body)


def corpus():
    """用项目里所有真实旁白当语料。返回 (文本列表, 来源说明)。"""
    out = []
    ndir = os.path.join(ROOT, "assets", "narration")
    if os.path.isdir(ndir):
        for vid in sorted(os.listdir(ndir)):
            src = os.path.join(ROOT, "content", vid + ".src.json")
            if not os.path.exists(src):
                continue
            try:
                d = json.load(open(src, encoding="utf-8"))
            except Exception:
                continue
            for pg in d.get("pages", []):
                t = (pg.get("narration") or "").strip()
                if t:
                    out.append(t)
    if out:
        return out, "项目真实旁白"
    # 没有真实文案时用几段构造语料——但必须显式标注，且语料护栏会拦下
    return [
        "一块素绢，几笔墨，点出一座山。一千年前中国人就懂了：画的是山水，藏的是心。",
        "先看几组数字：山水画分三远、六法；《宣和画谱》收了二百三十一位画家；北宋山水五大家。",
        "李唐《江山小景图》，山只占一半，另一半是浩荡江面。边角留给天与水，是中国山水的老规矩。",
        "短句。",
        "没有标点的一段很长的文案用来测试超过最大长度时的硬切行为是否两边一致",
    ], "兜底构造样例（无项目真实旁白）"


def jsx_elements(src, tag):
    """抽出源码里所有 <tag ... /> 元素文本（按括号深度配平，避免箭头函数里的 '>' 截断）。"""
    out = []
    for m in re.finditer(r"<%s\b" % tag, src):
        i = m.start()
        depth = 0
        j = m.end()
        while j < len(src):
            c = src[j]
            if c in "{(":
                depth += 1
            elif c in "})":
                depth -= 1
            elif depth == 0 and c == "/" and j + 1 < len(src) and src[j + 1] == ">":
                out.append(src[i:j + 2])
                break
            elif depth == 0 and c == ">":
                out.append(src[i:j + 1])
                break
            j += 1
    return out


def component_files():
    """待审计的组件文件：工程侧 + 技能包自带的模板副本。"""
    out = []
    studio_dir = os.path.join(STUDIO, "src", "cn-culture") if STUDIO else ""
    for d in (studio_dir, SKILL_COPY):
        if not os.path.isdir(d):
            continue
        for f in sorted(os.listdir(d)):
            if f.endswith((".ts", ".tsx")) and f != "theme.ts":
                out.append((os.path.join(d, f), f))
    return out


def audit_wiring():
    """接线审计：返回 (fails, notes)。"""
    fails, notes = [], []
    files = component_files()
    if not files:
        fails.append("找不到组件目录（设 CN_VIDEO_STUDIO，或确认技能包 assets/remotion-cn-culture 存在）")
        return fails, notes
    n_bar = 0
    for path, name in files:
        src = open(path, encoding="utf-8").read()
        tag = "工程" if (STUDIO and path.startswith(STUDIO)) else "技能副本"
        # A. 字幕分块只允许 theme.ts 一处实现
        for m in re.finditer(r"(?:const|let|var)\s+(\w+)\s*(?::[^=]+?)?=\s*([^;]{0,600});", src, re.S):
            var, init = m.group(1), m.group(2)
            if var not in CHUNK_VARS:
                continue
            if "chunkText(" in init:
                continue
            line = src[:m.start()].count("\n") + 1
            fails.append("%s %s:%d 变量 %s 不是来自 chunkText()——这是第三套字幕分块实现，"
                         "字幕分块规则只允许 theme.ts 一处（坑 #33）" % (tag, name, line, var))
        # B. 每个 <CaptionBar> 必须透传 cues
        if name != "parts.tsx":  # parts.tsx 是 CaptionBar 的定义处
            for el in jsx_elements(src, "CaptionBar"):
                n_bar += 1
                if "cues=" not in el:
                    line = src[:src.index(el)].count("\n") + 1
                    fails.append("%s %s:%d 的 <CaptionBar> 没透传 cues=——该页型会永远退回"
                                 "「整页均分」，字幕与语音对不上（坑 #33）" % (tag, name, line))
    notes.append("审计组件文件 %d 个、<CaptionBar> 实例 %d 处" % (len(files), n_bar))
    return fails, notes


def main():
    if not os.path.exists(THEME_TS):
        raise SystemExit("找不到 %s（设 CN_VIDEO_STUDIO）" % THEME_TS)
    js_fn = extract_ts_chunk_text(THEME_TS)
    texts, src_desc = corpus()

    with tempfile.NamedTemporaryFile("w", suffix=".js", delete=False, encoding="utf-8") as f:
        f.write(js_fn + "\n")
        f.write("const inp = JSON.parse(require('fs').readFileSync(process.argv[2],'utf8'));\n")
        f.write("const out = inp.map(t => chunkText(t, 20));\n")
        f.write("require('fs').writeFileSync(process.argv[3], JSON.stringify(out));\n")
        js_path = f.name
    inp_path = js_path + ".in.json"
    out_path = js_path + ".out.json"
    with open(inp_path, "w", encoding="utf-8") as f:
        json.dump(texts, f, ensure_ascii=False)

    r = subprocess.run(["node", js_path, inp_path, out_path], capture_output=True, text=True)
    if r.returncode != 0:
        print("node 执行失败:\n", r.stderr[-800:])
        sys.exit(2)
    ts_chunks = json.load(open(out_path, encoding="utf-8"))

    bad = 0
    for t, ts in zip(texts, ts_chunks):
        py = chunk_text(t, 20)
        if py != ts:
            bad += 1
            print("✗ 不一致:", t[:40])
            print("   TS:", ts)
            print("   PY:", py)
    print()
    print(f"语料 {len(texts)} 条（{src_desc}）· 不一致 {bad} 条")

    fails = []
    if bad:
        fails.append("theme.ts 的 chunkText 与 make_narration.py 的 chunk_text 规则漂移了，必须同步改两处")
    if len(texts) < MIN_CORPUS:
        fails.append("真实旁白语料只有 %d 条（少于 %d）——用兜底样例验证分块一致性没有意义，"
                     "先确认 CN_VIDEO_ROOT 指向内容项目且 assets/narration 有数据"
                     % (len(texts), MIN_CORPUS))

    wiring_fails, notes = audit_wiring()
    fails.extend(wiring_fails)
    for n in notes:
        print("· " + n)

    if fails:
        print()
        for f in fails:
            print("✗ " + f)
        print()
        print("→ 字幕分块/接线检查未通过，必须修复后重跑")
        sys.exit(1)
    print("✓ 两处分块规则完全一致，字幕接线无遗漏（字幕 cue 的字符区间归属可靠）")


if __name__ == "__main__":
    main()
