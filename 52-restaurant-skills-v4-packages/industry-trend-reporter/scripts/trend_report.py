#!/usr/bin/env python3
"""Deterministic restaurant trend summary (standard library only).

Reads a CSV/JSON (or XLSX when openpyxl is installed) time series, checks
completeness and required columns, computes per-metric change statistics,
and writes a JSON summary plus a Markdown report. External industry data
is never invented by this script; it only summarises the rows supplied.

Exit codes:
  0  success and the data passed the completeness check
  1  data-quality failure (completeness below --min-completeness)
  2  usage / IO / parse error (missing file, bad column, non-numeric metric,
     fewer than 2 rows, or XLSX requested without openpyxl)

Examples:
    python scripts/trend_report.py --input evals/fixtures/sample_trend.csv \
        --output-dir out --metrics revenue,orders
"""
from __future__ import annotations

import argparse
import csv
import json
import math
import sys
from pathlib import Path


def fail(message: str) -> int:
    print(f"error: {message}", file=sys.stderr)
    return 2


def load_rows(path: Path) -> list[dict]:
    suffix = path.suffix.lower()
    if suffix == ".csv":
        with path.open(newline="", encoding="utf-8-sig") as fh:
            reader = csv.DictReader(fh)
            if not reader.fieldnames:
                raise ValueError("CSV has no header row")
            return [dict(row) for row in reader]
    if suffix == ".json":
        data = json.loads(path.read_text(encoding="utf-8"))
        if isinstance(data, dict):
            data = data.get("data")
        if not isinstance(data, list) or not all(isinstance(r, dict) for r in data):
            raise ValueError("JSON input must be a list of objects (or {'data': [...]})")
        return data
    if suffix in (".xlsx", ".xlsm"):
        try:
            import openpyxl  # optional dependency, only for XLSX input
        except ImportError as exc:
            raise ValueError(
                "XLSX input requires the openpyxl package; install it or convert the input to CSV/JSON"
            ) from exc
        wb = openpyxl.load_workbook(path, read_only=True, data_only=True)
        try:
            ws = wb.active
            rows = list(ws.iter_rows(values_only=True))
        finally:
            wb.close()
        if not rows:
            raise ValueError("XLSX workbook is empty")
        header = [str(h) for h in rows[0]]
        return [dict(zip(header, row)) for row in rows[1:] if any(v is not None for v in row)]
    raise ValueError(f"unsupported input format: {suffix or '(none)'} (use .csv, .json or .xlsx)")


def to_float(value, column: str) -> float:
    if value is None or (isinstance(value, str) and value.strip() == ""):
        raise ValueError(f"missing numeric value in column '{column}'")
    try:
        return float(value)
    except (TypeError, ValueError) as exc:
        raise ValueError(f"non-numeric value {value!r} in column '{column}'") from exc


def quantile(sorted_vals: list[float], q: float) -> float:
    if not sorted_vals:
        return math.nan
    pos = q * (len(sorted_vals) - 1)
    lo, hi = math.floor(pos), math.ceil(pos)
    if lo == hi:
        return sorted_vals[int(pos)]
    return sorted_vals[lo] + (sorted_vals[hi] - sorted_vals[lo]) * (pos - lo)


def metric_stats(values: list[float]) -> dict:
    n = len(values)
    first, last = values[0], values[-1]
    change_pct = (last - first) / first * 100 if first != 0 else None
    latest_mom_pct = (last - values[-2]) / values[-2] * 100 if n >= 2 and values[-2] != 0 else None
    # Least-squares slope per observation step (no forecasting claim).
    xs = list(range(n))
    x_mean = sum(xs) / n
    y_mean = sum(values) / n
    denom = sum((x - x_mean) ** 2 for x in xs)
    slope = sum((x - x_mean) * (y - y_mean) for x, y in zip(xs, values)) / denom if denom else 0.0
    sorted_vals = sorted(values)
    q1, q3 = quantile(sorted_vals, 0.25), quantile(sorted_vals, 0.75)
    iqr = q3 - q1
    anomalies = sum(1 for v in values if v < q1 - 1.5 * iqr or v > q3 + 1.5 * iqr) if iqr else 0
    cagr = (last / first) ** (1 / (n - 1)) - 1 if n >= 2 and first > 0 and last > 0 else None
    if change_pct is None or n < 3:
        direction = "insufficient-data"
    elif change_pct >= 5:
        direction = "up"
    elif change_pct <= -5:
        direction = "down"
    else:
        direction = "flat"
    return {
        "points": n,
        "first": first,
        "last": last,
        "change_abs": round(last - first, 4),
        "change_pct_vs_first": round(change_pct, 2) if change_pct is not None else None,
        "latest_period_change_pct": round(latest_mom_pct, 2) if latest_mom_pct is not None else None,
        "mean": round(y_mean, 4),
        "min": min(values),
        "max": max(values),
        "slope_per_step": round(slope, 4),
        "per_step_growth_rate": round(cagr, 4) if cagr is not None else None,
        "iqr_anomaly_count": anomalies,
        "direction": direction,
        "note": (
            "fewer than 3 comparable points: describe only, do not claim a trend"
            if n < 3
            else "direction is a heuristic on first-to-last change, not a significance test"
        ),
    }


