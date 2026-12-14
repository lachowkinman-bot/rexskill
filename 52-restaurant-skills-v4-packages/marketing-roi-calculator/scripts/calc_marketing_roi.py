#!/usr/bin/env python3
"""Calculate incremental marketing ROI for restaurant campaigns.

Two explicit increments are supported; the chosen method is echoed for
every row so attributed revenue is never silently treated as incremental:

- baseline: incremental revenue = revenue - baseline_daily_revenue * days
- attributed_incremental:
  incremental revenue = revenue * incremental_rate (0 to 1), where the
  rate comes from a holdout/control estimate supplied by the user.

ROI here is (incremental gross profit - spend) / spend. Attributed
revenue divided by spend is reported separately as ROAS and is NOT ROI.

Examples (relative paths only):
  python scripts/calc_marketing_roi.py --input evals/fixtures/marketing_campaigns.csv
  python scripts/calc_marketing_roi.py --input data/campaigns.csv --output out/roi.json

Exit codes: 0 success, 2 invalid or missing input, 1 output/IO failure.
"""

from __future__ import annotations

import argparse
import csv
import json
import sys
from pathlib import Path

EXIT_OK = 0
EXIT_IO = 1
EXIT_INPUT = 2

SCALE_THRESHOLD = 0.50
REQUIRED_COLUMNS = {
    "campaign",
    "channel",
    "days",
    "spend",
    "revenue",
    "orders",
    "gross_margin_rate",
}
BASELINE_REVENUE_COLUMN = "baseline_daily_revenue"
BASELINE_ORDERS_COLUMN = "baseline_daily_orders"
INCREMENTAL_RATE_COLUMN = "incremental_rate"


class InputError(ValueError):
    """User input is missing or invalid; exit with code 2."""


def _parse_float(row, field, row_no):
    raw = (row.get(field) or "").strip()
    if raw == "":
        raise InputError(f"row {row_no}: missing value for '{field}'; ask the user for it")
    try:
        return float(raw.replace(",", ""))
    except ValueError as exc:
        raise InputError(f"row {row_no}: '{field}' is not numeric: {raw!r}") from exc


def _parse_optional_float(row, field, row_no):
    raw = (row.get(field) or "").strip()
    if raw == "":
        return None
    try:
        return float(raw.replace(",", ""))
    except ValueError as exc:
        raise InputError(f"row {row_no}: '{field}' is not numeric: {raw!r}") from exc


def _recommendation(spend, incremental_revenue, roi):
    if spend == 0:
        return "no-spend-no-roi", "Check whether spend was omitted before judging this campaign."
    if incremental_revenue <= 0:
        return "pause-and-revise", "No incremental revenue over baseline; pause and review targeting and offer."
    if roi is not None and roi >= SCALE_THRESHOLD:
        return "scale-and-retest", "Incremental gross profit covers spend with margin; scale cautiously and retest."
    if roi is not None and roi >= 0:
        return "optimize-and-retest", "Barely above break-even; improve targeting or offer, then retest at small scale."
    return "pause-and-revise", "Incremental gross profit does not cover spend; pause and revise."


def compute_row(row, row_no):
    campaign = (row.get("campaign") or "").strip()
    channel = (row.get("channel") or "").strip()
    if not campaign or not channel:
        raise InputError(f"row {row_no}: 'campaign' and 'channel' must be non-empty")

    days_float = _parse_float(row, "days", row_no)
    if days_float <= 0 or days_float != int(days_float):
        raise InputError(f"row {row_no}: 'days' must be a positive whole number")
    days = int(days_float)

    spend = _parse_float(row, "spend", row_no)
    revenue = _parse_float(row, "revenue", row_no)
    orders = _parse_float(row, "orders", row_no)
    margin = _parse_float(row, "gross_margin_rate", row_no)
    if spend < 0 or revenue < 0 or orders < 0:
        raise InputError(f"row {row_no}: spend, revenue and orders must be >= 0")
    if not (0 < margin <= 1):
        raise InputError(f"row {row_no}: 'gross_margin_rate' must be in (0, 1]; ask the user to confirm it")

    baseline_daily_revenue = _parse_optional_float(row, BASELINE_REVENUE_COLUMN, row_no)
    baseline_daily_orders = _parse_optional_float(row, BASELINE_ORDERS_COLUMN, row_no)
    incremental_rate = _parse_optional_float(row, INCREMENTAL_RATE_COLUMN, row_no)

    if baseline_daily_revenue is not None:
        if baseline_daily_revenue < 0:
            raise InputError(f"row {row_no}: '{BASELINE_REVENUE_COLUMN}' must be >= 0")
        method = "baseline"
        baseline_revenue = baseline_daily_revenue * days
        incremental_revenue = revenue - baseline_revenue
        if baseline_daily_orders is not None:
            if baseline_daily_orders < 0:
                raise InputError(f"row {row_no}: '{BASELINE_ORDERS_COLUMN}' must be >= 0")
            incremental_orders = orders - baseline_daily_orders * days
        else:
            incremental_orders = None
    elif incremental_rate is not None:
        if not (0 <= incremental_rate <= 1):
            raise InputError(f"row {row_no}: '{INCREMENTAL_RATE_COLUMN}' must be in [0, 1]")
        method = "attributed_incremental"
        incremental_revenue = revenue * incremental_rate
        incremental_orders = orders * incremental_rate
    else:
        raise InputError(
            f"row {row_no}: provide '{BASELINE_REVENUE_COLUMN}' (preferred) or "
            f"'{INCREMENTAL_RATE_COLUMN}'; do not guess the increment"
        )

    incremental_gross_profit = incremental_revenue * margin
    net_gain = incremental_gross_profit - spend
    roi = (net_gain / spend) if spend > 0 else None
    roas_attributed = (revenue / spend) if spend > 0 else None
    breakeven_incremental_revenue = spend / margin
    code, advice = _recommendation(spend, incremental_revenue, roi)

    return {
        "campaign": campaign,
        "channel": channel,
        "days": days,
        "spend": round(spend, 2),
        "revenue": round(revenue, 2),
        "orders": round(orders, 2),
        "method": method,
        "gross_margin_rate": margin,
        "incremental_revenue": round(incremental_revenue, 2),
        "incremental_orders": (round(incremental_orders, 2) if incremental_orders is not None else None),
        "incremental_gross_profit": round(incremental_gross_profit, 2),
        "net_gain": round(net_gain, 2),
        "roi": (round(roi, 4) if roi is not None else None),
        "roas_attributed_not_roi": (round(roas_attributed, 4) if roas_attributed is not None else None),
        "breakeven_incremental_revenue": round(breakeven_incremental_revenue, 2),
        "breakeven_spend": round(incremental_gross_profit, 2),
        "recommendation": code,
        "advice": advice,
    }


