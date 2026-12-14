#!/usr/bin/env python3
"""Predict restaurant customer lifetime value (LTV) from transaction rows.

Transaction mode (default): read a CSV with columns
    customer_id, order_date, amount
    [contribution_amount | --margin-rate], [segment], [transaction_id]
and write one row per customer. The value basis is contribution when a
contribution_amount column or --margin-rate is supplied; otherwise it is a
revenue proxy and is labelled as such in every output.

Aggregate mode: pass --avg-order-value / --orders-per-month /
--contribution-rate / --monthly-retention instead of --input, for users who
only have summary figures. Writes a single JSON object to --output.

Model (see references/formulas.md):
    monthly_contribution_rate = total_contribution / observation_months
    future = monthly_contribution_rate * sum_{t=1..H} r^t / (1+d_m)^t
where r is the pooled month-to-month activity retention estimated from the
data (or --monthly-retention when supplied) and d_m is the monthly discount
rate derived from --annual-discount-rate. This is a transparent scenario
estimate, not a fitted BG/NBD probability model.

Exit codes: 0 success; 2 usage/input-validation error; 1 I/O error.
"""
from __future__ import annotations

import argparse
import csv
import json
import math
import sys
from collections import defaultdict
from datetime import date, datetime
from pathlib import Path

REQUIRED_COLUMNS = ("customer_id", "order_date", "amount")
DATE_FORMATS = (
    "%Y-%m-%d",
    "%Y/%m/%d",
    "%Y-%m-%d %H:%M:%S",
    "%Y/%m/%d %H:%M:%S",
    "%Y-%m-%dT%H:%M:%S",
)


class InputError(ValueError):
    """Raised for any user-data or argument problem (exit code 2)."""


def parse_date(raw: str, where: str) -> date:
    text = raw.strip()
    for fmt in DATE_FORMATS:
        try:
            return datetime.strptime(text, fmt).date()
        except ValueError:
            continue
    try:
        return datetime.fromisoformat(text).date()
    except ValueError as exc:
        raise InputError(f"{where}: unrecognised order_date {raw!r} (expected YYYY-MM-DD)") from exc


def parse_money(raw: str, where: str) -> float:
    text = raw.strip().replace(",", "").replace("¥", "").replace("￥", "")
    try:
        value = float(text)
    except ValueError as exc:
        raise InputError(f"{where}: amount {raw!r} is not numeric") from exc
    if not math.isfinite(value):
        raise InputError(f"{where}: amount {raw!r} is not finite")
    return value


def month_index(d: date) -> int:
    return d.year * 12 + d.month


def month_label(idx: int) -> str:
    year, month0 = divmod(idx - 1, 12)
    return f"{year:04d}-{month0 + 1:02d}"


def percentile(values: list[float], pct: float) -> float:
    if not values:
        return 0.0
    ordered = sorted(values)
    rank = (len(ordered) - 1) * pct
    low = math.floor(rank)
    high = math.ceil(rank)
    if low == high:
        return ordered[int(rank)]
    return ordered[low] + (ordered[high] - ordered[low]) * (rank - low)


def discount_factor(retention: float, annual_discount: float, horizon: int) -> float:
    monthly = (1.0 + annual_discount) ** (1.0 / 12.0) - 1.0
    return sum((retention ** t) / ((1.0 + monthly) ** t) for t in range(1, horizon + 1))


