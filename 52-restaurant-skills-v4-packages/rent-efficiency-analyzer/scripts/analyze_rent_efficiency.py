#!/usr/bin/env python3
"""Analyze restaurant rent vs sales-per-sqm (坪效) from a CSV file.

Standard-library only. Reads one row per store per period with revenue,
business area and rent for the same period, computes per-store sales per
sqm, rent per sqm, rent-to-revenue ratio and revenue per rent yuan, flags
relatively high-rent / low-efficiency stores within the submitted sample,
and optionally works out the revenue needed to hit a user-supplied target
rent-to-revenue ratio. It never invents an industry benchmark: relative
flags use quartiles of the submitted sample itself.

Exit codes: 0 = success, 2 = input/validation error, 1 = output error.
"""
from __future__ import annotations

import argparse
import csv
import json
import math
import statistics
import sys
from pathlib import Path

# Canonical field -> accepted header spellings (compared lower-cased, spaces removed).
ALIASES = {
    "store_id": ("store_id", "store", "门店编号", "门店id", "门店"),
    "period": ("period", "month", "期间", "月份", "日期", "date"),
    "revenue": ("revenue", "sales", "营业额", "营收", "销售额", "收入"),
    "area_sqm": ("area_sqm", "area", "营业面积", "经营面积", "面积"),
    "rent": ("rent", "monthly_rent", "租金", "月租金"),
}
REQUIRED = ("store_id", "revenue", "area_sqm", "rent")


def fail(message: str) -> int:
    print(f"error: {message}", file=sys.stderr)
    return 2


def parse_number(raw: str, field: str, line_no: int, errors: list[str]) -> float | None:
    text = (raw or "").strip().replace(",", "")
    if not text:
        errors.append(f"第 {line_no} 行字段 {field} 为空")
        return None
    try:
        return float(text)
    except ValueError:
        errors.append(f"第 {line_no} 行字段 {field} 不是数字: {raw!r}")
        return None


def quantile(sorted_values: list[float], q: float) -> float:
    if not sorted_values:
        return float("nan")
    if len(sorted_values) == 1:
        return sorted_values[0]
    pos = q * (len(sorted_values) - 1)
    lo = int(math.floor(pos))
    hi = int(math.ceil(pos))
    if lo == hi:
        return sorted_values[lo]
    frac = pos - lo
    return sorted_values[lo] * (1 - frac) + sorted_values[hi] * frac


def pearson(xs: list[float], ys: list[float]) -> float | None:
    if len(xs) < 3:
        return None
    mx, my = statistics.fmean(xs), statistics.fmean(ys)
    num = sum((x - mx) * (y - my) for x, y in zip(xs, ys))
    den_x = sum((x - mx) ** 2 for x in xs)
    den_y = sum((y - my) ** 2 for y in ys)
    if den_x == 0 or den_y == 0:
        return None
    return num / math.sqrt(den_x * den_y)


def load_rows(path: Path) -> tuple[list[dict], list[str], list[str]]:
    """Return (rows, errors, warnings). Each row carries derived per-row metrics."""
    errors: list[str] = []
    warnings: list[str] = []
    rows: list[dict] = []

    with path.open("r", encoding="utf-8-sig", newline="") as fh:
        reader = csv.DictReader(fh)
        if not reader.fieldnames:
            return [], ["输入文件没有表头"], warnings
        header_map: dict[str, str] = {}
        for original in reader.fieldnames:
            key = (original or "").strip().lower().replace(" ", "")
            for canonical, spellings in ALIASES.items():
                if key in spellings and canonical not in header_map:
                    header_map[canonical] = original
        missing = [f for f in REQUIRED if f not in header_map]
        if missing:
            return [], [f"缺少必需列 {missing}（可用别名见 --help 或 references/formulas.md）"], warnings
        if "period" not in header_map:
            warnings.append("未提供期间列，按单期数据处理，季节性未被覆盖")

        seen: set[tuple[str, str]] = set()
        for idx, raw in enumerate(reader, start=2):
            if raw is None or all(not (v or "").strip() for v in raw.values()):
                continue
            store = (raw.get(header_map["store_id"]) or "").strip()
            period = (raw.get(header_map["period"]) or "").strip() if "period" in header_map else ""
            if not store:
                errors.append(f"第 {idx} 行门店编号为空")
                continue
            key = (store, period)
            if period and key in seen:
                errors.append(f"门店 {store} 在期间 {period} 重复出现（第 {idx} 行），请合并或更正后重试")
                continue
            seen.add(key)

            revenue = parse_number(raw.get(header_map["revenue"]), "revenue", idx, errors)
            area = parse_number(raw.get(header_map["area_sqm"]), "area_sqm", idx, errors)
            rent = parse_number(raw.get(header_map["rent"]), "rent", idx, errors)
            if revenue is None or area is None or rent is None:
                continue
            if area <= 0:
                errors.append(f"第 {idx} 行营业面积必须大于 0（门店 {store}）")
                continue
            if revenue < 0 or rent < 0:
                errors.append(f"第 {idx} 行营业额与租金不得为负数（门店 {store}）")
                continue
            if revenue == 0:
                warnings.append(f"门店 {store} 期间 {period or '单期'} 营业额为 0，租金收入比无意义，已保留坪效但单独标记")
            rows.append({
                "store_id": store,
                "period": period,
                "revenue": revenue,
                "area_sqm": area,
                "rent": rent,
                "sales_per_sqm": revenue / area,
                "rent_per_sqm": rent / area,
            })

    if not rows and not errors:
        errors.append("输入文件中没有可分析的数据行")
    return rows, errors, warnings


