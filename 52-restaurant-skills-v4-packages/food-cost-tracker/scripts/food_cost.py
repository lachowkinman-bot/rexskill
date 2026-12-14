#!/usr/bin/env python3
"""计算餐厅食材成本率并标记异常周期（仅使用标准库）。

输入契约：一个商铺/周期一行（如一天或一周的汇总）。逐食材明细行须先汇总，
因为营业收入会在明细行间重复，不能直接喂入。

两种二选一的成本口径：
  A) 直接耗用：period, revenue, food_cost
  B) 库存倒推：period, revenue, opening_inventory, purchases, closing_inventory
     食材耗用 = 期初库存 + 本期采购 - 期末库存

退出码：0 成功；2 输入或校验错误（含 argparse 参数错误）；
       3 输出写入或输出后验证失败。不打印 traceback 作为正常错误处理。
"""
from __future__ import annotations

import argparse
import csv
import json
import statistics
import sys
from pathlib import Path
from typing import Any

EXIT_OK = 0
EXIT_INPUT_ERROR = 2
EXIT_OUTPUT_ERROR = 3

ALIASES: dict[str, tuple[str, ...]] = {
    "period": ("period", "date", "日期", "周期"),
    "store": ("store", "门店"),
    "revenue": ("revenue", "sales", "营业收入", "收入", "营业额"),
    "food_cost": ("food_cost", "food_used", "食材成本", "食材耗用", "食材耗用成本"),
    "opening_inventory": ("opening_inventory", "opening", "期初库存"),
    "purchases": ("purchases", "purchase", "采购", "本期采购"),
    "closing_inventory": ("closing_inventory", "closing", "期末库存"),
    "theoretical_food_cost": (
        "theoretical_food_cost",
        "理论食材成本",
        "理论成本",
    ),
}
DETAIL_COLUMNS = ("ingredient", "item", "category", "食材", "品项", "品类")


class FoodCostError(ValueError):
    """可预期的输入/校验错误，消息可直接给用户看。"""


def _pick(row: dict[str, Any], names: tuple[str, ...]) -> Any:
    """按别名在行内找第一个存在的键（支持表头大小写不敏感）。"""
    lowered = {str(k).strip().lower(): v for k, v in row.items() if k is not None}
    for name in names:
        if name.lower() in lowered:
            return lowered[name.lower()]
    return None


def _has_any(row: dict[str, Any], names: tuple[str, ...]) -> bool:
    keys = {str(k).strip().lower() for k in row.keys() if k is not None}
    return any(name.lower() in keys for name in names)


def _number(value: Any, field: str, row_no: int) -> float:
    if value is None or str(value).strip() == "":
        raise FoodCostError(f"第 {row_no} 行字段 {field} 为空，无法计算")
    text = str(value).strip().replace(",", "")
    try:
        return float(text)
    except ValueError as exc:
        raise FoodCostError(f"第 {row_no} 行字段 {field} 不是数值: {value!r}") from exc


def _quantile(sorted_values: list[float], q: float) -> float:
    """线性插值分位数（与常见电子表格 PERCENTILE.INC 口径一致）。"""
    if not sorted_values:
        raise FoodCostError("没有可计算的成本率")
    if len(sorted_values) == 1:
        return sorted_values[0]
    pos = q * (len(sorted_values) - 1)
    lo = int(pos)
    hi = min(lo + 1, len(sorted_values) - 1)
    frac = pos - lo
    return sorted_values[lo] * (1 - frac) + sorted_values[hi] * frac


