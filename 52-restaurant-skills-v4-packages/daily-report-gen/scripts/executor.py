#!/usr/bin/env python3
"""Generate a restaurant manager daily report from CSV/JSON data.

Deterministic, stdlib-only (xlsx export additionally needs openpyxl).
Exit codes: 0 success, 2 input error (missing file/format/columns),
1 processing or output error.
"""
from __future__ import annotations

import argparse
import csv
import json
import sys
from pathlib import Path
from statistics import mean, median, quantiles

ALIASES = {
    "date": ["date", "日期", "营业日期"],
    "revenue": ["revenue", "营业额", "收入", "营业收入"],
    "orders": ["orders", "订单数", "订单量", "单数"],
    "customers": ["customers", "客流量", "客流", "用餐人次", "顾客数"],
    "staff": ["staff", "员工人数", "在岗人数", "人数"],
    "cost": ["cost", "食材成本", "成本"],
}
REQUIRED = ["date", "revenue", "orders", "customers"]
EXIT_OK, EXIT_PROCESS, EXIT_INPUT = 0, 1, 2


class InputError(Exception):
    pass


def _num(value):
    if value is None or str(value).strip() == "":
        return None
    text = str(value).strip().replace("¥", "").replace(",", "").rstrip("%")
    try:
        return float(text)
    except ValueError:
        return None


def _map_columns(columns):
    norm = {str(c).strip().lower(): c for c in columns}
    mapping = {}
    for canonical, aliases in ALIASES.items():
        for alias in aliases:
            if alias.lower() in norm:
                mapping[canonical] = norm[alias.lower()]
                break
    return mapping


def load_rows(path: Path):
    if not path.is_file():
        raise InputError(f"input file not found: {path}")
    suffix = path.suffix.lower()
    if suffix == ".csv":
        with path.open(encoding="utf-8-sig", newline="") as fh:
            reader = csv.DictReader(fh)
            if not reader.fieldnames:
                raise InputError("csv has no header row")
            raw = list(reader)
            columns = reader.fieldnames
    elif suffix == ".json":
        try:
            data = json.loads(path.read_text(encoding="utf-8-sig"))
        except (OSError, json.JSONDecodeError) as exc:
            raise InputError(f"invalid JSON input: {exc}") from exc
        if isinstance(data, dict):
            data = data.get("data") or data.get("records") or []
        if not isinstance(data, list) or not data:
            raise InputError("json input must be a non-empty list of records")
        raw = data
        columns = list(data[0].keys())
    else:
        raise InputError(f"unsupported input format '{suffix}'; use .csv or .json")
    if not raw:
        raise InputError("input contains no data rows")
    mapping = _map_columns(columns)
    missing = [c for c in REQUIRED if c not in mapping]
    if missing:
        raise InputError(
            f"missing required columns: {missing} (found: {list(columns)}); "
            "ask the user to supply them, do not estimate"
        )
    rows = []
    for rec in raw:
        row = {"date": str(rec.get(mapping["date"], "")).strip()}
        for canonical in ("revenue", "orders", "customers", "staff", "cost"):
            row[canonical] = _num(rec.get(mapping[canonical])) if canonical in mapping else None
        rows.append(row)
    rows.sort(key=lambda r: r["date"])
    return rows, mapping


def completeness(rows):
    cells = missing = 0
    for row in rows:
        for key in REQUIRED:
            cells += 1
            if row.get(key) in (None, ""):
                missing += 1
    return round((1 - missing / cells) * 100, 2) if cells else 0.0


def iqr_anomalies(rows, key="revenue"):
    values = [r[key] for r in rows if r[key] is not None]
    if len(values) < 4:
        return []
    q1, _, q3 = quantiles(values, n=4)
    spread = q3 - q1
    low, high = q1 - 1.5 * spread, q3 + 1.5 * spread
    return [
        {"date": r["date"], "field": key, "value": r[key],
         "lower": round(low, 2), "upper": round(high, 2)}
        for r in rows
        if r[key] is not None and (r[key] < low or r[key] > high)
    ]


