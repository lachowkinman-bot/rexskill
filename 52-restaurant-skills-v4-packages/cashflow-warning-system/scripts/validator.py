#!/usr/bin/env python3
"""Validate a restaurant cash-flow export before warning analysis.

Stdlib-only (no pandas/numpy). Reads .csv/.json exports (an .xlsx export
must first be saved as .csv), checks required fields, completeness,
numeric/date parsing, duplicate rows, and balance consistency when a
balance column is present.

Usage:
    python scripts/validator.py --input examples/cashflow_sample.csv
    python scripts/validator.py --input cashflow.csv --min-rows 14

Exit codes: 0 = passed (warnings allowed), 1 = validation failed,
2 = input missing/unreadable or unsupported format.
"""

from __future__ import annotations

import argparse
import csv
import json
import sys
from collections import Counter
from datetime import datetime
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent))
try:
    from config import BALANCE_TOLERANCE, COMPLETENESS_THRESHOLD, FIELD_ALIASES, MIN_ROWS
except Exception:  # pragma: no cover - fallback if run outside scripts/
    BALANCE_TOLERANCE = 0.01
    COMPLETENESS_THRESHOLD = 95.0
    MIN_ROWS = 7
    FIELD_ALIASES = {
        "date": ["date", "日期"],
        "store": ["store", "store_name", "门店"],
        "category": ["category", "类目", "项目"],
        "inflow": ["inflow", "income", "现金流入", "流入", "收入", "回款"],
        "outflow": ["outflow", "expense", "现金流出", "流出", "支出"],
        "balance": ["balance", "closing_balance", "余额", "期末余额"],
        "note": ["note", "remark", "备注"],
    }


def normalize_columns(columns):
    """Map canonical field names to the column names present in the file."""
    mapping = {}
    lower = {str(c).strip().lower(): c for c in columns}
    for canonical, aliases in FIELD_ALIASES.items():
        for alias in aliases:
            if alias.lower() in lower:
                mapping[canonical] = lower[alias.lower()]
                break
    return mapping


def load_rows(path: Path):
    """Return (rows, columns). Supports .csv and .json exports."""
    suffix = path.suffix.lower()
    if suffix == ".csv":
        with path.open(newline="", encoding="utf-8-sig") as fh:
            reader = csv.DictReader(fh)
            if reader.fieldnames is None:
                raise ValueError("CSV文件无表头")
            rows = [dict(r) for r in reader if any((v or "").strip() for v in r.values() if v is not None)]
            return rows, list(reader.fieldnames)
    if suffix == ".json":
        data = json.loads(path.read_text(encoding="utf-8-sig"))
        if isinstance(data, dict):
            data = data.get("cashflow") or data.get("data") or data.get("rows") or []
        if not isinstance(data, list):
            raise ValueError("JSON应为列表或含 cashflow/data/rows 列表的对象")
        columns = list(data[0].keys()) if data and isinstance(data[0], dict) else []
        return [dict(r) for r in data], columns
    raise ValueError(f"不支持的格式: {suffix or '(无扩展名)'}，请使用 .csv/.json（.xlsx请先另存为.csv）")


def _parse_date(value):
    text = str(value or "").strip()
    for fmt in ("%Y-%m-%d", "%Y/%m/%d", "%Y-%m-%d %H:%M:%S", "%Y/%m/%d %H:%M:%S"):
        try:
            return datetime.strptime(text, fmt).date()
        except ValueError:
            continue
    return None


def _parse_amount(value):
    text = str(value or "").strip().replace(",", "").replace("¥", "")
    if not text:
        return None
    try:
        return float(text)
    except ValueError:
        return None


