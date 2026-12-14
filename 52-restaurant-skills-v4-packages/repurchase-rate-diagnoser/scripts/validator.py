#!/usr/bin/env python3
"""Validate an orders CSV before running a repurchase diagnosis.

Checks the same schema ``scripts/executor.py`` requires (keep the two copies
of REQUIRED_COLUMNS in sync): header columns, non-empty values, YYYY-MM-DD
dates, and exact duplicate rows. Prints a JSON report to stdout.

Exit codes: 0 schema valid (warnings may still be present), 2 invalid input.
"""
from __future__ import annotations

import argparse
import csv
import json
import sys
from datetime import datetime
from pathlib import Path

REQUIRED_COLUMNS = ["member_id", "order_date", "store_id", "channel"]


def parse_args(argv=None):
    parser = argparse.ArgumentParser(
        description="Validate an orders CSV for repurchase diagnosis."
    )
    parser.add_argument("--input", required=True, help="orders CSV path")
    return parser.parse_args(argv)


def validate(path_str):
    report = {
        "valid": False,
        "rows": 0,
        "members": 0,
        "months": [],
        "warnings": [],
        "errors": [],
    }
    path = Path(path_str)
    if not path.is_file():
        report["errors"].append(f"input file not found: {path_str}")
        return report
    try:
        handle = path.open(newline="", encoding="utf-8-sig")
    except OSError as exc:
        report["errors"].append(f"cannot open input file: {exc}")
        return report

    seen = set()
    members = set()
    months = set()
    duplicates = 0
    errors = []
    with handle:
        reader = csv.DictReader(handle)
        if reader.fieldnames is None:
            errors.append("input CSV has no header row")
            report["errors"] = errors
            return report
        missing = [c for c in REQUIRED_COLUMNS if c not in reader.fieldnames]
        if missing:
            errors.append(
                "missing required column(s): " + ", ".join(missing)
                + " (required: " + ", ".join(REQUIRED_COLUMNS) + ")"
            )
            report["errors"] = errors
            return report
        for line_no, raw in enumerate(reader, start=2):
            values = {c: (raw.get(c) or "").strip() for c in REQUIRED_COLUMNS}
            if not any(values.values()):
                continue
            if not all(values.values()):
                empty = [c for c, v in values.items() if not v]
                errors.append(
                    f"line {line_no}: empty value in column(s): {', '.join(empty)}"
                )
                continue
            try:
                day = datetime.strptime(values["order_date"], "%Y-%m-%d").date()
            except ValueError:
                errors.append(
                    f"line {line_no}: order_date must be YYYY-MM-DD, "
                    f"got {values['order_date']!r}"
                )
                continue
            key = tuple(values[c] for c in REQUIRED_COLUMNS)
            if key in seen:
                duplicates += 1
                continue
            seen.add(key)
            members.add(values["member_id"])
            months.add(day.strftime("%Y-%m"))
            report["rows"] += 1

    report["members"] = len(members)
    report["months"] = sorted(months)
    if duplicates:
        report["warnings"].append(
            f"{duplicates} exact duplicate row(s) would be skipped by executor.py"
        )
    if len(months) < 2:
        report["warnings"].append(
            "fewer than two distinct months; a change diagnosis needs at least two months"
        )
    if errors:
        report["errors"] = errors[:6]
    elif report["rows"] == 0:
        report["errors"].append("input CSV has no data rows")
    else:
        report["valid"] = True
    return report


def main(argv=None):
    args = parse_args(argv)
    report = validate(args.input)
    print(json.dumps(report, ensure_ascii=False, indent=2))
    return 0 if report["valid"] else 2


if __name__ == "__main__":
    sys.exit(main())