def load_and_compute(input_path):
    if not input_path.is_file():
        raise InputError(f"input file not found: {input_path.name}; provide a CSV path via --input")
    if input_path.suffix.lower() != ".csv":
        raise InputError("input must be a .csv file (export the spreadsheet as CSV first)")

    with input_path.open(newline="", encoding="utf-8-sig") as handle:
        reader = csv.DictReader(handle)
        if reader.fieldnames is None:
            raise InputError("input CSV has no header row")
        headers = {(name or "").strip() for name in reader.fieldnames}
        missing = sorted(REQUIRED_COLUMNS - headers)
        if missing:
            raise InputError(
                "missing required column(s): " + ", ".join(missing)
                + "; ask the user for these fields instead of guessing"
            )
        rows = [row for row in reader if any((v or "").strip() for v in row.values() if v is not None)]

    if not rows:
        raise InputError("input CSV has no data rows")

    campaigns = []
    seen = set()
    for index, row in enumerate(rows, start=2):
        result = compute_row(row, index)
        key = (result["campaign"], result["channel"])
        if key in seen:
            raise InputError(f"duplicate campaign/channel row: {key[0]} / {key[1]}; merge it before calculating")
        seen.add(key)
        campaigns.append(result)

    total_spend = sum(c["spend"] for c in campaigns)
    total_revenue = sum(c["revenue"] for c in campaigns)
    total_incremental_revenue = sum(c["incremental_revenue"] for c in campaigns)
    total_incremental_gross = sum(c["incremental_gross_profit"] for c in campaigns)
    methods = sorted({c["method"] for c in campaigns})
    notes = [
        "ROI uses incremental gross profit, not attributed revenue.",
        "Spend must include all merchant-borne marketing cost (placement plus merchant-funded discounts/subsidies).",
        "Gross margin rate must exclude the spend items above, otherwise costs are double-counted.",
    ]
    if len(methods) > 1:
        notes.append("Rows use mixed increment methods; compare campaigns within a method first.")

    return {
        "input_file": input_path.name,
        "campaigns": campaigns,
        "totals": {
            "spend": round(total_spend, 2),
            "revenue": round(total_revenue, 2),
            "incremental_revenue": round(total_incremental_revenue, 2),
            "incremental_gross_profit": round(total_incremental_gross, 2),
            "net_gain": round(total_incremental_gross - total_spend, 2),
            "roi": (round((total_incremental_gross - total_spend) / total_spend, 4) if total_spend > 0 else None),
            "roas_attributed_not_roi": (round(total_revenue / total_spend, 4) if total_spend > 0 else None),
        },
        "methods_used": methods,
        "notes": notes,
    }


def write_and_verify(output_path, payload):
    text = json.dumps(payload, ensure_ascii=False, indent=2) + "\n"
    output_path.parent.mkdir(parents=True, exist_ok=True)
    output_path.write_text(text, encoding="utf-8")
    reloaded = json.loads(output_path.read_text(encoding="utf-8"))
    if len(reloaded.get("campaigns", [])) != len(payload["campaigns"]):
        raise OSError("output validation failed: campaign count mismatch after write")
    if output_path.stat().st_size == 0:
        raise OSError("output validation failed: output file is empty")


def main(argv=None):
    parser = argparse.ArgumentParser(description="Calculate incremental marketing ROI from a campaign CSV.")
    parser.add_argument("--input", required=True, help="Campaign CSV path (relative path preferred).")
    parser.add_argument("--output", default=None, help="Optional JSON output path; otherwise JSON goes to stdout.")
    args = parser.parse_args(argv)

    try:
        payload = load_and_compute(Path(args.input))
    except InputError as exc:
        print(f"error: {exc}", file=sys.stderr)
        return EXIT_INPUT
    except OSError as exc:
        print(f"error: {exc}", file=sys.stderr)
        return EXIT_IO

    if args.output:
        try:
            write_and_verify(Path(args.output), payload)
        except (OSError, json.JSONDecodeError) as exc:
            print(f"error: {exc}", file=sys.stderr)
            return EXIT_IO
        print(f"wrote {len(payload['campaigns'])} campaign(s) to {args.output}")
    else:
        print(json.dumps(payload, ensure_ascii=False, indent=2))
    return EXIT_OK


if __name__ == "__main__":
    sys.exit(main())
