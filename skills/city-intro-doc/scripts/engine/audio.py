# -*- coding: utf-8 -*-
"""audio.py — "音乐墙":恒定 −20 dB 的氛围电子床(原创合成,零许可负担)
低频 drone(根音+五度+失谐对) + 1/f 空气(粉噪低通) + 稀疏五声音高音点 + 章节软"咔"。
全片无渐强,仅结尾 8 s 衰减。三城各自音级/种子,保证系列里有变化。
"""
import json, os, sys, math
import numpy as np

try:
    ROOT
except NameError:
    pass
ROOT = os.environ.get("CITY_INTRO_ROOT", os.path.dirname(os.path.dirname(os.path.abspath(__file__))))
SR = 48000

CITY_KEY = dict(nanping=(110.0, "D"), jiujiang=(98.0, "A"), shenzhen=(87.31, "F"))
PENTA = [0, 3, 5, 7, 10]          # 小调五声(半音)
PENTA_MAJ = [0, 2, 4, 7, 9]


def _pink(n, rng, slope=1.0):
    w = rng.normal(0, 1, n).astype(np.float32)
    spec = np.fft.rfft(w)
    f = np.fft.rfftfreq(n, 1.0 / SR)
    f[0] = f[1]
    spec *= 1.0 / (f ** (slope / 2.0))
    out = np.fft.irfft(spec, n).astype(np.float32)
    return out / (np.abs(out).max() + 1e-9)


def synth_wall(dur, root=110.0, seed=42, mode="minor"):
    n = int(SR * dur)
    rng = np.random.default_rng(seed)
    L = np.zeros(n, np.float32)
    R = np.zeros(n, np.float32)

    def add(sig, pan=0.0, at=0.0):
        i0 = int(at * SR)
        seg = sig[:n - i0] if i0 < n else None
        if seg is None:
            return
        gl = math.sqrt(0.5 * (1 - pan)); gr = math.sqrt(0.5 * (1 + pan))
        L[i0:i0 + len(seg)] += seg * gl
        R[i0:i0 + len(seg)] += seg * gr

    # ---- drone:根音/五度/失谐对,极慢呼吸
    scale = PENTA if mode == "minor" else PENTA_MAJ
    for mul, g in ((0.5, 0.30), (1.0, 0.22), (1.5, 0.10), (2.0, 0.06)):
        f0 = root * mul
        for det, pan in ((-0.15, -0.5), (0.15, 0.5)):
            t = np.arange(n, dtype=np.float32) / SR
            lfo = 0.75 + 0.25 * np.sin(2 * np.pi * (0.007 + 0.003 * mul) * t + rng.uniform(0, 6))
            s = np.sin(2 * np.pi * (f0 + det) * t + rng.uniform(0, 6)) * g * lfo * 0.5
            add(s, pan)
    # ---- 空气:粉噪低通,缓慢涌动
    air = _pink(n, rng, 1.2)
    t = np.arange(n, dtype=np.float32) / SR
    swell = 0.6 + 0.4 * np.sin(2 * np.pi * 0.006 * t + 1.0) * np.sin(2 * np.pi * 0.0023 * t)
    from scipy.signal import butter, sosfilt
    air = sosfilt(butter(2, 480 / (SR / 2), btype="low", output="sos"), air).astype(np.float32)
    add(air * swell * 0.16, -0.15)
    add(np.roll(air, int(0.13 * SR)) * swell * 0.13, 0.15)
    # ---- 高音点:稀疏五声钟音,指数尾
    total_min = dur / 60
    n_bells = int(dur / 9)
    for k in range(n_bells):
        at = rng.uniform(2, dur - 8)
        semi = rng.choice(scale) + 12 * int(rng.choice([2, 2, 3]))
        f = root * 2 ** (semi / 12)
        dur_b = rng.uniform(4, 7)
        m = int(dur_b * SR)
        tb = np.arange(m, dtype=np.float32) / SR
        env = np.exp(-tb * rng.uniform(0.8, 1.4))
        s = (np.sin(2 * np.pi * f * tb) + 0.4 * np.sin(2 * np.pi * f * 2.01 * tb)) * env * 0.045
        add(s, rng.uniform(-0.7, 0.7), at)
    # ---- 母带:恒定 −20 dBFS RMS,软限幅
    mix = np.stack([L, R], 1)
    rms = float(np.sqrt((mix ** 2).mean()))
    mix *= 10 ** (-20 / 20) / max(rms, 1e-9)
    mix = np.tanh(mix * 1.4) / 1.4 * 0.9
    return mix


def ticks_track(chapter_starts, dur):
    """章节软'咔':带通噪声簇,−12 dB 低于床"""
    n = int(SR * dur)
    rng = np.random.default_rng(7)
    out = np.zeros(n, np.float32)
    for st in chapter_starts:
        m = int(0.06 * SR)
        i0 = int(st * SR)
        if i0 + m >= n:
            continue
        w = rng.normal(0, 1, m).astype(np.float32)
        from scipy.signal import butter, sosfilt
        w = sosfilt(butter(2, [1800 / (SR / 2), 5000 / (SR / 2)], btype="band", output="sos"), w)
        env = np.exp(-np.arange(m) / (0.012 * SR)).astype(np.float32)
        out[i0:i0 + m] += w * env * 0.05
    return out


def build_for(city, chapters):
    total = sum(c["dur"] for c in chapters)
    root, note = CITY_KEY.get(city, (110.0, "D"))
    mode = "minor" if city != "shenzhen" else "major"
    wall = synth_wall(total, root=root, seed=hash(city) % 2**31, mode=mode)
    starts = []
    t = 0.0
    for c in chapters:
        starts.append(t)
        t += c["dur"]
    wall += ticks_track(starts, total)[:, None]
    # 结尾衰减:最后 8 s
    n = len(wall)
    fade = int(8.0 * SR)
    env = np.ones(n, np.float32)
    env[-fade:] = np.linspace(1, 0, fade) ** 1.6
    wall *= env[:, None] if wall.ndim == 2 else env
    out = os.path.join(ROOT, "cities", city, "out")
    os.makedirs(out, exist_ok=True)
    import wave
    p = os.path.join(out, "wall.wav")
    w = wave.open(p, "wb")
    w.setnchannels(2); w.setsampwidth(2); w.setframerate(SR)
    w.writeframes((np.clip(wall, -1, 1) * 32767).astype(np.int16).tobytes())
    w.close()
    print(f"[{city}] wall.wav {total:.1f}s -> {p}")
    return p


if __name__ == "__main__":
    city = sys.argv[1] if len(sys.argv) > 1 else "nanping"
    data = json.load(open(os.path.join(ROOT, "cities", city, "data.json"), encoding="utf-8"))
    build_for(city, data["chapters"])