def validate_rows(rows, columns, min_rows=MIN_ROWS):
    """Validate normalized rows/columns; returns a JSON-serializable dict."""
    errors, warnings = [], []
    mapping = normalize_columns(columns)

    for field in ("date", "inflow", "outflow"):
        if field not in mapping:
            errors.append({
                "field": field,
                "message": f"缺少必需字段: {field}（accepted: {FIELD_ALIASES[field]}），实际列: {columns}",
            })

    if len(rows) < min_rows:
        errors.append({
            "field": "row_count",
            "message": f"数据行数 {len(rows)} 少于最少要求 {min_rows} 行，周期太短不能下预警结论",
        })
    if not rows:
        errors.append({"field": "row_count", "message": "无数据行"})

    # Completeness of required fields present in the file.
    completeness = {}
    for field in ("date", "inflow", "outflow"):
        if field not in mapping:
            continue
        col = mapping[field]
        blank = sum(1 for r in rows if str(r.get(col, "") or "").strip() == "")
        pct = round((1 - blank / len(rows)) * 100, 1) if rows else 0.0
        completeness[field] = pct
        if pct < COMPLETENESS_THRESHOLD:
            errors.append({
                "field": field,
                "message": f"字段 '{field}' 完整性 {pct}% 低于阈值 {COMPLETENESS_THRESHOLD}%",
            })

    bad_dates = bad_amounts = negative_amounts = 0
    parsed = []  # (date, inflow, outflow, balance|None) for rows that parse
    for idx, raw in enumerate(rows, start=1):
        day = _parse_date(raw.get(mapping.get("date", ""), "")) if "date" in mapping else None
        inflow = _parse_amount(raw.get(mapping.get("inflow", ""), "")) if "inflow" in mapping else None
        outflow = _parse_amount(raw.get(mapping.get("outflow", ""), "")) if "outflow" in mapping else None
        if "date" in mapping and str(raw.get(mapping["date"], "") or "").strip() and day is None:
            bad_dates += 1
            if bad_dates <= 3:
                warnings.append({"field": "date", "message": f"第{idx}行日期无法解析（需 YYYY-MM-DD）: {raw.get(mapping['date'])}"})
        for name, val in (("inflow", inflow), ("outflow", outflow)):
            if name in mapping and str(raw.get(mapping[name], "") or "").strip() and val is None:
                bad_amounts += 1
                if bad_amounts <= 3:
                    warnings.append({"field": name, "message": f"第{idx}行 {name} 不是数值: {raw.get(mapping[name])}"})
            if val is not None and val < 0:
                negative_amounts += 1
        balance = _parse_amount(raw.get(mapping["balance"], "")) if "balance" in mapping else None
        if day is not None and inflow is not None and outflow is not None:
            parsed.append((day, inflow, outflow, balance))

    if bad_dates:
        errors.append({"field": "date", "message": f"{bad_dates} 行日期无法解析（需 YYYY-MM-DD）"})
    if bad_amounts:
        errors.append({"field": "inflow/outflow", "message": f"{bad_amounts} 个流入/流出值不是数值"})
    if negative_amounts:
        warnings.append({
            "field": "inflow/outflow",
            "message": f"{negative_amounts} 个流入/流出值为负数；请确认导出约定（收入/支出应记非负，净额另算），不要把符号混进汇总",
        })

    # Duplicate full rows (same date/store/category/inflow/outflow) may be a
    # double export; flag, do not silently drop (executor keeps them in count).
    key_cols = [mapping[f] for f in ("date", "store", "category", "inflow", "outflow") if f in mapping]
    if key_cols and rows:
        keys = [tuple(str(r.get(c, "") or "").strip() for c in key_cols) for r in rows]
        dup = [(k, c) for k, c in Counter(keys).items() if c > 1]
        if dup:
            warnings.append({
                "field": "duplicates",
                "message": f"发现 {sum(c - 1 for _, c in dup)} 行疑似完全重复（同日/同类目/同金额），请确认是否为重复导出：{[k for k, _ in dup[:3]]}",
            })

    # Balance consistency per day: last balance of a day should equal the
    # previous day's last balance plus the day's net (inflow - outflow).
    inconsistencies = []
    if parsed and "balance" in mapping:
        by_day = {}
        for day, inflow, outflow, balance in parsed:
            entry = by_day.setdefault(day, {"net": 0.0, "balance": None})
            entry["net"] += inflow - outflow
            if balance is not None:
                entry["balance"] = balance
        days = sorted(by_day)
        for prev, cur in zip(days, days[1:]):
            prev_bal = by_day[prev]["balance"]
            cur_bal = by_day[cur]["balance"]
            if prev_bal is None or cur_bal is None:
                continue
            expected = prev_bal + by_day[cur]["net"]
            if abs(expected - cur_bal) > BALANCE_TOLERANCE:
                inconsistencies.append(f"{cur.isoformat()}: 期望 {expected:.2f}，实际 {cur_bal:.2f}")
        if inconsistencies:
            warnings.append({
                "field": "balance",
                "message": f"余额勾稽不一致 {len(inconsistencies)} 天（上期余额+当日净现金流 != 当日余额），先核对期初余额/漏行后再用余额判风险：" + "; ".join(inconsistencies[:3]),
            })

    return {
        "passed": not errors,
        "row_count": len(rows),
        "columns": columns,
        "field_mapping": mapping,
        "completeness": completeness,
        "errors": errors,
        "warnings": warnings,
    }


def main(argv=None) -> int:
    parser = argparse.ArgumentParser(description="Validate a cash-flow export before warning analysis.")
    parser.add_argument("--input", required=True, help="Cash-flow file (.csv/.json), e.g. examples/cashflow_sample.csv")
    parser.add_argument("--min-rows", type=int, default=MIN_ROWS, help=f"Minimum data rows (default: {MIN_ROWS})")
    args = parser.parse_args(argv)

    path = Path(args.input)
    if not path.is_file():
        print(f"error: 文件不存在: {args.input}", file=sys.stderr)
        return 2
    try:
        rows, columns = load_rows(path)
    except Exception as exc:
        print(f"error: 无法读取/识别输入: {exc}", file=sys.stderr)
        return 2

    result = validate_rows(rows, columns, min_rows=args.min_rows)
    print(json.dumps(result, ensure_ascii=False, indent=2))
    return 0 if result["passed"] else 1


if __name__ == "__main__":
    sys.exit(main())
