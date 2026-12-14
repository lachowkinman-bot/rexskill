#!/usr/bin/env python3
"""Deterministic attendance / labor-hour summary for a single restaurant store.

Reads a CSV export with one row per employee per day, validates required
columns, and computes scheduled vs actual hours, overtime, shortfall,
absence, and revenue per labor hour (revenue is a store-day figure and is
de-duplicated by date, never summed across employee rows).

Exit codes:
  0  success (and output file, if requested, was written and verified)
  1  validation failed (completeness below threshold, conflicting daily
     revenue) or output verification failed
  2  input error (missing/unreadable file, unsupported name, empty file,
     missing required columns, unparseable date/number)

Usage:
  python scripts/analyze_attendance.py --input attendance.csv \
      --output out/summary.json
"""
from __future__ import annotations

import argparse
import csv
import json
import sys
from collections import defaultdict
from datetime import date
from pathlib import Path

REQUIRED_FIELDS = ("date", "employee_id", "scheduled_hours", "actual_hours")

# Lower-cased header aliases -> canonical field name.
COLUMN_ALIASES = {
    "date": "date",
    "日期": "date",
    "考勤日期": "date",
    "工作日期": "date",
    "day": "date",
    "employee_id": "employee_id",
    "employee": "employee_id",
    "员工编号": "employee_id",
    "员工工号": "employee_id",
    "工号": "employee_id",
    "员工id": "employee_id",
    "员工": "employee_id",
    "scheduled_hours": "scheduled_hours",
    "scheduled": "scheduled_hours",
    "排班工时": "scheduled_hours",
    "计划工时": "scheduled_hours",
    "应出勤工时": "scheduled_hours",
    "班次工时": "scheduled_hours",
    "actual_hours": "actual_hours",
    "actual": "actual_hours",
    "实际工时": "actual_hours",
    "出勤工时": "actual_hours",
    "实出勤工时": "actual_hours",
    "工作时长": "actual_hours",
    "absence_hours": "absence_hours",
    "absent_hours": "absence_hours",
    "缺勤工时": "absence_hours",
    "请假工时": "absence_hours",
    "缺勤时长": "absence_hours",
    "revenue": "revenue",
    "营业额": "revenue",
    "日营业额": "revenue",
    "门店营业额": "revenue",
    "sales_revenue": "revenue",
    "orders": "orders",
    "订单数": "orders",
    "单量": "orders",
}


class InputError(ValueError):
    """User-fixable input problem -> exit code 2."""


def _canonical(header: str) -> str | None:
    return COLUMN_ALIASES.get(header.strip().lower())


def _parse_date(value: str, row_no: int) -> date:
    text = value.strip().replace("/", "-")
    try:
        return date.fromisoformat(text)
    except ValueError:
        raise InputError(f"row {row_no}: invalid date {value!r} (expected YYYY-MM-DD)")


def _parse_number(value: str | None, field: str, row_no: int) -> float | None:
    if value is None or value.strip() == "":
        return None
    try:
        return float(value.strip())
    except ValueError:
        raise InputError(f"row {row_no}: invalid number for {field}: {value!r}")


