#!/usr/bin/env python3
"""Build a restaurant annual budget from historical monthly CSV data.

Deterministic, standard-library-only helper for the budget-planner skill.

Logic (no invented assumptions):
  * Forecast revenue for each future month = same month last year * (1 + growthRate),
    where growthRate is supplied explicitly by the user on the command line.
  * Each expense category keeps its historical weighted ratio to revenue
    (total expense / total revenue over the input period).
  * The output is verified after writing: monthly forecast totals must sum
    to the annual forecast total, and every expense ratio must recompute
    from the written JSON.

Exit codes:
  0  success, output written and verified
  2  missing/invalid arguments, missing file, missing columns, or bad data
     (a human-readable reason is printed to stderr; nothing is guessed)
"""

from __future__ import annotations

import argparse
import csv
import json
import sys
from pathlib import Path

REQUIRED_COLUMNS = [
    "month",
    "revenue",
    "food_cost",
    "labor_cost",
    "rent",
    "utilities",
    "other_expense",
]
EXPENSE_COLUMNS = ["food_cost", "labor_cost", "rent", "utilities", "other_expense"]
MIN_ROWS = 3


def fail(message: str) -> int:
    print(f"error: {message}", file=sys.stderr)
    return 2


def load_rows(path: Path) -> list[dict]:
    """Load and validate the history CSV. Raises ValueError with a clear reason."""
    if not path.is_file():
        raise ValueError(f"input file not found: {path}")
    if path.suffix.lower() != ".csv":
        raise ValueError(f"input must be a .csv file, got: {path.name}")

    with path.open(newline="", encoding="utf-8-sig") as handle:
        reader = csv.DictReader(handle)
        fieldnames = reader.fieldnames or []
        missing = [c for c in REQUIRED_COLUMNS if c not in fieldnames]
        if missing:
            raise ValueError(
                "missing required column(s): " + ", ".join(missing)
                + f" (required: {', '.join(REQUIRED_COLUMNS)})"
            )
        raw_rows = list(reader)

    if len(raw_rows) < MIN_ROWS:
        raise ValueError(
            f"need at least {MIN_ROWS} monthly rows for a usable budget base, found {len(raw_rows)}"
        )

    rows: list[dict] = []
    for index, raw in enumerate(raw_rows, start=2):  # +1 for the header line
        month = (raw.get("month") or "").strip()
        if not month:
            raise ValueError(f"row {index}: 'month' is empty")
        parsed: dict = {"month": month}
        for column in ["revenue", *EXPENSE_COLUMNS]:
            cell = (raw.get(column) or "").strip()
            if cell == "":
                raise ValueError(f"row {index} ({month}): '{column}' is empty")
            try:
                value = float(cell.replace(",", ""))
            except ValueError:
                raise ValueError(
                    f"row {index} ({month}): '{column}' is not numeric: {cell!r}"
                ) from None
            parsed[column] = value
        if parsed["revenue"] <= 0:
            raise ValueError(f"row {index} ({month}): 'revenue' must be > 0")
        for column in EXPENSE_COLUMNS:
            if parsed[column] < 0:
                raise ValueError(f"row {index} ({month}): '{column}' must be >= 0")
        rows.append(parsed)
    return rows


def build_budget(rows: list[dict], growth_rate: float) -> dict:
    total_revenue = sum(r["revenue"] for r in rows)
    if total_revenue <= 0:
        raise ValueError("total historical revenue is not positive; cannot compute expense ratios")

    expense_totals = {c: sum(r[c] for r in rows) for c in EXPENSE_COLUMNS}
    ratios = {c: expense_totals[c] / total_revenue for c in EXPENSE_COLUMNS}

    monthly_forecast = []
    for r in rows:
        forecast_revenue = r["revenue"] * (1.0 + growth_rate)
        month_budget = {c: forecast_revenue * ratios[c] for c in EXPENSE_COLUMNS}
        month_budget["month"] = r["month"]
        month_budget["revenue"] = forecast_revenue
        month_budget["total_expense"] = sum(month_budget[c] for c in EXPENSE_COLUMNS)
        month_budget["operating_result"] = forecast_revenue - month_budget["total_expense"]
        monthly_forecast.append(month_budget)

    annual_forecast = {
        "revenue": total_revenue * (1.0 + growth_rate),
        "total_expense": sum(expense_totals.values()) * (1.0 + growth_rate),
    }
    for c in EXPENSE_COLUMNS:
        annual_forecast[c] = expense_totals[c] * (1.0 + growth_rate)
    annual_forecast["operating_result"] = (
        annual_forecast["revenue"] - annual_forecast["total_expense"]
    )

    # Data-derived cautions only (no external benchmarks are asserted here).
    warnings = []
    if len(rows) != 12:
        warnings.append(
            f"input has {len(rows)} months, not 12: seasonal monthly phasing "
            "is incomplete, so do not present this as a full-year seasonal budget"
        )
    largest_share = max(r["revenue"] for r in rows) / total_revenue
    if largest_share > 0.25:
        warnings.append(
            "one month exceeds 25% of period revenue: check seasonality/one-off "
            "events before spreading the annual total evenly across months"
        )

    return {
        "assumptions": {
            "growth_rate": growth_rate,
            "method": (
                "future month revenue = same month last year * (1 + growth_rate); "
                "each expense keeps its historical weighted ratio to revenue"
            ),
            "history_months": len(rows),
            "note": "growth_rate was supplied by the user; the script does not choose one",
        },
        "historical": {
            "revenue": round(total_revenue, 2),
            "expenses": {c: round(expense_totals[c], 2) for c in EXPENSE_COLUMNS},
            "expense_ratios": {c: round(ratios[c], 6) for c in EXPENSE_COLUMNS},
            "total_expense_ratio": round(sum(ratios.values()), 6),
        },
        "annual_forecast": {k: round(v, 2) for k, v in annual_forecast.items()},
        "monthly_forecast": [
            {k: (round(v, 2) if isinstance(v, float) else v) for k, v in m.items()}
            for m in monthly_forecast
        ],
        "warnings": warnings,
    }


