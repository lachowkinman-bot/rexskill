#!/usr/bin/env python3
"""Validate a store-manager assessment CSV before scoring.

Checks required columns (canonical names or Chinese aliases from
SKILL.md), duplicate manager_id values, completeness of required
cells, and that the five dimension scores are numeric and in 0-100.
Missing values are reported, never treated as 0.

Exit codes: 0 passed, 1 file/parse/output error, 2 validation failed.
Example:
  python scripts/validate_assessment.py --input evals/fixtures/sample_scores.csv
"""
from __future__ import annotations

import argparse
import csv
import json
import sys
from collections import Counter
from pathlib import Path

DIMENSIONS = ["operations", "people", "customer", "cost_control", "communication"]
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


def main(argv=None) -> int:
    parser = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    parser.add_argument("--input", required=True, help="input CSV path (forward slashes ok)")
    parser.add_argument("--output", help="optional JSON report path; default prints to stdout")
    parser.add_argument("--min-completeness", type=float, default=95.0, help="minimum completeness percent (default 95)")
    args = parser.parse_args(argv)

    if not 0 <= args.min_completeness <= 100:
        parser.error("--min-completeness must be between 0 and 100")

    input_path = Path(args.input)
    if not input_path.is_file():
        print(f"error: input file not found: {args.input}", file=sys.stderr)
        return 1

    issues: list[dict] = []
    try:
        with input_path.open("r", encoding="utf-8-sig", newline="") as fh:
            reader = csv.DictReader(fh)
            if reader.fieldnames is None:
                print("error: input CSV has no header row", file=sys.stderr)
                return 1
            fieldnames = [(name or "").strip() for name in reader.fieldnames]
            rows = []
            for raw in reader:
                cleaned = {
                    (key or "").strip(): (value.strip() if isinstance(value, str) else value)
                    for key, value in raw.items()
                    if key is not None
                }
                if not any(v for v in cleaned.values()):
                    continue
                rows.append(cleaned)
    except (OSError, UnicodeDecodeError, csv.Error) as exc:
        print(f"error: cannot read input CSV: {exc}", file=sys.stderr)
        return 1

    resolved: dict[str, str] = {}
    for header in fieldnames:
        canon = REVERSE_ALIASES.get(header)
        if canon and canon not in resolved:
            resolved[canon] = header
    missing_columns = [c for c in REQUIRED if c not in resolved]
    for col in missing_columns:
        issues.append(
            {
                "severity": "error",
                "field": col,
                "message": f"missing required column: {col}",
                "suggestion": "supply the column under its canonical name or a documented alias",
            }
        )

    total_cells = 0
    filled_cells = 0
    manager_ids: list[str] = []
    for idx, row in enumerate(rows, start=2):
        for canon in REQUIRED:
            if canon not in resolved:
                continue
            total_cells += 1
            value = row.get(resolved[canon], "")
            if value in (None, ""):
                issues.append(
                    {
                        "severity": "error",
                        "field": canon,
                        "row": idx,
                        "message": f"row {idx}: {canon} is empty",
                        "suggestion": "supply the value; missing is not 0",
                    }
                )
                continue
            filled_cells += 1
            if canon == "manager_id":
                manager_ids.append(value)
            else:
                try:
                    score = float(value)
                except (TypeError, ValueError):
                    issues.append(
                        {
                            "severity": "error",
                            "field": canon,
                            "row": idx,
                            "message": f"row {idx}: {canon} is not numeric: {value!r}",
                            "suggestion": "convert the score to a number in 0-100",
                        }
                    )
                else:
                    if not 0 <= score <= 100:
                        issues.append(
                            {
                                "severity": "error",
                                "field": canon,
                                "row": idx,
                                "message": f"row {idx}: {canon}={score} is outside 0-100",
                                "suggestion": "correct the score to the 0-100 range",
                            }
                        )

    duplicates = sorted(mid for mid, count in Counter(manager_ids).items() if count > 1)
    for mid in duplicates:
        issues.append(
            {
                "severity": "error",
                "field": "manager_id",
                "message": f"duplicate manager_id value: {mid}",
                "suggestion": "keep one row per manager per assessment period",
            }
        )

    completeness = round(filled_cells / total_cells * 100, 2) if total_cells else 0.0
    if rows and total_cells and completeness < args.min_completeness:
        issues.append(
            {
                "severity": "error",
                "field": "overall",
                "message": f"completeness {completeness}% is below threshold {args.min_completeness}%",
                "suggestion": "fill missing required cells before scoring",
            }
        )
    if not rows:
        issues.append(
            {
                "severity": "error",
                "field": "overall",
                "message": "input CSV contains no data rows",
                "suggestion": "supply at least one manager row",
            }
        )

    report = {
        "source_file": input_path.name,
        "passed": not issues,
        "completeness": completeness,
        "min_completeness": args.min_completeness,
        "total_rows": len(rows),
        "missing_columns": missing_columns,
        "duplicate_manager_ids": duplicates,
        "issues": issues,
    }

    if args.output:
        output_path = Path(args.output)
        try:
            output_path.parent.mkdir(parents=True, exist_ok=True)
            output_path.write_text(json.dumps(report, ensure_ascii=False, indent=2) + "\n", encoding="utf-8")
            json.loads(output_path.read_text(encoding="utf-8"))
        except (OSError, json.JSONDecodeError) as exc:
            print(f"error: cannot write/verify output: {exc}", file=sys.stderr)
            return 1
    else:
        print(json.dumps(report, ensure_ascii=False, indent=2))

    return 0 if report["passed"] else 2


if __name__ == "__main__":
    sys.exit(main())