def load_rows(path: Path) -> tuple[list[dict], list[str]]:
    """Load and normalize attendance CSV rows.

    Returns (rows, present_fields). Each row keeps only canonical fields.
    """
    if not path.is_file():
        raise InputError(f"input file not found: {path}")
    if path.suffix.lower() != ".csv":
        raise InputError(
            f"unsupported input type {path.suffix!r}: expected .csv "
            "(convert .xlsx to .csv first, or paste the table as CSV text)"
        )
    try:
        with path.open(newline="", encoding="utf-8-sig") as handle:
            reader = csv.reader(handle)
            try:
                header = next(reader)
            except StopIteration:
                raise InputError("input file is empty (no header row)")
            mapping: dict[int, str] = {}
            present: list[str] = []
            for idx, raw in enumerate(header):
                canon = _canonical(raw)
                if canon and canon not in mapping.values():
                    mapping[idx] = canon
                    present.append(canon)
            missing = [f for f in REQUIRED_FIELDS if f not in present]
            if missing:
                raise InputError(
                    "missing required column(s): "
                    + ", ".join(missing)
                    + " (need date, employee_id, scheduled_hours, actual_hours; "
                    "rename headers to a documented alias or add the column)"
                )
            rows: list[dict] = []
            for row_no, raw_row in enumerate(reader, start=2):
                if not raw_row or all(not c.strip() for c in raw_row):
                    continue
                record: dict = {}
                for idx, field in mapping.items():
                    record[field] = raw_row[idx] if idx < len(raw_row) else ""
                day = _parse_date(record.get("date", ""), row_no)
                employee = (record.get("employee_id") or "").strip()
                row: dict = {
                    "date": day.isoformat(),
                    "employee_id": employee,
                    "row": row_no,
                }
                for field in ("scheduled_hours", "actual_hours", "absence_hours", "revenue", "orders"):
                    if field in present:
                        row[field] = _parse_number(record.get(field), field, row_no)
                rows.append(row)
    except OSError as exc:
        raise InputError(f"cannot read input file {path}: {exc}") from exc
    if not rows:
        raise InputError("input file contains no data rows")
    return rows, present


def completeness(rows: list[dict], present: list[str]) -> float:
    fields = [f for f in REQUIRED_FIELDS if f in present]
    total = len(rows) * len(fields)
    filled = 0
    for row in rows:
        for field in fields:
            value = row.get(field)
            if value is not None and value != "":
                filled += 1
    return round(100.0 * filled / total, 2) if total else 0.0


def _empty_bucket() -> dict:
    return {
        "records": 0,
        "scheduled_hours": 0.0,
        "actual_hours": 0.0,
        "overtime_hours": 0.0,
        "shortfall_hours": 0.0,
        "absence_hours": 0.0,
    }


def _accumulate(bucket: dict, row: dict) -> None:
    scheduled = row.get("scheduled_hours") or 0.0
    actual = row.get("actual_hours") or 0.0
    bucket["records"] += 1
    bucket["scheduled_hours"] += scheduled
    bucket["actual_hours"] += actual
    bucket["overtime_hours"] += max(actual - scheduled, 0.0)
    bucket["shortfall_hours"] += max(scheduled - actual, 0.0)
    bucket["absence_hours"] += row.get("absence_hours") or 0.0


def _finalize(bucket: dict) -> dict:
    scheduled = round(bucket["scheduled_hours"], 2)
    actual = round(bucket["actual_hours"], 2)
    out = {
        "records": bucket["records"],
        "scheduled_hours": scheduled,
        "actual_hours": actual,
        "variance_hours": round(actual - scheduled, 2),
        "overtime_hours": round(bucket["overtime_hours"], 2),
        "shortfall_hours": round(bucket["shortfall_hours"], 2),
        "absence_hours": round(bucket["absence_hours"], 2),
        "scheduled_utilization_pct": round(100.0 * actual / scheduled, 2) if scheduled else None,
        "overtime_share_of_actual_pct": round(100.0 * bucket["overtime_hours"] / actual, 2) if actual else None,
    }
    return out