def analyze(rows: list[dict], warnings: list[str], target_ratio: float | None) -> dict:
    by_store: dict[str, list[dict]] = {}
    for row in rows:
        by_store.setdefault(row["store_id"], []).append(row)

    stores: list[dict] = []
    for store_id in sorted(by_store):
        items = by_store[store_id]
        total_revenue = sum(r["revenue"] for r in items)
        total_rent = sum(r["rent"] for r in items)
        areas = [r["area_sqm"] for r in items]
        area_median = statistics.median(areas)
        if max(areas) / min(areas) > 1.01:
            warnings.append(
                f"门店 {store_id} 各期营业面积不一致（{min(areas):g}–{max(areas):g} 平方米），"
                "汇总按各期面积分别计算后取平均，请确认面积口径是否含非营业区"
            )
        if total_rent == 0:
            warnings.append(f"门店 {store_id} 租金为 0，请确认是否免租期或自营物业，勿直接与付费租金门店横向对比")
        if len({r["period"] for r in items}) < 2:
            warnings.append(f"门店 {store_id} 只有单期数据，单期结论不能代表季节性表现")

        entry = {
            "store_id": store_id,
            "periods": sum(1 for r in items if r["period"]) or len(items),
            "total_revenue": round(total_revenue, 2),
            "total_rent": round(total_rent, 2),
            "area_sqm_median": round(area_median, 2),
            "avg_sales_per_sqm": round(statistics.fmean(r["sales_per_sqm"] for r in items), 2),
            "avg_rent_per_sqm": round(statistics.fmean(r["rent_per_sqm"] for r in items), 2),
            "rent_to_revenue_pct": round(total_rent / total_revenue * 100, 2) if total_revenue > 0 else None,
            "revenue_per_rent_yuan": round(total_revenue / total_rent, 2) if total_rent > 0 else None,
        }
        if target_ratio:
            required_revenue = (total_rent / len(items)) / target_ratio
            entry["required_revenue_per_period_at_target"] = round(required_revenue, 2)
            entry["required_sales_per_sqm_at_target"] = round(required_revenue / area_median, 2)
            entry["target_rent_to_revenue_pct"] = round(target_ratio * 100, 2)
        stores.append(entry)

    flags: list[dict] = []
    if len(stores) >= 4:
        ratios = sorted(s["rent_to_revenue_pct"] for s in stores if s["rent_to_revenue_pct"] is not None)
        sales = sorted(s["avg_sales_per_sqm"] for s in stores)
        q3_ratio = quantile(ratios, 0.75)
        median_sales = quantile(sales, 0.5)
        q1_sales = quantile(sales, 0.25)
        for s in stores:
            if (s["rent_to_revenue_pct"] is not None and s["rent_to_revenue_pct"] >= q3_ratio
                    and s["avg_sales_per_sqm"] <= median_sales):
                flags.append({
                    "store_id": s["store_id"],
                    "type": "high_rent_low_efficiency",
                    "detail": (
                        f"租金收入比 {s['rent_to_revenue_pct']}% 处于样本上四分位（>={round(q3_ratio, 2)}%），"
                        f"而坪效 {s['avg_sales_per_sqm']} 不高于样本中位数 {round(median_sales, 2)}"
                    ),
                })
            elif s["avg_sales_per_sqm"] <= q1_sales:
                flags.append({
                    "store_id": s["store_id"],
                    "type": "low_sales_per_sqm",
                    "detail": f"坪效 {s['avg_sales_per_sqm']} 处于样本下四分位（<={round(q1_sales, 2)}）",
                })

    if target_ratio:
        for s in stores:
            ratio = s["rent_to_revenue_pct"]
            if ratio is not None and ratio > target_ratio * 100:
                flags.append({
                    "store_id": s["store_id"],
                    "type": "above_target_rent_ratio",
                    "detail": (
                        f"租金收入比 {ratio}% 高于用户给定目标 {round(target_ratio * 100, 2)}%，"
                        f"单期需营收约 {s['required_revenue_per_period_at_target']} 才能达标"
                    ),
                })

    corr = pearson([r["rent_per_sqm"] for r in rows], [r["sales_per_sqm"] for r in rows])

    return {
        "rows_used": len(rows),
        "stores": stores,
        "flags": flags,
        "correlation": (
            {"n": len(rows), "rent_per_sqm_vs_sales_per_sqm": round(corr, 3)}
            if corr is not None else None
        ),
        "warnings": warnings,
        "notes": [
            "租金与营业额必须为同一期间口径；面积须统一为营业面积。",
            "相对高低为样本内分位判断，不是行业Benchmark，也不证明租金导致坪效变化。",
        ],
    }


