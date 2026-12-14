# -*- coding: utf-8 -*-
"""mix_voice.py — 旁白 + 音乐墙 混音并与成片合成
1. 读 vo/manifest.json,把旁白放到各自时间点
2. 音乐墙按旁白活动度闪避(≈-6 dB),无旁白段回到原电平
3. 母带:软限幅 -1.5 dBFS
4. 与成片 mux(视频流 copy),保留 *_纯音乐版.mp4 备份
用法: python engine/mix_voice.py nanping
"""
import json, os, subprocess, sys
import numpy as np

try:
    ROOT
except NameError:
    pass
ROOT = os.environ.get("CITY_INTRO_ROOT", os.path.dirname(os.path.dirname(os.path.abspath(__file__))))
SR = 48000


def load_audio(path):
    raw = subprocess.run(["ffmpeg", "-v", "error", "-i", path, "-f", "f32le",
                          "-ac", "2", "-ar", str(SR), "-"], capture_output=True).stdout
    n = len(raw) // (4 * 2)
    return np.frombuffer(raw, np.float32).reshape(n, 2).copy()


def db(x):
    return 10 ** (x / 20.0)


def normalize_line(seg, ceil_db=-3.0):
    """逐句振幅归一:RMS 对齐后,峰值超 -3 dBFS 的尖峰按比例压回
    (消除 TTS 合成的机械重音/爆音;RMS 主体不受影响)"""
    rms = float(np.sqrt((seg ** 2).mean()) + 1e-9)
    g = db(-15.5) / rms
    seg = seg * g
    peak = float(np.abs(seg).max() + 1e-9)
    ceil = db(ceil_db)
    if peak > ceil:
        # 软拐点压缩: 超阈值部分平滑压缩,渐近 ceil*1.12(≈-2.1dB),再硬限兜底
        k = 1.0 / (ceil * 0.12)
        seg = np.sign(seg) * np.where(
            np.abs(seg) > ceil,
            ceil + (np.abs(seg) - ceil) / (1.0 + k * (np.abs(seg) - ceil)),
            np.abs(seg))
        seg = np.clip(seg, -db(-0.5), db(-0.5))
    return seg


def limiter(mix, ceil_db=-3.0, release_s=0.08):
    """逐样本 lookahead 限幅器(平滑增益包络,替代 tanh 全局染声)
    2026-10-26 目标从 -1.5 改为 -3.0 dBFS:AAC 编码器对接近满幅信号有 overshoot
    (+1~1.5 dB),母带留头防成片削波(pitfalls 28)。"""
    ceil = db(ceil_db)
    env = np.abs(mix).max(axis=1)
    rel = np.exp(-1.0 / (release_s * SR))
    gr = np.ones_like(env)
    g = 1.0
    for i in range(len(env)):
        g_need = min(1.0, ceil / max(env[i], 1e-9))   # 本样本所需最大增益
        if g_need < g:
            g = g_need                                # attack: 瞬时压制
        else:                                         # release: 平滑回升,不超 g_need
            g = min(g_need, rel * g + (1 - rel) * g_need)
        gr[i] = g
    return mix * gr[:, None]


def env_activity(mix_len, lines, total):
    """旁白活动度 0..1(带 0.12s 攻 / 0.55s 放)"""
    n = int(SR * total)
    act = np.zeros(n, np.float32)
    for it in lines:
        i0 = int(max(0.0, it["t_abs"] - 0.05) * SR)
        i1 = min(n, i0 + int(it["dur"] * SR) + int(0.15 * SR))
        if i1 > i0:
            act[i0:i1] = 1.0
    a = np.exp(-1.0 / (0.12 * SR))
    r = np.exp(-1.0 / (0.55 * SR))
    out = np.empty_like(act)
    e = 0.0
    for i, v in enumerate(act):          # 简单单极平滑
        e = a * e + (1 - a) * v if v > e else r * e + (1 - r) * v
        out[i] = e
    return out


