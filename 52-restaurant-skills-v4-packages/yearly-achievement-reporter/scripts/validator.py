#!/usr/bin/env python3
"""Validate a monthly business CSV before a yearly report is generated.

Usage:
    python scripts/validator.py --input path/to/monthly.csv
    python scripts/validator.py --input path/to/monthly.csv --output result.json

Exit codes: 0 = passed, 2 = input/validation problem, 3 = output write failure.
Standard library only. Paths come from the command line; nothing is guessed.
"""

import sys

sys.dont_write_bytecode = True

import argparse
import csv
import json
import re
import sys as _sys
from pathlib import Path

_script_dir = str(Path(__file__).resolve().parent)
if _script_dir not in _sys.path:
    _sys.path.insert(0, _script_dir)
import config  # noqa: E402

MONTH_RE = re.compile(r"^\d{4}-(0[1-9]|1[0-2])$")
NONNEGATIVE_COLUMNS = ["revenue", "orders", "customers", "food_cost", "labor_cost"]
COUNT_COLUMNS = {"orders", "customers", "staff_count", "complaints"}


def _parse_float(raw):
    return float(str(raw).replace(",", "").strip())


def validate_csv(input_path, min_completeness=None):
    """Validate the CSV at input_path. Returns a result dict (with records)."""
    if min_completeness is None:
        min_completeness = config.COMPLETENESS_THRESHOLD
    result = {
        "passed": False,
        "input": Path(input_path).name,
        "completeness": 0.0,
        "row_count": 0,
        "columns_present": [],
        "missing_columns": list(config.REQUIRED_COLUMNS),
        "errors": [],
        "warnings": [],
        "records": [],
    }
    path = Path(input_path)
    if not path.is_file():
        result["errors"].append(f"input file not found: {input_path}")
        return result

    try:
        handle = path.open("r", encoding="utf-8-sig", newline="")
    except OSError as exc:
        result["errors"].append(f"cannot open input file: {exc}")
        return result

    records = []
    seen_months = set()
    required_cells = 0
    filled_cells = 0
    optional_empty = {}

    with handle:
        reader = csv.DictReader(handle)
        if not reader.fieldnames:
            result["errors"].append("input file has no header row")
            return result
        header_map = {}
        unknown_headers = []
        for raw_header in reader.fieldnames:
            canonical = config.normalize_header(raw_header)
            if canonical is None:
                unknown_headers.append(str(raw_header).strip())
            elif canonical not in header_map:
                header_map[canonical] = raw_header
        if unknown_headers:
            result["warnings"].append(
                "unrecognized column(s) ignored (rename them to a canonical or alias header): "
                + ", ".join(unknown_headers)
            )
        result["columns_present"] = sorted(header_map)
        missing = [c for c in config.REQUIRED_COLUMNS if c not in header_map]
        result["missing_columns"] = missing
        if missing:
            labels = ", ".join(f"{c} ({config.COLUMN_LABELS[c]})" for c in missing)
            result["errors"].append(f"missing required column(s): {labels}")
            return result

        for line_no, row in enumerate(reader, start=2):
            if row is None or all(
                v is None or str(v).strip() == "" for v in row.values()
            ):
                continue
            record = {}
            month_raw = str(row.get(header_map["month"], "")).strip()
            if not MONTH_RE.match(month_raw):
                result["errors"].append(
                    f"line {line_no}: month must be YYYY-MM, got {month_raw!r}"
                )
            elif month_raw in seen_months:
                result["errors"].append(f"line {line_no}: duplicate month {month_raw}")
            seen_months.add(month_raw)
            record["month"] = month_raw

            for col in config.REQUIRED_COLUMNS:
                if col == "month":
                    continue
                required_cells += 1
                raw = row.get(header_map[col], "")
                if raw is None or str(raw).strip() == "":
                    continue
                filled_cells += 1
                try:
                    value = _parse_float(raw)
                except ValueError:
                    result["errors"].append(
                        f"line {line_no}: column {col} is not numeric: {str(raw).strip()!r}"
                    )
                    continue
                if col in COUNT_COLUMNS and float(value).is_integer():
                    value = int(value)
                record[col] = value
                if col in NONNEGATIVE_COLUMNS and value < 0:
                    result["errors"].append(
                        f"line {line_no}: column {col} must not be negative: {value}"
                    )
            for col in config.OPTIONAL_COLUMNS:
                record[col] = None
                if col not in header_map:
                    continue
                raw = row.get(header_map[col], "")
                if raw is None or str(raw).strip() == "":
                    optional_empty[col] = optional_empty.get(col, 0) + 1
                    continue
                try:
                    value = _parse_float(raw)
                except ValueError:
                    result["errors"].append(
                        f"line {line_no}: column {col} is not numeric: {str(raw).strip()!r}"
                    )
                    continue
                if col in COUNT_COLUMNS and float(value).is_integer():
                    value = int(value)
                record[col] = value
                if col in NONNEGATIVE_COLUMNS and value < 0:
                    result["errors"].append(
                        f"line {line_no}: column {col} must not be negative: {value}"
                    )
                if col == "area_sqm" and value <= 0:
                    result["errors"].append(
                        f"line {line_no}: area_sqm must be greater than 0: {value}"
                    )
                if col == "staff_count" and value < 0:
                    result["errors"].append(
                        f"line {line_no}: staff_count must not be negative: {value}"
                    )
            if (
                record.get("revenue") is not None
                and record.get("food_cost") is not None
                and record["food_cost"] > record["revenue"]
            ):
                result["warnings"].append(
                    f"line {line_no} ({month_raw}): food_cost exceeds revenue "
                    "(negative gross margin) -- verify the source data"
                )
            records.append(record)

    result["row_count"] = len(records)
    result["records"] = records
    if required_cells:
        result["completeness"] = round(filled_cells / required_cells * 100, 2)
    if len(records) == 0:
        result["errors"].append("no data rows found")
    if len(records) < 12:
        result["warnings"].append(
            f"only {len(records)} month(s) present; totals cover the months "
            "provided, not necessarily a full year"
        )
    for col, count in sorted(optional_empty.items()):
        if count:
            result["warnings"].append(
                f"optional column {col} is empty in {count} row(s); "
                "related metrics will be reported as missing"
            )
    if result["completeness"] < min_completeness:
        result["errors"].append(
            f"required-field completeness {result['completeness']}% is below "
            f"the {min_completeness}% threshold; fill the missing cells first"
        )
    result["passed"] = not result["errors"]
    return result


