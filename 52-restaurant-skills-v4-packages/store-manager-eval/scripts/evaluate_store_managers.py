#!/usr/bin/env python3
"""Score restaurant store managers and emit coaching gaps.

Reads a CSV with one row per manager (manager_id plus five 0-100
dimension scores), applies explicit weights, and writes a JSON
scorecard (optionally a CSV scorecard). Missing values are errors,
never filled with 0.

Exit codes: 0 success, 1 file/parse/output error, 2 validation error.
Example:
  python scripts/evaluate_store_managers.py \
      --input evals/fixtures/sample_scores.csv --output out/score.json
"""
from __future__ import annotations

import argparse
import csv
import json
import sys
from collections import Counter
from pathlib import Path

DIMENSIONS = ["operations", "people", "customer", "cost_control", "communication"]
LABELS = {
    "operations": "运营执行",
    "people": "人员管理",
    "customer": "顾客体验",
    "cost_control": "成本控制",
    "communication": "沟通复盘",
}
ALIASES = {
    "manager_id": ["manager_id", "店长ID", "店长编号", "经理ID", "id"],
    "operations": ["operations", "运营执行", "运营管理"],
    "people": ["people", "人员管理", "培训辅导", "团队管理"],
    "customer": ["customer", "顾客体验", "服务体验"],
    "cost_control": ["cost_control", "成本控制", "损耗控制"],
    "communication": ["communication", "沟通复盘", "沟通", "复盘"],
}
REVERSE_ALIASES = {alias: canon for canon, names in ALIASES.items() for alias in names}
REQUIRED = ["manager_id"] + DIMENSIONS
DEFAULT_WEIGHTS = {
    "operations": 0.30,
    "people": 0.25,
    "customer": 0.20,
    "cost_control": 0.15,
    "communication": 0.10,
}
COACHING = {
    "operations": {
        "focus": "开店/收尾巡检与高峰期现场指挥不稳定",
        "action": "连续 4 周按开店清单巡检并记录偏差，每周由直属上级抽查 2 次",
        "verification": "巡检表齐全且复评时 operations 维度分回升",
    },
    "people": {
        "focus": "排班、培训带教或面谈跟进不足",
        "action": "每周完成 2 次员工带教记录并与直属上级复盘排班公平性",
        "verification": "带教记录、培训签到齐全且复评时 people 维度分回升",
    },
    "customer": {
        "focus": "顾客反馈处理与服务恢复动作不到位",
        "action": "建立差评/投诉当天回访清单，每周复盘关闭率并演练 1 次服务恢复",
        "verification": "回访清单关闭率达标且复评时 customer 维度分回升",
    },
    "cost_control": {
        "focus": "盘点、损耗记录或用量控制不严",
        "action": "每周盘点并登记损耗原因，次周晨会通报用量偏差与改进项",
        "verification": "盘点表无漏记且复评时 cost_control 维度分回升",
    },
    "communication": {
        "focus": "晨会、交接班记录或向上反馈不完整",
        "action": "固化晨会与交接班清单，每周末与直属上级做 15 分钟复盘并留痕",
        "verification": "晨会/交接记录连续齐全且复评时 communication 维度分回升",
    },
}


def parse_weights(raw: str | None) -> dict[str, float]:
    if raw is None:
        return dict(DEFAULT_WEIGHTS)
    weights: dict[str, float] = {}
    for part in raw.split(","):
        part = part.strip()
        if not part:
            raise ValueError("weights contains an empty entry")
        if "=" not in part:
            raise ValueError(f"weights entry must be name=value, got: {part!r}")
        name, value = part.split("=", 1)
        name = name.strip()
        if name not in DIMENSIONS:
            raise ValueError(f"unknown dimension in weights: {name!r}")
        if name in weights:
            raise ValueError(f"duplicate dimension in weights: {name!r}")
        try:
            weights[name] = float(value)
        except ValueError:
            raise ValueError(f"weight for {name!r} is not a number: {value!r}") from None
    missing = [d for d in DIMENSIONS if d not in weights]
    if missing:
        raise ValueError(f"weights missing dimensions: {', '.join(missing)}")
    if any(w < 0 for w in weights.values()):
        raise ValueError("weights must be non-negative")
    total = sum(weights.values())
    if abs(total - 1.0) > 1e-6:
        raise ValueError(f"weights must sum to 1.0, got {total:.6f}")
    return weights


