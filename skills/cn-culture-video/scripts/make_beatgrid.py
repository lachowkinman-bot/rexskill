# -*- coding: utf-8 -*-
"""为指定 BGM 生成节拍网格 ref-analysis/beatgrid-<id>.json（librosa）
字段与既有 beatgrid-*.json 一致：source/duration_s/bpm/beat_interval_s/beats/
downbeats_4/onset_peaks/kicks/snares/sec_rms_energy（build_timeline 只读 beats）。
用法: python make_beatgrid.py <id>=<音频相对路径> ...
"""
import json
import sys
import io
import os

sys.stdout = io.TextIOWrapper(sys.stdout.buffer, encoding="utf-8")

import numpy as np
import librosa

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


def band_onsets(y, sr, lo, hi, hop=512):
    S = np.abs(librosa.stft(y, hop_length=hop))
    freqs = librosa.fft_frequencies(sr=sr)
    mask = (freqs >= lo) & (freqs <= hi)
    env = S[mask].sum(axis=0)
    env = librosa.util.normalize(env)
    on = librosa.onset.onset_detect(onset_envelope=env, sr=sr, hop_length=hop, units="time")
    return on


def main():
    jobs = sys.argv[1:]
    assert jobs, "用法: python make_beatgrid.py <id>=<音频路径> ..."
    for job in jobs:
        vid, src = job.split("=", 1)
        path = os.path.join(ROOT, src.replace("/", os.sep))
        y, sr = librosa.load(path, mono=True)
        dur = float(librosa.get_duration(y=y, sr=sr))
        tempo, beat_frames = librosa.beat.beat_track(y=y, sr=sr, units="frames")
        bpm = float(np.atleast_1d(tempo)[0])
        beats = [round(float(t), 3) for t in librosa.frames_to_time(beat_frames, sr=sr)]
        interval = 60.0 / bpm if bpm > 0 else 0.5
        # 4/4 下拍：取节拍序列与强拍能量的最优相位
        S = np.abs(librosa.stft(y, hop_length=512))
        rms = S.sum(axis=0)
        frame_times = librosa.frames_to_time(np.arange(len(rms)), sr=sr)
        phases = []
        for ph in range(4):
            idx = [int(np.argmin(np.abs(frame_times - b))) for b in beats[ph::4]]
            phases.append(np.mean([rms[min(i, len(rms) - 1)] for i in idx]) if idx else 0)
        best = int(np.argmax(phases))
        downbeats = beats[best::4]
        onsets = [round(float(t), 3) for t in librosa.onset.onset_detect(y=y, sr=sr, units="time")]
        kicks = [round(float(t), 3) for t in band_onsets(y, sr, 20, 150)]
        snares = [round(float(t), 3) for t in band_onsets(y, sr, 1500, 4000)]
        sec_rms = [round(float(v), 4) for v in librosa.feature.rms(y=y, frame_length=2048, hop_length=sr)[0]]
        out = {
            "source": src,
            "duration_s": round(dur, 3),
            "bpm": round(bpm, 2),
            "beat_interval_s": round(interval, 4),
            "beats": beats,
            "downbeats_4": downbeats,
            "onset_peaks": onsets,
            "kicks": kicks,
            "snares": snares,
            "sec_rms_energy": sec_rms,
        }
        dst = os.path.join(ROOT, "ref-analysis", f"beatgrid-{vid}.json")
        json.dump(out, open(dst, "w", encoding="utf-8"), ensure_ascii=False, indent=1)
        print(f"[{vid}] bpm={bpm:.1f} beats={len(beats)} dur={dur:.1f}s → {dst}")


if __name__ == "__main__":
    main()
