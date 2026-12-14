#!/usr/bin/env python3
"""Analyse menu price sensitivity from item/price/quantity sales rows.

Deterministic, standard-library-only helper. Each input row is assumed to be
one comparable observation period for one item (for example one day or one
week); the script averages quantity at each distinct price point for an item
and computes arc elasticity between the lowest and highest price points.

Exit codes:
    0  success; the JSON output was written and re-read successfully
    2  input or validation error (missing file/columns, empty or unusable data)
    3  output error (could not write or verify the output file)
"""
from __future__ import annotations

import argparse
import csv
import json
import sys
from pathlib import Path

ITEM_ALIASES = ("item", "item_name", "name", "dish", "菜品名称", "菜品", "项目")
PRICE_ALIASES = ("price", "menu_price", "unit_price", "售价", "菜单价格", "单价")
QUANTITY_ALIASES = ("quantity", "qty", "units_sold", "sales_quantity", "销量", "销售数量", "数量")
COST_ALIASES = ("unit_cost", "cost", "item_cost", "单位成本", "成本")
DATE_ALIASES = ("date", "period", "日期", "周期")


class InputError(Exception):
    """Raised for problems the user must fix in the input data."""


class OutputError(Exception):
    """Raised when an output file cannot be written or verified."""


def resolve_columns(fieldnames):
    """Map canonical field names to the actual CSV headers (case-insensitive)."""
    if not fieldnames:
        raise InputError("input CSV has no header row")
    lookup = {}
    for name in fieldnames:
        if name is not None:
            lookup[str(name).strip().lower()] = name
    resolved = {}
    for canonical, aliases in (
        ("item", ITEM_ALIASES),
        ("price", PRICE_ALIASES),
        ("quantity", QUANTITY_ALIASES),
    ):
        for alias in aliases:
            if alias in lookup:
                resolved[canonical] = lookup[alias]
                break
    missing = [c for c in ("item", "price", "quantity") if c not in resolved]
    if missing:
        expected = {
            "item": "/".join(ITEM_ALIASES[:3]),
            "price": "/".join(PRICE_ALIASES[:3]),
            "quantity": "/".join(QUANTITY_ALIASES[:3]),
        }
        detail = ", ".join(f"{m} (one of: {expected[m]})" for m in missing)
        raise InputError(f"missing required column(s): {detail}")
    for canonical, aliases in (("unit_cost", COST_ALIASES), ("date", DATE_ALIASES)):
        for alias in aliases:
            if alias in lookup:
                resolved[canonical] = lookup[alias]
                break
    return resolved


def parse_number(raw):
    """Return float(raw) or None when raw is empty/non-numeric."""
    if raw is None:
        return None
    text = str(raw).strip().replace(",", "")
    if not text:
        return None
    try:
        return float(text)
    except ValueError:
        return None


def arc_elasticity(p1, q1, p2, q2):
    """Arc elasticity between two price points; None when the base is zero."""
    avg_p = (p1 + p2) / 2.0
    avg_q = (q1 + q2) / 2.0
    if avg_p == 0 or avg_q == 0:
        return None
    return ((q2 - q1) / avg_q) / ((p2 - p1) / avg_p)


def classify(elasticity):
    """Descriptive label only; thresholds are conventions, not decision rules."""
    if elasticity is None:
        return None
    magnitude = abs(elasticity)
    if magnitude > 1:
        return "elastic"
    if magnitude < 1:
        return "inelastic"
    return "unit_elastic"


def load_groups(path):
    """Read the CSV and group usable rows by item and price point."""
    columns = None
    groups = {}
    skipped = []
    usable = 0
    try:
        handle = path.open("r", encoding="utf-8-sig", newline="")
    except OSError as exc:
        raise InputError(f"cannot open input file: {path} ({exc.strerror or exc})") from exc
    with handle:
        reader = csv.DictReader(handle)
        try:
            columns = resolve_columns(reader.fieldnames)
        except InputError:
            raise
        except Exception as exc:  # defensive: header parsing must not crash cryptically
            raise InputError(f"cannot read CSV header: {exc}") from exc
        for line_no, row in enumerate(reader, start=2):
            if row is None or all(v is None or str(v).strip() == "" for v in row.values()):
                continue
            item_raw = row.get(columns["item"])
            item = str(item_raw).strip() if item_raw is not None else ""
            price = parse_number(row.get(columns["price"]))
            quantity = parse_number(row.get(columns["quantity"]))
            if not item:
                skipped.append({"line": line_no, "reason": "empty item"})
                continue
            if price is None or price <= 0:
                skipped.append({"line": line_no, "reason": "price must be a number > 0"})
                continue
            if quantity is None or quantity < 0:
                skipped.append({"line": line_no, "reason": "quantity must be a number >= 0"})
                continue
            cost = None
            if "unit_cost" in columns:
                cost = parse_number(row.get(columns["unit_cost"]))
                if cost is not None and cost < 0:
                    cost = None
            per_price = groups.setdefault(item, {})
            bucket = per_price.setdefault(
                round(price, 2),
                {"price": round(price, 2), "qty_sum": 0.0, "count": 0,
                 "cost_sum": 0.0, "cost_count": 0},
            )
            bucket["qty_sum"] += quantity
            bucket["count"] += 1
            if cost is not None:
                bucket["cost_sum"] += cost
                bucket["cost_count"] += 1
            usable += 1
    if usable == 0:
        raise InputError("no usable data rows (all rows were empty or invalid)")
    return columns, groups, skipped, usable