def read_transactions(path: Path, margin_rate: float | None) -> tuple[list[dict], dict]:
    if not path.is_file():
        raise InputError(f"input file not found: {path}")
    try:
        handle = path.open("r", encoding="utf-8-sig", newline="")
    except OSError as exc:
        raise InputError(f"cannot open input file {path}: {exc}") from exc
    stats = {"rows_in": 0, "duplicates_dropped": 0, "basis": ""}
    rows: list[dict] = []
    seen_txn: set[str] = set()
    with handle:
        reader = csv.DictReader(handle)
        if reader.fieldnames is None:
            raise InputError("input CSV has no header row")
        fields = [name.strip() for name in reader.fieldnames if name is not None]
        missing = [c for c in REQUIRED_COLUMNS if c not in fields]
        if missing:
            raise InputError(
                "missing required column(s): " + ", ".join(missing)
                + "; expected columns: customer_id, order_date, amount "
                "[contribution_amount or --margin-rate], [segment], [transaction_id]"
            )
        has_contrib_col = "contribution_amount" in fields
        has_segment = "segment" in fields
        has_txn = "transaction_id" in fields
        if has_contrib_col:
            stats["basis"] = "contribution_amount column"
        elif margin_rate is not None:
            stats["basis"] = "amount * --margin-rate"
        else:
            stats["basis"] = "revenue proxy (no contribution supplied)"
        for line_no, raw in enumerate(reader, start=2):
            stats["rows_in"] += 1
            where = f"row {line_no}"
            customer_id = (raw.get("customer_id") or "").strip()
            if not customer_id:
                raise InputError(f"{where}: empty customer_id")
            date_raw = (raw.get("order_date") or "").strip()
            if not date_raw:
                raise InputError(f"{where}: empty order_date")
            amount_raw = (raw.get("amount") or "").strip()
            if amount_raw == "":
                raise InputError(f"{where}: empty amount")
            amount = parse_money(amount_raw, where)
            if has_contrib_col:
                contrib_raw = (raw.get("contribution_amount") or "").strip()
                if contrib_raw == "":
                    raise InputError(f"{where}: empty contribution_amount")
                contribution = parse_money(contrib_raw, where)
            elif margin_rate is not None:
                contribution = amount * margin_rate
            else:
                contribution = amount
            if has_txn:
                txn_id = (raw.get("transaction_id") or "").strip()
                if txn_id:
                    if txn_id in seen_txn:
                        stats["duplicates_dropped"] += 1
                        continue
                    seen_txn.add(txn_id)
            rows.append(
                {
                    "customer_id": customer_id,
                    "order_date": parse_date(date_raw, where),
                    "amount": amount,
                    "contribution": contribution,
                    "segment": (raw.get("segment") or "").strip() if has_segment else "",
                }
            )
    if not rows:
        raise InputError("input CSV contains no data rows")
    return rows, stats


def pooled_retention(customers: dict, end_month: int) -> tuple[float | None, int, int]:
    numerator = 0
    denominator = 0
    for info in customers.values():
        for m in info["active_months"]:
            if m < end_month:
                denominator += 1
                if m + 1 in info["active_months"]:
                    numerator += 1
    if denominator == 0:
        return None, numerator, denominator
    return numerator / denominator, numerator, denominator


def summarise_group(label: str, members: list[dict]) -> dict:
    def vals(key: str) -> list[float]:
        return [m[key] for m in members]

    return {
        "group": label,
        "customers": len(members),
        "orders": sum(m["order_count"] for m in members),
        "historical_contribution_mean": round(_mean(vals("historical_contribution")), 2),
        "historical_contribution_median": round(percentile(vals("historical_contribution"), 0.5), 2),
        "predicted_future_contribution_mean": round(_mean(vals("predicted_future_contribution")), 2),
        "predicted_total_ltv_mean": round(_mean(vals("predicted_total_ltv")), 2),
        "predicted_total_ltv_median": round(percentile(vals("predicted_total_ltv"), 0.5), 2),
    }


def _mean(values: list[float]) -> float:
    return sum(values) / len(values) if values else 0.0


