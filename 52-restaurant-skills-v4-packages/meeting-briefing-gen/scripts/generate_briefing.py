#!/usr/bin/env python3
"""Generate a store-manager meeting data briefing (Markdown) from a CSV.

Stdlib-only deterministic helper: validates required columns, aggregates
revenue/orders per store, computes weighted average ticket and
previous-period change when previous-period columns are present, flags
stores whose revenue drop reaches --alert-drop-pct, and writes a briefing
plus an optional JSON summary. It never invents store names, people,
targets or root causes.

Input CSV columns (English or Chinese headers both accepted):
  required: store/门店, date/日期, revenue/营业额, orders/订单数
  optional: complaints/投诉数, prev_revenue/上期营业额,
            prev_orders/上期订单数

Exit codes: 0 success; 2 invalid input data/arguments; 1 output failure.
"""
from __future__ import annotations

import argparse
import csv
import json
import sys
from collections import defaultdict
from pathlib import Path

HEADER_ALIASES = {
    "store": "store", "门店": "store", "店铺": "store", "门店名称": "store",
    "date": "date", "日期": "date",
    "revenue": "revenue", "营业额": "revenue", "收入": "revenue", "销售额": "revenue",
    "orders": "orders", "订单数": "orders", "单量": "orders", "订单量": "orders",
    "complaints": "complaints", "投诉数": "complaints", "投诉": "complaints",
    "prev_revenue": "prev_revenue", "上期营业额": "prev_revenue",
    "prev_orders": "prev_orders", "上期订单数": "prev_orders",
}
REQUIRED = ("store", "date", "revenue", "orders")


def parse_number(raw: str) -> float:
    cleaned = raw.strip().replace("¥", "").replace("￥", "").replace(",", "").replace("%", "")
    return float(cleaned)


def fail(message: str) -> int:
    print(f"error: {message}", file=sys.stderr)
    return 2