def load_rows(path: Path) -> list[dict[str, Any]]:
    if not path.is_file():
        raise FoodCostError(f"输入文件不存在: {path}")
    suffix = path.suffix.lower()
    try:
        if suffix == ".json":
            data = json.loads(path.read_text(encoding="utf-8-sig"))
            if not isinstance(data, list) or not data:
                raise FoodCostError("JSON 输入须为非空对象数组（一行一个周期）")
            if not all(isinstance(item, dict) for item in data):
                raise FoodCostError("JSON 输入的每个元素须为对象")
            return data
        if suffix in (".csv", ".tsv"):
            delimiter = "\t" if suffix == ".tsv" else ","
            with path.open(newline="", encoding="utf-8-sig") as handle:
                reader = csv.DictReader(handle, delimiter=delimiter)
                if not reader.fieldnames:
                    raise FoodCostError("输入 CSV 缺少表头")
                rows = [row for row in reader if any(
                    str(v).strip() for v in row.values() if v is not None
                )]
            if not rows:
                raise FoodCostError("输入文件没有数据行")
            return rows
    except FoodCostError:
        raise
    except (OSError, UnicodeDecodeError, json.JSONDecodeError) as exc:
        raise FoodCostError(f"读取输入失败: {exc}") from exc
    raise FoodCostError(
        f"不支持的输入扩展名 {suffix or '(无)'}；请将表格另存为 .csv/.tsv，或导出为 JSON 数组"
    )


def aggregate(rows: list[dict[str, Any]]) -> tuple[list[dict[str, Any]], list[str]]:
    """按 (门店, 周期) 汇总，并做字段/口径校验。"""
    warnings: list[str] = []
    grouped: dict[tuple[str, str], dict[str, float]] = {}
    counts: dict[tuple[str, str], int] = {}

    for index, row in enumerate(rows, start=2):  # 第 2 行起计（含表头）
        if _has_any(row, DETAIL_COLUMNS):
            raise FoodCostError(
                f"第 {index} 行像是逐食材/品项明细：营业收入会重复汇总。"
                "请先按门店和周期汇总成一行（营业收入不重复、食材耗用求和）后再运行。"
            )
        period_raw = _pick(row, ALIASES["period"])
        if period_raw is None or str(period_raw).strip() == "":
            raise FoodCostError(f"第 {index} 行缺少周期字段（period/日期/周期），不要猜测周期")
        period = str(period_raw).strip()
        store_raw = _pick(row, ALIASES["store"])
        store = str(store_raw).strip() if store_raw is not None else ""

        revenue = _number(_pick(row, ALIASES["revenue"]), "营业收入(revenue)", index)
        if revenue < 0:
            raise FoodCostError(f"第 {index} 行营业收入为负数: {revenue}")

        direct = _pick(row, ALIASES["food_cost"])
        if direct is not None and str(direct).strip() != "":
            food_cost = _number(direct, "食材耗用成本(food_cost)", index)
            cost_source = "direct"
        else:
            missing = [
                label
                for label, names in (
                    ("期初库存(opening_inventory)", ALIASES["opening_inventory"]),
                    ("本期采购(purchases)", ALIASES["purchases"]),
                    ("期末库存(closing_inventory)", ALIASES["closing_inventory"]),
                )
                if not _has_any(row, names)
            ]
            if missing:
                raise FoodCostError(
                    f"第 {index} 行既无食材耗用成本(food_cost)，"
                    f"库存口径又缺字段: {', '.join(missing)}"
                )
            opening = _number(_pick(row, ALIASES["opening_inventory"]), "期初库存", index)
            purchases = _number(_pick(row, ALIASES["purchases"]), "本期采购", index)
            closing = _number(_pick(row, ALIASES["closing_inventory"]), "期末库存", index)
            if min(opening, purchases, closing) < 0:
                raise FoodCostError(f"第 {index} 行库存/采购不能为负数")
            food_cost = opening + purchases - closing
            cost_source = "inventory"
        if food_cost < 0:
            raise FoodCostError(
                f"第 {index} 行食材耗用为负数（{food_cost}）："
                "请检查期初/本期采购/期末库存口径是否对齐同一周期"
            )

        theoretical_raw = _pick(row, ALIASES["theoretical_food_cost"])
        theoretical = (
            _number(theoretical_raw, "理论食材成本", index)
            if theoretical_raw is not None and str(theoretical_raw).strip() != ""
            else None
        )
        if theoretical is not None and theoretical < 0:
            raise FoodCostError(f"第 {index} 行理论食材成本为负数")

        key = (store, period)
        counts[key] = counts.get(key, 0) + 1
        bucket = grouped.setdefault(
            key,
            {
                "store": store,
                "period": period,
                "revenue": 0.0,
                "food_cost": 0.0,
                "theoretical_food_cost": 0.0,
                "has_theoretical": 0.0,
                "cost_source": cost_source,
            },
        )
        bucket["revenue"] += revenue
        bucket["food_cost"] += food_cost
        if theoretical is not None:
            bucket["theoretical_food_cost"] += theoretical
            bucket["has_theoretical"] = 1.0

    periods = []
    for key in sorted(grouped):
        bucket = grouped[key]
        rate = (
            bucket["food_cost"] / bucket["revenue"] * 100
            if bucket["revenue"] > 0
            else None
        )
        periods.append(
            {
                "store": bucket["store"],
                "period": bucket["period"],
                "revenue": round(bucket["revenue"], 2),
                "food_cost": round(bucket["food_cost"], 2),
                "food_cost_rate_percent": round(rate, 4) if rate is not None else None,
                "cost_source": bucket["cost_source"],
                "theoretical_food_cost": (
                    round(bucket["theoretical_food_cost"], 2)
                    if bucket["has_theoretical"]
                    else None
                ),
            }
        )
    duplicated = [f"{s or '(无门店)'}:{p}" for (s, p), n in counts.items() if n > 1]
    if duplicated:
        warnings.append("以下门店/周期出现多行，已求和汇总: " + ", ".join(sorted(duplicated)))
    return periods, warnings


