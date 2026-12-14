#!/usr/bin/env python3
"""Validate hourly-productivity input data (CSV / XLSX / JSON).

Required logical fields: date, revenue, labor_hours.
Optional but strongly recommended: hour (or shift slot), orders, staff_count.

Exit codes:
  0 - validation passed (warnings allowed)
  2 - input missing, unsupported, or failed validation
  3 - could not write / verify the requested report file

Only the Python standard library is required; XLSX input/output
additionally needs openpyxl.
"""
from __future__ import annotations

import argparse
import csv
import json
import sys
from collections import Counter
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
    """Return (rows keyed by logical field, logical->raw header mapping)."""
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
    except Exception as exc:  # keep CLI errors explicit, never a traceback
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
        return float(value.replace(",", ""))
    except (TypeError, ValueError):
        return None


def validate(rows: list[dict[str, str]], mapping: dict[str, str]) -> dict:
    errors: list[str] = []
    warnings: list[str] = []
    for logical in REQUIRED:
        if logical not in mapping:
            errors.append(f"missing required field '{logical}' (accepted headers: {sorted(ALIASES[logical])})")
    if "hour" not in mapping:
        warnings.append("no hour/shift column: only daily productivity can be computed; hourly diagnosis is not possible")

    required_cells = len(rows) * len(REQUIRED)
    filled_cells = 0
    dates: set[str] = set()
    slot_keys: Counter[str] = Counter()
    for idx, row in enumerate(rows, start=1):
        for logical in REQUIRED:
            if logical in mapping and row.get(logical, "") != "":
                filled_cells += 1
        date = row.get("date", "")
        if date:
            dates.add(date)
        revenue = to_float(row.get("revenue", "")) if "revenue" in mapping else None
        labor = to_float(row.get("labor_hours", "")) if "labor_hours" in mapping else None
        if date == "" and "date" in mapping:
            errors.append(f"row {idx}: date is empty")
        if "revenue" in mapping and (row.get("revenue") == "" or revenue is None):
            errors.append(f"row {idx}: revenue is missing or not numeric")
        elif revenue is not None and revenue < 0:
            errors.append(f"row {idx}: revenue is negative ({revenue:g})")
        if "labor_hours" in mapping and (row.get("labor_hours") == "" or labor is None):
            errors.append(f"row {idx}: labor_hours is missing or not numeric")
        elif labor is not None and labor <= 0:
            errors.append(f"row {idx}: labor_hours must be > 0 (got {labor:g}); productivity is undefined for 0 hours")
        hour_raw = row.get("hour", "")
        if "hour" in mapping and hour_raw != "":
            slot_keys[f"{date}|{hour_raw}"] += 1
            hour_num = to_float(hour_raw)
            if hour_num is not None and not (0 <= hour_num <= 23):
                errors.append(f"row {idx}: hour {hour_raw} is outside 0-23")
        for optional in ("orders", "staff_count"):
            if optional in mapping and row.get(optional, "") != "":
                val = to_float(row[optional])
                if val is None or val < 0:
                    warnings.append(f"row {idx}: {optional} '{row[optional]}' is not a non-negative number")
        if revenue == 0 and labor is not None and labor > 0:
            warnings.append(f"row {idx}: revenue is 0 while labor_hours is {labor:g}; confirm the store/hour was really open")

    duplicates = [k for k, n in slot_keys.items() if n > 1]
    if duplicates:
        warnings.append(f"duplicate date+hour rows found: {duplicates[:5]}")
    if dates and len(dates) < 7:
        warnings.append(f"only {len(dates)} distinct date(s); use at least 7 days (preferably 28) covering weekdays/weekends before concluding")
    completeness = round(filled_cells / required_cells * 100, 2) if required_cells else 0.0
    if completeness < 95:
        warnings.append(f"required-field completeness is {completeness}% (< 95%)")
    return {
        "passed": not errors,
        "rows": len(rows),
        "distinct_dates": len(dates),
        "mapped_columns": mapping,
        "required_completeness_pct": completeness,
        "errors": errors,
        "warnings": warnings,
    }


def main(argv: list[str] | None = None) -> int:
    parser = argparse.ArgumentParser(description="Validate hourly productivity input data.")
    parser.add_argument("input", help="input file (.csv, .xlsx or .json), supplied by the user")
    parser.add_argument("--output", help="optional path to write the JSON validation report")
    args = parser.parse_args(argv)

    input_path = Path(args.input)
    try:
        rows, mapping = load_rows(input_path)
    except InputError as exc:
        print(f"error: {exc}", file=sys.stderr)
        return 2
    report = {"input": str(input_path), **validate(rows, mapping)}
    text = json.dumps(report, ensure_ascii=False, indent=2)

    if args.output:
        output_path = Path(args.output)
        try:
            output_path.parent.mkdir(parents=True, exist_ok=True)
            output_path.write_text(text + "\n", encoding="utf-8")
            json.loads(output_path.read_text(encoding="utf-8"))  # output verification
            if output_path.stat().st_size == 0:
                raise OSError("output file is empty")
        except Exception as exc:
            print(f"error: could not write/verify report: {exc}", file=sys.stderr)
            return 3
    print(text)
    return 0 if report["passed"] else 2


if __name__ == "__main__":
    sys.exit(main())