def summarize(rows, store_name):
    rev = [r["revenue"] for r in rows if r["revenue"] is not None]
    orders = [r["orders"] for r in rows if r["orders"] is not None]
    customers = [r["customers"] for r in rows if r["customers"] is not None]
    total_revenue, total_orders = sum(rev), sum(orders)
    summary = {
        "store_name": store_name or "（未提供）",
        "date_from": rows[0]["date"],
        "date_to": rows[-1]["date"],
        "days": len(rows),
        "total_revenue": round(total_revenue, 2),
        "total_orders": round(total_orders, 2),
        "total_customers": round(sum(customers), 2),
        "avg_daily_revenue": round(mean(rev), 2) if rev else None,
        "avg_ticket_per_order": round(total_revenue / total_orders, 2) if total_orders else None,
        "revenue_per_customer": round(total_revenue / sum(customers), 2) if customers and sum(customers) else None,
        "completeness_pct": completeness(rows),
        "anomalies": iqr_anomalies(rows),
        "last_day_change": {},
        "has_staff": any(r.get("staff") is not None for r in rows),
        "has_cost": any(r.get("cost") is not None for r in rows),
    }
    if summary["has_staff"]:
        staff = [r["staff"] for r in rows if r.get("staff")]
        summary["revenue_per_staff_day"] = round(mean([rv / sv for rv, sv in
            zip(rev, [r["staff"] for r in rows if r.get("staff")])]), 2) if staff else None
    if len(rows) >= 2:
        prev, last = rows[-2], rows[-1]
        for key in ("revenue", "orders", "customers"):
            if prev.get(key) and last.get(key) is not None:
                summary["last_day_change"][key] = round((last[key] - prev[key]) / prev[key] * 100, 2)
    if summary["has_cost"]:
        cost = sum(r["cost"] for r in rows if r.get("cost") is not None)
        summary["gross_margin_pct"] = round((total_revenue - cost) / total_revenue * 100, 2) if total_revenue else None
    return summary


def hypotheses(summary):
    out = []
    change = summary.get("last_day_change", {})
    if change.get("orders", 0) <= -10:
        out.append("最后一日订单量明显下降：请店长核对当日促销、菜单结构、天气、缺货与排班缺口后再定根因。")
    if change.get("revenue", 0) <= -10 and change.get("orders", 0) > -10:
        out.append("营业额下降主要来自客单价：请核对套餐/折扣结构是否变化，不要直接归因为客流。")
    for a in summary.get("anomalies", []):
        out.append(f"异常日 {a['date']} 的 {a['field']}={a['value']} 超出 IQR 上下界 [{a['lower']}, {a['upper']}]，单独说明原因，不直接并入均值结论。")
    if summary["days"] < 7:
        out.append("数据不足 7 天：以下结论仅供参考，不作调菜单/促销定论。")
    return out


def render_markdown(rows, summary):
    lines = [
        f"# 店长日报 - {summary['store_name']}",
        "",
        f"- 日期范围：{summary['date_from']} 至 {summary['date_to']}（共 {summary['days']} 天）",
        f"- 数据完整性：{summary['completeness_pct']}%",
        "",
        "## 关键指标",
        "",
        "| 指标 | 值 |",
        "|---|---|",
        f"| 总营业额 | {summary['total_revenue']} |",
        f"| 总订单数 | {summary['total_orders']} |",
        f"| 总客流 | {summary['total_customers']} |",
        f"| 日均营业额 | {summary['avg_daily_revenue']} |",
        f"| 客单价（营业额/订单数） | {summary['avg_ticket_per_order']} |",
        f"| 每客营业额 | {summary['revenue_per_customer']} |",
    ]
    if "gross_margin_pct" in summary:
        lines.append(f"| 毛利率（有成本列时） | {summary['gross_margin_pct']}% |")
    else:
        lines.append("| 毛利率 | 未提供成本数据，不计算 |")
    if summary.get("last_day_change"):
        lines += ["", "## 最后一日环比", ""]
        for key, val in summary["last_day_change"].items():
            lines.append(f"- {key}: {val}%")
    lines += ["", "## 待核实假设", ""]
    hyps = hypotheses(summary)
    lines += [f"- {h}" for h in hyps] if hyps else ["- 无显著异常，仍需店长结合当日记录复核。"]
    lines += [
        "",
        "## 改进项（责任人/截止日待店长确认后回填）",
        "",
        "| 动作 | 责任人 | 截止日 | 验收标准 |",
        "|---|---|---|---|",
        "| 复盘异常日与最后一日波动，核对促销/缺货/排班记录 | 值班经理（待确认） | 次日班前会（待确认） | 形成缺口清单并同口径复算 |",
        "",
        "## 数据质量",
        "",
        f"- 完整性 {summary['completeness_pct']}%（阈值 95%）；缺失字段不以估算值填充。",
        "",
    ]
    return "\n".join(lines)


