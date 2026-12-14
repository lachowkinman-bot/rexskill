#!/usr/bin/env python3
"""Packaging cost analysis for takeaway packaging (stdlib only).

Reads a CSV where each row is one packaging component for one category:

    category,qty_per_order,unit_cost,orders[,revenue_per_order]
    [,leaked_orders][,complaints],component

Category-level fields (orders, revenue_per_order, leaked_orders,
complaints) must agree across rows of the same category; disagreements
are input errors, never silently averaged or guessed.

unit_cost and revenue_per_order use whatever amount unit the caller
supplied; the script never invents a market value for a missing cost.

Exit codes: 0 = success (warnings may still be reported),
2 = input / validation error, 1 = unexpected failure.
Examples use forward slashes and paths supplied by the caller.
"""

from __future__ import annotations

import argparse
import csv
import json
import sys
from collections import defaultdict
from pathlib import Path

REQUIRED = ("category", "component", "qty_per_order", "unit_cost", "orders")
OPTIONAL_CATEGORY = ("revenue_per_order", "leaked_orders", "complaints")


class InputError(ValueError):
    """Caller-supplied data is missing or inconsistent."""


def _number(row, field, lineno, *, integer=False):
    raw = (row.get(field) or "").strip()
    if raw == "":
        raise InputError(
            f"row {lineno}: field '{field}' is blank; "
            "ask the user to supply it instead of guessing a value"
        )
    try:
        value = float(raw)
    except ValueError as exc:
        raise InputError(f"row {lineno}: field '{field}' value {raw!r} is not a number") from exc
    if value < 0:
        raise InputError(f"row {lineno}: field '{field}' must not be negative (got {raw!r})")
    if integer:
        if value != int(value):
            raise InputError(f"row {lineno}: field '{field}' must be a whole number (got {raw!r})")
        return int(value)
    return value


def load_rows(path: Path) -> list[dict]:
    if not path.is_file():
        raise InputError(f"input file not found: {path.as_posix()}")
    try:
        with path.open(newline="", encoding="utf-8-sig") as handle:
            reader = csv.DictReader(handle)
            if reader.fieldnames is None:
                raise InputError("input CSV has no header row")
            missing = [c for c in REQUIRED if c not in reader.fieldnames]
            if missing:
                raise InputError(
                    "input CSV is missing required column(s): "
                    + ", ".join(missing)
                    + "; required columns are: "
                    + ", ".join(REQUIRED)
                )
            rows = []
            for lineno, row in enumerate(reader, start=2):
                if row is None or all((v or "").strip() == "" for v in row.values()):
                    continue  # blank line
                category = (row.get("category") or "").strip()
                component = (row.get("component") or "").strip()
                if not category or not component:
                    raise InputError(f"row {lineno}: 'category' and 'component' must not be blank")
                parsed = {
                    "category": category,
                    "component": component,
                    "qty_per_order": _number(row, "qty_per_order", lineno),
                    "unit_cost": _number(row, "unit_cost", lineno),
                    "orders": _number(row, "orders", lineno, integer=True),
                }
                if parsed["orders"] == 0:
                    raise InputError(f"row {lineno}: 'orders' must be greater than 0 for {category!r}")
                for field in OPTIONAL_CATEGORY:
                    raw = (row.get(field) or "").strip()
                    if raw == "":
                        parsed[field] = None
                    elif field == "revenue_per_order":
                        parsed[field] = _number(row, field, lineno)
                    else:
                        parsed[field] = _number(row, field, lineno, integer=True)
                rows.append(parsed)
    except OSError as exc:
        raise InputError(f"cannot read input file: {exc}") from exc
    if not rows:
        raise InputError("input CSV has no data rows")
    return rows


def aggregate(rows: list[dict], max_cost_rate: float | None) -> dict:
    by_category: dict[str, list[dict]] = defaultdict(list)
    for row in rows:
        by_category[row["category"]].append(row)

    warnings: list[str] = []
    categories: dict[str, dict] = {}
    for category in sorted(by_category):
        items = by_category[category]
        level: dict[str, float | int | None] = {}
        for field in ("orders",) + OPTIONAL_CATEGORY:
            values = {item[field] for item in items if item[field] is not None}
            if len(values) > 1:
                raise InputError(
                    f"category {category!r}: inconsistent '{field}' values "
                    f"{sorted(values)} across its rows; fix the input so each "
                    "category has one value for this field"
                )
            level[field] = values.pop() if values else None
        per_order = round(sum(i["qty_per_order"] * i["unit_cost"] for i in items), 4)
        orders = level["orders"]
        revenue = level["revenue_per_order"]
        cost_rate = round(per_order / revenue, 4) if revenue else None
        if revenue is None:
            warnings.append(
                f"category {category!r}: no revenue_per_order supplied, "
                "so its packaging cost rate cannot be computed; ask the user for it"
            )
        leaked = level["leaked_orders"] or 0
        complaints = level["complaints"] or 0
        categories[category] = {
            "components": [
                {
                    "component": i["component"],
                    "qty_per_order": i["qty_per_order"],
                    "unit_cost": i["unit_cost"],
                    "line_cost_per_order": round(i["qty_per_order"] * i["unit_cost"], 4),
                }
                for i in items
            ],
            "orders": orders,
            "revenue_per_order": revenue,
            "cost_per_order": per_order,
            "total_packaging_cost": round(per_order * orders, 2),
            "cost_rate": cost_rate,
            "leaked_orders": leaked,
            "leak_rate": round(leaked / orders, 4) if orders else None,
            "complaints": complaints,
            "complaint_rate": round(complaints / orders, 4) if orders else None,
            "flagged_over_cost_rate": bool(
                max_cost_rate is not None
                and cost_rate is not None
                and cost_rate > max_cost_rate
            ),
        }

    total_orders = sum(c["orders"] for c in categories.values())
    total_cost = round(sum(c["total_packaging_cost"] for c in categories.values()), 2)
    revenue_rows = [c for c in categories.values() if c["revenue_per_order"] is not None]
    total_revenue = round(sum(c["revenue_per_order"] * c["orders"] for c in revenue_rows), 2)
    return {
        "amount_unit": "same unit as supplied unit_cost / revenue_per_order",
        "max_cost_rate": max_cost_rate,
        "categories": categories,
        "totals": {
            "orders": total_orders,
            "total_packaging_cost": total_cost,
            "cost_per_order": round(total_cost / total_orders, 4) if total_orders else None,
            "weighted_cost_rate": round(total_cost / total_revenue, 4) if total_revenue else None,
            "leaked_orders": sum(c["leaked_orders"] for c in categories.values()),
            "leak_rate": round(
                sum(c["leaked_orders"] for c in categories.values()) / total_orders, 4
            ) if total_orders else None,
        },
        "most_expensive_categories": [
            name
            for name, _ in sorted(
                categories.items(), key=lambda kv: kv[1]["cost_per_order"], reverse=True
            )
        ],
        "warnings": warnings,
    }


