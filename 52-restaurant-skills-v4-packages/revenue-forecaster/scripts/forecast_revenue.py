#!/usr/bin/env python3
"""Forecast daily restaurant revenue from weather, holidays and weekday.

Deterministic, standard-library-only helper for the revenue-forecaster skill.

Model (multiplicative decomposition, see references/formulas.md):
    prediction = trend_level(date) * weekday_factor * weather_factor * holiday_factor

Weekday/weather factors and the holiday ratio are shrunk toward 1.0
(k=3 pseudo-observations) so a category seen once or twice cannot dominate.
Accuracy is reported as a 7-day holdout MAPE when at least 14 history rows
are available; otherwise holdout is null with a stated reason.

Exit codes: 0 = success, 2 = invalid input / validation failure.
"""
from __future__ import annotations

import argparse
import csv
import json
import math
import sys
from datetime import date, timedelta
from pathlib import Path

WEEKDAY_LABELS = ["周一", "周二", "周三", "周四", "周五", "周六", "周日"]
SHRINKAGE_K = 3.0
HOLDOUT_DAYS = 7
MIN_HISTORY_ROWS = 7

DATE_ALIASES = {"date", "日期"}
REVENUE_ALIASES = {"revenue", "sales", "营业额", "收入", "营收"}
WEATHER_ALIASES = {"weather", "天气"}
HOLIDAY_ALIASES = {"is_holiday", "holiday", "是否节假日", "节假日"}

WEATHER_NORMALIZE = {
    "晴天": "晴",
    "晴": "晴",
    "多云": "多云",
    "阴天": "多云",
    "阴": "多云",
    "小雨": "雨",
    "大雨": "雨",
    "暴雨": "雨",
    "雷阵雨": "雨",
    "雨": "雨",
    "高温": "高温",
    "闷热": "高温",
}

TRUE_VALUES = {"1", "true", "yes", "y", "是", "节假日"}
FALSE_VALUES = {"0", "false", "no", "n", "否", ""}


class ForecastError(ValueError):
    """Input or validation problem reported to the user with exit code 2."""


def parse_args(argv=None):
    parser = argparse.ArgumentParser(
        description="Forecast daily revenue from history with weather/holiday/weekday factors."
    )
    parser.add_argument("--input", required=True, help="History CSV path (date,revenue,weather,is_holiday).")
    parser.add_argument(
        "--future-csv",
        default=None,
        help="Optional future-context CSV (date,weather,is_holiday). Takes precedence over --horizon.",
    )
    parser.add_argument("--horizon", type=int, default=7, help="Days to forecast when no --future-csv (1-31, default 7).")
    parser.add_argument("--output", default=None, help="Optional JSON output path; defaults to stdout.")
    return parser.parse_args(argv)


def require_columns(fieldnames, aliases, label, path):
    """Return the actual header matching any alias, or raise."""
    if not fieldnames:
        raise ForecastError(f"{path}: empty header row")
    lower_map = {name.strip().lower(): name for name in fieldnames if name}
    for alias in aliases:
        if alias.lower() in lower_map:
            return lower_map[alias.lower()]
    expected = "/".join(sorted(aliases))
    raise ForecastError(f"{path}: missing required column '{label}' (expected one of: {expected})")


def read_csv_rows(path_str):
    path = Path(path_str)
    if not path.is_file():
        raise ForecastError(f"input file not found: {path_str}")
    try:
        with path.open(encoding="utf-8-sig", newline="") as handle:
            reader = csv.DictReader(handle)
            rows = [row for row in reader if any((v or "").strip() for v in row.values() if v is not None)]
    except OSError as exc:
        raise ForecastError(f"cannot read {path_str}: {exc}") from exc
    if not rows:
        raise ForecastError(f"{path_str}: no data rows")
    return rows, reader_fieldnames(path_str, rows)


def reader_fieldnames(path_str, rows):
    # DictReader keeps the header as keys of the first row(s).
    for row in rows:
        if row:
            return list(row.keys())
    raise ForecastError(f"{path_str}: empty header row")


