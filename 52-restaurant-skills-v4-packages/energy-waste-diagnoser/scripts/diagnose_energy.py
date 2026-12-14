#!/usr/bin/env python3
"""Diagnose restaurant energy waste from daily/hourly meter data.

Reads a CSV or JSON file with a date field and at least one energy carrier
(electricity in kWh, gas in m3, water in tonnes), aggregates rows to calendar
days, flags IQR outlier days, computes within-store normalized ratios
(per revenue / per cover), idle-period electricity share, and a
last-7-days vs previous-7-days comparison when enough days are present.

Exit codes:
  0  success; the JSON report was written and re-read for verification
  2  input, validation, or output error (message on stderr, no success claim)

Only the Python standard library is used, so the script runs anywhere.
Carrier units are never summed together unless the user supplies an explicit
gas conversion factor (--gas-kwh-per-m3).
"""

from __future__ import annotations

import argparse
import csv
import json
import sys
from datetime import date, datetime
from pathlib import Path
from statistics import median

# Column aliases, matched case-insensitively after stripping whitespace.
DATE_ALIASES = ("date", "日期", "时间", "datetime", "day", "营业日期")
CARRIER_ALIASES = {
    "electricity_kwh": ("electricity_kwh", "用电量", "电量", "用电", "electricity", "kwh"),
    "gas_m3": ("gas_m3", "燃气量", "天然气量", "用气量", "gas"),
    "water_t": ("water_t", "用水量", "水量", "water"),
}
REVENUE_ALIASES = ("revenue", "营业额", "营业收入")
COVERS_ALIASES = ("covers", "就餐人数", "客流", "订单数", "orders")
IDLE_ALIASES = ("idle_electricity_kwh", "非营业时段用电", "空闲用电", "idle_electricity")
STORE_ALIASES = ("store", "门店")

CARRIER_LABELS = {
    "electricity_kwh": "用电量 (kWh)",
    "gas_m3": "燃气量 (m3)",
    "water_t": "用水量 (吨)",
}


class InputError(Exception):
    """User-fixable input or output problem; maps to exit code 2."""


def find_column(fieldnames, aliases):
    lookup = {str(name).strip().lower(): name for name in fieldnames if name is not None}
    for alias in aliases:
        if alias.lower() in lookup:
            return lookup[alias.lower()]
    return None


def parse_day(value):
    """Return a date for common date/datetime strings, else None."""
    text = str(value).strip()
    if not text:
        return None
    try:
        return datetime.fromisoformat(text).date()
    except ValueError:
        pass
    for fmt in ("%Y-%m-%d", "%Y/%m/%d", "%Y-%m-%d %H:%M:%S", "%Y/%m/%d %H:%M"):
        try:
            return datetime.strptime(text[:19], fmt).date()
        except ValueError:
            continue
    return None


def parse_number(value):
    """Return float(value) or None for blank/non-numeric cells."""
    text = str(value).strip().replace(",", "")
    if not text:
        return None
    try:
        return float(text)
    except ValueError:
        return None


def load_rows(path: Path):
    """Load CSV/JSON rows; raise InputError with an actionable message."""
    if not path.is_file():
        raise InputError(f"input file not found: {path.name} (pass a CSV or JSON file via --input)")
    suffix = path.suffix.lower()
    try:
        text = path.read_text(encoding="utf-8-sig")
    except OSError as exc:
        raise InputError(f"cannot read input file {path.name}: {exc}") from exc
    if suffix == ".csv":
        lines = [line for line in text.splitlines() if line.strip()]
        if not lines:
            raise InputError("input CSV is empty")
        reader = csv.DictReader(lines)
        if not reader.fieldnames:
            raise InputError("input CSV has no header row")
        return list(reader), list(reader.fieldnames)
    if suffix == ".json":
        try:
            data = json.loads(text)
        except json.JSONDecodeError as exc:
            raise InputError(f"input JSON is invalid: {exc}") from exc
        if not isinstance(data, list) or not data or not all(isinstance(r, dict) for r in data):
            raise InputError("input JSON must be a non-empty list of objects (one object per row)")
        return data, list(data[0].keys())
    raise InputError(
        f"unsupported input format '{suffix or '(none)'}' for {path.name}: "
        "convert the spreadsheet to CSV (or JSON) and retry"
    )


def quantile(sorted_values, q):
    """Linear-interpolation quantile of a non-empty sorted list."""
    if not sorted_values:
        return None
    pos = (len(sorted_values) - 1) * q
    lo = int(pos)
    hi = min(lo + 1, len(sorted_values) - 1)
    frac = pos - lo
    return sorted_values[lo] * (1 - frac) + sorted_values[hi] * frac


