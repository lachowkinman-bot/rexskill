#!/usr/bin/env python3
"""Compute restaurant SOP compliance rates from check records (CSV).

Reads the same CSV format validated by scripts/validator.py, aggregates
compliant/checked counts overall, per store, per SOP item, and per
store x item, and flags entries below a threshold. It only reports what
the records support; below-threshold findings are results, not failures.

Exit codes:
    0  analysis written (even when some entries are below threshold)
    1  input rows failed validation (see scripts/validator.py)
    2  input/usage error (missing file/columns, bad arguments, unwritable
       or unverifiable output)
"""

from __future__ import annotations

import argparse
import csv
import io
import json
import sys
from collections import defaultdict
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent))

from validator import InputError, load_rows, validate_rows  # noqa: E402


def _rate(compliant: int, checked: int) -> float | None:
    return round(100.0 * compliant / checked, 2) if checked else None


def _aggregate(rows: list[dict[str, str]], key_fields: list[str]) -> list[dict]:
    groups: dict[tuple, dict] = defaultdict(
        lambda: {"checked": 0, "compliant": 0}
    )
    for row in rows:
        key = tuple(row[f] for f in key_fields)
        groups[key]["checked"] += int(float(row["checked"]))
        groups[key]["compliant"] += int(float(row["compliant"]))
    entries = []
    for key, agg in groups.items():
        entry = dict(zip(key_fields, key))
        entry.update(agg)
        entry["rate_pct"] = _rate(agg["compliant"], agg["checked"])
        entries.append(entry)
    entries.sort(
        key=lambda e: (e["rate_pct"] is None, e["rate_pct"], tuple(str(e[f]) for f in key_fields))
    )
    return entries


def compute(rows: list[dict[str, str]], threshold: float = 85.0,
            critical_items: set[str] | None = None) -> dict:
    critical_items = critical_items or set()
    total_checked = sum(int(float(r["checked"])) for r in rows)
    total_compliant = sum(int(float(r["compliant"])) for r in rows)

    per_store = _aggregate(rows, ["store_id"])
    per_item = _aggregate(rows, ["sop_item"])
    per_store_item = _aggregate(rows, ["store_id", "sop_item"])

    # Distinct dates on which a store x item fell below threshold.
    by_day: dict[tuple, dict] = defaultdict(lambda: {"checked": 0, "compliant": 0})
    for row in rows:
        key = (row["store_id"], row["sop_item"], row["check_date"])
        by_day[key]["checked"] += int(float(row["checked"]))
        by_day[key]["compliant"] += int(float(row["compliant"]))
    low_days: dict[tuple, list[str]] = defaultdict(list)
    for (store, item, date), agg in by_day.items():
        rate = _rate(agg["compliant"], agg["checked"])
        if rate is not None and rate < threshold:
            low_days[(store, item)].append(date)
    repeated_low = [
        {
            "store_id": store,
            "sop_item": item,
            "low_dates": sorted(dates),
            "low_date_count": len(dates),
        }
        for (store, item), dates in sorted(low_days.items())
        if len(dates) >= 2
    ]

    critical_failures = [
        entry
        for entry in per_store_item
        if entry["sop_item"] in critical_items
        and entry["rate_pct"] is not None
        and entry["rate_pct"] < threshold
    ]

    return {
        "input_rows": len(rows),
        "threshold_pct": threshold,
        "overall": {
            "checked": total_checked,
            "compliant": total_compliant,
            "rate_pct": _rate(total_compliant, total_checked),
        },
        "per_store": per_store,
        "per_item": per_item,
        "per_store_item": per_store_item,
        "flagged_stores": [e["store_id"] for e in per_store if e["rate_pct"] < threshold],
        "flagged_items": [e["sop_item"] for e in per_item if e["rate_pct"] < threshold],
        "repeated_low": repeated_low,
        "critical_failures": critical_failures,
    }


def _to_csv_text(result: dict) -> str:
    buffer = io.StringIO()
    writer = csv.writer(buffer)
    writer.writerow(
        ["store_id", "sop_item", "checked", "compliant", "rate_pct", "flagged"]
    )
    threshold = result["threshold_pct"]
    for entry in result["per_store_item"]:
        writer.writerow(
            [
                entry["store_id"],
                entry["sop_item"],
                entry["checked"],
                entry["compliant"],
                entry["rate_pct"],
                "yes" if entry["rate_pct"] < threshold else "no",
            ]
        )
    return buffer.getvalue()


def main(argv: list[str] | None = None) -> int:
    parser = argparse.ArgumentParser(
        description="Compute SOP compliance rates from check records (CSV)."
    )
    parser.add_argument("input", help="input CSV path")
    parser.add_argument("--output", help="optional output path (default: stdout)")
    parser.add_argument(
        "--format", choices=("json", "csv"), default="json",
        help="output format (default: json); csv writes per store x item rows",
    )
    parser.add_argument(
        "--threshold", type=float, default=85.0,
        help="flag stores/items below this compliance %% (default: 85)",
    )
    parser.add_argument(
        "--critical-items", default="",
        help="comma-separated critical SOP item names to surface separately",
    )
    args = parser.parse_args(argv)

    try:
        rows, _fields = load_rows(args.input)
    except InputError as exc:
        print(f"error: {exc}", file=sys.stderr)
        return 2

    validation = validate_rows(rows)
    if not validation["passed"]:
        print(
            json.dumps(
                {"passed": False, "errors": validation["errors"]},
                ensure_ascii=False,
                indent=2,
            )
        )
        print("error: input failed validation; fix the rows above", file=sys.stderr)
        return 1

    critical = {name.strip() for name in args.critical_items.split(",") if name.strip()}
    result = compute(rows, threshold=args.threshold, critical_items=critical)
    text = (
        _to_csv_text(result)
        if args.format == "csv"
        else json.dumps(result, ensure_ascii=False, indent=2)
    )

    if args.output:
        try:
            Path(args.output).write_text(text, encoding="utf-8")
        except OSError as exc:
            print(f"error: cannot write output {args.output}: {exc}", file=sys.stderr)
            return 2
        if not Path(args.output).is_file() or Path(args.output).stat().st_size == 0:
            print(f"error: output verification failed: {args.output}", file=sys.stderr)
            return 2
    print(text, end="" if text.endswith("\n") else "\n")
    return 0


if __name__ == "__main__":
    sys.exit(main())
