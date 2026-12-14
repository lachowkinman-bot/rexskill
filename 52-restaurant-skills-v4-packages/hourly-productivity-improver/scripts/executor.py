#!/usr/bin/env python3
"""Compute restaurant hourly productivity (sales per labor hour, SPLH).

Input rows carry at least date, revenue and labor_hours; hour,
orders and staff_count are grouped/used when present. Overall
productivity is always the weighted ratio sum(revenue)/sum(labor_hours),
never the simple mean of per-row ratios.

Outputs (chosen by --output suffix):
  .xlsx  sheets: summary, by_hour, by_date, detail, data_quality, low_slots
  .csv   detail rows only (the JSON summary is printed to stdout)
  .json  {summary, by_hour, by_date, detail, data_quality}

Exit codes:
  0 - success; output file written and verified
  2 - input/argument validation failed (details on stderr)
  3 - output write/verification failed

Only the Python standard library is required; .xlsx output and
input additionally need openpyxl.
"""
from __future__ import annotations

import argparse
import csv
import json
import statistics
import sys
from collections import defaultdict
from pathlib import Path


ALIASES = {
    "date": {"日期", "营业日期", "date", "day"},
    "hour": {"小时", "小时段", "时段", "hour", "slot"},
    "revenue": {"营业额", "收入", "营收", "revenue", "sales", "income"},
    "labor_hours": {"工时", "员工工时", "总工时", "labor_hours", "laborhours", "work_hours"},
    "orders": {"订单数", "订单量", "orders", "order_count"},
    "staff_count": {"在岗人数", "员工人数", "人数", "staff_count", "staff"},
}
REQUIRED = ("date", "revenue", "labor_hours")


class InputError(Exception):
    """User-fixable input problem (exit 2)."""


def canonical(name: object) -> str | None:
    key = str(name).strip().lower()
    for logical, aliases in ALIASES.items():
        if key == logical or key in aliases:
            return logical
    return None


def load_rows(path: Path) -> tuple[list[dict[str, str]], dict[str, str]]:
    if not path.is_file():
        raise InputError(f"input file not found: {path}")
    suffix = path.suffix.lower()
    raw_rows: list[dict[str, object]] = []
    try:
        if suffix == ".csv":
            with path.open(newline="", encoding="utf-8-sig") as fh:
                raw_rows = list(csv.DictReader(fh))
        elif suffix == ".json":
            data = json.loads(path.read_text(encoding="utf-8-sig"))
            if not isinstance(data, list) or not all(isinstance(r, dict) for r in data):
                raise InputError("JSON input must be a list of objects")
            raw_rows = data
        elif suffix in {".xlsx", ".xls"}:
            try:
                import openpyxl  # noqa: PLC0415  (optional dependency)
            except ImportError as exc:
                raise InputError("reading .xlsx requires openpyxl; use .csv or install openpyxl") from exc
            wb = openpyxl.load_workbook(path, read_only=True, data_only=True)
            try:
                ws = wb.active
                values = list(ws.iter_rows(values_only=True))
            finally:
                wb.close()
            if not values:
                raise InputError("xlsx input has no rows")
            headers = ["" if c is None else str(c) for c in values[0]]
            raw_rows = [
                {headers[i]: (row[i] if i < len(row) else None) for i in range(len(headers))}
                for row in values[1:]
                if any(c is not None and str(c).strip() != "" for c in row)
            ]
        else:
            raise InputError(f"unsupported input suffix '{suffix}'; use .csv, .xlsx or .json")
    except InputError:
        raise
    except Exception as exc:
        raise InputError(f"could not read input: {exc}") from exc
    if not raw_rows:
        raise InputError("input contains no data rows")

    mapping: dict[str, str] = {}
    for raw_key in raw_rows[0].keys():
        logical = canonical(raw_key)
        if logical and logical not in mapping:
            mapping[logical] = str(raw_key)
    rows: list[dict[str, str]] = []
    for raw in raw_rows:
        row: dict[str, str] = {}
        for logical, raw_key in mapping.items():
            value = raw.get(raw_key, "")
            row[logical] = "" if value is None else str(value).strip()
        rows.append(row)
    return rows, mapping


def to_float(value: str) -> float | None:
    try:
        return float(str(value).replace(",", ""))
    except (TypeError, ValueError):
        return None


def hour_sort_key(label: str) -> tuple[int, float, str]:
    num = to_float(label)
    return (0, num, "") if num is not None else (1, 0.0, label)


