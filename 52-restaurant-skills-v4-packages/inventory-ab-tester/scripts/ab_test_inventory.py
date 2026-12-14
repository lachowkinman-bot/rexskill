#!/usr/bin/env python3
"""Compare restaurant inventory waste/loss rates between AB test groups.

Reads a CSV with one row per store-item-day and writes a JSON summary plus a
Markdown report. Standard library only. Paths come from CLI arguments; no
path is assumed.

Required CSV columns:
  date, store, item, group, beginning_qty, purchased_qty, used_qty,
  waste_qty, ending_qty, units_sold

Exit codes: 0 = success (outputs written and verified), 2 = bad input or
bad arguments, 1 = output/write failure.
"""

from __future__ import annotations

import argparse
import csv
import json
import math
import statistics
import sys
from collections import defaultdict
from datetime import date, datetime
from pathlib import Path

REQUIRED_COLUMNS = [
    "date", "store", "item", "group",
    "beginning_qty", "purchased_qty", "used_qty",
    "waste_qty", "ending_qty", "units_sold",
]
QUANTITY_COLUMNS = [
    "beginning_qty", "purchased_qty", "used_qty",
    "waste_qty", "ending_qty", "units_sold",
]


def fail(message: str, code: int = 2) -> int:
    print(json.dumps({"error": message}, ensure_ascii=False), file=sys.stderr)
    return code


# --- incomplete beta / Student t helpers (no scipy dependency) -------------

def _betacf(a: float, b: float, x: float) -> float:
    max_iter, eps, tiny = 200, 3e-14, 1e-300
    qab, qap, qam = a + b, a + 1.0, a - 1.0
    c = 1.0
    d = 1.0 - qab * x / qap
    if abs(d) < tiny:
        d = tiny
    d = 1.0 / d
    h = d
    for m in range(1, max_iter + 1):
        m2 = 2 * m
        aa = m * (b - m) * x / ((qam + m2) * (a + m2))
        d = 1.0 + aa * d
        if abs(d) < tiny:
            d = tiny
        c = 1.0 + aa / c
        if abs(c) < tiny:
            c = tiny
        d = 1.0 / d
        h *= d * c
        aa = -(a + m) * (qab + m) * x / ((a + m2) * (qap + m2))
        d = 1.0 + aa * d
        if abs(d) < tiny:
            d = tiny
        c = 1.0 + aa / c
        if abs(c) < tiny:
            c = tiny
        d = 1.0 / d
        delta = d * c
        h *= delta
        if abs(delta - 1.0) < eps:
            break
    return h


def regularized_beta(x: float, a: float, b: float) -> float:
    if x <= 0.0:
        return 0.0
    if x >= 1.0:
        return 1.0
    bt = math.exp(
        math.lgamma(a + b) - math.lgamma(a) - math.lgamma(b)
        + a * math.log(x) + b * math.log(1.0 - x)
    )
    if x < (a + 1.0) / (a + b + 2.0):
        return bt * _betacf(a, b, x) / a
    return 1.0 - bt * _betacf(b, a, 1.0 - x) / b


def t_cdf(t: float, df: float) -> float:
    if df <= 0:
        raise ValueError("df must be positive")
    x = df / (df + t * t)
    ib = regularized_beta(x, df / 2.0, 0.5)
    return 1.0 - 0.5 * ib if t >= 0 else 0.5 * ib


def t_quantile(prob: float, df: float) -> float:
    if not 0.0 < prob < 1.0:
        raise ValueError("prob must be in (0, 1)")
    lo, hi = -100.0, 100.0
    for _ in range(200):
        mid = (lo + hi) / 2.0
        if t_cdf(mid, df) < prob:
            lo = mid
        else:
            hi = mid
    return (lo + hi) / 2.0


