#!/usr/bin/env python3
"""Predictive-maintenance risk scoring for restaurant store equipment.

Pure standard library. Reads an equipment-register CSV, validates it,
scores each device 0-100 from maintenance overdue ratio, recent failures,
recent downtime and age, then writes a risk register (CSV) and a summary
(JSON) to the output directory. Scoring rules are documented in
references/formulas.md; this script does not judge safety compliance and
does not replace manufacturer manuals or on-site inspection.

Exit codes:
  0  success (per-row warnings may still be present in the output)
  1  file read/write failure, or output verification failed
  2  input validation failure (missing columns/values, bad dates,
     negative numbers, duplicate equipment_id, empty input)
"""
from __future__ import annotations

import argparse
import csv
import json
import sys
from datetime import date, datetime, timedelta
from pathlib import Path

REQUIRED_COLUMNS = [
    "equipment_id",
    "equipment_type",
    "install_date",
    "last_maintenance_date",
    "failure_count_90d",
    "downtime_hours_90d",
]
OPTIONAL_COLUMNS = ["store_id", "maintenance_interval_days", "run_hours_90d"]

# Starting-point preventive-maintenance intervals (days) by equipment type.
# A per-row maintenance_interval_days in the CSV, or --interval-days on the
# command line, overrides these. Manufacturer manuals always win.
DEFAULT_INTERVALS = {
    "refrigeration": 90,
    "freezer": 90,
    "cooking": 90,
    "dishwashing": 90,
    "exhaust_hood": 90,
    "hvac": 180,
    "hot_water": 180,
    "other": 90,
}


def parse_date(value: str, field: str, row_no: int, errors: list[str]) -> date | None:
    try:
        return datetime.strptime(value.strip(), "%Y-%m-%d").date()
    except ValueError:
        errors.append(
            f"第{row_no}行 {field} 日期无效: {value!r}（应为 YYYY-MM-DD）"
        )
        return None


def parse_nonnegative(value: str, field: str, row_no: int, errors: list[str]) -> float | None:
    try:
        number = float(value)
    except (TypeError, ValueError):
        errors.append(f"第{row_no}行 {field} 不是数值: {value!r}")
        return None
    if number < 0:
        errors.append(f"第{row_no}行 {field} 不能为负数: {value!r}")
        return None
    return number


def _clamp01(x: float) -> float:
    return max(0.0, min(1.0, x))


def _num(x):
    """Render integral floats as ints (5.0 -> 5) for readable output."""
    if x is None:
        return None
    return int(x) if float(x).is_integer() else x


def score_row(row: dict, as_of: date, global_interval: int | None,
              default_interval: int) -> dict:
    days_since = (as_of - row["last_maintenance_date"]).days
    age_years = (as_of - row["install_date"]).days / 365.25
    interval = row.get("maintenance_interval_days") or global_interval or default_interval
    ratio = days_since / interval if interval else 0.0

    schedule = round(_clamp01(ratio - 0.5) * 40, 1)          # 0-40, full at ratio >= 1.5
    failures = round(min(row["failure_count_90d"], 6) / 6 * 30, 1)  # 0-30
    downtime = round(min(row["downtime_hours_90d"], 20) / 20 * 20, 1)  # 0-20
    age = round(min(age_years, 10.0), 1)                      # 0-10
    total = round(schedule + failures + downtime + age, 1)

    if total >= 70:
        level = "high"
    elif total >= 45:
        level = "medium"
    else:
        level = "low"

    warnings: list[str] = []
    if days_since > interval:
        warnings.append("已逾期保养")
    if row["failure_count_90d"] >= 3:
        warnings.append("近90天故障≥3次，疑似重复故障，需做5Why复盘")
    if row["downtime_hours_90d"] >= 10:
        warnings.append("近90天停机≥10小时")
    if row.get("_unknown_type"):
        warnings.append("未知设备类型，已按 other 的90天周期估算，请确认类型")
    if not row.get("run_hours_90d"):
        warnings.append("缺少近90天运行计数，置信度降低（未计入评分）")

    due = row["last_maintenance_date"] + timedelta(days=int(interval))
    return {
        "equipment_id": row["equipment_id"],
        "store_id": row.get("store_id", ""),
        "equipment_type": row["equipment_type"],
        "install_date": row["install_date"].isoformat(),
        "last_maintenance_date": row["last_maintenance_date"].isoformat(),
        "maintenance_interval_days": int(interval),
        "due_date": due.isoformat(),
        "days_since_last_maintenance": days_since,
        "days_to_due": int(interval) - days_since,
        "overdue": days_since > interval,
        "failure_count_90d": _num(row["failure_count_90d"]),
        "downtime_hours_90d": _num(row["downtime_hours_90d"]),
        "run_hours_90d": _num(row.get("run_hours_90d")),
        "risk_score": total,
        "risk_level": level,
        "score_schedule": schedule,
        "score_failures": failures,
        "score_downtime": downtime,
        "score_age": age,
        "warnings": warnings,
    }