def main():
    city = sys.argv[1]
    cdir = os.path.join(ROOT, "cities", city)
    man = json.load(open(os.path.join(cdir, "vo", "manifest.json"), encoding="utf-8"))
    data = json.load(open(os.path.join(cdir, "data.json"), encoding="utf-8"))
    total = sum(c["dur"] for c in data["chapters"])
    lines = [dict(t_abs=v["t_abs"], dur=v["dur"], no=int(k)) for k, v in man.items()]
    lines.sort(key=lambda q: q["t_abs"])

    wall = load_audio(os.path.join(cdir, "out", "wall.wav"))
    n = int(SR * total)
    if len(wall) < n:
        wall = np.vstack([wall, np.zeros((n - len(wall), 2), np.float32)])
    wall = wall[:n]

    act = env_activity(n, lines, total)
    duck = 1.0 - 0.5 * act                     # 闪避 ≈ -6 dB
    wall *= duck[:, None]

    mix = wall.copy()
    # 预计算每句实际占用区间,后句起时对前句重叠尾部做 ducking(8 dB,50ms 淡变),
    # 保证"旁白顶旁白"时听感依然是单声道主导,不会炸耳(广播行业 ducking 惯例)
    spans = []
    for it in lines:
        i0 = int(max(0.0, it["t_abs"] - 0.05) * SR)
        spans.append((i0, i0 + int(it["dur"] * SR)))
    for k, it in enumerate(lines):
        p = os.path.join(cdir, "vo", f"line_{it['no']:03d}.mp3")
        seg = load_audio(p)
        i0 = int(max(0.0, it["t_abs"] - 0.05) * SR)
        seg = seg[:n - i0]
        if len(seg) == 0:
            continue
        seg = normalize_line(seg)
        nxt0 = spans[k + 1][0] if k + 1 < len(spans) else n
        ov = i0 + len(seg) - nxt0
        if ov > int(0.03 * SR):                    # 与后句重叠 -> 尾部 duck
            ramp = min(int(0.05 * SR), ov)
            j0 = max(0, len(seg) - ov)
            gain = np.ones(len(seg), np.float32)
            gain[j0:len(seg) - ramp] = db(-8.0)
            lr = np.linspace(db(-8.0), 1.0, ramp)  # 尾端 50ms 回升,让位后句
            gain[len(seg) - ramp:] = lr
            seg *= gain[:, None]
        mix[i0:i0 + len(seg)] += seg

    # 母带:限幅器(去 tanh 染声) + 峰值归一到 -3 dBFS(AAC overshoot 留头,pitfalls 28)
    mix = limiter(mix)
    peak = float(np.abs(mix).max())
    if peak > db(-3.0):
        mix *= db(-3.0) / peak
    # 末尾 6 s 淡出(若数据已含衰减则此步影响极小)
    fade = int(2.0 * SR)
    mix[-fade:] *= np.linspace(1, 0, fade)[:, None] ** 1.2

    out = os.path.join(cdir, "out", "mix_voice.wav")
    import wave
    w = wave.open(out, "wb")
    w.setnchannels(2); w.setsampwidth(2); w.setframerate(SR)
    w.writeframes((np.clip(mix, -1, 1) * 32767).astype(np.int16).tobytes())
    w.close()

    final = os.path.join(ROOT, data["out_name"])
    backup = os.path.join(ROOT, data["out_name"].replace(".mp4", "_纯音乐版.mp4"))
    if os.path.exists(final) and not os.path.exists(backup):
        os.replace(final, backup)
    subprocess.run(["ffmpeg", "-y", "-loglevel", "error", "-i", backup, "-i", out,
                    "-map", "0:v:0", "-map", "1:a:0", "-c:v", "copy",
                    "-c:a", "aac", "-b:a", "192k", "-movflags", "+faststart",
                    "-shortest", final], check=True)
    dur = subprocess.run(["ffprobe", "-v", "error", "-show_entries", "format=duration",
                          "-of", "default=nw=1:nk=1", final], capture_output=True, text=True).stdout.strip()
    print(f"[{city}] VO muxed -> {final}  {dur}s")


if __name__ == "__main__":
    main()
