#!/usr/bin/env python3
"""Compute yearly aggregates for the yearly achievement reporter.

Usage:
    python scripts/executor.py --input monthly.csv --output-dir out/
    python scripts/executor.py --input monthly.csv --output-dir out/ \
        --store-name "My Store" --prior-year last_year.csv

Writes a Markdown report, a metrics CSV and a summary JSON into --output-dir,
then re-reads them to verify. Rates are always weighted (totals first, then
the ratio); no root cause is invented -- anomaly months are listed for the
store to explain. Standard library only; paths come from the command line.

Exit codes: 0 = success, 2 = input/validation problem, 3 = output failure.
"""

import sys

sys.dont_write_bytecode = True

import argparse
import csv
import json
import statistics
import sys as _sys
from pathlib import Path

_script_dir = str(Path(__file__).resolve().parent)
if _script_dir not in _sys.path:
    _sys.path.insert(0, _script_dir)
import config  # noqa: E402
from validator import validate_csv, public_result  # noqa: E402


def _ratio(numerator, denominator):
    if numerator is None or denominator is None or denominator == 0:
        return None
    return numerator / denominator


def _change_pct(current, previous):
    if current is None or previous is None or previous == 0:
        return None
    return (current - previous) / previous * 100


def _r2(value):
    return None if value is None else round(value, 2)


def compute_metrics(records, prior_records=None):
    records = sorted(records, key=lambda r: r["month"])
    total_revenue = sum(r["revenue"] for r in records)
    total_orders = sum(r["orders"] for r in records)
    total_customers = sum(r["customers"] for r in records)
    total_food = sum(r["food_cost"] for r in records)

    monthly = []
    for r in records:
        monthly.append(
            {
                "month": r["month"],
                "revenue": _r2(r["revenue"]),
                "orders": r["orders"],
                "customers": r["customers"],
                "food_cost": _r2(r["food_cost"]),
                "avg_ticket": _r2(_ratio(r["revenue"], r["orders"])),
                "gross_margin_rate": _r2(
                    None
                    if r["revenue"] == 0
                    else (r["revenue"] - r["food_cost"]) / r["revenue"] * 100
                ),
            }
        )

    quarters = {}
    for r in records:
        month_num = int(r["month"][5:7])
        label = f"Q{(month_num - 1) // 3 + 1}"
        bucket = quarters.setdefault(label, {"revenue": 0.0, "months": []})
        bucket["revenue"] += r["revenue"]
        bucket["months"].append(r["month"])
    quarter_list = [
        {
            "quarter": label,
            "revenue": _r2(bucket["revenue"]),
            "months": bucket["months"],
            "complete": len(bucket["months"]) == 3,
        }
        for label, bucket in sorted(quarters.items())
    ]

    anomalies = []
    if len(records) >= 4:
        values = [r["revenue"] for r in records]
        q1, _, q3 = statistics.quantiles(values, n=4)
        iqr = q3 - q1
        lower, upper = q1 - 1.5 * iqr, q3 + 1.5 * iqr
        for r in records:
            if r["revenue"] < lower or r["revenue"] > upper:
                anomalies.append(
                    {
                        "month": r["month"],
                        "revenue": _r2(r["revenue"]),
                        "lower_bound": _r2(lower),
                        "upper_bound": _r2(upper),
                    }
                )

    def _all_present(col):
        return all(r.get(col) is not None for r in records)

    labor_rate = None
    if _all_present("labor_cost") and total_revenue:
        labor_rate = _r2(sum(r["labor_cost"] for r in records) / total_revenue * 100)
    revenue_per_staff = None
    if _all_present("staff_count"):
        avg_staff = statistics.mean(r["staff_count"] for r in records)
        revenue_per_staff = _r2(_ratio(total_revenue, avg_staff))
    revenue_per_sqm = None
    if _all_present("area_sqm") and records[-1]["area_sqm"]:
        revenue_per_sqm = _r2(total_revenue / records[-1]["area_sqm"])
    total_complaints = (
        sum(r["complaints"] for r in records) if _all_present("complaints") else None
    )

    yoy = None
    if prior_records:
        prior_by_mm = {r["month"][5:7]: r for r in prior_records}
        common = [r for r in records if r["month"][5:7] in prior_by_mm]
        if common:
            cur_rev = sum(r["revenue"] for r in common)
            prev_rev = sum(prior_by_mm[r["month"][5:7]]["revenue"] for r in common)
            cur_ord = sum(r["orders"] for r in common)
            prev_ord = sum(prior_by_mm[r["month"][5:7]]["orders"] for r in common)
            yoy = {
                "common_months": [r["month"] for r in common],
                "revenue_change_pct": _r2(_change_pct(cur_rev, prev_rev)),
                "orders_change_pct": _r2(_change_pct(cur_ord, prev_ord)),
                "note": "totals cover only the months present in both years",
            }

    best = max(records, key=lambda r: r["revenue"])
    worst = min(records, key=lambda r: r["revenue"])
    metrics = {
        "months_covered": len(records),
        "first_month": records[0]["month"],
        "last_month": records[-1]["month"],
        "total_revenue": _r2(total_revenue),
        "total_orders": total_orders,
        "total_customers": total_customers,
        "total_food_cost": _r2(total_food),
        "avg_ticket_weighted": _r2(_ratio(total_revenue, total_orders)),
        "revenue_per_customer": _r2(_ratio(total_revenue, total_customers)),
        "gross_margin_rate": _r2(_ratio(total_revenue - total_food, total_revenue) * 100
                                 if total_revenue else None),
        "labor_cost_rate": labor_rate,
        "revenue_per_staff": revenue_per_staff,
        "revenue_per_sqm_latest_area": revenue_per_sqm,
        "total_complaints": total_complaints,
        "best_month": {"month": best["month"], "revenue": _r2(best["revenue"])},
        "worst_month": {"month": worst["month"], "revenue": _r2(worst["revenue"])},
    }
    return {
        "metrics": metrics,
        "monthly": monthly,
        "quarters": quarter_list,
        "anomalies": anomalies,
        "yoy": yoy,
    }