def parse_date(value, path_str, row_no):
    text = (value or "").strip()
    for fmt in ("%Y-%m-%d", "%Y/%m/%d"):
        try:
            from datetime import datetime

            return datetime.strptime(text, fmt).date()
        except ValueError:
            continue
    raise ForecastError(f"{path_str} row {row_no}: invalid date '{value}' (expected YYYY-MM-DD)")


def parse_revenue(value, path_str, row_no):
    text = (value or "").strip().replace(",", "").replace("￥", "").replace("¥", "")
    try:
        amount = float(text)
    except ValueError as exc:
        raise ForecastError(f"{path_str} row {row_no}: invalid revenue '{value}'") from exc
    if not math.isfinite(amount) or amount < 0:
        raise ForecastError(f"{path_str} row {row_no}: revenue must be a finite number >= 0, got '{value}'")
    return amount


def parse_holiday(value, path_str, row_no):
    text = (value or "").strip().lower()
    if text in TRUE_VALUES:
        return True
    if text in FALSE_VALUES:
        return False
    raise ForecastError(f"{path_str} row {row_no}: invalid is_holiday '{value}' (use true/false/是/否/1/0)")


def normalize_weather(value, path_str, row_no):
    text = (value or "").strip()
    if not text:
        raise ForecastError(f"{path_str} row {row_no}: weather is empty; fill it or mark it 未知")
    return WEATHER_NORMALIZE.get(text, text)


def load_history(path_str):
    rows, fieldnames = read_csv_rows(path_str)
    date_col = require_columns(fieldnames, DATE_ALIASES, "date/日期", path_str)
    revenue_col = require_columns(fieldnames, REVENUE_ALIASES, "revenue/营业额", path_str)
    weather_col = require_columns(fieldnames, WEATHER_ALIASES, "weather/天气", path_str)
    holiday_col = require_columns(fieldnames, HOLIDAY_ALIASES, "is_holiday/是否节假日", path_str)

    records = []
    seen_dates = set()
    for idx, row in enumerate(rows, start=2):  # +1 for header, +1 for 1-based row
        day = parse_date(row.get(date_col), path_str, idx)
        if day in seen_dates:
            raise ForecastError(f"{path_str} row {idx}: duplicate date {day.isoformat()}")
        seen_dates.add(day)
        records.append(
            {
                "date": day,
                "revenue": parse_revenue(row.get(revenue_col), path_str, idx),
                "weather": normalize_weather(row.get(weather_col), path_str, idx),
                "is_holiday": parse_holiday(row.get(holiday_col), path_str, idx),
            }
        )
    records.sort(key=lambda r: r["date"])
    if len(records) < MIN_HISTORY_ROWS:
        raise ForecastError(
            f"{path_str}: need at least {MIN_HISTORY_ROWS} days of history, got {len(records)}; "
            "do not forecast from a shorter sample, ask the user for more history"
        )
    return records


def load_future(path_str, last_history_date):
    rows, fieldnames = read_csv_rows(path_str)
    date_col = require_columns(fieldnames, DATE_ALIASES, "date/日期", path_str)
    weather_col = require_columns(fieldnames, WEATHER_ALIASES, "weather/天气", path_str)
    holiday_col = require_columns(fieldnames, HOLIDAY_ALIASES, "is_holiday/是否节假日", path_str)

    records = []
    seen_dates = set()
    for idx, row in enumerate(rows, start=2):
        day = parse_date(row.get(date_col), path_str, idx)
        if day in seen_dates:
            raise ForecastError(f"{path_str} row {idx}: duplicate date {day.isoformat()}")
        seen_dates.add(day)
        if day <= last_history_date:
            raise ForecastError(
                f"{path_str} row {idx}: future date {day.isoformat()} must be after last history "
                f"date {last_history_date.isoformat()}"
            )
        records.append(
            {
                "date": day,
                "weather": normalize_weather(row.get(weather_col), path_str, idx),
                "is_holiday": parse_holiday(row.get(holiday_col), path_str, idx),
            }
        )
    records.sort(key=lambda r: r["date"])
    return records