def main(argv=None) -> int:
    parser = argparse.ArgumentParser(
        description="Score restaurant equipment maintenance risk from a CSV register."
    )
    parser.add_argument("--input", required=True, help="input equipment CSV path")
    parser.add_argument("--output-dir", default=".",
                        help="output directory (default: current directory)")
    parser.add_argument("--as-of", default=None,
                        help="assessment date YYYY-MM-DD (default: today)")
    parser.add_argument("--interval-days", type=int, default=None,
                        help="override default maintenance interval for all rows "
                             "without a per-row maintenance_interval_days")
    args = parser.parse_args(argv)

    if args.as_of:
        try:
            as_of = datetime.strptime(args.as_of, "%Y-%m-%d").date()
        except ValueError:
            parser.error(f"--as-of 日期无效: {args.as_of!r}（应为 YYYY-MM-DD）")
    else:
        as_of = date.today()

    input_path = Path(args.input)
    if not input_path.is_file():
        print(f"error: 输入文件不存在: {input_path}", file=sys.stderr)
        return 1

    try:
        with input_path.open(newline="", encoding="utf-8-sig") as fh:
            reader = csv.DictReader(fh)
            fieldnames = [(f or "").strip() for f in (reader.fieldnames or [])]
            raw_rows = list(reader)
    except OSError as exc:
        print(f"error: 读取输入失败: {exc}", file=sys.stderr)
        return 1

    if not fieldnames or not raw_rows:
        print("error: 输入为空（缺少表头或没有任何数据行）", file=sys.stderr)
        return 2

    missing = [c for c in REQUIRED_COLUMNS if c not in fieldnames]
    if missing:
        print(f"error: 缺少必需列: {', '.join(missing)}", file=sys.stderr)
        return 2

    errors: list[str] = []
    seen_ids: dict[str, int] = {}
    parsed_rows: list[dict] = []
    for idx, raw in enumerate(raw_rows):
        row_no = idx + 2  # header is line 1
        row = {(k or "").strip(): ("" if v is None else str(v).strip())
               for k, v in raw.items()}

        for col in REQUIRED_COLUMNS:
            if not row.get(col):
                errors.append(f"第{row_no}行 {col} 为空")

        equipment_id = row.get("equipment_id", "")
        if equipment_id:
            if equipment_id in seen_ids:
                errors.append(
                    f"第{row_no}行 重复 equipment_id: {equipment_id}"
                    f"（首次出现在第{seen_ids[equipment_id]}行）"
                )
            else:
                seen_ids[equipment_id] = row_no

        install = parse_date(row.get("install_date", ""), "install_date", row_no, errors) \
            if row.get("install_date") else None
        last_mnt = parse_date(row.get("last_maintenance_date", ""),
                              "last_maintenance_date", row_no, errors) \
            if row.get("last_maintenance_date") else None
        if install and install > as_of:
            errors.append(f"第{row_no}行 install_date 晚于评估日期 {as_of.isoformat()}")
        if last_mnt and last_mnt > as_of:
            errors.append(f"第{row_no}行 last_maintenance_date 晚于评估日期 {as_of.isoformat()}")

        failures = parse_nonnegative(row.get("failure_count_90d", ""),
                                     "failure_count_90d", row_no, errors) \
            if row.get("failure_count_90d") else None
        downtime = parse_nonnegative(row.get("downtime_hours_90d", ""),
                                     "downtime_hours_90d", row_no, errors) \
            if row.get("downtime_hours_90d") else None

        interval_days = None
        if row.get("maintenance_interval_days"):
            parsed = parse_nonnegative(row["maintenance_interval_days"],
                                       "maintenance_interval_days", row_no, errors)
            if parsed is not None:
                if parsed <= 0:
                    errors.append(f"第{row_no}行 maintenance_interval_days 必须为正数")
                else:
                    interval_days = int(parsed)

        run_hours = None
        if row.get("run_hours_90d"):
            run_hours = parse_nonnegative(row["run_hours_90d"],
                                          "run_hours_90d", row_no, errors)

        eq_type = row.get("equipment_type", "")
        unknown_type = bool(eq_type) and eq_type.strip().lower() not in DEFAULT_INTERVALS

        parsed_rows.append({
            "equipment_id": equipment_id,
            "store_id": row.get("store_id", ""),
            "equipment_type": eq_type,
            "install_date": install,
            "last_maintenance_date": last_mnt,
            "maintenance_interval_days": interval_days,
            "failure_count_90d": failures,
            "downtime_hours_90d": downtime,
            "run_hours_90d": run_hours,
            "_unknown_type": unknown_type,
        })

    if errors:
        for err in errors:
            print(f"error: {err}", file=sys.stderr)
        return 2

    items = []
    for row in parsed_rows:
        default_interval = DEFAULT_INTERVALS.get(
            row["equipment_type"].strip().lower(), DEFAULT_INTERVALS["other"])
        items.append(score_row(row, as_of, args.interval_days, default_interval))
    items.sort(key=lambda it: (-it["risk_score"], it["due_date"], it["equipment_id"]))

    summary = {
        "as_of": as_of.isoformat(),
        "total_equipment": len(items),
        "high_risk_count": sum(1 for it in items if it["risk_level"] == "high"),
        "medium_risk_count": sum(1 for it in items if it["risk_level"] == "medium"),
        "low_risk_count": sum(1 for it in items if it["risk_level"] == "low"),
        "overdue_count": sum(1 for it in items if it["overdue"]),
        "items": items,
    }

    output_dir = Path(args.output_dir)
    register_path = output_dir / "maintenance_risk_register.csv"
    summary_path = output_dir / "maintenance_summary.json"
    csv_fields = [
        "equipment_id", "store_id", "equipment_type", "install_date",
        "last_maintenance_date", "maintenance_interval_days", "due_date",
        "days_since_last_maintenance", "days_to_due", "overdue",
        "failure_count_90d", "downtime_hours_90d", "run_hours_90d",
        "risk_score", "risk_level", "score_schedule", "score_failures",
        "score_downtime", "score_age", "warnings",
    ]
    try:
        output_dir.mkdir(parents=True, exist_ok=True)
        with register_path.open("w", newline="", encoding="utf-8") as fh:
            writer = csv.DictWriter(fh, fieldnames=csv_fields)
            writer.writeheader()
            for it in items:
                out_row = dict(it)
                out_row["warnings"] = "; ".join(it["warnings"])
                writer.writerow({k: out_row.get(k, "") for k in csv_fields})
        summary_path.write_text(
            json.dumps(summary, ensure_ascii=False, indent=2), encoding="utf-8")
    except OSError as exc:
        print(f"error: 写入输出失败: {exc}", file=sys.stderr)
        return 1

    # Output verification: files exist, register row count matches, JSON parses.
    try:
        with register_path.open(newline="", encoding="utf-8") as fh:
            written = list(csv.DictReader(fh))
        json.loads(summary_path.read_text(encoding="utf-8"))
        if len(written) != len(items):
            print("error: 输出校验失败，风险清单行数与输入不一致", file=sys.stderr)
            return 1
    except (OSError, json.JSONDecodeError) as exc:
        print(f"error: 输出校验失败: {exc}", file=sys.stderr)
        return 1

    print(json.dumps(summary, ensure_ascii=False, indent=2))
    return 0


if __name__ == "__main__":
    sys.exit(main())