def main(argv: list[str] | None = None) -> int:
    parser = argparse.ArgumentParser(
        description="Generate a store-manager meeting data briefing (Markdown) from a CSV file."
    )
    parser.add_argument("--input", required=True, help="Input CSV path (store,date,revenue,orders,...)")
    parser.add_argument("--output", required=True, help="Output Markdown briefing path")
    parser.add_argument("--json-summary", default="", help="Optional output path for a JSON summary")
    parser.add_argument("--alert-drop-pct", type=float, default=10.0,
                        help="Flag stores whose revenue falls at least this %% vs previous period (default: 10)")
    args = parser.parse_args(argv)

    input_path = Path(args.input)
    if not input_path.is_file():
        return fail(f"input file not found: {input_path} (pass --input with an existing CSV; ask the user for the data file if missing)")

    try:
        with input_path.open(encoding="utf-8-sig", newline="") as fh:
            reader = csv.DictReader(fh)
            if not reader.fieldnames:
                return fail("input CSV has no header row")
            raw_headers = [h.strip() for h in reader.fieldnames if h and h.strip()]
            mapping: dict[str, str] = {}
            for raw in raw_headers:
                canonical = HEADER_ALIASES.get(raw) or HEADER_ALIASES.get(raw.lower())
                if canonical:
                    mapping[raw] = canonical
            present = set(mapping.values())
            missing = [c for c in REQUIRED if c not in present]
            if missing:
                return fail(
                    f"missing required column(s) {missing}; found headers {raw_headers}. "
                    "Ask the user to supply store/date/revenue/orders columns; do not guess them."
                )
            rows = list(reader)
    except OSError as exc:
        return fail(f"cannot read input file: {exc}")

    if not rows:
        return fail("input CSV contains no data rows")

    stores: dict[str, dict] = defaultdict(lambda: {
        "revenue": 0.0, "orders": 0.0, "complaints": 0.0, "has_complaints": False,
        "prev_revenue": 0.0, "prev_orders": 0.0, "has_prev": False, "days": set(), "rows": 0,
    })
    seen_keys: set[tuple[str, str]] = set()
    duplicates: list[str] = []
    errors: list[str] = []
    filled = 0
    total_cells = 0
    dates: list[str] = []

    for idx, row in enumerate(rows, start=2):  # CSV line 1 is the header
        record = {mapping[k]: (v or "").strip() for k, v in row.items() if k in mapping}
        if not any(record.values()):
            continue
        total_cells += len(REQUIRED)
        filled += sum(1 for c in REQUIRED if record.get(c))
        store = record.get("store", "")
        date = record.get("date", "")
        if not store or not date:
            errors.append(f"line {idx}: store/date must not be empty")
            continue
        numbers: dict[str, float] = {}
        bad = False
        for col in ("revenue", "orders", "complaints", "prev_revenue", "prev_orders"):
            raw_val = record.get(col, "")
            if raw_val == "":
                continue
            try:
                numbers[col] = parse_number(raw_val)
            except ValueError:
                errors.append(f"line {idx}: column {col} is not numeric: {raw_val!r}")
                bad = True
        if bad or "revenue" not in numbers or "orders" not in numbers:
            if "revenue" not in numbers and "orders" not in numbers and not bad:
                errors.append(f"line {idx}: revenue/orders must not be empty")
            continue

        key = (store, date)
        if key in seen_keys:
            duplicates.append(f"{store} {date}")
        seen_keys.add(key)

        agg = stores[store]
        agg["revenue"] += numbers["revenue"]
        agg["orders"] += numbers["orders"]
        agg["rows"] += 1
        agg["days"].add(date)
        dates.append(date)
        if "complaints" in numbers:
            agg["complaints"] += numbers["complaints"]
            agg["has_complaints"] = True
        if "prev_revenue" in numbers:
            agg["prev_revenue"] += numbers["prev_revenue"]
            agg["has_prev"] = True
        if "prev_orders" in numbers:
            agg["prev_orders"] += numbers["prev_orders"]

    if errors:
        return fail("invalid input data:\n  " + "\n  ".join(errors[:20]))
    if not stores:
        return fail("no usable data rows found")

    completeness = round(filled / total_cells * 100, 1) if total_cells else 0.0
    total_revenue = sum(s["revenue"] for s in stores.values())
    total_orders = sum(s["orders"] for s in stores.values())
    total_prev = sum(s["prev_revenue"] for s in stores.values() if s["has_prev"])
    has_prev_total = any(s["has_prev"] for s in stores.values())
    wow_total = ((total_revenue - total_prev) / total_prev * 100) if has_prev_total and total_prev else None
    avg_ticket = (total_revenue / total_orders) if total_orders else None

    alerts: list[str] = []
    warnings: list[str] = []
    if duplicates:
        warnings.append(f"duplicate store+date rows (counted as given, please confirm): {sorted(set(duplicates))[:10]}")
    distinct_dates = sorted(set(dates))
    if len(distinct_dates) < 7:
        warnings.append(f"only {len(distinct_dates)} distinct date(s) ({distinct_dates[0]}..{distinct_dates[-1]}); at least 7 days is recommended before drawing trend conclusions")
    if completeness < 95.0:
        warnings.append(f"required-field completeness is {completeness}%, below 95%")

    summary_stores = []
    for store, agg in sorted(stores.items(), key=lambda kv: kv[1]["revenue"], reverse=True):
        wow = None
        if agg["has_prev"] and agg["prev_revenue"]:
            wow = round((agg["revenue"] - agg["prev_revenue"]) / agg["prev_revenue"] * 100, 1)
            if wow <= -args.alert_drop_pct:
                alerts.append(
                    f"{store}: revenue {wow}% vs previous period "
                    f"({agg['prev_revenue']:.2f} -> {agg['revenue']:.2f}); flag for the meeting, root cause to be confirmed by the store"
                )
        summary_stores.append({
            "store": store,
            "revenue": round(agg["revenue"], 2),
            "orders": round(agg["orders"], 2),
            "avg_ticket": round(agg["revenue"] / agg["orders"], 2) if agg["orders"] else None,
            "prev_revenue": round(agg["prev_revenue"], 2) if agg["has_prev"] else None,
            "wow_revenue_pct": wow,
            "complaints": round(agg["complaints"], 2) if agg["has_complaints"] else None,
            "days": len(agg["days"]),
        })

    lines = [
        "# 店长会议关键数据简报", "",
        f"数据期间: {min(dates)} 至 {max(dates)}（{len(distinct_dates)} 天） · 门店数: {len(stores)}", "",
        "## 执行摘要", "",
        f"- 总营业额: {total_revenue:.2f}; 总订单数: {total_orders:.0f}; "
        f"加权客单价: {avg_ticket:.2f}" + ("" if avg_ticket is not None else "（无订单，无法计算）"),
    ]
    if wow_total is not None:
        lines.append(f"- 营业额环比: {wow_total:+.1f}%（上期 {total_prev:.2f}）")
    lines += [f"- 需关注门店: {len(alerts)} 家", "", "## 门店明细（按营业额降序）", "",
              "| 门店 | 营业额 | 订单数 | 客单价 | 上期营业额 | 环比 | 投诉数 | 天数 |",
              "|---|---|---|---|---|---|---|---|"]
    for s in summary_stores:
        wow_str = f"{s['wow_revenue_pct']:+.1f}%" if s['wow_revenue_pct'] is not None else "—"
        lines.append(
            f"| {s['store']} | {s['revenue']:.2f} | {s['orders']:.0f} | "
            f"{s['avg_ticket'] if s['avg_ticket'] is not None else '—'} | "
            f"{s['prev_revenue'] if s['prev_revenue'] is not None else '—'} | "
            f"{wow_str} | "
            f"{s['complaints'] if s['complaints'] is not None else '—'} | {s['days']} |"
        )
    lines += ["", "## 异常与需确认事项", ""]
    if alerts:
        lines += [f"- {a}" for a in alerts]
    else:
        lines.append("- 未发现达到环比提示阈值的门店（阈值不等于根因结论）。")
    lines += ["", "## 数据质量说明", "", f"- 必需字段完整性: {completeness}%（行数 {sum(s['rows'] for s in stores.values())}）"]
    lines += [f"- 警告: {w}" for w in warnings] or ["- 无额外警告。"]
    lines += ["", "## 行动清单（待会议填写，不预设责任人）", "",
              "| 门店 | 待确认问题 | 责任人 | 截止日期 | 验收标准 |",
              "|---|---|---|---|---|"]
    for a in alerts:
        store_name = a.split(":")[0]
        lines.append(f"| {store_name} | 环比下降原因待店长确认（先核对口径/天数/活动与天气等外部因素） | 待填 | 待填 | 待填 |")
    if not alerts:
        lines.append("| — | 无触发阈值的异常门店；如需跟进请在会议中补充 | 待填 | 待填 | 待填 |")
    lines += ["", "---",
              "注: 本简报由 scripts/generate_briefing.py 按同一口径聚合生成；环比为同门店上期对比，客单价为总营业额/总订单数（加权）。原因与行动须由门店在会议中确认后填写。", ""]

    output_path = Path(args.output)
    try:
        output_path.parent.mkdir(parents=True, exist_ok=True)
        output_path.write_text("\n".join(lines), encoding="utf-8")
    except OSError as exc:
        print(f"error: cannot write output briefing: {exc}", file=sys.stderr)
        return 1
    if not output_path.is_file() or output_path.stat().st_size == 0:
        print(f"error: output briefing was not created: {output_path}", file=sys.stderr)
        return 1

    summary = {
        "stores": summary_stores, "alerts": alerts, "warnings": warnings,
        "totals": {"revenue": round(total_revenue, 2), "orders": round(total_orders, 2),
                   "avg_ticket": round(avg_ticket, 2) if avg_ticket is not None else None,
                   "wow_revenue_pct": round(wow_total, 1) if wow_total is not None else None,
                   "completeness_pct": completeness, "days": distinct_dates},
    }
    if args.json_summary:
        summary_path = Path(args.json_summary)
        try:
            summary_path.parent.mkdir(parents=True, exist_ok=True)
            summary_path.write_text(json.dumps(summary, ensure_ascii=False, indent=2), encoding="utf-8")
        except OSError as exc:
            print(f"error: cannot write JSON summary: {exc}", file=sys.stderr)
            return 1

    print(f"briefing written: {output_path} ({len(stores)} stores, {len(alerts)} alert(s), "
          f"{len(warnings)} warning(s), completeness {completeness}%)")
    return 0


if __name__ == "__main__":
    sys.exit(main())