def run_transactions(args) -> dict:
    rows, stats = read_transactions(Path(args.input), args.margin_rate)
    customers: dict[str, dict] = {}
    for row in rows:
        info = customers.setdefault(
            row["customer_id"],
            {
                "customer_id": row["customer_id"],
                "segment": row["segment"],
                "orders": 0,
                "revenue": 0.0,
                "contribution": 0.0,
                "first_month": month_index(row["order_date"]),
                "active_months": set(),
            },
        )
        info["orders"] += 1
        info["revenue"] += row["amount"]
        info["contribution"] += row["contribution"]
        info["first_month"] = min(info["first_month"], month_index(row["order_date"]))
        info["active_months"].add(month_index(row["order_date"]))
    end_month = max(month_index(r["order_date"]) for r in rows)

    estimated, num, den = pooled_retention(customers, end_month)
    retention_basis = "estimated from data (pooled month-to-month activity retention)"
    if args.monthly_retention is not None:
        retention = args.monthly_retention
        retention_basis = "supplied via --monthly-retention"
    elif estimated is not None:
        retention = estimated
    else:
        retention = 1.0
        retention_basis = "ASSUMED 1.0: no month-to-month pair is observable in the data"
    factor = discount_factor(retention, args.annual_discount_rate, args.horizon_months)

    out_rows = []
    for info in customers.values():
        observation_months = end_month - info["first_month"] + 1
        monthly_rate = info["contribution"] / observation_months
        future = monthly_rate * factor
        out_rows.append(
            {
                "customer_id": info["customer_id"],
                "segment": info["segment"],
                "cohort_month": month_label(info["first_month"]),
                "first_order_month": month_label(info["first_month"]),
                "observation_months": observation_months,
                "active_months": len(info["active_months"]),
                "order_count": info["orders"],
                "single_order": str(info["orders"] == 1).lower(),
                "historical_revenue": round(info["revenue"], 2),
                "historical_contribution": round(info["contribution"], 2),
                "monthly_contribution_rate": round(monthly_rate, 2),
                "predicted_future_contribution": round(future, 2),
                "predicted_total_ltv": round(info["contribution"] + future, 2),
                "value_basis": stats["basis"],
            }
        )
    out_rows.sort(key=lambda r: (r["segment"], r["customer_id"]))

    segments: dict[str, list[dict]] = defaultdict(list)
    for r in out_rows:
        segments[r["segment"] or "(no segment)"].append(r)
    summary = {
        "mode": "transactions",
        "value_basis": stats["basis"],
        "customers": len(out_rows),
        "orders_counted": stats["rows_in"] - stats["duplicates_dropped"],
        "rows_in": stats["rows_in"],
        "duplicates_dropped": stats["duplicates_dropped"],
        "data_end_month": month_label(end_month),
        "horizon_months": args.horizon_months,
        "annual_discount_rate": args.annual_discount_rate,
        "monthly_retention": round(retention, 6),
        "retention_basis": retention_basis,
        "retention_pairs": {"continued": num, "observable": den},
        "discounted_retention_factor": round(factor, 6),
        "single_order_customers": sum(1 for r in out_rows if r["single_order"] == "true"),
        "overall": summarise_group("overall", out_rows),
        "by_segment": [summarise_group(k, segments[k]) for k in sorted(segments)],
    }
    return {"rows": out_rows, "summary": summary}


def run_aggregate(args) -> dict:
    if args.avg_order_value is None or args.orders_per_month is None or args.contribution_rate is None:
        raise InputError(
            "aggregate mode requires --avg-order-value, --orders-per-month and --contribution-rate"
        )
    if args.monthly_retention is None:
        raise InputError("aggregate mode requires --monthly-retention (ask the user; do not guess a churn rate)")
    monthly_contribution = args.avg_order_value * args.orders_per_month * args.contribution_rate
    factor = discount_factor(args.monthly_retention, args.annual_discount_rate, args.horizon_months)
    future = monthly_contribution * factor
    historical = None
    if args.observed_months is not None:
        historical = round(monthly_contribution * args.observed_months, 2)
    return {
        "mode": "aggregate",
        "value_basis": "aggregate contribution (avg order value * orders/month * contribution rate)",
        "monthly_contribution": round(monthly_contribution, 2),
        "monthly_retention": args.monthly_retention,
        "retention_basis": "supplied via --monthly-retention",
        "horizon_months": args.horizon_months,
        "annual_discount_rate": args.annual_discount_rate,
        "discounted_retention_factor": round(factor, 6),
        "historical_contribution_assuming_steady_rate": historical,
        "predicted_future_contribution": round(future, 2),
        "predicted_total_ltv": round(future + historical, 2) if historical is not None else None,
    }