def public_result(result):
    """Result dict without the parsed records (safe to print/write)."""
    return {k: v for k, v in result.items() if k != "records"}


def main(argv=None):
    parser = argparse.ArgumentParser(
        description="Validate a monthly business CSV for the yearly report."
    )
    parser.add_argument("--input", required=True, help="path to the monthly CSV file")
    parser.add_argument(
        "--min-completeness",
        type=float,
        default=config.COMPLETENESS_THRESHOLD,
        help="minimum required-field completeness percent (default: %(default)s)",
    )
    parser.add_argument("--output", default="", help="optional path for the JSON result")
    args = parser.parse_args(argv)

    result = validate_csv(args.input, args.min_completeness)
    public = public_result(result)
    print(json.dumps(public, ensure_ascii=False, indent=2))
    if args.output:
        try:
            out_path = Path(args.output)
            out_path.parent.mkdir(parents=True, exist_ok=True)
            out_path.write_text(
                json.dumps(public, ensure_ascii=False, indent=2), encoding="utf-8"
            )
            if not out_path.is_file() or out_path.stat().st_size == 0:
                print("error: result file was not written", file=sys.stderr)
                return 3
        except OSError as exc:
            print(f"error: cannot write result file: {exc}", file=sys.stderr)
            return 3
    return 0 if result["passed"] else 2


if __name__ == "__main__":
    sys.exit(main())