def clean_rows(rows: list[dict[str, str]], mapping: dict[str, str]) -> tuple[list[dict], list[dict], list[str]]:
    missing = [f for f in REQUIRED if f not in mapping]
    if missing:
        detail = "; ".join(f"{f} (accepted: {sorted(ALIASES[f])})" for f in missing)
        raise InputError(f"missing required field(s): {detail}")
    notes: list[str] = []
    if "hour" not in mapping:
        notes.append("no hour/shift column: by_hour is empty and only daily productivity is computed")
    valid: list[dict] = []
    quality: list[dict] = []
    for idx, row in enumerate(rows, start=1):
        issues: list[str] = []
        revenue = to_float(row.get("revenue", ""))
        labor = to_float(row.get("labor_hours", ""))
        orders = to_float(row.get("orders", "")) if "orders" in mapping else None
        staff = to_float(row.get("staff_count", "")) if "staff_count" in mapping else None
        if not row.get("date"):
            issues.append("date is empty")
        if revenue is None:
            issues.append("revenue is missing or not numeric")
        elif revenue < 0:
            issues.append("revenue is negative")
        if labor is None:
            issues.append("labor_hours is missing or not numeric")
        elif labor <= 0:
            issues.append("labor_hours must be > 0")
        if issues:
            quality.append({"row": idx, "issue": "; ".join(issues)})
            continue
        assert revenue is not None and labor is not None
        valid.append({
            "date": row.get("date", ""),
            "hour": row.get("hour", ""),
            "revenue": revenue,
            "labor_hours": labor,
            "orders": orders if orders is not None and orders >= 0 else None,
            "staff_count": staff if staff is not None and staff >= 0 else None,
            "splh": round(revenue / labor, 2),
            "orders_per_labor_hour": round(orders / labor, 2) if orders is not None and orders >= 0 else None,
            "avg_ticket": round(revenue / orders, 2) if orders else None,
        })
    if not valid:
        raise InputError("no valid data rows remain after excluding rows listed in data_quality")
    dates = {r["date"] for r in valid}
    if len(dates) < 7:
        notes.append(f"only {len(dates)} distinct date(s); treat conclusions as preliminary (use >= 7, preferably 28 days)")
    return valid, quality, notes


def group_rows(valid: list[dict], key: str) -> list[dict]:
    groups: dict[str, list[dict]] = defaultdict(list)
    for row in valid:
        groups[str(row.get(key, ""))].append(row)
    total_revenue = sum(r["revenue"] for r in valid)
    total_labor = sum(r["labor_hours"] for r in valid)
    overall = total_revenue / total_labor if total_labor else 0.0
    keys = sorted(groups, key=hour_sort_key) if key == "hour" else sorted(groups)
    result: list[dict] = []
    for name in keys:
        items = groups[name]
        revenue = sum(r["revenue"] for r in items)
        labor = sum(r["labor_hours"] for r in items)
        orders_values = [r["orders"] for r in items if r["orders"] is not None]
        orders = sum(orders_values) if orders_values else None
        splh = revenue / labor if labor else 0.0
        entry = {
            key: name,
            "revenue": round(revenue, 2),
            "labor_hours": round(labor, 2),
            "splh_weighted": round(splh, 2),
            "orders": orders,
            "orders_per_labor_hour": round(orders / labor, 2) if orders is not None and labor else None,
            "avg_ticket": round(revenue / orders, 2) if orders else None,
            "revenue_share_pct": round(revenue / total_revenue * 100, 2) if total_revenue else 0.0,
        }
        if key == "hour":
            median = statistics.median([r["splh"] for r in items])
            entry["same_hour_median_splh"] = round(median, 2)
            entry["vs_same_hour_median_pct"] = round((splh - median) / median * 100, 2) if median else None
            entry["vs_overall_pct"] = round((splh - overall) / overall * 100, 2) if overall else None
        result.append(entry)
    return result


def analyze(valid: list[dict], quality: list[dict], notes: list[str], low_ratio: float) -> dict:
    total_revenue = sum(r["revenue"] for r in valid)
    total_labor = sum(r["labor_hours"] for r in valid)
    total_orders = sum(r["orders"] for r in valid if r["orders"] is not None)
    has_orders = any(r["orders"] is not None for r in valid)
    overall = total_revenue / total_labor if total_labor else 0.0
    by_hour = group_rows(valid, "hour") if any(r["hour"] != "" for r in valid) else []
    threshold = overall * low_ratio
    low_slots = []
    for entry in by_hour:
        entry["flag"] = "low" if entry["splh_weighted"] < threshold else "normal"
        if entry["flag"] == "low":
            low_slots.append(entry)
    summary = {
        "valid_rows": len(valid),
        "invalid_rows": len(quality),
        "distinct_dates": len({r["date"] for r in valid}),
        "total_revenue": round(total_revenue, 2),
        "total_labor_hours": round(total_labor, 2),
        "overall_splh_weighted": round(overall, 2),
        "total_orders": total_orders if has_orders else None,
        "orders_per_labor_hour": round(total_orders / total_labor, 2) if has_orders and total_labor else None,
        "avg_ticket": round(total_revenue / total_orders, 2) if has_orders and total_orders else None,
        "low_ratio": low_ratio,
        "low_threshold_splh": round(threshold, 2),
        "low_hour_count": len(low_slots),
        "notes": notes,
    }
    return {
        "summary": summary,
        "by_hour": by_hour,
        "by_date": group_rows(valid, "date"),
        "detail": valid,
        "data_quality": quality,
        "low_slots": low_slots,
    }