def write_outputs(result: dict, out_dir: Path) -> list[Path]:
    out_dir.mkdir(parents=True, exist_ok=True)
    json_path = out_dir / "packaging_analysis.json"
    md_path = out_dir / "packaging_report.md"
    csv_path = out_dir / "packaging_summary.csv"

    json_path.write_text(json.dumps(result, ensure_ascii=False, indent=2) + "\n", encoding="utf-8")

    with csv_path.open("w", newline="", encoding="utf-8") as handle:
        writer = csv.writer(handle)
        writer.writerow([
            "category", "orders", "cost_per_order", "total_packaging_cost",
            "revenue_per_order", "cost_rate", "leak_rate", "complaint_rate",
            "flagged_over_cost_rate",
        ])
        for name, c in result["categories"].items():
            writer.writerow([
                name, c["orders"], c["cost_per_order"], c["total_packaging_cost"],
                c["revenue_per_order"], c["cost_rate"], c["leak_rate"],
                c["complaint_rate"], c["flagged_over_cost_rate"],
            ])

    totals = result["totals"]
    lines = [
        "# 外卖包装成本与体验平衡分析",
        "",
        f"- 总订单数: {totals['orders']}",
        f"- 包装总成本: {totals['total_packaging_cost']}（金额单位与输入一致）",
        f"- 单均包装成本: {totals['cost_per_order']}",
        f"- 加权包装成本率: {totals['weighted_cost_rate']}",
        f"- 漏液订单: {totals['leaked_orders']}，漏液率: {totals['leak_rate']}",
        "",
        "## 品类明细",
        "",
        "| 品类 | 单均包装成本 | 成本率 | 漏液率 | 超阈值 |",
        "|---|---|---|---|---|",
    ]
    for name, c in result["categories"].items():
        lines.append(
            f"| {name} | {c['cost_per_order']} | {c['cost_rate']} | {c['leak_rate']} "
            f"| {'是' if c['flagged_over_cost_rate'] else '否'} |"
        )
    if result["warnings"]:
        lines += ["", "## 警告", ""] + [f"- {w}" for w in result["warnings"]]
    lines.append("")
    md_path.write_text("\n".join(lines), encoding="utf-8")
    return [json_path, md_path, csv_path]


def verify_outputs(paths: list[Path], expected_categories: int) -> None:
    for path in paths:
        if not path.is_file() or path.stat().st_size == 0:
            raise RuntimeError(f"output was not written correctly: {path.as_posix()}")
    data = json.loads(paths[0].read_text(encoding="utf-8"))
    if len(data.get("categories", {})) != expected_categories:
        raise RuntimeError("output JSON category count does not match the input")
    with paths[2].open(newline="", encoding="utf-8") as handle:
        csv_rows = list(csv.reader(handle))
    if len(csv_rows) != expected_categories + 1:
        raise RuntimeError("output CSV row count does not match the input")


def main(argv=None) -> int:
    parser = argparse.ArgumentParser(
        description="Compute per-category packaging cost per order, cost rate and leak rate from a CSV."
    )
    parser.add_argument("--input", required=True, help="input CSV path (caller-supplied, forward slashes ok)")
    parser.add_argument("--output-dir", default="packaging-output", help="directory for JSON/Markdown/CSV outputs")
    parser.add_argument(
        "--max-cost-rate",
        type=float,
        default=None,
        help="optional flag threshold as a fraction, e.g. 0.08 for 8%%; confirm the threshold with the user",
    )
    args = parser.parse_args(argv)
    if args.max_cost_rate is not None and not (0 < args.max_cost_rate < 1):
        parser.error("--max-cost-rate must be between 0 and 1 (exclusive)")
    try:
        rows = load_rows(Path(args.input))
        result = aggregate(rows, args.max_cost_rate)
        out_dir = Path(args.output_dir)
        paths = write_outputs(result, out_dir)
        verify_outputs(paths, len(result["categories"]))
    except InputError as exc:
        print(f"error: {exc}", file=sys.stderr)
        return 2
    except Exception as exc:  # unexpected failure: surface it, do not fake success
        print(f"error: unexpected failure: {exc}", file=sys.stderr)
        return 1
    totals = result["totals"]
    print(
        f"ok: categories={len(result['categories'])} orders={totals['orders']} "
        f"cost_per_order={totals['cost_per_order']} leak_rate={totals['leak_rate']} "
        f"warnings={len(result['warnings'])}"
    )
    for path in paths:
        print(f"wrote: {path.as_posix()}")
    return 0


if __name__ == "__main__":
    sys.exit(main())