def write_xlsx(rows, summary, path: Path):
    try:
        from openpyxl import Workbook
    except ImportError as exc:
        raise RuntimeError("xlsx export requires openpyxl; install it or use --format md") from exc
    wb = Workbook()
    ws = wb.active
    ws.title = "执行摘要"
    ws.append(["指标", "值"])
    for key in ("store_name", "date_from", "date_to", "days", "total_revenue",
                "total_orders", "total_customers", "avg_ticket_per_order", "completeness_pct"):
        ws.append([key, summary.get(key)])
    ws2 = wb.create_sheet("原始数据")
    ws2.append(["date", "revenue", "orders", "customers", "staff", "cost"])
    for row in rows:
        ws2.append([row["date"], row["revenue"], row["orders"], row["customers"], row["staff"], row["cost"]])
    wb.save(path)


def verify(path: Path, kind: str):
    if not path.is_file() or path.stat().st_size == 0:
        raise RuntimeError(f"output verification failed (missing/empty): {path}")
    if kind == "md" and "# 店长日报" not in path.read_text(encoding="utf-8"):
        raise RuntimeError(f"output verification failed (bad markdown): {path}")
    if kind == "json":
        json.loads(path.read_text(encoding="utf-8"))


def main(argv=None):
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--input", required=True, help="input .csv or .json data file")
    parser.add_argument("--output-dir", required=True, help="directory for generated report")
    parser.add_argument("--store-name", default="", help="store name for the report title")
    parser.add_argument("--format", default="md", choices=["md", "json", "xlsx", "all"],
                        help="output format (default: md)")
    args = parser.parse_args(argv)
    try:
        rows, _ = load_rows(Path(args.input))
    except InputError as exc:
        print(f"error: {exc}", file=sys.stderr)
        return EXIT_INPUT
    summary = summarize(rows, args.store_name)
    out_dir = Path(args.output_dir)
    out_dir.mkdir(parents=True, exist_ok=True)
    formats = ["md", "json", "xlsx"] if args.format == "all" else [args.format]
    written = []
    try:
        for fmt in formats:
            if fmt == "md":
                path = out_dir / "daily_report.md"
                path.write_text(render_markdown(rows, summary), encoding="utf-8")
            elif fmt == "json":
                path = out_dir / "daily_report_summary.json"
                path.write_text(json.dumps(summary, ensure_ascii=False, indent=2), encoding="utf-8")
            else:
                path = out_dir / "daily_report.xlsx"
                write_xlsx(rows, summary, path)
            verify(path, fmt)
            written.append(str(path))
    except Exception as exc:  # noqa: BLE001 - explicit CLI exit code
        print(f"error: {exc}", file=sys.stderr)
        return EXIT_PROCESS
    print(json.dumps({"status": "ok", "outputs": written, "summary": summary},
                     ensure_ascii=False, indent=2))
    return EXIT_OK


if __name__ == "__main__":
    sys.exit(main())