def write_outputs(result: dict, output_json: Path, summary_csv: Path | None) -> int:
    try:
        output_json.parent.mkdir(parents=True, exist_ok=True)
        output_json.write_text(json.dumps(result, ensure_ascii=False, indent=2) + "\n", encoding="utf-8")
        reread = json.loads(output_json.read_text(encoding="utf-8"))
        if output_json.stat().st_size == 0 or len(reread.get("stores", [])) != len(result["stores"]):
            print("error: 输出 JSON 回读验证失败", file=sys.stderr)
            return 1

        if summary_csv:
            summary_csv.parent.mkdir(parents=True, exist_ok=True)
            fields = list(result["stores"][0].keys()) if result["stores"] else ["store_id"]
            with summary_csv.open("w", encoding="utf-8-sig", newline="") as fh:
                writer = csv.DictWriter(fh, fieldnames=fields)
                writer.writeheader()
                writer.writerows(result["stores"])
            if summary_csv.stat().st_size == 0:
                print("error: 输出 CSV 为空", file=sys.stderr)
                return 1
    except OSError as exc:
        print(f"error: 写入输出失败: {exc}", file=sys.stderr)
        return 1
    return 0


def main(argv: list[str] | None = None) -> int:
    parser = argparse.ArgumentParser(
        description="分析餐饮门店租金与坪效关系（标准库实现，无第三方依赖）。",
        epilog="必需列: store_id/revenue/area_sqm/rent（支持中文别名，见 ALIASES）；"
               "period 可选。退出码: 0 成功, 2 输入错误, 1 输出错误。",
    )
    parser.add_argument("--input", required=True, help="输入 CSV 路径，如 evals/fixtures/sample_stores.csv")
    parser.add_argument("--output", required=True, help="输出 JSON 路径")
    parser.add_argument("--summary-csv", default=None, help="同时输出门店汇总 CSV 路径（可选）")
    parser.add_argument("--target-rent-ratio", type=float, default=None,
                        help="用户给定的目标租金收入比，如 0.15 表示 15%%；不给定则不做达标测算")
    args = parser.parse_args(argv)

    if args.target_rent_ratio is not None and not (0 < args.target_rent_ratio < 1):
        return fail("--target-rent-ratio 必须在 (0, 1) 之间，如 0.15")

    input_path = Path(args.input)
    if not input_path.is_file():
        return fail(f"输入文件不存在: {args.input}（不要猜路径，请向用户确认文件位置）")

    rows, errors, warnings = load_rows(input_path)
    if errors:
        for err in errors:
            print(f"error: {err}", file=sys.stderr)
        return 2

    result = analyze(rows, warnings, args.target_rent_ratio)
    return write_outputs(result, Path(args.output), Path(args.summary_csv) if args.summary_csv else None)


if __name__ == "__main__":
    sys.exit(main())
