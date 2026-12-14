# -*- coding: utf-8 -*-
"""edge-tts 分页合成旁白：content/<id>.src.json → assets/narration/<id>/<pageId>.mp3 + durations.json

★ 旁白防串音（2026-10-26 宋代山水画篇踩坑后新增）：
  每个 mp3 旁边存一份 `<pageId>.mp3.sha1`（当前文案的 sha1）。
  脚本按"文件存在就跳过"的旧逻辑，会让**改了文案却没重合成**的页面带着旧音出片
  （本片 s-c5-p4 把《截断江天图》改成《江山小景图》，画面与字幕都对了，语音还是旧的）。
  现在：哈希存在且一致 → 跳过；哈希存在但不一致 → 自动重合成；
        **哈希缺失 → 默认重合成**（来源不明宁redo勿留错）。
  旧主题首次跑本脚本会全量重合成一次（约 3 分钟/支），属一次性代价。
  `--adopt-legacy` 可对"无哈希的存量音频"选择直接采信并补写哈希（省时，但需人工抽检）。

★ 字幕时序（2026-10-26 用户提出：所有成片字幕与语音不同步、字幕跨帧）：
  旧实现把整页旁白按**字符数均分**给各字幕块，字幕切换点与真实语音节奏完全无关——
  于是「画面上已经显示第 3 句，语音还在念第 1 句」。
  现在合成时向 edge-tts 索取 **WordBoundary 词级时间戳**，
  用它把每个字幕块的真实起止时间算出来，落盘为 `<pageId>.cues.json`，
  由 build_timeline 带进 content/<id>.json，CaptionBar 按真实时间取字（真正同步）。
  无 cues 的旧片自动回退到旧的均匀分配行为（不破片）。

用法:
    python make_narration.py [id ...]            # 缺省全部
    python make_narration.py <id> --adopt-legacy # 无哈希的存量音频采信为当前文案
    python make_narration.py <id> --no-cues      # 不抓时间戳（只出音频）
"""
import asyncio
import hashlib
import json
import os
import re
import sys
import io
import subprocess
import glob

sys.stdout = io.TextIOWrapper(sys.stdout.buffer, encoding="utf-8")

import edge_tts

VOICE = "zh-CN-XiaoxiaoNeural"
RATE = "-8%"
def find_ffprobe():
    """按环境变量 → Remotion 工程 → PATH 找 ffprobe（零硬编码路径）。"""
    for env in ("CN_VIDEO_FFPROBE", "CN_VIDEO_FFMPEG"):
        v = os.environ.get(env)
        if v and os.path.exists(v):
            return v
    studio = os.environ.get("CN_VIDEO_STUDIO")
    if studio:
        for name in ("ffprobe.exe", "ffmpeg.exe"):
            c = os.path.join(studio, "node_modules", "@remotion", "compositor-win32-x64-msvc", name)
            if os.path.exists(c):
                return c
    from shutil import which
    w = which("ffprobe") or which("ffmpeg")
    if w:
        return w
    raise SystemExit("找不到 ffprobe：设 CN_VIDEO_FFPROBE / CN_VIDEO_STUDIO，或把 ffprobe 放进 PATH")


FP = find_ffprobe()
def _resolve_root():
    """项目根：CN_VIDEO_ROOT → 脚本位置反推（<root>/scripts/x.py）→ 当前工作目录。
    ★ 不依赖 CWD：闸门脚本在 CWD 变了时会静默扫到别处（坑 #36）。"""
    env = os.environ.get("CN_VIDEO_ROOT")
    if env:
        return os.path.abspath(env)
    here = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
    if os.path.isdir(os.path.join(here, "content")):
        return here
    return os.getcwd()


ROOT = _resolve_root()
HASH_SUFFIX = ".sha1"
CUES_SUFFIX = ".cues.json"
TICKS = 1e7  # edge-tts 的 offset/duration 单位：1e-7 秒


def duration_of(path):
    out = subprocess.run(
        [FP, "-v", "error", "-show_entries", "format=duration", "-of", "json", path],
        capture_output=True, text=True).stdout
    return float(json.loads(out)["format"]["duration"])


def text_hash(text):
    return hashlib.sha1(text.strip().encode("utf-8")).hexdigest()