def _metric_rows(computed):
    m = computed["metrics"]
    rows = [
        ("total_revenue", "全年营业额", m["total_revenue"], "元", "各月营业额之和"),
        ("total_orders", "全年订单数", m["total_orders"], "单", "各月订单数之和"),
        ("total_customers", "全年顾客数", m["total_customers"], "人", "各月顾客数之和"),
        ("total_food_cost", "全年食材成本", m["total_food_cost"], "元", "各月食材成本之和"),
        ("avg_ticket_weighted", "客单价（加权）", m["avg_ticket_weighted"], "元/单",
         "全年营业额 / 全年订单数"),
        ("revenue_per_customer", "人均消费（加权）", m["revenue_per_customer"], "元/人",
         "全年营业额 / 全年顾客数"),
        ("gross_margin_rate", "食材毛利率", m["gross_margin_rate"], "%",
         "(全年营业额 - 全年食材成本) / 全年营业额"),
        ("labor_cost_rate", "人工成本率", m["labor_cost_rate"], "%",
         "全年人工成本 / 全年营业额；缺列时暂缺"),
        ("revenue_per_staff", "人效（按月均人数）", m["revenue_per_staff"], "元/人",
         "全年营业额 / 月均员工人数；缺列时暂缺"),
        ("revenue_per_sqm_latest_area", "坪效（全年/最新面积）", m["revenue_per_sqm_latest_area"],
         "元/平方米", "全年营业额 / 最新月份营业面积；缺列时暂缺"),
        ("total_complaints", "全年客诉数", m["total_complaints"], "件", "各月客诉之和；缺列时暂缺"),
    ]
    if computed["yoy"]:
        rows.append(
            ("yoy_revenue_change_pct", "营业额同比（共同月份）",
             computed["yoy"]["revenue_change_pct"], "%", computed["yoy"]["note"])
        )
    return rows


def _fmt(value, unit=""):
    if value is None:
        return "暂缺"
    text = f"{value:,.2f}" if isinstance(value, float) else str(value)
    return f"{text} {unit}".strip()


