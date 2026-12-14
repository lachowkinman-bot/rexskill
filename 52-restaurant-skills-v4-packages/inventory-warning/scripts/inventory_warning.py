#!/usr/bin/env python3
"""Weekly inventory turnover warning (standard library only).

Reads per-SKU weekly inventory rows (.json or .csv), validates quantities
and book balance (opening + inbound - consumed == closing), computes the
weekly turnover rate and available days, and flags stockout risk, low
stock, stagnant stock, overstock, consumption swings, and imbalances.

Required fields per row:
    sku, opening_qty, inbound_qty, consumed_qty, closing_qty
Optional fields:
    item_name, prev_consumed_qty, lead_time_days, safety_stock_qty

Exit codes: 0 = success (warnings/flags possible, see report),
2 = input validation failed, 1 = file read/write failure.
"""
from __future__ import annotations

import argparse
import csv
import json
import sys
from pathlib import Path

REQUIRED_FIELDS = ("sku", "opening_qty", "inbound_qty", "consumed_qty", "closing_qty")
NUMERIC_FIELDS = ("opening_qty", "inbound_qty", "consumed_qty", "closing_qty")
OPTIONAL_NUMERIC_FIELDS = ("prev_consumed_qty", "lead_time_days", "safety_stock_qty")
SEVERITY_RANK = {"严重": 0, "预警": 1, "提示": 2, "正常": 3}


def load_rows(path: Path) -> list[dict]:
    suffix = path.suffix.lower()
    if suffix == ".csv":
        with path.open(newline="", encoding="utf-8-sig") as fh:
            reader = csv.DictReader(fh)
            if reader.fieldnames is None:
                raise ValueError("CSV 缺少表头行")
            return [dict(row) for row in reader]
    if suffix == ".json":
        data = json.loads(path.read_text(encoding="utf-8-sig"))
        if isinstance(data, dict) and isinstance(data.get("items"), list):
            return data["items"]
        if isinstance(data, dict) and isinstance(data.get("rows"), list):
            return data["rows"]
        if isinstance(data, list):
            return data
        raise ValueError("JSON 输入须为数组，或含 'items' 数组的对象")
    raise ValueError(f"不支持的输入格式: {path.suffix}（仅支持 .json / .csv）")


def parse_optional_float(row: dict, field: str, errors: list[str], sku: str):
    raw = row.get(field)
    if raw is None or (isinstance(raw, str) and not raw.strip()):
        return None
    try:
        return float(raw)
    except (TypeError, ValueError):
        errors.append(f"SKU {sku} 的 {field} 不是数值: {raw!r}")
        return None


