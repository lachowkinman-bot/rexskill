#!/usr/bin/env python3
"""Restaurant AI maturity scorer (standard library only).

Reads per-dimension self-assessment scores (JSON or CSV), validates them,
caps evidence-free high scores at level 2, computes the weighted overall
score/level, and flags inflated scores, small samples, and dimension gaps.

Exit codes: 0 = success (warnings possible), 2 = input validation failed,
1 = file read/write failure.
"""
from __future__ import annotations

import argparse
import csv
import json
import sys
from pathlib import Path

# key -> (display name, weight); weights must sum to 1.0
DIMENSIONS = {
    "strategy_governance": ("战略与治理", 0.20),
    "data_foundation": ("数据基础", 0.20),
    "ai_scenarios": ("AI 场景应用", 0.20),
    "people_skills": ("人员与技能", 0.15),
    "operations_integration": ("运营融合", 0.15),
    "measurement_risk": ("度量与风险治理", 0.10),
}
EVIDENCE_MIN_CHARS = 10
EVIDENCE_CAP = 2
SMALL_SAMPLE_THRESHOLD = 5

# (upper bound, level number, level name); score is in [1.0, 5.0]
LEVEL_BANDS = [
    (1.8, 1, "初始级"),
    (2.8, 2, "探索级"),
    (3.8, 3, "应用级"),
    (4.5, 4, "成熟级"),
    (5.01, 5, "优化级"),
]


def level_for(score: float) -> tuple[int, str]:
    for bound, number, name in LEVEL_BANDS:
        if score < bound:
            return number, name
    return 5, "优化级"


def load_rows(path: Path) -> list[dict]:
    suffix = path.suffix.lower()
    if suffix == ".csv":
        with path.open(newline="", encoding="utf-8-sig") as fh:
            return [dict(row) for row in csv.DictReader(fh)]
    if suffix == ".json":
        data = json.loads(path.read_text(encoding="utf-8"))
        if isinstance(data, dict) and isinstance(data.get("scores"), list):
            return data["scores"]
        if isinstance(data, list):
            return data
        raise ValueError("JSON 输入须为数组，或含 'scores' 数组的对象")
    raise ValueError(f"不支持的输入格式: {path.suffix}（仅支持 .json / .csv）")


def score_rows(rows: list[dict]) -> tuple[dict, list[str]]:
    """Return (report, errors). Errors are fatal (exit 2); warnings live in report."""
    errors: list[str] = []
    warnings: list[str] = []
    seen: dict[str, dict] = {}

    for row in rows:
        key = str(row.get("dimension", "")).strip()
        if not key:
            errors.append("存在缺少 dimension 字段的行")
            continue
        if key not in DIMENSIONS:
            errors.append(f"未知维度: {key}")
            continue
        if key in seen:
            errors.append(f"维度重复: {key}")
            continue
        seen[key] = row

    for key in DIMENSIONS:
        if key not in seen:
            errors.append(f"缺少维度: {key}")

    parsed: dict[str, dict] = {}
    for key, row in seen.items():
        raw = row.get("score")
        try:
            score = float(raw)
        except (TypeError, ValueError):
            errors.append(f"维度 {key} 的 score 不是数值: {raw!r}")
            continue
        if not 1.0 <= score <= 5.0:
            errors.append(f"维度 {key} 的 score 越界（须在 1-5）: {score}")
            continue
        evidence = str(row.get("evidence", "") or "").strip()
        raw_resp = row.get("respondents")
        try:
            respondents = int(raw_resp) if raw_resp not in (None, "") else None
        except (TypeError, ValueError):
            respondents = None
            warnings.append(f"small-sample: 维度 {key} 的 respondents 不是整数，按缺失处理")
        parsed[key] = {
            "score": score,
            "evidence": evidence,
            "respondents": respondents,
        }

    if errors:
        return {}, errors

    dimensions = []
    total = 0.0
    capped_any = False
    small_any = False
    for key, (name, weight) in DIMENSIONS.items():
        item = parsed[key]
        effective = item["score"]
        evidence_ok = len(item["evidence"]) >= EVIDENCE_MIN_CHARS
        if not evidence_ok and effective > EVIDENCE_CAP:
            warnings.append(
                f"evidence-insufficient: 维度 {key} 证据不足"
                f"（{len(item['evidence'])} 字），分数由 {effective:g} 封顶为 {EVIDENCE_CAP:g}"
            )
            effective = float(EVIDENCE_CAP)
            capped_any = True
        if item["respondents"] is None:
            warnings.append(f"small-sample: 维度 {key} 未记录受访人数，无法排除小样本")
            small_any = True
        elif item["respondents"] < SMALL_SAMPLE_THRESHOLD:
            warnings.append(
                f"small-sample: 维度 {key} 受访人数 {item['respondents']} "
                f"< {SMALL_SAMPLE_THRESHOLD}，置信度低"
            )
            small_any = True
        contribution = round(effective * weight, 4)
        total += contribution
        dimensions.append(
            {
                "key": key,
                "name": name,
                "score": item["score"],
                "effective_score": effective,
                "weight": weight,
                "contribution": contribution,
                "level": level_for(effective)[0],
                "evidence_ok": evidence_ok,
                "respondents": item["respondents"],
            }
        )

    effective_scores = [d["effective_score"] for d in dimensions]
    gap = max(effective_scores) - min(effective_scores)
    if gap >= 2:
        warnings.append(
            f"dimension-gap: 最高与最低维度有效分差距 {gap:g} 级，"
            "总体等级须结合最弱维度解读，勿以高分维度替代短板定级"
        )

    overall = round(total, 2)
    level_number, level_name = level_for(overall)
    weakest = min(dimensions, key=lambda d: d["effective_score"])
    if capped_any or small_any:
        confidence = "low"
    else:
        confidence = "high"

    report = {
        "dimensions": dimensions,
        "overall_score": overall,
        "overall_level": level_number,
        "overall_level_name": level_name,
        "weakest_dimension": weakest["key"],
        "weakest_dimension_name": weakest["name"],
        "confidence": confidence,
        "warnings": warnings,
    }
    return report, []


def main(argv: list[str] | None = None) -> int:
    parser = argparse.ArgumentParser(
        description="餐饮 AI 成熟度评分：校验六维度自评并计算加权等级。"
    )
    parser.add_argument("--input", required=True, help="评分输入文件（.json 或 .csv）")
    parser.add_argument("--output", default=None, help="将结果 JSON 写入该文件（默认输出到标准输出）")
    args = parser.parse_args(argv)

    input_path = Path(args.input)
    try:
        rows = load_rows(input_path)
    except FileNotFoundError:
        print(f"error: 输入文件不存在: {input_path}", file=sys.stderr)
        return 1
    except (OSError, UnicodeDecodeError, json.JSONDecodeError, ValueError) as exc:
        print(f"error: 读取输入失败: {exc}", file=sys.stderr)
        return 1

    report, errors = score_rows(rows)
    if errors:
        for err in errors:
            print(f"error: {err}", file=sys.stderr)
        return 2

    text = json.dumps(report, ensure_ascii=False, indent=2)
    if args.output:
        try:
            Path(args.output).write_text(text + "\n", encoding="utf-8")
        except OSError as exc:
            print(f"error: 写入输出失败: {exc}", file=sys.stderr)
            return 1
    else:
        print(text)
    return 0


if __name__ == "__main__":
    sys.exit(main())