def shrink(raw_factor, n):
    return (n * raw_factor + SHRINKAGE_K * 1.0) / (n + SHRINKAGE_K)


def fit_trend(records):
    """Least-squares level: revenue ~= intercept + slope * days_since_first."""
    origin = records[0]["date"]
    xs = [(r["date"] - origin).days for r in records]
    ys = [r["revenue"] for r in records]
    n = len(records)
    x_mean = sum(xs) / n
    y_mean = sum(ys) / n
    denom = sum((x - x_mean) ** 2 for x in xs)
    slope = 0.0 if denom == 0 else sum((x - x_mean) * (y - y_mean) for x, y in zip(xs, ys)) / denom
    intercept = y_mean - slope * x_mean
    return origin, intercept, slope


def compute_factors(records):
    overall = sum(r["revenue"] for r in records) / len(records)
    if overall <= 0:
        raise ForecastError("history revenue mean is 0; cannot compute factors")

    weekday = {}
    for wd in range(7):
        vals = [r["revenue"] for r in records if r["date"].weekday() == wd]
        weekday[WEEKDAY_LABELS[wd]] = round(shrink(sum(vals) / len(vals) / overall, len(vals)), 4) if vals else 1.0

    weather = {}
    for cat in sorted({r["weather"] for r in records}):
        vals = [r["revenue"] for r in records if r["weather"] == cat]
        weather[cat] = round(shrink(sum(vals) / len(vals) / overall, len(vals)), 4)

    holiday_vals = [r["revenue"] for r in records if r["is_holiday"]]
    non_holiday_vals = [r["revenue"] for r in records if not r["is_holiday"]]
    if holiday_vals and non_holiday_vals:
        raw = (sum(holiday_vals) / len(holiday_vals)) / (sum(non_holiday_vals) / len(non_holiday_vals))
        holiday_factor = round(shrink(raw, len(holiday_vals)), 4)
    else:
        holiday_factor = 1.0

    _, intercept, slope = fit_trend(records)
    return {
        "overall_mean": round(overall, 2),
        "weekday": weekday,
        "weather": weather,
        "holiday": holiday_factor,
        "trend_slope_per_day": round(slope, 2),
        "trend_intercept_at_start": round(intercept, 2),
        "shrinkage_k": SHRINKAGE_K,
    }


def predict_one(day, weather, is_holiday, origin, intercept, slope, factors, known_weather):
    level = intercept + slope * (day - origin).days
    weekday_factor = factors["weekday"][WEEKDAY_LABELS[day.weekday()]]
    weather_factor = factors["weather"].get(weather, 1.0)
    holiday_factor = factors["holiday"] if is_holiday else 1.0
    value = max(0.0, level * weekday_factor * weather_factor * holiday_factor)
    if not math.isfinite(value):
        raise ForecastError(f"non-finite prediction for {day.isoformat()}")
    warnings = []
    if weather not in known_weather:
        warnings.append("weather category not seen in history; weather factor treated as 1.0")
    return round(value, 2), warnings


def holdout_evaluation(records):
    if len(records) < MIN_HISTORY_ROWS + HOLDOUT_DAYS:
        return None, f"holdout needs >= {MIN_HISTORY_ROWS + HOLDOUT_DAYS} rows, got {len(records)}"
    train, test = records[:-HOLDOUT_DAYS], records[-HOLDOUT_DAYS:]
    factors = compute_factors(train)
    origin, intercept, slope = fit_trend(train)
    known_weather = set(factors["weather"])
    ape = []
    squared = []
    for rec in test:
        pred, _ = predict_one(rec["date"], rec["weather"], rec["is_holiday"], origin, intercept, slope, factors, known_weather)
        if rec["revenue"] > 0:
            ape.append(abs(pred - rec["revenue"]) / rec["revenue"])
        squared.append((pred - rec["revenue"]) ** 2)
    if not ape:
        return None, "holdout actual revenue all zero; MAPE undefined"
    return {
        "days": HOLDOUT_DAYS,
        "train_rows": len(train),
        "mape_percent": round(sum(ape) / len(ape) * 100, 2),
        "rmse": round(math.sqrt(sum(squared) / len(squared)), 2),
        "note": "out-of-sample on the last 7 history days; in-sample fit will look better",
    }, None