def build_item_result(item, per_price):
    points = []
    for price in sorted(per_price):
        bucket = per_price[price]
        mean_qty = bucket["qty_sum"] / bucket["count"]
        mean_cost = bucket["cost_sum"] / bucket["cost_count"] if bucket["cost_count"] else None
        points.append({
            "price": price,
            "observations": bucket["count"],
            "mean_quantity": round(mean_qty, 4),
            "mean_revenue_per_observation": round(price * mean_qty, 4),
            "mean_unit_cost": round(mean_cost, 4) if mean_cost is not None else None,
            "mean_contribution_per_observation": (
                round((price - mean_cost) * mean_qty, 4) if mean_cost is not None else None
            ),
        })

    elasticity = None
    reason = None
    adjacent = []
    if len(points) < 2:
        reason = "insufficient-price-variation: fewer than 2 distinct price points"
    else:
        for first, second in zip(points, points[1:]):
            value = arc_elasticity(
                first["price"], first["mean_quantity"],
                second["price"], second["mean_quantity"],
            )
            adjacent.append({
                "from_price": first["price"],
                "to_price": second["price"],
                "arc_elasticity": round(value, 4) if value is not None else None,
            })
        elasticity = arc_elasticity(
            points[0]["price"], points[0]["mean_quantity"],
            points[-1]["price"], points[-1]["mean_quantity"],
        )
        if elasticity is None:
            reason = "zero-average-quantity-or-price: elasticity undefined"
    return {
        "item": item,
        "price_points": points,
        "adjacent_arc_elasticities": adjacent,
        "arc_elasticity_low_to_high": round(elasticity, 4) if elasticity is not None else None,
        "classification": classify(elasticity),
        "elasticity_reason": reason,
    }


def write_json_output(path, payload):
    try:
        path.parent.mkdir(parents=True, exist_ok=True)
        with path.open("w", encoding="utf-8", newline="\n") as handle:
            json.dump(payload, handle, ensure_ascii=False, indent=2)
            handle.write("\n")
    except OSError as exc:
        raise OutputError(f"cannot write output file: {path} ({exc.strerror or exc})") from exc
    # Verify output before reporting success; never claim an unverified file.
    try:
        with path.open("r", encoding="utf-8") as handle:
            verified = json.load(handle)
    except (OSError, json.JSONDecodeError) as exc:
        raise OutputError(f"output verification failed for {path}: {exc}") from exc
    if "items" not in verified:
        raise OutputError(f"output verification failed for {path}: missing 'items'")


def write_summary_csv(path, items):
    fields = ["item", "price", "observations", "mean_quantity",
              "mean_revenue_per_observation", "mean_contribution_per_observation",
              "arc_elasticity_low_to_high", "classification", "elasticity_reason"]
    try:
        path.parent.mkdir(parents=True, exist_ok=True)
        with path.open("w", encoding="utf-8", newline="") as handle:
            writer = csv.DictWriter(handle, fieldnames=fields)
            writer.writeheader()
            for entry in items:
                for point in entry["price_points"]:
                    writer.writerow({
                        "item": entry["item"],
                        "price": point["price"],
                        "observations": point["observations"],
                        "mean_quantity": point["mean_quantity"],
                        "mean_revenue_per_observation": point["mean_revenue_per_observation"],
                        "mean_contribution_per_observation": point["mean_contribution_per_observation"],
                        "arc_elasticity_low_to_high": entry["arc_elasticity_low_to_high"],
                        "classification": entry["classification"],
                        "elasticity_reason": entry["elasticity_reason"] or "",
                    })
    except OSError as exc:
        raise OutputError(f"cannot write summary CSV: {path} ({exc.strerror or exc})") from exc
    if not path.exists() or path.stat().st_size == 0:
        raise OutputError(f"summary CSV verification failed: {path} is missing or empty")


def analyse(input_path, output_path, summary_path=None):
    columns, groups, skipped, usable = load_groups(input_path)
    items = [build_item_result(item, groups[item]) for item in sorted(groups)]
    payload = {
        "input_file": input_path.name,
        "columns_used": {k: v for k, v in columns.items()},
        "assumptions": (
            "Each row is one comparable observation period; quantity and revenue "
            "are averaged within each distinct price point. Headline elasticity "
            "uses the lowest vs highest price point (arc elasticity)."
        ),
        "summary": {
            "items": len(items),
            "usable_rows": usable,
            "skipped_rows": len(skipped),
            "items_with_elasticity": sum(
                1 for i in items if i["arc_elasticity_low_to_high"] is not None
            ),
        },
        "items": items,
        "skipped_rows": skipped,
    }
    write_json_output(output_path, payload)
    if summary_path is not None:
        write_summary_csv(summary_path, items)
    return payload


def main(argv=None):
    parser = argparse.ArgumentParser(
        description="Compute per-item menu price elasticity from a sales CSV."
    )
    parser.add_argument("--input", required=True,
                        help="CSV file with item, price and quantity columns")
    parser.add_argument("--output", required=True,
                        help="destination JSON file (written and verified before exit 0)")
    parser.add_argument("--summary-csv", default=None,
                        help="optional destination CSV with one row per item/price point")
    args = parser.parse_args(argv)
    try:
        payload = analyse(Path(args.input), Path(args.output),
                          Path(args.summary_csv) if args.summary_csv else None)
    except InputError as exc:
        print(f"error: {exc}", file=sys.stderr)
        return 2
    except OutputError as exc:
        print(f"error: {exc}", file=sys.stderr)
        return 3
    except UnicodeDecodeError as exc:
        print(f"error: input is not valid UTF-8 text: {exc}", file=sys.stderr)
        return 2
    summary = payload["summary"]
    print(
        f"wrote {args.output}: {summary['items']} item(s), "
        f"{summary['usable_rows']} usable row(s), "
        f"{summary['skipped_rows']} skipped row(s), "
        f"{summary['items_with_elasticity']} item(s) with elasticity"
    )
    return 0


if __name__ == "__main__":
    sys.exit(main())