def analyse_rows(rows: list[dict], critical_days: float, overstock_days: float,
                 cli_lead_time_days) -> tuple[dict, list[str]]:
    """Return (report, errors). Errors are fatal (exit 2); flags are non-fatal."""
    errors: list[str] = []
    if not rows:
        errors.append("输入为空：没有任何库存行")
        return {}, errors

    seen: dict[str, dict] = {}
    for idx, row in enumerate(rows, start=1):
        sku = str(row.get("sku", "") or "").strip()
        if not sku:
            errors.append(f"第 {idx} 行缺少 sku")
            continue
        if sku in seen:
            errors.append(f"SKU 重复: {sku}")
            continue
        seen[sku] = row
        for field in REQUIRED_FIELDS:
            if row.get(field) is None or (isinstance(row.get(field), str) and not str(row.get(field)).strip()):
                errors.append(f"SKU {sku} 缺少必填字段: {field}")
        for field in NUMERIC_FIELDS:
            raw = row.get(field)
            if raw is None or (isinstance(raw, str) and not raw.strip()):
                continue
            try:
                value = float(raw)
            except (TypeError, ValueError):
                errors.append(f"SKU {sku} 的 {field} 不是数值: {raw!r}")
                continue
            if value < 0:
                errors.append(f"SKU {sku} 的 {field} 为负数: {value:g}")

    if errors:
        return {}, errors

    items: list[dict] = []
    counts = {"严重": 0, "预警": 0, "提示": 0, "正常": 0}
    for sku, row in seen.items():
        opening = float(row["opening_qty"])
        inbound = float(row["inbound_qty"])
        consumed = float(row["consumed_qty"])
        closing = float(row["closing_qty"])
        item_name = str(row.get("item_name", "") or "").strip()
        opt_errors: list[str] = []
        prev_consumed = parse_optional_float(row, "prev_consumed_qty", opt_errors, sku)
        lead_time = parse_optional_float(row, "lead_time_days", opt_errors, sku)
        safety_stock = parse_optional_float(row, "safety_stock_qty", opt_errors, sku)
        if opt_errors:
            errors.extend(opt_errors)
            lead_time = lead_time if lead_time is not None else None
        if lead_time is None and cli_lead_time_days is not None:
            lead_time = float(cli_lead_time_days)

        expected_closing = opening + inbound - consumed
        imbalance = round(closing - expected_closing, 6)
        avg_qty = (opening + closing) / 2
        turnover = round(consumed / avg_qty, 4) if avg_qty > 0 else None
        available_days = round(closing * 7 / consumed, 2) if consumed > 0 else None

        flags: list[str] = []
        severity = "正常"

        def bump(level: str) -> None:
            nonlocal severity
            if SEVERITY_RANK[level] < SEVERITY_RANK[severity]:
                severity = level

        if consumed == 0 and closing > 0:
            flags.append("stagnant")
            bump("预警")
        if consumed == 0 and closing == 0:
            flags.append("empty-stock")
            bump("提示")
        if available_days is not None:
            if lead_time is not None and available_days < lead_time:
                flags.append("stockout-risk")
                bump("严重")
            elif available_days < critical_days:
                flags.append("critical-days")
                bump("预警")
            if available_days > overstock_days:
                flags.append("overstock")
                bump("提示")
        if safety_stock is not None and closing <= safety_stock:
            flags.append("low-stock")
            bump("预警")
        if prev_consumed is not None and prev_consumed > 0:
            if consumed > 2 * prev_consumed:
                flags.append("consumption-surge")
                bump("提示")
            elif consumed < 0.5 * prev_consumed:
                flags.append("consumption-drop")
                bump("提示")
        if imbalance != 0:
            flags.append("inventory-imbalance")
            bump("预警")

        counts[severity] += 1
        items.append({
            "sku": sku,
            "item_name": item_name,
            "opening_qty": opening,
            "inbound_qty": inbound,
            "consumed_qty": consumed,
            "closing_qty": closing,
            "avg_qty": round(avg_qty, 4),
            "turnover_rate": turnover,
            "available_days": available_days,
            "prev_consumed_qty": prev_consumed,
            "lead_time_days": lead_time,
            "safety_stock_qty": safety_stock,
            "expected_closing_qty": expected_closing,
            "imbalance_qty": imbalance,
            "severity": severity,
            "flags": flags,
        })

    if errors:
        return {}, errors

    items.sort(key=lambda d: (SEVERITY_RANK[d["severity"]], d["sku"]))
    report = {
        "summary": {
            "total_items": len(items),
            "severe": counts["严重"],
            "warning": counts["预警"],
            "notice": counts["提示"],
            "normal": counts["正常"],
        },
        "params": {
            "critical_days": critical_days,
            "overstock_days": overstock_days,
            "cli_lead_time_days": cli_lead_time_days,
        },
        "items": items,
    }
    return report, []


def main(argv: list[str] | None = None) -> int:
    parser = argparse.ArgumentParser(
        description="每周库存周转异常预警：校验周库存表并计算周转率、可用天数与预警分级。"
    )
    parser.add_argument("--input", required=True, help="库存输入文件（.json 或 .csv）")
    parser.add_argument("--output", default=None, help="将结果 JSON 写入该文件（默认输出到标准输出）")
    parser.add_argument("--critical-days", type=float, default=3.0,
                        help="可用天数低于该值（且无订货提前期可用）记为预警，默认 3")
    parser.add_argument("--overstock-days", type=float, default=30.0,
                        help="可用天数高于该值记为超储提示，默认 30")
    parser.add_argument("--lead-time-days", type=float, default=None,
                        help="全体默认订货提前期天数（行内 lead_time_days 优先；不填则无提前期时只按 critical-days 判预警）")
    args = parser.parse_args(argv)

    input_path = Path(args.input)
    try:
        rows = load_rows(input_path)
    except FileNotFoundError:
        print(f"error: 输入文件不存在: {input_path}", file=sys.stderr)
        return 1
    except (OSError, UnicodeDecodeError, json.JSONDecodeError, ValueError) as exc:
        print(f"error: 读取输入失败: {exc}", file=sys.stderr)
        return 1

    report, errors = analyse_rows(rows, args.critical_days, args.overstock_days, args.lead_time_days)
    if errors:
        for err in errors:
            print(f"error: {err}", file=sys.stderr)
        return 2

    text = json.dumps(report, ensure_ascii=False, indent=2)
    if args.output:
        try:
            Path(args.output).write_text(text + "\n", encoding="utf-8")
        except OSError as exc:
            print(f"error: 写入输出失败: {exc}", file=sys.stderr)
            return 1
    else:
        print(text)
    return 0


if __name__ == "__main__":
    sys.exit(main())