def main(argv=None) -> int:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--input", required=True, help="input .csv/.json/.xlsx file (ask the user if missing; never guess a path)")
    parser.add_argument("--output-dir", required=True, help="directory for trend_summary.json and trend_report.md")
    parser.add_argument("--period-column", default="period", help="column holding the period label (default: period)")
    parser.add_argument("--metrics", default="", help="comma-separated numeric metric columns; default: all columns except the period column that parse as numbers")
    parser.add_argument("--required-columns", default="", help="comma-separated columns that must be present")
    parser.add_argument("--min-completeness", type=float, default=95.0, help="minimum overall completeness percent (default: 95)")
    args = parser.parse_args(argv)

    in_path = Path(args.input)
    if not in_path.is_file():
        return fail(f"input file not found: {args.input}")
    try:
        rows = load_rows(in_path)
    except (OSError, ValueError, json.JSONDecodeError) as exc:
        return fail(str(exc))
    if len(rows) < 2:
        return fail(f"need at least 2 data rows to describe change, got {len(rows)}")

    columns = list(rows[0].keys())
    required = [c.strip() for c in args.required_columns.split(",") if c.strip()]
    missing_cols = [c for c in required if c not in columns]
    if missing_cols:
        return fail(f"missing required column(s): {', '.join(missing_cols)}")
    if args.period_column not in columns:
        return fail(f"period column '{args.period_column}' not found; columns are: {', '.join(columns)}")

    if args.metrics.strip():
        metrics = [m.strip() for m in args.metrics.split(",") if m.strip()]
        bad = [m for m in metrics if m not in columns]
        if bad:
            return fail(f"metric column(s) not found: {', '.join(bad)}")
    else:
        metrics = []
        for col in columns:
            if col == args.period_column:
                continue
            try:
                for row in rows:
                    to_float(row.get(col), col)
                metrics.append(col)
            except ValueError:
                continue
    if not metrics:
        return fail("no numeric metric columns found; pass --metrics explicitly")

    # Completeness over all supplied columns.
    total_cells = len(rows) * len(columns)
    missing_cells = sum(
        1 for row in rows for col in columns
        if row.get(col) is None or (isinstance(row.get(col), str) and row.get(col).strip() == "")
    )
    completeness = round((1 - missing_cells / total_cells) * 100, 2) if total_cells else 0.0

    try:
        results = {}
        periods = []
        for row in rows:
            periods.append(str(row.get(args.period_column)))
            for metric in metrics:
                results.setdefault(metric, []).append(to_float(row.get(metric), metric))
    except ValueError as exc:
        return fail(str(exc))

    passed = completeness >= args.min_completeness
    summary = {
        "input_file": in_path.name,
        "rows": len(rows),
        "columns": columns,
        "period_column": args.period_column,
        "periods": periods,
        "completeness_pct": completeness,
        "min_completeness_pct": args.min_completeness,
        "passed": passed,
        "metrics": {name: metric_stats(vals) for name, vals in results.items()},
    }

    out_dir = Path(args.output_dir)
    try:
        out_dir.mkdir(parents=True, exist_ok=True)
    except OSError as exc:
        return fail(f"cannot create output directory: {exc}")

    json_path = out_dir / "trend_summary.json"
    md_path = out_dir / "trend_report.md"
    try:
        json_path.write_text(json.dumps(summary, ensure_ascii=False, indent=2), encoding="utf-8")
        lines = [
            "# Restaurant trend summary (generated from supplied data only)",
            "",
            f"- Input file: `{in_path.name}` ({len(rows)} rows, periods {periods[0]} to {periods[-1]})",
            f"- Completeness: {completeness}% (required >= {args.min_completeness}%) -> {'PASS' if passed else 'FAIL'}",
            "- External industry claims are not generated here; add sourced sources in the report narrative.",
            "",
            "| metric | points | first | last | change % vs first | latest period % | slope/step | direction | anomalies |",
            "|---|---|---|---|---|---|---|---|---|",
        ]
        for name, st in summary["metrics"].items():
            lines.append(
                f"| {name} | {st['points']} | {st['first']} | {st['last']} "
                f"| {st['change_pct_vs_first']} | {st['latest_period_change_pct']} "
                f"| {st['slope_per_step']} | {st['direction']} | {st['iqr_anomaly_count']} |"
            )
        lines += [
            "",
            "Notes:",
            "- Direction heuristic: up/down only when first-to-last change is at least 5% with >= 3 comparable points; otherwise flat/insufficient-data.",
            "- IQR anomalies are flagged, not deleted; investigate before interpreting.",
            "- Year-on-year needs a same-period-last-year point; do not relabel period change as YoY.",
            "",
        ]
        md_path.write_text("\n".join(lines), encoding="utf-8")
    except OSError as exc:
        return fail(f"cannot write output: {exc}")

    # Output validation: both files must exist and be non-empty.
    for produced in (json_path, md_path):
        if not produced.is_file() or produced.stat().st_size == 0:
            return fail(f"output validation failed: {produced} missing or empty")

    print(f"wrote {json_path} and {md_path} (completeness {completeness}%, passed={passed})")
    return 0 if passed else 1


if __name__ == "__main__":
    sys.exit(main())