def summarize(
    periods: list[dict[str, Any]], expected_rate: float | None, warnings: list[str]
) -> dict[str, Any]:
    rated = [p for p in periods if p["food_cost_rate_percent"] is not None]
    if not rated:
        raise FoodCostError("所有周期的营业收入均为 0，无法计算食材成本率")
    rates = sorted(p["food_cost_rate_percent"] for p in rated)
    q1, q3 = _quantile(rates, 0.25), _quantile(rates, 0.75)
    iqr = q3 - q1
    upper = q3 + 1.5 * iqr
    total_revenue = sum(p["revenue"] for p in periods)
    total_food = sum(p["food_cost"] for p in periods)
    weighted = total_food / total_revenue * 100 if total_revenue > 0 else None

    anomalies = []
    for row in rated:
        reasons = []
        rate = row["food_cost_rate_percent"]
        if rate > upper:
            reasons.append(f"高于 IQR 上界 {upper:.2f}%")
        if expected_rate is not None and rate > expected_rate:
            reasons.append(f"高于用户提供的目标成本率 {expected_rate:.2f}%")
        row["is_anomaly"] = bool(reasons)
        row["anomaly_reasons"] = reasons
        if reasons:
            anomalies.append(
                {
                    "store": row["store"],
                    "period": row["period"],
                    "food_cost_rate_percent": rate,
                    "reasons": reasons,
                }
            )
    for row in periods:
        row.setdefault("is_anomaly", False)
        row.setdefault("anomaly_reasons", [])

    if len(rated) < 7:
        warnings.append(
            f"可计算周期只有 {len(rated)} 个（建议至少 7 个）：IQR 标记仅作初步提示，不作结论"
        )
    zero_rows = [p["period"] for p in periods if p["revenue"] == 0]
    if zero_rows:
        warnings.append("以下周期营业收入为 0，成本率未计算: " + ", ".join(zero_rows))

    has_theoretical = all(p["theoretical_food_cost"] is not None for p in rated)
    theoretical_total = (
        sum(p["theoretical_food_cost"] for p in rated) if has_theoretical else None
    )
    return {
        "input_periods": len(periods),
        "rated_periods": len(rated),
        "total_revenue": round(total_revenue, 2),
        "total_food_cost": round(total_food, 2),
        "weighted_food_cost_rate_percent": round(weighted, 4) if weighted else None,
        "mean_period_rate_percent": round(statistics.fmean(rates), 4),
        "median_period_rate_percent": round(statistics.median(rates), 4),
        "q1_rate_percent": round(q1, 4),
        "q3_rate_percent": round(q3, 4),
        "iqr_upper_percent": round(upper, 4),
        "iqr_reliable": len(rated) >= 7,
        "expected_rate_percent": expected_rate,
        "min_period": min(rated, key=lambda p: p["food_cost_rate_percent"]),
        "max_period": max(rated, key=lambda p: p["food_cost_rate_percent"]),
        "theoretical_food_cost_total": (
            round(theoretical_total, 2) if theoretical_total is not None else None
        ),
        "actual_minus_theoretical": (
            round(total_food - theoretical_total, 2)
            if theoretical_total is not None
            else None
        ),
        "zero_revenue_periods": zero_rows,
        "warnings": warnings,
        "anomalies": anomalies,
        "periods_detail": periods,
    }