def main(argv=None):
    args = parse_args(argv)
    try:
        if not (1 <= args.horizon <= 31):
            raise ForecastError(f"--horizon must be between 1 and 31, got {args.horizon}")

        history = load_history(args.input)
        factors = compute_factors(history)
        origin, intercept, slope = fit_trend(history)
        known_weather = set(factors["weather"])
        warnings = []
        assumptions = [
            "预测区间/备货建议应结合 holdout MAPE，不要把点预测当成保证值。",
            "促销、停业、装修、菜单大改等事件必须在输入中剔除或标注，本脚本无法识别未标注事件。",
            "节假日因子与星期因子直接相乘，节假日落在周末时可能高估，需人工复核。",
        ]

        if args.future_csv:
            future = load_future(args.future_csv, history[-1]["date"])
            targets = future
            mode = "future_csv"
        else:
            start = history[-1]["date"] + timedelta(days=1)
            targets = [
                {"date": start + timedelta(days=i), "weather": "未知", "is_holiday": False}
                for i in range(args.horizon)
            ]
            mode = "horizon_default"
            assumptions.append(
                "未提供未来天气/节假日文件：天气因子=1.0、节假日因子=1.0，这不是真实预报，"
                "请补 --future-csv 后再做最终决策。"
            )

        predictions = []
        for target in targets:
            value, target_warnings = predict_one(
                target["date"], target["weather"], target["is_holiday"],
                origin, intercept, slope, factors, known_weather,
            )
            for warning in target_warnings:
                note = f"{target['date'].isoformat()}: {warning}"
                if note not in warnings:
                    warnings.append(note)
            predictions.append(
                {
                    "date": target["date"].isoformat(),
                    "weekday": WEEKDAY_LABELS[target["date"].weekday()],
                    "weather": target["weather"],
                    "is_holiday": target["is_holiday"],
                    "predicted_revenue": value,
                }
            )

        holdout, holdout_reason = holdout_evaluation(history)
        if holdout is None:
            warnings.append(f"holdout skipped: {holdout_reason}")

        result = {
            "skill": "revenue-forecaster",
            "mode": mode,
            "history": {
                "rows": len(history),
                "start": history[0]["date"].isoformat(),
                "end": history[-1]["date"].isoformat(),
                "weather_categories": sorted(known_weather),
                "holiday_days": sum(1 for r in history if r["is_holiday"]),
            },
            "factors": factors,
            "holdout": holdout,
            "predictions": predictions,
            "assumptions": assumptions,
            "warnings": warnings,
        }

        # Output validation before writing anything.
        expected_count = len(targets)
        if len(result["predictions"]) != expected_count:
            raise ForecastError("prediction count mismatch; refusing to write output")
        if any(not math.isfinite(p["predicted_revenue"]) or p["predicted_revenue"] < 0 for p in result["predictions"]):
            raise ForecastError("invalid prediction value; refusing to write output")

        text = json.dumps(result, ensure_ascii=False, indent=2)
        if args.output:
            out_path = Path(args.output)
            if out_path.parent and str(out_path.parent) not in ("", ".") and not out_path.parent.is_dir():
                raise ForecastError(f"output directory does not exist: {out_path.parent}")
            try:
                out_path.write_text(text + "\n", encoding="utf-8")
            except OSError as exc:
                raise ForecastError(f"cannot write output {args.output}: {exc}") from exc
            print(f"wrote {len(result['predictions'])} predictions to {args.output}")
        else:
            print(text)
        return 0
    except ForecastError as exc:
        print(f"error: {exc}", file=sys.stderr)
        return 2


if __name__ == "__main__":
    sys.exit(main())
