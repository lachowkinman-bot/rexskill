#!/usr/bin/env python3
"""Diagnose restaurant member repurchase-rate change from an orders CSV.

Input CSV columns: member_id,order_date,store_id,channel (UTF-8; a BOM is
tolerated so files saved from a spreadsheet app still parse).

The script computes the *period* repurchase rate per month: among members
active in that month, the share with at least ``--min-orders`` orders.
It also reports the latest month versus the previous month and breakdowns
by store and by channel for the latest month. It does not invent causes;
causal hypotheses still need evidence outside this table.

Exit codes: 0 success, 2 missing/invalid input or unwritable output.
"""
from __future__ import annotations

import argparse
import csv
import json
import sys
from collections import Counter, defaultdict
from datetime import datetime
from pathlib import Path

REQUIRED_COLUMNS = ["member_id", "order_date", "store_id", "channel"]
SMALL_SAMPLE = 30


class InputError(Exception):
    """Raised for any user-fixable input problem."""


def parse_args(argv=None):
    parser = argparse.ArgumentParser(
        description="Compute monthly member repurchase rates from an orders CSV."
    )
    parser.add_argument("--input", required=True, help="orders CSV path")
    parser.add_argument("--output", required=True, help="output JSON path")
    parser.add_argument(
        "--min-orders",
        type=int,
        default=2,
        help="orders in a month that count a member as a repeat buyer (default: 2)",
    )
    args = parser.parse_args(argv)
    if args.min_orders < 2:
        parser.error("--min-orders must be >= 2")
    return args


def load_orders(path_str):
    """Return (rows, duplicate_count); raise InputError on any schema problem."""
    path = Path(path_str)
    if not path.is_file():
        raise InputError(f"input file not found: {path_str}")
    try:
        handle = path.open(newline="", encoding="utf-8-sig")
    except OSError as exc:
        raise InputError(f"cannot open input file: {exc}") from exc

    rows = []
    errors = []
    seen = set()
    duplicates = 0
    with handle:
        reader = csv.DictReader(handle)
        if reader.fieldnames is None:
            raise InputError("input CSV has no header row")
        missing = [c for c in REQUIRED_COLUMNS if c not in reader.fieldnames]
        if missing:
            raise InputError(
                "missing required column(s): " + ", ".join(missing)
                + " (required: " + ", ".join(REQUIRED_COLUMNS) + ")"
            )
        for line_no, raw in enumerate(reader, start=2):
            values = {c: (raw.get(c) or "").strip() for c in REQUIRED_COLUMNS}
            if not any(values.values()):
                continue  # tolerate fully blank lines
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
            rows.append(
                {
                    "member_id": values["member_id"],
                    "date": day.isoformat(),
                    "month": day.strftime("%Y-%m"),
                    "store_id": values["store_id"],
                    "channel": values["channel"],
                }
            )
    if errors:
        detail = "; ".join(errors[:5])
        if len(errors) > 5:
            detail += f" (+{len(errors) - 5} more)"
        raise InputError(detail)
    if not rows:
        raise InputError("input CSV has no data rows")
    return rows, duplicates


def period_stats(rows, min_orders):
    """Monthly active/repeat member counts and repurchase rates."""
    by_month = defaultdict(list)
    for row in rows:
        by_month[row["month"]].append(row)
    stats = []
    for month in sorted(by_month):
        month_rows = by_month[month]
        per_member = Counter(r["member_id"] for r in month_rows)
        active = len(per_member)
        repeat = sum(1 for n in per_member.values() if n >= min_orders)
        stats.append(
            {
                "month": month,
                "orders": len(month_rows),
                "active_members": active,
                "repeat_members": repeat,
                "repurchase_rate": round(repeat / active, 4) if active else 0.0,
            }
        )
    return stats


def breakdown(rows, key, latest_month, min_orders):
    subset = [r for r in rows if r["month"] == latest_month]
    groups = defaultdict(list)
    for row in subset:
        groups[row[key]].append(row)
    out = []
    for name in sorted(groups):
        per_member = Counter(r["member_id"] for r in groups[name])
        active = len(per_member)
        repeat = sum(1 for n in per_member.values() if n >= min_orders)
        out.append(
            {
                key: name,
                "orders": len(groups[name]),
                "active_members": active,
                "repeat_members": repeat,
                "repurchase_rate": round(repeat / active, 4) if active else 0.0,
            }
        )
    return out


def build_result(rows, duplicates, min_orders):
    months = period_stats(rows, min_orders)
    warnings = []
    if duplicates:
        warnings.append(f"skipped {duplicates} exact duplicate row(s)")
    for m in months:
        if m["active_members"] < SMALL_SAMPLE:
            warnings.append(
                f"small sample in {m['month']}: active_members="
                f"{m['active_members']} (< {SMALL_SAMPLE}); treat the rate as unstable"
            )
    latest = months[-1]
    comparison = None
    if len(months) >= 2:
        previous = months[-2]
        comparison = {
            "previous_month": previous["month"],
            "latest_month": latest["month"],
            "previous_rate": previous["repurchase_rate"],
            "latest_rate": latest["repurchase_rate"],
            # Percentage points, not percent: (0.1667 - 0.5) * 100 = -33.33
            "delta_pp": round((latest["repurchase_rate"] - previous["repurchase_rate"]) * 100, 2),
        }
    else:
        warnings.append(
            "only one month in the input; a change diagnosis needs at least two months"
        )
    return {
        "min_orders": min_orders,
        "months": months,
        "latest_vs_previous": comparison,
        "by_store_latest": breakdown(rows, "store_id", latest["month"], min_orders),
        "by_channel_latest": breakdown(rows, "channel", latest["month"], min_orders),
        "warnings": warnings,
    }


def main(argv=None):
    args = parse_args(argv)
    try:
        rows, duplicates = load_orders(args.input)
        result = build_result(rows, duplicates, args.min_orders)
        for m in result["months"]:
            if not 0.0 <= m["repurchase_rate"] <= 1.0:
                raise InputError(f"computed rate out of range for {m['month']}")
        output_path = Path(args.output)
        if output_path.parent and str(output_path.parent) != "":
            output_path.parent.mkdir(parents=True, exist_ok=True)
        with output_path.open("w", encoding="utf-8") as handle:
            json.dump(result, handle, ensure_ascii=False, indent=2)
            handle.write("\n")
        if not output_path.is_file() or output_path.stat().st_size == 0:
            raise InputError(f"output was not written: {args.output}")
    except InputError as exc:
        print(f"error: {exc}", file=sys.stderr)
        return 2
    except OSError as exc:
        print(f"error: {exc}", file=sys.stderr)
        return 2
    latest = result["months"][-1]
    print(
        f"wrote {args.output}: {latest['month']} active={latest['active_members']} "
        f"repeat={latest['repeat_members']} rate={latest['repurchase_rate']}"
    )
    return 0


if __name__ == "__main__":
    sys.exit(main())