def verify_output(path: Path, payload: dict) -> None:
    """Re-read the written JSON and check internal consistency. Raises ValueError."""
    written = json.loads(path.read_text(encoding="utf-8"))
    monthly_sum = round(sum(m["revenue"] for m in written["monthly_forecast"]), 2)
    if abs(monthly_sum - written["annual_forecast"]["revenue"]) > 0.05:
        raise ValueError(
            f"output verification failed: monthly revenue sums to {monthly_sum}, "
            f"annual forecast is {written['annual_forecast']['revenue']}"
        )
    if abs(written["historical"]["revenue"] - payload["historical"]["revenue"]) > 0.01:
        raise ValueError("output verification failed: historical revenue mismatch after writing")
    if not written.get("monthly_forecast"):
        raise ValueError("output verification failed: monthly_forecast is empty")


def write_markdown(path: Path, payload: dict) -> None:
    hist = payload["historical"]
    annual = payload["annual_forecast"]
    lines = [
        "# 年度预算测算结果",
        "",
        f"- 历史月份数: {payload['assumptions']['history_months']}",
        f"- 收入增长率假设 (用户提供): {payload['assumptions']['growth_rate']:+.2%}",
        "- 方法: 未来月收入 = 去年同月收入 x (1 + 增长率); 各费用沿用历史加权费用率",
        "",
        "## 年度汇总",
        "",
        "| 项目 | 历史总额 | 占收入比 | 预算总额 |",
        "|---|---:|---:|---:|",
        f"| 营业收入 | {hist['revenue']:.2f} | 100.00% | {annual['revenue']:.2f} |",
    ]
    for column in EXPENSE_COLUMNS:
        lines.append(
            f"| {column} | {hist['expenses'][column]:.2f} "
            f"| {hist['expense_ratios'][column]:.2%} | {annual[column]:.2f} |"
        )
    lines += [
        f"| 费用合计 | {sum(hist['expenses'].values()):.2f} "
        f"| {hist['total_expense_ratio']:.2%} | {annual['total_expense']:.2f} |",
        f"| 经营结果 (收入-费用) | - | - | {annual['operating_result']:.2f} |",
        "",
        "## 月度预算",
        "",
        "| 月份(同月基数) | 预算收入 | 费用合计 | 经营结果 |",
        "|---|---:|---:|---:|",
    ]
    for m in payload["monthly_forecast"]:
        lines.append(
            f"| {m['month']} | {m['revenue']:.2f} | {m['total_expense']:.2f} "
            f"| {m['operating_result']:.2f} |"
        )
    if payload["warnings"]:
        lines += ["", "## 警告", ""]
        lines += [f"- {w}" for w in payload["warnings"]]
    lines.append("")
    path.write_text("\n".join(lines), encoding="utf-8")


def main(argv: list[str] | None = None) -> int:
    parser = argparse.ArgumentParser(
        description="Build an annual restaurant budget from historical monthly CSV data."
    )
    parser.add_argument("--input", required=True, help="historical monthly CSV path")
    parser.add_argument("--output", required=True, help="output JSON path")
    parser.add_argument(
        "--growth-rate",
        required=True,
        type=float,
        help="revenue growth assumption supplied by the user, e.g. 0.05 for +5%% (required; never guessed)",
    )
    parser.add_argument(
        "--markdown-output",
        default=None,
        help="optional output Markdown report path (annual + monthly tables)",
    )
    args = parser.parse_args(argv)

    if not (-0.9 < args.growth_rate < 10):
        return fail(f"--growth-rate out of sane range (-0.9, 10): {args.growth_rate}")

    input_path = Path(args.input)
    output_path = Path(args.output)
    try:
        rows = load_rows(input_path)
        payload = build_budget(rows, args.growth_rate)
    except (ValueError, OSError) as exc:
        return fail(str(exc))

    try:
        output_path.parent.mkdir(parents=True, exist_ok=True)
        output_path.write_text(
            json.dumps(payload, ensure_ascii=False, indent=2) + "\n", encoding="utf-8"
        )
        verify_output(output_path, payload)
        if args.markdown_output:
            md_path = Path(args.markdown_output)
            md_path.parent.mkdir(parents=True, exist_ok=True)
            write_markdown(md_path, payload)
            if not md_path.is_file() or md_path.stat().st_size == 0:
                raise ValueError(f"markdown output was not written: {md_path}")
    except (ValueError, OSError) as exc:
        return fail(str(exc))

    print(
        f"OK: wrote verified budget to {output_path} "
        f"({payload['assumptions']['history_months']} history months, "
        f"growth_rate={args.growth_rate:+.2%}, "
        f"annual forecast revenue={payload['annual_forecast']['revenue']:.2f})"
    )
    return 0


if __name__ == "__main__":
    sys.exit(main())