def welch_test(a_values, b_values, alpha: float):
    """Welch two-sample test of group B minus group A."""
    na, nb = len(a_values), len(b_values)
    if na < 2 or nb < 2:
        return {
            "n_a": na, "n_b": nb, "mean_a": statistics.fmean(a_values) if na else None,
            "mean_b": statistics.fmean(b_values) if nb else None,
            "difference_b_minus_a": None, "se": None, "t": None, "df": None,
            "p_two_sided": None, "ci_low": None, "ci_high": None,
            "cohens_d": None, "note": "need >=2 observations per group for Welch test",
        }
    ma, mb = statistics.fmean(a_values), statistics.fmean(b_values)
    va = statistics.variance(a_values)  # sample variance (n-1)
    vb = statistics.variance(b_values)
    diff = mb - ma
    se = math.sqrt(va / na + vb / nb)
    result = {
        "n_a": na, "n_b": nb, "mean_a": ma, "mean_b": mb,
        "difference_b_minus_a": diff, "se": se,
    }
    if se == 0.0:
        result.update({"t": None, "df": None, "p_two_sided": None,
                       "ci_low": diff, "ci_high": diff, "cohens_d": None,
                       "note": "zero standard error (constant rates); no test computed"})
        return result
    t_stat = diff / se
    denom = (va / na) ** 2 / (na - 1) + (vb / nb) ** 2 / (nb - 1)
    df = (va / na + vb / nb) ** 2 / denom if denom else float(na + nb - 2)
    # Two-sided p via the incomplete beta directly (avoids 1-CDF cancellation
    # to 0.0 for large |t|).
    p_value = regularized_beta(df / (df + t_stat * t_stat), df / 2.0, 0.5)
    crit = t_quantile(1.0 - alpha / 2.0, df)
    pooled_sd = math.sqrt(((na - 1) * va + (nb - 1) * vb) / (na + nb - 2)) or None
    result.update({
        "t": t_stat, "df": df,
        "p_two_sided": min(1.0, max(0.0, p_value)),
        "ci_low": diff - crit * se, "ci_high": diff + crit * se,
        "cohens_d": diff / pooled_sd if pooled_sd else None,
    })
    return result


def round_or_none(value, digits=6):
    return None if value is None else round(value, digits)


def _rounded_test(result):
    out = {}
    for k, v in result.items():
        if not isinstance(v, float):
            out[k] = v
        elif k == "p_two_sided" and v not in (0.0, 1.0):
            out[k] = float(f"{v:.6g}")  # keep tiny p-values from rounding to 0.0
        else:
            out[k] = round(v, 6)
    return out


def group_stats(rows, alpha):
    total_available = sum(r["available"] for r in rows)
    total_waste = sum(r["waste_qty"] for r in rows)
    total_sold = sum(r["units_sold"] for r in rows)
    return {
        "records": len(rows),
        "days": len({r["date"] for r in rows}),
        "stores": sorted({r["store"] for r in rows}),
        "items": sorted({r["item"] for r in rows}),
        "total_available_qty": round(total_available, 3),
        "total_waste_qty": round(total_waste, 3),
        "pooled_waste_rate": round_or_none(
            total_waste / total_available if total_available > 0 else None),
        "waste_per_unit_sold": round_or_none(
            total_waste / total_sold if total_sold > 0 else None),
        "mean_record_waste_rate": round_or_none(
            statistics.fmean([r["rate"] for r in rows]) if rows else None),
    }


def load_rows(path: Path):
    """Return (rows, excluded_zero_available, error_message)."""
    if not path.is_file():
        return None, 0, f"input file not found: {path.name}"
    try:
        text = path.read_text(encoding="utf-8-sig")
    except OSError as exc:
        return None, 0, f"cannot read input file: {exc}"
    reader = csv.DictReader(text.splitlines())
    if reader.fieldnames is None:
        return None, 0, "input CSV has no header row"
    missing = [c for c in REQUIRED_COLUMNS if c not in reader.fieldnames]
    if missing:
        return None, 0, f"missing required column(s): {', '.join(missing)}"
    rows, excluded, errors = [], 0, []
    for line_no, raw in enumerate(reader, start=2):
        try:
            group = str(raw["group"] or "").strip().upper()
            if group not in ("A", "B"):
                raise ValueError(f"group must be A or B, got {raw['group']!r}")
            day = datetime.strptime(str(raw["date"]).strip(), "%Y-%m-%d").date()
            qty = {}
            for col in QUANTITY_COLUMNS:
                val = float(str(raw[col]).strip())
                if not math.isfinite(val):
                    raise ValueError(f"{col} is not finite")
                if val < 0:
                    raise ValueError(f"{col} must be >= 0, got {val}")
                qty[col] = val
            store = str(raw["store"] or "").strip()
            item = str(raw["item"] or "").strip()
            if not store or not item:
                raise ValueError("store and item must be non-empty")
        except (ValueError, TypeError) as exc:
            errors.append(f"line {line_no}: {exc}")
            continue
        available = qty["beginning_qty"] + qty["purchased_qty"]
        if available <= 0:
            excluded += 1
            continue
        rows.append({
            "date": day.isoformat(), "weekday": day.weekday(),
            "store": store, "item": item, "group": group,
            **qty, "available": available,
            "discrepancy": round(available - qty["used_qty"] - qty["waste_qty"] - qty["ending_qty"], 6),
            "rate": qty["waste_qty"] / available,
        })
    if errors:
        return None, excluded, "invalid input row(s): " + "; ".join(errors[:10])
    if not rows:
        return None, excluded, "no usable rows (all rows excluded or file empty)"
    return rows, excluded, None


