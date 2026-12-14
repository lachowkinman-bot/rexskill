#!/usr/bin/env python3
"""Menu-engineering profit analysis (Kasavana-Miller popularity x contribution).

Reads a CSV or JSON list of menu items (selling price, per-serving food
cost, units sold), computes menu mix %, per-item contribution margin and
the weighted-average contribution, then classifies each item into one of
four quadrants: star, plowhorse, puzzle, dog.

Standard library only. Exit codes: 0 = success, 2 = input/validation
error (no quadrant output is produced), 1 = output write/verification error.
"""

from __future__ import annotations

import argparse
import csv
import json
import sys
from pathlib import Path

# Canonical field -> accepted header aliases (English canonical first).
ALIASES = {
    "dish": ["dish", "name", "item", "品项", "菜名", "菜品", "品项名称", "名称"],
    "price": ["price", "售价", "单价"],
    "food_cost": ["food_cost", "cost", "食材成本", "单份食材成本", "成本"],
    "units_sold": ["units_sold", "units", "sold", "销量", "销售数量", "售出数量"],
    "category": ["category", "分类", "类别"],
}
REQUIRED = ("dish", "price", "food_cost", "units_sold")
QUADRANTS = ("star", "plowhorse", "puzzle", "dog")
OUTPUT_FIELDS = [
    "dish", "category", "price", "food_cost", "units_sold",
    "menu_mix_pct", "contribution_margin", "food_cost_pct",
    "gross_margin_pct", "total_contribution", "revenue",
    "contribution_share_pct", "revenue_share_pct",
    "popularity", "margin_level", "quadrant",
]


def _norm_header(name: str) -> str:
    return name.strip().lower()


def load_rows(path: Path) -> list[dict]:
    """Load CSV or JSON rows; raise ValueError with a clear message on failure."""
    suffix = path.suffix.lower()
    if suffix == ".csv":
        with path.open(newline="", encoding="utf-8-sig") as fh:
            reader = csv.DictReader(fh)
            if reader.fieldnames is None:
                raise ValueError("CSV has no header row")
            return [dict(r) for r in reader]
    if suffix == ".json":
        data = json.loads(path.read_text(encoding="utf-8-sig"))
        if not isinstance(data, list) or not all(isinstance(r, dict) for r in data):
            raise ValueError("JSON input must be a list of objects")
        return data
    raise ValueError(f"unsupported input format '{suffix or '(none)'}'; use .csv or .json")


def canon_row(raw: dict, row_no: int, errors: list[str]) -> dict | None:
    """Map one raw row to canonical fields, appending problems to errors."""
    lowered = {_norm_header(str(k)): v for k, v in raw.items() if k is not None}
    item: dict = {}
    for field, aliases in ALIASES.items():
        value = None
        for alias in aliases:
            if _norm_header(alias) in lowered:
                value = lowered[_norm_header(alias)]
                break
        item[field] = value
    for field in REQUIRED:
        if item.get(field) is None or (isinstance(item[field], str) and not item[field].strip()):
            errors.append(f"row {row_no}: missing required field '{field}'")
    if any(item.get(f) is None for f in REQUIRED):
        return None

    dish = str(item["dish"]).strip()
    parsed: dict = {"dish": dish, "category": str(item.get("category") or "").strip()}
    for field in ("price", "food_cost", "units_sold"):
        raw_val = item[field]
        try:
            num = float(str(raw_val).strip().replace(",", ""))
        except (TypeError, ValueError):
            errors.append(f"row {row_no} ({dish}): field '{field}' is not numeric: {raw_val!r}")
            return None
        parsed[field] = num
    if parsed["price"] <= 0:
        errors.append(f"row {row_no} ({dish}): price must be > 0, got {parsed['price']}")
    if parsed["food_cost"] < 0:
        errors.append(f"row {row_no} ({dish}): food_cost must be >= 0, got {parsed['food_cost']}")
    if parsed["units_sold"] < 0 or parsed["units_sold"] != int(parsed["units_sold"]):
        errors.append(
            f"row {row_no} ({dish}): units_sold must be a non-negative integer, "
            f"got {parsed['units_sold']}"
        )
    parsed["units_sold"] = int(parsed["units_sold"]) if parsed["units_sold"] >= 0 else parsed["units_sold"]
    return parsed


