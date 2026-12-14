#!/usr/bin/env python3
"""新品上市后反馈分析（确定性计算）。

读取门店新品销售/反馈明细（CSV / JSON，或装有 openpyxl 时的 XLSX），
按产品计算销量、订单关联、客诉率、评分与前后半段趋势，检测日销量
异常值，并写出 JSON 汇总与 Markdown 报告，最后回读校验输出。

只使用标准库；XLSX 读取为可选增强（需要 openpyxl），缺失时明确报错，
不猜测、不静默降级。

退出码：
  0  成功且输出校验通过
  2  输入错误（文件缺失、字段缺失、数据无法解析、无有效行）
  3  输出写入或输出校验失败
"""
from __future__ import annotations

import argparse
import csv
import json
import statistics
import sys
from collections import defaultdict
from pathlib import Path

REQUIRED = ["date", "store", "product", "units_sold"]
OPTIONAL_NUMERIC = ["orders", "complaints", "rating", "revenue"]
ALIASES = {
    "日期": "date",
    "门店": "store",
    "店铺": "store",
    "产品": "product",
    "品名": "product",
    "商品": "product",
    "销量": "units_sold",
    "售出数量": "units_sold",
    "销售数量": "units_sold",
    "订单数": "orders",
    "投诉数": "complaints",
    "客诉数": "complaints",
    "评分": "rating",
    "营业额": "revenue",
    "销售额": "revenue",
}


class InputError(Exception):
    pass


def normalize_record(raw: dict) -> dict:
    out = {}
    for key, value in raw.items():
        canon = ALIASES.get(str(key).strip(), str(key).strip())
        out[canon] = value
    return out


def load_csv(path: Path) -> list[dict]:
    with path.open(newline="", encoding="utf-8-sig") as fh:
        reader = csv.DictReader(fh)
        if reader.fieldnames is None:
            raise InputError(f"CSV 无表头: {path}")
        return [normalize_record(r) for r in reader]


def load_json(path: Path) -> list[dict]:
    try:
        data = json.loads(path.read_text(encoding="utf-8-sig"))
    except json.JSONDecodeError as exc:
        raise InputError(f"JSON 无法解析: {exc}") from exc
    if isinstance(data, dict) and isinstance(data.get("records"), list):
        data = data["records"]
    if not isinstance(data, list) or not data or not isinstance(data[0], dict):
        raise InputError("JSON 应为记录数组，或含 records 数组的对象")
    return [normalize_record(r) for r in data]


def load_xlsx(path: Path) -> list[dict]:
    try:
        import openpyxl  # noqa: PLC0415
    except ImportError as exc:
        raise InputError("读取 XLSX 需要 openpyxl；请改用 CSV/JSON，或先安装 openpyxl") from exc
    wb = openpyxl.load_workbook(path, read_only=True, data_only=True)
    try:
        ws = wb.active
        rows = list(ws.iter_rows(values_only=True))
    finally:
        wb.close()
    if len(rows) < 2:
        raise InputError("XLSX 至少需要表头行和一行数据")
    header = [str(h).strip() if h is not None else "" for h in rows[0]]
    records = []
    for row in rows[1:]:
        if all(v is None for v in row):
            continue
        records.append(normalize_record(dict(zip(header, row))))
    return records


def load_input(path: Path) -> list[dict]:
    if not path.is_file():
        raise InputError(f"输入文件不存在: {path}")
    suffix = path.suffix.lower()
    if suffix == ".csv":
        records = load_csv(path)
    elif suffix == ".json":
        records = load_json(path)
    elif suffix in {".xlsx", ".xls"}:
        records = load_xlsx(path)
    else:
        raise InputError(f"不支持的输入格式: {suffix or '(无扩展名)'}，仅支持 .csv/.json/.xlsx")
    if not records:
        raise InputError("输入无数据行")
    return records


def parse_float(value, field: str, row_no: int) -> float:
    try:
        return float(value)
    except (TypeError, ValueError) as exc:
        raise InputError(f"第 {row_no} 行字段 {field} 不是数值: {value!r}") from exc