def build_report(store_name, computed, validation):
    m = computed["metrics"]
    lines = []
    lines.append(f"# 年度运营总结报告 - {store_name}")
    lines.append("")
    lines.append("## 范围与口径")
    lines.append("")
    lines.append(f"- 门店/范围：{store_name}")
    lines.append(f"- 数据月份：{m['first_month']} 至 {m['last_month']}，共 {m['months_covered']} 个月")
    lines.append(f"- 来源文件：{validation['input']}")
    lines.append(f"- 必需字段完整性：{validation['completeness']}%")
    lines.append("- 比率类指标按全年汇总分子分母加权计算，不使用月度均值简单平均。")
    lines.append("")
    lines.append("## 执行摘要")
    lines.append("")
    lines.append(f"- 全年营业额 {_fmt(m['total_revenue'], '元')}，订单 {_fmt(m['total_orders'], '单')}，顾客 {_fmt(m['total_customers'], '人')}。")
    lines.append(f"- 客单价（加权）{_fmt(m['avg_ticket_weighted'], '元/单')}，食材毛利率 {_fmt(m['gross_margin_rate'], '%')}。")
    lines.append(f"- 最佳月份 {m['best_month']['month']}（{_fmt(m['best_month']['revenue'], '元')}）；最低月份 {m['worst_month']['month']}（{_fmt(m['worst_month']['revenue'], '元')}）。")
    if computed["yoy"]:
        lines.append(
            f"- 同比（共同月份 {len(computed['yoy']['common_months'])} 个）：营业额 "
            f"{_fmt(computed['yoy']['revenue_change_pct'], '%')}，订单 {_fmt(computed['yoy']['orders_change_pct'], '%')}。"
        )
    else:
        lines.append("- 同比：暂缺（未提供上年同口径数据），待补上年 CSV 后计算。")
    lines.append("")
    lines.append("## 核心指标")
    lines.append("")
    lines.append("| 指标 | 数值 | 单位 | 口径 |")
    lines.append("|---|---|---|---|")
    for _, label, value, unit, note in _metric_rows(computed):
        lines.append(f"| {label} | {_fmt(value)} | {unit} | {note} |")
    lines.append("")
    lines.append("## 分季度汇总")
    lines.append("")
    lines.append("| 季度 | 营业额（元） | 月份 | 是否完整季度 |")
    lines.append("|---|---|---|---|")
    for q in computed["quarters"]:
        lines.append(
            f"| {q['quarter']} | {float(q['revenue']):,.2f} | {', '.join(q['months'])} | "
            f"{'是' if q['complete'] else '否（月份不齐）'} |"
        )
    lines.append("")
    lines.append("## 月度明细")
    lines.append("")
    lines.append("| 月份 | 营业额（元） | 订单 | 顾客 | 食材成本（元） | 客单价（元/单） | 毛利率% |")
    lines.append("|---|---|---|---|---|---|---|")
    for row in computed["monthly"]:
        lines.append(
            f"| {row['month']} | {float(row['revenue']):,.2f} | {row['orders']} | "
            f"{row['customers']} | {float(row['food_cost']):,.2f} | "
            f"{_fmt(row['avg_ticket'])} | {_fmt(row['gross_margin_rate'])} |"
        )
    lines.append("")
    lines.append("## 异常月份与根因（待门店填写）")
    lines.append("")
    if computed["anomalies"]:
        lines.append("以下月份营业额超出 IQR 正常范围，请按事实填写 5Why，不要猜测：")
        lines.append("")
        for a in computed["anomalies"]:
            lines.append(
                f"- {a['month']}：营业额 {_fmt(a['revenue'], '元')}，"
                f"正常范围 {_fmt(a['lower_bound'], '元')} 至 {_fmt(a['upper_bound'], '元')}。"
            )
            lines.append("  - Why1（直接现象）：")
            lines.append("  - Why2：")
            lines.append("  - Why3：")
            lines.append("  - Why4：")
            lines.append("  - Why5（根本原因）：")
    else:
        lines.append("未检出超出 IQR 范围的异常月份。季度趋势仍须结合最佳/最低月份核对，不得只看全年合计。")
    lines.append("")
    lines.append("## 改进行动清单（待填写）")
    lines.append("")
    lines.append("| 问题 | 改进动作 | 责任人 | 期限 | 验收指标 |")
    lines.append("|---|---|---|---|---|")
    lines.append("| （待填） | （待填） | （待填） | （待填） | （待填） |")
    lines.append("")
    lines.append("## 数据说明")
    lines.append("")
    for warning in validation.get("warnings", []):
        lines.append(f"- 注意：{warning}")
    if not validation.get("warnings"):
        lines.append("- 校验无警告。")
    lines.append("- 本报告数字全部由来源 CSV 按上述口径计算，可用同目录 summary.json 复核。")
    lines.append("")
    return "\n".join(lines)