def analyze(items: list[dict], popularity_factor: float, cm_threshold: float | None) -> dict:
    total_units = sum(i["units_sold"] for i in items)
    n = len(items)
    expected_mix = 100.0 / n
    pop_threshold = popularity_factor * expected_mix
    warnings: list[str] = []
    if total_units > 0:
        weighted_cm = sum((i["price"] - i["food_cost"]) * i["units_sold"] for i in items) / total_units
    else:
        weighted_cm = sum(i["price"] - i["food_cost"] for i in items) / n
        warnings.append("total units sold is 0; contribution threshold uses a simple average and quadrants are unreliable")
    threshold_cm = weighted_cm if cm_threshold is None else cm_threshold
    total_contribution = sum((i["price"] - i["food_cost"]) * i["units_sold"] for i in items)
    total_revenue = sum(i["price"] * i["units_sold"] for i in items)

    rows = []
    for i in items:
        cm = i["price"] - i["food_cost"]
        mix = (i["units_sold"] / total_units * 100.0) if total_units > 0 else 0.0
        popularity = "high" if mix >= pop_threshold else "low"
        margin_level = "high" if cm >= threshold_cm else "low"
        if popularity == "high" and margin_level == "high":
            quadrant = "star"
        elif popularity == "high":
            quadrant = "plowhorse"
        elif margin_level == "high":
            quadrant = "puzzle"
        else:
            quadrant = "dog"
        contrib = cm * i["units_sold"]
        revenue = i["price"] * i["units_sold"]
        rows.append({
            "dish": i["dish"],
            "category": i["category"],
            "price": round(i["price"], 2),
            "food_cost": round(i["food_cost"], 2),
            "units_sold": i["units_sold"],
            "menu_mix_pct": round(mix, 2),
            "contribution_margin": round(cm, 2),
            "food_cost_pct": round(i["food_cost"] / i["price"] * 100.0, 2),
            "gross_margin_pct": round(cm / i["price"] * 100.0, 2),
            "total_contribution": round(contrib, 2),
            "revenue": round(revenue, 2),
            "contribution_share_pct": round(contrib / total_contribution * 100.0, 2) if total_contribution else 0.0,
            "revenue_share_pct": round(revenue / total_revenue * 100.0, 2) if total_revenue else 0.0,
            "popularity": popularity,
            "margin_level": margin_level,
            "quadrant": quadrant,
        })

    counts = {q: 0 for q in QUADRANTS}
    members: dict[str, list[str]] = {q: [] for q in QUADRANTS}
    for r in rows:
        counts[r["quadrant"]] += 1
        members[r["quadrant"]].append(r["dish"])
    summary = {
        "items": n,
        "total_units_sold": total_units,
        "expected_menu_mix_pct": round(expected_mix, 2),
        "popularity_factor": popularity_factor,
        "popularity_threshold_menu_mix_pct": round(pop_threshold, 2),
        "weighted_average_contribution_margin": round(weighted_cm, 2),
        "cm_threshold": round(threshold_cm, 2),
        "total_contribution": round(total_contribution, 2),
        "counts": counts,
        "quadrants": members,
        "warnings": warnings,
    }
    return {"summary": summary, "rows": rows}


def write_output(path: Path, rows: list[dict]) -> None:
    path.parent.mkdir(parents=True, exist_ok=True)
    with path.open("w", newline="", encoding="utf-8") as fh:
        writer = csv.DictWriter(fh, fieldnames=OUTPUT_FIELDS)
        writer.writeheader()
        writer.writerows(rows)
    # Verify the artifact actually exists, is non-empty, and re-reads correctly.
    if not path.is_file() or path.stat().st_size == 0:
        raise OSError(f"output file missing or empty: {path}")
    with path.open(newline="", encoding="utf-8") as fh:
        written = list(csv.DictReader(fh))
    if len(written) != len(rows):
        raise OSError(f"output verification failed: expected {len(rows)} rows, found {len(written)}")


def main(argv: list[str] | None = None) -> int:
    parser = argparse.ArgumentParser(
        description="Classify menu items by popularity x contribution margin (menu engineering)."
    )
    parser.add_argument("input", help="input CSV or JSON file with dish/price/food_cost/units_sold columns")
    parser.add_argument("-o", "--output", default=None, help="optional output CSV with per-item quadrant results")
    parser.add_argument("--popularity-factor", type=float, default=0.70,
                        help="fraction of equal-share menu mix used as the popularity threshold (default 0.70)")
    parser.add_argument("--cm-threshold", type=float, default=None,
                        help="explicit contribution-margin threshold (default: weighted average CM)")
    args = parser.parse_args(argv)

    if not (0 < args.popularity_factor <= 1):
        print("error: --popularity-factor must be in (0, 1]", file=sys.stderr)
        return 2

    input_path = Path(args.input)
    try:
        raw_rows = load_rows(input_path)
    except FileNotFoundError:
        print(f"error: input file not found: {input_path}", file=sys.stderr)
        return 2
    except (OSError, ValueError, json.JSONDecodeError) as exc:
        print(f"error: could not read input: {exc}", file=sys.stderr)
        return 2

    if not raw_rows:
        print("error: input contains no data rows", file=sys.stderr)
        return 2

    errors: list[str] = []
    items: list[dict] = []
    seen: set[str] = set()
    for idx, raw in enumerate(raw_rows, start=2):
        parsed = canon_row(raw, idx, errors)
        if parsed is None:
            continue
        if parsed["dish"] in seen:
            errors.append(f"row {idx}: duplicate dish '{parsed['dish']}'")
            continue
        seen.add(parsed["dish"])
        items.append(parsed)
    if errors:
        for err in errors:
            print(f"error: {err}", file=sys.stderr)
        return 2

    result = analyze(items, args.popularity_factor, args.cm_threshold)
    summary = result["summary"]

    if args.output:
        try:
            write_output(Path(args.output), result["rows"])
        except OSError as exc:
            print(f"error: {exc}", file=sys.stderr)
            return 1
        summary["output"] = str(args.output)
    else:
        summary["output"] = None

    print(json.dumps(summary, ensure_ascii=False, indent=2))
    return 0


if __name__ == "__main__":
    sys.exit(main())