def main(argv=None) -> int:
    parser = argparse.ArgumentParser(
        description="Compare inventory waste rates between AB groups in a CSV.")
    parser.add_argument("--input", required=True, help="input CSV path")
    parser.add_argument("--output-dir", required=True, help="directory for JSON + Markdown outputs")
    parser.add_argument("--min-days-per-group", type=int, default=7,
                        help="warn if a group has fewer distinct dates (default 7)")
    parser.add_argument("--qty-tolerance", type=float, default=1.0,
                        help="abs discrepancy above this flags a row (default 1.0)")
    parser.add_argument("--alpha", type=float, default=0.05, choices=(0.01, 0.05, 0.10),
                        help="significance level for CI/p-value (default 0.05)")
    args = parser.parse_args(argv)
    if args.min_days_per_group < 1:
        return fail("--min-days-per-group must be >= 1")
    if args.qty_tolerance < 0:
        return fail("--qty-tolerance must be >= 0")

    input_path = Path(args.input)
    rows, excluded, error = load_rows(input_path)
    if error:
        return fail(error)
    groups = {g: [r for r in rows if r["group"] == g] for g in ("A", "B")}
    if not groups["A"] or not groups["B"]:
        return fail("both groups A and B must be present")

    warnings = []
    for g, grows in groups.items():
        days = len({r["date"] for r in grows})
        if days < args.min_days_per_group:
            warnings.append(f"group {g} has only {days} distinct day(s) (< {args.min_days_per_group}); "
                            "weekday/weekend balance is not guaranteed")
    dates_a = {r["date"] for r in groups["A"]}
    dates_b = {r["date"] for r in groups["B"]}
    if dates_a & dates_b:
        warnings.append("A and B share calendar dates; verify the assignment unit "
                        "(store/item) so practices did not contaminate each other")
    for g, other in (("A", "B"), ("B", "A")):
        only = sorted({r["store"] for r in groups[g]} - {r["store"] for r in groups[other]})
        if only:
            warnings.append(f"store(s) present only in group {g}: {', '.join(only)} (store mix differs)")
        only_items = sorted({r["item"] for r in groups[g]} - {r["item"] for r in groups[other]})
        if only_items:
            warnings.append(f"item(s) present only in group {g}: {', '.join(only_items)} (item mix differs)")

    flagged = [r for r in rows if abs(r["discrepancy"]) > args.qty_tolerance]

    # Day-level rates: aggregate by date within group (primary, less pseudoreplication).
    day_rates = {}
    for g in ("A", "B"):
        by_day = defaultdict(lambda: [0.0, 0.0])
        for r in groups[g]:
            by_day[r["date"]][0] += r["waste_qty"]
            by_day[r["date"]][1] += r["available"]
        day_rates[g] = [w / a for w, a in sorted(by_day.values()) if a > 0]

    stats = {g: group_stats(groups[g], args.alpha) for g in ("A", "B")}
    pooled_a, pooled_b = stats["A"]["pooled_waste_rate"], stats["B"]["pooled_waste_rate"]
    summary = {
        "input_file": input_path.name,
        "records_used": len(rows),
        "records_excluded_zero_available": excluded,
        "groups": stats,
        "pooled_rate_difference_b_minus_a": round_or_none(
            (pooled_b - pooled_a) if pooled_a is not None and pooled_b is not None else None),
        "pooled_relative_change_b_vs_a": round_or_none(
            (pooled_b - pooled_a) / pooled_a if pooled_a else None),
        "day_level_welch_b_minus_a": _rounded_test(welch_test(day_rates["A"], day_rates["B"], args.alpha)),
        "record_level_welch_b_minus_a": _rounded_test(welch_test(
            [r["rate"] for r in groups["A"]],
            [r["rate"] for r in groups["B"]], args.alpha)),
        "inventory_identity_check": {
            "qty_tolerance": args.qty_tolerance,
            "flagged_rows": len(flagged),
            "max_abs_discrepancy": round_or_none(max((abs(r["discrepancy"]) for r in rows), default=0.0), 3),
            "note": "discrepancy = beginning + purchased - used - waste - ending; "
                    "large values mean unexplained shrinkage or recording error in the source data",
        },
        "warnings": warnings,
    }

    out_dir = Path(args.output_dir)
    try:
        out_dir.mkdir(parents=True, exist_ok=True)
        json_path = out_dir / "ab_test_summary.json"
        md_path = out_dir / "ab_test_report.md"
        json_path.write_text(json.dumps(summary, ensure_ascii=False, indent=2), encoding="utf-8")
        day_test = summary["day_level_welch_b_minus_a"]
        md_lines = [
            "# Inventory AB test report", "",
            f"- Input: `{input_path.name}` ({len(rows)} records, {excluded} excluded with zero available qty)",
            f"- Discrepancy flagged rows (|discrepancy| > {args.qty_tolerance:g}): {len(flagged)}",
            "", "## Pooled waste rate (total waste / total available)", "",
            f"- A: {pooled_a:.4f} ({stats['A']['total_waste_qty']:.1f} / {stats['A']['total_available_qty']:.1f})" if pooled_a is not None else "- A: n/a",
            f"- B: {pooled_b:.4f} ({stats['B']['total_waste_qty']:.1f} / {stats['B']['total_available_qty']:.1f})" if pooled_b is not None else "- B: n/a",
            f"- Difference B-A: {summary['pooled_rate_difference_b_minus_a']}",
            f"- Relative change B vs A: {summary['pooled_relative_change_b_vs_a']}",
            "", "## Day-level Welch test (daily pooled rates)", "",
            f"- n days A={day_test['n_a']}, B={day_test['n_b']}; diff={day_test['difference_b_minus_a']}",
            f"- p (two-sided)={day_test['p_two_sided']}; 95% CI=[{day_test['ci_low']}, {day_test['ci_high']}]"
            if day_test["p_two_sided"] is not None else "- not computed (see JSON note)",
            "", "## Warnings", "",
        ]
        md_lines += [f"- {w}" for w in warnings] or ["- none"]
        md_lines += [
            "", "> Caution: a significant p-value alone does not prove causation. "
            "Check warnings, weekday balance, mid-test changes, contamination, "
            "guardrail metrics (stockouts, complaints), and whether the effect is "
            "operationally meaningful before scaling B.", "",
        ]
        md_path.write_text("\n".join(md_lines), encoding="utf-8")
        # Output validation: files exist, JSON reloads with required keys.
        if not (json_path.is_file() and json_path.stat().st_size > 0
                and md_path.is_file() and md_path.stat().st_size > 0):
            return fail("output file missing or empty after write", code=1)
        reloaded = json.loads(json_path.read_text(encoding="utf-8"))
        for key in ("groups", "day_level_welch_b_minus_a", "inventory_identity_check", "warnings"):
            if key not in reloaded:
                return fail(f"output JSON missing key: {key}", code=1)
    except (OSError, ValueError) as exc:
        return fail(f"failed to write/verify outputs: {exc}", code=1)

    print(json.dumps({"status": "ok", "json": str(json_path), "markdown": str(md_path),
                      "pooled_rate_a": pooled_a, "pooled_rate_b": pooled_b,
                      "warnings": warnings}, ensure_ascii=False))
    return 0


if __name__ == "__main__":
    sys.exit(main())