def iqr_outliers(day_values):
    """Return (lower, upper, outlier_days) using the 1.5*IQR rule."""
    values = sorted(day_values.values())
    if len(values) < 4:
        return None, None, []
    q1, q3 = quantile(values, 0.25), quantile(values, 0.75)
    iqr = q3 - q1
    lower, upper = q1 - 1.5 * iqr, q3 + 1.5 * iqr
    days = [d for d, v in sorted(day_values.items()) if v < lower or v > upper]
    return round(lower, 4), round(upper, 4), days


def ratio_summary(day_values, denominator):
    """Per-day carrier/denominator ratios with IQR outlier days."""
    ratios = {
        d: v / denominator[d]
        for d, v in day_values.items()
        if d in denominator and denominator[d] > 0
    }
    if not ratios:
        return None
    _, _, outlier_days = iqr_outliers(ratios)
    return {
        "days_with_ratio": len(ratios),
        "median": round(median(ratios.values()), 6),
        "outlier_days": outlier_days,
    }


def diagnose(args):
    path = Path(args.input)
    rows, fieldnames = load_rows(path)

    date_col = find_column(fieldnames, DATE_ALIASES)
    if date_col is None:
        raise InputError(
            "missing required date field (expected one of: " + ", ".join(DATE_ALIASES) + "); "
            "ask the user for a file with a date column instead of guessing dates"
        )
    carrier_cols = {}
    for carrier, aliases in CARRIER_ALIASES.items():
        col = find_column(fieldnames, aliases)
        if col is not None:
            carrier_cols[carrier] = col
    if not carrier_cols:
        raise InputError(
            "missing energy carrier field: provide at least one of electricity (kWh), "
            "gas (m3), or water (tonnes); do not substitute a money amount for consumption"
        )
    revenue_col = find_column(fieldnames, REVENUE_ALIASES)
    covers_col = find_column(fieldnames, COVERS_ALIASES)
    idle_col = find_column(fieldnames, IDLE_ALIASES)

    daily = {}  # date -> {carrier: total, ...}
    revenue, covers, idle = {}, {}, {}
    bad_date_rows = 0
    negative_values = []
    for row in rows:
        day = parse_day(row.get(date_col, ""))
        if day is None:
            bad_date_rows += 1
            continue
        bucket = daily.setdefault(day, {})
        for carrier, col in carrier_cols.items():
            value = parse_number(row.get(col, ""))
            if value is None:
                continue
            if value < 0:
                negative_values.append({"date": day.isoformat(), "field": carrier, "value": value})
                continue
            bucket[carrier] = bucket.get(carrier, 0.0) + value
        for target, col in ((revenue, revenue_col), (covers, covers_col), (idle, idle_col)):
            if col is None:
                continue
            value = parse_number(row.get(col, ""))
            if value is not None and value >= 0:
                target[day] = target.get(day, 0.0) + value

    days = sorted(daily)
    if len(days) < args.min_days:
        raise InputError(
            f"insufficient data: {len(days)} distinct day(s) found, need at least "
            f"{args.min_days}; ask the user for a longer period (at least one full week) "
            "instead of drawing conclusions from a few days"
        )

    warnings = []
    if bad_date_rows:
        warnings.append(f"{bad_date_rows} row(s) skipped because the date could not be parsed")
    if negative_values:
        warnings.append(f"{len(negative_values)} negative value(s) excluded; check meter/sign errors")
    if revenue_col is None and covers_col is None:
        warnings.append("no revenue/covers field: only absolute use is reported, no normalization")

    carriers = {}
    findings = []
    check_hints = {
        "electricity_kwh": "核查当日设备启停、保温待机、空调与照明排班记录",
        "gas_m3": "核查当日灶具使用时长、热水与供暖记录，排除燃气泄漏",
        "water_t": "核查当日用水点、清洗与解冻作业，排除跑冒滴漏",
    }
    for carrier in sorted(carrier_cols):
        day_values = {d.isoformat(): round(daily[d][carrier], 4) for d in days if carrier in daily[d]}
        values = sorted(day_values.values())
        lower, upper, outlier_days = iqr_outliers(day_values)
        total = round(sum(values), 4)
        entry = {
            "label": CARRIER_LABELS[carrier],
            "total": total,
            "days_reported": len(day_values),
            "daily_mean": round(total / len(day_values), 4) if day_values else None,
            "iqr_lower": lower,
            "iqr_upper": upper,
            "outlier_days": outlier_days,
        }
        normalized = {}
        if carrier == "electricity_kwh":
            ratio_revenue = ratio_summary(day_values, {d.isoformat(): v for d, v in revenue.items()})
            ratio_covers = ratio_summary(day_values, {d.isoformat(): v for d, v in covers.items()})
            if ratio_revenue:
                normalized["per_revenue"] = ratio_revenue
            if ratio_covers:
                normalized["per_cover"] = ratio_covers
        entry["normalized"] = normalized
        if carrier == "gas_m3" and args.gas_kwh_per_m3:
            entry["converted_kwh_at_user_factor"] = round(total * args.gas_kwh_per_m3, 4)
            entry["gas_kwh_per_m3_factor_source"] = "user-supplied --gas-kwh-per-m3"
        carriers[carrier] = entry
        if outlier_days:
            findings.append(
                f"{CARRIER_LABELS[carrier]} 异常日 {', '.join(outlier_days)}: {check_hints[carrier]}"
            )

    idle_report = None
    if idle_col is not None and "electricity_kwh" in carriers:
        total_idle = round(sum(idle.values()), 4)
        total_elec = carriers["electricity_kwh"]["total"]
        share = round(total_idle / total_elec, 4) if total_elec > 0 else None
        idle_report = {
            "idle_electricity_kwh": total_idle,
            "share_of_electricity": share,
        }
        if share is not None and share > args.idle_threshold:
            findings.append(
                f"非营业时段用电占比 {share:.1%} 高于启发式阈值 {args.idle_threshold:.0%}: "
                "核查收市后未关设备、保温与待机负荷（阈值为启发式规则，非行业基准）"
            )

    comparison = None
    if len(days) >= 2 * 7:
        comparison = {}
        last7, prev7 = days[-7:], days[-14:-7]
        for carrier in sorted(carrier_cols):
            def per_day(window):
                vals = [daily[d][carrier] for d in window if carrier in daily[d]]
                return sum(vals) / len(vals) if vals else None

            last_mean, prev_mean = per_day(last7), per_day(prev7)
            if last_mean is not None and prev_mean:
                change = (last_mean - prev_mean) / prev_mean
                comparison[carrier] = {
                    "previous_7d_daily_mean": round(prev_mean, 4),
                    "last_7d_daily_mean": round(last_mean, 4),
                    "change_ratio": round(change, 4),
                }
                if change > args.change_threshold:
                    findings.append(
                        f"{CARRIER_LABELS[carrier]} 最近7天日均较前7天上升 {change:.1%}: "
                        "先排除营业额/客流同步上升，再按异常日逐日复核"
                    )
        if not comparison:
            comparison = None

    report = {
        "status": "ok",
        "input_file": path.name,
        "input_rows": len(rows),
        "distinct_days": len(days),
        "date_range": {"start": days[0].isoformat(), "end": days[-1].isoformat()},
        "carriers": carriers,
        "idle_electricity": idle_report,
        "last7_vs_previous7": comparison,
        "findings": findings,
        "warnings": warnings,
        "negative_values_excluded": negative_values[:50],
        "rules": {
            "outlier_method": "IQR 1.5x on daily totals (within-store, not an industry benchmark)",
            "idle_share_threshold": args.idle_threshold,
            "change_threshold": args.change_threshold,
            "min_days": args.min_days,
            "note": "阈值均为可调启发式规则；燃气与电量未经用户换算系数不合并求和",
        },
    }
    return report