def write_output(result: dict, output_path: Path) -> None:
    suffix = output_path.suffix.lower()
    output_path.parent.mkdir(parents=True, exist_ok=True)
    if suffix == ".json":
        output_path.write_text(json.dumps(result, ensure_ascii=False, indent=2) + "\n", encoding="utf-8")
        json.loads(output_path.read_text(encoding="utf-8"))
    elif suffix == ".csv":
        fields = list(result["detail"][0].keys())
        with output_path.open("w", newline="", encoding="utf-8-sig") as fh:
            writer = csv.DictWriter(fh, fieldnames=fields)
            writer.writeheader()
            writer.writerows(result["detail"])
    elif suffix == ".xlsx":
        try:
            import openpyxl  # noqa: PLC0415  (optional dependency)
        except ImportError as exc:
            raise OSError("writing .xlsx requires openpyxl; use .csv or .json output") from exc
        wb = openpyxl.Workbook()
        ws = wb.active
        ws.title = "summary"
        ws.append(["metric", "value", "note"])
        notes = {
            "overall_splh_weighted": "sum(revenue) / sum(labor_hours); never the mean of row ratios",
            "low_threshold_splh": "overall_splh_weighted * low_ratio; flags by_hour groups only",
        }
        for key, value in result["summary"].items():
            if key == "notes":
                for note in value:
                    ws.append(["note", note, ""])
            else:
                ws.append([key, value, notes.get(key, "")])
        for sheet, rows in (
            ("by_hour", result["by_hour"]),
            ("by_date", result["by_date"]),
            ("detail", result["detail"]),
            ("data_quality", result["data_quality"]),
            ("low_slots", result["low_slots"]),
        ):
            sheet_ws = wb.create_sheet(sheet)
            if rows:
                headers = list(rows[0].keys())
                sheet_ws.append(headers)
                for row in rows:
                    sheet_ws.append([row.get(h) for h in headers])
            else:
                sheet_ws.append(["(empty)"])
        wb.save(output_path)
        wb.close()
        # Verify by reopening: a truncated/corrupt workbook must fail loudly.
        check = openpyxl.load_workbook(output_path, read_only=True)
        try:
            expected = {"summary", "by_hour", "by_date", "detail", "data_quality", "low_slots"}
            if not expected.issubset(set(check.sheetnames)):
                raise OSError(f"xlsx verification failed; sheets={check.sheetnames}")
        finally:
            check.close()
    else:  # guarded earlier in main()
        raise InputError(f"unsupported output suffix '{suffix}'; use .xlsx, .csv or .json")
    if not output_path.is_file() or output_path.stat().st_size == 0:
        raise OSError("output file was not created or is empty")


def main(argv: list[str] | None = None) -> int:
    parser = argparse.ArgumentParser(description="Compute hourly productivity (sales per labor hour).")
    parser.add_argument("input", help="input file (.csv, .xlsx or .json), supplied by the user")
    parser.add_argument("--output", required=True, help="output file (.xlsx, .csv or .json)")
    parser.add_argument("--low-ratio", type=float, default=0.8,
                        help="flag an hour group when its weighted SPLH is below overall SPLH * low-ratio (default 0.8)")
    args = parser.parse_args(argv)

    if not (0 < args.low_ratio <= 1):
        print(f"error: --low-ratio must be in (0, 1], got {args.low_ratio}", file=sys.stderr)
        return 2
    output_path = Path(args.output)
    if output_path.suffix.lower() not in {".xlsx", ".csv", ".json"}:
        print(f"error: unsupported output suffix '{output_path.suffix}'; use .xlsx, .csv or .json", file=sys.stderr)
        return 2
    try:
        rows, mapping = load_rows(Path(args.input))
        valid, quality, notes = clean_rows(rows, mapping)
    except InputError as exc:
        print(f"error: {exc}", file=sys.stderr)
        return 2
    result = analyze(valid, quality, notes, args.low_ratio)
    try:
        write_output(result, output_path)
    except InputError as exc:
        print(f"error: {exc}", file=sys.stderr)
        return 2
    except Exception as exc:
        print(f"error: could not write/verify output: {exc}", file=sys.stderr)
        return 3
    print(json.dumps(
        {"status": "ok", "output": str(output_path), "summary": result["summary"]},
        ensure_ascii=False, indent=2,
    ))
    return 0


if __name__ == "__main__":
    sys.exit(main())