def audio_state(mp3, text):
    """返回 (state, note)：state ∈ {'current', 'stale', 'unknown'}"""
    hpath = mp3 + HASH_SUFFIX
    if os.path.exists(hpath):
        try:
            cur = open(hpath, encoding="utf-8").read().strip()
        except Exception:
            return "stale", "哈希文件读不出"
        return ("current", "") if cur == text_hash(text) else ("stale", "文案已改，音频是旧的")
    return "unknown", "无文案哈希（来源不明）"


def chunk_text(text, max_len=20):
    """字幕分块——与 theme.ts 的 chunkText 规则逐字一致，改一处必须同步另一处。"""
    clean = re.sub(r"\s+", "", text)
    parts, buf = [], ""
    for ch in clean:
        buf += ch
        if "。！？；".find(ch) >= 0 and len(buf) >= 8:
            parts.append(buf)
            buf = ""
        elif "，、——".find(ch) >= 0 and len(buf) >= max_len - 6:
            parts.append(buf)
            buf = ""
        elif len(buf) >= max_len:
            parts.append(buf)
            buf = ""
    if buf:
        parts.append(buf)
    return parts or [clean]


def align_words(clean, words):
    """把词边界对齐到 clean 的字符区间：返回 [(start,end)] 或 None（对不上）。"""
    spans, pos = [], 0
    for _, _, wt in words:
        idx = clean.find(wt, pos)
        if idx < 0:
            idx = clean.find(wt)
            if idx < 0:
                spans.append(None)
                continue
        spans.append((idx, idx + len(wt)))
        pos = idx + len(wt)
    return spans


def build_cues(text, words, total_dur=None):
    """算出每个字幕块的真实起止秒。

    思路：字幕块按字符切（与 theme.ts 一致），每个块覆盖一段字符区间；
    词边界对齐到字符区间后，取落在块内的词的最小 start 与最大 end 作为块的起止。
    对不上（无词边界）的块按字符比例在整段里插值。
    """
    clean = re.sub(r"\s+", "", text)
    chunks = chunk_text(text, 20)
    if not words:
        # 拿不到时间戳：按字符比例均分（老行为，但至少按页内比例而非跨页均分）
        total = total_dur or (len(clean) / 4.15)
        cues, acc = [], 0.0
        for c in chunks:
            d = total * len(c) / max(1, len(clean))
            cues.append({"text": c, "start": round(acc, 3), "end": round(acc + d, 3)})
            acc += d
        return cues, "proportional"

    spans = align_words(clean, words)
    cues = []
    cpos = 0
    for c in chunks:
        cs = clean.find(c, cpos)
        if cs < 0:
            cs = cpos
        ce = cs + len(c)
        cpos = ce
        sel = [i for i, s in enumerate(spans) if s and s[0] < ce and s[1] > cs]
        if sel:
            start = min(words[i][0] for i in sel)
            end = max(words[i][0] + words[i][1] for i in sel)
            cues.append({"text": c, "start": round(start, 3), "end": round(max(end, start + 0.15), 3)})
        else:
            cues.append({"text": c, "start": None, "end": None})

    # 补空：按前后已知 cue 的字符比例插值
    known = [i for i, q in enumerate(cues) if q["start"] is not None]
    if known and len(known) < len(cues):
        total = total_dur or max(q["end"] for q in cues if q["end"] is not None)
        for i, q in enumerate(cues):
            if q["start"] is not None:
                continue
            before = [k for k in known if k < i]
            after = [k for k in known if k > i]
            lo = cues[before[-1]] if before else {"end": 0.0}
            hi = cues[after[0]] if after else {"start": total}
            span = max(1e-3, (hi["start"] if "start" in hi else total) - lo["end"])
            frac = len(q["text"]) / max(1, len(clean))
            q["start"] = round(lo["end"] + span * frac, 3)
            q["end"] = round(q["start"] + max(0.2, span * frac), 3)
    elif not known:
        return build_cues(text, [], total_dur)
    return cues, "wordboundary"