def grade(total: float, pass_score: float) -> str:
    if total >= 85:
        return "excellent"
    if total >= pass_score:
        return "competent"
    if total >= pass_score - 15:
        return "developing"
    return "intensive_coaching"


def read_rows(path: Path) -> tuple[list[str], list[dict]]:
    with path.open("r", encoding="utf-8-sig", newline="") as fh:
        reader = csv.DictReader(fh)
        if reader.fieldnames is None:
            raise ValueError("input CSV has no header row")
        fieldnames = [(name or "").strip() for name in reader.fieldnames]
        rows = []
        for raw in reader:
            cleaned = {
                (key or "").strip(): (value.strip() if isinstance(value, str) else value)
                for key, value in raw.items()
                if key is not None
            }
            if not any(v for v in cleaned.values()):
                continue  # tolerate blank lines
            rows.append(cleaned)
    return fieldnames, rows


def main(argv=None) -> int:
    parser = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    parser.add_argument("--input", required=True, help="input CSV path (forward slashes ok)")
    parser.add_argument("--output", required=True, help="output JSON scorecard path")
    parser.add_argument("--csv-output", help="optional output CSV scorecard path")
    parser.add_argument("--weights", help="comma list name=value; must cover all five dimensions and sum to 1.0")
    parser.add_argument("--pass-score", type=float, default=70.0, help="pass threshold for total score (default 70)")
    parser.add_argument("--dimension-floor", type=float, default=60.0, help="any dimension below this is a gap (default 60)")
    args = parser.parse_args(argv)

    for name, value in (("--pass-score", args.pass_score), ("--dimension-floor", args.dimension_floor)):
        if not 0 <= value <= 100:
            parser.error(f"{name} must be between 0 and 100")

    try:
        weights = parse_weights(args.weights)
    except ValueError as exc:
        print(f"error: {exc}", file=sys.stderr)
        return 2

    input_path = Path(args.input)
    if not input_path.is_file():
        print(f"error: input file not found: {args.input}", file=sys.stderr)
        return 1

    try:
        fieldnames, rows = read_rows(input_path)
    except (OSError, UnicodeDecodeError, csv.Error) as exc:
        print(f"error: cannot read input CSV: {exc}", file=sys.stderr)
        return 1
    except ValueError as exc:
        print(f"error: {exc}", file=sys.stderr)
        return 2

    if not rows:
        print("error: input CSV contains no data rows", file=sys.stderr)
        return 2

    # Resolve canonical columns; aliases are matched exactly after stripping.
    resolved: dict[str, str] = {}
    for header in fieldnames:
        canon = REVERSE_ALIASES.get(header)
        if canon and canon not in resolved:
            resolved[canon] = header
    missing_columns = [c for c in REQUIRED if c not in resolved]
    if missing_columns:
        print(
            "error: missing required column(s): "
            + ", ".join(missing_columns)
            + " (accepted aliases are listed in SKILL.md)",
            file=sys.stderr,
        )
        return 2

    errors: list[str] = []
    seen: Counter = Counter()
    parsed: list[dict] = []
    for idx, row in enumerate(rows, start=2):  # CSV line number, header is line 1
        manager_id = row.get(resolved["manager_id"], "")
        if not manager_id:
            errors.append(f"row {idx}: manager_id is empty")
            continue
        seen[manager_id] += 1
        scores: dict[str, float] = {}
        row_ok = True
        for dim in DIMENSIONS:
            raw_value = row.get(resolved[dim], "")
            if raw_value in (None, ""):
                errors.append(f"row {idx} ({manager_id}): {dim} is missing; missing is not 0")
                row_ok = False
                continue
            try:
                score = float(raw_value)
            except (TypeError, ValueError):
                errors.append(f"row {idx} ({manager_id}): {dim} is not numeric: {raw_value!r}")
                row_ok = False
                continue
            if not 0 <= score <= 100:
                errors.append(f"row {idx} ({manager_id}): {dim}={score} is outside 0-100")
                row_ok = False
                continue
            scores[dim] = score
        if row_ok:
            parsed.append({"manager_id": manager_id, "scores": scores})

    duplicates = sorted(mid for mid, count in seen.items() if count > 1)
    if duplicates:
        errors.append("duplicate manager_id value(s): " + ", ".join(duplicates))
    if errors:
        for err in errors:
            print(f"error: {err}", file=sys.stderr)
        return 2

    managers = []
    for entry in parsed:
        scores = entry["scores"]
        total = round(sum(scores[d] * weights[d] for d in DIMENSIONS), 2)
        gaps = []
        for dim in DIMENSIONS:
            if scores[dim] < args.dimension_floor:
                gaps.append(
                    {
                        "dimension": dim,
                        "label": LABELS[dim],
                        "score": scores[dim],
                        "gap_to_floor": round(args.dimension_floor - scores[dim], 2),
                        "focus": COACHING[dim]["focus"],
                        "suggested_action": COACHING[dim]["action"],
                        "verification": COACHING[dim]["verification"],
                    }
                )
        strengths = [LABELS[d] for d in DIMENSIONS if scores[d] >= 85]
        actions = [
            {
                "dimension": gap["dimension"],
                "action": gap["suggested_action"],
                "owner_role": "直属上级（区域经理）",
                "executor_role": "店长本人",
                "due_days": 30,
                "verification": gap["verification"],
            }
            for gap in gaps
        ]
        if not actions:
            actions.append(
                {
                    "dimension": None,
                    "action": "维持当前节奏，选定一项强项做门店内带教分享并记录",
                    "owner_role": "直属上级（区域经理）",
                    "executor_role": "店长本人",
                    "due_days": 30,
                    "verification": "带教分享记录齐全，复评维度分不降低",
                }
            )
        managers.append(
            {
                "manager_id": entry["manager_id"],
                "scores": {d: scores[d] for d in DIMENSIONS},
                "total": total,
                "grade": grade(total, args.pass_score),
                "gaps": gaps,
                "strengths": strengths,
                "coaching_actions": actions,
            }
        )

    result = {
        "source_file": input_path.name,
        "weights": weights,
        "pass_score": args.pass_score,
        "dimension_floor": args.dimension_floor,
        "manager_count": len(managers),
        "managers": managers,
        "summary": {
            "by_grade": dict(sorted(Counter(m["grade"] for m in managers).items())),
            "managers_with_gaps": sum(1 for m in managers if m["gaps"]),
        },
    }

    output_path = Path(args.output)
    try:
        output_path.parent.mkdir(parents=True, exist_ok=True)
        output_path.write_text(json.dumps(result, ensure_ascii=False, indent=2) + "\n", encoding="utf-8")
    except OSError as exc:
        print(f"error: cannot write output: {exc}", file=sys.stderr)
        return 1

    # Verify output round-trips and matches the input row count.
    try:
        reloaded = json.loads(output_path.read_text(encoding="utf-8"))
    except (OSError, json.JSONDecodeError) as exc:
        print(f"error: output verification failed: {exc}", file=sys.stderr)
        return 1
    if reloaded.get("manager_count") != len(managers) or not reloaded.get("managers"):
        print("error: output verification failed: manager_count mismatch", file=sys.stderr)
        return 1

    if args.csv_output:
        csv_path = Path(args.csv_output)
        try:
            csv_path.parent.mkdir(parents=True, exist_ok=True)
            with csv_path.open("w", encoding="utf-8", newline="") as fh:
                writer = csv.writer(fh)
                writer.writerow(["manager_id", "total", "grade", "gap_dimensions"])
                for m in managers:
                    writer.writerow(
                        [
                            m["manager_id"],
                            m["total"],
                            m["grade"],
                            ";".join(g["dimension"] for g in m["gaps"]),
                        ]
                    )
        except OSError as exc:
            print(f"error: cannot write CSV output: {exc}", file=sys.stderr)
            return 1
        with csv_path.open("r", encoding="utf-8", newline="") as fh:
            csv_rows = sum(1 for _ in csv.reader(fh)) - 1
        if csv_rows != len(managers):
            print("error: CSV output verification failed: row count mismatch", file=sys.stderr)
            return 1

    print(f"scored {len(managers)} manager(s); wrote {args.output}")
    return 0


if __name__ == "__main__":
    sys.exit(main())
