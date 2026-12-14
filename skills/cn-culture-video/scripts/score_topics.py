# -*- coding: utf-8 -*-
"""Five-dimension topic scoring (offline, deterministic).

Ranks candidate topics with the fixed rubric used for this series:
  D1 material volume 30% | D2 material usability 25% | D3 series fit 20%
  D4 visual carrying capacity 15% | D5 audience value 10%
Hard gate: measured volume below --min-volume (default 40) is eliminated
before ranking, however high the other scores are (see references/
topic-scoring.md for the golden/failure examples behind this rule).

This script never touches the network and never needs CN_VIDEO_ROOT:
the caller passes an explicit --config JSON file. Config schema:

  {"topics": [
    {"id": "example-id", "name": "显示名", "volume": 1200,
     "scores": {"D1": 5, "D2": 4, "D3": 4, "D4": 4, "D5": 3}}]}

Flat per-topic keys d1..d5 are also accepted. Scores must be 0-5.

Usage:
    python scripts/score_topics.py --config <topics.json>
    python scripts/score_topics.py --config <topics.json> --out <report.json>

Exit codes: 0 = ranked at least one topic; 1 = every topic eliminated
by the hard gate; 2 = missing/invalid config or rubric.
"""
import argparse
import io
import json
import os
import sys

sys.stdout = io.TextIOWrapper(sys.stdout.buffer, encoding="utf-8")

DEFAULT_WEIGHTS = {"D1": 0.30, "D2": 0.25, "D3": 0.20, "D4": 0.15, "D5": 0.10}
DIMENSIONS = ("D1", "D2", "D3", "D4", "D5")


def die(msg):
    print(msg, file=sys.stderr)
    sys.exit(2)


def load_json(path, what):
    try:
        with open(path, encoding="utf-8") as f:
            return json.load(f)
    except FileNotFoundError:
        die(f"错误：{what}文件不存在：{path}（用 --config 显式给出路径）")
    except json.JSONDecodeError as exc:
        die(f"错误：{what}不是合法 JSON（{path}）：{exc}")


def load_rubric(explicit):
    weights = dict(DEFAULT_WEIGHTS)
    min_volume = 40
    path = explicit
    if not path:
        here = os.path.dirname(os.path.abspath(__file__))
        cand = os.path.join(here, "topic_rubric.json")
        path = cand if os.path.exists(cand) else None
    if path:
        data = load_json(path, "量尺")
        if isinstance(data, dict):
            w = data.get("weights") or {}
            for k in DIMENSIONS:
                if k in w:
                    weights[k] = float(w[k])
            if "min_volume" in data:
                min_volume = int(data["min_volume"])
    total = sum(weights.values())
    if abs(total - 1.0) > 1e-6:
        die(f"错误：量尺权重之和应为 1，当前为 {total}（{path}）")
    return weights, min_volume


def topic_scores(topic):
    raw = topic.get("scores") or {}
    out = {}
    for dim in DIMENSIONS:
        v = raw.get(dim, topic.get(dim.lower()))
        if v is None:
            die(
                f"错误：主题 {topic.get('id', '?')} 缺少 {dim} 分"
                "（配置里补 scores 或 d1..d5，范围 0-5）")
        v = float(v)
        if not 0 <= v <= 5:
            die(f"错误：主题 {topic.get('id', '?')} 的 {dim}={v} 超出 0-5")
        out[dim] = v
    return out


def score_topics(topics, weights, min_volume):
    ranked, eliminated, seen = [], [], set()
    for t in topics:
        if not isinstance(t, dict) or not t.get("id"):
            die("错误：每个主题必须有 id")
        if t["id"] in seen:
            die(f"错误：主题 id 重复：{t['id']}")
        seen.add(t["id"])
        if "volume" not in t:
            die(f"错误：主题 {t['id']} 缺少 volume（综合量级实测值）")
        volume = float(t["volume"])
        if volume < 0:
            die(f"错误：主题 {t['id']} 的 volume 不能为负")
        scores = topic_scores(t)
        total = sum(scores[d] * weights[d] for d in DIMENSIONS)
        row = {"id": t["id"], "name": t.get("name") or t["id"],
               "volume": volume, "scores": scores, "total": round(total, 2)}
        if volume < min_volume:
            row["reason"] = f"综合量级 {volume:g} < 硬门槛 {min_volume}"
            eliminated.append(row)
        else:
            ranked.append(row)
    ranked.sort(key=lambda r: (-r["total"], -r["volume"], r["id"]))
    return ranked, eliminated


def main(argv=None):
    ap = argparse.ArgumentParser(
        description="五维选题尺子：离线加权排序 + 综合量级硬门槛（<40 淘汰）。")
    ap.add_argument("--config", required=True,
                    help="主题配置 JSON（含 topics[]：id/name/volume/scores）")
    ap.add_argument("--rubric", default=None,
                    help="量尺 JSON（weights/min_volume）；缺省读同目录 topic_rubric.json")
    ap.add_argument("--min-volume", type=int, default=None,
                    help="硬门槛综合量级（覆盖量尺文件，默认 40）")
    ap.add_argument("--out", default=None, help="把排序结果写成 JSON 报告")
    args = ap.parse_args(argv)

    weights, rubric_min = load_rubric(args.rubric)
    min_volume = args.min_volume if args.min_volume is not None else rubric_min

    data = load_json(args.config, "主题配置")
    topics = data.get("topics") if isinstance(data, dict) else data
    if not isinstance(topics, list) or not topics:
        die("错误：配置里没有 topics[]（非空数组）")

    ranked, eliminated = score_topics(topics, weights, min_volume)

    print("=== 五维选题排序（D1 素材厚度30% D2 可用性25% D3 互补20% D4 视觉15% D5 观众10%）===")
    for i, r in enumerate(ranked, 1):
        s = " ".join(f"{d}={r['scores'][d]:g}" for d in DIMENSIONS)
        print(f"{i:>2}. {r['id']:<16} {r['name']:<18} 总分 {r['total']:.2f} "
              f"量级 {r['volume']:g} | {s}")
    if eliminated:
        print(f"\n--- 硬门槛淘汰（量级 < {min_volume}，不参与排序）---")
        for r in eliminated:
            print(f"    {r['id']:<16} {r['name']:<18} 总分 {r['total']:.2f} | {r['reason']}")
    if not ranked:
        print("\n结论：全部主题被硬门槛淘汰——先补探针/素材量再重跑，不要临场改尺子。")

    if args.out:
        report = {"weights": weights, "min_volume": min_volume,
                  "ranked": ranked, "eliminated": eliminated}
        with open(args.out, "w", encoding="utf-8", newline="\n") as f:
            json.dump(report, f, ensure_ascii=False, indent=1)
        print(f"\n报告 → {args.out}")

    return 0 if ranked else 1


if __name__ == "__main__":
    sys.exit(main())