def validate_and_type(records: list[dict]) -> tuple[list[dict], list[str]]:
    columns = set()
    for rec in records:
        columns.update(rec.keys())
    missing = [c for c in REQUIRED if c not in columns]
    if missing:
        raise InputError(f"缺少必需字段: {', '.join(missing)}（必需: {', '.join(REQUIRED)}）")

    warnings: list[str] = []
    typed: list[dict] = []
    seen_keys: set[tuple] = set()
    duplicate_count = 0
    for idx, rec in enumerate(records, start=2):  # 数据行号（含表头）
        row: dict = {}
        for field in REQUIRED + OPTIONAL_NUMERIC:
            value = rec.get(field)
            if value is None or (isinstance(value, str) and value.strip() == ""):
                if field in REQUIRED:
                    raise InputError(f"第 {idx} 行必需字段 {field} 为空")
                continue
            if field in ("date", "store", "product"):
                row[field] = str(value).strip()
            else:
                row[field] = parse_float(value, field, idx)
        key = (row["date"], row["store"], row["product"])
        if key in seen_keys:
            duplicate_count += 1
        seen_keys.add(key)
        typed.append(row)
    if duplicate_count:
        warnings.append(f"发现 {duplicate_count} 行 (date, store, product) 重复键，请确认是否重复导出")
    return typed, warnings


def completeness(records: list[dict], columns: list[str]) -> dict:
    total = len(records)
    result = {}
    for col in columns:
        present = sum(1 for r in records if r.get(col) not in (None, ""))
        result[col] = round(present / total * 100, 2) if total else 0.0
    return result


def iqr_outliers(dates: list[str], totals: list[float]) -> list[dict]:
    if len(totals) < 4:
        return []
    ordered = sorted(totals)
    def quantile(p: float) -> float:
        pos = p * (len(ordered) - 1)
        lo = int(pos)
        hi = min(lo + 1, len(ordered) - 1)
        frac = pos - lo
        return ordered[lo] * (1 - frac) + ordered[hi] * frac

    q1, q3 = quantile(0.25), quantile(0.75)
    iqr = q3 - q1
    if iqr == 0:
        return []
    low, high = q1 - 1.5 * iqr, q3 + 1.5 * iqr
    return [
        {"date": d, "daily_units": t}
        for d, t in zip(dates, totals)
        if t < low or t > high
    ]


def summarize(records: list[dict], warnings: list[str], min_days: int) -> dict:
    by_product: dict[str, list[dict]] = defaultdict(list)
    for rec in records:
        by_product[rec["product"]].append(rec)

    products = {}
    for product in sorted(by_product):
        rows = by_product[product]
        daily: dict[str, float] = defaultdict(float)
        for r in rows:
            daily[r["date"]] += r["units_sold"]
        dates = sorted(daily)
        totals = [daily[d] for d in dates]
        total_units = sum(r["units_sold"] for r in rows)

        half = len(dates) // 2
        trend_pct = None
        if half >= 1 and len(dates) >= 2:
            first = statistics.fmean(totals[:half]) if half else 0.0
            second = statistics.fmean(totals[half:])
            if first:
                trend_pct = round((second - first) / first * 100, 2)

        metrics: dict = {
            "rows": len(rows),
            "stores": sorted({r["store"] for r in rows}),
            "distinct_dates": len(dates),
            "date_range": [dates[0], dates[-1]] if dates else [],
            "total_units_sold": round(total_units, 2),
            "avg_daily_units": round(total_units / len(dates), 2) if dates else 0.0,
            "second_half_vs_first_half_change_pct": trend_pct,
            "daily_outliers_iqr": iqr_outliers(dates, totals),
        }
        if any("orders" in r for r in rows):
            total_orders = sum(r.get("orders", 0.0) for r in rows)
            metrics["total_orders"] = round(total_orders, 2)
            metrics["units_per_order"] = round(total_units / total_orders, 4) if total_orders else None
        if any("complaints" in r for r in rows):
            total_complaints = sum(r.get("complaints", 0.0) for r in rows)
            metrics["total_complaints"] = round(total_complaints, 2)
            metrics["complaints_per_100_units"] = (
                round(total_complaints / total_units * 100, 4) if total_units else None
            )
        rated = [r for r in rows if "rating" in r]
        if rated:
            metrics["mean_rating"] = round(statistics.fmean(r["rating"] for r in rated), 4)
            weight = sum(r["units_sold"] for r in rated)
            metrics["units_weighted_mean_rating"] = (
                round(sum(r["rating"] * r["units_sold"] for r in rated) / weight, 4) if weight else None
            )
            metrics["rated_rows"] = len(rated)
        if any("revenue" in r for r in rows):
            metrics["total_revenue"] = round(sum(r.get("revenue", 0.0) for r in rows), 2)

        notes = []
        if len(dates) < min_days:
            notes.append(f"观察期仅 {len(dates)} 天（阈值 {min_days} 天），只能作初步判断")
        if len(metrics["stores"]) == 1:
            notes.append("仅 1 家门店数据，不能代表多店表现")
        if metrics["daily_outliers_iqr"]:
            notes.append("存在日销量异常值；先核对促销、断货、天气与星期因素，不要直接删行")
        metrics["notes"] = notes
        products[product] = metrics

    present_optional = [c for c in OPTIONAL_NUMERIC if any(c in r for r in records)]
    return {
        "input_rows": len(records),
        "columns_present": sorted({k for r in records for k in r}),
        "completeness_pct": completeness(records, REQUIRED + present_optional),
        "date_range": [
            min(r["date"] for r in records),
            max(r["date"] for r in records),
        ],
        "warnings": warnings,
        "products": products,
    }