def main(argv=None):
    parser = argparse.ArgumentParser(
        description="Compute yearly aggregates and write report/metrics/summary."
    )
    parser.add_argument("--input", required=True, help="path to the monthly CSV file")
    parser.add_argument("--output-dir", required=True, help="directory for outputs")
    parser.add_argument("--store-name", default="", help="store name shown in the report")
    parser.add_argument("--prior-year", default="", help="optional prior-year monthly CSV for YoY")
    args = parser.parse_args(argv)

    validation = validate_csv(args.input)
    if not validation["passed"]:
        print("validation failed:", file=sys.stderr)
        for err in validation["errors"]:
            print(f"  - {err}", file=sys.stderr)
        print("fix the input data first; see scripts/validator.py output", file=sys.stderr)
        return 2

    prior_records = None
    prior_validation = None
    if args.prior_year:
        prior_validation = validate_csv(args.prior_year)
        if not prior_validation["passed"]:
            print("prior-year validation failed:", file=sys.stderr)
            for err in prior_validation["errors"]:
                print(f"  - {err}", file=sys.stderr)
            return 2
        prior_records = prior_validation["records"]

    store_name = args.store_name.strip() or "未命名门店（请补充门店名称）"
    computed = compute_metrics(validation["records"], prior_records)
    m = computed["metrics"]
    stem = f"{m['first_month']}_to_{m['last_month']}-yearly-achievement"
    report_text = build_report(store_name, computed, validation)

    summary = {
        "store_name": store_name,
        "input": validation["input"],
        "validation": public_result(validation),
        "metrics": m,
        "quarters": computed["quarters"],
        "monthly": computed["monthly"],
        "anomalies": computed["anomalies"],
        "yoy": computed["yoy"],
    }

    out_dir = Path(args.output_dir)
    try:
        out_dir.mkdir(parents=True, exist_ok=True)
        report_path = out_dir / f"{stem}-report.md"
        metrics_path = out_dir / f"{stem}-metrics.csv"
        summary_path = out_dir / f"{stem}-summary.json"
        report_path.write_text(report_text, encoding="utf-8")
        with metrics_path.open("w", encoding="utf-8", newline="") as handle:
            writer = csv.writer(handle)
            writer.writerow(["metric", "value", "unit", "note"])
            for key, _label, value, unit, note in _metric_rows(computed):
                writer.writerow([key, "" if value is None else value, unit, note])
        summary_path.write_text(
            json.dumps(summary, ensure_ascii=False, indent=2), encoding="utf-8"
        )
    except OSError as exc:
        print(f"error: cannot write outputs: {exc}", file=sys.stderr)
        return 3

    # Re-read every output to verify before reporting success.
    try:
        if not report_path.is_file() or report_path.stat().st_size == 0:
            raise ValueError("report file missing or empty")
        if "# 年度运营总结报告" not in report_path.read_text(encoding="utf-8"):
            raise ValueError("report file failed content check")
        with metrics_path.open("r", encoding="utf-8", newline="") as handle:
            rows = list(csv.reader(handle))
        if len(rows) < 2:
            raise ValueError("metrics file has no data rows")
        json.loads(summary_path.read_text(encoding="utf-8"))
    except (OSError, ValueError) as exc:
        print(f"error: output verification failed: {exc}", file=sys.stderr)
        return 3

    print(f"report: {report_path}")
    print(f"metrics: {metrics_path}")
    print(f"summary: {summary_path}")
    print(f"total_revenue: {m['total_revenue']}")
    return 0


if __name__ == "__main__":
    sys.exit(main())