async def synth(text, out_path, retries=5, with_cues=True):
    """合成并落盘；with_cues=True 时返回词级时间戳 [(start, dur, text)]。"""
    last = None
    for attempt in range(retries):
        words = []
        try:
            kwargs = {}
            if with_cues:
                kwargs["boundary"] = "WordBoundary"
            comm = edge_tts.Communicate(text, VOICE, rate=RATE, **kwargs)
            with open(out_path, "wb") as f:
                async for chunk in comm.stream():
                    if chunk["type"] == "audio":
                        f.write(chunk["data"])
                    elif chunk["type"] == "WordBoundary":
                        words.append((chunk["offset"] / TICKS, chunk["duration"] / TICKS, chunk["text"]))
            if os.path.getsize(out_path) > 2000:
                return words
            raise RuntimeError("音频文件过小")
        except Exception as e:  # 连接抖动：退避重试
            last = e
            await asyncio.sleep(3 + 3 * attempt)
    raise last


async def main():
    args = [a for a in sys.argv[1:] if not a.startswith("--")]
    adopt_legacy = "--adopt-legacy" in sys.argv
    no_cues = "--no-cues" in sys.argv
    srcs = sorted(glob.glob(os.path.join(ROOT, "content", "*.src.json")))
    for src in srcs:
        vid = os.path.basename(src).replace(".src.json", "")
        if args and vid not in args:
            continue
        data = json.load(open(src, encoding="utf-8"))
        outdir = os.path.join(ROOT, "assets", "narration", vid)
        os.makedirs(outdir, exist_ok=True)
        durations = {}
        adopted = []
        n_cued = 0
        pages = data["pages"]
        for i, page in enumerate(pages):
            text = (page.get("narration") or "").strip()
            if not text:
                continue
            mp3 = os.path.join(outdir, page["id"] + ".mp3")
            hpath = mp3 + HASH_SUFFIX
            cpath = os.path.join(outdir, page["id"] + CUES_SUFFIX)
            if not os.path.exists(mp3) or os.path.getsize(mp3) < 2000:
                state, note = "stale", "音频缺失或过小"
            else:
                state, note = audio_state(mp3, text)
            need = state != "current"
            if need and state == "unknown" and adopt_legacy and os.path.exists(mp3) and os.path.getsize(mp3) >= 2000:
                with open(hpath, "w", encoding="utf-8") as f:
                    f.write(text_hash(text))
                adopted.append(page["id"])
                need = False
            if need:
                print(f"[{vid}] {i + 1}/{len(pages)} {page['id']} 重合成（{note or '缺失'}）")
                words = await synth(text, mp3, with_cues=not no_cues)
                with open(hpath, "w", encoding="utf-8") as f:
                    f.write(text_hash(text))
                if not no_cues:
                    d = duration_of(mp3)
                    cues, mode = build_cues(text, words, d)
                    with open(cpath, "w", encoding="utf-8") as f:
                        json.dump({"chunks": cues, "mode": mode}, f, ensure_ascii=False, indent=1)
                    n_cued += 1
                await asyncio.sleep(0.3)
            elif not no_cues and not os.path.exists(cpath):
                # 音频是现成的但没有时间戳：用旧音频重合成以取得时间戳
                print(f"[{vid}] {i + 1}/{len(pages)} {page['id']} 补时间戳（重合成）")
                words = await synth(text, mp3, with_cues=True)
                with open(hpath, "w", encoding="utf-8") as f:
                    f.write(text_hash(text))
                d = duration_of(mp3)
                cues, mode = build_cues(text, words, d)
                with open(cpath, "w", encoding="utf-8") as f:
                    json.dump({"chunks": cues, "mode": mode}, f, ensure_ascii=False, indent=1)
                n_cued += 1
            d = duration_of(mp3)
            durations[page["id"]] = round(d, 3)
            done = i + 1
            print(f"[{vid}] {done}/{len(pages)} {page['id']} {d:6.2f}s")
        with open(os.path.join(outdir, "durations.json"), "w", encoding="utf-8") as f:
            json.dump({"voice": VOICE, "rate": RATE, "durations": durations}, f, ensure_ascii=False, indent=1)
        total = sum(durations.values())
        if adopted:
            print(f"[{vid}] ⚠ 采信存量音频 {len(adopted)} 页（无哈希，需人工抽检）：{', '.join(adopted)}")
        print(f"[{vid}] 字幕时序 cue 落盘 {n_cued} 页；旁白总长 {total:.1f}s → durations.json\n")


if __name__ == "__main__":
    asyncio.run(main())