def verify_output(summary: dict[str, Any], expected_periods: int) -> None:
    required = {
        "input_periods",
        "weighted_food_cost_rate_percent",
        "anomalies",
        "periods_detail",
    }
    if not required.issubset(summary):
        raise FoodCostError("输出 JSON 缺少必需字段")
    if len(summary["periods_detail"]) != expected_periods:
        raise FoodCostError("输出 JSON 的明细行数与输入汇总周期数不一致")


def main(argv: list[str] | None = None) -> int:
    parser = argparse.ArgumentParser(
        description="计算食材成本率（耗用/营业收入）并用 IQR 标记异常周期"
    )
    parser.add_argument("--input", required=True, help="输入 CSV/TSV/JSON 路径（由用户提供）")
    parser.add_argument("--output", required=True, help="输出 JSON 路径")
    parser.add_argument(
        "--expected-rate",
        type=float,
        default=None,
        help="用户已知的目标食材成本率百分比，如 32 表示 32%%；不提供则不做目标对比",
    )
    parser.add_argument("--detail-output", default=None, help="可选的明细 CSV 输出路径")
    args = parser.parse_args(argv)

    try:
        rows = load_rows(Path(args.input))
        periods, warnings = aggregate(rows)
        summary = summarize(periods, args.expected_rate, warnings)
    except FoodCostError as exc:
        print(f"error: {exc}", file=sys.stderr)
        return EXIT_INPUT_ERROR

    output_path = Path(args.output)
    try:
        output_path.parent.mkdir(parents=True, exist_ok=True)
        output_path.write_text(
            json.dumps(summary, ensure_ascii=False, indent=2), encoding="utf-8"
        )
        reloaded = json.loads(output_path.read_text(encoding="utf-8"))
        verify_output(reloaded, len(periods))
        if args.detail_output:
            detail_path = Path(args.detail_output)
            detail_path.parent.mkdir(parents=True, exist_ok=True)
            fields = [
                "store",
                "period",
                "revenue",
                "food_cost",
                "food_cost_rate_percent",
                "cost_source",
                "theoretical_food_cost",
                "is_anomaly",
            ]
            with detail_path.open("w", newline="", encoding="utf-8") as handle:
                writer = csv.DictWriter(handle, fieldnames=fields)
                writer.writeheader()
                for row in periods:
                    writer.writerow({field: row.get(field, "") for field in fields})
            lines = detail_path.read_text(encoding="utf-8").splitlines()
            if len(lines) != len(periods) + 1:
                raise FoodCostError("明细 CSV 行数与周期数不一致")
    except (OSError, FoodCostError, json.JSONDecodeError) as exc:
        print(f"error: 输出失败或验证失败: {exc}", file=sys.stderr)
        return EXIT_OUTPUT_ERROR

    print(
        f"OK: periods={summary['input_periods']} "
        f"weighted_rate={summary['weighted_food_cost_rate_percent']}% "
        f"anomalies={len(summary['anomalies'])} output={output_path}"
    )
    return EXIT_OK


if __name__ == "__main__":
    sys.exit(main())