def summarize(rows: list[dict], present: list[str]) -> tuple[dict, list[str]]:
    warnings: list[str] = []
    total = _empty_bucket()
    per_employee: dict[str, dict] = defaultdict(_empty_bucket)
    per_date: dict[str, dict] = defaultdict(_empty_bucket)
    revenue_by_date: dict[str, set[float]] = defaultdict(set)
    orders_by_date: dict[str, set[float]] = defaultdict(set)

    for row in rows:
        _accumulate(total, row)
        _accumulate(per_employee[row["employee_id"] or "(blank)"], row)
        _accumulate(per_date[row["date"]], row)
        if row.get("revenue") is not None:
            revenue_by_date[row["date"]].add(row["revenue"])
        if row.get("orders") is not None:
            orders_by_date[row["date"]].add(float(row["orders"]))

    for day, values in sorted(revenue_by_date.items()):
        if len(values) > 1:
            warnings.append(f"conflicting revenue values on {day}: {sorted(values)} (first value used)")
    for day, values in sorted(orders_by_date.items()):
        if len(values) > 1:
            warnings.append(f"conflicting order counts on {day}: {sorted(values)} (first value used)")

    revenue_total = None
    revenue_per_labor_hour = None
    if revenue_by_date:
        revenue_total = round(sum(min(v) for v in revenue_by_date.values()), 2)
        if total["actual_hours"]:
            revenue_per_labor_hour = round(revenue_total / total["actual_hours"], 2)
    orders_total = None
    if orders_by_date:
        orders_total = int(round(sum(min(v) for v in orders_by_date.values())))

    dates_sorted = sorted(per_date)
    summary = {
        "records": len(rows),
        "employees": sorted(per_employee),
        "date_range": {"min": dates_sorted[0], "max": dates_sorted[-1], "days": len(dates_sorted)},
        "completeness_pct": completeness(rows, present), 
        "totals": _finalize(total),
        "revenue_total": revenue_total,
        "orders_total": orders_total,
        "revenue_per_actual_labor_hour": revenue_per_labor_hour,
        "per_employee": {k: _finalize(v) for k, v in sorted(per_employee.items())},
        "per_date": {k: _finalize(v) for k, v in sorted(per_date.items())},
        "warnings": warnings,
    }
    return summary, warnings


def analyze_file(path: Path) -> dict:
    rows, present = load_rows(path)
    summary, _warnings = summarize(rows, present)
    summary["input"] = path.name
    summary["fields_present"] = sorted(present)
    return summary


def _verify_output(path: Path) -> bool:
    try:
        data = json.loads(path.read_text(encoding="utf-8"))
    except (OSError, json.JSONDecodeError):
        return False
    return isinstance(data, dict) and "totals" in data and path.stat().st_size > 0


def main(argv: list[str] | None = None) -> int:
    parser = argparse.ArgumentParser(description=__doc__.splitlines()[0])
    parser.add_argument("--input", required=True, help="attendance CSV path (one row per employee per day)")
    parser.add_argument("--output", default=None, help="optional JSON summary output path")
    parser.add_argument(
        "--min-completeness",
        type=float,
        default=95.0,
        help="minimum completeness %% for required fields (default 95)",
    )
    args = parser.parse_args(argv)
    if not (0.0 <= args.min_completeness <= 100.0):
        parser.error("--min-completeness must be between 0 and 100")

    input_path = Path(args.input)
    try:
        summary = analyze_file(input_path)
    except InputError as exc:
        print(f"error: {exc}", file=sys.stderr)
        return 2

    failed = False
    if summary["completeness_pct"] < args.min_completeness:
        print(
            f"error: completeness {summary['completeness_pct']}% is below "
            f"--min-completeness {args.min_completeness}%",
            file=sys.stderr,
        )
        failed = True
    if summary["warnings"]:
        failed = failed or any(w.startswith("conflicting") for w in summary["warnings"])

    if args.output:
        output_path = Path(args.output)
        try:
            output_path.parent.mkdir(parents=True, exist_ok=True)
            output_path.write_text(
                json.dumps(summary, ensure_ascii=False, indent=2) + "\n", encoding="utf-8"
            )
        except OSError as exc:
            print(f"error: cannot write output {output_path}: {exc}", file=sys.stderr)
            return 1
        if not _verify_output(output_path):
            print(f"error: output verification failed for {output_path}", file=sys.stderr)
            return 1

    print(json.dumps(summary, ensure_ascii=False, indent=2))
    return 1 if failed else 0


if __name__ == "__main__":
    sys.exit(main())