def main(argv=None):
    parser = argparse.ArgumentParser(
        description="Diagnose restaurant energy waste from CSV/JSON meter data."
    )
    parser.add_argument("--input", required=True, help="input CSV or JSON path")
    parser.add_argument("--output", required=True, help="output JSON report path")
    parser.add_argument("--min-days", type=int, default=7,
                        help="minimum distinct days required (default: 7)")
    parser.add_argument("--idle-threshold", type=float, default=0.15,
                        help="heuristic idle-electricity share threshold (default: 0.15)")
    parser.add_argument("--change-threshold", type=float, default=0.10,
                        help="heuristic last-7d vs previous-7d change threshold (default: 0.10)")
    parser.add_argument("--gas-kwh-per-m3", type=float, default=None,
                        help="optional user-supplied gas conversion factor (kWh per m3)")
    args = parser.parse_args(argv)
    if args.min_days < 1:
        parser.error("--min-days must be >= 1")

    try:
        report = diagnose(args)
    except InputError as exc:
        print(f"error: {exc}", file=sys.stderr)
        return 2

    output_path = Path(args.output)
    try:
        output_path.parent.mkdir(parents=True, exist_ok=True)
        output_path.write_text(json.dumps(report, ensure_ascii=False, indent=2) + "\n",
                               encoding="utf-8")
    except OSError as exc:
        print(f"error: cannot write output {output_path.name}: {exc}", file=sys.stderr)
        return 2

    # Output validation: the written file must re-read as the expected report.
    try:
        check = json.loads(output_path.read_text(encoding="utf-8"))
        assert check["status"] == "ok" and check["carriers"], "unexpected report shape"
        assert output_path.stat().st_size > 0
    except (OSError, ValueError, KeyError, AssertionError) as exc:
        print(f"error: output validation failed for {output_path.name}: {exc}", file=sys.stderr)
        return 2

    print(f"ok: {report['distinct_days']} day(s), {len(report['findings'])} finding(s) "
          f"-> {output_path.name}")
    for warning in report["warnings"]:
        print(f"warning: {warning}", file=sys.stderr)
    return 0


if __name__ == "__main__":
    sys.exit(main())