def render_markdown(summary: dict, source_name: str) -> str:
    lines = [
        "# 新品上市后反馈分析（脚本计算）",
        "",
        f"- 数据来源: `{source_name}`",
        f"- 数据范围: {summary['date_range'][0]} 至 {summary['date_range'][1]}，共 {summary['input_rows']} 行",
        "",
        "## 按产品汇总",
        "",
        "| 产品 | 门店数 | 天数 | 总销量 | 日均销量 | 后半段vs前半段 | 客诉/百件 | 均评分 |",
        "|---|---:|---:|---:|---:|---:|---:|---:|",
    ]
    for name, m in summary["products"].items():
        trend = m["second_half_vs_first_half_change_pct"]
        lines.append(
            "| {name} | {stores} | {days} | {units} | {avg} | {trend} | {comp} | {rating} |".format(
                name=name,
                stores=len(m["stores"]),
                days=m["distinct_dates"],
                units=m["total_units_sold"],
                avg=m["avg_daily_units"],
                trend=("—" if trend is None else f"{trend}%"),
                comp=m.get("complaints_per_100_units", "—"),
                rating=m.get("mean_rating", "—"),
            )
        )
    lines += ["", "## 提示与异常", ""]
    notes_all = list(summary["warnings"])
    for name, m in summary["products"].items():
        for note in m["notes"]:
            notes_all.append(f"{name}: {note}")
        for out in m["daily_outliers_iqr"]:
            notes_all.append(f"{name}: {out['date']} 日销量 {out['daily_units']} 为 IQR 异常值")
    if notes_all:
        lines.extend(f"- {n}" for n in notes_all)
    else:
        lines.append("- 未发现数据层面的明显提示（仍需结合定性反馈与门店背景判断）。")
    lines += [
        "",
        "## 下一步（供分析者填写）",
        "",
        "- 结论（保留/调整/下架/扩大铺货）及依据:",
        "- 短期动作、负责人、期限与验证指标:",
        "- 需向门店核实的原因（促销、断货、口味、出品速度等）:",
        "",
    ]
    return "\n".join(lines)


def main(argv: list[str] | None = None) -> int:
    parser = argparse.ArgumentParser(description="新品上市后反馈分析：按产品汇总销量、客诉、评分与趋势，输出 JSON 与 Markdown 报告。")
    parser.add_argument("--input", required=True, help="输入文件路径，支持 .csv/.json/.xlsx（必需列见 SKILL.md）")
    parser.add_argument("--output-dir", default="output", help="输出目录，默认 output（相对路径）")
    parser.add_argument("--min-days", type=int, default=7, help="初步判断的最低观察天数，默认 7")
    args = parser.parse_args(argv)

    try:
        records = load_input(Path(args.input))
        typed, warnings = validate_and_type(records)
    except InputError as exc:
        print(f"error: {exc}", file=sys.stderr)
        return 2

    summary = summarize(typed, warnings, args.min_days)
    summary["source_file"] = Path(args.input).name

    out_dir = Path(args.output_dir)
    try:
        out_dir.mkdir(parents=True, exist_ok=True)
        json_path = out_dir / "feedback_summary.json"
        md_path = out_dir / "feedback_report.md"
        json_path.write_text(
            json.dumps(summary, ensure_ascii=False, indent=2) + "\n", encoding="utf-8"
        )
        md_path.write_text(render_markdown(summary, Path(args.input).name), encoding="utf-8")
    except OSError as exc:
        print(f"error: 写入输出失败: {exc}", file=sys.stderr)
        return 3

    # 输出校验：回读 JSON 且行数/产品数与内存汇总一致，Markdown 非空。
    try:
        reloaded = json.loads(json_path.read_text(encoding="utf-8"))
        assert reloaded["input_rows"] == summary["input_rows"], "JSON 行数不一致"
        assert set(reloaded["products"]) == set(summary["products"]), "JSON 产品集合不一致"
        assert md_path.stat().st_size > 0, "Markdown 报告为空"
    except (OSError, ValueError, KeyError, AssertionError) as exc:
        print(f"error: 输出校验失败: {exc}", file=sys.stderr)
        return 3

    print(f"rows={summary['input_rows']} products={len(summary['products'])}")
    print(f"json={json_path.as_posix()}")
    print(f"report={md_path.as_posix()}")
    return 0


if __name__ == "__main__":
    sys.exit(main())