def write_csv(path: Path, rows: list[dict]) -> None:
    path.parent.mkdir(parents=True, exist_ok=True)
    fieldnames = list(rows[0].keys())
    with path.open("w", encoding="utf-8", newline="") as handle:
        writer = csv.DictWriter(handle, fieldnames=fieldnames)
        writer.writeheader()
        writer.writerows(rows)
    # Output verification: re-read and confirm the row count.
    with path.open("r", encoding="utf-8", newline="") as handle:
        written = sum(1 for _ in csv.DictReader(handle))
    if written != len(rows):
        raise InputError(f"output verification failed: wrote {written} rows, expected {len(rows)}")


def write_json(path: Path, payload: dict) -> None:
    path.parent.mkdir(parents=True, exist_ok=True)
    path.write_text(json.dumps(payload, ensure_ascii=False, indent=2) + "\n", encoding="utf-8")
    json.loads(path.read_text(encoding="utf-8"))


def build_parser() -> argparse.ArgumentParser:
    parser = argparse.ArgumentParser(
        description="Predict restaurant customer lifetime value (contribution basis) from transactions or aggregate figures."
    )
    parser.add_argument("--input", help="CSV with customer_id, order_date, amount [, contribution_amount, segment, transaction_id]")
    parser.add_argument("--output", required=True, help="output CSV (transaction mode) or JSON (aggregate mode)")
    parser.add_argument("--summary-output", help="optional JSON summary path (transaction mode)")
    parser.add_argument("--horizon-months", type=int, default=12, help="forecast horizon in months (1-120, default 12)")
    parser.add_argument("--annual-discount-rate", type=float, default=0.0, help="annual discount rate, e.g. 0.08 (default 0)")
    parser.add_argument("--margin-rate", type=float, help="contribution margin rate 0-1 applied to amount when no contribution_amount column (transaction mode)")
    parser.add_argument("--monthly-retention", type=float, help="override pooled retention with a supplied rate 0-1; required in aggregate mode")
    parser.add_argument("--avg-order-value", type=float, help="aggregate mode: average order amount")
    parser.add_argument("--orders-per-month", type=float, help="aggregate mode: orders per customer per month")
    parser.add_argument("--contribution-rate", type=float, help="aggregate mode: contribution rate 0-1")
    parser.add_argument("--observed-months", type=float, help="aggregate mode: months behind the steady-rate historical figure")
    return parser


def validate_args(args) -> None:
    if not 1 <= args.horizon_months <= 120:
        raise InputError("--horizon-months must be between 1 and 120")
    if args.annual_discount_rate <= -1:
        raise InputError("--annual-discount-rate must be greater than -1")
    for name, value in (("--margin-rate", args.margin_rate), ("--monthly-retention", args.monthly_retention), ("--contribution-rate", args.contribution_rate)):
        if value is not None and not 0.0 <= value <= 1.0:
            raise InputError(f"{name} must be between 0 and 1")
    aggregate_given = any(
        v is not None for v in (args.avg_order_value, args.orders_per_month, args.contribution_rate, args.observed_months)
    )
    if args.input and aggregate_given:
        raise InputError("give either --input (transaction mode) or aggregate figures, not both")
    if not args.input and not aggregate_given and args.monthly_retention is None:
        raise InputError("provide --input for transaction mode, or aggregate figures for aggregate mode")


def main(argv=None) -> int:
    parser = build_parser()
    args = parser.parse_args(argv)
    try:
        validate_args(args)
        if args.input:
            result = run_transactions(args)
            write_csv(Path(args.output), result["rows"])
            if args.summary_output:
                write_json(Path(args.summary_output), result["summary"])
            payload = result["summary"]
        else:
            payload = run_aggregate(args)
            write_json(Path(args.output), payload)
    except InputError as exc:
        print(f"error: {exc}", file=sys.stderr)
        return 2
    except OSError as exc:
        print(f"error: I/O failure: {exc}", file=sys.stderr)
        return 1
    print(json.dumps(payload, ensure_ascii=False, indent=2))
    return 0


if __name__ == "__main__":
    sys.exit(main())
