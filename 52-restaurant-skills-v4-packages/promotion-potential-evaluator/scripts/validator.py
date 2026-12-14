#!/usr/bin/env python3
"""Validate a candidate scoring table for promotion-potential-evaluator.

Standard library only. Usage:
    python scripts/validator.py --input evals/fixtures/candidates.csv

Exit codes: 0 = validation passed, 2 = validation failed,
3 = usage / IO / parse error. A JSON summary is printed to stdout.
"""

import argparse
import csv
import json
import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent))
from config import DIMENSIONS, MIN_EVIDENCE_MONTHS, REQUIRED_COLUMNS, SCORE_MAX, SCORE_MIN


class InputError(Exception):
    """Raised for IO or parse problems (exit code 3)."""


def load_rows(path):
    """Load a CSV scoring table into a list of dict rows."""
    p = Path(path)
    if not p.is_file():
        raise InputError(f"input file not found: {path}")
    try:
        with p.open("r", encoding="utf-8-sig", newline="") as fh:
            reader = csv.DictReader(fh)
            if not reader.fieldnames:
                raise InputError("input CSV has no header row")
            rows = [row for row in reader if any((v or "").strip() for v in row.values())]
    except OSError as exc:
        raise InputError(f"cannot read input file: {exc}") from exc
    if not rows:
        raise InputError("input CSV contains no data rows")
    return reader.fieldnames, rows


def validate_rows(fieldnames, rows, config=None):
    """Return a validation summary dict for parsed candidate rows."""
    issues = []

    def issue(level, field, message):
        issues.append({"level": level, "field": field, "message": message})

    for col in REQUIRED_COLUMNS:
        if col not in fieldnames:
            issue("error", col, f"缺少必需列: {col}")

    seen_ids = set()
    for idx, row in enumerate(rows, start=2):
        cid = (row.get("candidate_id") or "").strip()
        label = cid or f"第{idx}行"
        if not cid:
            issue("error", "candidate_id", f"第{idx}行缺少 candidate_id")
        elif cid in seen_ids:
            issue("error", "candidate_id", f"候选人代号重复: {cid}")
        seen_ids.add(cid)

        for dim in DIMENSIONS:
            if dim not in fieldnames:
                continue
            raw = (row.get(dim) or "").strip()
            if not raw:
                issue("error", dim, f"{label} 的 {dim} 为空，缺少该维度评分")
                continue
            try:
                value = float(raw)
            except ValueError:
                issue("error", dim, f"{label} 的 {dim} 非数值: {raw!r}")
                continue
            if not (SCORE_MIN <= value <= SCORE_MAX):
                issue("error", dim, f"{label} 的 {dim}={value} 超出 {SCORE_MIN}-{SCORE_MAX} 范围")

        if "evidence_months" in fieldnames:
            raw = (row.get("evidence_months") or "").strip()
            try:
                months = float(raw)
            except ValueError:
                issue("error", "evidence_months", f"{label} 的 evidence_months 非数值: {raw!r}")
            else:
                if months < MIN_EVIDENCE_MONTHS:
                    issue("warning", "evidence_months",
                          f"{label} 证据月份仅 {months:g}，低于 {MIN_EVIDENCE_MONTHS} 个月，结论须降档")

    total_cells = len(REQUIRED_COLUMNS) * len(rows)
    present = sum(1 for r in rows for c in REQUIRED_COLUMNS if (r.get(c) or "").strip())
    completeness = round(present / total_cells * 100, 2) if total_cells else 0.0

    errors = sum(1 for i in issues if i["level"] == "error")
    warnings = sum(1 for i in issues if i["level"] == "warning")
    return {
        "passed": errors == 0,
        "completeness": completeness,
        "candidate_count": len(rows),
        "errors": errors,
        "warnings": warnings,
        "issues": issues,
    }


class DataValidator:
    """Compatibility wrapper keeping the previous class-style entry point."""

    def __init__(self, fieldnames, rows):
        self.fieldnames = fieldnames
        self.rows = rows

    def run_full_validation(self, config=None):
        required = list((config or {}).get("required_columns", REQUIRED_COLUMNS))
        _ = required  # column set is fixed by scripts/config.py
        return validate_rows(self.fieldnames, self.rows, config)


def validate_dataframe(fieldnames, rows, config=None):
    """Validate parsed rows (name kept for callers of the previous API)."""
    return validate_rows(fieldnames, rows, config)


class ArgumentParser(argparse.ArgumentParser):
    def error(self, message):
        self.print_usage(sys.stderr)
        print(f"error: {message}", file=sys.stderr)
        raise SystemExit(3)


def main(argv=None):
    parser = ArgumentParser(description="Validate a promotion candidate scoring CSV.")
    parser.add_argument("--input", required=True, help="path to candidate scoring CSV (use forward slashes)")
    args = parser.parse_args(argv)
    try:
        fieldnames, rows = load_rows(args.input)
    except InputError as exc:
        print(json.dumps({"passed": False, "error": str(exc)}, ensure_ascii=False, indent=2), file=sys.stderr)
        return 3
    result = validate_rows(fieldnames, rows)
    print(json.dumps(result, ensure_ascii=False, indent=2))
    return 0 if result["passed"] else 2


if __name__ == "__main__":
    sys.exit(main())
